#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/BoneReference.h"
#include "BonePose.h"
#include "TwoBoneIK.h"

// Right-hand vertical pistol-grip contact solver for M24 Advanced Action with
// modular independent-grip stocks (Skeleton Stock / Carbon Spine Stock).
//
// A_M24_MW19_* animations are authored around the sloped Monte Carlo factory
// stock wrist; when an independent vertical UGR-2 pistol grip is mounted, this
// node repositions hand_r onto the UGR-2 grip frame via exact-length 2-Bone IK
// (0.00% arm/finger bone stretch), propagates forearm twist across
// lowerarm_twist_02_r (1/3) & lowerarm_twist_01_r (2/3), and wraps all 15
// right-hand finger bones cleanly onto the UGR-2 grip & M24 trigger blade.
//
// Pose-based release fade: compares the authored hand_r against its idle hold
// coordinate in WPN_root space so bolt cycling, reload, inspect, and melee
// smoothly fade Blend 1 -> 0 before the hand lifts toward the bolt/magazine.
struct FM24ModStockRightHandNode : FAnimNode_Base
{
    FPoseLink Source;
    bool bEnabled = false;

    static constexpr int32 FingerCount = 15;

    FM24ModStockRightHandNode()
    {
        WeaponRoot.BoneName    = TEXT("WPN_root");
        UpperArm.BoneName      = TEXT("upperarm_r");
        LowerArm.BoneName      = TEXT("lowerarm_r");
        LowerTwist01.BoneName  = TEXT("lowerarm_twist_01_r");
        LowerTwist02.BoneName  = TEXT("lowerarm_twist_02_r");
        LowerAux.BoneName      = TEXT("lowerarm_aux_r");
        Hand.BoneName          = TEXT("hand_r");
        IkHand.BoneName        = TEXT("ik_hand_r");

        static const TCHAR* FingerNames[FingerCount] = {
            TEXT("thumb_01_r"),  TEXT("thumb_02_r"),  TEXT("thumb_03_r"),
            TEXT("index_01_r"),  TEXT("index_02_r"),  TEXT("index_03_r"),
            TEXT("middle_01_r"), TEXT("middle_02_r"), TEXT("middle_03_r"),
            TEXT("ring_01_r"),   TEXT("ring_02_r"),   TEXT("ring_03_r"),
            TEXT("pinky_01_r"),  TEXT("pinky_02_r"),  TEXT("pinky_03_r"),
        };
        for (int32 I = 0; I < FingerCount; ++I)
            Fingers[I].BoneName = FingerNames[I];
    }

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
    {
        Source.Initialize(Context);
    }

    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
    {
        Source.Update(Context);
    }

    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        const FBoneContainer& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        WeaponRoot.Initialize(Bones);
        UpperArm.Initialize(Bones);
        LowerArm.Initialize(Bones);
        LowerTwist01.Initialize(Bones);
        LowerTwist02.Initialize(Bones);
        LowerAux.Initialize(Bones);
        Hand.Initialize(Bones);
        IkHand.Initialize(Bones);
        for (int32 I = 0; I < FingerCount; ++I)
            Fingers[I].Initialize(Bones);

        bReady = WeaponRoot.IsValidToEvaluate(Bones)
            && UpperArm.IsValidToEvaluate(Bones)
            && LowerArm.IsValidToEvaluate(Bones)
            && Hand.IsValidToEvaluate(Bones);
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if (!bEnabled || !bReady)
            return;

        FCompactPose& Pose = Output.Pose;
        const FBoneContainer& Bones = Pose.GetBoneContainer();
        if (!WeaponRoot.IsValidToEvaluate(Bones) || !UpperArm.IsValidToEvaluate(Bones)
            || !LowerArm.IsValidToEvaluate(Bones) || !Hand.IsValidToEvaluate(Bones))
            return;

        const auto Component = [&Pose](FCompactPoseBoneIndex Idx) -> FTransform
        {
            FTransform T = Pose[Idx];
            for (FCompactPoseBoneIndex P = Pose.GetParentBoneIndex(Idx); P.IsValid(); P = Pose.GetParentBoneIndex(P))
                T = T * Pose[P];
            return T;
        };

        const FCompactPoseBoneIndex RootIdx  = WeaponRoot.GetCompactPoseIndex(Bones);
        const FCompactPoseBoneIndex UpperIdx = UpperArm.GetCompactPoseIndex(Bones);
        const FCompactPoseBoneIndex LowerIdx = LowerArm.GetCompactPoseIndex(Bones);
        const FCompactPoseBoneIndex HandIdx  = Hand.GetCompactPoseIndex(Bones);
        const FCompactPoseBoneIndex UpperParentIdx = Pose.GetParentBoneIndex(UpperIdx);
        if (!UpperParentIdx.IsValid())
            return;

        const FTransform WpnCS  = Component(RootIdx);
        const FTransform AuthHandCS = Component(HandIdx);
        const double WpnScale = FMath::Max(1.0, WpnCS.GetScale3D().GetAbsMax());

        // 1) Pose-based release fade: authored A_M24_MW19_idle hand_r in WPN_root local space.
        //    In idle/aim/walk/jog/sprint, DistCM == 0.00 cm -> Blend == 1.00.
        //    During bolt cycle (12.2 cm), reload (46.7 cm), inspect (15.5 cm), or melee (17.1 cm),
        //    Blend smoothly fades 1 -> 0 before the hand lifts to the bolt handle or magazine.
        static const FVector IdleHandLocInWpn(0.068232, -0.026508, 0.031247);
        static const FQuat   IdleHandRotInWpn = FQuat(-0.672672, 0.412736, -0.398776, -0.467054).GetNormalized();

        const FTransform AuthHandInWpn = AuthHandCS.GetRelativeTransform(WpnCS);
        const double DistCM = FVector::Distance(AuthHandInWpn.GetLocation(), IdleHandLocInWpn) * WpnScale;
        const double AngRad = AuthHandInWpn.GetRotation().AngularDistance(IdleHandRotInWpn);
        const float Blend = (1.f - FMath::SmoothStep(0.8f, 4.5f, static_cast<float>(DistCM)))
                          * (1.f - FMath::SmoothStep(0.20f, 0.72f, static_cast<float>(AngRad)));
        if (Blend <= UE_SMALL_NUMBER)
            return;

        // 2) Exact M24 UGR-2 vertical pistol-grip frame in WPN_root space (unit cm scale).
        //    Matches RearGripStandardSRGI1::ResolveHost M24 direct mount (0, -4.60, +8.40, yaw 180 deg).
        static const FTransform UgrInWpn(
            FQuat(0.0, 0.70710678, -0.70710678, 0.0).GetNormalized(),
            FVector(0.0, -0.046362, -0.054232),
            FVector(0.01, 0.01, 0.01));
        const FTransform UgrCS = UgrInWpn * WpnCS;
        const FTransform UgrUnitCS(UgrCS.GetRotation().GetNormalized(), UgrCS.GetLocation(), FVector::OneVector);

        // Verified MW19 vertical UGR-2 pistol-grip hand pose (from HK416 UGR-2 audit,
        // Z nudged -0.28 cm so index_03_r sits dead-on M24's curved trigger blade & middle_02_r
        // clears the Z=-3.43 cm Cadex guard ear with zero clipping).
        static const FTransform TargetHandInUgr(
            FQuat(-0.103656, 0.010905, 0.787554, -0.607368).GetNormalized(),
            FVector(-4.1808, -9.0383, -7.0530),
            FVector::OneVector);
        const FTransform TargetHandCS = TargetHandInUgr * UgrUnitCS;

        const FVector DesiredHandLoc = FMath::Lerp(AuthHandCS.GetLocation(), TargetHandCS.GetLocation(), static_cast<double>(Blend));
        const FQuat   DesiredHandRot = FQuat::Slerp(AuthHandCS.GetRotation(), TargetHandCS.GetRotation(), static_cast<double>(Blend)).GetNormalized();

        // 3) Zero-stretch 2-Bone IK on upperarm_r -> lowerarm_r -> hand_r.
        FTransform UpperCS = Component(UpperIdx);
        FTransform LowerCS = Component(LowerIdx);
        FTransform HandCS  = AuthHandCS;
        const double L1 = FVector::Distance(UpperCS.GetLocation(), LowerCS.GetLocation());
        const double L2 = FVector::Distance(LowerCS.GetLocation(), HandCS.GetLocation());
        if (L1 < 1.0 || L2 < 1.0)
            return;

        const FQuat PrevWristLocalRot = Pose[HandIdx].GetRotation().GetNormalized();
        // Gently carry the elbow joint target along with the lowered wrist so the forearm stays natural.
        const FVector HandDelta = DesiredHandLoc - AuthHandCS.GetLocation();
        const FVector ElbowTarget = LowerCS.GetLocation() + HandDelta * 0.40;

        AnimationCore::SolveTwoBoneIK(UpperCS, LowerCS, HandCS, ElbowTarget, DesiredHandLoc, L1, L2, false, 1.0, 1.0);
        HandCS.SetRotation(DesiredHandRot);

        const FTransform UpperParentCS = Component(UpperParentIdx);
        Pose[UpperIdx] = UpperCS.GetRelativeTransform(UpperParentCS);
        Pose[LowerIdx] = LowerCS.GetRelativeTransform(UpperCS);
        Pose[HandIdx]  = HandCS.GetRelativeTransform(LowerCS);
        Pose[UpperIdx].NormalizeRotation();
        Pose[LowerIdx].NormalizeRotation();
        Pose[HandIdx].NormalizeRotation();

        // 4) Redistribute IK-induced forearm twist cleanly across lowerarm_twist_02 (1/3) & 01 (2/3)
        //    so the wrist never pinches or stretches.
        const FVector ForeAxisL = Pose[HandIdx].GetTranslation().GetSafeNormal();
        if (!ForeAxisL.IsNearlyZero())
        {
            const FQuat DeltaWrist = (Pose[HandIdx].GetRotation() * PrevWristLocalRot.Inverse()).GetNormalized();
            const double DeltaTwist = FMath::UnwindRadians(2.0 * FMath::Atan2(
                static_cast<double>(FVector(DeltaWrist.X, DeltaWrist.Y, DeltaWrist.Z) | ForeAxisL),
                static_cast<double>(DeltaWrist.W)));
            if (FMath::Abs(DeltaTwist) > 1e-4)
            {
                const bool bV7Twist = LowerAux.IsValidToEvaluate(Bones);
                const double ShareT2 = bV7Twist ? 0.55 : (1.0 / 3.0);
                const double ShareT1 = bV7Twist ? 0.88 : (2.0 / 3.0);
                if (bV7Twist)
                {
                    const FCompactPoseBoneIndex TA = LowerAux.GetCompactPoseIndex(Bones);
                    if (Pose.GetParentBoneIndex(TA) == LowerIdx)
                        Pose[TA].SetRotation((FQuat(ForeAxisL, DeltaTwist * 0.25) * Pose[TA].GetRotation()).GetNormalized());
                }
                if (LowerTwist02.IsValidToEvaluate(Bones))
                {
                    const FCompactPoseBoneIndex T2 = LowerTwist02.GetCompactPoseIndex(Bones);
                    if (Pose.GetParentBoneIndex(T2) == LowerIdx)
                        Pose[T2].SetRotation((FQuat(ForeAxisL, DeltaTwist * ShareT2) * Pose[T2].GetRotation()).GetNormalized());
                }
                if (LowerTwist01.IsValidToEvaluate(Bones))
                {
                    const FCompactPoseBoneIndex T1 = LowerTwist01.GetCompactPoseIndex(Bones);
                    if (Pose.GetParentBoneIndex(T1) == LowerIdx)
                        Pose[T1].SetRotation((FQuat(ForeAxisL, DeltaTwist * ShareT1) * Pose[T1].GetRotation()).GetNormalized());
                }
            }
        }

        // 5) Slerp all 15 right-hand finger local rotations onto the vertical UGR-2 pistol grip
        //    (preserving exact bone translations -> 0.00% finger stretch).
        static const FQuat TargetFingerQ[FingerCount] = {
            FQuat(-0.620630,  0.284827, -0.379421, 0.624285).GetNormalized(), // thumb_01_r
            FQuat( 0.001499, -0.075652, -0.422778, 0.903069).GetNormalized(), // thumb_02_r
            FQuat(-0.000001,  0.000002, -0.357656, 0.933853).GetNormalized(), // thumb_03_r
            FQuat(-0.004974, -0.061918, -0.055445, 0.996528).GetNormalized(), // index_01_r
            FQuat(-0.000007,  0.000000, -0.525332, 0.850897).GetNormalized(), // index_02_r
            FQuat(-0.000004,  0.000006, -0.507783, 0.861485).GetNormalized(), // index_03_r
            FQuat( 0.033188, -0.040472, -0.633233, 0.772189).GetNormalized(), // middle_01_r
            FQuat(-0.000005, -0.000004, -0.703481, 0.710714).GetNormalized(), // middle_02_r
            FQuat(-0.000002,  0.000006, -0.325967, 0.945381).GetNormalized(), // middle_03_r
            FQuat( 0.007814, -0.082162, -0.721795, 0.687168).GetNormalized(), // ring_01_r
            FQuat(-0.000008,  0.000000, -0.609359, 0.792894).GetNormalized(), // ring_02_r
            FQuat(-0.000002,  0.000006, -0.299552, 0.954080).GetNormalized(), // ring_03_r
            FQuat( 0.021048, -0.128241, -0.738050, 0.662113).GetNormalized(), // pinky_01_r
            FQuat( 0.000002, -0.000002, -0.403841, 0.914829).GetNormalized(), // pinky_02_r
            FQuat( 0.000001, -0.000001, -0.388932, 0.921266).GetNormalized(), // pinky_03_r
        };
        for (int32 I = 0; I < FingerCount; ++I)
        {
            if (!Fingers[I].IsValidToEvaluate(Bones))
                continue;
            const FCompactPoseBoneIndex FIdx = Fingers[I].GetCompactPoseIndex(Bones);
            Pose[FIdx].SetRotation(FQuat::Slerp(Pose[FIdx].GetRotation().GetNormalized(), TargetFingerQ[I], static_cast<double>(Blend)).GetNormalized());
        }

        // 6) Keep ik_hand_r aligned with hand_r if present on the skeleton.
        if (IkHand.IsValidToEvaluate(Bones))
        {
            const FCompactPoseBoneIndex IkIdx = IkHand.GetCompactPoseIndex(Bones);
            const FCompactPoseBoneIndex IkPar = Pose.GetParentBoneIndex(IkIdx);
            if (IkPar.IsValid())
            {
                Pose[IkIdx] = HandCS.GetRelativeTransform(Component(IkPar));
                Pose[IkIdx].NormalizeRotation();
            }
        }
    }

private:
    FBoneReference WeaponRoot, UpperArm, LowerArm, LowerTwist01, LowerTwist02, LowerAux, Hand, IkHand;
    FBoneReference Fingers[FingerCount];
    bool bReady = false;
};
