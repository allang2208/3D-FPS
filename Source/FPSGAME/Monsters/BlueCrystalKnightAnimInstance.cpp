#include "BlueCrystalKnightAnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_TransitionPoseEvaluator.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "ReferenceSkeleton.h"
#include "TwoBoneIK.h"

namespace
{
using FKnightBone = FCompactPoseBoneIndex;
using FKnightBodyPose = FCSPose<FCompactPose>;

FKnightBone FindKnightBone(const FBoneContainer& Bones, FName Name)
{
    const int32 Index = Bones.GetPoseBoneIndexForBoneName(Name);
    return Index == INDEX_NONE ? FKnightBone(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index));
}

void PlaceKnightBone(FKnightBodyPose& Pose, FKnightBone Bone, const FTransform& Position)
{
    const FBoneTransform Change(Bone, Position);
    Pose.LocalBlendCSBoneTransforms(MakeArrayView(&Change, 1), 1.f);
}

void TiltKnightBone(FKnightBodyPose& Pose, FKnightBone Bone, const FQuat& Rotation)
{
    if (Bone == INDEX_NONE) return;
    FTransform Part = Pose.GetComponentSpaceTransform(Bone);
    Part.SetRotation((Rotation * Part.GetRotation()).GetNormalized());
    PlaceKnightBone(Pose, Bone, Part);
}

struct FKnightIKLimb
{
    FKnightBone Root{INDEX_NONE}, Joint{INDEX_NONE}, End{INDEX_NONE};

    void Bind(const FBoneContainer& Bones, FName Tip)
    {
        End = FindKnightBone(Bones, Tip);
        Joint = End != INDEX_NONE ? Bones.GetParentBoneIndex(End) : FKnightBone(INDEX_NONE);
        Root = Joint != INDEX_NONE ? Bones.GetParentBoneIndex(Joint) : FKnightBone(INDEX_NONE);
    }

    void Reach(FKnightBodyPose& Pose, const FVector& Target, const FVector& Pole, const FQuat& TipRotation) const
    {
        if (Root == INDEX_NONE) return;
        FTransform Upper = Pose.GetComponentSpaceTransform(Root);
        FTransform Lower = Pose.GetComponentSpaceTransform(Joint);
        FTransform Tip = Pose.GetComponentSpaceTransform(End);
        AnimationCore::SolveTwoBoneIK(Upper, Lower, Tip, Pole, Target, false, 1., 1.);
        Tip.SetRotation(TipRotation);
        const FBoneTransform Changes[] = {{Root, Upper}, {Joint, Lower}, {End, Tip}};
        Pose.LocalBlendCSBoneTransforms(Changes, 1.f);
    }
};

struct FKnightIKHand
{
    FKnightIKLimb Arm;
    FQuat PalmToWrist = FQuat::Identity;

    void Bind(const FBoneContainer& Bones, bool bRight)
    {
        const FName Wrist = bRight ? TEXT("hand_r") : TEXT("hand_l");
        Arm.Bind(Bones, Wrist);
        const auto& Ref = Bones.GetReferenceSkeleton();
        const int32 Hand = Ref.FindBoneIndex(Wrist);
        const int32 Index = Ref.FindBoneIndex(bRight ? TEXT("index_01_r") : TEXT("index_01_l"));
        const int32 Middle = Ref.FindBoneIndex(bRight ? TEXT("middle_01_r") : TEXT("middle_01_l"));
        const int32 Pinky = Ref.FindBoneIndex(bRight ? TEXT("pinky_01_r") : TEXT("pinky_01_l"));
        if (Hand == INDEX_NONE || Index == INDEX_NONE || Middle == INDEX_NONE || Pinky == INDEX_NONE) return;
        const FTransform HandBind = Ref.GetBoneAbsoluteTransform(Hand);
        const FVector Origin = HandBind.GetLocation();
        FVector Palm = (Ref.GetBoneAbsoluteTransform(Index).GetLocation() - Origin)
            ^ (Ref.GetBoneAbsoluteTransform(Pinky).GetLocation() - Origin);
        if (bRight) Palm = -Palm;
        const FVector Fingers = Ref.GetBoneAbsoluteTransform(Middle).GetLocation() - Origin;
        PalmToWrist = (FRotationMatrix::MakeFromXZ(Fingers, Palm).ToQuat().Inverse() * HandBind.GetRotation()).GetNormalized();
    }

    FQuat Facing(const FVector& Fingers, const FVector& Palm) const
    {
        return (FRotationMatrix::MakeFromXZ(Fingers, Palm).ToQuat() * PalmToWrist).GetNormalized();
    }
};

struct FKnightGroundFinger
{
    FKnightBone Joints[3] = {FKnightBone(INDEX_NONE), FKnightBone(INDEX_NONE), FKnightBone(INDEX_NONE)};

    void RestOn(FKnightBodyPose& Pose, const FVector& Ground, const FVector& Up, double Scale) const
    {
        for (int32 I = 0; I < 2; ++I)
        {
            if (Joints[I] == INDEX_NONE || Joints[I + 1] == INDEX_NONE) break;
            const FVector Joint = Pose.GetComponentSpaceTransform(Joints[I]).GetLocation();
            const FVector Segment = Pose.GetComponentSpaceTransform(Joints[I + 1]).GetLocation() - Joint;
            const double Length = Segment.Size();
            if (Length < UE_SMALL_NUMBER) continue;
            const FVector Along = FVector::VectorPlaneProject(Segment, Up).GetSafeNormal();
            if (Along.IsNearlyZero()) continue;
            const double Drop = FMath::Clamp((I == 0 ? 1.6 : 1.0) * Scale - ((Joint - Ground) | Up),
                                             -.65 * Length, .35 * Length);
            const FVector To = Along * FMath::Sqrt(Length * Length - Drop * Drop) + Up * Drop;
            TiltKnightBone(Pose, Joints[I], FQuat::FindBetweenNormals(Segment / Length, To / Length));
        }
    }
};

bool IsLocomotionAnimState(EBlueCrystalKnightAnimState InState)
{
    return InState == EBlueCrystalKnightAnimState::Idle
        || InState == EBlueCrystalKnightAnimState::Walk
        || InState == EBlueCrystalKnightAnimState::Sprint;
}

struct FKnightEvalNode : FAnimNode_Base
{
    FAnimNode_SequenceEvaluator_Standalone PrimaryEval;
    FAnimNode_SequenceEvaluator_Standalone IdleEval;
    FAnimNode_SequenceEvaluator_Standalone WalkEval;
    FAnimNode_SequenceEvaluator_Standalone SprintEval;
    FAnimNode_TransitionPoseEvaluator HistoryPoses[2];

    FBoneReference SpineRoot{TEXT("spine_01")};
    FBoneReference ClavicleL{TEXT("clavicle_l")};
    FBoneReference UpperArmL{TEXT("upperarm_l")};
    FBoneReference UpperArmR{TEXT("upperarm_r")};

    TArray<bool> IsUpperBone;
    TArray<FPerBoneBlendWeight> LayerWeights;
    TArray<FPerBoneBlendWeight> FadeWeights;

    int32 LastHistorySlot = 0;
    int32 CachedBoneCount = 0;
    bool bHasHistory = false;
    uint32 SeenTransitionSerial = 0;
    float FadeDuration = 0.f;
    float FadeElapsed = 0.f;

    // Frame parameters copied safely in PreUpdate
    float MoveAlpha = 0.f;
    float SprintAlpha = 0.f;
    float UpperLayerAlpha = 0.f;
    bool bPhase2 = false;
    EBlueCrystalKnightAnimState CurState = EBlueCrystalKnightAnimState::Idle;
    float PendingFadeSeconds = 0.f;
    float KneelElapsed = 0.f;
    FVector KneelFloor = FVector::ZeroVector;
    FVector KneelFloorUp = FVector::UpVector;

    // Single-knee kneeling IK rig (adapted & armor-tuned from ArtisanWoundedAnimInstance for 1.40x SK_BlueCrystalKnight!)
    FKnightIKLimb KneelRightLeg, KneelLeftLeg;
    FKnightIKHand KneelRightHand, KneelLeftHand;
    FKnightGroundFinger KneelFingers[5];
    FKnightBone KneelPelvis{INDEX_NONE}, KneelLowerSpine{INDEX_NONE}, KneelUpperSpine{INDEX_NONE}, KneelNeck{INDEX_NONE}, KneelToes{INDEX_NONE};
    int32 KneelRigSerial = INDEX_NONE;

    void BindKneelBones(const FBoneContainer& Bones)
    {
        KneelRigSerial = Bones.GetSerialNumber();
        KneelPelvis = FindKnightBone(Bones, TEXT("pelvis"));
        KneelLowerSpine = FindKnightBone(Bones, TEXT("spine_01"));
        KneelUpperSpine = FindKnightBone(Bones, TEXT("spine_03"));
        KneelNeck = FindKnightBone(Bones, TEXT("neck_01"));
        KneelToes = FindKnightBone(Bones, TEXT("ball_r"));
        KneelRightLeg.Bind(Bones, TEXT("foot_r"));
        KneelLeftLeg.Bind(Bones, TEXT("foot_l"));
        KneelRightHand.Bind(Bones, true);
        KneelLeftHand.Bind(Bones, false);
        const TCHAR* Digits[] = {TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")};
        for (int32 Digit = 0; Digit < UE_ARRAY_COUNT(Digits); ++Digit)
        {
            for (int32 Joint = 0; Joint < 3; ++Joint)
            {
                KneelFingers[Digit].Joints[Joint] = FindKnightBone(Bones, *FString::Printf(TEXT("%s_0%d_r"), Digits[Digit], Joint + 1));
            }
        }
    }

    void ApplyKnightSingleKneeKneel(FPoseContext& Output)
    {
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        if (KneelRigSerial != Bones.GetSerialNumber()) BindKneelBones(Bones);
        if (KneelPelvis == INDEX_NONE || KneelLeftLeg.Root == INDEX_NONE || KneelRightLeg.Root == INDEX_NONE) return;

        // Capture live standing idle pose before solving symmetric RefPose-aligned single-knee kneel
        // (avoids 45 deg hip twist from CombatIdle2H01 while preserving smooth 0.56s descent blend!).
        const float Weight = FMath::SmoothStep(0.f, 0.56f, KneelElapsed);
        FCompactPose Before;
        if (Weight < 1.f) Before.CopyBonesFrom(Output.Pose);

        Output.ResetToRefPose();
        FKnightBodyPose Pose;
        Pose.InitPose(Output.Pose);
        auto At = [&Pose](FKnightBone Bone) { return Pose.GetComponentSpaceTransform(Bone).GetLocation(); };
        const FVector Up = KneelFloorUp;
        const FVector Right = FVector::VectorPlaneProject(At(KneelRightLeg.Root) - At(KneelLeftLeg.Root), Up).GetSafeNormal();
        const FVector Front = (Right ^ Up).GetSafeNormal();
        if (Front.IsNearlyZero()) return;
        auto OnFloor = [&](const FVector& Point) { return FVector::PointPlaneProject(Point, KneelFloor, Up); };
        auto Lean = [&](double Degrees) { return FQuat(Right, FMath::DegreesToRadians(Degrees)); };

        const FVector HipStart = At(KneelRightLeg.Root);
        const double Thigh = FVector::Distance(HipStart, At(KneelRightLeg.Joint));
        const double Shin = FVector::Distance(At(KneelRightLeg.Joint), At(KneelRightLeg.End));
        const double Size = Thigh / 39.0;
        const FTransform BackFoot = Pose.GetComponentSpaceTransform(KneelRightLeg.End);
        const FTransform FrontFoot = Pose.GetComponentSpaceTransform(KneelLeftLeg.End);
        const FVector ToeDirection = KneelToes != INDEX_NONE
            ? (At(KneelToes) - BackFoot.GetLocation()).GetSafeNormal()
            : (Front - 0.55 * Up).GetSafeNormal();
        const FQuat Slope = FQuat::FindBetweenNormals(FVector::UpVector, Up);

        // Armor-tuned right knee plate clearance (6.4*Size vs blacksmith's 5.2*Size so armored greave never clips stone!)
        const FVector NearHip = OnFloor(HipStart) + Up * (6.4 * Size + 0.72 * Thigh);
        const FVector GroundKnee = OnFloor(HipStart) + Front * (0.71 * Thigh) + Up * (6.4 * Size);
        const double HeelRise = 5.4 * Size;
        const FVector BackAnkle = GroundKnee - Front * FMath::Sqrt(FMath::Max(0., Shin * Shin - HeelRise * HeelRise)) + Up * HeelRise;
        const FVector FrontAnkle = OnFloor(At(KneelLeftLeg.Root)) + Front * (0.93 * Thigh) - Right * (5.2 * Size)
            + Up * FMath::Clamp(FrontFoot.GetLocation().Z, 6.5 * Size, 12.5 * Size);

        // Dignified battle-weary knight posture: upright enough for glowing visor to face the player during dialogue!
        FTransform Hips = Pose.GetComponentSpaceTransform(KneelPelvis);
        const FVector Socket = Hips.InverseTransformPosition(HipStart);
        const FQuat SideLean(Front, FMath::DegreesToRadians(-8.5));
        Hips.SetRotation((SideLean * Lean(36.0) * Slope * Hips.GetRotation()).GetNormalized());
        Hips.AddToTranslation(NearHip - Hips.TransformPosition(Socket));
        PlaceKnightBone(Pose, KneelPelvis, Hips);

        const FQuat Boot = FQuat::FindBetweenNormals(ToeDirection, (-Front - 0.38 * Up).GetSafeNormal());
        KneelRightLeg.Reach(Pose, BackAnkle, GroundKnee, (Boot * BackFoot.GetRotation()).GetNormalized());
        KneelLeftLeg.Reach(Pose, FrontAnkle, NearHip + Front * 85.0 * Size - Right * 35.0 * Size,
                           (Slope * FrontFoot.GetRotation()).GetNormalized());

        const FVector Knee = At(KneelLeftLeg.Joint);
        const FVector Palm = OnFloor(GroundKnee) + Front * (16.5 * Size) + Right * (12.5 * Size) + Up * (3.9 * Size);

        const double Breath = FMath::Sin(KneelElapsed * 1.55);
        TiltKnightBone(Pose, KneelLowerSpine, Lean(12.0 + 1.05 * Breath));
        TiltKnightBone(Pose, KneelUpperSpine, Lean(6.5 + 0.60 * Breath));
        // Lift visor cleanly toward approaching player
        TiltKnightBone(Pose, KneelNeck, Lean(-22.0 + 0.85 * Breath));

        if (KneelRightHand.Arm.Root != INDEX_NONE && KneelLowerSpine != INDEX_NONE)
        {
            const FVector Shoulder = At(KneelRightHand.Arm.Root);
            const double Reach = 0.97 * (FVector::Distance(Shoulder, At(KneelRightHand.Arm.Joint))
                + FVector::Distance(At(KneelRightHand.Arm.Joint), At(KneelRightHand.Arm.End)));
            const FVector Radial = Shoulder - At(KneelLowerSpine);
            const double Run = FVector::VectorPlaneProject(Shoulder - Palm, Up).Size();
            const double MaxHeight = FMath::Sqrt(FMath::Max(0., Reach * Reach - Run * Run));
            const double Excess = ((Shoulder - Palm) | Up) - MaxHeight;
            if (Excess > 0. && !Radial.IsNearlyZero())
            {
                const double LowerHeight = FMath::Clamp((Radial | Up) - Excess, -Radial.Size(), Radial.Size());
                const FVector To = FVector::VectorPlaneProject(Radial, Up).GetSafeNormal()
                    * FMath::Sqrt(FMath::Max(0., Radial.SizeSquared() - LowerHeight * LowerHeight)) + Up * LowerHeight;
                TiltKnightBone(Pose, KneelLowerSpine, FQuat::FindBetweenNormals(Radial.GetSafeNormal(), To.GetSafeNormal()));
            }
            KneelRightHand.Arm.Reach(Pose, Palm, At(KneelRightHand.Arm.Root) + (Right * 30.0 - Front * 14.0) * Size,
                                     KneelRightHand.Facing(Front + 0.14 * Right, -Up));
            for (const FKnightGroundFinger& Finger : KneelFingers) Finger.RestOn(Pose, KneelFloor, Up, Size);
        }
        if (KneelLeftHand.Arm.Root != INDEX_NONE)
        {
            // Rest armored crystal-gauntleted left forearm/hand naturally over raised left knee
            const FVector Rest = Knee + (Up * 6.8 - Front * 3.8 - Right * 1.2) * Size;
            KneelLeftHand.Arm.Reach(Pose, Rest, At(KneelLeftHand.Arm.Root) - (Right * 32.0 + Front * 12.0) * Size,
                                    KneelLeftHand.Facing(Front + 0.22 * Right - 0.28 * Up, -Up));
        }

        // Smooth 0.56s descent onto one knee from standing Idle base pose
        FKnightBodyPose::ConvertComponentPosesToLocalPosesSafe(Pose, Output.Pose);
        if (Weight < 1.f)
        {
            for (FKnightBone Bone : Output.Pose.ForEachBoneIndex())
            {
                const FTransform Kneeling = Output.Pose[Bone];
                Output.Pose[Bone].Blend(Before[Bone], Kneeling, Weight);
            }
        }
    }

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
    {
        PrimaryEval.Initialize_AnyThread(Context);
        IdleEval.Initialize_AnyThread(Context);
        WalkEval.Initialize_AnyThread(Context);
        SprintEval.Initialize_AnyThread(Context);
        HistoryPoses[0].Initialize_AnyThread(Context);
        HistoryPoses[1].Initialize_AnyThread(Context);
        bHasHistory = false;
        CachedBoneCount = 0;
        FadeDuration = FadeElapsed = PendingFadeSeconds = 0.f;
    }

    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        PrimaryEval.CacheBones_AnyThread(Context);
        IdleEval.CacheBones_AnyThread(Context);
        WalkEval.CacheBones_AnyThread(Context);
        SprintEval.CacheBones_AnyThread(Context);
        HistoryPoses[0].CacheBones_AnyThread(Context);
        HistoryPoses[1].CacheBones_AnyThread(Context);
        // Reset cached crossfade history on every LOD / RequiredBones change so bone layouts never mismatch!
        bHasHistory = false;
        FadeDuration = FadeElapsed = PendingFadeSeconds = 0.f;

        const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        SpineRoot.Initialize(Bones);
        ClavicleL.Initialize(Bones);
        UpperArmL.Initialize(Bones);
        UpperArmR.Initialize(Bones);

        const int32 NumBones = Bones.GetCompactPoseNumBones();
        CachedBoneCount = NumBones;
        IsUpperBone.Init(false, NumBones);
        LayerWeights.SetNum(NumBones);
        FadeWeights.SetNum(NumBones);

        if (SpineRoot.IsValidToEvaluate(Bones))
        {
            const FCompactPoseBoneIndex SpineIdx = SpineRoot.GetCompactPoseIndex(Bones);
            for (int32 I = 0; I < NumBones; ++I)
            {
                for (FCompactPoseBoneIndex B(I); B != INDEX_NONE; B = Bones.GetParentBoneIndex(B))
                {
                    if (B == SpineIdx)
                    {
                        IsUpperBone[I] = true;
                        break;
                    }
                }
            }
        }
    }

    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
    {
        FadeElapsed = FMath::Min(FadeDuration, FadeElapsed + Context.GetDeltaTime());
        PrimaryEval.Update_AnyThread(Context);
        IdleEval.Update_AnyThread(Context);
        WalkEval.Update_AnyThread(Context);
        SprintEval.Update_AnyThread(Context);
    }

    void EvaluateLocomotionPose(FPoseContext& Out)
    {
        const bool bHasIdle = (IdleEval.GetSequence() != nullptr);
        const bool bHasWalk = (WalkEval.GetSequence() != nullptr);
        const bool bHasSprint = (SprintEval.GetSequence() != nullptr);

        if (MoveAlpha <= 0.005f || (!bHasWalk && !bHasSprint))
        {
            if (bHasIdle) IdleEval.Evaluate_AnyThread(Out);
            else if (PrimaryEval.GetSequence() != nullptr) PrimaryEval.Evaluate_AnyThread(Out);
            else Out.ResetToRefPose();
            return;
        }

        // 1. Evaluate phase-synced Walk <-> Sprint moving pose
        auto EvalMovePose = [&](FPoseContext& Dest)
        {
            if (!bHasSprint || SprintAlpha <= 0.005f)
            {
                if (bHasWalk) WalkEval.Evaluate_AnyThread(Dest);
                else if (bHasIdle) IdleEval.Evaluate_AnyThread(Dest);
                else Dest.ResetToRefPose();
            }
            else if (!bHasWalk || SprintAlpha >= 0.995f)
            {
                SprintEval.Evaluate_AnyThread(Dest);
            }
            else
            {
                WalkEval.Evaluate_AnyThread(Dest);
                FPoseContext SprintPose(Dest);
                SprintEval.Evaluate_AnyThread(SprintPose);
                FAnimationPoseData Blended(Dest);
                const FAnimationPoseData Target(SprintPose);
                // WeightOfPoseOne = 1 - SprintAlpha (exact UE BlendTwoPosesTogetherInPlace convention)
                FAnimationRuntime::BlendTwoPosesTogetherInPlace(Blended, Target, 1.f - SprintAlpha);
            }
        };

        if (MoveAlpha >= 0.995f || !bHasIdle)
        {
            EvalMovePose(Out);
            return;
        }

        // 2. Smoothly blend Idle <-> MovePose by MoveAlpha (eliminates any low-speed moonwalking!)
        IdleEval.Evaluate_AnyThread(Out);
        FPoseContext MovePose(Out);
        EvalMovePose(MovePose);
        FAnimationPoseData OutData(Out);
        const FAnimationPoseData MoveData(MovePose);
        FAnimationRuntime::BlendTwoPosesTogetherInPlace(OutData, MoveData, 1.f - MoveAlpha);
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        const bool bUsesLocomotionBase = IsLocomotionAnimState(CurState) || CurState == EBlueCrystalKnightAnimState::JudgmentCharge;

        // 1. Evaluate current raw pose (continuous 3-way locomotion + optional upper-body layer, OR full-body combat clip)
        if (bUsesLocomotionBase)
        {
            EvaluateLocomotionPose(Output);

            const bool bLayerUpper = (UpperLayerAlpha > 0.01f && PrimaryEval.GetSequence() != nullptr)
                && (CurState == EBlueCrystalKnightAnimState::JudgmentCharge || MoveAlpha > 0.005f);
            if (bLayerUpper)
            {
                FPoseContext UpperPose(Output);
                PrimaryEval.Evaluate_AnyThread(UpperPose);

                const int32 N = LayerWeights.Num();
                for (int32 I = 0; I < N; ++I)
                {
                    LayerWeights[I].SourceIndex = 0;
                    LayerWeights[I].BlendWeight = IsUpperBone[I] ? UpperLayerAlpha : 0.f;
                }
                FPoseContext BaseCopy(Output);
                BaseCopy = Output;
                FAnimationPoseData OutData(Output);
                FAnimationRuntime::BlendPosesPerBoneFilter(
                    BaseCopy.Pose, MakeArrayView(&UpperPose.Pose, 1),
                    BaseCopy.Curve, MakeArrayView(&UpperPose.Curve, 1),
                    BaseCopy.CustomAttributes, MakeArrayView(&UpperPose.CustomAttributes, 1),
                    OutData, LayerWeights,
                    FAnimationRuntime::EBlendPosesPerBoneFilterFlags::MeshSpaceRotation,
                    ECurveBlendOption::UseBasePose);
            }
        }
        else if (CurState == EBlueCrystalKnightAnimState::Kneel)
        {
            // Base idle pose deformed smoothly by our armor-tuned Blacksmith Two-Bone IK single-knee kneel!
            if (IdleEval.GetSequence() != nullptr) IdleEval.Evaluate_AnyThread(Output);
            else Output.ResetToRefPose();
            ApplyKnightSingleKneeKneel(Output);
        }
        else if (PrimaryEval.GetSequence() != nullptr)
        {
            PrimaryEval.Evaluate_AnyThread(Output);
        }
        else
        {
            EvaluateLocomotionPose(Output);
        }

        // 2. Phase 2 Single-Handed Sword Optimization:
        //    Entire left arm (`upperarm_l`+) is cleanly stripped at the shoulder socket — only gently poise
        //    `clavicle_l` so the towering left sapphire crystal pauldron sits proud and balanced!
        if (bPhase2 && CurState != EBlueCrystalKnightAnimState::Phase2ArmRip
            && CurState != EBlueCrystalKnightAnimState::CrystalVolley
            && CurState != EBlueCrystalKnightAnimState::Kneel
            && CurState != EBlueCrystalKnightAnimState::Death)
        {
            const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
            if (ClavicleL.IsValidToEvaluate(Bones))
            {
                const FCompactPoseBoneIndex Idx = ClavicleL.GetCompactPoseIndex(Bones);
                const FTransform RefX = Bones.GetRefPoseTransform(Idx);
                const FQuat TargetQ = RefX.GetRotation() * FRotator(0.f, 6.f, 4.f).Quaternion();
                Output.Pose[Idx].SetRotation(FQuat::Slerp(Output.Pose[Idx].GetRotation(), TargetQ, 0.55f).GetNormalized());
            }
        }

        // 3. Smooth mesh-space crossfade across combat transitions (LOD-safe bone count check!)
        if (PendingFadeSeconds > 0.f)
        {
            LastHistorySlot = 1 - LastHistorySlot;
            FadeDuration = bHasHistory ? PendingFadeSeconds : 0.f;
            FadeElapsed = 0.f;
            PendingFadeSeconds = 0.f;
        }
        if (bHasHistory && FadeElapsed < FadeDuration && FadeDuration > 0.005f
            && Output.Pose.GetNumBones() == CachedBoneCount)
        {
            FPoseContext PrevPose(Output);
            HistoryPoses[1 - LastHistorySlot].Evaluate_AnyThread(PrevPose);
            const float OldWeight = 1.f - FMath::SmoothStep(0.f, FadeDuration, FadeElapsed);
            if (OldWeight > 0.005f && PrevPose.Pose.GetNumBones() == Output.Pose.GetNumBones())
            {
                FPoseContext CurCopy(Output);
                CurCopy = Output;
                FAnimationPoseData OutData(Output);
                const int32 N = FadeWeights.Num();
                for (int32 I = 0; I < N; ++I)
                {
                    FadeWeights[I].SourceIndex = 0;
                    FadeWeights[I].BlendWeight = OldWeight;
                }
                FAnimationRuntime::BlendPosesPerBoneFilter(
                    CurCopy.Pose, MakeArrayView(&PrevPose.Pose, 1),
                    CurCopy.Curve, MakeArrayView(&PrevPose.Curve, 1),
                    CurCopy.CustomAttributes, MakeArrayView(&PrevPose.CustomAttributes, 1),
                    OutData, FadeWeights,
                    FAnimationRuntime::EBlendPosesPerBoneFilterFlags::MeshSpaceRotation,
                    ECurveBlendOption::UseBasePose);
            }
        }

        HistoryPoses[LastHistorySlot].CachePose(Output);
        bHasHistory = true;
    }
};

struct FKnightAnimProxy : FAnimInstanceProxy
{
    FKnightEvalNode RootNode;
    float NextKneelGroundSample = 0.f;

    explicit FKnightAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

    virtual FAnimNode_Base* GetCustomRootNode() override { return &RootNode; }
    virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override { Nodes.Add(&RootNode); }

    virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
        const auto* Data = CastChecked<UBlueCrystalKnightAnimInstance>(Instance);
        RootNode.PrimaryEval.SetSequence(Data->PrimaryClip);
        RootNode.PrimaryEval.SetExplicitTime(Data->PrimaryTime);
        RootNode.IdleEval.SetSequence(Data->IdleClip);
        RootNode.IdleEval.SetExplicitTime(Data->IdleTime);
        RootNode.WalkEval.SetSequence(Data->WalkClip);
        RootNode.WalkEval.SetExplicitTime(Data->WalkTime);
        RootNode.SprintEval.SetSequence(Data->SprintClip);
        RootNode.SprintEval.SetExplicitTime(Data->SprintTime);
        RootNode.MoveAlpha = Data->MoveAlpha;
        RootNode.SprintAlpha = Data->SprintAlpha;
        RootNode.UpperLayerAlpha = Data->UpperBodyLayerWeight;
        RootNode.bPhase2 = Data->bPhase2SingleHanded;
        RootNode.CurState = Data->State;
        RootNode.KneelElapsed = Data->KneelElapsed;

        if (Data->State == EBlueCrystalKnightAnimState::Kneel)
        {
            NextKneelGroundSample -= FMath::Max(DeltaSeconds, 0.f);
            if (NextKneelGroundSample <= 0.f)
            {
                NextKneelGroundSample = 0.25f;
                RootNode.KneelFloor = FVector::ZeroVector;
                RootNode.KneelFloorUp = FVector::UpVector;
                if (USkeletalMeshComponent* Mesh = Instance->GetSkelMeshComponent(); Mesh && Mesh->GetWorld())
                {
                    const FTransform Frame = Mesh->GetComponentTransform();
                    const FVector Base = Frame.GetLocation();
                    const FCollisionQueryParams Query(SCENE_QUERY_STAT(KnightKneelGround), false, Mesh->GetOwner());
                    FCollisionObjectQueryParams GroundTypes(ECC_WorldStatic);
                    GroundTypes.AddObjectTypesToQuery(ECC_WorldDynamic);
                    FHitResult Hit;
                    if (Mesh->GetWorld()->LineTraceSingleByObjectType(Hit, Base + FVector(0, 0, 28), Base - FVector(0, 0, 48), GroundTypes, Query)
                        && Hit.ImpactNormal.Z > 0.65)
                    {
                        RootNode.KneelFloor = Frame.InverseTransformPosition(Hit.ImpactPoint);
                        RootNode.KneelFloorUp = Frame.InverseTransformVectorNoScale(Hit.ImpactNormal).GetSafeNormal();
                    }
                }
            }
        }
        else
        {
            NextKneelGroundSample = 0.f;
        }

        if (Data->TransitionSerial != RootNode.SeenTransitionSerial)
        {
            RootNode.SeenTransitionSerial = Data->TransitionSerial;
            RootNode.PendingFadeSeconds = Data->RequestedBlendSeconds;
        }
    }
};
} // namespace

UBlueCrystalKnightAnimInstance::UBlueCrystalKnightAnimInstance() = default;

void UBlueCrystalKnightAnimInstance::SetAnimInputs(
    EBlueCrystalKnightAnimState InState,
    UAnimSequence* InPrimaryClip,
    float InPrimaryTime,
    UAnimSequence* InIdleClip,
    float InIdleTime,
    UAnimSequence* InWalkClip,
    float InWalkTime,
    UAnimSequence* InSprintClip,
    float InSprintTime,
    float InMoveAlpha,
    float InSprintAlpha,
    float InUpperBodyLayerWeight,
    bool bInPhase2,
    float InBlendSeconds,
    float InKneelElapsed)
{
    // Idle <-> Walk <-> Sprint blend continuously via MoveAlpha/SprintAlpha without frozen-pose HistoryPoses snaps!
    const bool bWasLoco = IsLocomotionAnimState(State);
    const bool bNowLoco = IsLocomotionAnimState(InState);
    const bool bShouldCrossfade = (!bWasLoco || !bNowLoco) && (State != InState || PrimaryClip != InPrimaryClip);
    if (bShouldCrossfade)
    {
        RequestedBlendSeconds = FMath::Clamp(InBlendSeconds, 0.05f, 0.45f);
        ++TransitionSerial;
    }
    State = InState;
    PrimaryClip = InPrimaryClip;
    PrimaryTime = InPrimaryTime;
    IdleClip = InIdleClip;
    IdleTime = InIdleTime;
    WalkClip = InWalkClip;
    WalkTime = InWalkTime;
    SprintClip = InSprintClip;
    SprintTime = InSprintTime;
    MoveAlpha = FMath::Clamp(InMoveAlpha, 0.f, 1.f);
    SprintAlpha = FMath::Clamp(InSprintAlpha, 0.f, 1.f);
    UpperBodyLayerWeight = FMath::Clamp(InUpperBodyLayerWeight, 0.f, 1.f);
    bPhase2SingleHanded = bInPhase2;
    KneelElapsed = FMath::Max(0.f, InKneelElapsed);
}

FAnimInstanceProxy* UBlueCrystalKnightAnimInstance::CreateAnimInstanceProxy()
{
    return new FKnightAnimProxy(this);
}

void UBlueCrystalKnightAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy)
{
    delete static_cast<FKnightAnimProxy*>(Proxy);
}
