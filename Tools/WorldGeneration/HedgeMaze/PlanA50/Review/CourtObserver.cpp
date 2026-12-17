#include "CoreMinimal.h"
#include "Modules/ModuleManager.h"
#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/HUD.h"
#include "Misc/FileHelper.h"
#include "Misc/CommandLine.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/UnrealType.h"
#include "UnrealClient.h"

#include "DynamicRHI.h"
#include "RenderTimer.h"
#include "HAL/IConsoleManager.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInterface.h"

namespace CourtObservation
{
struct FView
{
    const TCHAR* Name;
    FVector Eye, Target;
    float FOV;
};
// Centimetres from the clipped surface. Y runs along the hedge. X is the
// inward distance from the wall; the centre of this wall is 4.80 m off the dial.
static const FView Views[]={
    {TEXT("Near"),{139.,-88.,162.},{0.,8.,191.},70.f},
    {TEXT("Middle"),{576.,-120.,166.},{0.,0.,334.},75.f},
    {TEXT("Court"),{1264.,0.,166.},{0.,0.,414.},63.f},
    {TEXT("Far"),{2065.,113.,170.},{0.,0.,412.},59.f},
    {TEXT("Raking"),{78.,-304.,165.},{0.,89.,204.},69.f},
    {TEXT("Portal"),{-616.,-143.,165.},{0.,-83.,337.},75.f},
    {TEXT("Corridor"),{108.,0.,167.},{1052.,171.,290.},80.f},
    {TEXT("Pillar"),{-351.,-98.,165.},{0.,32.,330.},75.f},
    {TEXT("Corner"),{-740.,630.,170.},{-1275.,1275.,386.},73.f},
    {TEXT("Crown"),{1025.,0.,485.},{0.,0.,732.},68.f},
    {TEXT("CrownDetail"),{400.,-142.,534.},{0.,0.,702.},68.f},
    {TEXT("ArchDetail"),{-495.,36.,288.},{0.,-33.,583.},81.f},
    {TEXT("CrownWide"),{1430.,70.,235.},{0.,-128.,630.},81.f},
    {TEXT("VineSide"),{133.,-196.,712.},{14.,47.,794.},73.f},
    {TEXT("VineFront"),{570.,0.,658.},{0.,0.,762.},64.f},
    {TEXT("UpperWithout"),{1025.,0.,485.},{0.,0.,732.},68.f}
};

struct FRun
{
    FString Out, Report;
    double Started=FPlatformTime::Seconds(),After=0.,Last=0.;
    int32 Phase=0,View=0,Pass=0,Frame=0,Fail=0;
    int32 Seed=9496338;
    float Hour=14.f;
    FTransform Basis;
    FTransform Gate,Pier,Dial;
    FVector Runner=FVector::ZeroVector;
    TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Peers;
    TWeakObjectPtr<ACameraActor> Cam;
    TWeakObjectPtr<APlayerController> PC;
    TWeakObjectPtr<UWorld> Scene;
    void Record(const FString& Line)
    {
        UE_LOG(LogTemp,Display,TEXT("[Court50] %s"),*Line);
        Report+=Line+LINE_TERMINATOR;
        FFileHelper::SaveStringToFile(Report,*(Out/TEXT("run.txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    bool End(const TCHAR* Reason)
    {
        Record(FString::Printf(TEXT("FINISH reason=%s failures=%d"),Reason,Fail));
        FPlatformMisc::RequestExitWithStatus(false,Fail?1:0);
        return false;
    }
    void Clock(UWorld* World)
    {
        for(TActorIterator<AActor> I(World);I;++I)
        {
            auto* P=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("NormalizedDayTime"));
            if(!P)continue;
            auto* Rate=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("RealSecondsPerGameDay"));
            auto* Skip=I->FindFunction(TEXT("AdvanceGameTime"));
            if(!Rate || !Skip)continue;
            float Delta=FMath::Fmod(Hour+24.f-24.f*P->GetPropertyValue_InContainer(*I),24.f)+.0001f;
            Rate->SetPropertyValue_InContainer(*I,864000.f);
            I->ProcessEvent(Skip,&Delta);
            Record(FString::Printf(TEXT("CLOCK %s %.3f"),*I->GetName(),P->GetPropertyValue_InContainer(*I)*24.f));
            break;
        }
    }

    bool Setup(AActor* Gen)
    {
        auto* Current=FindFProperty<FIntProperty>(Gen->GetClass(),TEXT("GeneratedSeed"));
        if(!Current || Current->GetPropertyValue_InContainer(Gen)!=Seed)return false;
        TInlineComponentArray<UInstancedStaticMeshComponent*> Comps(Gen);
        TArray<FTransform> Closed,Pillars;
        int32 Live=0, Styles=0, Legacy=0;
        for(auto* C:Comps)
        {
            if(!C->GetStaticMesh())continue;
            const FString Key=C->GetStaticMesh()->GetName();
            if(Key.StartsWith(TEXT("SM_HM_A50_Ivy")) && C->IsVisible() && C->GetInstanceCount()>0)
            {
                ++Styles; Live+=C->GetInstanceCount();
                Peers.Add(C);
                auto* M=C->GetMaterial(0);
                Record(FString::Printf(TEXT("IVY %s count=%d finish=%s"),*Key,C->GetInstanceCount(),*GetNameSafe(M)));
            }
            if(Key.StartsWith(TEXT("SM_HM_A42_Curtain")))Legacy+=C->GetInstanceCount();
            const FString N=C->GetName();
            if(N.StartsWith(TEXT("HISM_ObsidianSundial")))C->GetInstanceTransform(0,Dial,true);
            if(N.StartsWith(TEXT("HISM_Pilaster960"))||N.StartsWith(TEXT("wall_closed46")))
                for(int32 J=0;J<C->GetInstanceCount();++J)
                {
                    FTransform T;C->GetInstanceTransform(J,T,true);
                    (N.StartsWith(TEXT("HISM_Pilaster960"))?Pillars:Closed).Add(T);
                }
        }
        Record(FString::Printf(TEXT("LAYOUT seed=%d ivy=%d styles=%d old=%d monument=%s"),Seed,Live,Styles,Legacy,*Dial.GetLocation().ToString()));
        if(!Styles || !Live || Closed.IsEmpty() || Pillars.IsEmpty() || Dial.GetLocation().IsNearlyZero())return false;
        auto Pick=[](const TArray<FTransform>& Options,const FVector& P)
        {
            FTransform Best=Options[0];
            for(const auto& T:Options)if(FVector::DistSquared(T.GetLocation(),P)<FVector::DistSquared(Best.GetLocation(),P))Best=T;
            return Best;
        };
        Gate=Pick(Closed,Dial.GetLocation()+FVector(1280.,0.,0.));
        Pier=Pick(Pillars,Gate.GetLocation()+FVector(685.,0.,0.));
        Basis=FTransform(FRotator(0.,90.,0.),Dial.GetLocation()+FVector(-480.,1280.,0.));
        double Best=-1.;
        for(auto& C:Peers)
        {
            if(!C.IsValid())continue;
            const FString Name=C->GetStaticMesh()->GetName();
            if(FCString::Atoi(*Name.Right(2))>3)continue;
            for(int32 J=0;J<C->GetInstanceCount();++J)
            {
                FTransform Tr;C->GetInstanceTransform(J,Tr,true);
                FVector Delta=Tr.GetLocation()-Dial.GetLocation();
                if(FMath::Abs(Delta.Y-1280.)>8. || FMath::Abs(Delta.X)>913.)continue;
                const double Grade=Tr.GetScale3D().Z*C->GetStaticMesh()->GetBoundingBox().GetSize().Z;
                if(Grade>Best){Best=Grade;Runner=Tr.GetLocation();Runner.Z=0.;}
            }
        }
        if(Best<0)Runner=Basis.GetLocation();
        Record(FString::Printf(TEXT("LEADER root=%s drop_cm=%.1f"),*Runner.ToString(),Best));
        return true;
    }
    void Position()
    {
        auto& V=Views[View];
        auto Project=[&](const FVector& P)
        {
            if(View==5 || View==6 || View==11)return Gate.TransformPositionNoScale(P);
            if(View==7)return Pier.TransformPositionNoScale(P);
            if(View==8)return Dial.GetLocation()+P;
            if(View==13 || View==14)return Runner+FVector(-P.Y,-15.7-P.X,P.Z);
            return Basis.TransformPosition(FVector(-15.7-P.X,P.Y,P.Z));
        };
        FVector Eye=Project(V.Eye);
        Cam->SetActorLocationAndRotation(Eye,(Project(V.Target)-Eye).Rotation());
        auto* C=Cam->GetCameraComponent();
        C->SetAspectRatio(16.f/9.f);C->bConstrainAspectRatio=true;
        C->SetFieldOfView(V.FOV);
        PC->SetViewTarget(Cam.Get());
        PC->PlayerCameraManager->SetFOV(V.FOV);
        PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    }

    bool Tick(float)
    {
        const double Now=FPlatformTime::Seconds();
        if(Now-Started>450.){++Fail;return End(TEXT("timeout"));}
        if(!GEngine || Now<After)return true;
        if(Phase<=2)
        {
            UWorld* W=nullptr;
            for(const FWorldContext& C:GEngine->GetWorldContexts())if(C.WorldType==EWorldType::Game && C.World() && C.World()->HasBegunPlay())W=C.World();
            if(!W || W->GetNetMode()!=NM_Standalone)return true;
            PC=W->GetFirstPlayerController();
            auto* A=PC.IsValid()?Cast<ACharacter>(PC->GetPawn()):nullptr;
            if(!A)return true;
            AActor* Gen=nullptr;
            for(TActorIterator<AActor> I(W);I;++I)
                if(I->GetClass()->GetName().Contains(TEXT("HedgeMazeDungeonGenerator"))){Gen=*I;break;}
            if(!Gen)return true;
            if(Phase==0)
            {
                Scene=W;
                Record(TEXT("GAME ")+W->GetMapName()+TEXT(" pawn=")+A->GetName());
                A->SetCanBeDamaged(false);
                if(auto* H=PC->GetHUD())H->bShowHUD=false;
                PC->ConsoleCommand(TEXT("DisableAllScreenMessages"),false);
                PC->ConsoleCommand(TEXT("r.VSync 0"),false);
                PC->ConsoleCommand(TEXT("t.MaxFPS 0"),false);
                PC->ConsoleCommand(TEXT("r.ScreenPercentage 100"),false);
                After=Now+5.;Phase=1;return true;
            }
            if(Phase==1)
            {
                if(W->IsPaused()||PC->IsMoveInputIgnored()){After=Now+.25;return true;}
                Clock(W);
                PC->ConsoleCommand(FString::Printf(TEXT("fps.HedgeMaze.RerollSeed %d"),Seed),false);
                After=FPlatformTime::Seconds()+1.7;Phase=2;return true;
            }
            if(!Setup(Gen)){++Fail;return End(TEXT("no active canopy"));}
            PC->ConsoleCommand(TEXT("fps.HedgeMaze.TeleportRoom T6"),false);
            Cam=W->SpawnActor<ACameraActor>();
            A->SetActorHiddenInGame(true);
            if(auto* LP=PC->GetLocalPlayer())LP->AspectRatioAxisConstraint=AspectRatio_MaintainXFOV;
            if(auto* Viewport=W->GetGameViewport())
            {
                FVector2D Size;Viewport->GetViewportSize(Size);
                Record(TEXT("VIEWPORT ")+Size.ToString());
            }
            for(auto* Name:{TEXT("r.ScreenPercentage"),TEXT("r.AntiAliasingMethod"),TEXT("r.DynamicRes.OperationMode"),TEXT("r.ShadowQuality"),TEXT("r.VSync"),TEXT("t.MaxFPS")})
                if(auto* V=IConsoleManager::Get().FindConsoleVariable(Name)) Record(FString(Name)+TEXT(" ")+V->GetString());
            Phase=3;After=Now+.7;return true;
        }
        if(!Cam.IsValid()||!PC.IsValid()||!Scene.IsValid()){++Fail;return End(TEXT("lost world"));}
        const auto& V=Views[View];
        const FString Path=Out/(FString(V.Name)+TEXT("_V50.png"));
        if(Phase==3)
        {
            // Last shot only: suppress the additive V50 branch layer to isolate its contribution.
            if(View==15)for(auto& C:Peers)if(C.IsValid())C->SetVisibility(false);
            Position();After=Now+(View==0?5.8:1.65);
            Frame=0;Phase=4;return true;
        }
        if(Phase==4)
        {
            if(++Frame<22)return true;
            APlayerCameraManager* M=PC->PlayerCameraManager;
            Record(FString::Printf(TEXT("SHOT %s_V50 at=%s rot=%s FOV=%.3f"),V.Name,*M->GetCameraLocation().ToString(),*M->GetCameraRotation().ToString(),M->GetFOVAngle()));
            FScreenshotRequest::RequestScreenshot(Path,false,false);
            Phase=5;After=Now+.3;return true;
        }
        if(IFileManager::Get().FileSize(*Path)<1000)return true;
        if(++View>=UE_ARRAY_COUNT(Views))
        {
            for(auto& C:Peers)if(C.IsValid())C->SetVisibility(true);
            return End(TEXT("complete"));
        }
        Phase=3;return true;
    }
};
}
class FCourtObserver final : public IModuleInterface
{
    FTSTicker::FDelegateHandle Handle;
    void StartupModule() override
    {
        auto Run=MakeShared<CourtObservation::FRun>();
        if(!FParse::Value(FCommandLine::Get(),TEXT("CourtOutput="),Run->Out)||Run->Out.IsEmpty())return;
        FParse::Value(FCommandLine::Get(),TEXT("CourtHour="),Run->Hour);
        FParse::Value(FCommandLine::Get(),TEXT("WallSeed="),Run->Seed);
        IFileManager::Get().MakeDirectory(*Run->Out,true);
        Run->Record(TEXT("START ")+FPaths::ProjectDir());
        Handle=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Run](float Dt){return Run->Tick(Dt);}),0.f);
    }
    void ShutdownModule() override{FTSTicker::GetCoreTicker().RemoveTicker(Handle);}
};
IMPLEMENT_MODULE(FCourtObserver,CourtObserver)
