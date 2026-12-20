#pragma once

#include "CoreMinimal.h"

/**
 * COD MW19-inspired first-person bamboo fishing rod locomotion solver (`FishingCabin-R76`).
 *
 * Calibrated directly against the project's approved M4A1 MW19 locomotion library
 * (`M4A1_MW19_R8` FFT harmonic analysis + `M4TacticalSprintComponent.cpp` / `FPSGAMECharacterLocomotion.cpp`):
 *   - Idle: calm organic figure-8 respiratory poise (1.70 / 1.95 rad/s)
 *   - Walk / Jog (185..337.5 cm/s): footstep-locked double-frequency figure-8 stride with inertial tip lag
 *   - Sprint Tier 1 (525 cm/s, first 0.75 s): 1.50 Hz cross-body low-cant athletic sprint
 *   - Sprint Tier 2 (525 cm/s, sustained >= 0.75 s): 1.40 Hz weighty high-ready tactical angler sprint
 *   - Coupled 2nd-order acceleration lag spring (`k=220, d=27`), strafe banking, look-turn sway & landing shock!
 */
struct FFishingLocomotionSample
{
    FVector  RodLocOffsetCm = FVector::ZeroVector;
    FRotator RodRotOffsetDeg = FRotator::ZeroRotator;
    FVector  RightElbowPoleBiasCm = FVector::ZeroVector;
    float    AeroDragPitchDeg = 0.f; // Subtle backward bamboo cantilever flex under sprint airflow
    float    MoveBlend = 0.f;
    float    SprintBlend = 0.f;
    float    SuperSprintBlend = 0.f;
    float    StridePhaseRad = 0.f;
    float    LandingImpulsePitchVel = 0.f; // One-frame bamboo tip whip impulse on landing shock
};

struct FFishingLocomotionState
{
    float StridePhaseRad = 0.f;
    float IdleClock = 0.f;
    float MoveBlend = 0.f;
    float JogBlend = 0.f;
    float SprintBlend = 0.f;
    float SuperSprintBlend = 0.f;
    float SustainedSprintSec = 0.f;
    float SideAlpha = 0.f;

    // 2nd-order acceleration inertia lag (matching FPSGAMECharacterLocomotion.cpp: k=220, d=27)
    FVector LaggedWorldVel = FVector::ZeroVector;
    FVector InertiaLoc = FVector::ZeroVector;
    FVector InertiaLocVel = FVector::ZeroVector;
    FVector InertiaRot = FVector::ZeroVector; // Pitch, Yaw, Roll deg
    FVector InertiaRotVel = FVector::ZeroVector;

    // Smooth mouse look-rate sway
    FRotator PrevViewRot = FRotator::ZeroRotator;
    FVector  LookSwayRot = FVector::ZeroVector;

    // Airborne / landing shock spring
    float LandingDipCm = 0.f;
    float LandingDipVel = 0.f;
    float PrevVerticalVel = 0.f;
    bool  bWasGrounded = true;
    bool  bInitialized = false;

    void Reset()
    {
        *this = FFishingLocomotionState{};
    }

    static void AdvanceDampedSpring(FVector& Val, FVector& Vel, float Stiffness, float Damping, float Dt)
    {
        const FVector Acc = -Stiffness * Val - Damping * Vel;
        Vel += Acc * Dt;
        Val += Vel * Dt;
    }

    static float HarmCos(float PhaseRad, int32 Harmonic, float PhaseDeg)
    {
        return FMath::Cos(float(Harmonic) * PhaseRad + FMath::DegreesToRadians(PhaseDeg));
    }

    /**
     * Evaluates one frame of COD MW19-inspired bamboo rod locomotion.
     * Works identically for live PIE movement AND deterministic D3D12 GIF verification!
     */
    FFishingLocomotionSample Evaluate(
        float DeltaSeconds,
        const FVector& WorldVelocity,
        const FRotator& ViewRotation,
        bool bGrounded,
        bool bSprinting,
        bool bCrouched,
        bool bSuppressForAction,
        bool bHasExternalFootstepPhase,
        float ExternalFootstepPhaseRad,
        float WalkSpeedRef = 337.5f,
        float SprintSpeedRef = 525.f)
    {
        FFishingLocomotionSample Out;
        const float Dt = FMath::Clamp(DeltaSeconds, 0.0005f, 0.05f);
        if (!bInitialized)
        {
            LaggedWorldVel = WorldVelocity;
            PrevViewRot = ViewRotation;
            bWasGrounded = bGrounded;
            PrevVerticalVel = float(WorldVelocity.Z);
            bInitialized = true;
        }

        IdleClock += Dt;
        const float Speed2D = float(WorldVelocity.Size2D());
        const bool bMoving = bGrounded && Speed2D > 18.f && !bSuppressForAction;
        const bool bWantSprint = bMoving && bSprinting && !bCrouched && Speed2D > 260.f;

        auto Follow = [Dt](float Rate) -> float { return 1.f - FMath::Exp(-Rate * Dt); };

        // 1. Blend Move / Walk->Jog / Sprint Tier 1 -> Tier 2 Super-Sprint smoothly (exact MW19 timing!)
        const float TargetMove = bMoving ? FMath::Clamp((Speed2D - 18.f) / FMath::Max(1.f, WalkSpeedRef - 18.f), 0.f, 1.f) : 0.f;
        const float TargetJog  = (bMoving && Speed2D >= 185.f) ? FMath::Clamp((Speed2D - 185.f) / 130.f, 0.f, 1.f) : 0.f;
        MoveBlend   = FMath::Lerp(MoveBlend,   TargetMove, Follow(bSuppressForAction ? 20.f : 11.f));
        JogBlend    = FMath::Lerp(JogBlend,    TargetJog,  Follow(10.f));
        SprintBlend = FMath::Lerp(SprintBlend, bWantSprint ? 1.f : 0.f, Follow(bWantSprint ? 8.5f : (bSuppressForAction ? 24.f : 12.f)));

        if (bWantSprint && SprintBlend > 0.45f)
        {
            SustainedSprintSec += Dt;
        }
        else if (!bWantSprint)
        {
            SustainedSprintSec = 0.f;
        }
        const bool bWantSuper = bWantSprint && (SustainedSprintSec >= 0.75f);
        SuperSprintBlend = FMath::Lerp(SuperSprintBlend, bWantSuper ? 1.f : 0.f, Follow(bWantSuper ? 6.5f : (bSuppressForAction ? 24.f : 11.f)));

        // 2. Stride Phase Clock:
        //    - Walking / Jogging: phase-locked 1:1 to UFPSFootstepAudioComponent (or exact 1.07..1.25 Hz fallback)
        //    - Sprint Tier 1: exact MW19 1.50 Hz (0.667 s/cycle)
        //    - Sprint Tier 2: exact MW19 1.40 Hz (0.714 s/cycle -> weighty, never frantic!)
        if (bMoving)
        {
            if (bHasExternalFootstepPhase && SprintBlend < 0.35f)
            {
                StridePhaseRad = ExternalFootstepPhaseRad;
            }
            else
            {
                const float WalkHz   = FMath::Lerp(1.06f, 1.24f, JogBlend) * FMath::Clamp(Speed2D / FMath::Max(1.f, FMath::Lerp(195.f, WalkSpeedRef, JogBlend)), 0.65f, 1.20f);
                const float SprintHz = FMath::Lerp(1.50f, 1.40f, SuperSprintBlend) * FMath::Clamp(Speed2D / FMath::Max(1.f, SprintSpeedRef), 0.78f, 1.15f);
                const float EffHz    = FMath::Lerp(WalkHz, SprintHz, SprintBlend);
                StridePhaseRad = FMath::Fmod(StridePhaseRad + UE_TWO_PI * EffHz * Dt, UE_TWO_PI);
            }
        }
        const float P = StridePhaseRad;

        // 3. Evaluate the 4 COD MW19 Harmonic Motion Profiles (derived from M4A1_MW19_R8 FFT!)
        // 3A. Slow Walk / Crouch (refined 1x/2x figure-8)
        const FVector WalkLoc(
            0.36f * HarmCos(P, 2, -97.f),
            0.68f * HarmCos(P, 1, -37.f),
            0.42f * HarmCos(P, 2, -59.f) + 0.08f * HarmCos(P, 1, -43.f));
        const FRotator WalkRot(
            0.45f * HarmCos(P, 2, +59.f),
            0.88f * HarmCos(P, 1, +67.f),
            0.55f * HarmCos(P, 1, +27.f) + 0.48f * HarmCos(P, 2, +83.f));

        // 3B. Normal Walk / Jog (337.5 cm/s — authentic COD MW19 jog_loop harmonic signature, wrist-safe for vertical rod!)
        const FVector JogMeanLoc(0.15f, -0.35f, -1.10f);
        const FRotator JogMeanRot(-1.0f, -1.8f, -4.5f);
        const FVector JogLoc = JogMeanLoc + FVector(
            1.05f * HarmCos(P, 1, +91.f),
            0.85f * HarmCos(P, 1, +100.f) + 0.14f * HarmCos(P, 2, -20.f),
            0.18f * HarmCos(P, 1, +33.f)  + 0.65f * HarmCos(P, 2, -125.f) + 0.08f * HarmCos(P, 4, 0.f));
        const FRotator JogRot = JogMeanRot + FRotator(
            0.85f * HarmCos(P, 1, -99.f)  + 0.55f * HarmCos(P, 2, +155.f),
            1.80f * HarmCos(P, 1, +88.f)  + 0.16f * HarmCos(P, 3, +85.f),
            2.40f * HarmCos(P, 1, +7.f)   + 0.60f * HarmCos(P, 2, +123.f));

        // 3C. Sprint Tier 1 — Athletic Single-Hand Angler Sprint (1.50 Hz, ergonomic wrist-safe tilt without rifle shaft-twist!)
        //     Pulls hand slightly closer (Reach <= 0.86, zero arm hyper-extension) & eliminates excessive shaft-spinning Yaw/Roll
        //     that previously broke right wrist to 47 deg (`FishingCabin-R81`: right wrist stays <= 5.1 deg across full 360 deg stride!)
        const FVector SprintMeanLoc(-1.8f, -2.2f, -2.2f);
        const FRotator SprintMeanRot(-10.5f, -5.5f, -12.5f);
        const FVector SprintLoc = SprintMeanLoc + FVector(
            2.10f * HarmCos(P, 1, +94.f)  + 0.14f * HarmCos(P, 2, -160.f),
            1.35f * HarmCos(P, 1, +94.f)  + 0.25f * HarmCos(P, 2, -24.f),
            1.15f * HarmCos(P, 1, +84.f)  + 1.10f * HarmCos(P, 2, -127.f));
        const FRotator SprintRot = SprintMeanRot + FRotator(
            3.40f * HarmCos(P, 1, -124.f) + 0.40f * HarmCos(P, 2, +150.f),
            3.10f * HarmCos(P, 1, +82.f)  + 0.35f * HarmCos(P, 3, +91.f),
            4.40f * HarmCos(P, 1, +9.f)   + 1.10f * HarmCos(P, 2, +125.f) + 0.30f * HarmCos(P, 3, +157.f));

        // 3D. Sprint Tier 2 — Sustained High-Ready Tactical Angler Sprint (1.40 Hz, weighty & wrist-neutral!)
        //     Lifts bamboo rod cleanly upright-canted while keeping arm tucked comfortably (Reach <= 0.83, wrist <= 3.5 deg!)
        const FVector SuperMeanLoc(-2.0f, 1.2f, 2.6f);
        const FRotator SuperMeanRot(11.0f, -4.5f, 4.0f);
        const FVector SuperLoc = SuperMeanLoc + FVector(
            1.90f * HarmCos(P, 1, -34.f)  + 0.20f * HarmCos(P, 2, +118.f),
            2.20f * HarmCos(P, 1, +79.f)  + 0.32f * HarmCos(P, 2, -114.f),
            0.65f * HarmCos(P, 1, 0.f)    + 1.40f * HarmCos(P, 2, +173.f));
        const FRotator SuperRot = SuperMeanRot + FRotator(
            4.60f * HarmCos(P, 1, -38.f)  + 0.75f * HarmCos(P, 2, +138.f),
            3.20f * HarmCos(P, 1, +96.f)  + 0.50f * HarmCos(P, 2, -146.f) + 0.35f * HarmCos(P, 3, +95.f),
            4.10f * HarmCos(P, 1, -74.f)  + 0.60f * HarmCos(P, 2, +29.f)  + 0.35f * HarmCos(P, 3, -91.f));

        // Blend Walk -> Jog -> Sprint Tier 1 -> Sprint Tier 2 seamlessly!
        const float CrouchGain = bCrouched ? 0.62f : 1.0f;
        const FVector BaseMoveLoc  = FMath::Lerp(WalkLoc, JogLoc, JogBlend) * (MoveBlend * CrouchGain);
        const FRotator BaseMoveRot = FMath::Lerp(WalkRot, JogRot, JogBlend) * (MoveBlend * CrouchGain);

        const float SmoothSuper = FMath::SmoothStep(0.f, 1.f, SuperSprintBlend);
        const FVector AnySprintLoc  = FMath::Lerp(SprintLoc, SuperLoc, SmoothSuper);
        const FRotator AnySprintRot = FMath::Lerp(SprintRot, SuperRot, SmoothSuper);

        const float SmoothSprint = FMath::SmoothStep(0.f, 1.f, SprintBlend);
        FVector FinalLoc  = FMath::Lerp(BaseMoveLoc, AnySprintLoc, SmoothSprint);
        FRotator FinalRot = FMath::Lerp(BaseMoveRot, AnySprintRot, SmoothSprint);

        // 4. Calm Idle Respiratory Figure-8 (fades cleanly to zero while moving/acting)
        const float BreathW = FMath::Clamp(1.f - MoveBlend, 0.f, 1.f) * (bSuppressForAction ? 0.25f : 1.f);
        const float Bx = FMath::Sin(IdleClock * 1.72f);
        const float By = FMath::Sin(IdleClock * 1.96f + 0.55f);
        FinalLoc += FVector(0.22f * FMath::Cos(IdleClock * 1.72f), 0.34f * Bx, 0.44f * By) * BreathW;
        FinalRot += FRotator(0.55f * By, 0.32f * Bx, 0.40f * Bx) * BreathW;

        // 5. COD MW19 2nd-Order Acceleration Lag Spring + Strafe Banking + Mouse Look-Turn Sway
        const FRotator ViewYawOnly(0.f, ViewRotation.Yaw, 0.f);
        const FVector LocalVel = ViewYawOnly.UnrotateVector(WorldVelocity);
        const float TargetSide = (bMoving) ? FMath::Clamp(float(LocalVel.Y) / FMath::Max(WalkSpeedRef, 1.f), -1.f, 1.f) : 0.f;
        SideAlpha = FMath::Lerp(SideAlpha, TargetSide, Follow(10.f));

        LaggedWorldVel = FMath::Lerp(LaggedWorldVel, WorldVelocity, Follow(7.5f));
        const FVector VelLag = ViewYawOnly.UnrotateVector(LaggedWorldVel - WorldVelocity);

        FVector InertiaLocTarget = FVector::ZeroVector;
        FVector InertiaRotTarget = FVector::ZeroVector;
        if (bGrounded && !bSuppressForAction)
        {
            InertiaLocTarget = FVector(
                FMath::Clamp(float(VelLag.X) * 0.0055f, -1.8f, 1.8f),
                FMath::Clamp(float(VelLag.Y) * 0.0045f, -1.4f, 1.4f) - SideAlpha * 1.25f,
                0.f);
            InertiaRotTarget = FVector(
                FMath::Clamp(-float(VelLag.X) * 0.0075f, -2.2f, 2.2f),
                FMath::Clamp( float(VelLag.Y) * 0.0065f, -2.0f, 2.0f),
                -SideAlpha * 4.2f);
        }
        InertiaLoc -= InertiaLocTarget;
        AdvanceDampedSpring(InertiaLoc, InertiaLocVel, 220.f, 27.f, Dt);
        InertiaLoc += InertiaLocTarget;
        InertiaRot -= InertiaRotTarget;
        AdvanceDampedSpring(InertiaRot, InertiaRotVel, 260.f, 29.f, Dt);
        InertiaRot += InertiaRotTarget;

        // Smooth camera look-turn lag sway (capped so rapid flicks never break right wrist!)
        const float YawRateDegS   = FMath::Clamp(FMath::FindDeltaAngleDegrees(PrevViewRot.Yaw,   ViewRotation.Yaw)   / Dt, -240.f, 240.f);
        const float PitchRateDegS = FMath::Clamp(FMath::FindDeltaAngleDegrees(PrevViewRot.Pitch, ViewRotation.Pitch) / Dt, -180.f, 180.f);
        PrevViewRot = ViewRotation;
        const FVector TargetLookSway = bSuppressForAction
            ? FVector::ZeroVector
            : FVector(
                FMath::Clamp(PitchRateDegS * 0.0085f, -1.6f, 1.6f),
                FMath::Clamp(-YawRateDegS  * 0.0110f, -2.4f, 2.4f),
                FMath::Clamp(-YawRateDegS  * 0.0140f, -2.8f, 2.8f));
        LookSwayRot = FMath::Lerp(LookSwayRot, TargetLookSway, Follow(11.f));

        // 6. Airborne Float + Crisp Damped Landing Impact Shock!
        if (bGrounded && !bWasGrounded)
        {
            const float ImpactFrac = FMath::Clamp(-PrevVerticalVel / 620.f, 0.f, 1.5f);
            LandingDipVel -= ImpactFrac * 28.f;
            Out.LandingImpulsePitchVel = ImpactFrac * 240.f;
        }
        bWasGrounded = bGrounded;
        PrevVerticalVel = float(WorldVelocity.Z);
        const float AirFloatZ = (!bGrounded && !bSuppressForAction) ? FMath::Clamp(-float(WorldVelocity.Z) * 0.0045f, -1.8f, 2.2f) : 0.f;
        const float LandAcc = -165.f * LandingDipCm - 19.f * LandingDipVel;
        LandingDipVel += LandAcc * Dt;
        LandingDipCm = FMath::Clamp(LandingDipCm + LandingDipVel * Dt, -3.2f, 1.6f);

        FinalLoc += InertiaLoc + FVector(0.f, 0.f, LandingDipCm + AirFloatZ);
        FinalRot += FRotator(
            float(InertiaRot.X + LookSwayRot.X) + LandingDipCm * 1.4f,
            float(InertiaRot.Y + LookSwayRot.Y),
            float(InertiaRot.Z + LookSwayRot.Z));

        // 7. Right-Elbow Tracking: zero conflicting offset (FishingVisuals tracks EStar at 0.86..0.94 directly!)
        Out.RightElbowPoleBiasCm = FVector::ZeroVector;

        // Subtle backward bamboo wind-drag bend while sprinting (5.25 m/s airflow across 2.3m bamboo!)
        Out.AeroDragPitchDeg = FMath::Lerp(0.f, FMath::Lerp(-5.5f, -9.5f, SmoothSuper), SmoothSprint)
                             - 1.8f * MoveBlend * (1.f - SmoothSprint);

        Out.RodLocOffsetCm   = FinalLoc;
        Out.RodRotOffsetDeg  = FinalRot;
        Out.MoveBlend        = MoveBlend;
        Out.SprintBlend      = SprintBlend;
        Out.SuperSprintBlend = SuperSprintBlend;
        Out.StridePhaseRad   = StridePhaseRad;
        return Out;
    }
};
