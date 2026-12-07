#pragma once
#include "CoreMinimal.h"

/**
 * Shield Slam (盾牌猛击) Lv 1-20 tuning loaded from Content/ColdSteelData/skills.json: shieldSlam.
 * Frontal 120-deg fan AOE outward left-arm shield sweep with strong knockback (2.4m -> 3.6m).
 */
struct FShieldSlamTuning
{
    float DamageBase = 45.f, DamageMax = 140.f;
    float StrengthFactorBase = 1.6f, StrengthFactorMax = 2.8f;
    float ShieldDefenseFactorBase = 1.2f, ShieldDefenseFactorMax = 2.4f;
    float KnockbackBaseCM = 240.f, KnockbackMaxCM = 360.f;
    float RangeBaseCM = 280.f, RangeMaxCM = 380.f;
    float FanHalfAngleDegrees = 60.f; // 120 deg full frontal fan
    float ToughnessBase = 320.f, ToughnessMax = 520.f;
    float CooldownBase = 12.f, CooldownMin = 7.f;
    float StaminaBase = 30.f, StaminaMax = 45.f;
    int32 MultiKillExperience = 18;
};

/** Evaluated Shield Slam cast snapshot at a given skill level, player/shield stats & invested specializations. */
struct FShieldSlamCast
{
    float Damage = 45.f;
    float KnockbackCM = 240.f;
    float RangeCM = 280.f;
    float FanHalfAngleDegrees = 60.f;
    float ToughnessDamage = 320.f;
    float CooldownSeconds = 12.f;
    float StaminaCost = 30.f;
    float ShieldMasteryBonus = 0.f;
    float ShieldPhysicalDefense = 0.f;

    // Blacksmith shield gunsmith modifiers (e.g. non-throw shield skill damage mult, optional slam bleed)
    float ModDamageMultiplier = 1.f;
    float ModBleedChance = 0.f;
    int32 ModBleedStacks = 0;
    float ModBleedDurationSeconds = 5.f;

    // Path 1: 阔扫破阵 (wideSweep / boneCrusher / galeBlastCore)
    float StunSeconds = 0.f;
    int32 ArmorCorrosionStacks = 0;
    float WallSlamBonusRatio = 0.f;
    float WallSlamBonusStunSeconds = 0.f;

    // Path 2: 御守反制 (aegisSweep / parryRetaliation)
    float CastFrontalDamageReduction = 0.f;
    float AegisDefenseMultiplier = 0.f;
    float AegisMaxHpCapRatio = 0.f;
    float AegisSeconds = 0.f;
    float BlockCooldownRefund = 0.f;
    float ParryCooldownRefund = 0.f;
    float ParryCounterSeconds = 0.f;
    float ParryCounterDamageBonus = 0.f;
    float ParryCounterToughnessBonus = 0.f;

    // Path 3: 疾挥连转 (swiftSweep / sweepReflux)
    float RefluxStaminaRefund = 0.f;
    float RefluxCooldownRefund = 0.f;
    int32 RefluxMaxTriggers = 0;
    int32 SwiftMinHits = 0;
    float SwiftSeconds = 0.f;
    float SwiftMoveSpeedBonus = 0.f;

    // Core A: 气浪重锤 (exclusiveGroup: shieldSlamCore)
    bool bGaleBlastCore = false;
    float GaleWaveRangeCM = 0.f;
    float GaleWaveDamageRatio = 0.f;
    float GaleWaveToughness = 0.f;
    float GaleWaveKnockbackCM = 0.f;
    float BrokenExecuteBonus = 0.f;

    // Core B: 铁壁反杀 (exclusiveGroup: shieldSlamCore)
    bool bBastionCounterCore = false;
    float AftershockDelaySeconds = 0.f;
    float AftershockRadiusCM = 0.f;
    float AftershockDamageRatio = 0.f;
    float AftershockToughness = 0.f;
    int32 AftershockWeaknessStacks = 0;
    float BastionSeconds = 0.f;
    float BastionGuardStaminaReduction = 0.f;
    float BastionParryWindowBonus = 0.f;
    float ParryWaveRadiusCM = 0.f;
    float ParryWaveDamageRatio = 0.f;
    float ParryWaveToughness = 0.f;
    float ParryWaveKnockbackCM = 0.f;
};

namespace ShieldSlam
{
    inline const FName MasterySkillId(TEXT("shieldMastery"));
    inline const FName SkillId(TEXT("shieldSlam"));

    // Distinct AttackMeta for Shield Slam (0x10=heavy, 0x14=uppercut, 0x18/0x19=shadowStep, 0x20=whirlwind, 0x80=quick).
    inline constexpr uint8 AttackMeta = 0x1A;

    // Authored 1P & 3P timeline V2 (seconds, 120 fps = 66 frames = 0.54 s), calibrated to R12 ShieldBash tempo:
    //   0.000-0.072 s snappy cross-chest coil -> 0.072-0.146 s blistering 74 ms outward-left whip (AOE contact at 0.128 s)
    //   -> 0.146-0.162 s 16 ms brick-wall arrest -> 0.162-0.358 s 196 ms commanding outward hold (212 ms total)
    //   -> 0.358-0.540 s 182 ms crisp C1 return.
    inline constexpr float LengthSeconds = 0.54f;
    inline constexpr float WindupSeconds = 0.072f;
    inline constexpr float ContactSeconds = 0.128f;
    inline constexpr float ApexSeconds = 0.146f;
    inline constexpr float LockSeconds = 0.162f;
    inline constexpr float HoldEndSeconds = 0.358f;
    inline constexpr float HitStopEnemySeconds = 0.135f;
    inline constexpr float HitStopMaxSeconds = 0.165f;
    inline constexpr float HitStopWallSeconds = 0.095f;

    // Vertical AOE tolerance around player feet/eye so enemies on stairs & slopes are reliably blasted.
    inline constexpr float VerticalMinOffsetCM = -60.f;
    inline constexpr float VerticalMaxOffsetCM = 195.f;

    inline FShieldSlamCast EvaluateBase(const FShieldSlamTuning& T, int32 Level, int32 MaxLevel = 20)
    {
        const float Alpha = float(FMath::Clamp(Level, 1, MaxLevel) - 1) / FMath::Max(1, MaxLevel - 1);
        FShieldSlamCast Out;
        Out.Damage = FMath::Lerp(T.DamageBase, T.DamageMax, Alpha);
        Out.KnockbackCM = FMath::Lerp(T.KnockbackBaseCM, T.KnockbackMaxCM, Alpha);
        Out.RangeCM = FMath::Lerp(T.RangeBaseCM, T.RangeMaxCM, Alpha);
        Out.FanHalfAngleDegrees = T.FanHalfAngleDegrees;
        Out.ToughnessDamage = FMath::Lerp(T.ToughnessBase, T.ToughnessMax, Alpha);
        Out.CooldownSeconds = FMath::Lerp(T.CooldownBase, T.CooldownMin, Alpha);
        Out.StaminaCost = FMath::Lerp(T.StaminaBase, T.StaminaMax, Alpha);
        return Out;
    }

    /** Multi-target hit scaling: hitting a crowd escalates hitstop (135 -> 165 ms) & shock intensity (1.00 -> 1.36x). */
    inline float ImpactScaleFor(int32 HitCount)
    {
        if (HitCount <= 0) return 0.f;
        return 1.f + float(FMath::Clamp(HitCount - 1, 0, 3)) * 0.12f;
    }

    inline float HitStopFor(float ImpactStrength, int32 HitCount = 1)
    {
        if (ImpactStrength <= 0.f) return 0.f;
        if (ImpactStrength < 0.90f) return HitStopWallSeconds;
        return FMath::Clamp(HitStopEnemySeconds + float(FMath::Max(0, HitCount - 1)) * 0.010f,
            HitStopEnemySeconds, HitStopMaxSeconds);
    }

    /** Whole-rig body step-in + outward whip momentum during Shield Slam (camera space cm). */
    inline FVector BodyLungeOffset(float ActionAge)
    {
        if (ActionAge <= 0.f || ActionAge >= LengthSeconds) return FVector::ZeroVector;
        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };
        float X = 0.f, Y = 0.f;
        if (ActionAge <= WindupSeconds)
        {
            const float U = Smooth(ActionAge / WindupSeconds);
            X = FMath::Lerp(0.f, -1.8f, U);
            Y = FMath::Lerp(0.f, 2.6f, U); // snappy coil rightward
        }
        else if (ActionAge <= ApexSeconds)
        {
            const float U = FMath::Clamp((ActionAge - WindupSeconds) / (ApexSeconds - WindupSeconds), 0.f, 1.f);
            const float K = FMath::Pow(U, 1.65f);
            X = FMath::Lerp(-1.8f, 7.2f, K);
            Y = FMath::Lerp(2.6f, -4.0f, K); // explosive outward-left whip
        }
        else if (ActionAge <= LockSeconds)
        {
            const float U = FMath::Clamp((ActionAge - ApexSeconds) / (LockSeconds - ApexSeconds), 0.f, 1.f);
            const float S = 1.f - FMath::Pow(1.f - U, 2.6f);
            X = FMath::Lerp(7.2f, 7.8f, S);
            Y = FMath::Lerp(-4.0f, -4.4f, S);
        }
        else if (ActionAge <= HoldEndSeconds)
        {
            const float U = Smooth((ActionAge - LockSeconds) / (HoldEndSeconds - LockSeconds));
            X = FMath::Lerp(7.8f, 6.8f, U);
            Y = FMath::Lerp(-4.4f, -3.8f, U);
        }
        else
        {
            const float R = 1.f - Quintic((ActionAge - HoldEndSeconds) / (LengthSeconds - HoldEndSeconds));
            X = 6.8f * R;
            Y = -3.8f * R;
        }
        return FVector(X, Y, 0.f);
    }

    /** Heavy 1P viewmodel hitstop jam & 165/240 Hz crunch bite during 135-165 ms stop-frame + single damped settle (zero yo-yo). */
    inline FVector RecoilOffset(float ImpactAge, float ImpactStrength, float HitStopOverride = -1.f)
    {
        if (ImpactAge < 0.f || ImpactStrength <= 0.f) return FVector::ZeroVector;
        const float Strength = FMath::Clamp(ImpactStrength, 0.f, 1.40f);
        const float Stop = HitStopOverride > 0.f ? HitStopOverride : HitStopFor(Strength);
        if (ImpactAge < Stop)
        {
            const float Decay = FMath::Exp(-6.8f * ImpactAge);
            const float Vib = (FMath::Sin(165.f * ImpactAge) + 0.48f * FMath::Cos(240.f * ImpactAge)) * Decay * Strength;
            const float VibX = (FMath::Cos(176.f * ImpactAge) + 0.44f * FMath::Sin(254.f * ImpactAge)) * Decay * Strength;
            return FVector((-2.90f * Strength) + 1.55f * VibX, (1.80f * Strength) + 1.35f * Vib, -0.88f * Vib);
        }
        const float T = ImpactAge - Stop;
        if (T >= 0.22f) return FVector::ZeroVector;
        const float Settle = FMath::Lerp(2.90f, 4.10f, FMath::SmoothStep(0.f, 0.026f, T));
        const float Fade = 1.f - FMath::SmoothStep(0.060f, 0.22f, T);
        return FVector(-Settle * Fade * Strength, 1.75f * Fade * Strength, -0.85f * Fade * Strength);
    }

    inline FRotator RecoilRotation(float ImpactAge, float ImpactStrength, float HitStopOverride = -1.f)
    {
        if (ImpactAge < 0.f || ImpactStrength <= 0.f) return FRotator::ZeroRotator;
        const float Strength = FMath::Clamp(ImpactStrength, 0.f, 1.40f);
        const float Stop = HitStopOverride > 0.f ? HitStopOverride : HitStopFor(Strength);
        if (ImpactAge < Stop)
        {
            const float Decay = FMath::Exp(-7.2f * ImpactAge);
            const float Vib = (FMath::Sin(158.f * ImpactAge) + 0.48f * FMath::Cos(232.f * ImpactAge)) * Decay * Strength;
            return FRotator(-2.10f * Strength + 2.75f * Vib, 2.05f * Strength - 2.30f * Vib, -3.10f * Vib);
        }
        const float T = ImpactAge - Stop;
        if (T >= 0.22f) return FRotator::ZeroRotator;
        const float Rise = FMath::SmoothStep(0.f, 0.026f, T);
        const float Fade = 1.f - FMath::SmoothStep(0.060f, 0.22f, T);
        return FRotator(FMath::Lerp(-2.10f, 3.20f, Rise) * Fade * Strength, 2.75f * Rise * Fade * Strength, -3.65f * Rise * Fade * Strength);
    }

    /** Camera motion for outward Shield Slam sweep:
     *  - Snappy coil -> blistering counterclockwise fan whip -> commanding hold
     *  - Crisp inertial brick-wall brake on air sweep at apex (MissApexAge)
     *  - R12-normalized heavy directional slam + 3-axis 134-238 Hz bone-jarring trauma shake on hit (scales with crowd hits!). */
    inline void SampleCamera(float ActionAge, float ImpactAge, float ImpactStrength, float MissApexAge,
        FVector& OutLoc, FRotator& OutRot, float& OutFOV, float HitStopOverride = -1.f)
    {
        OutLoc = FVector::ZeroVector;
        OutRot = FRotator::ZeroRotator;
        OutFOV = 0.f;
        if (ActionAge <= 0.f || ActionAge >= LengthSeconds) return;

        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };

        // Calibrated for FPSGAMECharacterCamera CameraMotionScale = 0.45 (direct un-lerped bypass).
        if (ActionAge <= WindupSeconds)
        {
            const float U = Smooth(ActionAge / WindupSeconds);
            OutLoc = FVector(-2.2f * U, 3.0f * U, -1.1f * U);
            OutRot = FRotator(-1.4f * U, 4.8f * U, 3.6f * U);
            OutFOV = -1.8f * U;
        }
        else if (ActionAge <= ApexSeconds)
        {
            const float U = FMath::Clamp((ActionAge - WindupSeconds) / (ApexSeconds - WindupSeconds), 0.f, 1.f);
            const float K = FMath::Pow(U, 1.65f);
            OutLoc = FVector(FMath::Lerp(-2.2f, 8.8f, K), FMath::Lerp(3.0f, -6.2f, K), FMath::Lerp(-1.1f, 1.6f, K));
            OutRot = FRotator(FMath::Lerp(-1.4f, 2.8f, K), FMath::Lerp(4.8f, -9.8f, K), FMath::Lerp(3.6f, -7.4f, K));
            OutFOV = FMath::Lerp(-1.8f, 4.8f, K);
        }
        else if (ActionAge <= HoldEndSeconds)
        {
            const float U = Smooth((ActionAge - ApexSeconds) / (HoldEndSeconds - ApexSeconds));
            OutLoc = FVector(FMath::Lerp(8.8f, 7.2f, U), FMath::Lerp(-6.2f, -5.0f, U), FMath::Lerp(1.6f, 1.0f, U));
            OutRot = FRotator(FMath::Lerp(2.8f, 2.1f, U), FMath::Lerp(-9.8f, -8.0f, U), FMath::Lerp(-7.4f, -5.8f, U));
            OutFOV = FMath::Lerp(4.8f, 3.2f, U);
        }
        else
        {
            const float R = 1.f - Quintic((ActionAge - HoldEndSeconds) / (LengthSeconds - HoldEndSeconds));
            OutLoc = FVector(7.2f * R, -5.0f * R, 1.0f * R);
            OutRot = FRotator(2.1f * R, -8.0f * R, -5.8f * R);
            OutFOV = 3.2f * R;
        }

        // Crisp 1-way inertial brick-wall snap on air sweep when the heavy buckler arrests at outer-left apex.
        if (MissApexAge >= 0.f && MissApexAge < 0.120f && ImpactStrength <= 0.f)
        {
            const float E = FMath::SmoothStep(0.f, 0.008f, MissApexAge) * (1.f - FMath::SmoothStep(0.024f, 0.120f, MissApexAge));
            const float Vib = FMath::Sin(142.f * MissApexAge) * FMath::Exp(-22.f * MissApexAge);
            OutLoc += FVector(-3.4f, -2.2f, -1.1f) * E + FVector(-0.55f, 0.65f, -0.45f) * Vib;
            OutRot += FRotator(-4.2f, -2.8f, -3.4f) * E + FRotator(0.85f, -0.75f, 1.05f) * Vib;
            OutFOV += 1.6f * E;
        }

        // Heavy R12-normalized 1-way directional fan slam + intense 3-axis bone-jarring trauma shake across hitstop & release.
        if (ImpactAge >= 0.f && ImpactStrength > 0.f && ImpactAge < 0.34f)
        {
            const float S = FMath::Clamp(ImpactStrength, 0.f, 1.40f);
            const float Stop = HitStopOverride > 0.f ? HitStopOverride : HitStopFor(S);
            const float Onset = 1.f - FMath::Exp(-ImpactAge / 0.0038f);
            const float Fade = 1.f - FMath::SmoothStep(0.185f, 0.34f, ImpactAge);
            const float Punch = Onset * FMath::Exp(-ImpactAge / 0.062f) * Fade * S;
            const float ShakeSpan = Stop + 0.085f;
            float VibX = 0.f, VibY = 0.f, VibZ = 0.f;
            if (ImpactAge < ShakeSpan)
            {
                const float ShakeEnv = Onset * FMath::Exp(-7.8f * ImpactAge)
                    * (1.f - FMath::SmoothStep(Stop * 0.72f, ShakeSpan, ImpactAge)) * S;
                VibX = (FMath::Sin(134.f * ImpactAge) + 0.55f * FMath::Cos(202.f * ImpactAge)) * ShakeEnv;
                VibY = (FMath::Cos(148.f * ImpactAge) - 0.52f * FMath::Sin(218.f * ImpactAge)) * ShakeEnv;
                VibZ = (FMath::Sin(162.f * ImpactAge + 0.85f) + 0.48f * FMath::Cos(238.f * ImpactAge)) * ShakeEnv;
            }
            OutLoc += FVector(-15.5f, -4.6f, -2.4f) * Punch + FVector(-2.05f * VibX, 2.25f * VibY, -1.85f * VibZ);
            OutRot += FRotator(-13.2f, -5.8f, -7.8f) * Punch + FRotator(2.95f * VibZ, -2.55f * VibY, 3.45f * VibX);
            OutFOV += 3.8f * Punch;
        }
    }
}
