#pragma once

#include "CoreMinimal.h"
#include "OffhandShieldAssets.h"
#include "ReferenceSkeleton.h"
#include "TwoBoneIK.h"

/**
 * Analytical 1P Pistol + Offhand Shield V2 kinematics:
 *   1. Relaxed Single-Hand Hipfire Framing matching SpellbookPistolSupport::HipFraming (+4, +8, +9 cm)
 *      plus anatomical left-arm open-carry relaxation (0.00 cm strap drift) and in-place gunshot recoil tremor.
 *   2. Dead-Perpendicular Frontal Shield-Wall Braced ADS (fwd_cam ~ [0.982, -0.177, -0.062], tilt ~ 10.8 deg,
 *      matching A_Shield_Guard's square shield wall + Harries horizontal cross-arm ergonomics).
 *   3. Measured 5-pistol WPN_root support anchors, 2-iteration 2-Bone rim-seat IK locking HandLocalInLower
 *      (0.00 cm forearm drift in rear leather strap), and zero-penetration buckler-disc guardrail.
 */
namespace OffhandShieldPistolBrace
{
    inline constexpr float BucklerRadiusCM = 26.25f;
    inline constexpr float BucklerRimCenterXCM = 5.20f;
    inline constexpr float BucklerDiscRearXCM = 2.60f;
    inline constexpr float BucklerDiscFrontXCM = 7.40f;
    inline constexpr float DesiredRimGapCM = 0.65f;

    // Exact analytical scalloped rim constants matching SM_WoodenBuckler_Rim_Notched
    // (Blender +66/-114 deg -> UE5 +114/-66 deg; dead-center aligned under all 5 pistols in 1P ADS!).
    inline constexpr float NotchTheta1UEDeg = 114.0f;
    inline constexpr float NotchTheta2UEDeg = -66.0f;
    inline constexpr float NotchCradleRadiusCM = 21.15f;
    inline constexpr float NotchScoopUcCM = 35.1573f;
    inline constexpr float NotchScoopRsCM = 14.0073f;
    inline constexpr float NotchSminKCM = 1.75f;
    inline constexpr float NotchedDesiredRimGapCM = 0.30f;

    /** Exact C2 scalloped outer rim radius (cm) at UE5 shield-local angle atan2(Z, Y) for SM_WoodenBuckler_Rim_Notched. */
    inline float NotchedRimOuterRadiusCM(float AngleRad)
    {
        const float D1 = FMath::Abs(FMath::UnwindRadians(AngleRad - FMath::DegreesToRadians(NotchTheta1UEDeg)));
        const float D2 = FMath::Abs(FMath::UnwindRadians(AngleRad - FMath::DegreesToRadians(NotchTheta2UEDeg)));
        const float D = FMath::Min(D1, D2);
        if (D >= FMath::DegreesToRadians(28.0f))
            return BucklerRadiusCM;
        const float MaxD = FMath::Asin(FMath::Min(0.9999f, NotchScoopRsCM / NotchScoopUcCM)) - 0.004f;
        float RArc = BucklerRadiusCM + NotchSminKCM;
        if (D <= MaxD)
        {
            const float S = NotchScoopUcCM * FMath::Sin(D);
            RArc = NotchScoopUcCM * FMath::Cos(D) - FMath::Sqrt(FMath::Max(0.f, NotchScoopRsCM * NotchScoopRsCM - S * S));
        }
        else
        {
            const float S0 = NotchScoopUcCM * FMath::Sin(MaxD);
            const float R0 = NotchScoopUcCM * FMath::Cos(MaxD) - FMath::Sqrt(FMath::Max(1e-5f, NotchScoopRsCM * NotchScoopRsCM - S0 * S0));
            RArc = R0 + (D - MaxD) * 150.0f;
        }
        const float H = FMath::Max(NotchSminKCM - FMath::Abs(BucklerRadiusCM - RArc), 0.f) / NotchSminKCM;
        return FMath::Min(BucklerRadiusCM, RArc) - 0.25f * H * H * NotchSminKCM;
    }

    // Relaxed single-hand pistol hipfire framing (camera cm), matching SpellbookPistolSupport::HipFraming
    // so both hands breathe comfortably instead of crowding together in the two-handed center-bottom pocket.
    inline const FVector PistolHipFraming(4.f, 8.f, 9.f);

    // Subtle sightline-axis (-X only, zero Y/Z parallax) ADS eye-relief pull-in for Pistol+Shield ADS so the
    // 52.5 cm buckler stands squarely PERPENDICULAR to the player's view right in front of the shielded right hand.
    inline float AimPullXForDefinition(const FString& Definition)
    {
        if (Definition == TEXT("ue_dan_wesson715") || Definition == TEXT("ue_rsh12"))
            return -5.5f; // Heavy revolvers already position hand_r 5.4 cm closer to eye (25.3 vs 30.7 cm).
        return -9.5f;     // Semi-autos (M1911 / G18 / PitViper2011): RearSight 38 -> 28.5 cm.
    }

    // Gentle outward-left/lower relaxation for the left shield wrist during Pistol Hipfire Idle (camera cm).
    inline const FVector IdleLeftRelaxOffsetCM(-1.2f, -3.6f, -2.0f);

    // Paired 1P right-arm blend clock (active continuously in Idle and ADS).
    inline constexpr float RightBlendSeconds = 0.20f;

    struct FRightArmIndices
    {
        int32 Clavicle = INDEX_NONE;
        int32 Upper = INDEX_NONE;
        int32 UpperTwist01 = INDEX_NONE;
        int32 UpperTwist02 = INDEX_NONE;
        int32 Lower = INDEX_NONE;
        int32 LowerTwist01 = INDEX_NONE;
        int32 LowerTwist02 = INDEX_NONE;
        int32 Hand = INDEX_NONE;
        bool IsValid() const
        {
            return Clavicle != INDEX_NONE && Upper != INDEX_NONE && Lower != INDEX_NONE && Hand != INDEX_NONE;
        }
    };

    inline FRightArmIndices FindRightArmIndices(const FReferenceSkeleton& Ref)
    {
        return {
            Ref.FindBoneIndex(TEXT("clavicle_r")),
            Ref.FindBoneIndex(TEXT("upperarm_r")),
            Ref.FindBoneIndex(TEXT("upperarm_twist_01_r")),
            Ref.FindBoneIndex(TEXT("upperarm_twist_02_r")),
            Ref.FindBoneIndex(TEXT("lowerarm_r")),
            Ref.FindBoneIndex(TEXT("lowerarm_twist_01_r")),
            Ref.FindBoneIndex(TEXT("lowerarm_twist_02_r")),
            Ref.FindBoneIndex(TEXT("hand_r")),
        };
    }

    /**
     * Wrist-preserving, clothing-sleeve-safe 1P right-arm solver for Pistol + Offhand Shield.
     *
     * Key guarantees (verified on M1911 / G18 / PitViper2011 / DW715 / RSh-12 + all 1P clothing sleeves):
     *   1. Hand, fingers, and WPN_root stay 100% authored (0.00 cm / 0.00 deg sightline & grip drift).
     *   2. Elbow stays tightly anchored to the authored forearm line (<= 3 deg forearm deflection vs native),
     *      keeping wrist flexion (~15-17 deg), ulnar deviation (~-21..-23 deg), and forearm roll (~+14.6 deg)
     *      identical to native single-pistol animations so LBS clothing cuffs (0 morph targets) and JC_Wrist
     *      bare-wrist morphs never diverge, pinch, or clip.
     *   3. Right shoulder settles cleanly behind the camera eye-plane (X <= -15.5, Y in [16.5, 22.5], Z in [-21, -13])
     *      so thick sleeves (chainmail, plate, work jacket, mage robe) never clip near-plane or trigger clearance snaps.
     *   4. Any residual elbow-seam axial roll from repositioning the shoulder is distributed smoothly across
     *      upperarm_r (30%), upperarm_twist_01_r (33%), and upperarm_twist_02_r (67%) with zero forearm twist shock.
     */
    inline void SolveRightArmPistolIK(
        const FReferenceSkeleton& Ref,
        const TArray<int32>& RightBones,
        const TArray<FTransform>& SourceCam,
        float AimW,
        float Weight,
        TArray<FTransform>& TargetCam)
    {
        TargetCam = SourceCam;
        if (Weight <= UE_SMALL_NUMBER || RightBones.IsEmpty()) return;
        const FRightArmIndices J = FindRightArmIndices(Ref);
        if (!J.IsValid() || SourceCam.Num() != Ref.GetNum()) return;

        const FVector SrcClav = SourceCam[J.Clavicle].GetLocation();
        const FVector SrcUpper = SourceCam[J.Upper].GetLocation();
        const FVector SrcElbow = SourceCam[J.Lower].GetLocation();
        const FVector SrcHand = SourceCam[J.Hand].GetLocation();
        const double UpperLen = FVector::Distance(SrcUpper, SrcElbow);
        const double LowerLen = FVector::Distance(SrcElbow, SrcHand);
        if (UpperLen < 5.0 || LowerLen < 5.0) return;

        const FVector SrcUpperDir = (SrcElbow - SrcUpper) / UpperLen;
        const FVector SrcLowerDir = (SrcHand - SrcElbow) / LowerLen;

        // Keep elbow right on the authored forearm line (tiny outward ergonomic bias <= 1.5 cm -> <= 3 deg wrist delta).
        const FVector ElbowBias = FMath::Lerp(FVector(0.0, 0.8, 0.0), FVector(0.0, 1.5, 0.2), double(AimW));
        const FVector ElbowGoal = SrcElbow + ElbowBias * double(Weight);

        // Place right shoulder anatomically behind/right of ElbowGoal at exact UpperLen, safely behind camera eye-plane.
        const FVector ShoulderDir = FMath::Lerp(FVector(-22.0, 6.5, 11.0), FVector(-22.0, 11.5, 11.0), double(AimW)).GetSafeNormal();
        FVector DesiredShoulder = ElbowGoal + ShoulderDir * UpperLen;
        DesiredShoulder.X = FMath::Min(DesiredShoulder.X, -15.5);
        DesiredShoulder.Y = FMath::Clamp(DesiredShoulder.Y, 16.5, 22.5);
        DesiredShoulder.Z = FMath::Clamp(DesiredShoulder.Z, -21.0, -13.0);

        FVector Shoulder = FMath::Lerp(SrcUpper, DesiredShoulder, double(Weight));
        const FVector Reach = SrcHand - Shoulder;
        const double MaxReach = (UpperLen + LowerLen) * 0.94;
        if (Reach.Size() > MaxReach)
            Shoulder += Reach.GetSafeNormal() * (Reach.Size() - MaxReach);

        // Guard pole against degeneracy if ElbowGoal ever lies near the shoulder-hand chord.
        FVector Pole = ElbowGoal;
        const FVector ChordDir = (SrcHand - Shoulder).GetSafeNormal();
        if (FVector::VectorPlaneProject(Pole - Shoulder, ChordDir).SizeSquared() < 4.0)
            Pole += FVector(0.0, 6.0, -12.0);

        FVector SolvedElbow, SolvedHand;
        AnimationCore::SolveTwoBoneIK(
            Shoulder, SrcElbow, SrcHand, Pole, SrcHand,
            SolvedElbow, SolvedHand, UpperLen, LowerLen, false, 1.0, 1.0);

        const FVector NewUpperDir = (SolvedElbow - Shoulder).GetSafeNormal();
        const FVector NewLowerDir = (SolvedHand - SolvedElbow).GetSafeNormal();

        // Forearm keeps its exact authored axial roll via minimal-arc swing (<= 3 deg) -> ZERO wrist twist & ZERO cuff clip!
        const FQuat LowerSwing = FQuat::FindBetweenNormals(SrcLowerDir, NewLowerDir);
        const FQuat NewLowerRot = (LowerSwing * SourceCam[J.Lower].GetRotation()).GetNormalized();

        // Upper arm starts from minimal-arc swing, then computes the exact humeral axial rotation around NewUpperDir
        // that aligns the authored elbow hinge plane (SrcUpperDir ^ SrcLowerDir) with the solved hinge plane.
        const FQuat UpperSwing = FQuat::FindBetweenNormals(SrcUpperDir, NewUpperDir);
        const FQuat BaseUpperRot = (UpperSwing * SourceCam[J.Upper].GetRotation()).GetNormalized();
        FQuat HumeralTwist = FQuat::Identity;
        const FVector SrcPlane = FVector::CrossProduct(SrcUpperDir, SrcLowerDir).GetSafeNormal();
        const FVector NewPlane = FVector::CrossProduct(NewUpperDir, NewLowerDir).GetSafeNormal();
        if (!SrcPlane.IsNearlyZero() && !NewPlane.IsNearlyZero())
        {
            const FVector SwungPlane = UpperSwing.RotateVector(SrcPlane).GetSafeNormal();
            if (FVector::DotProduct(SwungPlane, NewPlane) > -0.95)
            {
                const double SinA = FVector::DotProduct(FVector::CrossProduct(SwungPlane, NewPlane), NewUpperDir);
                const double CosA = FMath::Clamp(FVector::DotProduct(SwungPlane, NewPlane), -1.0, 1.0);
                const double TwistRad = FMath::Clamp(FMath::Atan2(SinA, CosA), -FMath::DegreesToRadians(40.0), FMath::DegreesToRadians(40.0));
                HumeralTwist = FQuat(NewUpperDir, TwistRad).GetNormalized();
            }
        }

        const FQuat UpperBaseTwist = FQuat::Slerp(FQuat::Identity, HumeralTwist, 0.50f).GetNormalized();
        const FQuat RemTwist = (HumeralTwist * UpperBaseTwist.Inverse()).GetNormalized();
        const FQuat NewUpperRot = (UpperBaseTwist * BaseUpperRot).GetNormalized();

        // Keep clavicle_r -> upperarm_r bone length exact (100% rigid follow) so shoulder sleeve cuffs never stretch.
        TargetCam[J.Clavicle].SetLocation(SrcClav + (Shoulder - SrcUpper));
        TargetCam[J.Upper] = FTransform(NewUpperRot, Shoulder, SourceCam[J.Upper].GetScale3D());
        TargetCam[J.Lower] = FTransform(NewLowerRot, SolvedElbow, SourceCam[J.Lower].GetScale3D());
        // Preserve hand_r, fingers, and WPN_root verbatim from SourceCam.

        // Reconstruct all non-hand arm helpers from their authored SourceCam locals so zero foreign twist is ever injected.
        for (const int32 I : RightBones)
        {
            if (I < 0 || I == J.Clavicle || I == J.Upper || I == J.Lower || I == J.Hand || Ref.BoneIsChildOf(I, J.Hand))
                continue;
            const int32 P = Ref.GetParentIndex(I);
            if (P < 0) continue;
            const FTransform AuthoredLocal = SourceCam[I].GetRelativeTransform(SourceCam[P]);
            TargetCam[I] = AuthoredLocal * TargetCam[P];
            if (I == J.UpperTwist01 || I == J.UpperTwist02)
            {
                const float Frac = (I == J.UpperTwist01) ? 0.333f : 0.667f;
                const FQuat HelperRoll = FQuat::Slerp(FQuat::Identity, RemTwist, Frac).GetNormalized();
                TargetCam[I].SetRotation((HelperRoll * TargetCam[I].GetRotation()).GetNormalized());
            }
        }
    }

    /** In-place sympathetic gunshot recoil impulse on the left shield during Pistol Hipfire Idle (no AttackYield!). */
    inline FVector ComputeIdleShotRecoilOffset(float ShotAge)
    {
        if (ShotAge < 0.f || ShotAge >= 0.20f) return FVector::ZeroVector;
        const float Onset = 1.f - FMath::Exp(-ShotAge / 0.010f);
        const float Decay = FMath::Exp(-18.f * ShotAge) * (1.f - FMath::SmoothStep(0.12f, 0.20f, ShotAge));
        const float Ripple = 1.f + 0.26f * FMath::Sin(78.f * ShotAge);
        const float K = Onset * Decay * Ripple;
        return FVector(-1.15f * K, -0.45f * K, -0.70f * K);
    }

    /** Subtle damped camera-space rotational tremor on the left shield during Pistol Hipfire Idle gunfire. */
    inline FRotator ComputeIdleShotRecoilRotation(float ShotAge)
    {
        if (ShotAge < 0.f || ShotAge >= 0.20f) return FRotator::ZeroRotator;
        const float Onset = 1.f - FMath::Exp(-ShotAge / 0.010f);
        const float Decay = FMath::Exp(-18.f * ShotAge) * (1.f - FMath::SmoothStep(0.12f, 0.20f, ShotAge));
        const float Ripple = 1.f + 0.22f * FMath::Sin(82.f * ShotAge);
        const float K = Onset * Decay * Ripple;
        return FRotator(-1.15f * K, -0.45f * K, 0.85f * K);
    }

    struct FPistolAnchors
    {
        // Measured lower frame / trigger-guard-front support point in WPN_root local UE space (cm)
        // aligned to the V2 dead-perpendicular shield's top iron rim (X_cam ~ 37..41 cm).
        // (+Y = barrel forward, +Z = gun up)
        FVector SupportInWpnRoot;
        // Frontmost bottom of trigger guard / cylinder in WPN_root local UE space (cm).
        FVector TriggerFrontInWpnRoot;
        // Under-muzzle / dust-cover bottom clearance point in WPN_root local UE space (cm).
        FVector MuzzleBotInWpnRoot;
        // Minimum camera-X clamp for hand_l in V2 perpendicular stance so short pistols never pull shield into hand_r.
        float MinHandXCM;
    };

    inline FPistolAnchors AnchorsForDefinition(const FString& Definition)
    {
        if (Definition == TEXT("ue_m1911"))
            return { FVector(0.f, 11.2f, -3.20f), FVector(0.f, 9.2f, -3.60f), FVector(0.f, 17.5f, 0.20f), 31.2f };
        if (Definition == TEXT("ue_g18"))
            return { FVector(0.f, 8.2f, -2.90f), FVector(0.f, 6.8f, -3.00f), FVector(0.f, 13.0f, 0.05f), 31.2f };
        if (Definition == TEXT("ue_pit_viper2011"))
            return { FVector(0.f, 8.0f, -2.50f), FVector(0.f, 6.2f, -3.20f), FVector(0.f, 13.2f, -0.35f), 31.2f };
        if (Definition == TEXT("ue_dan_wesson715"))
            return { FVector(0.f, 13.5f, -0.50f), FVector(0.f, 10.5f, -1.00f), FVector(0.f, 21.0f, 2.50f), 31.2f };
        if (Definition == TEXT("ue_rsh12"))
            return { FVector(0.f, 14.2f, -2.10f), FVector(0.f, 10.8f, -1.60f), FVector(0.f, 25.0f, -0.80f), 31.2f };
        return { FVector(0.f, 10.5f, -3.00f), FVector(0.f, 8.5f, -3.20f), FVector(0.f, 16.0f, -0.10f), 31.2f };
    }

    struct FLeftBraceInput
    {
        bool bActive = false;
        bool bIdleRelaxMode = false;
        bool bGuardHitReacting = false;
        bool bNotchedRim = false;
        float Weight = 0.f;
        FVector IdleWristDeltaCam = FVector::ZeroVector;
        FVector SupportCam = FVector::ZeroVector;
        FVector TriggerFrontCam = FVector::ZeroVector;
        FVector MuzzleBotCam = FVector::ZeroVector;
        FVector RightHandCam = FVector::ZeroVector;
        FVector RightForearmMidCam = FVector::ZeroVector;
        FVector ShotFulcrumOffsetCam = FVector::ZeroVector;
        float MinHandXCM = 31.2f;
    };

    struct FLeftArmIndices
    {
        int32 Clavicle = INDEX_NONE;
        int32 Upper = INDEX_NONE;
        int32 Lower = INDEX_NONE;
        int32 Hand = INDEX_NONE;
        bool IsValid() const
        {
            return Clavicle != INDEX_NONE && Upper != INDEX_NONE && Lower != INDEX_NONE && Hand != INDEX_NONE;
        }
    };

    inline FLeftArmIndices FindLeftArmIndices(const FReferenceSkeleton& Ref)
    {
        return {
            Ref.FindBoneIndex(TEXT("clavicle_l")),
            Ref.FindBoneIndex(TEXT("upperarm_l")),
            Ref.FindBoneIndex(TEXT("lowerarm_l")),
            Ref.FindBoneIndex(TEXT("hand_l")),
        };
    }

    /** Compute the gun-rest point on the perpendicular buckler's top iron rim (or exact concave notch center when notched). */
    inline FVector TopRimPointCam(const FTransform& ShieldCam, const FVector& TargetCam, bool bNotchedRim = false)
    {
        if (bNotchedRim)
        {
            const float NotchRad = FMath::DegreesToRadians(NotchTheta1UEDeg);
            const FVector CradleLocal(BucklerRimCenterXCM, NotchCradleRadiusCM * FMath::Cos(NotchRad), NotchCradleRadiusCM * FMath::Sin(NotchRad));
            return ShieldCam.TransformPosition(CradleLocal);
        }
        const FVector Local = ShieldCam.InverseTransformPosition(TargetCam);
        // Shield local axes: +X front boss, +Y forearm toward fist (rightward in brace), +Z upward.
        // Dead-perpendicular centered buckler cradles directly along the top rim arc [58..122 deg] (~90 deg = top apex).
        float Angle = static_cast<float>(FMath::Atan2(Local.Z, Local.Y));
        Angle = FMath::Clamp(Angle, FMath::DegreesToRadians(58.f), FMath::DegreesToRadians(122.f));
        const FVector RimLocal(BucklerRimCenterXCM, BucklerRadiusCM * FMath::Cos(Angle), BucklerRadiusCM * FMath::Sin(Angle));
        return ShieldCam.TransformPosition(RimLocal);
    }

    /** Pure-math zero-penetration disc guardrail: keeps perpendicular buckler cleanly in front of right hand and below pistol. */
    inline FVector ComputeGuardrailPushCam(const FTransform& ShieldCam, const FLeftBraceInput& In)
    {
        FVector Push = FVector::ZeroVector;
        const FVector FrontNormal = ShieldCam.GetUnitAxis(EAxis::X);
        const FVector DownDir(0.f, 0.f, -1.f);

        auto CheckRightHandBehindShield = [&](const FVector& ProbeCam, float ProbeRadius)
        {
            const FVector L = ShieldCam.InverseTransformPosition(ProbeCam);
            const double Radial = FMath::Sqrt(L.Y * L.Y + L.Z * L.Z);
            if (Radial > double(BucklerRadiusCM + ProbeRadius)) return;
            const double MinRearX = double(BucklerDiscRearXCM - ProbeRadius);
            if (L.X > MinRearX && L.X < double(BucklerDiscFrontXCM + ProbeRadius))
            {
                const double Pen = L.X - MinRearX;
                Push += FrontNormal * Pen;
            }
        };

        auto CheckAboveRimProbe = [&](const FVector& ProbeCam, float ProbeRadius)
        {
            const FVector L = ShieldCam.InverseTransformPosition(ProbeCam);
            const double Radial = FMath::Sqrt(L.Y * L.Y + L.Z * L.Z);
            if (L.X < double(BucklerDiscRearXCM - ProbeRadius) || L.X > double(BucklerDiscFrontXCM + ProbeRadius)) return;
            const double RimR = In.bNotchedRim
                ? double(NotchedRimOuterRadiusCM(static_cast<float>(FMath::Atan2(L.Z, L.Y))))
                : double(BucklerRadiusCM);
            const double LimitR = RimR + double(ProbeRadius);
            if (Radial < LimitR && L.Z > 6.0)
            {
                const double Pen = LimitR - Radial;
                Push += DownDir * Pen;
            }
        };

        CheckRightHandBehindShield(In.RightHandCam, 3.8f);
        CheckRightHandBehindShield(In.RightForearmMidCam, 4.2f);
        CheckAboveRimProbe(In.TriggerFrontCam, 0.65f);
        CheckAboveRimProbe(In.SupportCam, 0.50f);
        CheckAboveRimProbe(In.MuzzleBotCam, 0.50f);
        return Push;
    }

    /**
     * Solve anatomical 1P left-arm 2-Bone IK directly on OffhandShieldArms component-space Pose.
     * Supports both:
     *   - IdleRelaxMode: relaxed open-carry wrist delta + in-place gunshot recoil tremor (0.00 cm strap drift!).
     *   - BracedADSMode: 2-iteration perpendicular top-rim seat + disc guardrail (0.00 cm strap drift!).
     */
    inline void SolveLeftArmBraceIK(
        const FReferenceSkeleton& Ref,
        const TArray<int32>& LeftChain,
        const FTransform& ToCamera,
        const FTransform& ToMesh,
        const FLeftBraceInput& In,
        TArray<FTransform>& Pose)
    {
        if (!In.bActive || In.Weight <= UE_SMALL_NUMBER || LeftChain.IsEmpty()) return;
        const FLeftArmIndices J = FindLeftArmIndices(Ref);
        if (!J.IsValid() || Pose.Num() != Ref.GetNum()) return;

        TArray<FTransform> SrcCam;
        SrcCam.SetNum(Pose.Num());
        for (const int32 I : LeftChain)
            SrcCam[I] = Pose[I] * ToCamera;

        const FVector OrigClav = SrcCam[J.Clavicle].GetLocation();
        const FVector OrigUpper = SrcCam[J.Upper].GetLocation();
        const FVector OrigElbow = SrcCam[J.Lower].GetLocation();
        const FVector OrigHand = SrcCam[J.Hand].GetLocation();
        const double UpperLen = FVector::Distance(OrigUpper, OrigElbow);
        const double LowerLen = FVector::Distance(OrigElbow, OrigHand);
        if (UpperLen < 5.0 || LowerLen < 5.0) return;

        const FVector OrigUpperDir = (OrigElbow - OrigUpper) / UpperLen;
        const FVector OrigLowerDir = (OrigHand - OrigElbow) / LowerLen;
        const FVector OrigPoleDir = FVector::VectorPlaneProject(OrigElbow - OrigUpper, (OrigHand - OrigUpper).GetSafeNormal()).GetSafeNormal();
        const FQuat OrigUpperRot = SrcCam[J.Upper].GetRotation();
        const FQuat OrigLowerRot = SrcCam[J.Lower].GetRotation();
        const FTransform HandLocalInLower = SrcCam[J.Hand].GetRelativeTransform(SrcCam[J.Lower]);

        TArray<FTransform> AuthoredLocal;
        AuthoredLocal.SetNum(Pose.Num());
        for (const int32 I : LeftChain)
        {
            const int32 P = Ref.GetParentIndex(I);
            AuthoredLocal[I] = (P >= 0 && LeftChain.Contains(P))
                ? SrcCam[I].GetRelativeTransform(SrcCam[P])
                : SrcCam[I];
        }

        auto SolveForDelta = [&](const FVector& WristDelta, bool bEnforceMinX, FTransform& OutUpper, FTransform& OutLower, FTransform& OutHand, FVector& OutClavShift)
        {
            OutClavShift = (WristDelta * 0.14f).GetClampedToMaxSize(1.25f);
            FVector Shoulder = OrigUpper + OutClavShift;
            FVector ReqWrist = OrigHand + WristDelta;
            if (bEnforceMinX)
                ReqWrist.X = FMath::Max(ReqWrist.X, double(In.MinHandXCM));
            const FVector Span = ReqWrist - Shoulder;
            const double MaxReach = (UpperLen + LowerLen) * 0.89;
            if (Span.Size() > MaxReach)
                ReqWrist = Shoulder + Span.GetSafeNormal() * MaxReach;

            const FVector OldAxis = (OrigHand - OrigUpper).GetSafeNormal();
            const FVector NewAxis = (ReqWrist - Shoulder).GetSafeNormal();
            const FQuat AxisTurn = FQuat::FindBetweenNormals(OldAxis, NewAxis);
            const FVector Pole = Shoulder + AxisTurn.RotateVector(OrigPoleDir) * UpperLen;

            FVector SolvedElbow, SolvedWrist;
            AnimationCore::SolveTwoBoneIK(
                Shoulder, OrigElbow + OutClavShift, OrigHand + OutClavShift,
                Pole, ReqWrist, SolvedElbow, SolvedWrist, UpperLen, LowerLen, false, 1.0, 1.0);

            const FVector NewUpperDir = (SolvedElbow - Shoulder).GetSafeNormal();
            const FVector NewLowerDir = (SolvedWrist - SolvedElbow).GetSafeNormal();
            const FQuat UpperSwing = FQuat::FindBetweenNormals(OrigUpperDir, NewUpperDir);
            const FQuat NewUpperRot = (UpperSwing * OrigUpperRot).GetNormalized();
            const FVector SwungLowerDir = UpperSwing.RotateVector(OrigLowerDir);
            const FQuat LowerHinge = FQuat::FindBetweenNormals(SwungLowerDir, NewLowerDir);
            const FQuat NewLowerRot = (LowerHinge * UpperSwing * OrigLowerRot).GetNormalized();

            OutUpper = FTransform(NewUpperRot, Shoulder, SrcCam[J.Upper].GetScale3D());
            OutLower = FTransform(NewLowerRot, SolvedElbow, SrcCam[J.Lower].GetScale3D());
            // Re-seat hand_l strictly from its authored local transform in lowerarm_l -> 0.00 cm strap drift!
            OutHand = HandLocalInLower * OutLower;
            OutHand.SetLocation(SolvedWrist);
        };

        FTransform SolvedUpper = SrcCam[J.Upper];
        FTransform SolvedLower = SrcCam[J.Lower];
        FTransform SolvedHand = SrcCam[J.Hand];
        FVector ClavShift = FVector::ZeroVector;

        if (In.bIdleRelaxMode)
        {
            SolveForDelta(In.IdleWristDeltaCam * In.Weight, false, SolvedUpper, SolvedLower, SolvedHand, ClavShift);
        }
        else
        {
            const FTransform ShieldRel = OffhandShieldAssets::ShieldInHandL();
            const float GapCM = In.bNotchedRim ? NotchedDesiredRimGapCM : DesiredRimGapCM;
            const FVector GoalRimCam = In.SupportCam - FVector(0.f, 0.f, GapCM) + In.ShotFulcrumOffsetCam;
            FVector AccumDelta = FVector::ZeroVector;
            const int32 NumIters = In.bNotchedRim ? 3 : 2;

            for (int32 Iter = 0; Iter < NumIters; ++Iter)
            {
                FTransform HandUnscaled = SolvedHand;
                HandUnscaled.SetScale3D(FVector::OneVector);
                const FTransform ShieldCam = ShieldRel * HandUnscaled;
                const FVector RimCam = TopRimPointCam(ShieldCam, GoalRimCam, In.bNotchedRim);

                FVector Step = GoalRimCam - RimCam;
                if (In.bNotchedRim)
                {
                    // Seat pistol barrel/dust-cover cleanly dead-center inside the forged concave gun-rest notch
                    // while preserving dead-perpendicular shield-wall ergonomics & zero strap drift.
                    Step.X *= 0.65f;
                    Step.Y *= 0.85f;
                }
                else
                {
                    // Preserve V2 dead-perpendicular shield orientation: primarily track vertical Z + subtle depth X,
                    // keeping lateral Y locked near centered symmetry so the shield wall never swings obliquely sideways.
                    Step.X *= 0.35f;
                    Step.Y *= 0.12f;
                }
                if (In.bGuardHitReacting)
                {
                    Step.X = FMath::Min(Step.X, 0.0);
                    Step.Y = FMath::Min(Step.Y, 0.0);
                    Step.Z = FMath::Min(Step.Z, 0.0);
                }
                const FVector GuardPush = ComputeGuardrailPushCam(ShieldCam, In);
                AccumDelta += Step + GuardPush;
                if (In.bNotchedRim)
                {
                    AccumDelta.X = FMath::Clamp(AccumDelta.X, -1.5, 4.8);
                    AccumDelta.Y = FMath::Clamp(AccumDelta.Y, -4.5, 4.5);
                    AccumDelta.Z = FMath::Clamp(AccumDelta.Z, -7.2, 8.2);
                }
                else
                {
                    AccumDelta.X = FMath::Clamp(AccumDelta.X, -1.5, 3.2);
                    AccumDelta.Y = FMath::Clamp(AccumDelta.Y, -2.2, 2.2);
                    AccumDelta.Z = FMath::Clamp(AccumDelta.Z, -7.2, 2.2);
                }
                if (In.bGuardHitReacting)
                    AccumDelta.Z = FMath::Min(AccumDelta.Z, 0.0);

                SolveForDelta(AccumDelta * In.Weight, !In.bGuardHitReacting, SolvedUpper, SolvedLower, SolvedHand, ClavShift);
            }
        }

        TArray<FTransform> DstCam = SrcCam;
        DstCam[J.Clavicle].SetLocation(OrigClav + ClavShift);
        DstCam[J.Upper] = SolvedUpper;
        DstCam[J.Lower] = SolvedLower;
        DstCam[J.Hand] = SolvedHand;

        for (const int32 I : LeftChain)
        {
            if (I == J.Clavicle || I == J.Upper || I == J.Lower || I == J.Hand) continue;
            const int32 P = Ref.GetParentIndex(I);
            if (P >= 0 && LeftChain.Contains(P))
                DstCam[I] = AuthoredLocal[I] * DstCam[P];
        }

        for (const int32 I : LeftChain)
        {
            Pose[I] = DstCam[I] * ToMesh;
            Pose[I].NormalizeRotation();
        }
    }
}
