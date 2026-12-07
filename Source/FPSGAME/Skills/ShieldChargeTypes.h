#pragma once
#include "CoreMinimal.h"

/**
 * Shield Charge (盾牌冲撞) Lv 1-20 tuning loaded from Content/ColdSteelData/skills.json: shieldCharge.
 * High-momentum braced buckler bull-rush: plows through normal/elite enemies (stunning & knocking them back once each),
 * mitigates frontal incoming damage (35% -> 100% immunity at max level), and arrests cleanly with a seismic burst
 * on Boss/Lord foes or solid walls.
 */
struct FShieldChargeTuning
{
    float DamageBase = 55.f, DamageMax = 165.f;
    float StrengthFactorBase = 1.8f, StrengthFactorMax = 3.0f;
    float ShieldDefenseFactorBase = 1.6f, ShieldDefenseFactorMax = 3.0f;
    float ChargeDistanceBaseCM = 450.f, ChargeDistanceMaxCM = 1100.f;
    float HitWidthCM = 115.f;
    float DamageReductionBase = 0.35f, DamageReductionMax = 1.00f;
    float StunBaseSeconds = 1.4f, StunMaxSeconds = 2.2f;
    float KnockbackBaseCM = 200.f, KnockbackMaxCM = 320.f;
    float ToughnessBase = 260.f, ToughnessMax = 440.f;
    float CooldownBase = 14.f, CooldownMin = 8.5f;
    float StaminaBase = 32.f, StaminaMax = 48.f;
    int32 MultiKillExperience = 18;
};

/** Evaluated Shield Charge cast snapshot at a given skill level, player/shield stats & invested specializations. */
struct FShieldChargeCast
{
    float Damage = 55.f;
    float ChargeDistanceCM = 600.f;
    float HitWidthCM = 115.f;
    float FrontalDamageReduction = 0.35f;
    float GuardHalfAngleDegrees = 70.f; // 140-deg base frontal brace -> 120-deg half (240-deg) with Vanguard Combo core
    float StunSeconds = 1.4f;
    float KnockbackCM = 200.f;
    float ToughnessDamage = 260.f;
    float CooldownSeconds = 14.f;
    float StaminaCost = 32.f;
    float ShieldMasteryBonus = 0.f;

    // Path 1: 破阵重撞 (heavyImpact / armorShatter / earthshatterCore)
    float PhysicalVulnerabilityBonus = 0.f;
    float PhysicalVulnerabilitySeconds = 0.f;
    int32 CritVulnerabilityStacks = 0;
    float ArrestWallBonusDamageRatio = 0.f;
    float ArrestWallBonusStunSeconds = 0.f;

    // Path 2: 铁壁反震 (bulwarkMomentum / counterShock)
    float PostWardSeconds = 0.f;
    float PostWardDamageReduction = 0.f;
    float CounterShockDamageBonusPerStack = 0.f;
    int32 CounterShockMaxStacks = 0;
    float CounterShockRadiusCM = 0.f;
    int32 CounterShockWeaknessStacks = 0;
    float CounterShockStaminaRefund = 0.f;

    // Path 3: 迅袭连战 (galeRush / breakthroughReflux)
    float RefluxCooldownRefund = 0.f;
    float RefluxStaminaRefund = 0.f;
    int32 RefluxMaxTriggers = 0;

    // Core A: 撼地终结 (exclusiveGroup: shieldChargeCore)
    bool bEarthshatterCore = false;
    float EarthshatterRadiusCM = 0.f;
    float EarthshatterDamageRatio = 0.f;
    float EarthshatterToughness = 0.f;
    float EarthshatterStunSeconds = 0.f;
    float EarthshatterKnockbackCM = 0.f;
    float EarthshatterArrestRadiusCM = 0.f;
    float EarthshatterArrestDamageRatio = 0.f;
    float EarthshatterArrestToughness = 0.f;
    float EarthshatterArrestStunSeconds = 0.f;
    float EarthshatterArrestKnockbackCM = 0.f;
    int32 EarthshatterMaxCarryTargets = 0;
    float EarthshatterCarryKnockdownSeconds = 0.f;
    float EarthshatterArrestCarryKnockdownSeconds = 0.f;
    float EarthshatterCarryArrestBonusPerTarget = 0.f;
    int32 EarthshatterCarryArrestBonusMaxStacks = 0;

    // Core B: 战阵连击 (exclusiveGroup: shieldChargeCore)
    bool bVanguardComboCore = false;
    bool bSlowImmuneDuringCharge = false;
    float MomentumSeconds = 0.f;
    float MomentumDamageBonus = 0.f;
    float MomentumToughnessBonus = 0.f;
    float MomentumAttackSpeedBonus = 0.f;
};

namespace ShieldCharge
{
    inline const FName MasterySkillId(TEXT("shieldMastery"));
    inline const FName SkillId(TEXT("shieldCharge"));

    // Distinct AttackMeta for Shield Charge (0x1A = ShieldSlam, 0x1B = ShieldCharge).
    inline constexpr uint8 AttackMeta = 0x1B;

    // Authored 1P & 3P timeline V4 (0.90 s / 109 frames @ 120 fps — Prepared Guard-Brace + Linear Acceleration Rush):
    //   0.000-0.145 s (145 ms): decisive raise & square-up bringing the buckler tightly across the chest (Guard tuck)
    //   0.145-0.200 s (55 ms): coiled iron-wall brace-set lock (zero slide, frontal DR active from frame 0!)
    //   0.200-0.620 s (420 ms base, scaled by sqrt(dist/600)): strictly linearly accelerating bull-rush (v: 0.12x -> 1.88x)
    //   0.620-0.750 s (130 ms): heavy iron-wall kinetic brake arrest hold (Boss/Wall hitstop locks at 0.620 s)
    //   0.750-0.900 s (150 ms): crisp C1 quintic return to Idle.
    inline constexpr float LengthSeconds = 0.90f;
    inline constexpr float BraceInSeconds = 0.145f;
    inline constexpr float BraceSeconds = 0.200f;
    inline constexpr float RushSurgeSeconds = 0.560f;
    inline constexpr float RushEndSeconds = 0.620f;
    inline constexpr float RamPeakSeconds = 0.620f;
    inline constexpr float ArrestEndSeconds = 0.750f;
    inline constexpr float MoveLockEndSeconds = 0.685f;

    /** Scales rush segment duration smoothly by sqrt(dist/600) so higher-level longer charges (4.5m -> 11.0m -> 15m)
     *  both run longer and hit higher top speed under consistent linear acceleration (no high-level instant warp!). */
    inline float RushDurationScale(float DistanceCM)
    {
        return FMath::Clamp(FMath::Sqrt(FMath::Max(100.f, DistanceCM) / 600.f), 0.85f, 1.55f);
    }

    inline float TotalDurationForDistance(float DistanceCM)
    {
        const float RushSpan = RushEndSeconds - BraceSeconds;
        return LengthSeconds + RushSpan * (RushDurationScale(DistanceCM) - 1.f);
    }

    // Hitstop durations calibrated to R12/V2 tactile weight:
    //   - Plow-through normal/elite: 72 ms crisp bone-crunch bite (+10 ms per stacked enemy, capped 102 ms)
    //   - Boss/Lord hard arrest: 145 ms seismic brick-wall stop
    //   - Solid wall hard arrest: 108 ms heavy stone/timber thud stop
    inline constexpr float HitStopPlowSeconds = 0.072f;
    inline constexpr float HitStopPlowMaxSeconds = 0.102f;
    inline constexpr float HitStopArrestSeconds = 0.145f;
    inline constexpr float HitStopWallSeconds = 0.108f;

    // Vertical hit envelope around player center so enemies on ramps/stairs are cleanly caught.
    inline constexpr float VerticalMinOffsetCM = -75.f;
    inline constexpr float VerticalMaxOffsetCM = 185.f;

    inline FShieldChargeCast EvaluateBase(const FShieldChargeTuning& T, int32 Level, int32 MaxLevel = 20)
    {
        const float Alpha = float(FMath::Clamp(Level, 1, MaxLevel) - 1) / FMath::Max(1, MaxLevel - 1);
        FShieldChargeCast Out;
        Out.Damage = FMath::Lerp(T.DamageBase, T.DamageMax, Alpha);
        Out.ChargeDistanceCM = FMath::Lerp(T.ChargeDistanceBaseCM, T.ChargeDistanceMaxCM, Alpha);
        Out.HitWidthCM = T.HitWidthCM;
        Out.FrontalDamageReduction = FMath::Clamp(FMath::Lerp(T.DamageReductionBase, T.DamageReductionMax, Alpha), 0.f, 1.f);
        Out.StunSeconds = FMath::Lerp(T.StunBaseSeconds, T.StunMaxSeconds, Alpha);
        Out.KnockbackCM = FMath::Lerp(T.KnockbackBaseCM, T.KnockbackMaxCM, Alpha);
        Out.ToughnessDamage = FMath::Lerp(T.ToughnessBase, T.ToughnessMax, Alpha);
        Out.CooldownSeconds = FMath::Lerp(T.CooldownBase, T.CooldownMin, Alpha);
        Out.StaminaCost = FMath::Lerp(T.StaminaBase, T.StaminaMax, Alpha);
        return Out;
    }

    inline float ImpactScaleForPlow(int32 HitCount)
    {
        if (HitCount <= 0) return 0.f;
        return FMath::Clamp(0.95f + float(FMath::Clamp(HitCount - 1, 0, 3)) * 0.12f, 0.95f, 1.32f);
    }

    inline float HitStopForPlow(int32 HitCount)
    {
        if (HitCount <= 0) return 0.f;
        return FMath::Clamp(HitStopPlowSeconds + float(FMath::Max(0, HitCount - 1)) * 0.010f,
            HitStopPlowSeconds, HitStopPlowMaxSeconds);
    }

    /** Normalized cumulative rush distance profile (0 -> 1 over BraceSeconds..RushEndSeconds):
     *  strictly linear velocity acceleration v(u) = 0.12 + 1.76*u => alpha(u) = 0.12*u + 0.88*u^2 (0% slide during prep!). */
    inline float RushDistanceAlpha(float ActionAge)
    {
        if (ActionAge <= BraceSeconds) return 0.f;
        if (ActionAge >= RushEndSeconds) return 1.f;
        const float U = (ActionAge - BraceSeconds) / (RushEndSeconds - BraceSeconds);
        return FMath::Clamp(0.12f * U + 0.88f * U * U, 0.f, 1.f);
    }

    /** Compact chest-tucked body lean during Shield Charge V4 (camera space cm, anchored to Guard tuck). */
    inline FVector BodyLungeOffset(float ActionAge)
    {
        if (ActionAge <= 0.f || ActionAge >= LengthSeconds) return FVector::ZeroVector;
        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };
        auto Quintic = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * U * (10.f + U * (-15.f + 6.f * U)); };
        if (ActionAge <= BraceInSeconds)
        {
            const float U = Smooth(ActionAge / BraceInSeconds);
            return FVector(FMath::Lerp(0.f, 0.3f, U), FMath::Lerp(0.f, -0.3f, U), FMath::Lerp(0.f, -0.8f, U));
        }
        if (ActionAge <= BraceSeconds)
        {
            const float U = Smooth((ActionAge - BraceInSeconds) / (BraceSeconds - BraceInSeconds));
            return FVector(FMath::Lerp(0.3f, 0.1f, U), -0.3f, FMath::Lerp(-0.8f, -1.2f, U));
        }
        if (ActionAge <= RushSurgeSeconds)
        {
            const float U = (ActionAge - BraceSeconds) / (RushSurgeSeconds - BraceSeconds);
            const float AccelU = 0.15f * U + 0.85f * U * U;
            const float Phase = 3.2f * (0.20f * U + 0.80f * U * U) * 2.f * PI;
            const float Stride = FMath::Sin(Phase);
            const float Env = FMath::Sin(PI * U) * (0.35f + 0.65f * U);
            return FVector(FMath::Lerp(0.1f, 1.35f, AccelU) + 0.32f * FMath::Abs(Stride) * Env,
                -0.3f + 0.14f * Stride * Env, -1.2f - 0.38f * FMath::Abs(Stride) * Env);
        }
        if (ActionAge <= RamPeakSeconds)
        {
            const float U = FMath::Pow((ActionAge - RushSurgeSeconds) / (RamPeakSeconds - RushSurgeSeconds), 1.35f);
            return FVector(FMath::Lerp(1.35f, 2.0f, U), -0.3f, FMath::Lerp(-1.2f, -0.7f, U));
        }
        if (ActionAge <= ArrestEndSeconds)
        {
            const float U = 1.f - FMath::Pow(1.f - (ActionAge - RamPeakSeconds) / (ArrestEndSeconds - RamPeakSeconds), 2.4f);
            return FVector(FMath::Lerp(2.0f, 0.8f, U), FMath::Lerp(-0.3f, -0.2f, U), FMath::Lerp(-0.7f, -0.9f, U));
        }
        const float U = Quintic((ActionAge - ArrestEndSeconds) / (LengthSeconds - ArrestEndSeconds));
        return FVector(FMath::Lerp(0.8f, 0.f, U), FMath::Lerp(-0.2f, 0.f, U), FMath::Lerp(-0.9f, 0.f, U));
    }

    /** Dedicated head-on axial 1P viewmodel crunch & shoulder jam (symmetric -X compression, zero sideways swipe bias!). */
    inline FVector RecoilOffset(float ImpactAge, float ImpactStrength, bool bArrestImpact, float HitStopDuration, float BlockRecoilAge = -1.f)
    {
        FVector Out = FVector::ZeroVector;
        if (ImpactAge >= 0.f && ImpactStrength > 0.f)
        {
            const float S = FMath::Clamp(ImpactStrength, 0.f, 1.45f);
            const float Stop = FMath::Max(0.04f, HitStopDuration);
            const float BaseJamX = bArrestImpact ? 4.20f : 2.95f;
            if (ImpactAge < Stop)
            {
                const float Decay = FMath::Exp(-6.2f * ImpactAge);
                const float VibX = (FMath::Cos(172.f * ImpactAge) + 0.48f * FMath::Sin(252.f * ImpactAge)) * Decay * S;
                const float VibY = (FMath::Sin(164.f * ImpactAge) + 0.44f * FMath::Cos(238.f * ImpactAge)) * Decay * S;
                const float VibZ = (FMath::Sin(180.f * ImpactAge + 0.8f) + 0.42f * FMath::Cos(260.f * ImpactAge)) * Decay * S;
                Out += FVector((-BaseJamX * S) + (bArrestImpact ? 1.85f : 1.35f) * VibX, 0.72f * VibY, -0.78f * VibZ);
            }
            else
            {
                const float T = ImpactAge - Stop;
                const float Span = bArrestImpact ? 0.22f : 0.14f;
                if (T < Span)
                {
                    const float Settle = FMath::Lerp(BaseJamX, BaseJamX + (bArrestImpact ? 1.25f : 0.65f), FMath::SmoothStep(0.f, 0.024f, T));
                    const float Fade = 1.f - FMath::SmoothStep(Span * 0.26f, Span, T);
                    Out += FVector(-Settle * Fade * S, 0.f, -0.48f * Fade * S);
                }
            }
        }
        // Subtle axial shock absorption when deflecting frontal enemy hits mid-rush!
        if (BlockRecoilAge >= 0.f && BlockRecoilAge < 0.13f)
        {
            const float E = FMath::SmoothStep(0.f, 0.010f, BlockRecoilAge) * (1.f - FMath::SmoothStep(0.024f, 0.13f, BlockRecoilAge));
            const float Shiver = FMath::Sin(185.f * BlockRecoilAge) * FMath::Exp(-18.f * BlockRecoilAge);
            Out += FVector(-2.1f * E + 0.55f * Shiver, 0.25f * Shiver, -0.35f * E);
        }
        return Out;
    }

    inline FRotator RecoilRotation(float ImpactAge, float ImpactStrength, bool bArrestImpact, float HitStopDuration, float BlockRecoilAge = -1.f)
    {
        FRotator Out = FRotator::ZeroRotator;
        if (ImpactAge >= 0.f && ImpactStrength > 0.f)
        {
            const float S = FMath::Clamp(ImpactStrength, 0.f, 1.45f);
            const float Stop = FMath::Max(0.04f, HitStopDuration);
            const float BasePitch = bArrestImpact ? -2.65f : -1.75f;
            if (ImpactAge < Stop)
            {
                const float Decay = FMath::Exp(-6.6f * ImpactAge);
                const float VibP = (FMath::Sin(166.f * ImpactAge) + 0.46f * FMath::Cos(242.f * ImpactAge)) * Decay * S;
                const float VibR = (FMath::Cos(158.f * ImpactAge) + 0.44f * FMath::Sin(228.f * ImpactAge)) * Decay * S;
                const float Amp = bArrestImpact ? 1.0f : 0.78f;
                Out += FRotator(BasePitch * S + 3.05f * Amp * VibP, 1.35f * Amp * VibR, -2.55f * Amp * VibR);
            }
            else
            {
                const float T = ImpactAge - Stop;
                const float Span = bArrestImpact ? 0.22f : 0.14f;
                if (T < Span)
                {
                    const float Rise = FMath::SmoothStep(0.f, 0.024f, T);
                    const float Fade = 1.f - FMath::SmoothStep(Span * 0.26f, Span, T);
                    Out += FRotator(FMath::Lerp(BasePitch, bArrestImpact ? 3.25f : 1.95f, Rise) * Fade * S,
                        0.f, (bArrestImpact ? -2.40f : -1.35f) * Rise * Fade * S);
                }
            }
        }
        if (BlockRecoilAge >= 0.f && BlockRecoilAge < 0.13f)
        {
            const float E = FMath::SmoothStep(0.f, 0.010f, BlockRecoilAge) * (1.f - FMath::SmoothStep(0.024f, 0.13f, BlockRecoilAge));
            Out += FRotator(-1.8f * E, 0.f, -1.4f * E);
        }
        return Out;
    }

    /** Dynamic bull-rush camera motion calibrated to R12/V2 ShieldSlam scale (CameraMotionScale = 0.45):
     *  - Lightning 48 ms shoulder duck + +6.4 deg speed FOV rush + heavy 3-stride drive
     *  - Crisp inertial boot-plant brake jolt on unobstructed finish (MissBrakeAge)
     *  - Weighty head-on plow crunch (72-102 ms hitstop) & seismic Boss/Wall hard arrest (108-145 ms hitstop). */
    inline void SampleCamera(float ActionAge, float ImpactAge, float ImpactStrength, bool bArrestImpact,
        float MissBrakeAge, FVector& OutLoc, FRotator& OutRot, float& OutFOV, float HitStopDuration = 0.f)
    {
        OutLoc = FVector::ZeroVector;
        OutRot = FRotator::ZeroRotator;
        OutFOV = 0.f;
        if (ActionAge <= 0.f || ActionAge >= LengthSeconds) return;

        auto Smooth = [](float U) { U = FMath::Clamp(U, 0.f, 1.f); return U * U * (3.f - 2.f * U); };

        // 1. Continuous bull-rush camera language V4:
        //    - 0.000-0.200 s Prep: grounded shield-brace dip + coiled -1.5 deg FOV anticipation
        //    - 0.200-0.620 s Linear Accel: FOV ramps linearly (-1.5 -> +7.5 deg) & stride cadence accelerates with velocity
        //    - 0.620-0.750 s Brake & 0.750-0.900 s Crisp Rise.
        if (ActionAge <= BraceInSeconds)
        {
            const float U = Smooth(ActionAge / BraceInSeconds);
            OutLoc += FVector(-1.8f * U, -0.6f * U, -2.6f * U);
            OutRot += FRotator(-1.4f * U, 0.7f * U, -2.0f * U);
            OutFOV += -1.0f * U;
        }
        else if (ActionAge <= BraceSeconds)
        {
            const float U = Smooth((ActionAge - BraceInSeconds) / (BraceSeconds - BraceInSeconds));
            OutLoc += FVector(FMath::Lerp(-1.8f, -2.6f, U), -0.6f, FMath::Lerp(-2.6f, -3.5f, U));
            OutRot += FRotator(FMath::Lerp(-1.4f, -2.0f, U), FMath::Lerp(0.7f, 0.9f, U), FMath::Lerp(-2.0f, -2.5f, U));
            OutFOV += FMath::Lerp(-1.0f, -1.5f, U);
        }
        else if (ActionAge <= RushEndSeconds)
        {
            const float U = (ActionAge - BraceSeconds) / (RushEndSeconds - BraceSeconds);
            const float Env = FMath::SmoothStep(0.f, 0.10f, U) * (1.f - FMath::SmoothStep(0.88f, 1.f, U)) * (0.40f + 0.60f * U);
            const float Phase = 3.2f * (0.20f * U + 0.80f * U * U) * 2.f * PI;
            const float Stride = FMath::Sin(Phase);
            const float Surge = FMath::SmoothStep(0.82f, 1.f, U);
            OutLoc += FVector(FMath::Lerp(-2.6f, 3.6f, U) + 2.0f * Surge, -0.8f + 0.70f * Stride * Env, -3.5f - 1.1f * U - 1.65f * FMath::Abs(Stride) * Env);
            OutRot += FRotator(-2.0f - 0.8f * U - 1.15f * FMath::Abs(Stride) * Env - 1.2f * Surge,
                0.8f + 0.90f * Stride * Env, -2.5f - 1.0f * U + 1.7f * Stride * Env);
            OutFOV += FMath::Lerp(-1.5f, 7.5f, U);
        }
        else if (ActionAge <= ArrestEndSeconds)
        {
            const float U = Smooth((ActionAge - RushEndSeconds) / (ArrestEndSeconds - RushEndSeconds));
            OutLoc += FVector(FMath::Lerp(5.6f, -1.8f, U), FMath::Lerp(-0.8f, -0.3f, U), FMath::Lerp(-4.6f, -1.8f, U));
            OutRot += FRotator(FMath::Lerp(-4.0f, -0.9f, U), FMath::Lerp(0.8f, 0.f, U), FMath::Lerp(-3.5f, -1.0f, U));
            OutFOV += FMath::Lerp(7.5f, 1.0f, U);
        }
        else
        {
            const float U = Smooth((ActionAge - ArrestEndSeconds) / (LengthSeconds - ArrestEndSeconds));
            OutLoc += FVector(FMath::Lerp(-1.8f, 0.f, U), FMath::Lerp(-0.3f, 0.f, U), FMath::Lerp(-1.8f, 0.f, U));
            OutRot += FRotator(FMath::Lerp(-0.9f, 0.f, U), 0.f, FMath::Lerp(-1.0f, 0.f, U));
            OutFOV += FMath::Lerp(1.0f, 0.f, U);
        }

        // 2. Unobstructed full-distance terminal brake accent (grounded boot-plant arrest).
        if (MissBrakeAge >= 0.f && MissBrakeAge < 0.13f && !bArrestImpact)
        {
            const float E = FMath::SmoothStep(0.f, 0.009f, MissBrakeAge) * (1.f - FMath::SmoothStep(0.026f, 0.13f, MissBrakeAge));
            const float Vib = FMath::Sin(145.f * MissBrakeAge) * FMath::Exp(-20.f * MissBrakeAge);
            OutLoc += FVector(-4.2f, -0.6f, -1.8f) * E + FVector(-0.7f, 0.55f, -0.65f) * Vib;
            OutRot += FRotator(-4.4f, -0.8f, -2.4f) * E + FRotator(0.95f, -0.65f, 0.90f) * Vib;
            OutFOV += -1.8f * E;
        }

        // 3. R12-normalized collision jolt:
        //    - Plow-through: crisp heavy head-on punch + 142/218 Hz bone crunch across 72-102 ms hitstop + 75 ms tail
        //    - Boss/Wall arrest: seismic brick-wall slam + 130/208 Hz trauma shake across 108-145 ms hitstop + 95 ms tail.
        if (ImpactAge >= 0.f && ImpactStrength > 0.f && ImpactAge < 0.36f)
        {
            const float S = FMath::Clamp(ImpactStrength, 0.50f, 1.45f);
            const float Stop = FMath::Max(0.05f, HitStopDuration);
            const float Onset = 1.f - FMath::Exp(-ImpactAge / 0.0036f);
            const float DecayTau = bArrestImpact ? 0.068f : 0.048f;
            const float FadeStart = bArrestImpact ? 0.195f : 0.135f;
            const float FadeEnd = bArrestImpact ? 0.360f : 0.250f;
            const float Fade = 1.f - FMath::SmoothStep(FadeStart, FadeEnd, ImpactAge);
            const float Punch = Onset * FMath::Exp(-ImpactAge / DecayTau) * Fade * S;

            const float ShakeSpan = Stop + (bArrestImpact ? 0.095f : 0.075f);
            float VibX = 0.f, VibY = 0.f, VibZ = 0.f;
            if (ImpactAge < ShakeSpan)
            {
                const float ShakeEnv = Onset * FMath::Exp((bArrestImpact ? -7.2f : -8.8f) * ImpactAge)
                    * (1.f - FMath::SmoothStep(Stop * 0.72f, ShakeSpan, ImpactAge)) * S;
                const float F1 = bArrestImpact ? 130.f : 142.f;
                const float F2 = bArrestImpact ? 208.f : 218.f;
                VibX = (FMath::Sin(F1 * ImpactAge) + 0.55f * FMath::Cos(F2 * ImpactAge)) * ShakeEnv;
                VibY = (FMath::Cos((F1 + 14.f) * ImpactAge) - 0.52f * FMath::Sin((F2 + 16.f) * ImpactAge)) * ShakeEnv;
                VibZ = (FMath::Sin((F1 + 28.f) * ImpactAge + 0.85f) + 0.48f * FMath::Cos((F2 + 26.f) * ImpactAge)) * ShakeEnv;
            }

            if (bArrestImpact)
            {
                OutLoc += FVector(-19.0f, -1.8f, -3.4f) * Punch + FVector(-2.55f * VibX, 2.35f * VibY, -2.25f * VibZ);
                OutRot += FRotator(-15.5f, -3.2f, -7.5f) * Punch + FRotator(3.65f * VibZ, -2.75f * VibY, 3.85f * VibX);
                OutFOV += -5.8f * Punch;
            }
            else
            {
                OutLoc += FVector(-13.8f, -1.2f, -2.4f) * Punch + FVector(-1.85f * VibX, 1.70f * VibY, -1.65f * VibZ);
                OutRot += FRotator(-10.8f, -2.0f, -4.8f) * Punch + FRotator(2.65f * VibZ, -1.95f * VibY, 2.75f * VibX);
                OutFOV += -3.6f * Punch;
            }
        }
    }
}
