#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MagicCrystalConstructAttacks.generated.h"

class APawn;
class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class UParticleSystem;
class UPointLightComponent;
class USceneComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Phase 2 Skill 1 — 「紫晶星阵连射」 (`AConstructPurpleVolleyArray`):
 * - Opens a massive 380 cm royal-amethyst ArcaneCirclesV3 magic circle floating vertically behind
 *   `AMagicCrystalConstructBoss`'s back for 10.0 seconds.
 * - Fires a crystal lance every 250 ms (0.25 s, 40 bolts total) aimed with `MonsterSpellAim::LaunchAim`
 *   ballistic intercept lead prediction (wall-clamped with 1.0x/0.5x/0.0x cover fallback), dealing Magic Damage
 *   (`UStatusMagicDamage`) so it combos naturally with Skill 2's 3-stack Magic Vulnerability.
 * - Zero visual/light/particle/audio cost on `NM_DedicatedServer`.
 */
UCLASS()
class FPSGAME_API AConstructPurpleVolleyArray : public AActor
{
	GENERATED_BODY()

public:
	AConstructPurpleVolleyArray();

	void ConfigureAndStart(
		APawn* InCaster,
		AActor* InTarget,
		float InDurationSeconds = 10.0f,
		float InFireIntervalSeconds = 0.25f,
		float InDamagePerBolt = 20.f,
		float InBoltSpeed = 2450.f);

	void CancelArray();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	struct FActiveBolt
	{
		uint16 BoltId = 0;
		FVector Position = FVector::ZeroVector;
		FVector Velocity = FVector::ZeroVector;
		float Age = 0.f;
		float MaxLife = 2.4f;
		bool bAuthority = false;
		bool bAlive = true;
		TWeakObjectPtr<UStaticMeshComponent> Visual;
	};

	struct FImpactBurstRing
	{
		TWeakObjectPtr<UStaticMeshComponent> Mesh;
		TWeakObjectPtr<UMaterialInstanceDynamic> MID;
		float Age = 0.f;
		float Duration = 0.24f;
		float StartScale = 0.36f;
		float EndScale = 1.75f;
	};

	void EnsureVisualAssets();
	void UpdateArrayTransform(float DeltaSeconds);
	void ComputePortalOriginAndBasis(FVector& OutCenter, FVector& OutFwd, FVector& OutRight, FVector& OutUp) const;
	void SpawnBoltLocalOrAuthority(uint16 BoltId, const FVector& SpawnPos, const FVector& Dir, bool bIsAuthority, int32 PortalIndex);
	bool SweepBoltSegment(UWorld* World, const FVector& Start, const FVector& End, float SweepRadius, FHitResult& OutHit) const;
	void StepBolts(float DeltaSeconds);
	void StepImpactBurstRings(float DeltaSeconds);
	void EmitBoltShatterLocal(const FVector& Pos, const FVector& Normal, bool bHitTarget);
	void CleanupBoltVisual(FActiveBolt& Bolt);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastFireCrystalBolt(uint16 BoltId, FVector_NetQuantize SpawnPos, FVector_NetQuantizeNormal Dir, uint8 PortalIndex);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastBoltImpact(uint16 BoltId, FVector_NetQuantize ImpactPos, FVector_NetQuantizeNormal ImpactNormal, bool bHitTarget);

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> SigilPlane;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UPointLightComponent> SigilGlowLight;

	UPROPERTY(Replicated) TObjectPtr<APawn> Caster;
	UPROPERTY(Replicated) TObjectPtr<AActor> TargetActor;
	UPROPERTY(Replicated) float ActiveDuration = 10.0f;
	UPROPERTY(Replicated) float FireInterval = 0.25f;
	UPROPERTY(Replicated) float BoltSpeed = 2450.f;
	UPROPERTY(Replicated) bool bCancelled = false;

	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SigilMID;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> SpikeMeshVariants;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> PlaneMeshAsset;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> ShardMeshAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> CrystalMat;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShockwaveMat;
	UPROPERTY(Transient) TObjectPtr<UParticleSystem> ImpactParticles;
	UPROPERTY(Transient) TObjectPtr<USoundBase> FireSound;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> FireAttenuation;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSound;

	TWeakObjectPtr<AController> CasterController;
	TArray<FActiveBolt> ActiveBolts;
	TArray<FImpactBurstRing> ImpactBurstRings;
	uint16 NextBoltId = 0;
	float Age = 0.f;
	float FireAccum = 0.f;
	float PulseFlash = 0.f;
	float FadeOutAge = 0.f;
	float DamagePerBolt = 20.f;
	int32 FiredCount = 0;
	bool bVisualsInit = false;

	static constexpr float UnfoldSeconds = 0.52f;
	static constexpr float FadeOutSeconds = 0.55f;
};

/**
 * Phase 2 Skill 2 — 「极寒魔晶领域」 (`AConstructGlacialDomainAttack`):
 * - Huge terrain-conforming circular magic circle (`R = 560 cm`, reusing `FrostSurfaceMesh::SigilMaterialPath`
 *   = `M_AbsoluteZeroSigil`) with inward-suction cold mist windup (`1.15 s`).
 * - Erupts radially outward in the exact `AFPSAbsoluteZeroNova` expanding cone-forest form, skinned with our
 *   approved Magic Crystal material (`M_BlueCrystalKnight_Crystal`, ISM-enabled) + deep royal-sapphire crystal
 *   floor vein glow (`M_MagicCrystalConstruct_CrystalDomainFloor`) instead of pale ice.
 * - Deals AOE Magic Damage (`UStatusMagicDamage`) + 5.0 s Slow + 3 stacks Magic Vulnerability (`AddMagicVulnerability(3)`).
 */
UCLASS()
class FPSGAME_API AConstructGlacialDomainAttack : public AActor
{
	GENERATED_BODY()

public:
	AConstructGlacialDomainAttack();

	void ConfigureAndStart(
		APawn* InCaster,
		const FVector& InGroundCenter,
		const FVector& InGroundNormal,
		float InRadiusCM = 700.f,
		float InWindupSeconds = 1.15f,
		float InDamage = 78.f);

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	struct FRadialConeSpire
	{
		FVector BasePos = FVector::ZeroVector;
		FQuat Rotation = FQuat::Identity;
		FVector FullScale = FVector::OneVector;
		float TriggerRadius = 0.f;
		float RiseSeconds = 0.11f;
		float HoldSeconds = 1.32f;
		float Age = 0.f;
		int32 MeshBucket = 0;
		int32 InstanceIndex = INDEX_NONE;
		int32 ShellInstanceIndex = INDEX_NONE;
		bool bSpawned = false;
		bool bHoldSettled = false;
		bool bCollapsed = false;
	};

	void BuildWindupVisuals();
	void BuildEruptionVisuals();
	void UpdateEruptionVisuals(float DeltaSeconds, float EruptAge, float CurrRadius);
	void StepWaveAuthority(float PrevRadius, float CurrRadius);

	UFUNCTION() void OnRep_Detonated();

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UDynamicMeshComponent> WarningRing;

	UPROPERTY(Replicated) TObjectPtr<APawn> Caster;
	UPROPERTY(Replicated) FVector_NetQuantize NetCenter = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal NetNormal = FVector::UpVector;
	UPROPERTY(Replicated) float RadiusCM = 700.f;
	UPROPERTY(Replicated) float WindupSeconds = 1.15f;
	UPROPERTY(Replicated) float ExpandSeconds = 0.42f;
	UPROPERTY(ReplicatedUsing = OnRep_Detonated) bool bDetonated = false;

	UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> WindupSigil;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WindupSigilMID;
	UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> FrostSheet;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FrostSheetMID;
	UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> ShockRing;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShockRingMID;
	UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> InwardMistFX;
	UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> BurstWaveFX;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SpireMID;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> SpikeISMs;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LandingSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ShatterSound;

	TWeakObjectPtr<AController> CasterController;
	TSet<TWeakObjectPtr<AActor>> HitTargets;
	TArray<FRadialConeSpire> RadialSpires;
	float Age = 0.f;
	float EruptAge = 0.f;
	float PrevWaveRadius = 0.f;
	float DamageAmount = 78.f;
	bool bWindupBuilt = false;
	bool bEruptionBuilt = false;
};

/**
 * Phase 2 Skill 4 — 「天降魔晶巨剑」 (`AConstructCrystalGreatswordAttack`, V4 Colossal 3x Overhead Cleave):
 * - Spawns a 3x-scaled (10.5 m) sapphire Crystal Greatsword (`SM_MagicCrystalConstruct_Greatsword`) high
 *   OVERHEAD ABOVE THE BOSS, aimed with velocity lead prediction toward the target!
 * - Non-linear weighty 4-phase motion: airborne fade-in (0.00..0.58s) -> slow heavy raise/cock-back
 *   (0.58..1.24s) -> explosive accelerating downward cleave (`pow(u, 4.2)`, 1.24..1.44s) -> embedded quake,
 *   ground shatter burst (shockwave + Niagara + 14 bouncing crystal/rock chunks) + lingering terrain-conforming
 *   glowing BLUE SCORCH SCAR (`M_MagicCrystalConstruct_BlueScorch`, cooling & fading over ~5.7s)!
 * - Deals heavy Physical Damage (`UEnemyMeleeDamage`) + 5.0 s Slow (`AddSlow(5.0f, 0.45f)`).
 */
UCLASS()
class FPSGAME_API AConstructCrystalGreatswordAttack : public AActor
{
	GENERATED_BODY()

public:
	AConstructCrystalGreatswordAttack();

	void ConfigureAndStart(
		APawn* InCaster,
		const FVector& InBossGroundOrigin,
		const FVector& InGroundImpactPoint,
		const FVector& InGroundNormal,
		const FVector& InCleaveForward,
		float InPhysicalDamage = 120.f);

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	void EnsureVisualsBuilt();
	void ApplySwordMaterials(bool bSolid);
	void UpdateSwordKinematics(float CurrentAge);
	void UpdateScorchVisuals(float CurrentAge);
	void ExecutePhysicalCleaveImpactAuthority();
	void PlayImpactBurstLocal();

	UFUNCTION() void OnRep_ImpactExecuted();

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> SwordMesh;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> TrailGhostA;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> TrailGhostB;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UPointLightComponent> ScorchGlowLight;

	UPROPERTY(Replicated) TObjectPtr<APawn> Caster;
	UPROPERTY(Replicated) FVector_NetQuantize NetBossOrigin = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantize NetImpactPoint = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal NetGroundNormal = FVector::UpVector;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal NetCleaveForward = FVector::ForwardVector;
	UPROPERTY(ReplicatedUsing = OnRep_ImpactExecuted) bool bImpactExecuted = false;

	UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> WarningZoneMesh;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WarningZoneMID;
	UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> ScorchMesh;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ScorchMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FadeMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> GhostMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SolidRockMat;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SolidCrystalMat;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> DebrisMeshes;
	UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> SummonMistFX;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> SlamNiagaraAsset;
	UPROPERTY(Transient) TObjectPtr<UParticleSystem> ImpactParticleAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SummonSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SlamSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ShatterSound;

	TWeakObjectPtr<AController> CasterController;
	float Age = 0.f;
	float PhysicalDamage = 120.f;
	bool bVisualsBuilt = false;
	bool bCurrentlySolid = false;
	bool bImpactFXPlayed = false;

	static constexpr float AttackScale   = 1.25f;
	static constexpr float SwordScale    = 3.0f * AttackScale; // 3.75x (13.16 m colossal crystal greatsword!)
	static constexpr float FadeInEnd     = 0.58f;
	static constexpr float RaiseEnd      = 1.24f;
	static constexpr float CleaveHitTime = 1.44f;
	static constexpr float DissolveStart = 2.38f;
	static constexpr float SwordGoneTime = 2.98f;
	static constexpr float ScorchFadeEnd = 7.20f;
	static constexpr float TotalLifetime = 7.35f;
};
