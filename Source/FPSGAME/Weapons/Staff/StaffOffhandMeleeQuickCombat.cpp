#include "StaffOffhandMeleeComponent.h"
#include "StaffOffhandQuickMotion.h"
#include "StaffWeaponComponent.h"
#include "StaffChargeFlow.h"
#include "../Kukri/OffhandKukriComponent.h"
#include "../Kukri/OffhandKukriAuthoredPose.h"
#include "../Kukri/OffhandQuickTransition.h"
#include "../Kukri/KukriArmsMeshComponent.h"
#include "../Kukri/KukriOffhandDraw.h"
#include "../Kukri/OffhandAxeQuickMotion.h"
#include "../Kukri/OffhandQuickClearance.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"

bool UStaffOffhandMeleeComponent::CanQuickCombat() const
{
    return CanQuickCombat(false);
}

bool UStaffOffhandMeleeComponent::CanQuickCombat(bool Uppercut) const
{
    const bool RigReady=bDrawHatchet&&!Uppercut?HasNativeChop():StrikeArms&&StrikeArms->GetSkeletalMeshAsset();
    const auto* Staff=GetOwner()->FindComponentByClass<UStaffWeaponComponent>();
    return Staff&&Staff->HasMeleeMoveset()&&IsEquipped()&&!IsEquipping()&&!IsActionPresentationActive()&&
        RigReady&&Blade&&Blade->GetStaticMesh();
}

UOffhandKukriArmsMeshComponent::FCameraArmPose UStaffOffhandMeleeComponent::SampleLiveIdleCameraPose() const
{
    UOffhandKukriArmsMeshComponent::FCameraArmPose Out;
    if(!Arms||!Camera.IsValid()||!Arms->GetSkeletalMeshAsset())return Out;
    const FVector SavedLoc=Arms->GetRelativeLocation();
    if(Idle)
    {
        Arms->SetRelativeLocation(OffhandAxeQuickMotion::StaffOffset);
        OffhandAxeQuickMotion::Sample(*Arms,Idle,Age);
    }
    const int32 UpperIdx=Arms->GetBoneIndex(TEXT("upperarm_l"));
    const int32 LowerIdx=Arms->GetBoneIndex(TEXT("lowerarm_l"));
    const int32 HandIdx=Arms->GetBoneIndex(TEXT("hand_l"));
    if(UpperIdx!=INDEX_NONE&&LowerIdx!=INDEX_NONE&&HandIdx!=INDEX_NONE)
    {
        const FTransform CamToWorld=Camera->GetComponentTransform();
        const FTransform UpperCam=Arms->GetBoneTransform(UpperIdx).GetRelativeTransform(CamToWorld);
        const FTransform LowerCam=Arms->GetBoneTransform(LowerIdx).GetRelativeTransform(CamToWorld);
        const FTransform HandCam=Arms->GetBoneTransform(HandIdx).GetRelativeTransform(CamToWorld);
        Out.Shoulder=UpperCam.GetLocation();
        Out.Pole=LowerCam.GetLocation();
        Out.Wrist=HandCam.GetLocation();
        Out.Hand=HandCam.GetRotation().GetNormalized();
        Out.Clavicle=0.f;
        Out.ForwardGripWeight=1.f;
        Out.bValid=true;
    }
    if(Idle)Arms->SetRelativeLocation(SavedLoc);
    return Out;
}

bool UStaffOffhandMeleeComponent::UsesDirectQuickKukri() const
{
    if(bHatchetChopPresentation||bUpperPresentation||bShadowStepPresentation||bWhirlwindPresentation)return false;
    return bActionPresentation||(ActionReturnAge>=0.f&&bReturnFromStrike);
}

void UStaffOffhandMeleeComponent::CaptureActionEntry()
{
    if(const auto* Staff=GetOwner()->FindComponentByClass<UStaffWeaponComponent>())
    {
        ActionStaffEntry=Staff->ActionPoseInCamera();
        bActionEntryCharge=!Staff->IsPrimaryAttacking()&&StaffChargeFlow::UsesKeys(ActionStaffEntry);
    }
    QuickIdleEntry={};
    if(Arms&&Camera.IsValid()&&Arms->GetSkeletalMeshAsset())
    {
        QuickArmsEntryRelLoc=Arms->GetRelativeLocation();
        const int32 UpperIdx=Arms->GetBoneIndex(TEXT("upperarm_l"));
        const int32 LowerIdx=Arms->GetBoneIndex(TEXT("lowerarm_l"));
        const int32 HandIdx=Arms->GetBoneIndex(TEXT("hand_l"));
        if(UpperIdx!=INDEX_NONE&&LowerIdx!=INDEX_NONE&&HandIdx!=INDEX_NONE)
        {
            const FTransform CamToWorld=Camera->GetComponentTransform();
            QuickIdleEntry.Shoulder=Arms->GetBoneTransform(UpperIdx).GetRelativeTransform(CamToWorld).GetLocation();
            QuickIdleEntry.Pole=Arms->GetBoneTransform(LowerIdx).GetRelativeTransform(CamToWorld).GetLocation();
            const FTransform HandCam=Arms->GetBoneTransform(HandIdx).GetRelativeTransform(CamToWorld);
            QuickIdleEntry.Wrist=HandCam.GetLocation();
            QuickIdleEntry.Hand=HandCam.GetRotation().GetNormalized();
            QuickIdleEntry.Clavicle=0.f;
            QuickIdleEntry.ForwardGripWeight=1.f;
            QuickIdleEntry.bValid=true;
        }
        // Capture before the priority interrupt cancels consumables/casts (used by uppercut/shadowstep).
        Arms->CaptureEntry(StaffOffhandQuickMotion::Entry*.5f);
    }
}

void UStaffOffhandMeleeComponent::BeginActionPresentation(bool Uppercut,bool bUseHatchetChop)
{
    bUpperPresentation=Uppercut;
    bShadowStepPresentation=bShadowStepStage2Presentation=false;
    bHatchetChopPresentation=!Uppercut&&bUseHatchetChop;
    ActionLength=Uppercut?OffhandKukriUpper::Length:bHatchetChopPresentation?OffhandAxeQuickMotion::Length:OffhandKukriStrike::Length;
    bActionPresentation=true;ActionReturnAge=-1.f;ActionTime=-StaffOffhandQuickMotion::Entry;
    bQuickSupportReturn=false;
    bWasPresenting=true;
    if(StrikeArms){StrikeArms->bUseDirectPose=false;StrikeArms->ClearPoseBlend();}
    if(bHatchetChopPresentation)
    {
        ActionTime=0.f;
        Arms->ClearEntry();
        Arms->CaptureLeftEntry(OffhandQuickTransition::StaffAxeEntryBlend);
        Arms->bMirrorRightToLeft=false;
    }
}

void UStaffOffhandMeleeComponent::BeginShadowStepPresentation(bool bStage2)
{
    bUpperPresentation=false;
    bHatchetChopPresentation=false;
    bShadowStepPresentation=true;
    bShadowStepStage2Presentation=bStage2;
    ActionLength=bStage2?OffhandShadowStepMotion::Stage2Length:OffhandShadowStepMotion::Stage1Length;
    bActionPresentation=true;ActionReturnAge=-1.f;
    ActionTime=bStage2?0.f:-StaffOffhandQuickMotion::Entry;
    bQuickSupportReturn=false;
    bWasPresenting=true;
    if(StrikeArms){StrikeArms->bUseDirectPose=false;StrikeArms->ClearPoseBlend();}
}

bool UStaffOffhandMeleeComponent::UsesStrikeRig() const
{
    if(bHatchetChopPresentation)return false;
    if(bWhirlwindPresentation)return false;
    if(!bUpperPresentation&&!bShadowStepPresentation)
    {
        // Staff/Torch + Offhand Kukri quick melee transitions directly in-frame on StrikeArms
        // from exact live DualIdle -> left windup -> thrust -> exact live DualIdle (no -65 cm drop).
        if(bActionPresentation)return true;
        if(ActionReturnAge>=0.f)return bReturnFromStrike;
        return false;
    }
    if(ActionReturnAge>=0.f)return bReturnFromStrike&&ActionReturnAge<StaffOffhandQuickMotion::CancelReturn*.5f;
    return bActionPresentation&&StaffOffhandQuickMotion::StrikeRig(ActionTime,ActionLength);
}

bool UStaffOffhandMeleeComponent::QuickStaffClearance(FVector& Offset,FQuat& Rotation) const
{
    namespace M=StaffOffhandQuickMotion;
    if(ActionReturnAge>=0.f&&bQuickSupportReturn)
    {
        const float Return=M::Ease(0.f,M::CancelReturn,ActionReturnAge);
        Offset=QuickSupportReturnOffset*(1.f-Return);
        Rotation=FQuat::Slerp(QuickSupportReturnRotation,FQuat::Identity,Return).GetNormalized();
        return true;
    }
    if(!bActionPresentation||bUpperPresentation||bShadowStepPresentation||bWhirlwindPresentation)return false;
    const float Progress=bHatchetChopPresentation?ActionTime/ActionLength:
        (ActionTime+M::Entry)/(ActionLength+M::Entry+M::Return);
    const auto Pose=OffhandQuickClearance::Staff(Progress,bHatchetChopPresentation);
    Offset=Pose.Offset;
    Rotation=FRotator(Pose.Angles.X,Pose.Angles.Y,Pose.Angles.Z).Quaternion();
    return true;
}

FStaffCastPose UStaffOffhandMeleeComponent::ActionStaffPose(const FStaffCastPose& Carry) const
{
    namespace M=StaffOffhandQuickMotion;
    if(ActionReturnAge>=0.f)return StaffCastMotion::Blend(ActionStaffRecovery,Carry,M::Ease(0.f,M::CancelReturn,ActionReturnAge));
    if(!bActionPresentation&&!bWhirlwindPresentation)return Carry;
    const float Entry=bWhirlwindPresentation?M::Ease(0.f,FMath::Min(.18f,WhirlwindReady),WhirlwindTime):
        bHatchetChopPresentation?M::Ease(0.f,.16f,ActionTime):M::Ease(-M::Entry,.08f,ActionTime);
    FStaffCastPose Pose=StaffCastMotion::Blend(ActionStaffEntry,Carry,Entry);
    FVector QuickOffset;FQuat QuickTurn;
    if(QuickStaffClearance(QuickOffset,QuickTurn))
    {
        Pose.Contact.AddToTranslation(QuickOffset);
        Pose.Contact.SetRotation((QuickTurn*Pose.Contact.GetRotation()).GetNormalized());
        Pose.Shoulder+=QuickOffset*.12;Pose.Elbow+=QuickOffset*.50;
        return Pose;
    }
    const float Avoid=bWhirlwindPresentation?
        M::Ease(0.f,WhirlwindReady*.68f,WhirlwindTime)*(1.f-M::Ease(WhirlwindReady+WhirlwindSpin+WhirlwindRecover*.5f,
            WhirlwindReady+WhirlwindSpin+WhirlwindRecover,WhirlwindTime)):
        bShadowStepPresentation?M::ShadowStepEvade(bShadowStepStage2Presentation,ActionTime):
        M::UpperEvade(ActionTime);
    // The long staff clears the centre early: move the full arm/shaft together and tip the head outward.
    // This is deliberately independent of the donor pistol's 60 cm sideways gun-frame sweep.
    const FVector Offset=bWhirlwindPresentation?FVector(-12.f,32.f,-18.f):bShadowStepPresentation?FVector(-6.f,28.f,-10.f):bUpperPresentation?FVector(-6.f,30.f,-12.f):FVector(-4.f,26.f,-9.f);
    const FQuat Outward(FVector::ForwardVector,FMath::DegreesToRadians(bWhirlwindPresentation?-26.f:bShadowStepPresentation?-22.f:bUpperPresentation?-24.f:-18.f)*Avoid);
    Pose.Contact.AddToTranslation(Offset*Avoid);
    Pose.Contact.SetRotation((Outward*Pose.Contact.GetRotation()).GetNormalized());
    Pose.Shoulder+=Offset*Avoid;Pose.Elbow+=Offset*Avoid;
    return Pose;
}

void UStaffOffhandMeleeComponent::EndActionPresentation(bool Interrupted)
{
    if(!bActionPresentation)return;
    const bool DirectKukri=UsesDirectQuickKukri();
    if(Interrupted)
    {
        bQuickSupportReturn=QuickStaffClearance(QuickSupportReturnOffset,QuickSupportReturnRotation);
        if(const auto* Staff=GetOwner()->FindComponentByClass<UStaffWeaponComponent>())
            ActionStaffRecovery=ActionStaffPose(Staff->CarryPoseInCamera());
        bReturnFromStrike=UsesStrikeRig();
        if(DirectKukri&&StrikeArms)
            QuickCancelPose=StrikeArms->LastCameraPose();
        ReturnFromLower=(bHatchetChopPresentation||DirectKukri)?0.f:bReturnFromStrike?StaffOffhandQuickMotion::StrikeLower(ActionTime,ActionLength):StaffOffhandQuickMotion::NativeLower(ActionTime,ActionLength);
        ActionReturnAge=0.f;
    }
    else
    {
        ActionReturnAge=-1.f;bQuickSupportReturn=false;
        if(StrikeArms){StrikeArms->bUseDirectPose=false;StrikeArms->ClearPoseBlend();}
        if(!bHatchetChopPresentation)Arms->ClearEntry();
    }
    if(bHatchetChopPresentation)
    {
        // Always blend smoothly into Idle (even on normal end) so any residual clavicle/breathing delta vanishes.
        Arms->CaptureLeftEntry(Interrupted?OffhandQuickTransition::StaffAxeCancelBlend:OffhandQuickTransition::StaffAxeExitBlend);
        Arms->PlayAnimation(Idle,true);
        Arms->SetPlayRate(0.f);
        bHatchetChopPresentation=false;
    }
    bActionPresentation=false;
    bShadowStepPresentation=bShadowStepStage2Presentation=false;
}

FTransform UStaffOffhandMeleeComponent::SampleHatchetBlade(float Time)
{
    const float RelAlpha=OffhandQuickTransition::Quintic(FMath::Max(0.f,Time)/OffhandQuickTransition::StaffAxeEntryBlend);
    Arms->SetRelativeLocation(FMath::Lerp(QuickArmsEntryRelLoc,OffhandAxeQuickMotion::StaffOffset,RelAlpha));
    if(Time>=OffhandAxeQuickMotion::CarryStart)
    {
        Arms->ClearEntry();
        if(Time<OffhandAxeQuickMotion::CarryEnd)
        {
            // Both endpoints are sampled on this frame. Keeping the native
            // recovery moving avoids a freeze at the start of a static blend.
            OffhandAxeQuickMotion::Sample(*Arms,HatchetChop,Time*OffhandAxeQuickMotion::ClipRate);
            Arms->CaptureLeftEntry(1.f,(Time-OffhandAxeQuickMotion::CarryStart)/(OffhandAxeQuickMotion::CarryEnd-OffhandAxeQuickMotion::CarryStart));
        }
        OffhandAxeQuickMotion::Sample(*Arms,Idle,Age);
    }
    else OffhandAxeQuickMotion::Sample(*Arms,HatchetChop,Time*OffhandAxeQuickMotion::ClipRate);
    const FTransform Frame=BladeFit*OffhandAxeQuickMotion::BladeWorld(*Arms);
    Blade->SetRelativeTransform(BladeFit*KukriOffhandDraw::Grip());
    return Frame;
}

FTransform UStaffOffhandMeleeComponent::ActionBladeInCamera(float Time) const
{
    FVector Wrist,Shoulder,Pole;FQuat Hand;FTransform Frame;
    const float SampleTime=FMath::Clamp(Time,0.f,ActionLength);
    if(bShadowStepPresentation)
    {
        OffhandShadowStepMotion::SamplePose(bShadowStepStage2Presentation,SampleTime,Wrist,Hand,Shoulder,Pole,Frame);
        const FTransform WristFrame(Hand,StaffOffhandQuickMotion::DonorRightHandShadowStep(bShadowStepStage2Presentation,Time)+Wrist);
        const bool Forward=OffhandShadowStepMotion::UsesForwardGrip(bShadowStepStage2Presentation,SampleTime);
        const FTransform Grip=Forward?OffhandShadowStepMotion::KukriInHand:OffhandKukriPose::KukriInHand;
        return BladeFit*Grip*WristFrame;
    }
    if(bUpperPresentation)OffhandKukriUpper::SamplePose(SampleTime,Wrist,Hand,Shoulder,Pole,Frame);
    else OffhandQuickTransition::SampleStrikePose(SampleTime,Wrist,Hand,Shoulder,Pole,Frame);
    const FTransform WristFrame(Hand,StaffOffhandQuickMotion::DonorRightHand(Time,bUpperPresentation)+Wrist);
    const bool Forward=bUpperPresentation&&SampleTime>=OffhandKukriUpper::DigitsAt&&SampleTime<=OffhandKukriUpper::DigitsEnd;
    // Contact query and visible knife consume exactly the same authored frame, never last tick's socket.
    const FTransform Grip=Forward?OffhandKukriUpper::KukriInHand:OffhandKukriPose::KukriInHand;
    return BladeFit*Grip*WristFrame;
}

void UStaffOffhandMeleeComponent::SampleActionPose()
{
    namespace M=StaffOffhandQuickMotion;
    namespace Tr=OffhandQuickTransition;
    if(!Arms||!StrikeArms||!Blade||!Camera.IsValid())return;
    if(bHatchetChopPresentation&&bActionPresentation)
    {
        SampleHatchetBlade(ActionTime);
        return;
    }
    if(UsesDirectQuickKukri())
    {
        // Direct in-frame Staff/Torch + Offhand Kukri transition:
        //  1) [-Entry, +0.167 s]: C2 pull-back from live left-side DualIdle into the left windup apex,
        //     smoothly rolling the blade & fingers from forward grip to reverse thrust grip.
        //  2) [+0.167 s, +0.300 s]: 100% pure authored OffhandKukriStrike thrust, contact (0.250 s) & hold.
        //  3) [+0.300 s, Length+Return]: C1-continuous recovery straight back to live DualIdle,
        //     smoothly rolling back to forward grip without crossing right or dropping -65 cm off-screen.
        auto SampleAuthoredCameraPose=[](float T) -> UOffhandKukriArmsMeshComponent::FCameraArmPose
        {
            FVector Offset,Shoulder,Pole;FQuat Hand;FTransform Frame;
            const float Clamped=FMath::Clamp(T,0.f,OffhandKukriStrike::Length);
            Tr::SampleStrikePose(Clamped,Offset,Hand,Shoulder,Pole,Frame);
            UOffhandKukriArmsMeshComponent::FCameraArmPose P;
            P.Wrist=M::DonorRightHand(Clamped,false)+Offset;
            P.Hand=Hand.GetNormalized();
            P.Shoulder=Shoulder;
            P.Pole=Pole;
            P.Clavicle=Tr::SampleStrikeClavicle(Clamped);
            P.ForwardGripWeight=0.f;
            P.bValid=true;
            return P;
        };
        auto BlendCameraPose=[](const UOffhandKukriArmsMeshComponent::FCameraArmPose& A,
            const UOffhandKukriArmsMeshComponent::FCameraArmPose& B,float Alpha,float GripWeight)
            -> UOffhandKukriArmsMeshComponent::FCameraArmPose
        {
            UOffhandKukriArmsMeshComponent::FCameraArmPose P;
            P.Wrist=FMath::Lerp(A.Wrist,B.Wrist,Alpha);
            P.Shoulder=FMath::Lerp(A.Shoulder,B.Shoulder,Alpha);
            P.Pole=FMath::Lerp(A.Pole,B.Pole,Alpha);
            FQuat QA=A.Hand.GetNormalized(),QB=B.Hand.GetNormalized();
            if((QA|QB)<0.f)QB=QB*-1.f;
            P.Hand=FQuat::Slerp(QA,QB,Alpha).GetNormalized();
            P.Clavicle=FMath::Lerp(A.Clavicle,B.Clavicle,Alpha);
            P.ForwardGripWeight=FMath::Clamp(GripWeight,0.f,1.f);
            P.bValid=true;
            return P;
        };

        const auto LiveIdle=SampleLiveIdleCameraPose();
        const auto EntryPose=QuickIdleEntry.bValid?QuickIdleEntry:LiveIdle;
        UOffhandKukriArmsMeshComponent::FCameraArmPose Pose;
        if(ActionReturnAge>=0.f)
        {
            const float Alpha=Tr::Quintic(ActionReturnAge/M::CancelReturn);
            const auto From=QuickCancelPose.bValid?QuickCancelPose:EntryPose;
            const float GripW=FMath::Lerp(From.ForwardGripWeight,1.f,Alpha);
            Pose=BlendCameraPose(From,LiveIdle,Alpha,GripW);
        }
        else if(ActionTime<Tr::StaffKukriJoinAt)
        {
            const float U=FMath::Clamp((ActionTime+M::Entry)/(Tr::StaffKukriJoinAt+M::Entry),0.f,1.f);
            const float Alpha=Tr::Quintic(U);
            const float GripW=1.f-Tr::QuinticRange(.15f,.85f,U);
            const auto Join=SampleAuthoredCameraPose(Tr::StaffKukriJoinAt);
            Pose=BlendCameraPose(EntryPose,Join,Alpha,GripW);
        }
        else if(ActionTime<=Tr::StaffKukriLeaveAt)
        {
            Pose=SampleAuthoredCameraPose(ActionTime);
        }
        else
        {
            const float EndTime=ActionLength+M::Return;
            const float Span=FMath::Max(EndTime-Tr::StaffKukriLeaveAt,1e-4f);
            const float V=FMath::Clamp((ActionTime-Tr::StaffKukriLeaveAt)/Span,0.f,1.f);
            const auto Leave=SampleAuthoredCameraPose(Tr::StaffKukriLeaveAt);
            const auto Prev=SampleAuthoredCameraPose(Tr::StaffKukriLeaveAt-.008f);
            // Carry the gentle post-contact withdrawal velocity into a C1-smooth cubic return to DualIdle.
            const FVector WristVel=((Leave.Wrist-Prev.Wrist)/.008f).GetClampedToMaxSize(60.f);
            const FVector ShoulderVel=((Leave.Shoulder-Prev.Shoulder)/.008f).GetClampedToMaxSize(30.f);
            const FVector PoleVel=((Leave.Pole-Prev.Pole)/.008f).GetClampedToMaxSize(50.f);
            const float EaseV=Tr::Quintic(V);
            Pose.Wrist=FMath::CubicInterp(Leave.Wrist,WristVel*Span,LiveIdle.Wrist,FVector::ZeroVector,V);
            Pose.Shoulder=FMath::CubicInterp(Leave.Shoulder,ShoulderVel*Span,LiveIdle.Shoulder,FVector::ZeroVector,V);
            Pose.Pole=FMath::CubicInterp(Leave.Pole,PoleVel*Span,LiveIdle.Pole,FVector::ZeroVector,V);
            FQuat QA=Leave.Hand.GetNormalized(),QB=LiveIdle.Hand.GetNormalized();
            if((QA|QB)<0.f)QB=QB*-1.f;
            Pose.Hand=FQuat::Slerp(QA,QB,EaseV).GetNormalized();
            Pose.Clavicle=FMath::Lerp(Leave.Clavicle,0.f,EaseV);
            Pose.ForwardGripWeight=Tr::QuinticRange(.22f,.78f,V);
            Pose.bValid=true;
        }
        StrikeArms->bUseDirectPose=Pose.bValid;
        StrikeArms->DirectPose=Pose;
        StrikeArms->StrikeTime=-1.f;StrikeArms->UppercutTime=-1.f;StrikeArms->ShadowStepTime=-1.f;
        StrikeArms->PresentationOffset=FVector::ZeroVector;
        StrikeArms->TickAnimation(0.f,false);StrikeArms->RefreshBoneTransforms();
        FTransform HandFrame=StrikeArms->GetSocketTransform(TEXT("hand_l"));
        HandFrame.SetScale3D(FVector::OneVector);
        const FTransform Grip=Tr::KukriGripForWeight(Pose.ForwardGripWeight);
        Blade->SetWorldTransform(BladeFit*Grip*HandFrame);
        return;
    }
    if(StrikeArms)StrikeArms->bUseDirectPose=false;
    const bool Strike=UsesStrikeRig();
    float Lower=Strike?M::StrikeLower(ActionTime,ActionLength):M::NativeLower(ActionTime,ActionLength);
    if(ActionReturnAge>=0.f)
    {
        if(Strike)Lower=FMath::Lerp(ReturnFromLower,1.f,M::Ease(0.f,M::CancelReturn*.5f,ActionReturnAge));
        else if(bReturnFromStrike)Lower=1.f-M::Ease(M::CancelReturn*.5f,M::CancelReturn,ActionReturnAge);
        else Lower=ReturnFromLower*(1.f-M::Ease(0.f,M::CancelReturn,ActionReturnAge));
    }
    if(Strike)
    {
        const float Clamped=FMath::Clamp(ActionTime,0.f,ActionLength);
        StrikeArms->StrikeTime=(bUpperPresentation||bShadowStepPresentation)?-1.f:Clamped;
        StrikeArms->UppercutTime=bUpperPresentation?Clamped:-1.f;
        StrikeArms->ShadowStepTime=bShadowStepPresentation?Clamped:-1.f;
        StrikeArms->bShadowStepStage2=bShadowStepStage2Presentation;
        StrikeArms->RightHandInCamera=bShadowStepPresentation?
            M::DonorRightHandShadowStep(bShadowStepStage2Presentation,ActionTime):
            M::DonorRightHand(ActionTime,bUpperPresentation);
        const auto* OffhandCtrl=GetOwner()?GetOwner()->FindComponentByClass<UOffhandKukriComponent>():nullptr;
        const FVector Press=bShadowStepPresentation&&OffhandCtrl?OffhandCtrl->ShadowStepPressOffset():FVector::ZeroVector;
        StrikeArms->PresentationOffset=M::HiddenOffset*Lower+Press;
        StrikeArms->TickAnimation(0.f,false);StrikeArms->RefreshBoneTransforms();
        FTransform Frame=ActionBladeInCamera(ActionTime);Frame.AddToTranslation(M::HiddenOffset*Lower+Press);
        Blade->SetWorldTransform(Frame*Camera->GetComponentTransform());
    }
    else
    {
        // Freeze the idle phase across the action; return to that same native grasp without replaying Equip.
        Arms->SetRelativeLocation(FVector(2.f,-4.f,-1.f)+M::HiddenOffset*Lower);
        Arms->SetPosition(Age,false);Arms->TickAnimation(0.f,false);Arms->RefreshBoneTransforms();
        Blade->SetRelativeTransform(BladeFit*KukriOffhandDraw::Grip());
    }
}
