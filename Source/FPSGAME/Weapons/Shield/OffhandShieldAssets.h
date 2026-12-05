#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimSequenceBase.h"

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
}
