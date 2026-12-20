#include "Engine/GameInstance.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Misc/App.h"
#include "InputKeyEventArgs.h"
#include "HAL/PlatformTime.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

namespace CourtObservation
{
struct FRun
{
    FString Out,Report;
    double Started=FPlatformTime::Seconds(),After=0.;
    float Hour=12.65f;
    int32 Seed=73109,Step=0,Shot=0,Warm=0,Frames=0,LastPhase=-1,Idle=0,ExitHold=0,Fail=0;
    FTransform Bases[2];
    TWeakObjectPtr<APlayerController> PC;
    TWeakObjectPtr<ACharacter> Pawn;
    TWeakObjectPtr<ACameraActor> Cam;
    TWeakObjectPtr<UActorComponent> Rest;
    TWeakObjectPtr<UStaticMeshComponent> Mesh[2];
    TUniquePtr<FArchive> Raw;
    FDelegateHandle Capture;
    int32 LastRequest=0;
    bool bSide=false;
    int32 ReadyFrames=0;
    const TCHAR* Title() const {return Shot==0?TEXT("Seat"):TEXT("Bed");}
    void Record(const FString& Line)
    {
        UE_LOG(LogTemp,Display,TEXT("[T8Motion] %s"),*Line);
        Report+=Line+LINE_TERMINATOR;
        FFileHelper::SaveStringToFile(Report,*(Out/TEXT("run.txt")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }
    bool End(const TCHAR* Reason,bool Ok=false)
    {
        if(Capture.IsValid())UGameViewportClient::OnScreenshotCaptured().Remove(Capture);
        if(Raw){Raw->Close();Raw.Reset();}
        FApp::SetUseFixedTimeStep(false);
        Record(FString::Printf(TEXT("FINISH %s %s"),Ok?TEXT("OK"):TEXT("FAIL"),Reason));
        FPlatformMisc::RequestExitWithStatus(false,Ok?0:1);
        return false;
    }
    void Grab(int32 W,int32 H,const TArray<FColor>& Pixels)
    {
        if(!Raw)return;
        if(!Frames)Record(FString::Printf(TEXT("%s recording %dx%d BGRA"),Title(),W,H));
        if(W!=1600||H!=900||Pixels.Num()!=W*H){++Fail;return;}
        Raw->Serialize((void*)Pixels.GetData(),Pixels.Num()*sizeof(FColor));
        ++Frames;
        if(Frames%60==0){Raw->Flush();Record(FString::Printf(TEXT("%s frame %d"),Title(),Frames));}
    }
    void Clock(UWorld* World)
    {
        for(TActorIterator<AActor> I(World);I;++I)
        {
            auto* P=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("NormalizedDayTime"));
            auto* Rate=FindFProperty<FFloatProperty>(I->GetClass(),TEXT("RealSecondsPerGameDay"));
            auto* Skip=I->FindFunction(TEXT("AdvanceGameTime"));
            if(!P||!Rate||!Skip)continue;
            float Delta=FMath::Fmod(Hour+24.f-24.f*P->GetPropertyValue_InContainer(*I),24.f)+.0001f;
            Rate->SetPropertyValue_InContainer(*I,864000.f);
            I->ProcessEvent(Skip,&Delta);
            break;
        }
    }
    bool Prepare(UWorld* W,ACharacter* A)
    {
        for(TActorIterator<AActor> It(W);It;++It)
        {
            if(!It->GetClass()->GetName().Contains(TEXT("HedgeMazeDungeonGenerator")))continue;
            TInlineComponentArray<UInstancedStaticMeshComponent*> Pools;It->GetComponents(Pools);
            for(auto* P:Pools)
            {
                if(!P||!P->GetStaticMesh())continue;
                FName N=P->GetStaticMesh()->GetFName();
                int Id=N==TEXT("SM_CR3_OakSeat")?0:N==TEXT("SM_CR2_Rest")?1:-1;
                if(Id<0||!P->GetInstanceTransform(0,Bases[Id],true))continue;
                Mesh[Id]=P;
                Record(P->GetName()+TEXT(" ")+Bases[Id].ToString());
            }
        }
        TInlineComponentArray<UActorComponent*> Components;A->GetComponents(Components);
        for(auto* C:Components)if(C->GetClass()->GetName()==TEXT("FPSFurnitureRestComponent"))Rest=C;
        if(!Rest.IsValid()||!Mesh[0].IsValid()||!Mesh[1].IsValid())return false;
        auto* Class=FindObject<UClass>(nullptr,TEXT("/Script/FPSGAME.DevelopmentTuningSubsystem"));
        auto* Tuning=Class?W->GetGameInstance()->GetSubsystemBase(Class):nullptr;
        auto* Options=FindObject<UEnum>(nullptr,TEXT("/Script/FPSGAME.EDevelopmentTuningOption"));
        if(!Tuning||!Options)return false;
        auto* Enable=Tuning->FindFunctionChecked(TEXT("SetEnabled"));
        struct FSet {uint8 Option;bool bEnabled;APlayerController* Player;bool Result;} Params{(uint8)Options->GetValueByNameString(TEXT("ThirdPersonView")),true,PC.Get(),false};
        Tuning->ProcessEvent(Enable,&Params);
        Record(FString::Printf(TEXT("ThirdPersonView enabled=%d"),Params.Result));
        if(!Params.Result)return false;
        Cam=W->SpawnActor<ACameraActor>();
        auto* C=Cam->GetCameraComponent();
        C->SetAspectRatio(16.f/9.f);C->bConstrainAspectRatio=true;
        if(auto* LP=PC->GetLocalPlayer())LP->AspectRatioAxisConstraint=AspectRatio_MaintainXFOV;
        Capture=UGameViewportClient::OnScreenshotCaptured().AddRaw(this,&FRun::Grab);
        return true;
    }
    int32 RestPhase() const
    {
        auto* S=FindFProperty<FStructProperty>(Rest->GetClass(),TEXT("State"));
        if(!S)return -1;
        void* Ptr=S->ContainerPtrToValuePtr<void>(Rest.Get());
        auto* P=FindFProperty<FByteProperty>(S->Struct,TEXT("Phase"));
        return P?int32(P->GetPropertyValue_InContainer(Ptr)):-1;
    }
    FVector ToWorld(const FVector& Local)const{return Bases[Shot].TransformPositionNoScale(Local);}
    FRotator Aim()const
    {
        return (ToWorld(Shot==0?FVector(0,53.6,60.):FVector(-21.,0.,95.))-(Pawn->GetActorLocation()+FVector(0.,0.,68.))).Rotation();
    }
    void Place()
    {
        auto* A=Pawn.Get();
        const double H=A->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const FVector Feet=ToWorld(Shot==0?FVector(96.,53.6,3.):FVector(-22.8,164.,4.7));
        A->GetCharacterMovement()->StopMovementImmediately();
        A->SetActorLocationAndRotation(Feet+FVector(0.,0.,H),FRotator(0.,Bases[Shot].Rotator().Yaw+(Shot==0?180.:-90.),0.),false,nullptr,ETeleportType::TeleportPhysics);
        A->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        PC->SetControlRotation(Aim());
        PC->SetViewTarget(A);
        Warm=0;Idle=0;ExitHold=0;Frames=0;LastPhase=-1;LastRequest=0;
        Record(FString(Title())+TEXT(" setup ")+Feet.ToString());
    }
    void Position()
    {
        FVector Eye=ToWorld(Shot==0?FVector(270.,-320.,121.):FVector(132.,597.,169.));
        FVector Target=ToWorld(Shot==0?FVector(34.,38.,94.):FVector(-20.,55.,87.));
        float FOV=Shot==0?51.f:49.f;
        if(bSide)
        {
            Eye=ToWorld(Shot==0?FVector(105.,422.,82.):FVector(12.,563.,120.));
            Target=ToWorld(Shot==0?FVector(34.,40.,95.):FVector(-28.,40.,96.));
            FOV=Shot==0?53.5f:51.f;
        }
        Cam->SetActorLocationAndRotation(Eye,(Target-Eye).Rotation());
        Cam->GetCameraComponent()->SetFieldOfView(FOV);
        PC->SetViewTarget(Cam.Get());PC->PlayerCameraManager->SetFOV(FOV);
        PC->PlayerCameraManager->SetGameCameraCutThisFrame();
    }
    void Press()
    {
        auto* VP=PC->GetWorld()->GetGameViewport()->Viewport;
        const FInputDeviceId Id=FInputDeviceId::CreateFromInternalId(0);
        bool Used=PC->InputKey(FInputKeyEventArgs(VP,Id,EKeys::E,IE_Pressed,FPlatformTime::Cycles64()));
        PC->InputKey(FInputKeyEventArgs(VP,Id,EKeys::E,IE_Released,FPlatformTime::Cycles64()));
        Record(FString::Printf(TEXT("%s E at %d handled=%d phase=%d"),Title(),Frames,Used,RestPhase()));
    }
    void Ray()
    {
        TInlineComponentArray<UCameraComponent*> Cameras;Pawn->GetComponents(Cameras);
        for(auto* C:Cameras)
        {
            const FVector P=C->GetComponentLocation();const FRotator R=C->GetComponentRotation();
            FHitResult Hit;
            PC->GetWorld()->LineTraceSingleByChannel(Hit,P,P+R.Vector()*265.,ECC_Visibility,FCollisionQueryParams(NAME_None,false,Pawn.Get()));
            Record(FString::Printf(TEXT("focus %s %s %s hit=%s item=%d local=%s grounded=%d"),*C->GetName(),*P.ToString(),*R.ToString(),*GetNameSafe(Hit.GetComponent()),Hit.Item,*Bases[Shot].InverseTransformPosition(Hit.ImpactPoint).ToString(),Pawn->GetCharacterMovement()->IsMovingOnGround()));
        }
    }
    bool Tick(float)
    {
        const double Now=FPlatformTime::Seconds();
        if(Now-Started>720.||Fail)return End(TEXT("time or resolution"));
        if(!GEngine||Now<After)return true;
        if(Step<=1)
        {
            UWorld* W=nullptr;
            for(const FWorldContext& C:GEngine->GetWorldContexts())if(C.WorldType==EWorldType::Game&&C.World()&&C.World()->HasBegunPlay())W=C.World();
            if(!W||W->GetNetMode()!=NM_Standalone)return true;
            PC=W->GetFirstPlayerController();
            auto* A=PC.IsValid()?Cast<ACharacter>(PC->GetPawn()):nullptr;
            if(!A)return true;
            if(!Step)
            {
                Pawn=A;Record(TEXT("GAME ")+W->GetMapName()+TEXT(" pawn=")+A->GetName());
                if(auto* H=PC->GetHUD())H->bShowHUD=false;
                PC->ConsoleCommand(TEXT("DisableAllScreenMessages"),false);
                PC->ConsoleCommand(TEXT("r.VSync 0"),false);
                PC->ConsoleCommand(TEXT("t.MaxFPS 42"),false);
                PC->ConsoleCommand(TEXT("r.ScreenPercentage 100"),false);
                PC->ConsoleCommand(TEXT("r.MotionBlurQuality 0"),false);
                After=Now+5.;Step=1;return true;
            }
            if(W->IsPaused()||PC->IsMoveInputIgnored())return true;
            Clock(W);
            if(!Prepare(W,A))return End(TEXT("missing furniture, player or tuning"));
            FApp::SetFixedDeltaTime(1./30.);FApp::SetUseFixedTimeStep(true);
            Place();Step=2;return true;
        }
        if(!Pawn.IsValid()||!PC.IsValid()||!Cam.IsValid()||!Rest.IsValid())return End(TEXT("actor unloaded"));
        if(Step==2)
        {
            PC->SetControlRotation(Aim());
            if(++Warm==24)Position();
            if(Warm<95)return true;
            if(Shot==0)
            {
                if(Warm>5400)return End(TEXT("character appearance timeout"));
                if(Warm%15==0)
                {
                    TInlineComponentArray<USkeletalMeshComponent*> Parts;
                    Pawn->GetComponents(Parts);
                    bool Ready=false;
                    for(auto* Z:Parts)if(auto* Sk=Z->GetSkeletalMeshAsset())
                    {
                        const FString N=Sk->GetName();
                        if(N.Contains(TEXT("Jason_head"),ESearchCase::IgnoreCase) && Z->IsVisible() && !Z->bHiddenInGame)
                            Ready=true;
                    }
                    ReadyFrames=Ready?ReadyFrames+15:0;
                    if(Warm%300==0||ReadyFrames==15)Record(FString::Printf(TEXT("Appearance %d at %d"),Ready,Warm));
                    if(Warm==1200)for(auto* Z:Parts) if(Z->GetSkeletalMeshAsset())Record(GetNameSafe(Z->GetSkeletalMeshAsset())+FString::Printf(TEXT(" vis=%d"),Z->IsVisible()));
                }
                if(ReadyFrames<105)return true;
            }
            Ray();
            Raw.Reset(IFileManager::Get().CreateFileWriter(*(Out/(FString(Title())+TEXT(".bgra")))));
            if(!Raw)return End(TEXT("writer"));
            Step=3;
        }
        const int32 Phase=RestPhase();
        if(LastPhase!=Phase)
        {
            Record(FString::Printf(TEXT("%s state=%d frame=%d time=%.3f pawn=%s"),Title(),Phase,Frames,PC->GetWorld()->GetTimeSeconds(),*Pawn->GetActorLocation().ToString()));
            LastPhase=Phase;
        }
        if(Frames==20&&Phase==0)
        {
            Ray();Press();
            if(!RestPhase())return End(TEXT("entry refused"));
        }
        if(Phase==3&&++Idle==64){Press();if(RestPhase()!=4)return End(TEXT("exit refused"));}
        if(Phase==0&&Idle>=64&&++ExitHold>=26)
        {
            Raw->Close();Raw.Reset();
            Record(FString::Printf(TEXT("%s complete %d"),Title(),Frames));
            if(++Shot>1)return End(TEXT("both motions"),true);
            PC->PlayerCameraManager->UnlockFOV();Place();Step=2;return true;
        }
        // Both R5 transitions, 64 frames at rest and 26 standing frames at 30 Hz.
        if(Frames>540||++LastRequest>575)return End(TEXT("frame timeout"));
        FScreenshotRequest::RequestScreenshot(Out/TEXT("frame.png"),false,false);
        return true;
    }
};
}
