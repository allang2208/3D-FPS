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
    {TEXT("Corner"),{-740.,630.,170.},{-1275.,1275.,386.},73.f}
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
        UE_LOG(LogTemp,Display,TEXT("[Court49] %s"),*Line);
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

    bool bSurvey=false;
    int32 Index=0;
    int32 Seeds[5]={9496338,73109,32861,2048971,7654321};
    FTransform Pier, Gate, Dial, Font, Pavilion, Plain;
    FString SurveyPath;
    bool Setup(AActor* Gen)
    {
        const int32 ExpectedSeed=Seeds[Index];
        auto* Seed=FindFProperty<FIntProperty>(Gen->GetClass(),TEXT("GeneratedSeed"));
        auto* Prop=FindFProperty<FStrProperty>(Gen->GetClass(),TEXT("LayoutManifestJson"));
        if(!Seed || Seed->GetPropertyValue_InContainer(Gen)!=ExpectedSeed || !Prop)return false;
        const FString Json=Prop->GetPropertyValue_InContainer(Gen);
        TSharedPtr<FJsonObject> Data;
        auto Reader=TJsonReaderFactory<>::Create(Json);
        if(!FJsonSerializer::Deserialize(Reader,Data)||!Data.IsValid())return false;
        FFileHelper::SaveStringToFile(Json,*(Out/FString::Printf(TEXT("%d.json"),ExpectedSeed)),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
        TArray<FTransform> Cores,Bodies,Piers,Edges,Narrow,Vines,Closed,Open;
        Fresh.Reset();Old.Reset();
        TInlineComponentArray<UInstancedStaticMeshComponent*> Comps(Gen);
        int32 Styles=0;
        auto Collect=[](UInstancedStaticMeshComponent* C,TArray<FTransform>& Dest)
        {
            for(int32 J=0;J<C->GetInstanceCount();++J)
            {
                FTransform T;if(C->GetInstanceTransform(J,T,true))Dest.Add(T);
            }
        };
        for(auto* C:Comps)
        {
            const FString N=C->GetName();
            if(!C->GetStaticMesh()) continue;
            int32 Num=C->GetInstanceCount();
            if(N.StartsWith(TEXT("wall49_")))
            {
                if(C->GetCollisionEnabled()!=ECollisionEnabled::NoCollision || !C->GetMaterial(0))return false;
                Fresh.Add(C);
                if(N.Contains(TEXT("_body_")))Collect(C,Bodies);
                else
                {
                    if(C->GetStaticMesh()->GetNumLODs()!=4)return false;
                    if(Num>0)++Styles;
                    if(C->GetStaticMesh()->GetName().EndsWith(TEXT("Spray6")) || C->GetStaticMesh()->GetName().EndsWith(TEXT("Spray7")))Collect(C,Narrow);
                }
            }
            if(N.StartsWith(TEXT("wall48_")) || N.StartsWith(TEXT("wall_run46")) || N.StartsWith(TEXT("wall_spray46_")))
            {
                Old.Add(C);
                if(N.StartsWith(TEXT("wall48_body")) && Num==1)C->GetInstanceTransform(0,Basis,true);
            }
            if(N.StartsWith(TEXT("HISM_WallCore")))Collect(C,Cores);
            if(N.StartsWith(TEXT("HISM_Pilaster960")))Collect(C,Piers);
            if(C->GetStaticMesh()->GetName()==TEXT("SM_HM_V11_BotanicalVineArch"))Collect(C,Vines);
            if(N.StartsWith(TEXT("wall_closed46")))Collect(C,Closed);
            if(N.StartsWith(TEXT("wall_open46")))Collect(C,Open);
            if(N.StartsWith(TEXT("wall_dock46")))Collect(C,Edges);
            if(N.StartsWith(TEXT("HISM_ObsidianSundial")))C->GetInstanceTransform(0,Dial,true);
            if(N.StartsWith(TEXT("HISM_SpringFont")))C->GetInstanceTransform(0,Font,true);
            if(N.StartsWith(TEXT("HISM_OssuaryPavilion")))C->GetInstanceTransform(0,Pavilion,true);
        }
        int32 Fixed=0;
        for(TActorIterator<AActor> It(Gen->GetWorld());It;++It)
        {
            if(*It==Gen)continue;
            TInlineComponentArray<UInstancedStaticMeshComponent*> Cs(*It);
            for(auto* C:Cs)if(C->GetStaticMesh()&&C->GetStaticMesh()->GetName().StartsWith(TEXT("SM_HM_A49_Body"))&&C->IsVisible())Fixed+=C->GetInstanceCount();
        }
        Edges.Append(Open);Edges.Append(Closed);
        int32 Miss=0,MissingGates=0,MissingFlanks=0,Count=0;
        for(const auto& V:Vines)
        {
            bool OK=false;
            for(const auto& E:Edges)if(E.GetLocation().Equals(V.GetLocation(),.5) && E.GetRotation().Equals(V.GetRotation(),.001)){OK=true;break;}
            if(!OK)MissingGates++;
        }
        for(const auto& Core:Cores)
        {
            if(Core.GetLocation().Z>600.)continue; // stone sentinel uses its fitted header
            ++Count;
            const FVector Face=Core.GetLocation()-Core.GetRotation().GetForwardVector()*80.;
            bool OK=false;
            for(const auto& B:Bodies)
            {
                if(!B.GetRotation().Equals(Core.GetRotation(),.001))continue;
                const FVector Offset=Core.GetRotation().UnrotateVector(B.GetLocation()-Face);
                if(FMath::Abs(Offset.X)<.5 && FMath::Abs(Offset.Y)<=112.1){OK=true;break;}
            }
            if(!OK)Miss++;
        }
        for(const auto& P:Piers)
        {
            int32 Sides=0;
            for(const auto& B:Narrow)
            {
                FVector D=P.GetRotation().UnrotateVector(B.GetLocation()-P.GetLocation());
                if(FMath::Abs(D.X+2.)<.5 && FMath::Abs(FMath::Abs(D.Y)-111.)<.5 && FMath::Abs(D.Z)<.5 && FMath::Abs(B.GetScale3D().Y*112.-98.)<.5)
                    Sides|=D.Y>0.?1:2;
            }
            if(Sides!=3)++MissingFlanks;
        }
        if(Piers.IsEmpty()||Closed.IsEmpty()||Open.IsEmpty())return false;
        auto Pick=[&](const TArray<FTransform>& L,FVector Pos)
        {
            FTransform Best=L[0];
            for(const auto& T:L)if(FVector::DistSquared(T.GetLocation(),Pos)<FVector::DistSquared(Best.GetLocation(),Pos))Best=T;
            return Best;
        };
        Gate=Pick(Closed,Dial.GetLocation()+FVector(1280,0,0));
        Pier=Pick(Piers,Gate.GetLocation()+FVector(685,0,0));
        Plain=Pick(Open,Pier.GetLocation());
        int32 Themes=0;
        TSet<FString> Codes;
        for(auto& V:Data->GetArrayField(TEXT("rooms")))
        {
            const auto J=V->AsObject();
            if(J->GetStringField(TEXT("role")).StartsWith(TEXT("fixed_theme_")))
            {++Themes;Codes.Add(J->GetStringField(TEXT("code")));}
        }
        const bool Valid=Styles==8 && Fixed==234 && Count==Bodies.Num() && Count>0 && !Miss && !MissingGates &&
            Vines.Num()==Edges.Num() && Edges.Num()==Data->GetIntegerField(TEXT("portals")) && !MissingFlanks &&
            Themes==6 && Codes.Num()==6 && Data->GetBoolField(TEXT("all_reachable")) && Data->GetIntegerField(TEXT("overlaps"))==0;
        Record(FString::Printf(TEXT("AUDIT seed=%d rooms=%d corridors=%d themes=%d cores=%d bodies=%d missing=%d doors=%d missingDoors=%d pillars=%d badFlanks=%d fixed=%d styles=%d valid=%d"),
            ExpectedSeed,Data->GetIntegerField(TEXT("total_rooms")),Data->GetIntegerField(TEXT("corridors")),Themes,Count,Bodies.Num(),Miss,Edges.Num(),MissingGates,Piers.Num(),MissingFlanks,Fixed,Styles,int32(Valid)));
        Record(FString::Printf(TEXT("POOLS fresh=%d legacy=%d gate=%s pillar=%s"),Fresh.Num(),Old.Num(),*Gate.GetLocation().ToString(),*Pier.GetLocation().ToString()));
        Record(FString::Printf(TEXT("CHECK seed=%d vines=%d sockets=%d codes=%d reachable=%d overlaps=%d"),
            ExpectedSeed,Vines.Num(),Data->GetIntegerField(TEXT("portals")),Codes.Num(),int32(Data->GetBoolField(TEXT("all_reachable"))),Data->GetIntegerField(TEXT("overlaps"))));
        if(!Valid)++Fail;
        if(bSurvey)return Fresh.Num()==16 && Old.Num()==0;
        return Fresh.Num()==16 && Old.Num()==8 && Basis.GetLocation().Equals(FVector(18580,1280,0),1.);
    }
    void Switch(bool V)
    {
        for(auto& C:Fresh)C->SetVisibility(V);
        for(auto& C:Old)C->SetVisibility(!V);
    }
    void Position()
    {
        auto& V=Views[View];
        auto Project=[&](const FVector& P)
        {
            if(View==5 || View==6)return Gate.TransformPositionNoScale(P);
            if(View==7)return Pier.TransformPositionNoScale(P);
            if(View==8)return Dial.GetLocation()+P;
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

    bool Survey(ACharacter* A,double Now)
    {
        // Walk each room through the public teleport command, retain the original actor collision.
        if(Phase==10)
        {
            PC->ConsoleCommand(FString::Printf(TEXT("fps.HedgeMaze.TeleportRoom T%d"),View+1),false);
            Phase=11;After=Now+1.15;return true;
        }
        if(Phase==11)
        {
            auto* Movement=A->GetCharacterMovement();
            bool Landed=Movement->IsMovingOnGround() && !Movement->CurrentFloor.HitResult.bStartPenetrating;
            if(!Landed)++Fail;
            Record(FString::Printf(TEXT("LAND %d T%d %s ground=%d"),Seeds[Index],View+1,*A->GetActorLocation().ToString(),int32(Landed)));
            SurveyPath=Out/FString::Printf(TEXT("%d_T%d.png"),Seeds[Index],View+1);
            FScreenshotRequest::RequestScreenshot(SurveyPath,false,false);
            Phase=12;After=Now+.18;return true;
        }
        if(Phase==12)
        {
            if(IFileManager::Get().FileSize(*SurveyPath)<1000)return true;
            if(++View<6){Phase=10;return true;}
            View=5;Phase=13;
            Cam=Scene->SpawnActor<ACameraActor>();A->SetActorHiddenInGame(true);
        }
        if(Phase==13)
        {
            if(View<=8)Position();
            else
            {
                const FTransform& T=Plain;
                Cam->SetActorLocationAndRotation(T.TransformPositionNoScale(FVector(-575.,160.,162.)),
                    T.GetRotation().Rotator()+FRotator(17.,-11.,0.));
                Cam->GetCameraComponent()->SetFieldOfView(78.f);
                PC->PlayerCameraManager->SetFOV(78.f);
            }
            Phase=14;After=Now+1.12;return true;
        }
        if(Phase==14)
        {
            SurveyPath=Out/FString::Printf(TEXT("%d_%s.png"),Seeds[Index],View==9?TEXT("Open"):Views[View].Name);
            FScreenshotRequest::RequestScreenshot(SurveyPath,false,false);
            Phase=15;After=Now+.3;return true;
        }
        if(IFileManager::Get().FileSize(*SurveyPath)<1000)return true;
        if(++View<10){Phase=13;return true;}
        PC->PlayerCameraManager->UnlockFOV();PC->SetViewTarget(A);A->SetActorHiddenInGame(false);Cam->Destroy();
        if(++Index==UE_ARRAY_COUNT(Seeds))return End(TEXT("complete"));
        View=0;Phase=1;After=Now+.45;return true;
    }
    bool Tick(float)
    {
        const double Now=FPlatformTime::Seconds();
        if(Now-Started>450.){++Fail;return End(TEXT("timeout"));}
        if(!GEngine || Now<After)return true;
        if(Phase>=10)return Survey(CastChecked<ACharacter>(PC->GetPawn()),Now);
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
                if(!Index)Clock(W);
                PC->ConsoleCommand(FString::Printf(TEXT("fps.HedgeMaze.RerollSeed %d"),Seeds[Index]),false);
                After=FPlatformTime::Seconds()+1.7;Phase=2;return true;
            }
            if(!Setup(Gen)){++Fail;return End(TEXT("invalid wall or reference count"));}
            if(bSurvey){Phase=10;return true;}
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
                Rows+=FString::Printf(TEXT("%s,%d,%s,%d,%.5f,%.5f,%.5f,%.5f\n"),V.Name,Pass,Variant?TEXT("V49"):TEXT("V48"),Frame-Warm,
                    (Now-Last)*1000.,FPlatformTime::ToMilliseconds(GGameThreadTime),
                    FPlatformTime::ToMilliseconds(GRenderThreadTime),FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)));
            }
            Last=Now;
            if(++Frame<Warm+(bQuick?1:100))return true;
            Phase=5;return true;
        }
        const FString Name=FString(V.Name)+(Variant?TEXT("_V49"):TEXT("_V48"));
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
        Run->bSurvey=FParse::Param(FCommandLine::Get(),TEXT("WallSurvey"));
        if(FParse::Param(FCommandLine::Get(),TEXT("CourtShort")))Run->bQuick=true;
        IFileManager::Get().MakeDirectory(*Run->Out,true);
        Run->Record(TEXT("START ")+FPaths::ProjectDir());
        Handle=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Run](float Dt){return Run->Tick(Dt);}),0.f);
    }
    void ShutdownModule() override{FTSTicker::GetCoreTicker().RemoveTicker(Handle);}
};
IMPLEMENT_MODULE(FCourtObserver,CourtObserver)
