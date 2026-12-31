#include "QuadrupedAnimationTemplate.h"
#include "ForestWolfHeadAimNode.h"
#include "ForestWolfMonster.h"
#include "GrizzlyReactionSet.h"
#include "GrizzlyBearMonster.h"
#include "GrizzlyHindStepNode.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimNodes/AnimNode_PoseSnapshot.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "AnimNodes/AnimNode_TwoWayBlend.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/AnimNodeSpaceConversions.h"
#include "LurkerM08AnimInstance.h"
#include "LurkerM08ContactNode.h"
#include "LurkerM08Monster.h"
#include "BellowSacLobber.h"
#include "BellowGroundingNode.h"

UAnimSequence* UQuadrupedAnimationSet::FindSequence(FName Name) const
{
    const FQuadrupedTemplateAction* Entry = FindAction(Name);
    return Entry ? Entry->Sequence.Get() : nullptr;
}

struct FQuadrupedTemplateProxy : FAnimInstanceProxy
{
    FAnimNode_SequenceEvaluator_Standalone Idle, Walk, Trot, Run, Action;
    FAnimNode_SequenceEvaluator_Standalone WalkLeft, WalkRight, RunLeft, RunRight;
    FAnimNode_SequenceEvaluator_Standalone TurnPlaceLeft, TurnPlaceRight;
    FAnimNode_TwoWayBlend TurnPlaceSide, IdleOrTurn;
    FAnimNode_TwoWayBlend WalkSide, WalkHeading, WalkTrot, RunSide, RunHeading;
    FAnimNode_TwoWayBlend Gaits, Locomotion, Selection, Transition;
    FAnimNode_PoseSnapshot Previous;
    FAnimNode_ConvertLocalToComponentSpace M08ToComponent;
    FLurkerM08ContactNode M08Contact;
    FAnimNode_ConvertComponentToLocalSpace M08ToLocal;
    bool bM08 = false;
    FAnimNode_ConvertLocalToComponentSpace BellowToComponent;
    FBellowGroundingNode BellowGrounding;
    FAnimNode_ConvertComponentToLocalSpace BellowToLocal;
    bool bBellow = false;
    struct FGrizzlyLayer
    {
        FAnimNode_ConvertLocalToComponentSpace ToComponent;
        FGrizzlyHindStepNode Steps;
        FAnimNode_ConvertComponentToLocalSpace ToLocal;
    };
    TUniquePtr<FGrizzlyLayer> Grizzly;
    struct FForestWolfAimLayer
    {
        FAnimNode_ConvertLocalToComponentSpace ToComponent;
        FForestWolfHeadAimNode HeadAim;
        FAnimNode_ConvertComponentToLocalSpace ToLocal;
    };
    TUniquePtr<FForestWolfAimLayer> ForestWolfAim;

    explicit FQuadrupedTemplateProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance)
    {
        Previous.Mode = ESnapshotSourceMode::SnapshotPin;
        TurnPlaceSide.A.SetLinkNode(&TurnPlaceLeft); TurnPlaceSide.B.SetLinkNode(&TurnPlaceRight);
        IdleOrTurn.A.SetLinkNode(&Idle); IdleOrTurn.B.SetLinkNode(&TurnPlaceSide);
        WalkSide.A.SetLinkNode(&WalkLeft); WalkSide.B.SetLinkNode(&WalkRight);
        RunSide.A.SetLinkNode(&RunLeft); RunSide.B.SetLinkNode(&RunRight);
        WalkHeading.A.SetLinkNode(&Walk); WalkHeading.B.SetLinkNode(&WalkSide);
        WalkTrot.A.SetLinkNode(&WalkHeading); WalkTrot.B.SetLinkNode(&Trot);
        RunHeading.A.SetLinkNode(&Run); RunHeading.B.SetLinkNode(&RunSide);
        Gaits.A.SetLinkNode(&WalkTrot); Gaits.B.SetLinkNode(&RunHeading);
        Locomotion.A.SetLinkNode(&IdleOrTurn); Locomotion.B.SetLinkNode(&Gaits);
        Selection.A.SetLinkNode(&Locomotion); Selection.B.SetLinkNode(&Action);
        Transition.A.SetLinkNode(&Previous); Transition.B.SetLinkNode(&Selection);
        bM08 = Instance->IsA<ULurkerM08AnimInstance>();
        if (bM08)
        {
            M08ToComponent.LocalPose.SetLinkNode(&Selection);
            M08Contact.ComponentPose.SetLinkNode(&M08ToComponent);
            M08ToLocal.ComponentPose.SetLinkNode(&M08Contact);
            // Snapshots already contain contact correction. Blend them after
            // the new pose has been corrected, never apply support twice.
            Transition.B.SetLinkNode(&M08ToLocal);
        }
        // Class defaults are outered to the script package and have no owning mesh.
        const auto* OwnerMesh = Cast<USkeletalMeshComponent>(Instance->GetOuter());
        if (OwnerMesh && Cast<AGrizzlyBearMonster>(OwnerMesh->GetOwner()))
        {
            Grizzly=MakeUnique<FGrizzlyLayer>();
            Grizzly->ToComponent.LocalPose.SetLinkNode(&Selection);
            Grizzly->Steps.ComponentPose.SetLinkNode(&Grizzly->ToComponent);
            Grizzly->ToLocal.ComponentPose.SetLinkNode(&Grizzly->Steps);
            // Correct the incoming pose only. Previous is already planted.
            Transition.B.SetLinkNode(&Grizzly->ToLocal);
        }
        if (OwnerMesh && Cast<AForestWolfMonster>(OwnerMesh->GetOwner()))
        {
            ForestWolfAim = MakeUnique<FForestWolfAimLayer>();
            ForestWolfAim->ToComponent.LocalPose.SetLinkNode(&Selection);
            ForestWolfAim->HeadAim.ComponentPose.SetLinkNode(&ForestWolfAim->ToComponent);
            ForestWolfAim->ToLocal.ComponentPose.SetLinkNode(&ForestWolfAim->HeadAim);
            // Apply runtime camera-aim only to incoming pose; Previous snapshot already contains aim.
            Transition.B.SetLinkNode(&ForestWolfAim->ToLocal);
        }
        bBellow = Cast<ABellowSacLobber>(OwnerMesh ? OwnerMesh->GetOwner() : nullptr) != nullptr;
        if (bBellow)
        {
            BellowToComponent.LocalPose.SetLinkNode(&Selection);
            BellowGrounding.ComponentPose.SetLinkNode(&BellowToComponent);
            BellowToLocal.ComponentPose.SetLinkNode(&BellowGrounding);
            // Previous snapshots already include grounding, as with the M-10 branch.
            Transition.B.SetLinkNode(&BellowToLocal);
        }
    }
    virtual FAnimNode_Base* GetCustomRootNode() override { return &Transition; }
    virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override
    {
        Nodes.Append({&Idle, &Walk, &Trot, &Run, &Action, &WalkLeft, &WalkRight, &RunLeft, &RunRight,
            &TurnPlaceLeft, &TurnPlaceRight, &TurnPlaceSide, &IdleOrTurn,
            &WalkSide, &WalkHeading, &WalkTrot, &RunSide, &RunHeading, &Gaits, &Locomotion, &Selection, &Previous, &Transition});
        if (bM08) Nodes.Append({&M08ToComponent, &M08Contact, &M08ToLocal});
        if (bBellow) Nodes.Append({&BellowToComponent, &BellowGrounding, &BellowToLocal});
        if (Grizzly) Nodes.Append({&Grizzly->ToComponent, &Grizzly->Steps, &Grizzly->ToLocal});
        if (ForestWolfAim) Nodes.Append({&ForestWolfAim->ToComponent, &ForestWolfAim->HeadAim, &ForestWolfAim->ToLocal});
    }
    static void SetPose(FAnimNode_SequenceEvaluator_Standalone& Node, UAnimSequence* Clip, float Seconds, bool bLoop)
    {
        Node.SetSequence(Clip);
        Node.SetShouldLoop(bLoop);
        // Do not extract root motion or dispatch the source package's notifies.
        Node.SetTeleportToExplicitTime(true);
        Node.SetExplicitTime(Seconds);
    }
    virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
        const auto* Data = CastChecked<UQuadrupedTemplateAnimInstance>(Instance);
        const auto* Set = Data->AnimationSet.Get();
        UAnimSequence* IdleClip = Set ? Set->FindSequence(TEXT("Idle")) : nullptr;
        UAnimSequence* WalkClip = Set ? Set->FindSequence(TEXT("Walk")) : nullptr;
        UAnimSequence* TrotClip = Set ? Set->FindSequence(TEXT("Trot")) : nullptr;
        UAnimSequence* RunClip = Set ? Set->FindSequence(TEXT("Run")) : nullptr;
        if (!TrotClip || !WalkClip || TrotClip->GetSkeleton() != WalkClip->GetSkeleton()) TrotClip = WalkClip;
        SetPose(Idle, IdleClip, Data->IdleTime, true);
        UAnimSequence* TurnLClip = Set ? Set->FindSequence(TEXT("TurnInPlaceLeft")) : nullptr;
        UAnimSequence* TurnRClip = Set ? Set->FindSequence(TEXT("TurnInPlaceRight")) : nullptr;
        if (!TurnLClip || !IdleClip || TurnLClip->GetSkeleton() != IdleClip->GetSkeleton()) TurnLClip = IdleClip;
        if (!TurnRClip || !IdleClip || TurnRClip->GetSkeleton() != IdleClip->GetSkeleton()) TurnRClip = IdleClip;
        SetPose(TurnPlaceLeft,  TurnLClip, TurnLClip && TurnLClip->GetPlayLength() > SMALL_NUMBER ? FMath::Fmod(Data->TurnInPlaceTime, TurnLClip->GetPlayLength()) : 0.f, true);
        SetPose(TurnPlaceRight, TurnRClip, TurnRClip && TurnRClip->GetPlayLength() > SMALL_NUMBER ? FMath::Fmod(Data->TurnInPlaceTime, TurnRClip->GetPlayLength()) : 0.f, true);
        TurnPlaceSide.Alpha = Data->TurnInPlaceSideAlpha;
        IdleOrTurn.Alpha = Data->TurnInPlaceAlpha;
        SetPose(Walk, WalkClip, WalkClip ? FMath::Fmod(Data->GaitPhase + Set->WalkPhaseOffset, 1.f) * WalkClip->GetPlayLength() : 0.f, true);
        SetPose(Trot, TrotClip, TrotClip ? FMath::Fmod(Data->GaitPhase + Set->TrotPhaseOffset, 1.f) * TrotClip->GetPlayLength() : 0.f, true);
        SetPose(Run, RunClip, RunClip ? FMath::Fmod(Data->GaitPhase + Set->RunPhaseOffset, 1.f) * RunClip->GetPlayLength() : 0.f, true);
        auto SetTurnPose = [&](FAnimNode_SequenceEvaluator_Standalone& Node, FName Name, UAnimSequence* Straight, float Offset)
        {
            UAnimSequence* Clip = Set ? Set->FindSequence(Name) : nullptr;
            if (!Clip || !Straight || Clip->GetSkeleton() != Straight->GetSkeleton()) Clip = Straight;
            SetPose(Node, Clip, Clip ? FMath::Fmod(Data->GaitPhase + Offset, 1.f) * Clip->GetPlayLength() : 0.f, true);
        };
        SetTurnPose(WalkLeft, TEXT("WalkTurnLeft"), WalkClip, Set ? Set->WalkPhaseOffset : 0.f);
        SetTurnPose(WalkRight, TEXT("WalkTurnRight"), WalkClip, Set ? Set->WalkPhaseOffset : 0.f);
        SetTurnPose(RunLeft, TEXT("RunTurnLeft"), RunClip, Set ? Set->RunPhaseOffset : 0.f);
        SetTurnPose(RunRight, TEXT("RunTurnRight"), RunClip, Set ? Set->RunPhaseOffset : 0.f);
        // Positive UE yaw turns right. All directional variants share the same
        // cycle phase, so steering changes body shape without restarting feet.
        WalkSide.Alpha = RunSide.Alpha = Data->TurnAlpha >= 0.f ? 1.f : 0.f;
        WalkHeading.Alpha = RunHeading.Alpha = FMath::Abs(Data->TurnAlpha);
        SetPose(Action, Data->ActiveDefinition.Sequence, Data->ActionTime, Data->ActiveDefinition.bLoop);
        WalkTrot.Alpha = Data->WalkTrotAlpha;
        Gaits.Alpha = Data->WalkRunAlpha;
        Locomotion.Alpha = Data->MoveAlpha;
        Selection.Alpha = Data->ActiveAction.IsNone() ? 0.f : 1.f;
        Previous.Snapshot = Data->PreviousPose;
        Transition.Alpha = Data->PreviousPose.bIsValid ? Data->TransitionAlpha : 1.f;
        if (bM08) M08Contact.Prepare(Cast<ALurkerM08Monster>(Instance->GetOwningActor()), Data, DeltaSeconds);
        if (bBellow) BellowGrounding.Prepare(Cast<ABellowSacLobber>(Instance->GetOwningActor()), Data, DeltaSeconds);
        if (Grizzly) Grizzly->Steps.Prepare(Cast<AGrizzlyBearMonster>(Instance->GetOwningActor()), Data, DeltaSeconds);
        if (ForestWolfAim) ForestWolfAim->HeadAim.Prepare(Cast<AForestWolfMonster>(Instance->GetOwningActor()), Data, DeltaSeconds);
    }
};

void UQuadrupedTemplateAnimInstance::NativeInitializeAnimation()
{
    Super::NativeInitializeAnimation();
    ActiveAction = NAME_None;
    ActiveDefinition = FQuadrupedTemplateAction();
    PreviousPose.Reset();
    IdleTime = GaitPhase = ActionTime = TurnInPlaceTime = 0.f;
    WalkTrotAlpha = WalkRunAlpha = TurnInPlaceAlpha = TurnInPlaceSideAlpha = 0.f;
    TransitionAlpha = 1.f;
    bTerminalPose = bUseExternalClock = false;
    TurnAlpha = 0.f; bHasOwnerYaw = false;
}

bool UQuadrupedTemplateAnimInstance::SetAnimationSet(UQuadrupedAnimationSet* NewSet)
{
    if (!NewSet || !NewSet->ReferenceMesh || !GetSkelMeshComponent()) return false;
    USkeletalMesh* CurrentMesh = GetSkelMeshComponent()->GetSkeletalMeshAsset();
    if (!CurrentMesh || CurrentMesh->GetSkeleton() != NewSet->ReferenceMesh->GetSkeleton()) return false;
    for (const FName Name : {FName(TEXT("Idle")), FName(TEXT("Walk")), FName(TEXT("Run"))})
    {
        UAnimSequence* Clip = NewSet->FindSequence(Name);
        if (!Clip || Clip->GetSkeleton() != CurrentMesh->GetSkeleton()) return false;
    }
    if (bTerminalPose) return false;
    BeginPoseTransition(0.15f);
    AnimationSet = NewSet;
    ActiveAction = NAME_None;
    ActiveDefinition = FQuadrupedTemplateAction();
    IdleTime = GaitPhase = ActionTime = 0.f;
    TurnAlpha = 0.f; bHasOwnerYaw = false;
    return true;
}

void UQuadrupedTemplateAnimInstance::BeginPoseTransition(float Seconds)
{
    PreviousPose.Reset();
    if (AnimationSet && GetSkelMeshComponent()) GetSkelMeshComponent()->SnapshotPose(PreviousPose);
    TransitionDuration = FMath::Max(0.f, Seconds);
    TransitionTime = 0.f;
    TransitionAlpha = PreviousPose.bIsValid && TransitionDuration > SMALL_NUMBER ? 0.f : 1.f;
}

bool UQuadrupedTemplateAnimInstance::PlayTemplateAction(FName ActionName, bool bExternalClock)
{
    if (!AnimationSet || bTerminalPose) return false;
    float StartSeconds = 0.f, MinBlend = 0.f;
    if (!bExternalClock)
    {
        if (const auto* Bear = Cast<UGrizzlyReactionSet>(AnimationSet.Get()))
        {
            // A short state timer can expire before the animal has actually landed.
            // Finish this non-looping clip first. Only the instance's copy is modified.
            if (!bUseExternalClock && !ActiveDefinition.bLoop && ActiveDefinition.Sequence
                && ActionTime < ActiveDefinition.Sequence->GetPlayLength()
                && !ActionName.IsNone() && ActionName == Bear->RecoveryFor(ActiveAction)
                && Bear->FindSequence(ActionName))
            {
                ActiveDefinition.NextAction = ActionName;
                return true;
            }
            Bear->MatchPose(ActiveAction, ActionTime, ActionName, StartSeconds, MinBlend);
        }
    }
    const FQuadrupedTemplateAction* Entry = AnimationSet->FindAction(ActionName);
    if (!Entry || !Entry->Sequence || Entry->Sequence->GetSkeleton() != AnimationSet->ReferenceMesh->GetSkeleton()) return false;
    BeginPoseTransition(FMath::Max(Entry->BlendSeconds, MinBlend));
    ActiveDefinition = *Entry;
    ActiveAction = ActionName;
    ActionTime = StartSeconds > 0.f ? FMath::Min(StartSeconds, Entry->Sequence->GetPlayLength()) : 0.f;
    bTerminalPose = Entry->bTerminal;
    bUseExternalClock = bExternalClock;
    return true;
}

void UQuadrupedTemplateAnimInstance::SetActionTime(float SourceSeconds)
{
    if (!bUseExternalClock || ActiveAction.IsNone() || !ActiveDefinition.Sequence) return;
    const float Length = ActiveDefinition.Sequence->GetPlayLength();
    ActionTime = ActiveDefinition.bLoop && Length > SMALL_NUMBER
        ? FMath::Fmod(FMath::Max(0.f, SourceSeconds), Length)
        : FMath::Clamp(SourceSeconds, 0.f, Length);
}

void UQuadrupedTemplateAnimInstance::FinishPoseTransition()
{
    TransitionTime = TransitionDuration;
    TransitionAlpha = 1.f;
}

void UQuadrupedTemplateAnimInstance::SyncPoseTransition(float ElapsedSeconds)
{
    if (TransitionDuration <= SMALL_NUMBER)
    {
        TransitionTime = 0.f;
        TransitionAlpha = 1.f;
        return;
    }
    TransitionTime = FMath::Max(TransitionTime, FMath::Max(0.f, ElapsedSeconds));
    const float T = FMath::Clamp(TransitionTime / TransitionDuration, 0.f, 1.f);
    TransitionAlpha = T * T * (3.f - 2.f * T);
}

bool UQuadrupedTemplateAnimInstance::ResumeLocomotion(float BlendSeconds)
{
    if (bTerminalPose) return false;
    if (ActiveAction.IsNone()) return true;
    if (const auto* Bear = Cast<UGrizzlyReactionSet>(AnimationSet.Get()))
    {
        const FName Recovery = Bear->RecoveryFor(ActiveAction);
        if (!Recovery.IsNone() && Bear->FindSequence(Recovery))
            return PlayTemplateAction(Recovery, false);
        if (!bUseExternalClock && Bear->IsRecovering(ActiveAction) && ActiveDefinition.Sequence
            && ActionTime < ActiveDefinition.Sequence->GetPlayLength())
            return true;
        // Match the phase the artist used for the exit keys. Pick a loaded
        // stance when re-entering locomotion, not the airborne part of a run.
        IdleTime = 0.f;
        GaitPhase = Speed > Bear->RunSpeed * Bear->RunBlendStartRatio ? .94f : .04f;
        BlendSeconds = FMath::Max(BlendSeconds, Speed > 10.f ? .20f : .14f);
    }
    BeginPoseTransition(BlendSeconds);
    ActiveAction = NAME_None;
    ActiveDefinition = FQuadrupedTemplateAction();
    ActionTime = 0.f;
    bUseExternalClock = false;
    return true;
}

void UQuadrupedTemplateAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
    Super::NativeUpdateAnimation(DeltaSeconds);
    if (!AnimationSet) return;
    const float Dt = FMath::Max(0.f, DeltaSeconds);
    const AActor* Owner = GetOwningActor();
    const float DesiredSpeed = bUseOwnerVelocity && Owner ? Owner->GetVelocity().Size2D() : FMath::Max(0.f, ManualSpeed);
    Speed = FMath::FInterpTo(Speed, DesiredSpeed, Dt, 10.f);
    const float WalkSpeed = FMath::Max(1.f, AnimationSet->WalkSpeed);
    const float RunSpeed = FMath::Max(WalkSpeed + 1.f, AnimationSet->RunSpeed);
    MoveAlpha = FMath::Clamp(Speed / WalkSpeed, 0.f, 1.f);
    UAnimSequence* IdleClip = AnimationSet->FindSequence(TEXT("Idle"));
    UAnimSequence* WalkClip = AnimationSet->FindSequence(TEXT("Walk"));
    UAnimSequence* TrotClip = AnimationSet->FindSequence(TEXT("Trot"));
    UAnimSequence* RunClip = AnimationSet->FindSequence(TEXT("Run"));
    const bool bUseTrot = TrotClip && WalkClip && TrotClip->GetSkeleton() == WalkClip->GetSkeleton()
        && AnimationSet->TrotSpeed > WalkSpeed + 1.f && AnimationSet->TrotSpeed < RunSpeed - 1.f;
    if (bUseTrot)
    {
        const float TrotSpeed = AnimationSet->TrotSpeed;
        const float WTStart = FMath::Lerp(WalkSpeed, TrotSpeed, .25f);
        const float WTFull = FMath::Lerp(WalkSpeed, TrotSpeed, .75f);
        const float WT = FMath::Clamp((Speed - WTStart) / FMath::Max(1.f, WTFull - WTStart), 0.f, 1.f);
        WalkTrotAlpha = WT * WT * (3.f - 2.f * WT);

        const float TRStart = FMath::Lerp(TrotSpeed, RunSpeed, .25f);
        const float TRFull = FMath::Lerp(TrotSpeed, RunSpeed, .72f);
        const float TR = FMath::Clamp((Speed - TRStart) / FMath::Max(1.f, TRFull - TRStart), 0.f, 1.f);
        WalkRunAlpha = TR * TR * (3.f - 2.f * TR);
    }
    else
    {
        WalkTrotAlpha = 0.f;
        // Keep the source gallop's gathering, suspension and back extension intact
        // at pursuit speed. Walk/run mixing is only a brief gait-change band.
        const float RunStart = FMath::Max(WalkSpeed, RunSpeed * AnimationSet->RunBlendStartRatio);
        const float RunFull = FMath::Max(RunStart + 1.f, RunSpeed * AnimationSet->RunBlendFullRatio);
        const float GaitBlend = FMath::Clamp((Speed - RunStart) / (RunFull - RunStart), 0.f, 1.f);
        WalkRunAlpha = GaitBlend * GaitBlend * (3.f - 2.f * GaitBlend);
    }
    if (Owner && Dt > SMALL_NUMBER)
    {
        const float Yaw = Owner->GetActorRotation().Yaw;
        const float YawRate = bHasOwnerYaw ? FMath::FindDeltaAngleDegrees(PreviousOwnerYaw, Yaw) / Dt : 0.f;
        // Suppress TurnAlpha flicker on minor straight-line navigation corrections (<18 deg/s) while keeping crisp banking on turns.
        constexpr float TurnDeadzoneDegPerSec = 18.f;
        const float AbsYawRate = FMath::Abs(YawRate);
        const float TurnSpan = FMath::Max(1.f, AnimationSet->FullTurnYawRate - TurnDeadzoneDegPerSec);
        const float SignedTurn = AbsYawRate <= TurnDeadzoneDegPerSec ? 0.f
            : FMath::Sign(YawRate) * FMath::Clamp((AbsYawRate - TurnDeadzoneDegPerSec) / TurnSpan, 0.f, 1.f);
        const float DesiredTurn = ActiveAction.IsNone() && Speed > 10.f
            ? SignedTurn * MoveAlpha : 0.f;
        TurnAlpha = FMath::FInterpTo(TurnAlpha, DesiredTurn, Dt, 8.f);

        UAnimSequence* TurnL = AnimationSet->FindSequence(TEXT("TurnInPlaceLeft"));
        UAnimSequence* TurnR = AnimationSet->FindSequence(TEXT("TurnInPlaceRight"));
        const bool bHasTurnPlace = TurnL && TurnR && IdleClip
            && TurnL->GetSkeleton() == IdleClip->GetSkeleton()
            && TurnR->GetSkeleton() == IdleClip->GetSkeleton();
        const bool bStationaryTurn = bHasTurnPlace && ActiveAction.IsNone() && Speed <= 14.f && FMath::Abs(YawRate) >= 28.f;
        const float TargetTurnPlace = bStationaryTurn ? FMath::Clamp(FMath::Abs(YawRate) / 75.f, 0.35f, 1.f) : 0.f;
        TurnInPlaceAlpha = FMath::FInterpTo(TurnInPlaceAlpha, TargetTurnPlace, Dt, 10.f);
        if (bStationaryTurn)
        {
            const float TargetSide = YawRate >= 0.f ? 1.f : 0.f;
            TurnInPlaceSideAlpha = TurnInPlaceAlpha > 0.05f
                ? FMath::FInterpTo(TurnInPlaceSideAlpha, TargetSide, Dt, 14.f)
                : TargetSide;
        }
        if (TurnInPlaceAlpha > 0.01f)
        {
            const float RateScale = FMath::Clamp(FMath::Abs(YawRate) / 110.f, 0.75f, 1.65f);
            TurnInPlaceTime += Dt * RateScale;
        }
        else
        {
            TurnInPlaceTime = 0.f;
        }
        PreviousOwnerYaw = Yaw; bHasOwnerYaw = true;
    }
    if (IdleClip && IdleClip->GetPlayLength() > SMALL_NUMBER)
        IdleTime = FMath::Fmod(IdleTime + Dt, IdleClip->GetPlayLength());
    if (WalkClip && RunClip)
    {
        const float WalkStride = WalkSpeed * FMath::Max(.01f, WalkClip->GetPlayLength());
        const float RunStride = RunSpeed * FMath::Max(.01f, RunClip->GetPlayLength());
        const float BaseStride = bUseTrot
            ? FMath::Lerp(WalkStride, AnimationSet->TrotSpeed * FMath::Max(.01f, TrotClip->GetPlayLength()), WalkTrotAlpha)
            : WalkStride;
        const float Stride = FMath::Lerp(BaseStride, RunStride, WalkRunAlpha);
        GaitPhase = FMath::Fmod(GaitPhase + Speed * Dt / Stride, 1.f);
    }
    if (!ActiveAction.IsNone() && ActiveDefinition.Sequence && !bUseExternalClock)
    {
        const float Length = ActiveDefinition.Sequence->GetPlayLength();
        ActionTime += Dt * FMath::Max(.01f, ActiveDefinition.PlayRate);
        if (ActiveDefinition.bLoop && Length > SMALL_NUMBER)
            ActionTime = FMath::Fmod(ActionTime, Length);
        else if (ActionTime >= Length)
        {
            ActionTime = Length;
            if (!bTerminalPose && !ActiveDefinition.bHoldLastPose)
            {
                const FName Next = ActiveDefinition.NextAction;
                if (Next.IsNone() || !PlayTemplateAction(Next, false)) ResumeLocomotion();
            }
        }
    }
    TransitionTime += Dt;
    const float T = TransitionDuration > SMALL_NUMBER ? FMath::Clamp(TransitionTime / TransitionDuration, 0.f, 1.f) : 1.f;
    TransitionAlpha = T * T * (3.f - 2.f * T);
}

FAnimInstanceProxy* UQuadrupedTemplateAnimInstance::CreateAnimInstanceProxy() { return new FQuadrupedTemplateProxy(this); }
void UQuadrupedTemplateAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }

AQuadrupedAnimationTemplate::AQuadrupedAnimationTemplate()
{
    PrimaryActorTick.bCanEverTick = true;
    Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("QuadrupedMesh"));
    SetRootComponent(Mesh);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
    Mesh->SetAnimInstanceClass(UQuadrupedTemplateAnimInstance::StaticClass());
}

void AQuadrupedAnimationTemplate::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    if (AnimationSet && AnimationSet->ReferenceMesh) Mesh->SetSkeletalMesh(AnimationSet->ReferenceMesh);
}

void AQuadrupedAnimationTemplate::BeginPlay()
{
    Super::BeginPlay();
    if (auto* Anim = Cast<UQuadrupedTemplateAnimInstance>(Mesh->GetAnimInstance()))
    {
        Anim->SetAnimationSet(AnimationSet);
        Anim->bUseOwnerVelocity = bUseOwnerVelocity;
        Anim->ManualSpeed = ManualSpeed;
        if (!InitialAction.IsNone()) Anim->PlayTemplateAction(InitialAction);
    }
}

void AQuadrupedAnimationTemplate::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (auto* Anim = Cast<UQuadrupedTemplateAnimInstance>(Mesh->GetAnimInstance()))
    {
        Anim->bUseOwnerVelocity = bUseOwnerVelocity;
        Anim->ManualSpeed = ManualSpeed;
    }
}

bool AQuadrupedAnimationTemplate::PlayTemplateAction(FName ActionName, bool bExternalClock)
{
    auto* Anim = Cast<UQuadrupedTemplateAnimInstance>(Mesh->GetAnimInstance());
    return Anim && Anim->PlayTemplateAction(ActionName, bExternalClock);
}

void AQuadrupedAnimationTemplate::SetActionTime(float SourceSeconds)
{
    if (auto* Anim = Cast<UQuadrupedTemplateAnimInstance>(Mesh->GetAnimInstance())) Anim->SetActionTime(SourceSeconds);
}

bool AQuadrupedAnimationTemplate::ResumeLocomotion()
{
    auto* Anim = Cast<UQuadrupedTemplateAnimInstance>(Mesh->GetAnimInstance());
    return Anim && Anim->ResumeLocomotion();
}
