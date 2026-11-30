#include "VillageElfMageAnimInstance.h"
#include "../Characters/FPSBodyStaffGrip.h"
#include "../Weapons/Staff/StaffGripPose.h"
#include "Animation/AnimSequence.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "TwoBoneIK.h"

namespace ElfMageAnimConst
{
    constexpr float BaseCrossFadeSec = 0.20f;
    constexpr float StaffSwapFadeSec = 0.14f;
    constexpr float StaffLayerFadeSec = 0.22f;
    constexpr float RefWalkSpeedCM = 175.f;
    constexpr float RefJogSpeedCM = 330.f;
    constexpr float DragonChannelCenterFrac = 0.44f; // Midpoint of extended release plateau (f16..f22)
}

float FElfMageAnimProxy::Ease5(float T)
{
    T = FMath::Clamp(T, 0.f, 1.f);
    return T * T * T * (T * (T * 6.f - 15.f) + 10.f);
}

void FElfMageAnimProxy::SolveTwoBoneIK(
    FCSPose<FCompactPose>& Pose,
    const FBoneReference& End,
    const FTransform& Target,
    const FVector& Pole,
    float Weight)
{
    const FBoneContainer& Bones = Pose.GetPose().GetBoneContainer();
    if (!End.IsValidToEvaluate(Bones) || Weight <= ZERO_ANIMWEIGHT_THRESH) return;
    const FCompactPoseBoneIndex E = End.GetCompactPoseIndex(Bones);
    const FCompactPoseBoneIndex J = Bones.GetParentBoneIndex(E);
    if (J == INDEX_NONE) return;
    const FCompactPoseBoneIndex R = Bones.GetParentBoneIndex(J);
    if (R == INDEX_NONE) return;

    FTransform Root = Pose.GetComponentSpaceTransform(R);
    FTransform Joint = Pose.GetComponentSpaceTransform(J);
    FTransform Tip = Pose.GetComponentSpaceTransform(E);
    const double Upper = FVector::Distance(Root.GetLocation(), Joint.GetLocation());
    const double Lower = FVector::Distance(Joint.GetLocation(), Tip.GetLocation());
    AnimationCore::SolveTwoBoneIK(Root, Joint, Tip, Pole, Target.GetLocation(), Upper, Lower, false, 1.0, 1.0);
    Tip.SetRotation(Target.GetRotation());

    TArray<FBoneTransform, TInlineAllocator<3>> Changes;
    Changes.Emplace(R, Root);
    Changes.Emplace(J, Joint);
    Changes.Emplace(E, Tip);
    Pose.LocalBlendCSBoneTransforms(Changes, Weight);
}

void FElfMageAnimProxy::AnchorStaffArm(FPoseContext& Authored, FCSPose<FCompactPose>& BaseCS) const
{
    // Exact mirror of FPSBodyStaffCarryPose.inl::AnchorStaffArm:
    // keeps the complete native shoulder/elbow/wrist/twist chain oriented cleanly in the
    // live character heading so walk/jog torso lean never swings the 180 cm staff into the robe/railing!
    const FBoneContainer& Bones = Authored.Pose.GetBoneContainer();
    if (!HandR.IsValidToEvaluate(Bones)) return;
    const FCompactPoseBoneIndex Wrist = HandR.GetCompactPoseIndex(Bones);
    const FCompactPoseBoneIndex Elbow = Bones.GetParentBoneIndex(Wrist);
    if (Elbow == INDEX_NONE) return;
    const FCompactPoseBoneIndex Upper = Bones.GetParentBoneIndex(Elbow);
    if (Upper == INDEX_NONE) return;
    const FCompactPoseBoneIndex Clavicle = Bones.GetParentBoneIndex(Upper);
    if (Clavicle == INDEX_NONE) return;
    const FCompactPoseBoneIndex Chest = Bones.GetParentBoneIndex(Clavicle);
    if (Chest == INDEX_NONE) return;

    FCSPose<FCompactPose> SourceCS;
    SourceCS.InitPose(Authored.Pose);
    const FQuat ChestDelta = (BaseCS.GetComponentSpaceTransform(Chest).GetRotation()
        * SourceCS.GetComponentSpaceTransform(Chest).GetRotation().Inverse()).GetNormalized();
    const FVector Forward = ChestDelta.RotateVector(FVector::RightVector);
    const FQuat Heading(FVector::UpVector, FMath::Atan2(-Forward.X, Forward.Y));
    const FQuat Support = Heading * SourceCS.GetComponentSpaceTransform(Upper).GetRotation();
    const FQuat Parent = (BaseCS.GetComponentSpaceTransform(Chest).GetRotation()
        * Authored.Pose[Clavicle].GetRotation()).GetNormalized();
    Authored.Pose[Upper].SetRotation((Parent.Inverse() * Support).GetNormalized());
}

void FElfMageAnimProxy::Initialize(UAnimInstance* InAnimInstance)
{
    FAnimInstanceProxy::Initialize(InAnimInstance);

    Pelvis.BoneName = TEXT("pelvis");
    Spine01.BoneName = TEXT("spine_01");
    Spine03.BoneName = TEXT("spine_03");
    Spine05.BoneName = TEXT("spine_05");
    Neck01.BoneName = TEXT("neck_01");
    Head.BoneName = TEXT("head");
    HandR.BoneName = TEXT("hand_r");
    HandL.BoneName = TEXT("hand_l");
    ClavicleR.BoneName = TEXT("clavicle_r");
    UpperArmR.BoneName = TEXT("upperarm_r");
    LowerArmR.BoneName = TEXT("lowerarm_r");

    FAnimationInitializeContext InitCtx(this);
    BaseCur.Initialize_AnyThread(InitCtx);
    BasePrev.Initialize_AnyThread(InitCtx);
    StaffCur.Initialize_AnyThread(InitCtx);
    StaffPrev.Initialize_AnyThread(InitCtx);
}

void FElfMageAnimProxy::CacheBones()
{
    FAnimInstanceProxy::CacheBones();
    FAnimationCacheBonesContext Context(this);
    BaseCur.CacheBones_AnyThread(Context);
    BasePrev.CacheBones_AnyThread(Context);
    StaffCur.CacheBones_AnyThread(Context);
    StaffPrev.CacheBones_AnyThread(Context);

    const FBoneContainer& Bones = GetRequiredBones();
    Pelvis.Initialize(Bones);
    Spine01.Initialize(Bones);
    Spine03.Initialize(Bones);
    Spine05.Initialize(Bones);
    Neck01.Initialize(Bones);
    Head.Initialize(Bones);
    HandR.Initialize(Bones);
    HandL.Initialize(Bones);
    ClavicleR.Initialize(Bones);
    UpperArmR.Initialize(Bones);
    LowerArmR.Initialize(Bones);

    const FReferenceSkeleton& Ref = Bones.GetReferenceSkeleton();
    const int32 NumCompact = Bones.GetCompactPoseNumBones();
    StaffMotionBones.Init(0, NumCompact);
    RightFingerCompact.Reset();
    RightFingerMeshIndices.Reset();

    const int32 ClavRIdx = Ref.FindBoneIndex(TEXT("clavicle_r"));
    const int32 HandRIdx = Ref.FindBoneIndex(TEXT("hand_r"));
    if (ClavRIdx != INDEX_NONE && HandRIdx != INDEX_NONE)
    {
        for (int32 I = 0; I < NumCompact; ++I)
        {
            const FCompactPoseBoneIndex Compact(I);
            const int32 MeshIdx = Bones.MakeMeshPoseIndex(Compact).GetInt();
            const bool bUnderClav = (MeshIdx == ClavRIdx) || Ref.BoneIsChildOf(MeshIdx, ClavRIdx);
            const bool bChildOfHand = Ref.BoneIsChildOf(MeshIdx, HandRIdx);
            if (bUnderClav && (MeshIdx == HandRIdx || !bChildOfHand))
            {
                StaffMotionBones[I] = 1;
            }
            if (bChildOfHand)
            {
                RightFingerCompact.Add(Compact);
                RightFingerMeshIndices.Add(MeshIdx);
            }
        }
    }
}

void FElfMageAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
    auto* Owner = Cast<UVillageElfMageAnimInstance>(InAnimInstance);
    if (!Owner) return;

    if (Owner->bPendingStaffFingersDirty)
    {
        StaffFingerLocals = Owner->PendingStaffFingerLocals;
        bHasStaffFingers = !StaffFingerLocals.IsEmpty();
        Owner->bPendingStaffFingersDirty = false;
    }

    const bool bSnap = Owner->bPendingSnapImmediate;
    Owner->bPendingSnapImmediate = false;

    DefenseState = Owner->DesiredState;
    bStaffActive = Owner->bDesiredStaffActive;
    MoveSpeedCM = Owner->DesiredMoveSpeedCM;
    AimPitchDeg = FMath::Clamp(Owner->DesiredAimPitchDeg, -42.f, 24.f);
    StateElapsed = Owner->DesiredStateElapsed;
    StateDuration = FMath::Max(0.08f, Owner->DesiredStateDuration);
    DeskIdlePhase = Owner->DesiredDeskIdlePhase;

    // 1. Choose full-body base clip (Idle / Walk / Jog)
    UAnimSequence* TargetBase = Owner->ClipIdle.Get();
    float BaseRate = 1.f;
    switch (DefenseState)
    {
    case EElfMageDefenseState::MovingToBalcony:
        if (MoveSpeedCM > 245.f && Owner->ClipJog)
        {
            TargetBase = Owner->ClipJog.Get();
            BaseRate = FMath::Clamp(MoveSpeedCM / ElfMageAnimConst::RefJogSpeedCM, 0.85f, 1.25f);
        }
        else if (MoveSpeedCM > 20.f && Owner->ClipWalk)
        {
            TargetBase = Owner->ClipWalk.Get();
            BaseRate = FMath::Clamp(MoveSpeedCM / ElfMageAnimConst::RefWalkSpeedCM, 0.80f, 1.35f);
        }
        break;
    case EElfMageDefenseState::Repositioning:
    case EElfMageDefenseState::ReturningToDesk:
        if (MoveSpeedCM > 250.f && Owner->ClipJog)
        {
            TargetBase = Owner->ClipJog.Get();
            BaseRate = FMath::Clamp(MoveSpeedCM / ElfMageAnimConst::RefJogSpeedCM, 0.82f, 1.20f);
        }
        else if (MoveSpeedCM > 14.f && Owner->ClipWalk)
        {
            TargetBase = Owner->ClipWalk.Get();
            BaseRate = FMath::Clamp(MoveSpeedCM / ElfMageAnimConst::RefWalkSpeedCM, 0.72f, 1.35f);
        }
        break;
    default:
        TargetBase = Owner->ClipIdle.Get();
        BaseRate = 1.f;
        break;
    }

    if (TargetBase && TargetBase != LastBaseClip)
    {
        if (LastBaseClip && !bSnap)
        {
            PrevBaseClip = LastBaseClip;
            BasePrevTime = BaseCurTime;
            BaseBlendAlpha = 0.f;
        }
        else
        {
            PrevBaseClip = nullptr;
            BaseBlendAlpha = 1.f;
        }
        LastBaseClip = TargetBase;
        BaseCurTime = (DefenseState == EElfMageDefenseState::AtDesk) ? DeskIdlePhase : 0.f;
    }

    if (LastBaseClip)
    {
        const float Len = FMath::Max(0.01f, LastBaseClip->GetPlayLength());
        BaseCurTime = FMath::Fmod(FMath::Max(0.f, BaseCurTime + DeltaSeconds * BaseRate), Len);
        BaseCur.SetSequence(LastBaseClip);
        BaseCur.SetShouldLoop(true);
        BaseCur.SetTeleportToExplicitTime(true);
        BaseCur.SetExplicitTime(BaseCurTime);
    }
    if (PrevBaseClip && BaseBlendAlpha < 1.f)
    {
        BaseBlendAlpha = FMath::Min(1.f, BaseBlendAlpha + DeltaSeconds / ElfMageAnimConst::BaseCrossFadeSec);
        const float PrevLen = FMath::Max(0.01f, PrevBaseClip->GetPlayLength());
        BasePrevTime = FMath::Fmod(FMath::Max(0.f, BasePrevTime + DeltaSeconds), PrevLen);
        BasePrev.SetSequence(PrevBaseClip);
        BasePrev.SetShouldLoop(true);
        BasePrev.SetTeleportToExplicitTime(true);
        BasePrev.SetExplicitTime(BasePrevTime);
        if (BaseBlendAlpha >= 1.f) PrevBaseClip = nullptr;
    }

    // 2. Choose right-arm Staff clip (Carry / CastGather / CastRelease / Heavy / DragonBreath)
    UAnimSequence* TargetStaff = Owner->ClipStaffCarry.Get();
    bool bStaffLoop = true;
    float StaffSampleFrac = 0.f;
    switch (DefenseState)
    {
    case EElfMageDefenseState::CastGatherFast:
        TargetStaff = Owner->ClipCastGatherFast ? Owner->ClipCastGatherFast.Get() : TargetStaff;
        bStaffLoop = false;
        StaffSampleFrac = FMath::Clamp(StateElapsed / StateDuration, 0.f, 1.f);
        break;
    case EElfMageDefenseState::CastReleaseFast:
        TargetStaff = Owner->ClipCastReleaseFast ? Owner->ClipCastReleaseFast.Get() : TargetStaff;
        bStaffLoop = false;
        StaffSampleFrac = FMath::Clamp(StateElapsed / StateDuration, 0.f, 1.f);
        break;
    case EElfMageDefenseState::CastGatherHeavy:
        TargetStaff = Owner->ClipCastGatherHeavy ? Owner->ClipCastGatherHeavy.Get()
            : (Owner->ClipCastGatherFast ? Owner->ClipCastGatherFast.Get() : TargetStaff);
        bStaffLoop = false;
        StaffSampleFrac = FMath::Clamp(StateElapsed / StateDuration, 0.f, 1.f);
        break;
    case EElfMageDefenseState::CastReleaseHeavy:
        TargetStaff = Owner->ClipCastReleaseHeavy ? Owner->ClipCastReleaseHeavy.Get()
            : (Owner->ClipCastReleaseFast ? Owner->ClipCastReleaseFast.Get() : TargetStaff);
        bStaffLoop = false;
        StaffSampleFrac = FMath::Clamp(StateElapsed / StateDuration, 0.f, 1.f);
        break;
    case EElfMageDefenseState::ChannelDragonBreath:
        TargetStaff = Owner->ClipCastReleaseFast ? Owner->ClipCastReleaseFast.Get() : TargetStaff;
        bStaffLoop = false;
        ChannelClock += DeltaSeconds;
        // Gentle living arcane oscillation inside the extended forward release plateau!
        StaffSampleFrac = ElfMageAnimConst::DragonChannelCenterFrac + FMath::Sin(ChannelClock * 4.2f) * 0.032f;
        break;
    default:
        TargetStaff = Owner->ClipStaffCarry.Get();
        bStaffLoop = true;
        break;
    }

    if (TargetStaff && TargetStaff != LastStaffClip)
    {
        if (LastStaffClip && !bSnap)
        {
            PrevStaffClip = LastStaffClip;
            StaffPrevTime = StaffCurTime;
            StaffSwapAlpha = 0.f;
        }
        else
        {
            PrevStaffClip = nullptr;
            StaffSwapAlpha = 1.f;
        }
        LastStaffClip = TargetStaff;
    }

    CarryClock += DeltaSeconds * 0.35f;
    if (LastStaffClip)
    {
        const float Len = FMath::Max(0.01f, LastStaffClip->GetPlayLength());
        StaffCurTime = bStaffLoop ? FMath::Fmod(FMath::Max(0.f, CarryClock), Len) : FMath::Clamp(StaffSampleFrac, 0.f, 1.f) * Len;
        StaffCur.SetSequence(LastStaffClip);
        StaffCur.SetShouldLoop(bStaffLoop);
        StaffCur.SetTeleportToExplicitTime(true);
        StaffCur.SetExplicitTime(StaffCurTime);
    }
    if (PrevStaffClip && StaffSwapAlpha < 1.f)
    {
        StaffSwapAlpha = FMath::Min(1.f, StaffSwapAlpha + DeltaSeconds / ElfMageAnimConst::StaffSwapFadeSec);
        StaffPrev.SetSequence(PrevStaffClip);
        StaffPrev.SetShouldLoop(false);
        StaffPrev.SetTeleportToExplicitTime(true);
        StaffPrev.SetExplicitTime(StaffPrevTime);
        if (StaffSwapAlpha >= 1.f) PrevStaffClip = nullptr;
    }

    // 3. Smoothly update procedural upper-body & left-arm arcane dynamics
    const float TargetStaffLayer = (bStaffActive && LastStaffClip) ? 1.f : 0.f;
    const bool bIsGather = (DefenseState == EElfMageDefenseState::CastGatherFast || DefenseState == EElfMageDefenseState::CastGatherHeavy);
    const bool bIsRelease = (DefenseState == EElfMageDefenseState::CastReleaseFast || DefenseState == EElfMageDefenseState::CastReleaseHeavy);
    const bool bIsChannel = (DefenseState == EElfMageDefenseState::ChannelDragonBreath);

    const float ReleasePulse = bIsRelease
        ? Ease5(FMath::Clamp(StaffSampleFrac / 0.28f, 0.f, 1.f)) * (1.f - Ease5(FMath::Clamp((StaffSampleFrac - 0.62f) / 0.38f, 0.f, 1.f)))
        : 0.f;
    const float TargetGather = bIsGather ? Ease5(StaffSampleFrac) : 0.f;
    const float TargetRelease = bIsChannel ? 1.f : ReleasePulse;
    const float TargetChannel = bIsChannel ? 1.f : 0.f;
    const float TargetLeftArcane = bIsChannel ? 1.f : (bIsGather ? Ease5(StaffSampleFrac) : ReleasePulse);

    if (bSnap)
    {
        StaffLayerWeight = TargetStaffLayer;
        SmoothedAimPitch = AimPitchDeg;
        GatherCoilWeight = TargetGather;
        ReleaseCommitWeight = TargetRelease;
        ChannelWeight = TargetChannel;
        LeftArcaneWeight = TargetLeftArcane;
    }
    else
    {
        StaffLayerWeight = FMath::FInterpConstantTo(StaffLayerWeight, TargetStaffLayer, DeltaSeconds, 1.f / ElfMageAnimConst::StaffLayerFadeSec);
        SmoothedAimPitch = FMath::FInterpTo(SmoothedAimPitch, AimPitchDeg, DeltaSeconds, 8.5f);
        GatherCoilWeight = FMath::FInterpTo(GatherCoilWeight, TargetGather, DeltaSeconds, 12.f);
        ReleaseCommitWeight = FMath::FInterpTo(ReleaseCommitWeight, TargetRelease, DeltaSeconds, 14.f);
        ChannelWeight = FMath::FInterpTo(ChannelWeight, TargetChannel, DeltaSeconds, 9.f);
        LeftArcaneWeight = FMath::FInterpTo(LeftArcaneWeight, TargetLeftArcane, DeltaSeconds, 10.f);
    }
}

void FElfMageAnimProxy::Update(float DeltaSeconds)
{
    FAnimInstanceProxy::Update(DeltaSeconds);
    FAnimationUpdateContext UpdateCtx(this, DeltaSeconds);
    if (LastBaseClip) BaseCur.Update_AnyThread(UpdateCtx);
    if (PrevBaseClip && BaseBlendAlpha < 1.f) BasePrev.Update_AnyThread(UpdateCtx);
    if (LastStaffClip && StaffLayerWeight > ZERO_ANIMWEIGHT_THRESH) StaffCur.Update_AnyThread(UpdateCtx);
    if (PrevStaffClip && StaffSwapAlpha < 1.f && StaffLayerWeight > ZERO_ANIMWEIGHT_THRESH) StaffPrev.Update_AnyThread(UpdateCtx);
}

bool FElfMageAnimProxy::Evaluate(FPoseContext& Output)
{
    if (!LastBaseClip)
    {
        Output.ResetToRefPose();
        return true;
    }

    // 1. Evaluate smoothly cross-faded full-body base pose
    BaseCur.Evaluate_AnyThread(Output);
    if (PrevBaseClip && BaseBlendAlpha < 1.f)
    {
        FPoseContext PrevOut(Output);
        BasePrev.Evaluate_AnyThread(PrevOut);
        const float SmoothA = Ease5(BaseBlendAlpha);
        const int32 Num = Output.Pose.GetNumBones();
        for (int32 I = 0; I < Num; ++I)
        {
            const FCompactPoseBoneIndex B(I);
            Output.Pose[B].Blend(PrevOut.Pose[B], Output.Pose[B], SmoothA);
        }
    }

    if (StaffLayerWeight <= ZERO_ANIMWEIGHT_THRESH || !LastStaffClip)
    {
        return true;
    }

    const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
    const int32 NumBones = Bones.GetCompactPoseNumBones();

    // Capture base left-arm reference before torso rotation so free left-hand arcane gesture is grounded in clean chest space
    FCSPose<FCompactPose> BaseCS;
    BaseCS.InitPose(Output.Pose);

    // 2. Evaluate right-arm Staff Carry / Cast donor pose & cross-fade seamlessly
    FPoseContext StaffPose(Output);
    StaffCur.Evaluate_AnyThread(StaffPose);
    if (PrevStaffClip && StaffSwapAlpha < 1.f)
    {
        FPoseContext PrevStaff(Output);
        StaffPrev.Evaluate_AnyThread(PrevStaff);
        const float SAlpha = Ease5(StaffSwapAlpha);
        for (int32 I = 0; I < NumBones; ++I)
        {
            if (!StaffMotionBones.IsValidIndex(I) || !StaffMotionBones[I]) continue;
            const FCompactPoseBoneIndex B(I);
            StaffPose.Pose[B].Blend(PrevStaff.Pose[B], StaffPose.Pose[B], SAlpha);
        }
    }

    // Anchor donor arm cleanly into live character heading (eliminates walk/jog torso sway dragging the 180 cm staff!)
    AnchorStaffArm(StaffPose, BaseCS);

    const float SmoothLayer = Ease5(StaffLayerWeight);
    for (int32 I = 0; I < NumBones; ++I)
    {
        if (!StaffMotionBones.IsValidIndex(I) || !StaffMotionBones[I]) continue;
        const FCompactPoseBoneIndex B(I);
        Output.Pose[B].Blend(Output.Pose[B], StaffPose.Pose[B], SmoothLayer);
    }

    // 3. Apply exact Player StaffGripPose curled finger grasp onto right hand!
    if (bHasStaffFingers)
    {
        for (int32 K = 0; K < RightFingerCompact.Num(); ++K)
        {
            const int32 MeshIdx = RightFingerMeshIndices[K];
            if (StaffFingerLocals.IsValidIndex(MeshIdx))
            {
                const FCompactPoseBoneIndex B = RightFingerCompact[K];
                Output.Pose[B].Blend(Output.Pose[B], StaffFingerLocals[MeshIdx], SmoothLayer);
            }
        }
    }

    // 4. Organic Archmage Balcony AimPitch, Torso Coil, Head Gaze & Free Left-Arm Arcane Balance!
    FCSPose<FCompactPose> FinalCS;
    FinalCS.InitPose(Output.Pose);
    const FTransform BaseLeftHand = HandL.IsValidToEvaluate(Bones)
        ? FinalCS.GetComponentSpaceTransform(HandL.GetCompactPoseIndex(Bones))
        : FTransform::Identity;

    const float CastActivity = FMath::Clamp(GatherCoilWeight + ReleaseCommitWeight, 0.f, 1.f);
    const float PitchToApply = SmoothedAimPitch * SmoothLayer;
    const float TorsoYawDeg = (GatherCoilWeight * 6.0f - ReleaseCommitWeight * 4.5f) * SmoothLayer;
    const float TorsoPitchDeg = PitchToApply * (0.18f + 0.24f * ReleaseCommitWeight)
        + (GatherCoilWeight * 2.5f - ReleaseCommitWeight * 2.2f) * SmoothLayer;
    const float ChannelBreathDeg = ChannelWeight * FMath::Sin(ChannelClock * 5.2f) * 1.4f;

    if (Spine01.IsValidToEvaluate(Bones) && (FMath::Abs(TorsoYawDeg) > 0.1f || FMath::Abs(TorsoPitchDeg + ChannelBreathDeg) > 0.1f))
    {
        const FCompactPoseBoneIndex CIdx = Spine01.GetCompactPoseIndex(Bones);
        FTransform ChestCS = FinalCS.GetComponentSpaceTransform(CIdx);
        const FQuat Delta = (FQuat(FVector::UpVector, FMath::DegreesToRadians(TorsoYawDeg))
            * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(TorsoPitchDeg + ChannelBreathDeg))).GetNormalized();
        ChestCS.SetRotation((Delta * ChestCS.GetRotation()).GetNormalized());
        TArray<FBoneTransform, TInlineAllocator<1>> Ch;
        Ch.Emplace(CIdx, ChestCS);
        FinalCS.LocalBlendCSBoneTransforms(Ch, 1.f);
    }

    // Subtle shoulder AimPitch so the glowing magma crystal aims straight down over the 103 cm balustrade at street monsters!
    if (UpperArmR.IsValidToEvaluate(Bones) && FMath::Abs(PitchToApply) > 0.4f)
    {
        const float ArmPitchMul = 0.16f + 0.26f * GatherCoilWeight + 0.36f * ReleaseCommitWeight;
        const float ArmPitchDeg = FMath::Clamp(PitchToApply * ArmPitchMul, -28.f, 18.f);
        const FCompactPoseBoneIndex UIdx = UpperArmR.GetCompactPoseIndex(Bones);
        FTransform UpperCS = FinalCS.GetComponentSpaceTransform(UIdx);
        const FQuat ArmRot(FVector::ForwardVector, FMath::DegreesToRadians(ArmPitchDeg));
        UpperCS.SetRotation((ArmRot * UpperCS.GetRotation()).GetNormalized());
        TArray<FBoneTransform, TInlineAllocator<1>> Ch;
        Ch.Emplace(UIdx, UpperCS);
        FinalCS.LocalBlendCSBoneTransforms(Ch, 1.f);
    }

    // Attentive head gaze downward toward target below balcony (softly split across neck_01 & head)
    if (Head.IsValidToEvaluate(Bones) && FMath::Abs(PitchToApply) > 0.5f)
    {
        const float GazeDeg = FMath::Clamp(PitchToApply * 0.32f, -18.f, 14.f);
        if (Neck01.IsValidToEvaluate(Bones))
        {
            const FCompactPoseBoneIndex NIdx = Neck01.GetCompactPoseIndex(Bones);
            FTransform NeckCS = FinalCS.GetComponentSpaceTransform(NIdx);
            NeckCS.SetRotation((FQuat(FVector::ForwardVector, FMath::DegreesToRadians(GazeDeg * 0.45f)) * NeckCS.GetRotation()).GetNormalized());
            TArray<FBoneTransform, TInlineAllocator<1>> Ch;
            Ch.Emplace(NIdx, NeckCS);
            FinalCS.LocalBlendCSBoneTransforms(Ch, 1.f);
        }
        const FCompactPoseBoneIndex HIdx = Head.GetCompactPoseIndex(Bones);
        FTransform HeadCS = FinalCS.GetComponentSpaceTransform(HIdx);
        HeadCS.SetRotation((FQuat(FVector::ForwardVector, FMath::DegreesToRadians(GazeDeg * 0.55f)) * HeadCS.GetRotation()).GetNormalized());
        TArray<FBoneTransform, TInlineAllocator<1>> Ch;
        Ch.Emplace(HIdx, HeadCS);
        FinalCS.LocalBlendCSBoneTransforms(Ch, 1.f);
    }

    // Graceful free left-hand arcane focus & balance pose while casting / channeling Dragon Breath
    if (LeftArcaneWeight > 0.02f && HandL.IsValidToEvaluate(Bones))
    {
        const float LW = Ease5(LeftArcaneWeight) * SmoothLayer;
        const FCompactPoseBoneIndex LIdx = HandL.GetCompactPoseIndex(Bones);
        const FCompactPoseBoneIndex LEIdx = Bones.GetParentBoneIndex(LIdx);
        const FCompactPoseBoneIndex LSIdx = (LEIdx != INDEX_NONE) ? Bones.GetParentBoneIndex(LEIdx) : FCompactPoseBoneIndex(INDEX_NONE);
        if (LSIdx != INDEX_NONE)
        {
            const FVector ShoulderL = FinalCS.GetComponentSpaceTransform(LSIdx).GetLocation();
            const FVector ElbowL = FinalCS.GetComponentSpaceTransform(LEIdx).GetLocation();
            const double MaxReach = (FVector::Distance(ShoulderL, ElbowL) + FVector::Distance(ElbowL, BaseLeftHand.GetLocation())) * 0.94;

            // Graceful shoulder-relative arcane focus pose (always 15..20 cm ABOVE the 103 cm balcony rail,
            // elbow tucked naturally beside ribs — zero sideways flare or handrail contact!)
            const float Flare = FMath::Clamp(ReleaseCommitWeight + ChannelWeight, 0.f, 1.f);
            const float PitchLiftZ = FMath::Clamp(PitchToApply * 0.14f, -4.f, 4.f);
            const FVector CastHandGoal = ShoulderL + FVector(
                FMath::Lerp(4.f, 7.f, Flare),
                FMath::Lerp(24.f, 29.f, Flare),
                FMath::Lerp(-17.f, -14.f, Flare) + PitchLiftZ);

            FVector TargetPos = FMath::Lerp(BaseLeftHand.GetLocation(), CastHandGoal, LW);
            const FVector FromSh = TargetPos - ShoulderL;
            if (FromSh.Size() > MaxReach) TargetPos = ShoulderL + FromSh.GetSafeNormal() * MaxReach;

            FTransform GoalLeft = BaseLeftHand;
            GoalLeft.SetLocation(TargetPos);
            const FQuat OpenPalm = (FQuat(FVector::ForwardVector, FMath::DegreesToRadians(28.f * LW))
                * FQuat(FVector::UpVector, FMath::DegreesToRadians(-16.f * LW))
                * BaseLeftHand.GetRotation()).GetNormalized();
            GoalLeft.SetRotation(FQuat::Slerp(BaseLeftHand.GetRotation(), OpenPalm, LW).GetNormalized());

            const FVector PoleL = ShoulderL + FVector(16.f, -6.f, -32.f);
            SolveTwoBoneIK(FinalCS, HandL, GoalLeft, PoleL, LW);
        }
    }

    Output.Pose = FinalCS.GetPose();
    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(FinalCS, Output.Pose);
    return true;
}

void UVillageElfMageAnimInstance::SetClips(
    UAnimSequence* InIdle,
    UAnimSequence* InWalk,
    UAnimSequence* InJog,
    UAnimSequence* InStaffCarry,
    UAnimSequence* InCastGatherFast,
    UAnimSequence* InCastReleaseFast,
    UAnimSequence* InCastGatherHeavy,
    UAnimSequence* InCastReleaseHeavy)
{
    ClipIdle = InIdle;
    ClipWalk = InWalk;
    ClipJog = InJog;
    ClipStaffCarry = InStaffCarry;
    ClipCastGatherFast = InCastGatherFast;
    ClipCastReleaseFast = InCastReleaseFast;
    ClipCastGatherHeavy = InCastGatherHeavy;
    ClipCastReleaseHeavy = InCastReleaseHeavy;
}

void UVillageElfMageAnimInstance::SetStaffFingerPose(const TArray<FTransform>& InMeshLocalFingers)
{
    PendingStaffFingerLocals = InMeshLocalFingers;
    bPendingStaffFingersDirty = true;
}

void UVillageElfMageAnimInstance::InitializeDefaultStaffFingers()
{
    const USkeletalMeshComponent* SkelComp = GetSkelMeshComponent();
    if (!SkelComp || !SkelComp->GetSkeletalMeshAsset()) return;
    auto* ArmsMesh = LoadObject<USkeletalMesh>(nullptr, StaffGripPose::ArmsMeshPath);
    if (!ArmsMesh) return;

    const FReferenceSkeleton& SrcRef = ArmsMesh->GetRefSkeleton();
    TArray<FTransform> Bind = SrcRef.GetRefBonePose();
    for (int32 I = 0; I < Bind.Num(); ++I)
    {
        if (SrcRef.GetParentIndex(I) >= 0) Bind[I] = Bind[I] * Bind[SrcRef.GetParentIndex(I)];
    }
    const auto& Hold = StaffGripPose::Get(ArmsMesh, Bind, 0);
    TArray<FTransform> SourceCS = Hold.Local[0];
    for (int32 I = 0; I < SourceCS.Num(); ++I)
    {
        if (SrcRef.GetParentIndex(I) >= 0) SourceCS[I] = SourceCS[I] * SourceCS[SrcRef.GetParentIndex(I)];
    }
    FFPSBodyGripRig Grip;
    Grip.Initialize(SrcRef, SkelComp->GetSkeletalMeshAsset()->GetRefSkeleton(), TEXT("hand_r"), TEXT("hand_r"));
    if (Grip.IsValid())
    {
        FPSBodyStaffGrip::AdaptMount(Grip, 0);
        TArray<FTransform> FingerLocals;
        if (!FPSBodyStaffGrip::Transfer(Grip, SrcRef, SourceCS, FingerLocals, 0))
        {
            Grip.Transfer(SourceCS, FingerLocals);
        }
        SetStaffFingerPose(FingerLocals);
    }
}

void UVillageElfMageAnimInstance::TickPreviewPose(float DeltaSeconds)
{
    if (USkeletalMeshComponent* SkelComp = GetSkelMeshComponent())
    {
        SkelComp->TickAnimation(DeltaSeconds, false);
        SkelComp->RefreshBoneTransforms();
    }
}

void UVillageElfMageAnimInstance::SetDefenseMotion(
    EElfMageDefenseState InState,
    bool bInStaffActive,
    float InMoveSpeedCM,
    float InAimPitchDeg,
    float InStateElapsed,
    float InStateDuration,
    float InDeskIdlePhase,
    bool bSnapImmediate)
{
    DesiredState = InState;
    bDesiredStaffActive = bInStaffActive;
    DesiredMoveSpeedCM = InMoveSpeedCM;
    DesiredAimPitchDeg = InAimPitchDeg;
    DesiredStateElapsed = InStateElapsed;
    DesiredStateDuration = InStateDuration;
    DesiredDeskIdlePhase = InDeskIdlePhase;
    if (bSnapImmediate) bPendingSnapImmediate = true;
}
