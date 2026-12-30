#include "FatZombieAnimInstance.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "NurseZombie.h"
#include "ChestSerpentElite.h"
#include "SerpentTrail.h"
#include "BelltailSerpentLord.h"
#include "BelltailTrail.h"
#include "LoadbearerLord.h"
#include "LoadbearerChain.h"
#include "LoadbearerStrideBlend.h"
#include "MonsterCombatComponent.h"
#include "MonsterReactionTiming.h"
#include "MonsterRecoveryGroundNode.h"
#include "MonsterSurfaceGroundingNode.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimNodeSpaceConversions.h"
#include "BoneControllers/AnimNode_ModifyBone.h"
#include "AnimNodes/AnimNode_PoseSnapshot.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "AnimNodes/AnimNode_TwoWayBlend.h"
#include "Components/SkeletalMeshComponent.h"

/** Landing support must not inherit a floating air pose during its crossfade. */
struct FMonsterGroundedTransition : FAnimNode_TwoWayBlend
{
    ALoadbearerLord::FLoadbearerStepTransition Step;
    FBoneReference UpperBodyRoot;
    bool bGroundLowerBody = false;

    void SetAlwaysUpdateChildren(bool bEnabled) { bAlwaysUpdateChildren = bEnabled; }

    FMonsterGroundedTransition()
    {
        UpperBodyRoot.BoneName = TEXT("Spine02");
        // PreUpdate enables both children only for an active grounded blend.
        bAlwaysUpdateChildren = false;
    }

    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        FAnimNode_TwoWayBlend::CacheBones_AnyThread(Context);
        UpperBodyRoot.BoneName = TEXT("Spine02");
        UpperBodyRoot.Initialize(Context.AnimInstanceProxy->GetRequiredBones());
        if (!UpperBodyRoot.IsValidToEvaluate(Context.AnimInstanceProxy->GetRequiredBones()))
        {
            UpperBodyRoot.BoneName = TEXT("spine_01"); // M27's grounded landing split.
            UpperBodyRoot.Initialize(Context.AnimInstanceProxy->GetRequiredBones());
        }
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        const auto& Bones = Output.Pose.GetBoneContainer();
        if (Step.Progress>=0.f && !FAnimWeight::IsFullWeight(InternalBlendAlpha))
        {
            B.Evaluate(Output);
            FPoseContext Source(Output);
            A.Evaluate(Source);
            LoadbearerStride::Blend(Output.Pose,Source.Pose,InternalBlendAlpha,Step);
            return;
        }
        if (!bGroundLowerBody || !UpperBodyRoot.IsValidToEvaluate(Bones))
        {
            FAnimNode_TwoWayBlend::Evaluate_AnyThread(Output);
            return;
        }
        B.Evaluate(Output);
        if (FAnimWeight::IsFullWeight(InternalBlendAlpha)) return;
        FPoseContext Source(Output);
        A.Evaluate(Source);
        const FCompactPoseBoneIndex Spine = UpperBodyRoot.GetCompactPoseIndex(Bones);
        for (const FCompactPoseBoneIndex Bone : Output.Pose.ForEachBoneIndex())
        {
            FCompactPoseBoneIndex Parent = Bone;
            while (Parent != INDEX_NONE && Parent != Spine) Parent = Bones.GetParentBoneIndex(Parent);
            if (Parent == Spine)
            {
                const FTransform Destination = Output.Pose[Bone];
                Output.Pose[Bone].Blend(Source.Pose[Bone], Destination, InternalBlendAlpha);
            }
        }
        // Curves/attributes remain those of the landing clip; these in-place
        // sequences have no gameplay notifies or root-motion authority.
    }
};

/** Fitted staff clothing must fade with the captured body pose, not from zero. */
struct FFacelessStaffCurvePoseSnapshot : FAnimNode_PoseSnapshot
{
    TMap<FName, float> ClothingCurves;

    void CaptureClothingCurves(const UAnimInstance* Instance)
    {
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAnim_CaptureClothingCurves);
        ClothingCurves.Reset();
        const APawn* Owner = Instance ? Instance->TryGetPawnOwner() : nullptr;
        if (!Owner || !(Owner->ActorHasTag(TEXT("FacelessResearcher")) ||
            Owner->ActorHasTag(TEXT("FacelessReceptionist")))) return;
        for (const auto& Curve : Instance->GetAnimationCurveList(EAnimCurveType::AttributeCurve))
        {
            if (!FMath::IsNearlyZero(Curve.Value) && Curve.Key.ToString().StartsWith(TEXT("FR")))
                ClothingCurves.Add(Curve.Key, Curve.Value);
        }
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        FAnimNode_PoseSnapshot::Evaluate_AnyThread(Output);
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAnim_ApplyCapturedClothingCurves);
        if (Snapshot.bIsValid)
            for (const auto& Curve : ClothingCurves) Output.Curve.Set(Curve.Key, Curve.Value);
    }
};

// Only Loadbearer owns the free hanging chain. Keep the other species' pose path unchanged.
struct FMonsterChainSpaceConversion : FSerpentSpaceConversion
{
    TUniquePtr<FLoadbearerChain> Iron;
    TUniquePtr<FBelltailTrail> Belltail;
    virtual void EvaluateComponentSpace_AnyThread(FComponentSpacePoseContext& Output) override
    {
        FSerpentSpaceConversion::EvaluateComponentSpace_AnyThread(Output);
        if(Iron)Iron->Apply(Output);
        if(Belltail)Belltail->Apply(Output);
    }
};

struct FFatZombieAnimProxy : FAnimInstanceProxy
{
    FFacelessStaffCurvePoseSnapshot Previous;
    FAnimNode_SequenceEvaluator_Standalone Outgoing;
    FAnimNode_TwoWayBlend Source;
    FAnimNode_SequenceEvaluator_Standalone Current;
    FMonsterGroundedTransition Transition;
    FMonsterChainSpaceConversion ToComponent;
    FAnimNode_ModifyBone LowerRecoil;
    FAnimNode_ModifyBone UpperRecoil;
    FMonsterSurfaceGroundingNode SurfaceGround;
    FMonsterRecoveryGroundNode RecoveryGround;
    FAnimNode_ConvertComponentToLocalSpace ToLocal;
    const UAnimSequence* LastGroundClip=nullptr;
    float LastGroundBlend=1.f;

    explicit FFatZombieAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance), SurfaceGround(Instance)
    {
        Previous.Mode = ESnapshotSourceMode::SnapshotPin;
        Source.A.SetLinkNode(&Previous);
        Source.B.SetLinkNode(&Outgoing);
        Transition.A.SetLinkNode(&Source);
        Transition.B.SetLinkNode(&Current);
        ToComponent.LocalPose.SetLinkNode(&Transition);
        LowerRecoil.ComponentPose.SetLinkNode(&ToComponent);
        UpperRecoil.ComponentPose.SetLinkNode(&LowerRecoil);
        SurfaceGround.ComponentPose.SetLinkNode(&UpperRecoil);
        RecoveryGround.ComponentPose.SetLinkNode(&SurfaceGround);
        ToLocal.ComponentPose.SetLinkNode(&RecoveryGround);
        LowerRecoil.BoneToModify.BoneName = TEXT("Spine02");
        UpperRecoil.BoneToModify.BoneName = TEXT("Spine");
        for (auto* Node : {&LowerRecoil, &UpperRecoil})
        {
            Node->RotationMode = BMM_Additive;
            Node->RotationSpace = BCS_ComponentSpace;
            Node->Alpha = 1.f;
        }
    }
    virtual FAnimNode_Base* GetCustomRootNode() override { return &ToLocal; }
    virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override
    {
        Nodes.Append({&Previous, &Outgoing, &Source, &Current, &Transition, &ToComponent, &LowerRecoil, &UpperRecoil, &SurfaceGround, &RecoveryGround, &ToLocal});
    }
    virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
    {
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAnim_ProxyPreUpdate);
        FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
        const auto* Data = CastChecked<UFatZombieAnimInstance>(Instance);
        const bool GroundWasActive=SurfaceGround.IsGrounding();
        SurfaceGround.Prepare(Cast<ACharacter>(Instance->TryGetPawnOwner()),DeltaSeconds);
        RecoveryGround.Prepare(Cast<ANurseZombie>(Instance->TryGetPawnOwner()));
        const float TransitionAlpha = Data->PreviousPose.bIsValid ? Data->BlendAlpha : 1.f;
        UAnimSequence* RushLayer = nullptr;
        float RushWeight = 0.f;
        if (auto* Snake=Cast<AChestSerpentElite>(Instance->TryGetPawnOwner()))
        {
            if (!ToComponent.Trail) ToComponent.Trail=MakeUnique<FSerpentTrail>();
            ToComponent.Trail->Prepare(*Snake, Snake->State==ENurseState::Chase && Data->ActiveClip==Snake->WalkClip, TransitionAlpha, DeltaSeconds);
        }
        else ToComponent.Trail.Reset();
        if (auto* Serpent = Cast<ABelltailSerpentLord>(Instance->TryGetPawnOwner()))
        {
            if (!ToComponent.Belltail) ToComponent.Belltail = MakeUnique<FBelltailTrail>();
            ToComponent.Belltail->Prepare(*Serpent, DeltaSeconds);
            RushLayer=Serpent->PursuitLayer(RushWeight);
        }
        else ToComponent.Belltail.Reset();
        auto* Bearer=Cast<ALoadbearerLord>(Instance->TryGetPawnOwner());
        Transition.Step=Bearer ? Bearer->GetStepTransition() : ALoadbearerLord::FLoadbearerStepTransition{};
        if(Bearer && Bearer->GetNetMode()!=NM_DedicatedServer)
        {
            if(!ToComponent.Iron)ToComponent.Iron=MakeUnique<FLoadbearerChain>();
            ToComponent.Iron->Prepare(*Bearer,DeltaSeconds);
        }
        else ToComponent.Iron.Reset();
        const bool bUsesPreviousPose = !FAnimWeight::IsFullWeight(TransitionAlpha);
        if (!bUsesPreviousPose)
            // This branch is no longer evaluated. A new transition captures the
            // current visible clothing again before it needs a source snapshot.
            Previous.ClothingCurves.Reset();
        else if (!SurfaceGround.IsGrounding() || !GroundWasActive)
            Previous.Snapshot=Data->PreviousPose;
        else if (Data->ActiveClip!=LastGroundClip || Data->BlendAlpha<LastGroundBlend || !Previous.Snapshot.bIsValid)
            // The overlay is applied once, after blending; never blend its old
            // body offset back into the source and then apply it a second time.
            Previous.Snapshot=SurfaceGround.UncorrectedPose.bIsValid?SurfaceGround.UncorrectedPose:Data->PreviousPose;
        LastGroundClip=Data->ActiveClip; LastGroundBlend=Data->BlendAlpha;
        // Belltail uses the spare source evaluator for a synchronized second
        // gait. Its transition history is applied afterwards by FBelltailTrail.
        Outgoing.SetSequence(RushLayer ? RushLayer : Data->OutgoingLoop.Get());
        Outgoing.SetShouldLoop(true);
        Outgoing.SetTeleportToExplicitTime(true);
        Outgoing.SetExplicitTime(RushLayer ? Data->ClipTime : Data->OutgoingLoopTime);
        Source.Alpha = (RushLayer || Data->OutgoingLoop) ? 1.f : 0.f;
        Current.SetSequence(Data->ActiveClip);
        Current.SetShouldLoop(Data->bLooping);
        // Explicit sampling produces poses, never a second damage/root-motion clock.
        Current.SetTeleportToExplicitTime(true);
        Current.SetExplicitTime(Data->ClipTime);
        Transition.Alpha = RushLayer ? 1.f-RushWeight : TransitionAlpha;
        Transition.bGroundLowerBody = Data->bGroundLowerBody;
        // Grounded transitions evaluate destination legs even at alpha zero.
        // Ordinary/completed blends use the engine's normal relevance pruning.
        Transition.SetAlwaysUpdateChildren((Data->bGroundLowerBody || Transition.Step.Progress>=0.f) && bUsesPreviousPose);
        const float Angle = Data->HitRotationVector.Size();
        const FVector Axis = Angle > SMALL_NUMBER ? Data->HitRotationVector / Angle : FVector::RightVector;
        LowerRecoil.Rotation = FQuat(Axis, Angle * .65f).Rotator();
        UpperRecoil.Rotation = FQuat(Axis, Angle * .35f).Rotator();
    }
};

int32 UFatZombieAnimInstance::GetCapturedClothingCurveCount() const
{
    return GetClass() == StaticClass()
        ? GetProxyOnGameThread<FFatZombieAnimProxy>().Previous.ClothingCurves.Num() : -1;
}

void UFatZombieAnimInstance::TransitionTo(UAnimSequence* Clip, bool bLoop, bool bCombatClock, float BlendSeconds,
    const FMonsterClipTransition& Settings)
{
    if (!Clip) return;
    // Several derived players own a different proxy layout. Only the exact
    // shared player exposes this snapshot node; the faceless staff use it.
    if (GetClass() == UFatZombieAnimInstance::StaticClass())
        GetProxyOnGameThread<FFatZombieAnimProxy>().Previous.CaptureClothingCurves(this);
    // A fully established locomotion source can keep stepping during the fade.
    // Interrupted blends/reactions must instead start at the visible snapshot.
    OutgoingLoop = Settings.bContinueOutgoingLoop && ActiveClip && bLooping &&
        BlendAlpha >= 1.f-KINDA_SMALL_NUMBER && !bPlayingHitClip && HitRotationVector.IsNearlyZero() ? ActiveClip : nullptr;
    OutgoingLoopTime = ClipTime;
    OutgoingLoopRate = PlayRate;
    bGroundLowerBody = Settings.bGroundLowerBody;
    bExternalReactionBlend = false;
    bPlayingHitClip = false;
    bRewindingParry = false;
    PendingHitClip = nullptr;
    HitClipTimeOffset = 0.f;
    if (ActiveClip && bLooping) LoopTimes.Add(TWeakObjectPtr<UAnimSequence>(ActiveClip), ClipTime);
    // Capture the actual last blended pose, so an interrupted transition does
    // not jump back to the start/end frame of its previous source animation.
    PreviousPose.Reset();
    if (ActiveClip && GetSkelMeshComponent()) GetSkelMeshComponent()->SnapshotPose(PreviousPose);
    // The snapshot already includes recoil; do not add it again during recovery/death.
    HitRotationVector = HitStartRotation = HitPeakRotation = FVector::ZeroVector;
    ActiveClip = Clip;
    bLooping = bLoop;
    bUseCombatClock = bCombatClock;
    ClipTime = bLoop ? LoopTimes.FindRef(TWeakObjectPtr<UAnimSequence>(Clip)) : 0.f;
    if (Settings.StartTime >= 0.f) ClipTime = FMath::Clamp(Settings.StartTime, 0.f, Clip->GetPlayLength());
    PlayRate = TargetPlayRate = FMath::Max(0.f, Settings.InitialPlayRate);
    BlendDuration = FMath::Max(0.f, BlendSeconds);
    BlendElapsed = 0.f;
    BlendAlpha = PreviousPose.bIsValid && BlendDuration > SMALL_NUMBER ? 0.f : 1.f;
}

void UFatZombieAnimInstance::SetCombatTime(float Seconds)
{
    if (ActiveClip && bUseCombatClock && !bPlayingHitClip) ClipTime = FMath::Clamp(Seconds, 0.f, ActiveClip->GetPlayLength());
}

void UFatZombieAnimInstance::HoldSnapshot(const FPoseSnapshot& Pose)
{
    if (GetClass() == UFatZombieAnimInstance::StaticClass())
        GetProxyOnGameThread<FFatZombieAnimProxy>().Previous.CaptureClothingCurves(this);
    bExternalReactionBlend = false;
    ActiveClip = nullptr; OutgoingLoop = nullptr; PendingHitClip = nullptr;
    PreviousPose = Pose; BlendAlpha = 0.f; BlendDuration = BlendElapsed = 0.f;
    bGroundLowerBody = bPlayingHitClip = bRewindingParry = bLooping = false;
    bUseCombatClock = true;
    HitRotationVector = HitStartRotation = HitPeakRotation = FVector::ZeroVector;
}

void UFatZombieAnimInstance::SetControlledBlendTime(float Seconds)
{
    // Stagger deliberately skips NativeUpdateAnimation's free-running clock.
    // The owning combat reaction advances both its sample and this transition.
    bExternalReactionBlend = true;
    BlendElapsed = FMath::Max(0.f,Seconds);
    const float T = BlendDuration > SMALL_NUMBER ? FMath::Clamp(BlendElapsed/BlendDuration,0.f,1.f) : 1.f;
    BlendAlpha = T*T*(3.f-2.f*T);
}

void UFatZombieAnimInstance::RecoverFromSnapshot(UAnimSequence* Clip, const FPoseSnapshot& Pose, float BlendSeconds)
{
    TransitionTo(Clip, false, true, BlendSeconds);
    PreviousPose = Pose;
    BlendAlpha = Pose.bIsValid && BlendSeconds > SMALL_NUMBER ? 0.f : 1.f;
}

void UFatZombieAnimInstance::FinishClip()
{
    if (!ActiveClip || bLooping) return;
    HoldClipAtTime(ActiveClip->GetPlayLength());
}

void UFatZombieAnimInstance::HoldClipAtTime(float Seconds)
{
    if (!ActiveClip || bLooping) return;
    ClipTime = FMath::Clamp(Seconds, 0.f, ActiveClip->GetPlayLength());
    bUseCombatClock = true;
    BlendElapsed = BlendDuration;
    BlendAlpha = 1.f;
}

void UFatZombieAnimInstance::BeginHitReaction(UAnimSequence* ReactionClip, const FVector& WorldDirection, bool bParried, float BlendSeconds)
{
    const auto* Zombie = Cast<ANurseZombie>(TryGetPawnOwner());
    if (ReactionClip && bParried && Zombie && ActiveClip == Zombie->AttackClip && !bPlayingHitClip)
    {
        // Keep the actual attack and its interruption position. Rewind only its
        // pose; the attack's damage window has already been consumed/cancelled.
        PendingHitClip = ReactionClip;
        ParryRewindStartTime = ClipTime;
        HitClipTimeOffset = .3f;
        bRewindingParry = true;
        bPlayingHitClip = true;
        bUseCombatClock = true;
        OutgoingLoop = nullptr;
        HitRotationVector = HitStartRotation = HitPeakRotation = FVector::ZeroVector;
        return;
    }
    if (ReactionClip)
    {
        // Replace the attack evaluator immediately. Keeping the attack as the
        // base pose with a small spine offset did not present a stagger action.
        TransitionTo(ReactionClip, false, true, BlendSeconds);
        bPlayingHitClip = true;
        HitClipTimeOffset = bParried ? -.1f : 0.f;
        return;
    }
    const auto* Mesh = GetSkelMeshComponent();
    if (!Mesh) return;
    FVector Away = WorldDirection.GetSafeNormal2D();
    if (Away.IsNearlyZero()) Away = -Mesh->GetOwner()->GetActorForwardVector();
    const FVector WorldAxis = FVector::CrossProduct(FVector::UpVector, Away).GetSafeNormal();
    const FVector MeshAxis = Mesh->GetComponentTransform().InverseTransformVectorNoScale(WorldAxis).GetSafeNormal();
    HitStartRotation = HitRotationVector;
    HitPeakRotation = MeshAxis * FMath::DegreesToRadians(18.f);
}

void UFatZombieAnimInstance::SetHitReactionTime(float Elapsed, float Remaining)
{
    if (bRewindingParry)
    {
        constexpr float RewindSeconds = .3f;
        ClipTime = FMath::Max(0.f, ParryRewindStartTime - FMath::Clamp(Elapsed, 0.f, RewindSeconds));
        if (Elapsed < RewindSeconds) return;
        UAnimSequence* ReactionClip = PendingHitClip;
        // Capture the last visible reverse pose for a short, continuous handoff.
        TransitionTo(ReactionClip, false, true, .08f);
        bPlayingHitClip = true;
        HitClipTimeOffset = RewindSeconds;
    }
    if (bPlayingHitClip && ActiveClip)
    {
        const float HitElapsed = FMath::Max(0.f, Elapsed - HitClipTimeOffset);
        if (BlendDuration > SMALL_NUMBER)
        {
            // Controlled animations return early from NativeUpdateAnimation,
            // so their transition must use this same reaction clock as well.
            BlendElapsed = HitElapsed;
            const float T = FMath::Clamp(HitElapsed / BlendDuration, 0.f, 1.f);
            BlendAlpha = T * T * (3.f - 2.f * T);
        }
        // Stagger advances into the authored recovery instead of parking at the
        // peak. Freeze/petrify retain a fixed pose; stun has its own Dizzy player.
        const auto* Zombie=Cast<ANurseZombie>(TryGetPawnOwner());
        const auto* Combat=Zombie?Zombie->Combat.Get():nullptr;
        const float Length=ActiveClip->GetPlayLength();
        const float Time = Combat && Combat->IsImmobileReaction() ? FMath::Min(HitElapsed,.1f) :
            Combat && !Combat->bStunned ? MonsterReactionTiming::StaggerSample(HitElapsed,Remaining,Length,.1f,Length-.3f) :
            (HitElapsed < .1f ? HitElapsed : (Remaining > .3f ? .1f : Length - FMath::Max(0.f, Remaining)));
        ClipTime = FMath::Clamp(Time, 0.f, ActiveClip->GetPlayLength());
        return;
    }
    // Reuse the shared reaction clock: quick recoil, hold during stun, ease out.
    // Repeated hits start from the visible offset and never accumulate displacement.
    if (Elapsed < .1f)
    {
        const float T = FMath::Clamp(Elapsed / .1f, 0.f, 1.f);
        HitRotationVector = FMath::Lerp(HitStartRotation, HitPeakRotation, T * T * (3.f - 2.f * T));
    }
    else HitRotationVector = HitPeakRotation * FMath::Pow(FMath::Clamp(Remaining / .45f, 0.f, 1.f), 1.5f);
}

void UFatZombieAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAnim_UpdateAnimation);
    Super::NativeUpdateAnimation(DeltaSeconds);
    if (!ActiveClip) return;
    // The shared reaction clock owns the dedicated hit clip while controlled.
    if (const auto* Zombie = Cast<ANurseZombie>(TryGetPawnOwner()); Zombie && Zombie->State == ENurseState::Stagger) return;
    const float Dt = FMath::Max(0.f, DeltaSeconds);
    if (!bUseCombatClock)
    {
        if (const auto* Snake=Cast<AChestSerpentElite>(TryGetPawnOwner()); Snake && ActiveClip==Snake->WalkClip && Snake->State==ENurseState::Chase)
            TargetPlayRate=FMath::Clamp(float(Snake->GetVelocity().Size2D())/FMath::Max(1.f,Snake->AnimationWalkSpeed),.14f,2.2f);
        PlayRate = FMath::FInterpTo(PlayRate, TargetPlayRate, Dt, 8.f);
        const float Length = ActiveClip->GetPlayLength();
        ClipTime += Dt * PlayRate;
        ClipTime = bLooping && Length > SMALL_NUMBER ? FMath::Fmod(ClipTime, Length) : FMath::Min(ClipTime, Length);
    }
    BlendElapsed += Dt;
    const float T = BlendDuration > SMALL_NUMBER ? FMath::Clamp(BlendElapsed / BlendDuration, 0.f, 1.f) : 1.f;
    BlendAlpha = T * T * (3.f - 2.f * T);
    if (OutgoingLoop)
    {
        const float Length = OutgoingLoop->GetPlayLength();
        OutgoingLoopTime = Length > SMALL_NUMBER ? FMath::Fmod(OutgoingLoopTime + Dt*OutgoingLoopRate, Length) : 0.f;
        if (BlendAlpha >= 1.f) OutgoingLoop = nullptr;
    }
}

FAnimInstanceProxy* UFatZombieAnimInstance::CreateAnimInstanceProxy() { return new FFatZombieAnimProxy(this); }
void UFatZombieAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }
