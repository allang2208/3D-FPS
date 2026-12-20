#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ForestHangingFishSway.generated.h"

class AForestVillageRegion;
class UStaticMeshComponent;

/**
 * Client-side physical pendulum & wind/rain/player-proximity wake simulator for
 * hanging salted River Trout (`FishingCamp.HungFish`) on the Fishing Cabin M4 Drying Rack.
 *
 * Physics model (per hanging fish, pivoting strictly around (0,0,0) = forged S-hook eye saddle):
 *   - 2-DOF damped harmonic pendulum (Pitch / Roll) + torsional hanging-rope Yaw twist.
 *   - Coupled live to `UFluidPresentationSubsystem::WindWithGustAt` and `AFPSWeatherManager`
 *     (`GetEffectiveRainIntensity` / `Storm` state): subtle lakeside breeze in calm weather,
 *     lively gusting sway & raindrop micro-impulses during rain/storms.
 *   - Player & NPC proximity wake/brush impulse: any pawn moving within 160 cm injects a
 *     velocity-weighted tangential & radial torque impulse so fish gently swing when brushed.
 *
 * Multiplayer & Performance:
 *   - Pure client-side presentation (never instantiated on `NM_DedicatedServer`, 0 bandwidth).
 *   - Disables VSM shadow casting on swaying fish components (per `SmithSignMotion` guardrail)
 *     so per-frame wind motion never invalidates Virtual Shadow Map pages.
 *   - Distance-adaptive tick rate (30/60 Hz < 18 m, 12 Hz 18..38 m, fully idle > 40 m).
 */
UCLASS(ClassGroup=(WorldGeneration), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UForestHangingFishSwayComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UForestHangingFishSwayComponent();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;

    /** Deterministic QA/Editor helper: binds visible hung fish and runs simulated storm + brush test. */
    int32 RunDeterministicSwayAudit(float SimRainIntensity, float SimulatedPlayerSpeedCmS, float SimSeconds, float& OutMaxDeflectionDeg);

private:
    struct FHungFishState
    {
        TWeakObjectPtr<UStaticMeshComponent> Comp;
        FQuat RestRelRot = FQuat::Identity;
        float PitchRad = 0.f;
        float PitchVel = 0.f;
        float RollRad = 0.f;
        float RollVel = 0.f;
        float YawTwistRad = 0.f;
        float YawTwistVel = 0.f;
        float NaturalOmega = 4.45f;     // sqrt(g / L_eff) ~ 4.2..4.9 rad/s for ~48 cm hanging fish
        float PhaseOffset = 0.f;
        float TargetPitchRad = 0.f;
        float TargetRollRad = 0.f;
        float TargetYawRad = 0.f;
        float BrushCooldown = 0.f;
    };

    void RefreshBindingsAndRange();
    void DiscoverHungFish(ULevel* CabinLevel);
    void ResetAllToRest();
    void ApplyPose(FHungFishState& State) const;
    void StepPhysics(float DeltaTime, float SimRainOverride, bool bUseOverride, const FVector& SyntheticBrushPos, const FVector& SyntheticBrushVel, bool bUseSyntheticBrush);

    TWeakObjectPtr<AForestVillageRegion> OwnerRegion;
    TArray<FHungFishState> FishStates;
    FTimerHandle RangeTimer;
    float WindSampleClock = 0.f;
    float DistanceWeight = 0.f;
    bool bNearDetail = false;
};
