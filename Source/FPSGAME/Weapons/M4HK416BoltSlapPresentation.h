#pragma once

#include "CoreMinimal.h"

/**
 * Unified Call of Duty (MW19/MWII)-style first-person reload presentation for M4A1 & HK416
 * (both Empty and Tactical/Normal reloads, Standard Magazine and Drum).
 *
 * Design principles (eliminating stiff/robotic periodic spring bounce):
 *   1. Direct FirstPersonCamera + rigid AKMViewmodel channels (zero AdditiveOffset axis cancellation,
 *      zero hand/gun separation) across ALL reload mechanical beats: MagOut, MagInsert, MagSeat,
 *      and (empty) Anticipation -> Two-Stage "SLAP-CLACK" Bolt Release -> Hand-Catch Settle.
 *   2. Organic curved camera arcs via per-axis phase staggering (Roll leads -> Pitch +14 ms -> Yaw +21 ms)
 *      with ONLY ONE weighty critically-damped follow-through lobe + soft shoulder-pocket cushion
 *      (never a stiff multi-cycle sine metronome on the camera).
 *   3. Authentic AR-15 / CoD two-stage bolt release: t=0 ms palm slap on paddle + t=+32 ms steel
 *      bolt-carrier group (BCG) axial slam into battery (crisp FOV compression + axial gun kick).
 *   4. Inertial mass split: high-frequency 25 Hz metallic steel chassis micro-rattle lives ~85% on
 *      the rifle chassis (AKMViewmodel around GripPivot) and only whisper-light (~15%) on the head/eye.
 *   5. Real-time wall-clock normalization preserves crisp feel across fast (Heavy Hydraulic) and slow
 *      (Large Drum) reloads while locking boundaries to ReloadSourceTime for exact C2-zero idle handoff.
 *
 * Strictly client-local presentation: zero RPCs, zero replicated state, zero dedicated-server cost.
 */
namespace M4HK416BoltSlapPresentation
{
inline constexpr float SlapSourceTime = 116.0f / 60.0f; // 1.933333 s (V9 f116 palm contact)

// Camera-space receiver/grip pivot during M4/HK416 reload framing.
// Pivoting near receiver height whips the rifle cleanly without pulling the upper-arm root into view.
inline const FVector GripPivot(19.0f, 3.5f, -11.5f);

inline bool SupportsWeapon(const FString& Definition)
{
    return Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_hk416");
}

inline float QuinticStep(float Edge0, float Edge1, float X)
{
    const float T = FMath::Clamp((X - Edge0) / FMath::Max(1e-4f, Edge1 - Edge0), 0.0f, 1.0f);
    return T * T * T * (T * (T * 6.0f - 15.0f) + 10.0f);
}

inline float Bell(float X, float X0, float Peak, float X1)
{
    if (X <= X0 || X >= X1)
        return 0.0f;
    return (X < Peak) ? QuinticStep(X0, Peak, X) : (1.0f - QuinticStep(Peak, X1, X));
}

/**
 * Asymmetric Call of Duty organic impulse:
 *   Fast C2 attack -> smooth inertial exponential return -> ONE curved follow-through lobe -> C2 zero.
 *   Zero periodic metronome oscillation!
 */
inline float CoDImpulse(float RealDt, float Attack, float Decay,
    float UnderAmp, float UnderPeak, float UnderEnd, float EndT)
{
    if (RealDt <= 0.0f || RealDt >= EndT)
        return 0.0f;
    const float EnvIn = QuinticStep(0.0f, Attack, RealDt);
    const float EnvOut = 1.0f - QuinticStep(EndT * 0.64f, EndT, RealDt);
    const float PeakNorm = FMath::Max(0.15f, FMath::Exp(-Decay * Attack * 0.72f));
    const float Primary = (FMath::Exp(-Decay * RealDt) / PeakNorm) * EnvIn;
    const float Follow = (UnderAmp > 0.0f)
        ? (-UnderAmp * Bell(RealDt, Attack * 1.35f, UnderPeak, FMath::Min(EndT, UnderEnd)))
        : 0.0f;
    return (Primary + Follow) * EnvOut;
}

inline float MetallicBuzz(float RealDt, float FreqHz, float Decay, float FadeStart, float FadeEnd)
{
    if (RealDt <= 0.0f || RealDt >= FadeEnd)
        return 0.0f;
    const float Env = QuinticStep(0.0f, 0.012f, RealDt)
        * FMath::Exp(-Decay * RealDt)
        * (1.0f - QuinticStep(FadeStart, FadeEnd, RealDt));
    return Env * FMath::Sin(2.0f * PI * FreqHz * RealDt);
}

struct FReloadSample
{
    FVector CamLoc = FVector::ZeroVector;
    FRotator CamRot = FRotator::ZeroRotator;
    float CamFOV = 0.0f;
    FVector GunLoc = FVector::ZeroVector;
    FRotator GunRot = FRotator::ZeroRotator;
    bool bActive = false;
};

inline FReloadSample EvaluateUnified(float SourceTime, float SourceEnd, bool bEmpty, bool bDrum,
    float AdsAlpha, float StateDuration = -1.0f, float SourceBegin = 0.0f)
{
    FReloadSample Out;
    if (SourceEnd <= 0.20f || SourceTime <= SourceBegin + 1e-4f || SourceTime >= SourceEnd - 0.01f)
        return Out;

    // Global C2 fade-in (handles cycle-only resume seamlessly) and C2 fade-out well before idle handoff.
    const float FadeOutWindow = bDrum ? 0.11f : 0.14f;
    const float GlobalEnv = QuinticStep(SourceBegin, SourceBegin + 0.06f, SourceTime)
        * (1.0f - QuinticStep(FMath::Max(SourceBegin + 0.06f, SourceEnd - FadeOutWindow), SourceEnd - 0.012f, SourceTime));
    if (GlobalEnv <= 1e-4f)
        return Out;

    const float RealSecPerSourceSec = (StateDuration > 0.05f && SourceEnd > 0.05f)
        ? FMath::Clamp(StateDuration / SourceEnd, 0.65f, 1.55f)
        : 1.0f;
    const float DrumWeight = bDrum ? 1.22f : 1.0f;

    // Authoritative contact times from FPSGAMECharacterReloadInput.cpp
    const float TMagOut    = bEmpty ? (bDrum ? 14.0f / 60.0f : 21.0f / 60.0f)
                                    : (bDrum ? 18.0f / 60.0f : 29.0f / 60.0f);
    const float TMagInsert = (bEmpty ? 54.0f : 76.0f) / 60.0f;
    const float TMagSeat   = (bEmpty ? 80.0f : 95.0f) / 60.0f;

    auto RealSince = [&](float ContactSrc) -> float
    {
        return (SourceTime - ContactSrc) * RealSecPerSourceSec;
    };

    // Camera accumulators (pre-CameraMotionScale=0.45 units) & Gun-body accumulators (camera-space cm/deg)
    FVector CamLoc = FVector::ZeroVector;
    FRotator CamRot = FRotator::ZeroRotator;
    float CamFOV = 0.0f;
    FVector GunLoc = FVector::ZeroVector;
    FRotator GunRot = FRotator::ZeroRotator;

    // -------------------------------------------------------------------------
    // Beat 1: MagOut — quick left cant anticipation + crisp wrist-strip flick
    // -------------------------------------------------------------------------
    {
        const float AntOut = Bell(SourceTime, TMagOut - 0.13f, TMagOut - 0.02f, TMagOut + 0.04f);
        const float Dt = RealSince(TMagOut);
        const float R = CoDImpulse(Dt,         0.022f, 15.0f, 0.22f, 0.13f, 0.26f, 0.30f);
        const float P = CoDImpulse(Dt - 0.010f, 0.024f, 14.0f, 0.20f, 0.14f, 0.27f, 0.30f);
        const float Y = CoDImpulse(Dt - 0.016f, 0.026f, 13.0f, 0.16f, 0.15f, 0.28f, 0.30f);

        CamRot.Pitch += ( 0.55f * AntOut - 1.45f * P) * DrumWeight;
        CamRot.Yaw   += (-0.28f * AntOut + 0.72f * Y) * DrumWeight;
        CamRot.Roll  += (-0.82f * AntOut + 2.10f * R) * DrumWeight;
        CamLoc       += FVector(0.18f * P, 0.38f * R - 0.14f * AntOut, -0.28f * P + 0.10f * AntOut) * DrumWeight;

        GunLoc += FVector(-0.22f * P, 0.95f * R - 0.25f * AntOut, -0.62f * P + 0.18f * AntOut) * DrumWeight;
        GunRot.Pitch += ( 0.75f * AntOut - 2.35f * P) * DrumWeight;
        GunRot.Yaw   += (-0.45f * AntOut + 1.55f * Y) * DrumWeight;
        GunRot.Roll  += (-1.05f * AntOut + 2.45f * R) * DrumWeight;
    }

    // -------------------------------------------------------------------------
    // Beat 2: MagInsert — organic torso lean + soft guided magwell feed dip
    // -------------------------------------------------------------------------
    {
        const float Reach = Bell(SourceTime, TMagOut + 0.16f, TMagInsert - 0.04f, TMagInsert + 0.12f);
        const float Dt = RealSince(TMagInsert);
        const float P = CoDImpulse(Dt,         0.026f, 16.0f, 0.14f, 0.12f, 0.22f, 0.25f);
        const float R = CoDImpulse(Dt - 0.010f, 0.028f, 15.0f, 0.12f, 0.13f, 0.23f, 0.25f);

        CamRot.Pitch += (-0.55f * Reach - 1.05f * P) * DrumWeight;
        CamRot.Yaw   += (-0.32f * Reach - 0.48f * R) * DrumWeight;
        CamRot.Roll  += (-0.70f * Reach - 0.95f * R) * DrumWeight;
        CamLoc       += FVector(-0.18f * P, -0.22f * R, -0.25f * P) * DrumWeight;

        GunLoc += FVector(-0.18f * P, -0.35f * R, -0.52f * P) * DrumWeight;
        GunRot.Pitch += (-1.45f * P) * DrumWeight;
        GunRot.Roll  += (-1.15f * R) * DrumWeight;
    }

    // -------------------------------------------------------------------------
    // Beat 3: MagSeat — signature CoD upward mag-slap lock-in thump!
    // -------------------------------------------------------------------------
    {
        const float Dt = RealSince(TMagSeat);
        // Pitch leads upward into the receiver -> Roll banks counter-clockwise (+11 ms) -> Yaw (+17 ms)
        const float P = CoDImpulse(Dt,         0.020f, 14.5f, 0.28f, 0.145f, 0.30f, 0.36f);
        const float R = CoDImpulse(Dt - 0.011f, 0.022f, 13.5f, 0.25f, 0.155f, 0.31f, 0.36f);
        const float Y = CoDImpulse(Dt - 0.017f, 0.025f, 12.5f, 0.18f, 0.165f, 0.32f, 0.36f);
        const float ClickBuzz = MetallicBuzz(Dt - 0.010f, 27.0f, 20.0f, 0.08f, 0.14f);

        // Post-0.45 on-screen: ~+1.25 deg Pitch up, -1.05 deg Roll, -0.42 deg Yaw, -0.45 deg VFOV lock snap
        CamRot.Pitch += ( 2.85f * P + 0.22f * ClickBuzz) * DrumWeight;
        CamRot.Yaw   += (-0.95f * Y) * DrumWeight;
        CamRot.Roll  += (-2.35f * R - 0.25f * ClickBuzz) * DrumWeight;
        CamLoc       += FVector(-0.35f * P, -0.55f * R, 0.85f * P) * DrumWeight;
        CamFOV       += (-1.05f * P) * DrumWeight;

        GunLoc += FVector(-0.45f * P, -0.68f * R, 1.48f * P + 0.18f * ClickBuzz) * DrumWeight;
        GunRot.Pitch += ( 3.85f * P + 0.65f * ClickBuzz) * DrumWeight;
        GunRot.Yaw   += (-1.35f * Y) * DrumWeight;
        GunRot.Roll  += (-2.75f * R - 0.85f * ClickBuzz) * DrumWeight;
    }

    // -------------------------------------------------------------------------
    // Beat 4 (Empty Only): CoD MW19 Anticipation -> Two-Stage "SLAP-CLACK" Bolt Release
    //   -> Curved Diagonal Camera Arc -> Single Weighty Follow-Through -> Shoulder-Pocket Settle
    // -------------------------------------------------------------------------
    if (bEmpty)
    {
        // Organic wind-up anticipation right before palm hits paddle (f102..f116)
        const float AntSlap = Bell(SourceTime, 102.0f / 60.0f, 113.5f / 60.0f, 118.0f / 60.0f);

        const float Dt = RealSince(SlapSourceTime);
        const float EndT = bDrum ? 0.44f : 0.50f;

        // Stage A (t = 0 ms): Asymmetric palm slap with per-axis phase stagger
        // Roll leads (0 ms) -> Pitch arcs down (+12 ms) -> Yaw trails right (+18 ms) = curved organic diagonal!
        // Calibrated for both 30 fps and 60+ fps fast reloads (1.3-2.7s) with ONE weighty follow-through lobe.
        const float SR = CoDImpulse(Dt,          0.024f,  9.2f, 0.42f, 0.205f, 0.42f, EndT);
        const float SP = CoDImpulse(Dt - 0.012f, 0.028f,  8.6f, 0.40f, 0.215f, 0.44f, EndT);
        const float SY = CoDImpulse(Dt - 0.018f, 0.032f,  8.2f, 0.30f, 0.225f, 0.44f, EndT);

        // Stage B (t = +30 ms): Steel Bolt-Carrier Group (BCG) slams forward into chamber ("SLAP-CLACK"!)
        // Wide enough to register crisply across 3-4 frames even at 30 fps without losing tactile snap.
        const float BCG = CoDImpulse(Dt - 0.030f, 0.018f, 15.5f, 0.05f, 0.125f, 0.20f, 0.25f);

        // Stage C (t = +330 ms): Feather-soft shoulder-pocket cushion as left hand seats on handguard
        const float Catch = Bell(Dt, 0.24f, 0.33f, FMath::Min(EndT, 0.46f));

        // High-frequency steel bolt-home micro-rattle (24 Hz): 85% on rifle chassis, whisper-light on head/camera!
        const float Buzz = MetallicBuzz(Dt - 0.026f, 24.0f, 15.5f, 0.12f, 0.22f);

        // Camera (pre-0.45): actual on-screen wind-up (+0.70 P / -0.95 R) -> curved slap-clack peak
        // (~-2.9 P / +2.7 R / +1.4 Y / -1.35 VFOV) -> ONE smooth follow-through (+0.58 P / -0.75 R) -> cushion -> 0!
        CamRot.Pitch +=  1.55f * AntSlap - 5.40f * SP - 1.95f * BCG - 0.50f * Catch - 0.40f * Buzz;
        CamRot.Yaw   += -0.90f * AntSlap + 2.85f * SY + 0.62f * BCG + 0.22f * Catch;
        CamRot.Roll  += -2.10f * AntSlap + 6.15f * SR + 1.25f * BCG + 0.45f * Catch + 0.48f * Buzz;

        CamLoc += FVector(
           -0.42f * AntSlap + 1.15f * BCG + 0.80f * SP,
           -0.65f * AntSlap + 2.45f * SR  + 0.55f * BCG + 0.20f * Catch,
            0.48f * AntSlap - 1.65f * SP  - 0.68f * BCG - 0.20f * Catch);

        CamFOV += 0.45f * AntSlap - 1.90f * SR - 1.75f * BCG;

        // Gun-body (rigid around GripPivot): tactile palm smack + distinct BCG axial shoulder kick (-X) + steel buzz!
        GunLoc += FVector(
            0.30f * AntSlap - 1.45f * SP - 1.65f * BCG,
           -0.75f * AntSlap + 4.10f * SR + 0.80f * BCG + 0.62f * Buzz,
            0.46f * AntSlap - 2.25f * SP - 0.92f * BCG - 0.46f * Buzz);

        GunRot.Pitch +=  2.60f * AntSlap - 9.80f * SP - 3.60f * BCG - 0.65f * Catch - 1.75f * Buzz;
        GunRot.Yaw   += -1.85f * AntSlap + 7.60f * SY + 1.65f * BCG + 0.38f * Catch + 1.05f * Buzz;
        GunRot.Roll  += -2.85f * AntSlap + 6.85f * SR + 1.65f * BCG + 0.48f * Catch + 2.35f * Buzz;
    }

    const float AdsCamScale = (1.0f - 0.60f * FMath::Clamp(AdsAlpha, 0.0f, 1.0f)) * GlobalEnv;
    const float AdsGunScale = (1.0f - 0.55f * FMath::Clamp(AdsAlpha, 0.0f, 1.0f)) * GlobalEnv;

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

/**
 * Evaluates camera-space (+X forward, +Y right, +Z up) rifle reload motion + bolt-slap chassis response.
 * Applied rigidly onto AKMViewmodel around GripPivot (carries both hands with zero separation).
 */
inline bool EvaluateViewmodel(float SourceTime, float SourceEnd, bool bDrum, float AdsAlpha,
    FVector& OutLocOffset, FQuat& OutRotOffset, float StateDuration = -1.0f,
    bool bEmpty = true, float SourceBegin = 0.0f)
{
    const FReloadSample S = EvaluateUnified(SourceTime, SourceEnd, bEmpty, bDrum, AdsAlpha, StateDuration, SourceBegin);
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

/**
 * Evaluates first-person CoD-style organic reload camera motion (pre-CameraMotionScale=0.45 values).
 * Applied directly to FirstPersonCamera TargetLocation, CameraFeedback, and TargetHorizontalFOV so the
 * viewmodel rides the camera frame with zero AdditiveOffset cancellation.
 */
inline bool EvaluateCamera(float SourceTime, float SourceEnd, bool bDrum, float AdsAlpha,
    FVector& OutCamLoc, FRotator& OutCamRot, float& OutCamFOV, float StateDuration = -1.0f,
    bool bEmpty = true, float SourceBegin = 0.0f)
{
    const FReloadSample S = EvaluateUnified(SourceTime, SourceEnd, bEmpty, bDrum, AdsAlpha, StateDuration, SourceBegin);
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
} // namespace M4HK416BoltSlapPresentation
