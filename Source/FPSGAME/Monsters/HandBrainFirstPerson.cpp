#include "HandBrainEffects.h"
#include "HandBrainMonster.h"
#include "HandBrainFearComponent.h"
#include "FPSCombatHealthComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "Camera/CameraComponent.h"
#include "Camera/CameraTypes.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace HandBrainFirstPerson
{
    constexpr int32 Rate=120;
    constexpr int32 SampleCount=257;
    constexpr float ReferenceAspect=16.f/9.f;

    FHandBrainEyePose BlendPose(const FHandBrainEyePose& A,const FHandBrainEyePose& B,float W)
    {
        FHandBrainEyePose Result;
        Result.Offset=FMath::Lerp(A.Offset,B.Offset,W);
        Result.Angles=FQuat::Slerp(A.Angles.Quaternion(),B.Angles.Quaternion(),W).Rotator();
        Result.Curl=FMath::Lerp(A.Curl,B.Curl,W);
        Result.Alpha=FMath::Lerp(A.Alpha,B.Alpha,W);
        Result.Flash=FMath::Lerp(A.Flash,B.Flash,W);
        return Result;
    }

    FQuat GunRotation(float Kick)
    {
        const FQuat Rest=FRotator(0.,-90.,0.).Quaternion();
        return FRotator(-3.*Kick,-90.,.6*Kick).Quaternion()*Rest.Inverse();
    }
}

bool UHandBrainEffectSet::SampleGrip(float Seconds,FHandBrainEyeFrame& Frame,bool Escaping) const
{
    using namespace HandBrainFirstPerson;
    const auto& Samples=Escaping?EscapeFrames:GripFrames;
    if(!ViewGrip||!Fingers||Samples.Num()!=SampleCount||!FMath::IsFinite(Seconds))return false;
    const float Position=FMath::Clamp(Seconds*Rate,0.f,float(SampleCount-1));
    const int32 I=FMath::Min(FMath::FloorToInt(Position),SampleCount-2);
    const auto& A=Samples[I];
    const auto& B=Samples[I+1];
    const float W=Position-I;
    Frame.Left=BlendPose(A.Left,B.Left,W);
    Frame.Right=BlendPose(A.Right,B.Right,W);
    Frame.Pull=FMath::Lerp(A.Pull,B.Pull,W);
    Frame.Tilt=FMath::Lerp(A.Tilt,B.Tilt,W);
    Frame.VerticalFov=FMath::Lerp(A.VerticalFov,B.VerticalFov,W);
    Frame.Shade=FMath::Lerp(A.Shade,B.Shade,W);
    Frame.Kick=FMath::Lerp(A.Kick,B.Kick,W);
    return true;
}

bool UHandBrainEyeView::Eligible(const APawn* Pawn)
{
    if(!IsValid(Pawn)||!Pawn->IsLocallyControlled())return false;
    auto* PC=Cast<APlayerController>(Pawn->GetController());
    if(!PC||!PC->IsLocalController()||PC->GetViewTarget()!=Pawn)return false;
    const auto* Body=Pawn->FindComponentByClass<UFPSPlayerBodyComponent>();
    const auto* Life=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    return Body&&!Body->IsThirdPersonViewEnabled()&&!Body->IsWorkstationIdle()&&
        (!Life||!Life->IsDead())&&!UPlayerKnockdownComponent::IsKnockedDown(Pawn)&&
        !UFPSFurnitureRestComponent::IsResting(Pawn);
}

void UHandBrainEyeView::Restore()
{
    if(auto* Camera=Mounted.Get())
    {
        // Do not overwrite another camera layer that took ownership since Mount.
        const auto Current=Camera->GetRelativeTransform();
        if(Current.GetLocation().Equals(After.GetLocation(),.001))
            Camera->SetRelativeLocation(Before.GetLocation());
        if(Current.GetRotation().Equals(After.GetRotation(),.00001))
            Camera->SetRelativeRotation(Before.GetRotation());
    }
    Mounted.Reset();
    Weight=AppliedKick=0.f;
}

void UHandBrainEyeView::Clear(UHandBrainEffects* Sender)
{
    if(Source.IsValid()&&Source.Get()!=Sender)return;
    Ready=Confirmed=false;
    Source.Reset();
    Restore();
}

void UHandBrainEyeView::EndPlay(const EEndPlayReason::Type Reason)
{
    Restore();
    Super::EndPlay(Reason);
}

void UHandBrainEyeView::Mount(UCameraComponent& Camera,float Scale,float Ads)
{
    if(!Ready||!Source.IsValid()||!Eligible(Cast<APawn>(GetOwner())))return;
    ApplyMount(Camera,Scale,Ads);
}

void UHandBrainEyeView::ApplyMount(UCameraComponent& Camera,float Scale,float Ads)
{
    using namespace HandBrainFirstPerson;
    // At the project default motion setting the authored take plays 1:1.
    // Keep the optic aligned when zoomed, and honour disabled camera motion.
    Weight=FMath::Clamp(Scale/.45f,0.f,1.f)*(1.f-FMath::Clamp(Ads,0.f,1.f));
    if(!Confirmed||Weight<=0.f)return;
    Before=Camera.GetRelativeTransform();
    const FQuat Base=Camera.GetComponentQuat();
    const FVector Eye=Camera.GetComponentLocation();
    const FRotator Yaw(0.,Base.Rotator().Yaw,0.);
    const FVector Shift=Yaw.RotateVector(Sample.Pull)*Weight;
    FVector Target=Eye+Shift;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(HandBrainCamera),false,GetOwner());
    FHitResult Hit;
    if(!Shift.IsNearlyZero()&&Camera.GetWorld()->SweepSingleByChannel(Hit,Eye,Target,FQuat::Identity,
        ECC_Camera,FCollisionShape::MakeSphere(5.f),Params))
        Target=FMath::Lerp(Eye,Target,FMath::Max(0.f,Hit.Time-.025f));
    // The attached first-person rig rides the pull. The optical view removes
    // the extra weapon dip below. Neither control rotation nor input is saved.
    AppliedKick=Sample.Kick*Weight;
    const FQuat Turn=Base*FQuat::Slerp(FQuat::Identity,Sample.Tilt.Quaternion(),Weight);
    Camera.SetWorldLocationAndRotation(Target-FVector::UpVector*(1.4*AppliedKick),Turn*GunRotation(AppliedKick));
    Mounted=&Camera;
    After=Camera.GetRelativeTransform();
}

void UHandBrainEyeView::Overlay(FMinimalViewInfo& View) const
{
    using namespace HandBrainFirstPerson;
    if(!Ready||!Source.IsValid())return;
    if(Mounted.IsValid())
    {
        View.Location+=FVector::UpVector*(1.4*AppliedKick);
        View.Rotation=(View.Rotation.Quaternion()*GunRotation(AppliedKick).Inverse()).Rotator();
    }
    // Scale the current lens, including custom FOV, instead of setting a
    // persistent field of view on either the camera or its manager.
    const float Ratio=FMath::Tan(FMath::DegreesToRadians(Sample.VerticalFov*.5f))/
        FMath::Tan(FMath::DegreesToRadians(37.5f));
    View.FOV=FMath::RadiansToDegrees(2.f*FMath::Atan(FMath::Tan(FMath::DegreesToRadians(.5f*View.FOV))*
        FMath::Lerp(1.f,Ratio,Weight)));
    const float Shade=Sample.Shade;
    if(Shade<=.001f)return;
    auto& PP=View.PostProcessSettings;
    PP.bOverride_VignetteIntensity=true;
    PP.VignetteIntensity=FMath::Max(PP.VignetteIntensity,.32f+.67f*Shade);
    PP.bOverride_SceneFringeIntensity=true;
    PP.SceneFringeIntensity=FMath::Max(PP.SceneFringeIntensity,1.15f*Shade*Weight);
    PP.bOverride_ColorSaturation=true;
    PP.ColorSaturation.W*=1.f-.22f*Shade;
    PP.bOverride_ColorGain=true;
    PP.ColorGain.X*=1.f+.11f*Shade;
    PP.ColorGain.Y*=1.f-.13f*Shade;
    PP.ColorGain.Z*=1.f-.10f*Shade;
    View.PostProcessBlendWeight=1.f;
}

void UHandBrainEffects::ClearView()
{
    if(auto* Layer=EyeLayer.Get())Layer->Clear(this);
    EyeLayer.Reset();
    LastWarning=-1;
    LastWarningTime=-1.f;
    SawLease=WasCaught=false;
}

void UHandBrainEffects::EndPlay(const EEndPlayReason::Type Reason)
{
    ClearView();
    Super::EndPlay(Reason);
}

void UHandBrainEffects::PresentGrip(APawn* Viewer,const FVector& Eye,const FRotator& Aim,
    float VerticalFOV,float Aspect,int32 Local,bool Locked,bool Review)
{
    using namespace HandBrainFirstPerson;
    const auto* H=CastChecked<AHandBrainMonster>(GetOwner());
    const auto* Assets=H->SpectralAssets.Get();
    const float T=H->StateSeconds;
    if(EyeLayer.IsValid()&&EyeLayer->GetOwner()!=Viewer)ClearView();
    if(Local>=0)
    {
        if(LastWarning!=Local)WasCaught=SawLease=false;
        LastWarning=Local;
        LastWarningTime=T;
    }
    if(LastWarning<0)return;
    // R9 starts entering from behind at .35. Keep that entrance when
    // the floor warning opens later, easing back to 1x before contact.
    const auto GripCursor=[](float Age)
    {
        if(Age<.60f)return .35f+1.5f*(Age-HandBrainSeal::Reveal);
        if(Age>=.80f)return Age;
        return FMath::CubicInterp(.50f,.30f,.80f,.20f,(Age-.60f)/.20f);
    };
    const float Cursor=GripCursor(T);
    const float LeftAt=GripCursor(LastWarningTime);
    if(Locked)
    {
        const bool Bound=Review||UHandBrainGripLease::Restrains(Viewer);
        if(SawLease&&!Bound&&Cursor<1.76f){InterruptedAt=T;ClearView();return;}
        SawLease|=Bound;
        WasCaught=true;
    }
    if(WasCaught&&!Locked&&Cursor<1.76f){InterruptedAt=T;ClearView();return;}
    if(Cursor>=2.035f){ClearView();return;}
    const bool Escaping=Local<0&&!WasCaught;
    const float Leaving=FMath::Max(0.f,T-LastWarningTime);
    if(Escaping&&Leaving>.23f){ClearView();return;}
    FHandBrainEyeFrame Frame;
    const float Time=WasCaught?Cursor:FMath::Min(Cursor,.992f);
    if(!Assets->SampleGrip(Time,Frame)){ClearView();return;}
    if(Escaping)
    {
        // An arbitrary exit must start where the player's hands were, not
        // snap to the authored example's fixed step-out time.
        FHandBrainEyeFrame Exit;
        if(!Assets->SampleGrip(.735f+Leaving,Exit,true)){ClearView();return;}
        const float W=FMath::SmoothStep(0.f,.11f,Leaving);
        Assets->SampleGrip(FMath::Min(.992f,LeftAt),Frame);
        const float Opacity=1.f-FMath::SmoothStep(.025f,.205f,Leaving);
        for(int32 J=0;J<2;++J)
        {
            auto& P=J?Frame.Right:Frame.Left;
            const float Initial=P.Alpha;
            P=BlendPose(P,J?Exit.Right:Exit.Left,W);
            P.Alpha=FMath::Min(Initial,P.Alpha)*Opacity;
        }
        Frame.Shade*=Opacity;
    }
    if(!Review)
    {
        auto* Layer=Viewer->FindComponentByClass<UHandBrainEyeView>();
        if(!Layer)
        {
            Layer=NewObject<UHandBrainEyeView>(Viewer,NAME_None,RF_Transient);
            Layer->RegisterComponent();
        }
        // A second caster's warning must never stack with an active hold.
        if(Layer->Source.IsValid()&&Layer->Source.Get()!=this&&
            (Layer->Confirmed||!WasCaught))return;
        EyeLayer=Layer;
        Layer->Source=this;
        Layer->Sample=Frame;
        Layer->Confirmed=WasCaught;
        Layer->Ready=true;
    }
    const float Tangent=FMath::Tan(FMath::DegreesToRadians(FMath::Clamp(VerticalFOV,5.f,130.f)*.5f));
    const float Reference=FMath::Tan(FMath::DegreesToRadians(Frame.VerticalFov*.5f));
    const double Scale=FMath::Clamp(Tangent/Reference,.05f,1.6f);
    const double Width=FMath::Clamp(Aspect/ReferenceAspect,.5f,1.9f);
    const FQuat ViewRotation=Aim.Quaternion();
    for(int32 J=0;J<2;++J)
    {
        const auto& P=J?Frame.Right:Frame.Left;
        if(P.Alpha<=.002f)continue;
        FVector Offset=P.Offset;
        Offset.Y*=Width*Scale;
        Offset.Z*=Scale;
        const double Size=.559*Scale*FMath::Min(Width,1.);
        const FQuat Orientation=ViewRotation*P.Angles.Quaternion();
        const FTransform Pose(Orientation,Eye+ViewRotation.RotateVector(Offset),FVector(J?Size:-Size,Size,Size));
        const int32 Slot=2+J;
        Ghost(Slot,Pose,P.Curl,P.Alpha,P.Flash,true);
        if(!GhostMaterials.IsValidIndex(Slot)||!GhostMaterials[Slot])continue;
        auto* MID=GhostMaterials[Slot].Get();
        const FVector Sleeve=(-Orientation.GetUpVector()*32.+ViewRotation.GetRightVector()*(J?32.:-32.)
            -ViewRotation.GetUpVector()*14.-ViewRotation.GetForwardVector()*14.)*Scale;
        MID->SetVectorParameterValue(TEXT("Sleeve"),FLinearColor(Sleeve.X,Sleeve.Y,Sleeve.Z,0.f));
        MID->SetScalarParameterValue(TEXT("TimeView"),Cursor+.21f*J);
    }
}
