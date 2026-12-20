#include "FishingRodAnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNodeBase.h"
#include "BonePose.h"

namespace
{
    constexpr int32 kShaftBoneCount = 9;
    static const FName kShaftBoneNames[kShaftBoneCount] = {
        FName(TEXT("rod_shaft_01")),
        FName(TEXT("rod_shaft_02")),
        FName(TEXT("rod_shaft_03")),
        FName(TEXT("rod_shaft_04")),
        FName(TEXT("rod_shaft_05")),
        FName(TEXT("rod_shaft_06")),
        FName(TEXT("rod_shaft_07")),
        FName(TEXT("rod_shaft_08")),
        FName(TEXT("rod_shaft_09")),
    };
    static const FName kSpoolBoneName(TEXT("rod_reel_spool"));

    // True tapered split-cane bamboo flexural rigidity profile (EI ~ r^4, sums to 1.000):
    // Stiff power butt near cork grip -> progressively supple, whippy upper 4 segments (70% of flex!).
    constexpr float kMode1CantileverProfile[kShaftBoneCount] = {
        0.018f, 0.032f, 0.052f, 0.078f, 0.110f, 0.145f, 0.175f, 0.195f, 0.195f
    };

    // Mode 2 higher-harmonic S-curve whip wave:
    // Positive Mode2 bends lower blank forward while upper tip lags backward (authentic accelerating cast S-curve!),
    // then snaps explosively through zero to whip the tip forward!
    constexpr float kMode2SCurveProfile[kShaftBoneCount] = {
        0.16f, 0.24f, 0.22f, 0.10f, -0.06f, -0.20f, -0.28f, -0.34f, -0.32f
    };

    // High-frequency fish-struggle tremor concentrated in the fine bamboo tip joints
    constexpr float kTipTremorProfile[kShaftBoneCount] = {
        0.00f, 0.01f, 0.03f, 0.06f, 0.12f, 0.22f, 0.36f, 0.54f, 0.72f
    };
}

struct FFishingRodAnimProxy : public FAnimInstanceProxy
{
    explicit FFishingRodAnimProxy(UFishingRodAnimInstance* InInstance)
        : FAnimInstanceProxy(InInstance)
        , RodOwner(InInstance)
    {
    }

    virtual void Initialize(UAnimInstance* InAnimInstance) override
    {
        FAnimInstanceProxy::Initialize(InAnimInstance);
        CachedBoneSerialNumber = 0;
    }

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
        if (!RodOwner) return;

        const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
        if (Dt > SMALL_NUMBER)
        {
            // Sub-step twice for rock-solid spring-damper stability even at 30 FPS!
            const int32 SubSteps = (Dt > 0.018f) ? 2 : 1;
            const float h = Dt / float(SubSteps);

            // Mode 1: Supple fundamental bamboo cantilever (f1 ~ 2.15 Hz, low damping zeta1 = 0.16 for lush rebound!)
            constexpr float Omega1 = 13.5f;
            constexpr float Omega1Sq = Omega1 * Omega1;
            constexpr float Damp1 = 2.f * 0.165f * Omega1;

            // Mode 2: 2nd-harmonic S-curve traveling whip wave (f2 ~ 4.70 Hz, zeta2 = 0.20)
            constexpr float Omega2 = 29.5f;
            constexpr float Omega2Sq = Omega2 * Omega2;
            constexpr float Damp2 = 2.f * 0.20f * Omega2;

            for (int32 s = 0; s < SubSteps; ++s)
            {
                const float LoadAlpha = 1.f - FMath::Exp(-16.5f * h);
                RodOwner->CurrentBendPitchDeg = FMath::Lerp(RodOwner->CurrentBendPitchDeg, RodOwner->TargetBendPitchDeg, LoadAlpha);
                RodOwner->CurrentBendYawDeg   = FMath::Lerp(RodOwner->CurrentBendYawDeg,   RodOwner->TargetBendYawDeg,   LoadAlpha);

                // Semi-implicit Euler integration for Mode 1 fundamental whip
                const float Acc1P = -Omega1Sq * RodOwner->WhipPitchDeg - Damp1 * RodOwner->WhipPitchVelDegS;
                const float Acc1Y = -Omega1Sq * RodOwner->WhipYawDeg   - Damp1 * RodOwner->WhipYawVelDegS;
                RodOwner->WhipPitchVelDegS = FMath::Clamp(RodOwner->WhipPitchVelDegS + Acc1P * h, -1600.f, 1600.f);
                RodOwner->WhipYawVelDegS   = FMath::Clamp(RodOwner->WhipYawVelDegS   + Acc1Y * h, -1400.f, 1400.f);
                RodOwner->WhipPitchDeg = FMath::Clamp(RodOwner->WhipPitchDeg + RodOwner->WhipPitchVelDegS * h, -92.f, 95.f);
                RodOwner->WhipYawDeg   = FMath::Clamp(RodOwner->WhipYawDeg   + RodOwner->WhipYawVelDegS   * h, -78.f, 78.f);

                // Semi-implicit Euler integration for Mode 2 S-curve wave
                const float Acc2P = -Omega2Sq * RodOwner->Mode2PitchDeg - Damp2 * RodOwner->Mode2PitchVelDegS;
                const float Acc2Y = -Omega2Sq * RodOwner->Mode2YawDeg   - Damp2 * RodOwner->Mode2YawVelDegS;
                RodOwner->Mode2PitchVelDegS = FMath::Clamp(RodOwner->Mode2PitchVelDegS + Acc2P * h, -2200.f, 2200.f);
                RodOwner->Mode2YawVelDegS   = FMath::Clamp(RodOwner->Mode2YawVelDegS   + Acc2Y * h, -1800.f, 1800.f);
                RodOwner->Mode2PitchDeg = FMath::Clamp(RodOwner->Mode2PitchDeg + RodOwner->Mode2PitchVelDegS * h, -72.f, 72.f);
                RodOwner->Mode2YawDeg   = FMath::Clamp(RodOwner->Mode2YawDeg   + RodOwner->Mode2YawVelDegS   * h, -60.f, 60.f);
            }

            // Continuous centerpin reel spool rotation
            RodOwner->SpoolAngleDeg = FMath::Fmod(RodOwner->SpoolAngleDeg + RodOwner->ReelSpinRateDegS * Dt, 360.f);
            RodOwner->TremorClock += Dt;
        }

        EvalBendPitchDeg  = FMath::Clamp(RodOwner->CurrentBendPitchDeg + RodOwner->WhipPitchDeg, -98.f, 142.f);
        EvalBendYawDeg    = FMath::Clamp(RodOwner->CurrentBendYawDeg   + RodOwner->WhipYawDeg,   -90.f,  90.f);
        EvalMode2PitchDeg = FMath::Clamp(RodOwner->Mode2PitchDeg, -72.f, 72.f);
        EvalMode2YawDeg   = FMath::Clamp(RodOwner->Mode2YawDeg,   -60.f, 60.f);
        EvalSpoolDeg      = RodOwner->SpoolAngleDeg;
        EvalTremor01      = FMath::Clamp(RodOwner->FightTremor01, 0.f, 1.f);
        EvalClock         = RodOwner->TremorClock;
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        Output.ResetToRefPose();
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        const uint16 CurSerial = Bones.GetSerialNumber();
        if (CachedBoneSerialNumber != CurSerial)
        {
            const FReferenceSkeleton& RefSkel = Bones.GetReferenceSkeleton();
            for (int32 i = 0; i < kShaftBoneCount; ++i)
            {
                const int32 MeshIdx = RefSkel.FindBoneIndex(kShaftBoneNames[i]);
                ShaftCompact[i] = (MeshIdx != INDEX_NONE) ? Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIdx)) : FCompactPoseBoneIndex(INDEX_NONE);
            }
            const int32 SpoolMeshIdx = RefSkel.FindBoneIndex(kSpoolBoneName);
            SpoolCompact = (SpoolMeshIdx != INDEX_NONE) ? Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(SpoolMeshIdx)) : FCompactPoseBoneIndex(INDEX_NONE);
            CachedBoneSerialNumber = CurSerial;
        }

        // High-frequency organic multi-sine fish-struggle tip vibration
        const float VibP = EvalTremor01 * (
            4.2f * FMath::Sin(EvalClock * 28.0f) +
            2.1f * FMath::Sin(EvalClock * 46.0f + 1.1f));
        const float VibY = EvalTremor01 * (
            3.4f * FMath::Sin(EvalClock * 22.0f + 0.7f) +
            1.8f * FMath::Sin(EvalClock * 41.0f + 2.3f));

        // Apply coupled 2-mode tapered Euler-Bernoulli curvature to rod_shaft_01..09 in bone-local space!
        // Verified bone axes: Local Z (+Y right) bends +Z shaft FORWARD toward +X; Local X (+X forward) bends RIGHT toward +Y.
        for (int32 i = 0; i < kShaftBoneCount; ++i)
        {
            const FCompactPoseBoneIndex CIdx = ShaftCompact[i];
            if (!CIdx.IsValid()) continue;

            const float SegPitchDeg =
                EvalBendPitchDeg  * kMode1CantileverProfile[i] +
                EvalMode2PitchDeg * kMode2SCurveProfile[i]     +
                VibP              * kTipTremorProfile[i];
            const float SegYawDeg =
                EvalBendYawDeg    * kMode1CantileverProfile[i] +
                EvalMode2YawDeg   * kMode2SCurveProfile[i]     +
                VibY              * kTipTremorProfile[i];

            const float PitchRad = FMath::DegreesToRadians( SegPitchDeg);
            const float YawRad   = FMath::DegreesToRadians(-SegYawDeg);

            FTransform& BoneXform = Output.Pose[CIdx];
            const FQuat BendDelta = FQuat(FVector::ZAxisVector, PitchRad) * FQuat(FVector::XAxisVector, YawRad);
            BoneXform.SetRotation(BoneXform.GetRotation() * BendDelta);
            BoneXform.NormalizeRotation();
        }

        // Rotate centerpin reel spool cleanly around its own local +Y spindle axis
        if (SpoolCompact.IsValid())
        {
            FTransform& SpoolXform = Output.Pose[SpoolCompact];
            const FQuat SpinDelta(FVector::YAxisVector, FMath::DegreesToRadians(EvalSpoolDeg));
            SpoolXform.SetRotation(SpoolXform.GetRotation() * SpinDelta);
            SpoolXform.NormalizeRotation();
        }
        return true;
    }

    UFishingRodAnimInstance* RodOwner = nullptr;
    uint16 CachedBoneSerialNumber = 0;
    FCompactPoseBoneIndex ShaftCompact[kShaftBoneCount];
    FCompactPoseBoneIndex SpoolCompact = FCompactPoseBoneIndex(INDEX_NONE);

    float EvalBendPitchDeg = 0.f;
    float EvalBendYawDeg = 0.f;
    float EvalMode2PitchDeg = 0.f;
    float EvalMode2YawDeg = 0.f;
    float EvalSpoolDeg = 0.f;
    float EvalTremor01 = 0.f;
    float EvalClock = 0.f;
};

void UFishingRodAnimInstance::AddWhipImpulse(float PitchImpulseDegS, float YawImpulseDegS, float Mode2PitchImpulseDegS, float Mode2YawImpulseDegS)
{
    WhipPitchVelDegS  = FMath::Clamp(WhipPitchVelDegS  + PitchImpulseDegS,      -1600.f, 1600.f);
    WhipYawVelDegS    = FMath::Clamp(WhipYawVelDegS    + YawImpulseDegS,        -1400.f, 1400.f);
    Mode2PitchVelDegS = FMath::Clamp(Mode2PitchVelDegS + Mode2PitchImpulseDegS, -2200.f, 2200.f);
    Mode2YawVelDegS   = FMath::Clamp(Mode2YawVelDegS   + Mode2YawImpulseDegS,   -1800.f, 1800.f);
}

void UFishingRodAnimInstance::FeedHandleAngularVelocity(float PitchVelDegS, float YawVelDegS, float DeltaSeconds)
{
    const float Dt = FMath::Clamp(DeltaSeconds, 0.001f, 0.05f);
    const float ClampedPitchVel = FMath::Clamp(PitchVelDegS, -950.f, 950.f);
    const float ClampedYawVel   = FMath::Clamp(YawVelDegS,   -950.f, 950.f);

    if (!bHasPrevHandleVel)
    {
        PrevHandlePitchVelDegS = ClampedPitchVel;
        PrevHandleYawVelDegS   = ClampedYawVel;
        bHasPrevHandleVel = true;
        return;
    }

    // Angular acceleration (deg/s^2) of the rod butt drives inertial tip lag (Mode 1 opposes handle accel, Mode 2 forms S-curve!).
    // Note on signs:
    //   PitchVelDegS > 0 means butt swings FORWARD-DOWN (toward water, increasing forward pitch).
    //   When butt accelerates forward-down (PitchAcc > 0), inertia lags the tip BACKWARD (negative Mode 1, positive Mode 2 S-curve!).
    //   When butt stops abruptly (PitchAcc < 0), inertia whips the tip VIOLENTLY FORWARD (positive Mode 1, negative Mode 2 snap!).
    const float PitchAcc = FMath::Clamp((ClampedPitchVel - PrevHandlePitchVelDegS) / Dt, -4500.f, 4500.f);
    const float YawAcc   = FMath::Clamp((ClampedYawVel   - PrevHandleYawVelDegS)   / Dt, -4500.f, 4500.f);
    PrevHandlePitchVelDegS = ClampedPitchVel;
    PrevHandleYawVelDegS   = ClampedYawVel;

    // Combine acceleration-driven inertial kick + gentle aerodynamic drag opposing steady swing velocity
    const float DeltaVel1P = (-0.28f * PitchAcc - 1.15f * ClampedPitchVel) * Dt;
    const float DeltaVel1Y = (-0.24f * YawAcc   - 0.95f * ClampedYawVel)   * Dt;
    const float DeltaVel2P = ( 0.34f * PitchAcc) * Dt;
    const float DeltaVel2Y = ( 0.28f * YawAcc)   * Dt;

    AddWhipImpulse(DeltaVel1P, DeltaVel1Y, DeltaVel2P, DeltaVel2Y);
}

void UFishingRodAnimInstance::SnapBendImmediate(float PitchDeg, float YawDeg, float InSpoolAngleDeg, float InMode2PitchDeg, float InMode2YawDeg)
{
    TargetBendPitchDeg = CurrentBendPitchDeg = PitchDeg;
    TargetBendYawDeg   = CurrentBendYawDeg   = YawDeg;
    WhipPitchDeg = WhipPitchVelDegS = 0.f;
    WhipYawDeg   = WhipYawVelDegS   = 0.f;
    Mode2PitchDeg = InMode2PitchDeg;
    Mode2PitchVelDegS = 0.f;
    Mode2YawDeg   = InMode2YawDeg;
    Mode2YawVelDegS = 0.f;
    bHasPrevHandleVel = false;
    SpoolAngleDeg = InSpoolAngleDeg;
}

FAnimInstanceProxy* UFishingRodAnimInstance::CreateAnimInstanceProxy()
{
    return new FFishingRodAnimProxy(this);
}

void UFishingRodAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy)
{
    delete static_cast<FFishingRodAnimProxy*>(Proxy);
}
