#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GantryWinchJuggernautAttacks.generated.h"

class UAudioComponent;
class UDynamicMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USceneComponent;
class USkeletalMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * 1 of 3 burning volcanic molten-slag boulders blasted out of 「绞骸铁魔」's belly furnace:
 * - Pre-launch ground red-circle indicator (Demolisher `M_ExplosiveWarningZone` conforming surface).
 * - Sculpted 3D asymmetric volcanic slag mesh (`SM_GantrySlagBoulder`, 5,120 tris LOD0 / 1,280 LOD1)
 *   + photoreal scanned-basalt PBR & pixel-sharp 3D Voronoi magma veins (`M_GantrySlagBoulder`)
 *   + proportion-matched 4-layer combustion Niagara (`NS_GantrySlagBoulderVFX`: mantle flames,
 *     tapered comet tail, dark volcanic charcoal smoke, and molten sparks).
 * - Deterministic analytic high volcanic arc (zero per-frame movement replication overhead).
 * - Impact: Fire Magic AoE + 1 stack of Burn + spawns approved 8.0s Village Hot Oil burning ground
 *   (`AVillageOilField::ConfigureBossSlagBurnField`, +1 Burn stack every 0.5s while standing in fire).
 * - Zero VFX/light/audio allocations on NM_DedicatedServer.
 */
UCLASS()
class FPSGAME_API AGantrySlagBoulderProjectile : public AActor
{
	GENERATED_BODY()

public:
	AGantrySlagBoulderProjectile();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	void InitSlagBoulder(
		APawn* InBoss,
		const FVector& InLaunchOrigin,
		const FVector& InLandingPoint,
		const FVector& InLandingNormal,
		float InTelegraphLeadSec,
		float InFlightDurationSec,
		float InBlastRadiusCm,
		float InImpactDamage,
		float InBurnMagicAttack,
		float InOilRadiusCm,
		float InOilDurationSec);

	/** Offline D3D12 QA helper: builds ground warning ring & optional mid-air boulder visually. */
	UFUNCTION(BlueprintCallable, Category = "GantryJuggernaut|Debug")
	void SetupVisualPreviewForQA(const FVector& InLandingPoint, float InBlastRadiusCm, float InProgress, bool bShowFlyingBoulder);

	/** Live ticking-world helper used by V4 D3D12 Niagara capture to advance rock & trail cleanly along arc. */
	void StepLivePreviewArcForQA(const FVector& InLaunchOrigin, const FVector& InLandingPoint, float InPeakHeightCm, float InAlpha, float InDeltaSeconds, float InBlastRadiusCm);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	double ServerClock() const;
	FVector EvaluateArcPosition(float Alpha) const;
	FVector EvaluateArcVelocity(float Alpha, float DurationSec) const;
	void EnsureVisualAssetsLoadedLocal();
	void EnsureWarningRingBuiltLocal();
	void UpdateFlightFXParamsLocal(const FVector& PrevPos, const FVector& CurPos, const FVector& Velocity, float DeltaSeconds);
	void DetonateAuthority();
	void PresentDetonationLocal();

	UFUNCTION() void OnRep_Detonated();

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BoulderMesh;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UDynamicMeshComponent> WarningRing;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UNiagaraComponent> TrailVFX;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UPointLightComponent> BoulderLight;

	UPROPERTY(Transient) TObjectPtr<UStaticMesh> RockMeshAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> RockMatAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BoulderMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> WarningMatAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> TrailSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ImpactSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShockwaveMatAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaunchSfxAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSfxAsset;

	UPROPERTY(Replicated) FVector_NetQuantize LaunchOrigin = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantize LandingPoint = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal LandingNormal = FVector::UpVector;
	UPROPERTY(Replicated) double TelegraphStartTime = 0.0;
	UPROPERTY(Replicated) double LaunchTime = 0.0;
	UPROPERTY(Replicated) double ImpactTime = 0.0;
	UPROPERTY(Replicated) float BlastRadiusCm = 220.f;
	UPROPERTY(Replicated) float ArcPeakHeightCm = 340.f;
	UPROPERTY(ReplicatedUsing = OnRep_Detonated) bool bDetonated = false;

	// Server-only gameplay parameters
	TWeakObjectPtr<APawn> BossPawn;
	TWeakObjectPtr<AController> BossController;
	float ImpactDamage = 58.f;
	float BurnMagicAttack = 52.f;
	float OilRadiusCm = 215.f;
	float OilDurationSec = 8.0f;

	// Client-only presentation tracking
	bool bWarningBuilt = false;
	bool bLaunchPresented = false;
	bool bDetonationPresented = false;
	bool bQAPreviewMode = false;
	FVector PrevFlightPos = FVector::ZeroVector;
	FRotator SpinRate = FRotator(210.f, 165.f, 120.f);
};

/**
 * Giant Pure-Volumetric Empowered Fireball charged over 1.50s at 「绞骸铁魔」's left crusher cannon:
 * - 100% organic volumetric multi-layer Niagara combustion (zero static-mesh or beaded-ring artifacts!):
 *     1) `NS_FireballSlowBurnCore` (8x8 soft-warped Epic FireBall + FireRoil volumetric flipbooks, 2.05x Boss scale)
 *     2) `NS_JuggernautFireballCharge` (6-layer furnace core + wild licking flame tongues + 3D spiral inward
 *        crusher vortex tendrils + Mantaflow core ribbons + furnace embers + volcanic heat-char wisps)
 *     3) `NS_JuggernautFireballTrail` (4-layer world-space roaring crimson-orange comet tail + charcoal smoke + sparks)
 * - Tracks live `crusher_socket_l` muzzle during the 1.50s aim/charge window, then launches with
 *   smart lead (`MonsterSpellAim::LaunchAim`).
 * - Deals Fire Magic Damage (`UFireMagicDamage`) and applies 3 stacks of Burn on hit!
 * - Zero VFX/light/audio allocations on NM_DedicatedServer.
 */
UCLASS()
class FPSGAME_API AGantryEmpoweredFireball : public AActor
{
	GENERATED_BODY()

public:
	AGantryEmpoweredFireball();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	void BeginChargeAttached(
		APawn* InBoss,
		FName InMuzzleSocket,
		float InChargeDurationSec,
		float InMagicDamage,
		float InExplosionRadiusCm,
		float InBurnMagicAttack,
		int32 InBurnStacks);

	void LaunchAtTargetAuthority(APawn* TargetPawn);
	void CancelBeforeLaunchAuthority();

	/** Offline D3D12 QA helper: displays fully charged giant empowered fireball at muzzle visually. */
	UFUNCTION(BlueprintCallable, Category = "GantryJuggernaut|Debug")
	void SetupVisualPreviewForQA(const FVector& InLocation, float InChargeAlpha);

	/** Headless Editor-only D3D12 real-60Hz ticking-world Niagara showcase capture for V4 close-up & overview QA. */
	UFUNCTION(BlueprintCallable, Category = "GantryJuggernaut|Debug")
	static FString CaptureV4VFXShowcaseD3D12(const FString& OutDir);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	double ServerClock() const;
	FVector ResolveMuzzleWorldLocation() const;
	FRotator ResolveMuzzleWorldRotation() const;
	void EnsureVisualAssetsLoadedLocal();
	void UpdateChargeVisualsLocal(float DeltaSeconds, float ChargeAlpha);
	void UpdateFlightVisualsLocal(float DeltaSeconds, const FVector& PrevPos, const FVector& CurPos, const FVector& Vel);
	void ExplodeAuthority(const FHitResult* Hit);
	void PresentLaunchLocal();
	void PresentExplosionLocal();

	UFUNCTION() void OnRep_Launched();
	UFUNCTION() void OnRep_Finished();

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UNiagaraComponent> CoreVFX;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UNiagaraComponent> ChargeVortexVFX;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UNiagaraComponent> TrailVFX;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UPointLightComponent> OrbLight;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UAudioComponent> ChargeAudio;

	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> CoreSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ChargeVortexAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> UpgradeFlareAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> TrailSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ExplosionSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShockwaveMatAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ChargeLoopSfxAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaunchCastSfxAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSfxAsset;

	UPROPERTY(Replicated) TObjectPtr<APawn> ShooterBoss;
	UPROPERTY(Replicated) FName MuzzleSocketName = FName(TEXT("crusher_socket_l"));
	UPROPERTY(Replicated) double ChargeStartServerTime = 0.0;
	UPROPERTY(Replicated) float ChargeDurationSec = 1.50f;
	UPROPERTY(Replicated) double LaunchServerTime = 0.0;
	UPROPERTY(Replicated) FVector_NetQuantize LaunchOrigin = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantize LaunchVelocity = FVector::ZeroVector;
	UPROPERTY(Replicated) float GravityCmS2 = 160.f;
	UPROPERTY(Replicated) float MaxRangeCm = 3600.f;
	UPROPERTY(Replicated) float ExplosionRadiusCm = 320.f;
	UPROPERTY(Replicated) FVector_NetQuantize NetExplodePoint = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal NetExplodeNormal = FVector::UpVector;
	UPROPERTY(Replicated) bool bNetSurfaceHit = false;
	UPROPERTY(ReplicatedUsing = OnRep_Launched) bool bLaunched = false;
	UPROPERTY(ReplicatedUsing = OnRep_Finished) bool bFinished = false;

	// Server-only gameplay parameters
	TWeakObjectPtr<AController> BossController;
	float MagicDamage = 108.f;
	float BurnMagicAttack = 52.f;
	int32 BurnStacks = 3;
	float DistanceTravelled = 0.f;
	float FlightAge = 0.f;

	// Client-only presentation tracking
	bool bAssetsAttached = false;
	bool bLateChargeFlareFired = false;
	bool bLaunchPresented = false;
	bool bExplosionPresented = false;
	bool bQAPreviewMode = false;
	float ImpactAge = 0.f;
	float ImpactLightPeak = 0.f;
	FVector ClientPrevPos = FVector::ZeroVector;
};
