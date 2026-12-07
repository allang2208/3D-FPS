#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimSequenceBase.h"
#include "../OffhandReloadHandoff.h"

/**
 * Authored first-person & world asset bindings and clip timings for the Wooden Buckler shield.
 * Source: SourceAssets/Weapons/Shields/WoodenBuckler/author_shield_animations.py (WoodenBucklerAnim20261128-R2).
 */
namespace OffhandShieldAssets
{
    inline constexpr const TCHAR* ArmsMesh = TEXT("/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms.SK_FrostSword_Arms");
    inline constexpr const TCHAR* BucklerMesh = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/SM_WoodenBuckler.SM_WoodenBuckler");
    inline constexpr const TCHAR* BucklerThrownMesh = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/SM_WoodenBuckler_Thrown.SM_WoodenBuckler_Thrown");
    inline constexpr const TCHAR* BucklerMaterial = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler.M_WoodenBuckler");

    inline constexpr const TCHAR* EquipClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_Equip.A_Shield_Equip");
    inline constexpr const TCHAR* IdleClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_Idle.A_Shield_Idle");
    inline constexpr const TCHAR* AttackYieldClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_AttackYield.A_Shield_AttackYield");
    inline constexpr const TCHAR* GuardClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_Guard.A_Shield_Guard");
    inline constexpr const TCHAR* GuardHitClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_GuardHit.A_Shield_GuardHit");
    inline constexpr const TCHAR* GuardBreakClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_GuardBreak.A_Shield_GuardBreak");
    inline constexpr const TCHAR* BashClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_Bash.A_Shield_Bash");
    inline constexpr const TCHAR* SlamClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_Slam.A_Shield_Slam");
    inline constexpr const TCHAR* ChargeClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_Charge.A_Shield_Charge");
    inline constexpr const TCHAR* PistolBraceClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_PistolBrace.A_Shield_PistolBrace");
    inline constexpr const TCHAR* PistolBraceHitClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_PistolBraceHit.A_Shield_PistolBraceHit");
    inline constexpr const TCHAR* ThrowClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_Throw.A_Shield_Throw");
    inline constexpr const TCHAR* ThrowCatchClip = TEXT("/Game/Weapons/Shields/WoodenBuckler20261128/Animations/A_Shield_ThrowCatch.A_Shield_ThrowCatch");

    inline const FName ClipEquip(TEXT("Equip"));
    inline const FName ClipIdle(TEXT("Idle"));
    inline const FName ClipAttackYield(TEXT("AttackYield"));
    inline const FName ClipGuard(TEXT("Guard"));
    inline const FName ClipGuardHit(TEXT("GuardHit"));
    inline const FName ClipGuardBreak(TEXT("GuardBreak"));
    inline const FName ClipBash(TEXT("Bash"));
    inline const FName ClipSlam(TEXT("Slam"));
    inline const FName ClipCharge(TEXT("Charge"));
    inline const FName ClipPistolBrace(TEXT("PistolBrace"));
    inline const FName ClipPistolBraceHit(TEXT("PistolBraceHit"));
    inline const FName ClipThrow(TEXT("Throw"));
    inline const FName ClipThrowCatch(TEXT("ThrowCatch"));

    inline constexpr float EquipSeconds = 0.55f;
    inline constexpr float IdleSeconds = 2.40f;
    inline constexpr float YieldInSeconds = 0.16f;
    inline constexpr float YieldHoldEndSeconds = 0.42f;
    inline constexpr float YieldLengthSeconds = 0.60f;
    inline constexpr float GuardHoldStartSeconds = 0.20f;
    inline constexpr float GuardBreathSeconds = 1.80f;
    inline constexpr float GuardHitSeconds = 0.32f;
    inline constexpr float GuardBreakSeconds = 1.50f;
    inline constexpr float BashLengthSeconds = 0.46f;
    inline constexpr float BashReleaseSeconds = 0.016f;
    inline constexpr float BashCockSeconds = 0.044f;
    inline constexpr float BashContactSeconds = 0.084f;
    inline constexpr float BashFollowSeconds = 0.295f;
    inline constexpr float BashHitStopSeconds = 0.125f;
    inline constexpr float BashWallHitStopSeconds = 0.088f;
    inline constexpr float BashQueryRadiusCM = 24.f;
    inline constexpr float EntryBlendSeconds = 0.10f;

    /** Scaled hitstop duration (停帧/卡肉): 125 ms heavy stop-frame on flesh/enemy hit, 88 ms on solid wall/prop, 0 on air. */
    inline float BashHitStopFor(float ImpactStrength)
    {
        if (ImpactStrength <= 0.f) return 0.f;
        return ImpactStrength >= 0.90f ? BashHitStopSeconds : BashWallHitStopSeconds;
    }

    /** Whole-rig forward torso/shoulder step-in during ShieldBash (camera space cm).
     *  Accelerates monotonically into contact (84 ms), hard-stops at +6.4 cm across the 211 ms apex hold, then retracts crisply. */
    inline FVector BashBodyLungeOffset(float ActionAge)
    {
        if (ActionAge <= 0.f || ActionAge >= BashLengthSeconds) return FVector::ZeroVector;
        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };
        float X = 0.f;
        if (ActionAge <= BashCockSeconds)
            X = FMath::Lerp(0.f, -1.2f, Smooth(ActionAge / BashCockSeconds));
        else if (ActionAge <= BashContactSeconds)
            X = FMath::Lerp(-1.2f, 5.7f, FMath::Pow((ActionAge - BashCockSeconds) / (BashContactSeconds - BashCockSeconds), 1.60f));
        else if (ActionAge <= 0.100f)
            X = FMath::Lerp(5.7f, 6.4f, 1.f - FMath::Pow(1.f - (ActionAge - BashContactSeconds) / 0.016f, 2.6f));
        else if (ActionAge <= BashFollowSeconds)
            X = FMath::Lerp(6.4f, 5.8f, Smooth((ActionAge - 0.100f) / (BashFollowSeconds - 0.100f)));
        else
            X = 5.8f * (1.f - Quintic((ActionAge - BashFollowSeconds) / (BashLengthSeconds - BashFollowSeconds)));
        return FVector(X, 0.f, 0.f);
    }

    /** Heavy 1P viewmodel hitstop jam & 165 Hz crunch bite during 125 ms stop-frame + single damped braced settle (zero yo-yo). */
    inline FVector BashRecoilOffset(float ImpactAge, float ImpactStrength)
    {
        if (ImpactAge < 0.f || ImpactStrength <= 0.f) return FVector::ZeroVector;
        const float Strength = FMath::Clamp(ImpactStrength, 0.f, 1.f);
        const float Stop = BashHitStopFor(Strength);
        if (ImpactAge < Stop)
        {
            const float Decay = FMath::Exp(-7.5f * ImpactAge);
            const float Vib = (FMath::Sin(165.f * ImpactAge) + 0.45f * FMath::Cos(235.f * ImpactAge)) * Decay * Strength;
            const float VibX = (FMath::Cos(175.f * ImpactAge) + 0.40f * FMath::Sin(250.f * ImpactAge)) * Decay * Strength;
            return FVector((-2.40f * Strength) + 1.15f * VibX, 0.85f * Vib, -0.62f * Vib);
        }
        const float T = ImpactAge - Stop;
        if (T >= 0.21f) return FVector::ZeroVector;
        // Single monotonic braced absorption (-2.4 -> -3.4 cm settle, then smoothly yields into recovery; zero yo-yo re-extend).
        const float Settle = FMath::Lerp(2.40f, 3.40f, FMath::SmoothStep(0.f, 0.026f, T));
        const float Fade = 1.f - FMath::SmoothStep(0.060f, 0.21f, T);
        return FVector(-Settle * Fade * Strength, -0.95f * Fade * Strength, -0.68f * Fade * Strength);
    }

    /** Camera-space 1P shield-rig rotational impact crunch & bite during 125 ms hitstop + single damped torque settle. */
    inline FRotator BashRecoilRotation(float ImpactAge, float ImpactStrength)
    {
        if (ImpactAge < 0.f || ImpactStrength <= 0.f) return FRotator::ZeroRotator;
        const float Strength = FMath::Clamp(ImpactStrength, 0.f, 1.f);
        const float Stop = BashHitStopFor(Strength);
        if (ImpactAge < Stop)
        {
            const float Decay = FMath::Exp(-8.0f * ImpactAge);
            const float Vib = (FMath::Sin(155.f * ImpactAge) + 0.45f * FMath::Cos(225.f * ImpactAge)) * Decay * Strength;
            return FRotator(-1.60f * Strength + 2.10f * Vib, -1.25f * Vib, -2.25f * Vib);
        }
        const float T = ImpactAge - Stop;
        if (T >= 0.21f) return FRotator::ZeroRotator;
        const float Rise = FMath::SmoothStep(0.f, 0.026f, T);
        const float Fade = 1.f - FMath::SmoothStep(0.060f, 0.21f, T);
        const float Pitch = FMath::Lerp(-1.60f, 2.75f, Rise) * Fade * Strength;
        return FRotator(Pitch, -2.05f * Rise * Fade * Strength, -2.95f * Rise * Fade * Strength);
    }

    /** Heavy critically-damped 1-way impact slam + high-energy dual-frequency trauma shake across 125 ms hitstop & release.
     *  Calibrated for CameraMotionScale=0.45 -> ~-4.7 deg crisp slam + +/-1.1 deg bone-jarring tactile shake, zero cosine drift. */
    inline void BashImpactCamera(float ImpactAge, float ImpactStrength, FVector& Location, FRotator& Rotation)
    {
        if (ImpactAge < 0.f || ImpactAge >= 0.235f || ImpactStrength <= 0.f) return;
        const float Strength = FMath::Clamp(ImpactStrength, 0.f, 1.f);
        const float Stop = BashHitStopFor(Strength);
        const float Onset = 1.f - FMath::Exp(-ImpactAge / 0.004f);
        const float Fade = 1.f - FMath::SmoothStep(0.145f, 0.235f, ImpactAge);
        const float Punch = Onset * FMath::Exp(-ImpactAge / 0.056f) * Fade * Strength;
        const float ShakeSpan = Stop + 0.065f;
        float VibX = 0.f, VibY = 0.f, VibZ = 0.f;
        if (ImpactAge < ShakeSpan)
        {
            const float ShakeEnv = Onset * FMath::Exp(-10.5f * ImpactAge) * (1.f - FMath::SmoothStep(Stop * 0.72f, ShakeSpan, ImpactAge)) * Strength;
            VibX = (FMath::Sin(132.f * ImpactAge) + 0.55f * FMath::Cos(198.f * ImpactAge)) * ShakeEnv;
            VibY = (FMath::Cos(146.f * ImpactAge) - 0.50f * FMath::Sin(215.f * ImpactAge)) * ShakeEnv;
            VibZ = (FMath::Sin(158.f * ImpactAge + 0.9f) + 0.45f * FMath::Cos(232.f * ImpactAge)) * ShakeEnv;
        }
        Location += FVector(-12.5f, 0.90f, 0.65f) * Punch + FVector(-1.40f * VibX, 1.35f * VibY, -1.15f * VibZ);
        Rotation += FRotator(-10.5f, 1.85f, 2.65f) * Punch + FRotator(1.95f * VibZ, -1.65f * VibY, 2.40f * VibX);
    }

    /** Crisp zero-rattle 1-way inertial brick-wall stop on air punch at apex lock-in. */
    inline void BashMissApexAccent(float ImpactAge, FVector& Location, FRotator& Rotation)
    {
        if (ImpactAge < 0.f || ImpactAge >= 0.105f) return;
        const float E = FMath::SmoothStep(0.f, 0.007f, ImpactAge) * (1.f - FMath::SmoothStep(0.022f, 0.105f, ImpactAge));
        Location += FVector(2.2f, 0.22f, -0.28f) * E;
        Rotation += FRotator(-2.00f, 0.42f, 0.62f) * E;
    }

    /** Exact rigid transform placing 52.5 cm SM_WoodenBuckler inside unscaled SK_FrostSword_Arms hand_l (cm):
     *  forearm passes straight through the rear leather strap (系带) and left fist grips the vertical handle (扶手). */
    inline FTransform ShieldInHandL()
    {
        return FTransform(
            FQuat(0.81688431, 0.56859664, 0.05914175, -0.07681233).GetNormalized(),
            FVector(9.467967, -1.411384, -2.888534),
            FVector::OneVector);
    }

    inline bool IsBreathingGuardClip(const UAnimSequenceBase* Clip)
    {
        return Clip && Clip->GetPlayLength() >= GuardHoldStartSeconds + GuardBreathSeconds - 0.02f;
    }

    inline float AdvanceGuardView(const UAnimSequenceBase* Clip, float Time, float Delta, float Speed)
    {
        const float Hold = GuardHoldStartSeconds;
        if (!IsBreathingGuardClip(Clip))
            return FMath::Min(Clip ? FMath::Min(Clip->GetPlayLength(), Hold) : Hold, Time + Delta * Speed);
        Time += Time < Hold ? Delta * Speed : Delta;
        const float Length = Clip->GetPlayLength();
        while (Time >= Length)
            Time -= GuardBreathSeconds;
        return Time;
    }

    // ----------------------------------------------------------------------- Organic 1P Reload Sling-Back & Weighty Re-Equip Motion
    // Camera-space left-shoulder anchor: rotating the left shield rig around this pivot keeps the shoulder
    // anatomically behind the eye plane while the forearm/buckler swings naturally around the left flank.
    inline const FVector ReloadSlingPivotCam(-6.f, -21.f, -18.f);

    inline float Smooth01(float U)
    {
        U = FMath::Clamp(U, 0.f, 1.f);
        return U * U * (3.f - 2.f * U);
    }

    inline float Quintic01(float U)
    {
        U = FMath::Clamp(U, 0.f, 1.f);
        return U * U * U * (10.f + U * (-15.f + 6.f * U));
    }

    /** Forceful non-linear reload sling-back (Lower phase, Progress in [0..1]):
     *   0.00..0.12: crisp upward-inward muscular chamber (breaks mechanical linear onset)
     *   0.12..0.66: explosive edge-first whip outward-left & behind left hip (peak speed ~t=0.29 in view)
     *   0.66..1.00: smooth follow-through tuck behind flank as left hand releases for magazine reload. */
    inline void SampleReloadSlingLower(float Progress, FVector& OutOffset, FRotator& OutRot)
    {
        const float P = FMath::Clamp(Progress, 0.f, 1.f);
        if (P <= 0.12f)
        {
            const float U = Smooth01(P / 0.12f);
            OutOffset = FMath::Lerp(FVector::ZeroVector, FVector(2.2f, 2.4f, 2.5f), U);
            OutRot = FRotator(3.8f * U, 5.0f * U, 4.2f * U);
        }
        else if (P <= 0.66f)
        {
            const float S = (P - 0.12f) / 0.54f;
            const float W = Smooth01(FMath::Pow(S, 0.78f));
            const float Arc = FMath::Sin(PI * S);
            OutOffset = FMath::Lerp(FVector(2.2f, 2.4f, 2.5f), FVector(-21.0f, -10.5f, -18.5f), W)
                + FVector(0.f, -4.2f * Arc, 2.0f * Arc);
            OutRot = FRotator(
                FMath::Lerp(3.8f, -20.0f, W),
                FMath::Lerp(5.0f, -40.0f, W),
                FMath::Lerp(4.2f, -26.0f, W));
        }
        else
        {
            const float T = Smooth01((P - 0.66f) / 0.34f);
            OutOffset = FMath::Lerp(FVector(-21.0f, -10.5f, -18.5f), FVector(-27.0f, -13.0f, -24.5f), T);
            OutRot = FRotator(
                FMath::Lerp(-20.0f, -24.0f, T),
                FMath::Lerp(-40.0f, -46.0f, T),
                FMath::Lerp(-26.0f, -30.0f, T));
        }
    }

    /** Weighty non-linear shield return from behind the left hip (Raise phase, LiftProgress in [0..1]):
     *   0.00..0.62: energetic wide-left forward sweep out from rear hip into ready pocket
     *   0.62..1.00: oak-and-iron overshoot (+2.8 cm / +4.8..+6.0 deg) & critically damped settle to exact 0. */
    inline void SampleReloadSlingRaise(float LiftProgress, float Scale, FVector& OutOffset, FRotator& OutRot)
    {
        const float L = FMath::Clamp(LiftProgress, 0.f, 1.f);
        const float Scl = FMath::Clamp(Scale, 0.f, 1.f);
        if (Scl <= UE_SMALL_NUMBER || L >= 1.f - UE_SMALL_NUMBER)
        {
            OutOffset = FVector::ZeroVector;
            OutRot = FRotator::ZeroRotator;
            return;
        }
        if (L <= 0.62f)
        {
            const float S = L / 0.62f;
            const float U = 1.f - FMath::Pow(1.f - Smooth01(S), 1.35f);
            const float Bow = FMath::Sin(PI * S);
            OutOffset = FMath::Lerp(FVector(-27.0f, -13.0f, -24.5f), FVector(2.8f, 2.5f, 2.7f), U)
                + FVector(-1.8f * Bow, -5.8f * Bow, -2.5f * Bow);
            OutRot = FRotator(
                FMath::Lerp(-24.0f, 4.8f, U),
                FMath::Lerp(-46.0f, 6.0f, U),
                FMath::Lerp(-30.0f, 4.2f, U));
        }
        else
        {
            const float T = (L - 0.62f) / 0.38f;
            const float D = 1.f - Quintic01(T);
            const float Dip = FMath::Sin(PI * T) * (1.f - T);
            OutOffset = FVector(2.8f * D, 2.5f * D, 2.7f * D - 0.6f * Dip);
            OutRot = FRotator(4.8f * D - 0.9f * Dip, 6.0f * D, 4.2f * D - 0.5f * Dip);
        }
        OutOffset *= Scl;
        OutRot *= Scl;
    }

    /** Non-linear time warp for A_Shield_Equip so general shield draw has crisp load -> brisk haul -> weighty lock-in. */
    inline float EquipClipFraction(float UnitProgress)
    {
        const float U = FMath::Clamp(UnitProgress, 0.f, 1.f);
        if (U <= 0.12f)
            return 0.06f * Smooth01(U / 0.12f);
        if (U <= 0.66f)
        {
            const float S = (U - 0.12f) / 0.54f;
            return 0.06f + 0.90f * (1.f - FMath::Pow(1.f - Smooth01(S), 1.35f));
        }
        return 0.96f + 0.04f * Smooth01((U - 0.66f) / 0.34f);
    }

    /** Additive camera-space rear-hip sweeping arc + oak-and-iron lock-in settle for general Shield Equip (bEquipping). */
    inline void SampleEquipAccent(float UnitProgress, FVector& OutOffset, FRotator& OutRot)
    {
        const float U = FMath::Clamp(UnitProgress, 0.f, 1.f);
        if (U >= 1.f - UE_SMALL_NUMBER)
        {
            OutOffset = FVector::ZeroVector;
            OutRot = FRotator::ZeroRotator;
            return;
        }
        if (U <= 0.64f)
        {
            const float S = U / 0.64f;
            const float K = 1.f - FMath::Pow(1.f - Smooth01(S), 1.35f);
            const float Bow = FMath::Sin(PI * S);
            OutOffset = FMath::Lerp(FVector(-11.0f, -7.5f, -5.5f), FVector(2.4f, 2.2f, 2.4f), K)
                + FVector(-1.0f * Bow, -3.8f * Bow, -1.5f * Bow);
            OutRot = FRotator(
                FMath::Lerp(-11.0f, 4.2f, K),
                FMath::Lerp(-20.0f, 5.2f, K),
                FMath::Lerp(-15.0f, 3.6f, K));
        }
        else
        {
            const float T = (U - 0.64f) / 0.36f;
            const float D = 1.f - Quintic01(T);
            const float Dip = FMath::Sin(PI * T) * (1.f - T);
            OutOffset = FVector(2.4f * D, 2.2f * D, 2.4f * D - 0.5f * Dip);
            OutRot = FRotator(4.2f * D - 0.8f * Dip, 5.2f * D, 3.6f * D - 0.4f * Dip);
        }
    }

    /** Subtle sympathetic right-hand pistol counter-balance during Lower whip-back and snap-in settle during Raise.
     *  Guaranteed exact 0 at endpoints so native reload clip start and final Idle/ADS sightline never drift. */
    inline void SamplePistolReloadAccent(EOffhandReloadPhase Phase, float Progress, bool bReturnFromReload,
        float ReturnWeight, FVector& OutOffset, FRotator& OutRot)
    {
        OutOffset = FVector::ZeroVector;
        OutRot = FRotator::ZeroRotator;
        const float P = FMath::Clamp(Progress, 0.f, 1.f);
        if (Phase == EOffhandReloadPhase::Lower)
        {
            const float Skew = FMath::Pow(P, 0.78f);
            const float Env = FMath::Sin(PI * Smooth01(Skew));
            OutOffset = FVector(-1.2f, -1.8f, 1.5f) * Env;
            OutRot = FRotator(2.2f * Env, -1.4f * Env, -4.8f * Env);
        }
        else if (Phase == EOffhandReloadPhase::Raise)
        {
            const float Lift = bReturnFromReload
                ? FMath::Clamp((P - FOffhandReloadHandoff::BodyReturnTransferFraction) / (1.f - FOffhandReloadHandoff::BodyReturnTransferFraction), 0.f, 1.f)
                : P;
            if (Lift > 0.54f && Lift < 1.f)
            {
                const float S = (Lift - 0.54f) / 0.46f;
                const float Env = FMath::Sin(PI * S) * FMath::Exp(-1.8f * S) * FMath::Clamp(ReturnWeight, 0.f, 1.f);
                OutOffset = FVector(-0.6f, 0.9f, -0.9f) * Env;
                OutRot = FRotator(-1.4f * Env, 0.8f * Env, 1.8f * Env);
            }
        }
    }

    /** Subtle grounded 1P torso-weight camera impulse for reload whip-back & re-equip lock-in (scaled by CameraMotionScale=0.45). */
    inline void SampleReloadHandoffCamera(EOffhandReloadPhase Phase, float Progress, bool bReturnFromReload,
        float ReturnWeight, FVector& OutLoc, FRotator& OutRot)
    {
        OutLoc = FVector::ZeroVector;
        OutRot = FRotator::ZeroRotator;
        const float P = FMath::Clamp(Progress, 0.f, 1.f);
        if (Phase == EOffhandReloadPhase::Lower)
        {
            if (P > 0.10f && P < 0.72f)
            {
                const float S = (P - 0.10f) / 0.62f;
                const float Env = FMath::Sin(PI * FMath::Pow(S, 0.75f)) * FMath::Exp(-1.4f * S);
                OutLoc = FVector(-1.1f, -0.65f, -0.45f) * Env;
                OutRot = FRotator(-1.25f * Env, -1.55f * Env, -1.75f * Env);
            }
        }
        else if (Phase == EOffhandReloadPhase::Raise)
        {
            const float Lift = bReturnFromReload
                ? FMath::Clamp((P - FOffhandReloadHandoff::BodyReturnTransferFraction) / (1.f - FOffhandReloadHandoff::BodyReturnTransferFraction), 0.f, 1.f)
                : P;
            if (Lift > 0.52f && Lift < 1.f)
            {
                const float S = (Lift - 0.52f) / 0.48f;
                const float Env = FMath::Sin(PI * S) * FMath::Exp(-1.8f * S) * FMath::Clamp(ReturnWeight, 0.f, 1.f);
                OutLoc = FVector(0.75f, 0.45f, -0.55f) * Env;
                OutRot = FRotator(-1.15f * Env, 0.95f * Env, 1.35f * Env);
            }
        }
    }

    /** Subtle grounded 1P camera settle nod for general Shield Equip (bEquipping). */
    inline void SampleEquipCamera(float UnitProgress, FVector& OutLoc, FRotator& OutRot)
    {
        OutLoc = FVector::ZeroVector;
        OutRot = FRotator::ZeroRotator;
        const float U = FMath::Clamp(UnitProgress, 0.f, 1.f);
        if (U > 0.54f && U < 1.f)
        {
            const float S = (U - 0.54f) / 0.46f;
            const float Env = FMath::Sin(PI * S) * FMath::Exp(-1.8f * S);
            OutLoc = FVector(0.65f, 0.40f, -0.50f) * Env;
            OutRot = FRotator(-1.05f * Env, 0.85f * Env, 1.20f * Env);
        }
    }
}
