#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "ForemanWhipAnimInstance.generated.h"

/** Native C++ AnimInstance driving the continuous 14-bone SK_ForemanWhip bullwhip via a
 *  real-time World-Space XPBD Soft-Rope Solver (8 substeps/frame, 6 distance iterations/substep)
 *  combined with exact 0.000-deg-twist Bishop Parallel-Transport skinning:
 *  - Idle/Walk/Howl/Hit/Stagger: genuine supple leather drape under -980 cm/s^2 gravity, real fist
 *    inertia & sway, floor contact friction (coils softly on ground), and Foreman torso/leg clearance.
 *  - Active Whip Strike (0..1.05s): seamless continuous XPBD rope motion — inertia streams the whip
 *    into a wide trailing C-loop on windup, a supersonic traveling wave snaps the braided leather
 *    razor-straight toward the locked target at ContactTime (0.45s), then releases naturally into
 *    free soft-rope rebound and floor drape (ZERO rigid-stick stiffness, ZERO Physics<->Anim pop!).
 *  - On Death (DropWhipWithPhysics): hands off the live draped pose straight into Chaos ragdoll.
 */
UCLASS(Transient)
class FPSGAME_API UForemanWhipAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="ForemanWhip")
    void SetStrikeState(bool bInActive, float InTime, float InDuration, float InContactTime,
                        const FVector& InLocalAimDir, float InDesiredReachCm);

    /** Feeds live Foreman world context (floor height + body capsule) to the XPBD soft-rope solver. */
    UFUNCTION(BlueprintCallable, Category="ForemanWhip")
    void SetRopeEnvironment(float InFloorZ, const FVector& InBodyCenter, float InBodyHalfHeight,
                            float InBodyRadius, const FVector& InWorldAimDir);

    /** Forces immediate XPBD relaxation + bone refresh (used by headless D3D12 verification). */
    UFUNCTION(BlueprintCallable, Category="ForemanWhip")
    void ForceRefreshWhipPose();

    /** Runs N deterministic XPBD relaxation steps (0.016s each) so still captures show settled soft-rope drape/S-loop. */
    UFUNCTION(BlueprintCallable, Category="ForemanWhip")
    void StepRopeForPreview(int32 NumFrames = 24, float StepDt = 0.016f);

    bool bStrikeActive = false;
    float StrikeTime = 0.f;
    float StrikeDuration = 1.05f;
    float StrikeContactTime = 0.45f;
    /** Target strike direction in WhipMesh component space (fallback if WorldAimDir not set). */
    FVector LocalAimDir = FVector::UpVector;
    /** Target strike direction in world space for the XPBD supersonic crack wave. */
    FVector WorldAimDir = FVector::ZeroVector;
    float DesiredReachCm = 380.f;

    /** World environment constraints for soft floor coiling and zero torso clipping. */
    bool bHasEnvironment = false;
    float FloorZ = 0.f;
    FVector BodyCenter = FVector::ZeroVector;
    float BodyHalfHeight = 115.f;
    float BodyRadius = 46.f;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
