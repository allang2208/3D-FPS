#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "WitchProjectile.h"
#include "LanternHuskArcaneOrb.generated.h"

class APawn;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USceneComponent;
class UStaticMeshComponent;
struct FHuskOrbAudio;

/** Magic ranged damage type for LanternHusk's head-launched blue arcane orb (inherits IsMagic + UEnemyRangedDamage). */
UCLASS()
class FPSGAME_API ULanternHuskArcaneDamage : public UWitchMagicDamage
{
	GENERATED_BODY()
};

/**
 * Cold-blue arcane energy orb fired from ALanternHuskMonster's lantern-cage head socket.
 * - Server-authoritative swept flight, obstacle/IceWall check, hostile magic damage, and 5.0s Slow debuff.
 * - Client-only glowing crystal sphere + soft non-shadow blue glow + icy shatter impact VFX/SFX (0 dedicated server cost).
 */
UCLASS()
class FPSGAME_API ALanternHuskArcaneOrb : public AActor
{
	GENERATED_BODY()

public:
	ALanternHuskArcaneOrb();

	virtual void PostInitializeComponents() override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server-only launch initializer. */
	void Launch(
		APawn* InShooter,
		const FVector& InDirection,
		float InSpeedCMPerSec,
		float InMagicDamage,
		float InSlowSeconds = 5.0f,
		float InSlowPercent = 0.40f);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "LanternHusk|Projectile")
	TObjectPtr<USceneComponent> OrbRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "LanternHusk|Projectile")
	TObjectPtr<UStaticMeshComponent> OuterShellMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "LanternHusk|Projectile")
	TObjectPtr<UStaticMeshComponent> InnerCoreMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "LanternHusk|Projectile")
	TObjectPtr<UPointLightComponent> OrbLight;

protected:
	UFUNCTION(NetMulticast, Unreliable)
	void MulticastDetonate(FVector_NetQuantize ImpactPoint, FVector_NetQuantizeNormal ImpactNormal, bool bHuskSoundRelayed);

private:
	// Initial-only identity survives an unresolved owner NetGUID or caster death.
	UPROPERTY(Replicated)
	double HuskLaunchedAt = -1.;
	TSharedPtr<FHuskOrbAudio> HuskFlight;
	void PlayOrphanImpact(const FVector& Point);
	void UpdateHuskFlight();
	void StopHuskFlight();

	void SettleImpact(const FVector& Point, const FVector& Normal, AActor* DirectHitActor, const FHitResult* DirectHit);
	void ApplyOrbEffectToPawn(APawn* Victim, const FVector& ImpactPoint, const FVector& ImpactNormal, const FHitResult* DirectHit);

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal LaunchDir = FVector::ForwardVector;

	UPROPERTY(Replicated)
	float FlightSpeed = 1150.f;

	TWeakObjectPtr<APawn> Shooter;
	float MagicDamage = 34.f;
	float SlowSeconds = 5.0f;
	float SlowPercent = 0.40f;
	float HitRadius = 24.f;
	float SplashRadius = 95.f;
	float ElapsedSeconds = 0.f;
	float MaxLifetime = 3.2f;
	bool bLaunched = false;
	bool bDetonated = false;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ShellMID;
};
