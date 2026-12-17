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
    {TEXT("Raking"),{78.,-304.,165.},{0.,89.,204.},69.f}
};
static const bool Sequence[]={false,true,true,false,true,false,false,true};
struct FRun
{
    FString Out, Report;
    FString Rows=TEXT("view,pass,variant,sample,wall_ms,game_ms,draw_ms,gpu_ms\n");
    double Started=FPlatformTime::Seconds(),After=0.,Last=0.;
    int32 Phase=0,View=0,Pass=0,Frame=0,Fail=0;
    bool bQuick=false;
    float Hour=14.f;
    FTransform Basis;
    TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Fresh,Old;
    TWeakObjectPtr<ACameraActor> Cam;
    TWeakObjectPtr<APlayerController> PC;
    TWeakObjectPtr<UWorld> Scene;
    void Record(const FString& Line)
    {
        UE_LOG(LogTemp,Display,TEXT("[Court48] %s"),*Line);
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
        auto* Seed=FindFProperty<FIntProperty>(Gen->GetClass(),TEXT("GeneratedSeed"));
        if(!Seed || Seed->GetPropertyValue_InContainer(Gen)!=9496338)return false;
        TInlineComponentArray<UInstancedStaticMeshComponent*> Comps(Gen);
        int32 RefInstances=0;
        for(auto* C:Comps)
        {
            FString N=C->GetName();
            if(!N.StartsWith(TEXT("wall48_")) && !N.StartsWith(TEXT("HM48Ref_")))continue;
            if(!C->GetStaticMesh())return false;
            const int32 Num=C->GetInstanceCount();
            Record(FString::Printf(TEXT("POOL %s %s n=%d collision=%d LODs=%d"),*N,*C->GetStaticMesh()->GetName(),Num,int32(C->GetCollisionEnabled()),C->GetStaticMesh()->GetNumLODs()));
            if(N.StartsWith(TEXT("wall48_")))
            {
                if(Num!=1 || C->GetCollisionEnabled()!=ECollisionEnabled::NoCollision)return false;
                Fresh.Add(C);
                if(N.StartsWith(TEXT("wall48_body")))C->GetInstanceTransform(0,Basis,true);
            }
            else
            {
                Old.Add(C);
                RefInstances+=Num;
            }
        }
        Record(TEXT("BASIS ")+Basis.ToHumanReadableString());
        return Fresh.Num()==4 && Old.Num()==4 && RefInstances==6;
    }
    void Switch(bool V)
    {
        for(auto& C:Fresh)C->SetVisibility(V);
        for(auto& C:Old)C->SetVisibility(!V);
    }
    void Position()
    {
        auto& V=Views[View];
        auto Project=[&](const FVector& P){return Basis.TransformPosition(FVector(-15.7-P.X,P.Y,P.Z));};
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
                PC->ConsoleCommand(TEXT("fps.HedgeMaze.RerollSeed 9496338"),false);
                After=FPlatformTime::Seconds()+1.7;Phase=2;return true;
            }
            if(!Setup(Gen)){++Fail;return End(TEXT("invalid wall or reference count"));}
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
        const bool Variant=Sequence[Pass];
        const auto& V=Views[View];
        if(Phase==3)
        {
            Switch(Variant);
            if(Pass==0)Position();
            After=Now+(Pass==0?(View==0?5.5:1.0):.08);
            Frame=0;Phase=4;return true;
        }
        if(Phase==4)
        {
            const int32 Warm=Pass==0?70:32;
            if(Frame>=Warm && !bQuick)
            {
                Rows+=FString::Printf(TEXT("%s,%d,%s,%d,%.5f,%.5f,%.5f,%.5f\n"),V.Name,Pass,Variant?TEXT("V48"):TEXT("V47"),Frame-Warm,
                    (Now-Last)*1000.,FPlatformTime::ToMilliseconds(GGameThreadTime),
                    FPlatformTime::ToMilliseconds(GRenderThreadTime),FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)));
            }
            Last=Now;
            if(++Frame<Warm+(bQuick?1:100))return true;
            Phase=5;return true;
        }
        const FString Name=FString(V.Name)+(Variant?TEXT("_V48"):TEXT("_V47"));
        const FString Path=Out/(Name+TEXT(".png"));
        if(Phase==5)
        {
            if(Pass<2)
            {
                APlayerCameraManager* M=PC->PlayerCameraManager;
                Record(FString::Printf(TEXT("SHOT %s at=%s rot=%s FOV=%.3f"),*Name,*M->GetCameraLocation().ToString(),*M->GetCameraRotation().ToString(),M->GetFOVAngle()));
                FScreenshotRequest::RequestScreenshot(Path,false,false);
                After=Now+.28;
            }
            Phase=6;return true;
        }
        if(Pass<2 && IFileManager::Get().FileSize(*Path)<1000)return true;
        if(++Pass>=(bQuick?2:8))
        {
            if(!bQuick)FFileHelper::SaveStringToFile(Rows,*(Out/TEXT("frames.csv")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
            Pass=0;
            if(++View>=UE_ARRAY_COUNT(Views))return End(TEXT("complete"));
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
        if(FParse::Param(FCommandLine::Get(),TEXT("CourtShort")))Run->bQuick=true;
        IFileManager::Get().MakeDirectory(*Run->Out,true);
        Run->Record(TEXT("START ")+FPaths::ProjectDir());
        Handle=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Run](float Dt){return Run->Tick(Dt);}),0.f);
    }
    void ShutdownModule() override{FTSTicker::GetCoreTicker().RemoveTicker(Handle);}
};
IMPLEMENT_MODULE(FCourtObserver,CourtObserver)
