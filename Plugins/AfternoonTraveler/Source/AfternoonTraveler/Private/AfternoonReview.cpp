// Developer photography runs only in a separate uncooked -game process with a scratch profile.
#include "AfternoonVisitor.h"
#if WITH_EDITOR
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ShaderCompiler.h"

namespace
{
struct FAfternoonSession
{
    TWeakObjectPtr<AAfternoonVisitor> Subject;
    TWeakObjectPtr<ACameraActor> Camera;
    TWeakObjectPtr<USceneCaptureComponent2D> Capture;
    FString Out;
    int32 Frame=-1;
    bool bShort=false;

    // The fitting pass consumes real component-space bone transforms, including
    // the asymmetric greeting, rather than an unrelated animation sample.
    void RecordFit(AAfternoonVisitor* Guest)
    {
        auto* Body=Guest->Outfit.Get();
        const auto& Ref=Body->GetSkeletalMeshAsset()->GetRefSkeleton();
        const auto& Satchel=Guest->GetCarrySample();
        FString Sample=FString::Printf(TEXT("%d,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f\n"),Frame,
            Satchel.Shift.X,Satchel.Shift.Y,Satchel.Shift.Z,Satchel.Lean.X,Satchel.Lean.Y,Satchel.Lean.Z);
        const auto& Transforms=Body->GetComponentSpaceTransforms();
        for (int32 K=0;K<Ref.GetNum() && K<Transforms.Num();++K)
        {
            FTransform ComponentRef=FTransform::Identity;
            for (int32 J=K;J>=0;J=Ref.GetParentIndex(J)) ComponentRef=ComponentRef*Ref.GetRefBonePose()[J];
            const FTransform Q=ComponentRef.Inverse()*Transforms[K];
            const FQuat R=Q.GetRotation();
            const FVector X=Q.GetTranslation();
            Sample+=FString::Printf(TEXT("%s,%.9f,%.9f,%.9f,%.9f,%.7f,%.7f,%.7f\n"),
                *Ref.GetBoneName(K).ToString(),R.X,R.Y,R.Z,R.W,X.X,X.Y,X.Z);
        }
        FFileHelper::SaveStringToFile(Sample,*(Out/FString::Printf(TEXT("pose_%03d.csv"),Frame)),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
    }

    bool Start(AAfternoonVisitor* Person)
    {
        if (!FParse::Value(FCommandLine::Get(),TEXT("AfternoonDir="),Out) || Out.IsEmpty()
            || Out.Contains(TEXT("..")) || !FParse::Param(FCommandLine::Get(),TEXT("RenderOffscreen"))
            || !FParse::Param(FCommandLine::Get(),TEXT("SkipStartupMenu"))) return false;
        IFileManager::Get().MakeDirectory(*Out,true);
        bShort=FParse::Param(FCommandLine::Get(),TEXT("AfternoonStills"));
        Subject=Person;
        Camera=Person->GetWorld()->SpawnActor<ACameraActor>();
        if (!Camera.IsValid()) return false;
        auto* C=NewObject<USceneCaptureComponent2D>(Camera.Get());
        Camera->AddInstanceComponent(C);
        C->SetupAttachment(Camera->GetRootComponent());
        UTextureRenderTarget2D* RT=NewObject<UTextureRenderTarget2D>(C);
        RT->ClearColor=FLinearColor::Black;
        RT->InitCustomFormat(960,960,PF_B8G8R8A8,false);
        RT->UpdateResourceImmediate(true);
        C->TextureTarget=RT;
        C->CaptureSource=ESceneCaptureSource::SCS_FinalColorLDR;
        C->bCaptureEveryFrame=true;
        C->bCaptureOnMovement=false;
        C->bAlwaysPersistRenderingState=true;
        C->PostProcessSettings.bOverride_MotionBlurAmount=true;
        C->PostProcessSettings.MotionBlurAmount=0.f;
        C->RegisterComponent();
        Capture=C;
        FApp::SetFixedDeltaTime(1.0/24.0);
        FApp::SetUseFixedTimeStep(true);
        GEngine->FixedFrameRate=24.f;
        GEngine->bUseFixedFrameRate=true;
        return true;
    }
    void View(double Yaw,double Dist,double Height,double Target,double Fov)
    {
        auto* Person=Subject.Get();
        const FVector Focus=Person->GetActorLocation()+FVector(0,0,Target)+Person->GetActorForwardVector()*(Target>145.?14.:4.);
        const FVector Eye=Person->GetActorLocation()+FRotator(0.,Person->GetActorRotation().Yaw+Yaw,0.).Vector()*Dist+FVector(0,0,Height);
        Camera->SetActorLocationAndRotation(Eye,(Focus-Eye).Rotation());
        Camera->GetCameraComponent()->SetFieldOfView(Fov);
        Capture->FOVAngle=Fov;
        Capture->bCameraCutThisFrame=true;
    }
    bool Write(const FString& Stem)
    {
        TArray<FColor> Pixels;
        auto* Target=Capture->TextureTarget.Get();
        if (!Target || !Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels) || Pixels.Num()!=960*960) return false;
        for (FColor& C:Pixels) C.A=255;
        TArray64<uint8> Encoded;
        FImageUtils::PNGCompressImageArray(960,960,Pixels,Encoded);
        return FFileHelper::SaveArrayToFile(Encoded,*(Out/(Stem+TEXT(".png"))));
    }
    bool Advance(AAfternoonVisitor* Guest)
    {
        auto* PC=Guest->GetWorld()->GetFirstPlayerController();
        if (!PC || !PC->GetPawn() || Guest->GetWorld()->GetTimeSeconds()<2.0) return true;
        if (Frame<0 && GShaderCompilingManager && GShaderCompilingManager->IsCompiling()) return true;
        if (!Subject.IsValid() && !Start(Guest)) return false;
        if (!Camera.IsValid() || !Capture.IsValid()) return false;
        if (Frame==-1)
        {
            View(-14.,302.,121.,91.,42.);
            PC->SetViewTarget(Camera.Get());
            Guest->ShowWeather(EAfternoonSky::Calm,8.f);
            UE_LOG(LogTemp,Display,TEXT("AFTERNOON_REVIEW start pawn=%s visitor=%s"),*PC->GetPawn()->GetActorLocation().ToString(),*Guest->GetActorLocation().ToString());
        }
        ++Frame;
        if (Frame<48) return true;
        if ((Frame>=64 && Frame<184 && Frame%4==0) || Frame==410 || Frame==432 || Frame==456) RecordFit(Guest);
        if (Frame==48)
        {
            if (!Write(TEXT("full"))) return false;
            View(-12.,196.,154.,127.,38.);
        }
        if (Frame==66) Guest->ShowWeather(EAfternoonSky::Wonder,3.f);
        if (Frame==94)
        {
            // Approach with the scratch pawn. The production range check triggers the greeting.
            APawn* Pawn=PC->GetPawn();
            FVector Close=Guest->GetActorLocation()+Guest->GetActorForwardVector()*244.;
            Close.Z=Pawn->GetActorLocation().Z;
            Pawn->SetActorLocation(Close,false,nullptr,ETeleportType::TeleportPhysics);
            UE_LOG(LogTemp,Display,TEXT("AFTERNOON_REVIEW approach distance %.1f"),FVector::Dist2D(Pawn->GetActorLocation(),Guest->GetActorLocation()));
        }
        if (Frame>=64 && Frame<184)
        {
            const auto& Sample=Guest->GetCarrySample();
            if ((Frame-64)%10==0)
                UE_LOG(LogTemp,Display,TEXT("AFTERNOON_FIT %d shift=%s lean=%s slack=%.3f,%.3f"),
                    Frame-64,*Sample.Shift.ToString(),*Sample.Lean.ToString(),Sample.Slack[0],Sample.Slack[1]);
            UE_LOG(LogTemp,Display,TEXT("AFTERNOON_CARRY frame=%d travel=%.4f tilt=%.3f extension=%.4f gap=%.4f"),
                Frame-64,Sample.Travel,Sample.Angle,Sample.Draw,Sample.Gap);
            if (!bShort && !Write(FString::Printf(TEXT("motion_%03d"),Frame-64))) return false;
            if (Frame==90 && !Write(TEXT("tilt"))) return false;
            if (Frame==120 && !Write(TEXT("greeting")))return false;
            if (Frame%12==0)
            {
                auto* Body=Guest->Outfit.Get();
                UE_LOG(LogTemp,Display,TEXT("AFTERNOON_REVIEW frame=%d hood=%d body=%d time=%.2f head=%s hand=%s"),
                    Frame-64,Guest->Hood->GetPredictedLODLevel(),Body->GetPredictedLODLevel(),Guest->WaveTime,
                    *Body->GetSocketLocation(TEXT("head")).ToString(),*Body->GetSocketLocation(TEXT("hand_r")).ToString());
            }
        }
        if (Frame==184) View(-14.,116.,160.,153.,27.);
        constexpr EAfternoonSky States[]={EAfternoonSky::Calm,EAfternoonSky::Joy,EAfternoonSky::Sadness,EAfternoonSky::Wonder,EAfternoonSky::Anger};
        const TCHAR* Labels[]={TEXT("calm"),TEXT("joy"),TEXT("rain"),TEXT("aurora"),TEXT("storm")};
        if (Frame>=184 && Frame<334)
        {
            const int32 Segment=(Frame-184)/30;
            if ((Frame-184)%30==0) Guest->ShowWeather(States[Segment],3.f);
            if ((Frame-184)%30==29 && !Write(Labels[Segment])) return false;
        }
        if (Frame==334)
        {
            Guest->ShowWeather(EAfternoonSky::Calm,6.f);
            View(70.,149.,159.,151.,28.);
        }
        if (Frame==362 && !Write(TEXT("side"))) return false;
        if (Frame==363) View(-38.,510.,178.,98.,54.);
        if (Frame==388) { if (!Write(TEXT("plaza"))) return false; Capture->HideActorComponents(PC->GetPawn()); View(-39.,153.,112.,98.,30.); }
        if (Frame==410) { if (!Write(TEXT("strap"))) return false; View(-108.,182.,117.,105.,34.); }
        if (Frame==432) { if (!Write(TEXT("rings"))) return false; View(166.,191.,124.,100.,42.); }
        if (Frame==456)
        {
            if (!Write(TEXT("back")))return false;
            UE_LOG(LogTemp,Display,TEXT("AFTERNOON_REVIEW complete %s"),*Out);
            FPlatformMisc::RequestExitWithStatus(false,0);
        }
        return true;
    }
};
}

void AAfternoonVisitor::ReviewTick()
{
    static FAfternoonSession Session;
    if (!Session.Advance(this))
    {
        bReview=false;
        UE_LOG(LogTemp,Error,TEXT("AFTERNOON_REVIEW capture failed"));
        FPlatformMisc::RequestExitWithStatus(false,6);
    }
}
#endif
