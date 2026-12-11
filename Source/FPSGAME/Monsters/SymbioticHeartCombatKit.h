#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SymbioticHeartCombatKit.generated.h"

class ASymbioticHeartBoss;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ESymbioticStoneBurstMode : uint8
{
	AwakeningPedestalShed = 0, // Altar sheds lower basalt stone pedestal upon Boss awakening
	DeathCollapseShatter  = 1, // Boss chest collar & sapphire crown shatter on cardiac rupture (Death t=0.72 s)
	MeteorImpactShatter   = 2, // Falling Crystal Meteor shatters into tumbling basalt & crystal rubble
};

/**
 * Client-only Chaos rigid-body stone-shedding & shatter burst spawner for 「共生心脏」:
 * Reuses bespoke Non-Nanite convex-hulled `SM_SymbioticHeart_BasaltChunk_01..03` + sapphire crystal shards
 * via `ABlueCrystalDeathShard` rigid bodies, particle shatter bursts, camera shake, and spatial audio.
 * Zero allocation / zero tick on `NM_DedicatedServer`.
 */
UCLASS(Transient)
class FPSGAME_API ASymbioticStoneShedBurstVFX : public AActor
{
	GENERATED_BODY()

public:
	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Spawns unconstrained Chaos rigid-body basalt chunks + crystal shards locally on client / listen server. */
	static void SpawnBurstLocal(
		UWorld* World,
		const FVector& Origin,
		ESymbioticStoneBurstMode Mode,
		float ScaleMultiplier = 1.0f);

	/** Spawns all 8 bespoke split Boss body/crown/heart/miner/bone-leg Chaos rigid-body pieces directly from
	 *  their exact live skeletal bone world transforms + 16 sapphire crystal shards + 10 fractured basalt chunks,
	 *  scattering naturally across the cavern floor with real gravity & zero floating welded corpses! */
	static void SpawnDeathModelSplitLocal(
		UWorld* World,
		const USkeletalMeshComponent* BossMesh,
		const FVector& FallbackGroundOrigin);
};

/**
 * Client-only 360-degree expanding crimson-sapphire cardiac shockwave ring emitted every 0.50 s
 * during Boss Attack #3 「心脏共振 (HeartResonance)」 (zero overhead on `NM_DedicatedServer`).
 */
UCLASS(Transient)
class FPSGAME_API ASymbioticHeartResonanceWaveVFX : public AActor
{
	GENERATED_BODY()

public:
	ASymbioticHeartResonanceWaveVFX();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);
	static void SpawnPulseLocal(UWorld* World, const FVector& Origin, float MaxRadiusCm = 680.f, int32 PulseIndex = 0);

	virtual void Tick(float DeltaSeconds) override;

private:
	void InitPulse(const FVector& Origin, float InMaxRadiusCm, int32 PulseIndex);

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> WavePlane;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> WaveMID;
	UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;

	float Elapsed = 0.f;
	float Duration = 0.48f;
	float StartRadius = 80.f;
	float EndRadius = 680.f;
};

/**
 * Replicated Falling Magic Crystal Meteor (`SM_SymbioticHeart_CrystalMeteor`) for Boss Attack #2 「魔晶落石攻击」:
 * - Spawned in 3 cascading waves spaced 0.50 s apart, each wave lead-predicted via `MonsterSpellAim::PredictTargetPosition`.
 * - Displays pulsing sapphire-crimson ground warning ring (`Radius = 175 cm`) while the sculpted basalt-and-sapphire
 *   meteor accelerates non-linearly from +680 cm overhead down into the cavern floor over `FallSeconds` (0.62 s).
 * - On impact: deals `UStatusMagicDamage`, inflicts **2.0 s Stun** (`AddStun(2.0f)`), stacks **+2 stacks of 15.0 s
 *   Magic Vulnerability** (`AddMagicVulnerabilityUncapped(2, 15.0f)`), shatters into tumbling Chaos debris, and
 *   notifies `ASymbioticHeartBoss::NotifyMeteorStunnedTarget` so the Boss can chain straight into Grab Attack!
 */
UCLASS(Transient)
class FPSGAME_API ASymbioticCrystalMeteor : public AActor
{
	GENERATED_BODY()

public:
	ASymbioticCrystalMeteor();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Authority: configures & arms the meteor right after spawn.
	 *  @param bInShowIndividualSigil  Pass false when owned by ASymbioticMeteorBarrage so one unified 280 cm magic circle displays cleanly! */
	void ArmMeteor(
		APawn* InOwnerBoss,
		const FVector& InImpactPoint,
		const FVector& InImpactNormal,
		float InFallSeconds = 0.62f,
		float InImpactRadiusCm = 280.f,
		float InBaseMagicDamage = 48.f,
		float InStunSeconds = 1.5f,
		int32 InMagicVulnStacks = 2,
		float InMagicVulnDuration = 15.0f,
		bool bInShowIndividualSigil = true);

private:
	UFUNCTION()
	void OnRep_Impacted();

	void InitVisualsLocal();
	void UpdateFallingVisualsLocal(float Progress01, float DeltaSeconds);
	void DetonateAuthority();
	void PresentImpactLocal();

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> MeteorMesh;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> WarningRingMesh;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> WarningRingMID;
	UPROPERTY() TObjectPtr<UPointLightComponent> ImpactGlowLight;

	UPROPERTY(Replicated)
	FVector_NetQuantize ImpactPoint = FVector::ZeroVector;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal ImpactNormal = FVector::UpVector;

	UPROPERTY(Replicated)
	float FallSeconds = 0.62f;

	UPROPERTY(Replicated)
	float ImpactRadiusCm = 280.f;

	UPROPERTY(Replicated)
	float StartHeightCm = 680.f;

	UPROPERTY(Replicated)
	bool bShowIndividualSigil = true;

	UPROPERTY(ReplicatedUsing = OnRep_Impacted)
	bool bImpacted = false;

	TWeakObjectPtr<APawn> OwnerBoss;
	float BaseMagicDamage = 48.f;
	float StunSeconds = 1.5f;
	int32 MagicVulnStacks = 2;
	float MagicVulnDuration = 15.0f;
	float Elapsed = 0.f;
	float SpinYawDeg = 0.f;
	float SpinPitchDeg = 0.f;
	bool bVisualsInit = false;
	bool bImpactPresented = false;
};

/**
 * Replicated Crystal Meteor 3-Wave Barrage & Ground Tracking Magic Circle (`M_SymbioticHeart_MeteorSigil`, Radius 280 cm):
 * - Spawns at exact t = 0.00 s when Boss raises trembling arms for the 1.25 s chant.
 * - Actively tracks the player's ground position for the first 1.00 s, then LOCKS PERMANENTLY at t = 1.00 s
 *   (exact 0.25 s before Wave 1 spawns at t = 1.25 s!), flashing a bright crimson-lavender lock-on surge.
 * - Drops all 3 consecutive ASymbioticCrystalMeteor waves (t = 1.25, 1.75, 2.25 s; 0.50 s intervals) straight onto
 *   that EXACT locked location (`Radius = 280 cm`), keeping the unified ground magic circle pulsing until Wave 3 lands!
 */
UCLASS(Transient)
class FPSGAME_API ASymbioticMeteorBarrage : public AActor
{
	GENERATED_BODY()

public:
	ASymbioticMeteorBarrage();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	void ConfigureAndStart(
		APawn* InOwnerBoss,
		APawn* InTarget,
		float InCastDurationSeconds = 1.25f,
		float InLockBeforeSpawnSeconds = 0.25f,
		float InWaveIntervalSeconds = 0.50f,
		float InFallSeconds = 0.62f,
		float InImpactRadiusCm = 280.f,
		float InBaseMagicDamage = 48.f,
		float InStunSeconds = 1.5f,
		int32 InMagicVulnStacks = 2,
		float InMagicVulnDuration = 15.0f);

	/** Cancels barrage cleanly if Boss dies before the first meteor launches. */
	void CancelBeforeLaunch();

private:
	UFUNCTION()
	void OnRep_State();

	void InitVisualsLocal();
	void SnapToFloor(const FVector& QueryXY, FVector& OutGroundPoint, FVector& OutGroundNormal) const;
	void SpawnLockedWaveAuthority(int32 WaveIdx);

	UPROPERTY() TObjectPtr<USceneComponent> Root;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> SigilMesh;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SigilMID;

	UPROPERTY(Replicated)
	FVector_NetQuantize CurrentGroundPos = FVector::ZeroVector;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal CurrentGroundNormal = FVector::UpVector;

	UPROPERTY(Replicated)
	float ImpactRadiusCm = 280.f;

	UPROPERTY(Replicated)
	float CastDurationSeconds = 1.25f;

	UPROPERTY(Replicated)
	float LockTimeSeconds = 1.00f;

	UPROPERTY(Replicated)
	float WaveIntervalSeconds = 0.50f;

	UPROPERTY(Replicated)
	float FallSeconds = 0.62f;

	UPROPERTY(ReplicatedUsing = OnRep_State)
	bool bPositionLocked = false;

	UPROPERTY(ReplicatedUsing = OnRep_State)
	bool bFinished = false;

	UPROPERTY(ReplicatedUsing = OnRep_State)
	bool bCancelled = false;

	UPROPERTY(ReplicatedUsing = OnRep_State)
	uint8 PulseFlashSerial = 0;

	TWeakObjectPtr<APawn> OwnerBoss;
	TWeakObjectPtr<APawn> TargetPawn;
	float BaseMagicDamage = 48.f;
	float StunSeconds = 1.5f;
	int32 MagicVulnStacks = 2;
	float MagicVulnDuration = 15.0f;

	float Elapsed = 0.f;
	int32 WavesSpawned = 0;
	float LocalFade = 0.f;
	float LocalPulseFlash = 0.f;
	uint8 LastSeenPulseSerial = 0;
	bool bVisualsInit = false;
	FVector SmoothedVisualGroundPos = FVector::ZeroVector;
	bool bHasSmoothedVisualPos = false;
};
