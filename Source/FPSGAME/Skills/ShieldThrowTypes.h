#pragma once
#include "CoreMinimal.h"

/**
 * Avenger's Shield / 复仇飞盾 (shieldThrow) Lv 1-20 tuning loaded from Content/ColdSteelData/skills.json: shieldThrow.
 * Constant-speed spinning boomerang shield throw:
 *   - Initial 2 targets (Lv 1-5) -> 3 (Lv 6-10) -> 4 (Lv 11-15) -> 5 targets at max level (Lv 16-20).
 *   - If the first straight outbound leg hits a non-target hard surface, automatically searches within WallBankSearchRadiusCM
 *     and homes onto the nearest exposed enemy without consuming a target hit slot.
 *   - Constant FlightSpeedCMPerSec governs outbound, ricochet, and boomerang return duration naturally.
 */
struct FShieldThrowTuning
{
    float DamageBase = 50.f, DamageMax = 155.f;
    float StrengthFactorBase = 1.4f, StrengthFactorMax = 2.5f;
    float ShieldDefenseFactorBase = 1.4f, ShieldDefenseFactorMax = 2.6f;
    int32 MaxTargetsBase = 2, MaxTargetsMax = 5;
    float FlightSpeedCMPerSec = 2200.f;
    float RangeBaseCM = 1800.f, RangeMaxCM = 2400.f;
    float RicochetRadiusBaseCM = 900.f, RicochetRadiusMaxCM = 1200.f;
    float WallBankSearchRadiusCM = 750.f;
    float StunBaseSeconds = 0.60f, StunMaxSeconds = 1.00f;
    float KnockbackBaseCM = 110.f, KnockbackMaxCM = 160.f;
    float ToughnessBase = 240.f, ToughnessMax = 420.f;
    float CooldownBase = 13.f, CooldownMin = 8.f;
    float StaminaBase = 28.f, StaminaMax = 42.f;
    int32 MultiKillExperience = 18;
};

/** Evaluated Shield Throw cast snapshot at a given skill level & player/shield/spec stats. */
struct FShieldThrowCast
{
    float Damage = 50.f;
    int32 MaxTargets = 2;
    float FlightSpeedCMPerSec = 2200.f;
    float RangeCM = 1800.f;
    float RicochetRadiusCM = 900.f;
    float WallBankSearchRadiusCM = 750.f;
    float StunSeconds = 0.60f;
    float KnockbackCM = 110.f;
    float ToughnessDamage = 240.f;
    float CooldownSeconds = 13.f;
    float StaminaCost = 28.f;
    float ShieldMasteryBonus = 0.f;
    float ShieldPhysicalDefense = 0.f;

    // Shield gunsmith modification bleed hook (e.g. serrated_bladed_rim)
    float ModBleedChance = 0.f;
    int32 ModBleedStacks = 0;
    float ModBleedDurationSeconds = 5.f;

    // Row 1 Col 1: 递进震裂 (escalatingImpact)
    float BounceDamageBonusPerHit = 0.f;
    int32 BounceMaxStacks = 4;
    int32 ArmorCorrosionStacks = 0;
    int32 CritVulnerabilityStacks = 0;

    // Row 1 Col 2 Core A: 裁决震环 (judgmentVortexCore)
    bool bJudgmentVortexCore = false;
    float VortexRadiusCM = 0.f;
    float VortexDamageRatio = 0.f;
    float VortexToughness = 0.f;
    float VortexStunSeconds = 0.f;
    int32 VortexWeaknessStacks = 0;
    float BankVortexRadiusCM = 0.f;
    float BankVortexDamageRatio = 0.f;
    float BankVortexToughness = 0.f;
    float BrokenExecuteBonus = 0.f;

    // Row 2 Col 0: 归盾铁护 (returningAegis)
    float InFlightDamageReduction = 0.f;
    float AegisDefenseMultiplier = 0.f;
    float AegisMaxHpCapRatio = 0.f;
    float AegisSeconds = 0.f;

    // Row 2 Col 1: 单手协战 (oneHandSynergy)
    float SynergyActionSpeedBonus = 0.f;
    float SynergyRightHandDamageBonus = 0.f;
    float SynergyPostCatchSeconds = 0.f;
    float CatchStaminaRestore = 0.f;
    float CatchPistolReloadRatio = 0.f;

    // Row 3 Col 1: 回旋涌流 (cycloneReflux)
    float RefluxCooldownRefund = 0.f;
    float RefluxOtherShieldCdRefund = 0.f;
    float RefluxStaminaRefund = 0.f;
    int32 RefluxMaxTriggers = 0;
    int32 SwiftMinHits = 0;
    float SwiftSeconds = 0.f;
    float SwiftMoveSpeedBonus = 0.f;

    // Row 3 Col 2 Core B: 多重弹射 (boomerangDuelistCore)
    bool bBoomerangDuelistCore = false;
    float ReturnSweepDamageRatio = 0.f;
    float ReturnSweepToughness = 0.f;
    float ReturnSweepStunSeconds = 0.f;
    float LonePingPongDistanceCM = 0.f;     // Hard-surface rebound search radius for lone-target bounces
    float LonePingPongDamageRatio = 0.f;    // 1st repeat-hit damage ratio on an already-hit target (default 55%)
    float RepeatHitDamageRatio2 = 0.f;      // 2nd repeat-hit damage ratio on the same target (default 40%)
    float RepeatHitDamageRatioFloor = 0.f;  // 3rd+ repeat-hit floor damage ratio on the same target (default 30%)
    float LonePingPongToughness = 0.f;      // 1st repeat-hit toughness on an already-hit target (default 120)
    float RepeatHitToughness2 = 0.f;        // 2nd repeat-hit toughness on the same target (default 90)
    float RepeatHitToughnessFloor = 0.f;    // 3rd+ repeat-hit floor toughness on the same target (default 70)
    float RepeatHitStunSeconds = 0.4f;      // Repeat-hit stun duration on already-hit targets
    int32 CatchMinHitsForTempo = 0;
    float CatchCdPercentRefund = 0.f;
    float FreeShieldSkillSeconds = 0.f;
};

namespace ShieldThrow
{
    inline const FName MasterySkillId(TEXT("shieldMastery"));
    inline const FName SkillId(TEXT("shieldThrow"));

    // Distinct AttackMeta for Shield Throw (0x1A = ShieldSlam, 0x1B = ShieldCharge, 0x1C = ShieldThrow).
    inline constexpr uint8 AttackMeta = 0x1C;

    // Authored 1P V6 timeline @ 120 fps (Throw = 80f = 0.6667s, ThrowCatch = 68f = 0.5667s):
    //   Throw: 0.000-0.200s wide +88d behind-shoulder backswing -> 0.200-0.300s 100d circular sling release
    //          -> 0.300-0.3667s cross-body open-palm follow -> 0.3667-0.500s arrest hold -> 0.500-0.6667s catch-ready wait.
    //   Catch: 0.000-0.1333s open-palm reach intercept -> 0.1333s zero-seam slam + fist clamp -> 0.1333-0.1667s impact bite
    //          -> 0.1667-0.300s -19cm deep recoil absorb -> 0.300-0.3833s oak-and-iron rebound -> 0.3833-0.5667s Idle lock-in.
    inline constexpr float ThrowLengthSeconds = 80.f / 120.f;
    inline constexpr float ThrowBackswingSeconds = 24.f / 120.f;
    inline constexpr float ThrowReleaseSeconds = 36.f / 120.f;
    inline constexpr float ThrowFollowSeconds = 44.f / 120.f;
    inline constexpr float ThrowHoldEndSeconds = 60.f / 120.f;

    inline constexpr float CatchLengthSeconds = 68.f / 120.f;
    inline constexpr float CatchContactSeconds = 16.f / 120.f;
    inline constexpr float CatchBiteSeconds = 20.f / 120.f;
    inline constexpr float CatchAbsorbSeconds = 36.f / 120.f;
    inline constexpr float CatchReboundSeconds = 46.f / 120.f;

    // Projectile geometry & return safety envelope
    inline constexpr float ProjectileSweepRadiusCM = 26.f;
    inline constexpr float ProjectileSpinDegPerSec = -1260.f; // 3.5 rev/s clockwise (left-hand forehand torque)
    inline constexpr float ProjectileCruisePitchDeg = 14.f;   // readable spinning wood planks & rivets
    inline constexpr float RicochetLegMaxSeconds = 1.25f;     // abort stale bounce leg if target teleports/outruns
    inline constexpr float ReturnMaxConstantSeconds = 4.0f;   // engage catch-up boost if player teleports/outruns return
    inline constexpr float ReturnTeleportBoostDistCM = 8000.f;// 80 m: instant return speed-up after portals/teleports
    inline constexpr float MaxFlightSeconds = 11.0f;          // hard outer failsafe (covers Lv 20 6-hit multi-ricochet + rebounds)

    /** Milestone target bounce scaling: Lv 1-5 => 2, Lv 6-10 => 3, Lv 11-15 => 4, Lv 16-20 => 5. */
    inline int32 MaxTargetsForLevel(const FShieldThrowTuning& T, int32 Level, int32 MaxLevel = 20)
    {
        const int32 Clamped = FMath::Clamp(Level, 1, FMath::Max(1, MaxLevel));
        const int32 Span = FMath::Max(0, T.MaxTargetsMax - T.MaxTargetsBase);
        if (Span <= 0) return FMath::Max(1, T.MaxTargetsBase);
        const int32 StepLevels = FMath::Max(1, MaxLevel / (Span + 1)); // 20 / 4 = 5 levels per +1 target
        return FMath::Clamp(T.MaxTargetsBase + (Clamped - 1) / StepLevels, T.MaxTargetsBase, T.MaxTargetsMax);
    }

    inline FShieldThrowCast EvaluateBase(const FShieldThrowTuning& T, int32 Level, int32 MaxLevel = 20)
    {
        const float Alpha = float(FMath::Clamp(Level, 1, MaxLevel) - 1) / FMath::Max(1, MaxLevel - 1);
        FShieldThrowCast Out;
        Out.Damage = FMath::Lerp(T.DamageBase, T.DamageMax, Alpha);
        Out.MaxTargets = MaxTargetsForLevel(T, Level, MaxLevel);
        Out.FlightSpeedCMPerSec = FMath::Clamp(T.FlightSpeedCMPerSec, 800.f, 5000.f);
        Out.RangeCM = FMath::Lerp(T.RangeBaseCM, T.RangeMaxCM, Alpha);
        Out.RicochetRadiusCM = FMath::Lerp(T.RicochetRadiusBaseCM, T.RicochetRadiusMaxCM, Alpha);
        Out.WallBankSearchRadiusCM = T.WallBankSearchRadiusCM;
        Out.StunSeconds = FMath::Lerp(T.StunBaseSeconds, T.StunMaxSeconds, Alpha);
        Out.KnockbackCM = FMath::Lerp(T.KnockbackBaseCM, T.KnockbackMaxCM, Alpha);
        Out.ToughnessDamage = FMath::Lerp(T.ToughnessBase, T.ToughnessMax, Alpha);
        Out.CooldownSeconds = FMath::Lerp(T.CooldownBase, T.CooldownMin, Alpha);
        Out.StaminaCost = FMath::Lerp(T.StaminaBase, T.StaminaMax, Alpha);
        return Out;
    }

    /** Whole-rig 1P viewmodel torque & forward lunge during Throw (camera space cm). */
    inline FVector ThrowBodyLungeOffset(float ActionAge)
    {
        if (ActionAge <= 0.f || ActionAge >= ThrowLengthSeconds) return FVector::ZeroVector;
        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };
        if (ActionAge <= ThrowBackswingSeconds)
        {
            const float U = Smooth(ActionAge / ThrowBackswingSeconds);
            return FVector(-2.2f * U, -1.8f * U, -0.8f * U);
        }
        if (ActionAge <= ThrowReleaseSeconds)
        {
            const float K = FMath::Pow(FMath::Clamp((ActionAge - ThrowBackswingSeconds) / (ThrowReleaseSeconds - ThrowBackswingSeconds), 0.f, 1.f), 1.35f);
            return FMath::Lerp(FVector(-2.2f, -1.8f, -0.8f), FVector(4.6f, 1.8f, 0.5f), K);
        }
        if (ActionAge <= ThrowFollowSeconds)
        {
            const float U = FMath::Clamp((ActionAge - ThrowReleaseSeconds) / (ThrowFollowSeconds - ThrowReleaseSeconds), 0.f, 1.f);
            const float V = 1.f - FMath::Pow(1.f - U, 2.2f);
            return FMath::Lerp(FVector(4.6f, 1.8f, 0.5f), FVector(5.2f, 2.2f, 0.2f), V);
        }
        if (ActionAge <= ThrowHoldEndSeconds)
        {
            const float U = Smooth((ActionAge - ThrowFollowSeconds) / (ThrowHoldEndSeconds - ThrowFollowSeconds));
            return FMath::Lerp(FVector(5.2f, 2.2f, 0.2f), FVector(3.4f, 1.2f, 0.f), U);
        }
        const float R = 1.f - Quintic((ActionAge - ThrowHoldEndSeconds) / (ThrowLengthSeconds - ThrowHoldEndSeconds));
        return FVector(3.4f * R, 1.2f * R, 0.f);
    }

    /** Whole-rig 1P viewmodel catch reach-in & weighty recoil absorb during ThrowCatch (camera space cm). */
    inline FVector CatchBodyLungeOffset(float CatchAge)
    {
        if (CatchAge <= 0.f || CatchAge >= CatchLengthSeconds) return FVector::ZeroVector;
        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };
        if (CatchAge <= CatchContactSeconds)
        {
            const float U = Smooth(CatchAge / CatchContactSeconds);
            return FVector(2.4f * U, -0.8f * U, 0.4f * U);
        }
        if (CatchAge <= CatchAbsorbSeconds)
        {
            const float U = FMath::Clamp((CatchAge - CatchContactSeconds) / (CatchAbsorbSeconds - CatchContactSeconds), 0.f, 1.f);
            const float V = 1.f - FMath::Pow(1.f - U, 2.2f);
            return FMath::Lerp(FVector(2.4f, -0.8f, 0.4f), FVector(-4.8f, -2.0f, -2.2f), V);
        }
        if (CatchAge <= CatchReboundSeconds)
        {
            const float U = Smooth((CatchAge - CatchAbsorbSeconds) / (CatchReboundSeconds - CatchAbsorbSeconds));
            return FMath::Lerp(FVector(-4.8f, -2.0f, -2.2f), FVector(-1.4f, -0.6f, -0.7f), U);
        }
        const float R = 1.f - Quintic((CatchAge - CatchReboundSeconds) / (CatchLengthSeconds - CatchReboundSeconds));
        return FVector(-1.4f * R, -0.6f * R, -0.7f * R);
    }

    /** Per-phase Throw camera displacement, torso torque sway, FOV kick & release snap tremor (CameraMotionScale = 0.45). */
    inline void SampleThrowCamera(float ActionAge, FVector& OutLoc, FRotator& OutRot, float& OutFOV)
    {
        OutLoc = FVector::ZeroVector;
        OutRot = FRotator::ZeroRotator;
        OutFOV = 0.f;
        if (ActionAge <= 0.f || ActionAge >= ThrowLengthSeconds) return;

        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };

        if (ActionAge <= ThrowBackswingSeconds)
        {
            const float U = Smooth(ActionAge / ThrowBackswingSeconds);
            OutLoc = FVector(-4.4f * U, -3.6f * U, -1.8f * U);
            OutRot = FRotator(2.0f * U, -6.2f * U, -5.0f * U);
            OutFOV = -3.0f * U;
            if (ActionAge >= 0.130f)
            {
                const float TU = (ActionAge - 0.130f) / (ThrowBackswingSeconds - 0.130f);
                const float Env = FMath::Sin(PI * TU) * TU;
                OutLoc += FVector(-0.40f * FMath::Sin(148.f * ActionAge), 0.45f * FMath::Cos(164.f * ActionAge), -0.35f * FMath::Sin(182.f * ActionAge)) * Env;
                OutRot += FRotator(0.55f * FMath::Sin(156.f * ActionAge), -0.60f * FMath::Cos(142.f * ActionAge), 0.70f * FMath::Sin(172.f * ActionAge)) * Env;
            }
        }
        else if (ActionAge <= ThrowReleaseSeconds)
        {
            const float U = FMath::Clamp((ActionAge - ThrowBackswingSeconds) / (ThrowReleaseSeconds - ThrowBackswingSeconds), 0.f, 1.f);
            const float K = FMath::Pow(U, 1.32f);
            OutLoc = FMath::Lerp(FVector(-4.4f, -3.6f, -1.8f), FVector(8.6f, 3.8f, 1.4f), K);
            OutRot = FRotator(FMath::Lerp(2.0f, -2.0f, K), FMath::Lerp(-6.2f, 7.0f, K), FMath::Lerp(-5.0f, 6.2f, K));
            OutFOV = FMath::Lerp(-3.0f, 5.8f, K);
        }
        else if (ActionAge <= ThrowHoldEndSeconds)
        {
            const float U = Smooth((ActionAge - ThrowReleaseSeconds) / (ThrowHoldEndSeconds - ThrowReleaseSeconds));
            OutLoc = FMath::Lerp(FVector(8.6f, 3.8f, 1.4f), FVector(3.0f, 1.2f, 0.2f), U);
            OutRot = FRotator(FMath::Lerp(-2.0f, -0.5f, U), FMath::Lerp(7.0f, 2.2f, U), FMath::Lerp(6.2f, 1.8f, U));
            OutFOV = FMath::Lerp(5.8f, 1.5f, U);
        }
        else
        {
            const float R = 1.f - Quintic((ActionAge - ThrowHoldEndSeconds) / (ThrowLengthSeconds - ThrowHoldEndSeconds));
            OutLoc = FVector(3.0f * R, 1.2f * R, 0.2f * R);
            OutRot = FRotator(-0.5f * R, 2.2f * R, 1.8f * R);
            OutFOV = 1.5f * R;
        }

        const float RelAge = ActionAge - ThrowReleaseSeconds;
        if (RelAge >= 0.f && RelAge < 0.125f)
        {
            const float Env = FMath::SmoothStep(0.f, 0.008f, RelAge) * (1.f - FMath::SmoothStep(0.024f, 0.125f, RelAge));
            const float Decay = FMath::Exp(-19.f * RelAge);
            const float Vib1 = (FMath::Sin(150.f * RelAge) + 0.45f * FMath::Cos(224.f * RelAge)) * Decay;
            const float Vib2 = (FMath::Cos(164.f * RelAge) - 0.42f * FMath::Sin(238.f * RelAge)) * Decay;
            OutLoc += FVector(-3.0f, 2.0f, -1.3f) * Env + FVector(-0.85f * Vib1, 0.90f * Vib2, -0.75f * Vib1);
            OutRot += FRotator(-3.6f, 2.8f, 3.6f) * Env + FRotator(1.25f * Vib2, -1.10f * Vib1, 1.45f * Vib2);
            OutFOV += 2.2f * Env;
        }
    }

    /** Crisp remote impact confirmation pulse (and heavy Core A Judgment Vortex concussion kick when Strength > 1.25). */
    inline void AddRemoteHitCamera(float HitAge, float Strength, FVector& InOutLoc, FRotator& InOutRot, float& InOutFOV)
    {
        const float S = FMath::Clamp(Strength, 0.4f, 2.0f);
        const bool bVortexKick = S > 1.25f;
        const float Dur = bVortexKick ? 0.185f : 0.110f;
        if (HitAge < 0.f || HitAge >= Dur || Strength <= 0.f) return;
        const float PeakEnd = bVortexKick ? 0.036f : 0.022f;
        const float DecayRate = bVortexKick ? 14.f : 22.f;
        const float Env = FMath::SmoothStep(0.f, 0.006f, HitAge) * (1.f - FMath::SmoothStep(PeakEnd, Dur, HitAge)) * S;
        const float Vib = (FMath::Sin((bVortexKick ? 142.f : 178.f) * HitAge) + 0.48f * FMath::Cos((bVortexKick ? 218.f : 256.f) * HitAge)) * FMath::Exp(-DecayRate * HitAge) * S;
        InOutLoc += FVector(-2.6f, 0.f, -1.35f) * Env + FVector(-0.65f * Vib, 0.72f * Vib, -0.60f * Vib);
        InOutRot += FRotator(-2.8f, 1.15f, 1.85f) * Env + FRotator(1.10f * Vib, -0.92f * Vib, 1.32f * Vib);
        InOutFOV += (bVortexKick ? -2.4f : -1.8f) * Env;
    }

    /** Per-phase Catch reach, heavy ShieldSlam-grade 3-axis 138/212 Hz catch slam trauma shake & deep recoil sway. */
    inline void SampleCatchCamera(float CatchAge, FVector& OutLoc, FRotator& OutRot, float& OutFOV)
    {
        OutLoc = FVector::ZeroVector;
        OutRot = FRotator::ZeroRotator;
        OutFOV = 0.f;
        if (CatchAge <= 0.f || CatchAge >= CatchLengthSeconds) return;

        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };

        if (CatchAge <= CatchContactSeconds)
        {
            const float U = Smooth(CatchAge / CatchContactSeconds);
            OutLoc = FVector(3.4f * U, -1.6f * U, 0.6f * U);
            OutRot = FRotator(1.0f * U, -2.2f * U, -2.0f * U);
            OutFOV = -1.6f * U;
        }
        else if (CatchAge <= CatchAbsorbSeconds)
        {
            const float U = FMath::Clamp((CatchAge - CatchContactSeconds) / (CatchAbsorbSeconds - CatchContactSeconds), 0.f, 1.f);
            const float V = 1.f - FMath::Pow(1.f - U, 2.1f);
            OutLoc = FMath::Lerp(FVector(3.4f, -1.6f, 0.6f), FVector(-6.2f, -3.2f, -3.0f), V);
            OutRot = FRotator(FMath::Lerp(1.0f, -3.8f, V), FMath::Lerp(-2.2f, -4.0f, V), FMath::Lerp(-2.0f, -4.4f, V));
            OutFOV = FMath::Lerp(-1.6f, -0.8f, V);
        }
        else if (CatchAge <= CatchReboundSeconds)
        {
            const float U = Smooth((CatchAge - CatchAbsorbSeconds) / (CatchReboundSeconds - CatchAbsorbSeconds));
            OutLoc = FMath::Lerp(FVector(-6.2f, -3.2f, -3.0f), FVector(-1.8f, -1.0f, -0.9f), U);
            OutRot = FRotator(FMath::Lerp(-3.8f, -0.9f, U), FMath::Lerp(-4.0f, -1.1f, U), FMath::Lerp(-4.4f, -1.2f, U));
            OutFOV = -0.8f * (1.f - U);
        }
        else
        {
            const float R = 1.f - Quintic((CatchAge - CatchReboundSeconds) / (CatchLengthSeconds - CatchReboundSeconds));
            OutLoc = FVector(-1.8f * R, -1.0f * R, -0.9f * R);
            OutRot = FRotator(-0.9f * R, -1.1f * R, -1.2f * R);
        }

        const float ImpAge = CatchAge - CatchContactSeconds;
        if (ImpAge >= 0.f && ImpAge < 0.240f)
        {
            const float Onset = 1.f - FMath::Exp(-ImpAge / 0.0040f);
            const float Fade = 1.f - FMath::SmoothStep(0.115f, 0.240f, ImpAge);
            const float Punch = Onset * FMath::Exp(-ImpAge / 0.056f) * Fade;
            const float ShakeEnv = Onset * FMath::Exp(-9.2f * ImpAge) * (1.f - FMath::SmoothStep(0.085f, 0.195f, ImpAge));
            const float VibX = (FMath::Sin(138.f * ImpAge) + 0.52f * FMath::Cos(212.f * ImpAge)) * ShakeEnv;
            const float VibY = (FMath::Cos(152.f * ImpAge) - 0.48f * FMath::Sin(226.f * ImpAge)) * ShakeEnv;
            const float VibZ = (FMath::Sin(166.f * ImpAge + 0.85f) + 0.46f * FMath::Cos(242.f * ImpAge)) * ShakeEnv;
            OutLoc += FVector(-12.5f, -4.8f, -3.6f) * Punch + FVector(-1.85f * VibX, 2.05f * VibY, -1.70f * VibZ);
            OutRot += FRotator(-8.4f, -5.2f, -7.8f) * Punch + FRotator(2.75f * VibZ, -2.35f * VibY, 3.20f * VibX);
            OutFOV += -4.2f * Punch;
        }
    }
}
