#pragma once

#include "CoreMinimal.h"
#include "M16AstralOrrery.h"
#include "M4HK416BoltSlapPresentation.h"

/**
 * Call of Duty (MW19/MWII)-style first-person CoreSwap presentation for M16A2 Legendary Body
 * "星陨仪轨 · 精密星图枪身系统" (m16a2_astral_orrery_system).
 *
 * Directly mirrors the approved M4/HK416 empty-reload Bolt-Slap feel (`M4HK416BoltSlapPresentation.h`):
 *   - Direct FirstPersonCamera (location + rotation + FOV snap, bypassing Exp(-18*Dt) pos smoothing)
 *     + rigid AKMViewmodel drive around GripPivot (carries both hands with zero separation).
 *   - Beat 1 (Core Unlatch & Palm Pull-Out at TDetach):
 *       Left-cant anticipation -> snappy wrist-yank extraction recoil on gun & camera.
 *   - Beat 2 (Forceful Palm-Slap Wind-Up -> Two-Stage "PALM-SLAP + MAG-LOCK" Impact at TAttach):
 *       * Wind-up anticipation coil (`TAttach - 0.16s .. TAttach`)
 *       * Stage A (`t = 0 ms`): Heavy asymmetric curved diagonal palm-slap punch
 *         (Roll leads 0 ms -> Pitch +12 ms -> Yaw +18 ms) with ONE weighty critically-damped follow-through lobe.
 *       * Stage B (`t = +30 ms`): Heavy magnetic cradle lock-in axial snap + crisp FOV compression
 *         + 24 Hz machined-titanium chassis buzz (~85% on rifle chassis, ~15% on eye/camera).
 *       * Stage C (`t = +280 ms`): Soft shoulder-pocket cushion as left hand catches handguard.
 *   - Beat 3 (Fresh Sapphire Core Ignition at TIgnite):
 *       Subtle crisp electromagnetic power-up pulse on the rifle chassis as the 3 rings spool back up.
 *
 * Strictly client-local presentation: zero RPCs, zero replicated state, zero dedicated-server cost.
 */
namespace M16AstralCoreSwapPresentation
{
inline const FVector GripPivot(19.0f, 3.5f, -11.5f);

// Self-contained V3 Palm-Center & Forceful Slap constants (inline value-returning helpers avoid
// cross-TU inline-const COMDAT collisions with transitive GunsmithModificationTier.h includers).
inline constexpr float V3DurationSec    = 2.0000f;
inline constexpr float V3DetachTimeSec  = 0.4000f; // F024: palm-center grasp lock & brisk wrist-flick unlock
inline constexpr float V3HiddenSwapSec  = 0.9000f; // F054: 100% off-screen belt swap to fresh sapphire core
inline constexpr float V3AttachTimeSec  = 1.4167f; // F085: explosive 100 ms (236 cm/s) palm-slap impact & seat
inline constexpr float V3IgniteTimeSec  = 1.5167f; // F091: fresh sapphire core ignition & elastic palm peel
inline FVector GetV3HandLocalPosCM()       { return FVector(7.4, -5.6, -0.3); }
inline FVector GetV3HandLocalPosBoneUnit() { return FVector(0.074, -0.056, -0.003); }
inline FQuat   GetV3HandLocalQuat()        { return FQuat(0.573484, 0.749367, 0.262864, 0.201167); }

struct FCoreSwapSample
{
    FVector CamLoc = FVector::ZeroVector;
    FRotator CamRot = FRotator::ZeroRotator;
    float CamFOV = 0.0f;
    FVector GunLoc = FVector::ZeroVector;
    FRotator GunRot = FRotator::ZeroRotator;
    bool bActive = false;
};

inline FCoreSwapSample EvaluateUnified(float ElapsedSec, float DurationSec, float AdsAlpha)
{
    using M4HK416BoltSlapPresentation::QuinticStep;
    using M4HK416BoltSlapPresentation::Bell;
    using M4HK416BoltSlapPresentation::CoDImpulse;
    using M4HK416BoltSlapPresentation::MetallicBuzz;

    FCoreSwapSample Out;
    if (DurationSec <= 0.30f || ElapsedSec <= 1e-4f || ElapsedSec >= DurationSec - 0.008f)
        return Out;

    const float GlobalEnv = QuinticStep(0.0f, 0.06f, ElapsedSec)
        * (1.0f - QuinticStep(FMath::Max(0.10f, DurationSec - 0.14f), DurationSec - 0.010f, ElapsedSec));
    if (GlobalEnv <= 1e-4f)
        return Out;

    const float TimeScale = DurationSec / FMath::Max(0.1f, V3DurationSec);
    const float TDetach = V3DetachTimeSec * TimeScale;
    const float TAttach = V3AttachTimeSec * TimeScale;
    const float TIgnite = V3IgniteTimeSec * TimeScale;

    FVector CamLoc = FVector::ZeroVector;
    FRotator CamRot = FRotator::ZeroRotator;
    float CamFOV = 0.0f;
    FVector GunLoc = FVector::ZeroVector;
    FRotator GunRot = FRotator::ZeroRotator;

    // -------------------------------------------------------------------------
    // Beat 1: Core Unlatch & Brisk Palm Pull-Out (mirrors CoD MagOut flick!)
    // -------------------------------------------------------------------------
    {
        const float AntPull = Bell(ElapsedSec, TDetach - 0.14f, TDetach - 0.025f, TDetach + 0.04f);
        const float Dt = ElapsedSec - TDetach;
        const float R = CoDImpulse(Dt,          0.022f, 13.5f, 0.24f, 0.135f, 0.27f, 0.32f);
        const float P = CoDImpulse(Dt - 0.010f, 0.024f, 12.8f, 0.22f, 0.145f, 0.28f, 0.32f);
        const float Y = CoDImpulse(Dt - 0.016f, 0.026f, 12.0f, 0.16f, 0.155f, 0.29f, 0.32f);
        const float PopBuzz = MetallicBuzz(Dt - 0.008f, 26.0f, 19.0f, 0.07f, 0.13f);

        // Pulling core left-outward (-Y) tugs rifle subtly up-right / CCW-to-CW counter flick!
        CamRot.Pitch +=  0.65f * AntPull - 1.75f * P - 0.15f * PopBuzz;
        CamRot.Yaw   += -0.35f * AntPull + 0.92f * Y;
        CamRot.Roll  += -1.05f * AntPull + 2.55f * R + 0.18f * PopBuzz;
        CamLoc       += FVector(0.22f * P, 0.48f * R - 0.16f * AntPull, -0.32f * P + 0.12f * AntPull);
        CamFOV       += -0.45f * R;

        GunLoc       += FVector(-0.28f * P, 1.15f * R - 0.28f * AntPull + 0.14f * PopBuzz, -0.72f * P + 0.20f * AntPull);
        GunRot.Pitch +=  0.90f * AntPull - 2.80f * P - 0.55f * PopBuzz;
        GunRot.Yaw   += -0.55f * AntPull + 1.85f * Y;
        GunRot.Roll  += -1.25f * AntPull + 3.05f * R + 0.85f * PopBuzz;
    }

    // -------------------------------------------------------------------------
    // Beat 2: Forceful Palm-Slap ("拍进去") — Full M4/HK416 CoD Two-Stage Slap-Clack!
    //   Wind-Up Anticipation -> Curved Diagonal Slap Impact -> Magnetic Lock Axial Kick
    //   -> 24 Hz Titanium Chassis Rattle -> Single Weighty Follow-Through -> Hand-Catch Cushion
    // -------------------------------------------------------------------------
    {
        // Organic wind-up coil peaking at F079..F080 (TAttach - 0.085s) as left palm cocks back before 100 ms slap drive
        const float AntSlap = Bell(ElapsedSec, TAttach - 0.24f, TAttach - 0.085f, TAttach + 0.015f);

        const float Dt = ElapsedSec - TAttach;
        const float EndT = FMath::Clamp(DurationSec - TAttach - 0.02f, 0.40f, 0.54f);

        // Stage A (t = 0 ms): Asymmetric palm-slap punch from left -> right (+Y / +CW Roll / -Pitch / +Yaw)
        const float SR = CoDImpulse(Dt,          0.022f,  8.8f, 0.44f, 0.200f, 0.42f, EndT);
        const float SP = CoDImpulse(Dt - 0.012f, 0.026f,  8.4f, 0.40f, 0.210f, 0.44f, EndT);
        const float SY = CoDImpulse(Dt - 0.018f, 0.030f,  8.0f, 0.32f, 0.220f, 0.44f, EndT);

        // Stage B (t = +28 ms): Heavy magnetic cradle lock-in slam ("SLAP-THUNK!" matching M4 BCG slam!)
        const float MagLock = CoDImpulse(Dt - 0.028f, 0.018f, 15.0f, 0.06f, 0.125f, 0.21f, 0.26f);

        // Stage C (t = +300 ms): Soft shoulder-pocket hand-catch settle as left hand returns to handguard
        const float Catch = Bell(Dt, 0.22f, 0.31f, FMath::Min(EndT, 0.45f));

        // 24 Hz machined titanium chassis micro-rattle: ~85% on rifle chassis, whisper-light on camera!
        const float Buzz = MetallicBuzz(Dt - 0.022f, 24.0f, 15.0f, 0.12f, 0.23f);

        // Camera (pre-CameraMotionScale=0.45 units -> on-screen ~-3.1 deg Pitch, +3.0 deg Roll, +1.5 deg Yaw, -1.55 deg VFOV snap!)
        CamRot.Pitch +=  1.65f * AntSlap - 5.80f * SP - 2.15f * MagLock - 0.52f * Catch - 0.42f * Buzz;
        CamRot.Yaw   += -0.95f * AntSlap + 3.05f * SY + 0.68f * MagLock + 0.24f * Catch;
        CamRot.Roll  += -2.25f * AntSlap + 6.55f * SR + 1.35f * MagLock + 0.48f * Catch + 0.52f * Buzz;

        CamLoc += FVector(
           -0.45f * AntSlap + 1.25f * MagLock + 0.85f * SP,
           -0.70f * AntSlap + 2.65f * SR      + 0.62f * MagLock + 0.22f * Catch,
            0.52f * AntSlap - 1.78f * SP      - 0.74f * MagLock - 0.22f * Catch);

        CamFOV += 0.48f * AntSlap - 2.05f * SR - 1.85f * MagLock;

        // Rigid Gun-Body around GripPivot: powerful right-down palm slap + axial lock kick + steel chassis vibration!
        GunLoc += FVector(
            0.34f * AntSlap - 1.55f * SP - 1.80f * MagLock,
           -0.82f * AntSlap + 4.45f * SR + 0.90f * MagLock + 0.68f * Buzz,
            0.50f * AntSlap - 2.45f * SP - 1.00f * MagLock - 0.52f * Buzz);

        GunRot.Pitch +=  2.80f * AntSlap - 10.40f * SP - 3.85f * MagLock - 0.70f * Catch - 1.90f * Buzz;
        GunRot.Yaw   += -1.95f * AntSlap +  8.10f * SY + 1.80f * MagLock + 0.42f * Catch + 1.15f * Buzz;
        GunRot.Roll  += -3.05f * AntSlap +  7.35f * SR + 1.80f * MagLock + 0.52f * Catch + 2.55f * Buzz;
    }

    // -------------------------------------------------------------------------
    // Beat 3: Fresh Sapphire Core Ignition Pulse (crisp electromagnetic spin-up hum!)
    // -------------------------------------------------------------------------
    {
        const float Dt = ElapsedSec - TIgnite;
        const float Surge = CoDImpulse(Dt, 0.025f, 16.0f, 0.0f, 0.10f, 0.18f, 0.22f);
        const float Hum   = MetallicBuzz(Dt, 32.0f, 18.0f, 0.09f, 0.18f);

        CamRot.Pitch +=  0.42f * Surge;
        CamFOV       += -0.35f * Surge;
        GunLoc       += FVector(-0.35f * Surge, 0.18f * Hum, 0.22f * Surge);
        GunRot.Pitch +=  0.85f * Surge + 0.45f * Hum;
        GunRot.Roll  +=  0.65f * Hum;
    }

    const float AdsCamScale = (1.0f - 0.55f * FMath::Clamp(AdsAlpha, 0.0f, 1.0f)) * GlobalEnv;
    const float AdsGunScale = (1.0f - 0.50f * FMath::Clamp(AdsAlpha, 0.0f, 1.0f)) * GlobalEnv;

    Out.CamLoc = CamLoc * AdsCamScale;
    Out.CamRot = CamRot * AdsCamScale;
    Out.CamFOV = CamFOV * AdsCamScale;
    Out.GunLoc = GunLoc * AdsGunScale;
    Out.GunRot = GunRot * AdsGunScale;
    Out.bActive = (!Out.CamLoc.IsNearlyZero(1e-4f) || !Out.CamRot.IsNearlyZero(1e-4f)
        || !Out.GunLoc.IsNearlyZero(1e-4f) || !Out.GunRot.IsNearlyZero(1e-4f)
        || FMath::Abs(Out.CamFOV) > 1e-4f);
    return Out;
}

inline bool EvaluateViewmodel(float ElapsedSec, float DurationSec, float AdsAlpha,
    FVector& OutLocOffset, FQuat& OutRotOffset)
{
    const FCoreSwapSample S = EvaluateUnified(ElapsedSec, DurationSec, AdsAlpha);
    if (!S.bActive)
    {
        OutLocOffset = FVector::ZeroVector;
        OutRotOffset = FQuat::Identity;
        return false;
    }
    OutLocOffset = S.GunLoc;
    OutRotOffset = S.GunRot.Quaternion().GetNormalized();
    return true;
}

inline bool EvaluateCamera(float ElapsedSec, float DurationSec, float AdsAlpha,
    FVector& OutCamLoc, FRotator& OutCamRot, float& OutCamFOV)
{
    const FCoreSwapSample S = EvaluateUnified(ElapsedSec, DurationSec, AdsAlpha);
    if (!S.bActive)
    {
        OutCamLoc = FVector::ZeroVector;
        OutCamRot = FRotator::ZeroRotator;
        OutCamFOV = 0.0f;
        return false;
    }
    OutCamLoc = S.CamLoc;
    OutCamRot = S.CamRot;
    OutCamFOV = S.CamFOV;
    return true;
}
}
