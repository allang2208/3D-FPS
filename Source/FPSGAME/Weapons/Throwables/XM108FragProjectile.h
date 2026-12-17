#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ThrowableTypes.h"
#include "XM108FragProjectile.generated.h"

class APawn;
class USceneComponent;
class UStaticMeshComponent;
class USoundBase;

/**
 * Server-authoritative replicated ballistic throwable projectile (XM-108 Frag, M-440 Incendiary, M-84X Stun).
 * - Swept parabolic flight with realistic floor/wall bounce, spin, rolling decay, and replicated bounce clink SFX.
 * - Carries remaining live cook fuse seamlessly from 1P hand cooking.
 * - Registers with UExplosiveWarningSubsystem for HUD grenade danger indicators (unregisters cleanly on detonation).
 * - XM-108 Frag: cover-occluded radial Magic Damage blast + heavy Impact toughness break + monster/player knockback + crater.
 * - M-440 Incendiary: hard-surface impact detonation + initial Thermite Fire Magic burst + persistent 7.0s hard-surface fire-zone DoT.
 * - M-84X Stun: 1.80s bounce-capable flash-bang stun (3.0s base stun; +1.0s = 4.0s vs monsters with EMonsterTrait::Humanoid).
 * - Detonation replicates to all clients to spawn client-only AXM108ExplosionFX / AM440IncendiaryFX / AM84XStunFX (zero Dedicated Server VFX cost).
 */
UCLASS(NotBlueprintable)
class FPSGAME_API AXM108FragProjectile : public AActor
{
	GENERATED_BODY()

public:
	AXM108FragProjectile();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server-only launch initialization. */
	void LaunchAuthoritative(
		APawn* InThrower,
		const FVector& StartLocation,
		const FVector& InitialVelocity,
		float InRemainingFuseSeconds,
		float InBlastRadiusCm,
		float InCenterDamage,
		float InEdgeDamageScale,
		EThrowableKind InKind = EThrowableKind::Frag,
		float InBurnDurationSeconds = 0.f,
		float InBurnTickDamage = 0.f,
		float InBurnTickInterval = 0.5f);

	bool IsSpent() const { return bDetonated != 0; }
	bool IsArmed() const { return bDetonated == 0; }
	float GetBlastRadius() const { return BlastRadiusCm; }
	EThrowableKind GetThrowableKind() const { return static_cast<EThrowableKind>(ThrowableKind); }
	float FuseRemaining() const;
	float FuseProgress() const;
	bool ExposureTo(const APawn* TargetPawn, float& OutDistance) const;

protected:
	UFUNCTION()
	void OnRep_ThrowableKind();

	UFUNCTION()
	void OnRep_Detonated();

	UFUNCTION()
	void OnRep_BounceCount();

private:
	void RefreshGrenadeMesh();
	void ServerStepBallistics(float DeltaSeconds);
	void ServerDetonate(const FVector& InDetonatePoint, const FVector& InNormal);
	void ApplyAuthoritativeBlastDamage(const FVector& Origin);
	void ApplyAuthoritativeIncendiaryPulse(const FVector& Origin, const FVector& Normal, bool bInitialBurst);
	void ApplyAuthoritativeStunBlast(const FVector& Origin);
	void PresentDetonationLocal();

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> GrenadeMesh;

	UPROPERTY(Replicated)
	TObjectPtr<APawn> Thrower;

	UPROPERTY(ReplicatedUsing = OnRep_ThrowableKind)
	uint8 ThrowableKind = 0;

	UPROPERTY(Replicated)
	float BlastRadiusCm = 680.f;

	UPROPERTY(Replicated)
	float TotalFuseSeconds = 3.5f;

	UPROPERTY(Replicated)
	float BurnDurationSeconds = 0.f;

	UPROPERTY(Replicated)
	double SpawnServerTime = 0.0;

	UPROPERTY(Replicated)
	double DetonateServerTime = 0.0;

	UPROPERTY(Replicated)
	double DetonatedAtServerTime = 0.0;

	UPROPERTY(Replicated)
	FVector_NetQuantize IgnitionPoint = FVector::ZeroVector;

	UPROPERTY(Replicated)
	FVector_NetQuantize DetonatePoint = FVector::ZeroVector;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal DetonateNormal = FVector::UpVector;

	UPROPERTY(Replicated)
	uint8 bHasGroundedFireZone = 1;

	UPROPERTY(ReplicatedUsing = OnRep_Detonated)
	uint8 bDetonated = 0;

	UPROPERTY(Replicated)
	FVector_NetQuantize LastBouncePoint = FVector::ZeroVector;

	UPROPERTY(Replicated)
	float LastBounceSpeed = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_BounceCount)
	uint8 BounceCount = 0;

	// Server-only authoritative ballistics & combat params
	FVector Velocity = FVector::ZeroVector;
	FVector SpinAxis = FVector(0.f, 1.f, 0.f);
	float SpinDegPerSec = 540.f;
	float CenterDamage = 260.f;
	float EdgeDamageScale = 0.28f;
	float BurnTickDamage = 63.f;
	float BurnTickInterval = 0.50f;
	float BurnElapsed = 0.f;
	float BurnTickAccum = 0.f;
	FVector LastFloorNormal = FVector::UpVector;
	bool bAtRest = false;

	// Client-only presentation guards
	bool bDetonationPresented = false;
	uint8 LastPresentedBounceCount = 0;
};
