#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "DungeonHangingSway.generated.h"

class UStaticMeshComponent;

/**
 * Client-only damped-pendulum sway for hanging dungeon props (iron chains, bells on cords).
 *
 * Each registered UStaticMeshComponent must have its pivot (0,0,0) at the hanging point; the component then
 * rotates it around that pivot:
 *   - Calm air: barely perceptible breathing (~0.5..1 deg).
 *   - Wind / rain / storm: driven live by UFluidPresentationSubsystem::WindWithGustAt + AFPSWeatherManager
 *     (EffectiveRainIntensity, Storm state) -> gentle gusting swing plus raindrop micro-taps, hard-capped by MaxTiltDeg.
 *   - Collision: any pawn whose capsule brushes a hanging part injects a velocity-weighted impulse
 *     (direct touch gives a crisp knock even when walking slowly); AddImpulseAtLocation() lets other systems
 *     (projectiles, explosions) knock parts too.
 *
 * Multiplayer & performance: never ticks on NM_DedicatedServer (pure presentation, 0 bandwidth); the 0.5 s range timer
 * wakes ticking only within ~30 m of the local view (45 Hz near, 15 Hz mid) and snaps parts back to rest when idle.
 * Swaying parts should keep CastShadow off so per-frame motion never invalidates VSM pages.
 */
UCLASS(ClassGroup=(Dungeon), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UDungeonHangingSwayComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UDungeonHangingSwayComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;

	/** Registers a hanging part (pivot = hanging point). LengthCm drives the natural pendulum frequency and brush reach. */
	void AddHangingPart(UStaticMeshComponent* Part, float LengthCm, float MaxTiltDeg = 9.f, float RadiusCm = 8.f);
	void ClearHangingParts();

	/** External knock (e.g. bullet / blast near the chains). Strength ~1 = firm shove. */
	void AddImpulseAtLocation(const FVector& WorldPos, const FVector& WorldDir, float Strength, float RadiusCm = 90.f);

private:
	struct FPart
	{
		TWeakObjectPtr<UStaticMeshComponent> Comp;
		FQuat RestRelRot = FQuat::Identity;
		float LengthCm = 60.f;
		float RadiusCm = 8.f;
		float MaxTiltRad = 0.16f;
		float Omega = 4.5f;
		float Phase = 0.f;
		float Pitch = 0.f, PitchVel = 0.f;
		float Roll = 0.f, RollVel = 0.f;
		float Yaw = 0.f, YawVel = 0.f;
		float TargetPitch = 0.f, TargetRoll = 0.f, TargetYaw = 0.f;
	};

	void RefreshRange();
	void ResetToRest();
	void StepPhysics(float DeltaTime);
	FQuat WorldRestQuat(const FPart& P) const;

	TArray<FPart> Parts;
	FTimerHandle RangeTimer;
	float WindClock = 0.f;
	float DistanceWeight = 0.f;
	bool bNear = false;
};
