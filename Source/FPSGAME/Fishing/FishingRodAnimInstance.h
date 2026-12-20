#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "FishingRodAnimInstance.generated.h"

/**
 * Native C++ GPU-SkinCache-safe AnimInstance for `SK_FC_BambooFishingRod`.
 *
 * Evaluates physically grounded 2-mode Euler-Bernoulli split-cane bamboo beam dynamics across
 * `rod_shaft_01..09`:
 *   - Mode 1 (Fundamental tapered cantilever, ~2.15 Hz, supple zeta=0.16): deep flexible J-bend
 *     & wide backcast load arc matching tapered flexural rigidity EI ~ r^4.
 *   - Mode 2 (Higher-harmonic S-curve traveling whip wave, ~4.7 Hz, zeta=0.20): authentic tip lag
 *     during accelerating cast downstroke followed by explosive snap-whip release!
 *   - Live handle angular-acceleration inertial coupling (camera turning, walking, charge & cast whip).
 *   - Smooth 360-deg centerpin spool rotation on `rod_reel_spool`.
 */
UCLASS(Transient)
class FPSGAME_API UFishingRodAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    /** Target quasi-static vertical/forward cantilever arc in degrees (+ = forward/down under load; - = backcast arc). */
    UPROPERTY(Transient) float TargetBendPitchDeg = 0.f;

    /** Target quasi-static lateral bend in degrees (left/right pull load across `rod_shaft_01..09`). */
    UPROPERTY(Transient) float TargetBendYawDeg = 0.f;

    /** High-frequency fish thrash vibration amplitude (0..1) applied to the upper tip segments. */
    UPROPERTY(Transient) float FightTremor01 = 0.f;

    /** Continuous centerpin reel spool rotation rate in deg/s (+ = reeling in, - = drag peeling line out). */
    UPROPERTY(Transient) float ReelSpinRateDegS = 0.f;

    /** Instantaneously injects a 2-mode angular whip impulse (Mode 1 cantilever + Mode 2 S-curve tip snap). */
    void AddWhipImpulse(float PitchImpulseDegS, float YawImpulseDegS, float Mode2PitchImpulseDegS = 0.f, float Mode2YawImpulseDegS = 0.f);

    /** Feeds rod-handle angular velocity (deg/s in rod local pitch/yaw) so acceleration drives organic inertial tip lag & S-curve whip! */
    void FeedHandleAngularVelocity(float PitchVelDegS, float YawVelDegS, float DeltaSeconds);

    /** Immediately snaps bend & S-curve mode to target (used for deterministic QA snapshots). */
    void SnapBendImmediate(float PitchDeg, float YawDeg, float SpoolAngleDeg, float Mode2PitchDeg = 0.f, float Mode2YawDeg = 0.f);

    float GetCurrentBendPitchDeg() const { return CurrentBendPitchDeg; }
    float GetCurrentBendYawDeg() const { return CurrentBendYawDeg; }
    float GetSpoolAngleDeg() const { return SpoolAngleDeg; }

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;

private:
    friend struct FFishingRodAnimProxy;

    float CurrentBendPitchDeg = 0.f;
    float CurrentBendYawDeg = 0.f;

    // Mode 1: Fundamental cantilever whip spring-damper
    float WhipPitchDeg = 0.f;
    float WhipPitchVelDegS = 0.f;
    float WhipYawDeg = 0.f;
    float WhipYawVelDegS = 0.f;

    // Mode 2: 2nd-harmonic S-curve traveling whip wave (butt leads, tip lags -> snaps through!)
    float Mode2PitchDeg = 0.f;
    float Mode2PitchVelDegS = 0.f;
    float Mode2YawDeg = 0.f;
    float Mode2YawVelDegS = 0.f;

    // Handle inertial velocity filter for live angular-acceleration coupling
    float PrevHandlePitchVelDegS = 0.f;
    float PrevHandleYawVelDegS = 0.f;
    bool  bHasPrevHandleVel = false;

    float SpoolAngleDeg = 0.f;
    float TremorClock = 0.f;
};
