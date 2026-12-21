#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/NetSerialization.h"
#include "AshenHornbearerAttacks.generated.h"

class AController;
class AM440IncendiaryFX;
class APawn;
class UAudioComponent;
class UMaterialInterface;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USceneComponent;
class USoundAttenuation;
class USoundBase;

/** Compact replicated burning-ground node dropped along the Stag's blazing Charge corridor. */
USTRUCT()
struct FAshenFireTrailNode
{
	GENERATED_BODY()

	UPROPERTY() FVector_NetQuantize10 Location = FVector::ZeroVector;
	UPROPERTY() FVector_NetQuantizeNormal Normal = FVector::UpVector;
	/** Seconds elapsed since TrailStartServerTime when this burning patch ignited. */
	UPROPERTY() float SpawnAge = 0.f;
};

/**
 * Server-authoritative continuous Hard-Surface Burning Fire Trail left behind by 「烬角圣鹿 (AshenHornbearer)」 during Antler Charge.
 *
 * Architecture & M-440 Incendiary Ground Treatment:
 *  - ONE replicated Actor per Charge (up to 6 server-validated hard-surface nodes via FMonsterGroundProbe, ~220 cm apart, 6.5s duration).
 *  - Reuses the project's approved M-440 Incendiary Grenade visual & ground-handling stack (`AM440IncendiaryFX::SpawnTrailPatchLocal`):
 *    exact ground-snapped molten thermite slag pool (`SM_M440_MoltenDisc` + `M_M440_MoltenPool`), conformal ground scorch decal
 *    (`ADemolisherScorchMark`), roaring wind-reactive ground fire sea (`NS_MeteorGroundFireR8` + `UThermalTargetSubsystem`),
 *    1-DC ISM white-hot popping spark fountain (`SM_M440_SparkShard`), magnesium ignition flash lobes, and billowing dark smoke + smoldering finale wisps!
 *  - Unified per-victim 0.50s damage cooldown across the entire trail using `FireMagic::GroundPoint` height band (no double-hits, no cross-floor phantom hits).
 *  - Dedicated Server spawns ZERO M-440 FX, ZERO scorch marks, ZERO PointLights, and ZERO audio components!
 *  - Client lighting obeys ue5-lighting-workflow strictly: at most 2 unshadowed `k=7.2` firelights across the entire 13.5m corridor (patches 0 & 3)
 *    + 1 single sliding spatialized M-440 fire-sea loop (`S_M440_FireZoneLoop` + `ATT_FireMagic`)!
 */
UCLASS()
class FPSGAME_API AAshenChargeFireTrail : public AActor
{
	GENERATED_BODY()

public:
	AAshenChargeFireTrail();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server: initialize burning trail parameters right as ChargeRush begins. */
	void InitTrailAuthority(
		APawn* InBoss,
		float InNodeRadiusCm,
		float InNodeDurationSec,
		float InContactDamage,
		float InBurnMagicAttack,
		int32 InBurnStacks = 1);

	/** Server: append a hard-surface-verified burning patch along the stag's charge corridor (capped at MaxTrailNodes). */
	void AddTrailNodeAuthority(const FVector& WorldFloorPoint, const FVector& WorldFloorNormal);

	/** Server: mark charge finished so existing fire patches burn out naturally over NodeDurationSec and self-destruct. */
	void EndTrailAuthority();

	int32 GetNodeCount() const { return Nodes.Num(); }

	static constexpr int32 MaxTrailNodes = 6;

protected:
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<UAudioComponent> BurnLoopAudio;

	UPROPERTY(ReplicatedUsing = OnRep_TrailStart) double TrailStartServerTime = 0.0;
	UPROPERTY(Replicated) float NodeRadiusCm = 195.f;
	UPROPERTY(Replicated) float NodeDurationSec = 6.5f;
	UPROPERTY(Replicated) bool bTrailEnded = false;
	UPROPERTY(ReplicatedUsing = OnRep_Nodes) TArray<FAshenFireTrailNode> Nodes;

	// Server-only combat state
	TWeakObjectPtr<APawn> BossPawn;
	TWeakObjectPtr<AController> BossController;
	float ContactDamage = 14.f;
	float BurnMagicAttack = 34.f;
	int32 BurnStacksPerTick = 1;
	float DamageTickAccum = 0.f;
	TMap<TWeakObjectPtr<APawn>, double> NextVictimTickTime;
	TSet<TWeakObjectPtr<AActor>> MeltedIceWalls;

	// Client-only M-440 Incendiary patch presentation state (0 Dedicated Server cost!)
	UPROPERTY(Transient) TObjectPtr<USoundBase> BurnLoopSfxAsset;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> FireAudioAttenAsset;
	TArray<bool> NodePatchSpawned;
	TArray<TWeakObjectPtr<AM440IncendiaryFX>> SpawnedPatches;
	bool bVisualAssetsLoaded = false;

	UFUNCTION() void OnRep_TrailStart();
	UFUNCTION() void OnRep_Nodes();

	double ServerClock() const;
	void EnsureVisualAssetsLoadedLocal();
	void SyncNodeVisualsLocal();
	void UpdateVisualsLocal(float DeltaSeconds, float TrailAge);
	void TickDamageAuthority(float DeltaSeconds, double Now, float TrailAge);
};

/**
 * Server-authoritative Twin-Brazier Volumetric Fireball hurled by 「烬角圣鹿 (AshenHornbearer)」 during Head-Shake BrazierFireCast.
 *
 * Directly modeled on 「绞骸铁魔」's AGantryEmpoweredFireball:
 *  - Pure volumetric 3-layer Niagara combustion (`NS_FireballSlowBurnCore` + `NS_JuggernautFireballCharge` vortex
 *    + `NS_FireballMoltenUpgrade` 75% warning surge + `NS_JuggernautFireballTrail` comet tail + `NS_FireballImpactRealistic`
 *    + `M_FireballHeatShockwave` + `ADemolisherScorchMark` + `S_FireballImpactLayered`).
 *  - Anchors cleanly inside/above `brazier_l` or `brazier_r` (+22 cm vertical bowl center) during the stag's head-shake charge!
 *  - Uses `MonsterSpellAim::LaunchAim` ballistic lead, applies `UFireMagicDamage` + Burn stacks (respecting dodge i-frames),
 *    melts blocking Ice Walls, cancels cleanly on Boss Interrupt/Knockdown/Death, and costs 0 visual/audio/light on Dedicated Server!
 */
UCLASS()
class FPSGAME_API AAshenBrazierFireball : public AActor
{
	GENERATED_BODY()

public:
	AAshenBrazierFireball();

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server: attach & begin pure-volumetric charge inside Boss's `brazier_l` or `brazier_r` fire bowl. */
	void BeginChargeAttached(
		APawn* InBoss,
		FName InBowlSocket,
		float InChargeDurationSec,
		float InMagicDamage,
		float InExplosionRadiusCm,
		float InBurnMagicAttack,
		int32 InBurnStacks);

	/** Server: release fireball from fire bowl toward TargetPawn on the exact head-shake whip frame! */
	void LaunchAtTargetAuthority(APawn* TargetPawn);

	/** Server: cleanly evaporate unlaunched orb if Boss is stunned, knocked down, interrupted, or killed mid-cast. */
	void CancelBeforeLaunchAuthority();

	bool HasLaunched() const { return bLaunched; }

protected:
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<UNiagaraComponent> CoreVFX;
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<UNiagaraComponent> ChargeVortexVFX;
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<UNiagaraComponent> TrailVFX;
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<UPointLightComponent> OrbLight;
	UPROPERTY(VisibleAnywhere, Category = "Visual") TObjectPtr<UAudioComponent> ChargeAudio;

	UPROPERTY(Replicated) TObjectPtr<APawn> ShooterBoss;
	UPROPERTY(Replicated) FName BowlSocketName = TEXT("brazier_l");
	UPROPERTY(Replicated) double ChargeStartServerTime = 0.0;
	UPROPERTY(Replicated) float ChargeDurationSec = 1.00f;
	UPROPERTY(Replicated) double LaunchServerTime = 0.0;
	UPROPERTY(Replicated) double ExplodeServerTime = 0.0;
	UPROPERTY(Replicated) FVector_NetQuantize10 LaunchOrigin = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantize10 LaunchVelocity = FVector::ZeroVector;
	UPROPERTY(Replicated) float GravityCmS2 = 250.f;
	UPROPERTY(Replicated) float MaxRangeCm = 2800.f;
	UPROPERTY(Replicated) float ExplosionRadiusCm = 260.f;
	UPROPERTY(Replicated) FVector_NetQuantize10 NetExplodePoint = FVector::ZeroVector;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal NetExplodeNormal = FVector::UpVector;
	UPROPERTY(Replicated) bool bNetSurfaceHit = false;
	UPROPERTY(ReplicatedUsing = OnRep_Launched) bool bLaunched = false;
	UPROPERTY(ReplicatedUsing = OnRep_Finished) bool bFinished = false;

	// Server-only damage payload
	TWeakObjectPtr<AController> BossController;
	float MagicDamage = 48.f;
	float BurnMagicAttack = 34.f;
	int32 BurnStacks = 2;
	float DistanceTravelled = 0.f;
	float FlightAge = 0.f;

	// Client-only visuals & cached assets
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> CoreSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ChargeVortexAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> UpgradeFlareAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> TrailSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> ExplosionSystemAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> ShockwaveMatAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ChargeLoopSfxAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaunchCastSfxAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSfxAsset;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> FireAudioAttenAsset;

	FVector ClientPrevPos = FVector::ZeroVector;
	bool bAssetsAttached = false;
	bool bLateChargeFlareFired = false;
	bool bLaunchPresented = false;
	bool bExplosionPresented = false;
	float ImpactAge = 0.f;
	float ImpactLightPeak = 7.5f;

	UFUNCTION() void OnRep_Launched();
	UFUNCTION() void OnRep_Finished();

	double ServerClock() const;
	FVector ResolveBowlWorldLocation() const;
	FRotator ResolveBowlWorldRotation() const;
	void EnsureVisualAssetsLoadedLocal();
	void UpdateChargeVisualsLocal(float ChargeAlpha);
	void UpdateFlightVisualsLocal(const FVector& PrevPos, const FVector& CurPos, const FVector& Vel);
	void PresentLaunchLocal();
	void ExplodeAuthority(const FHitResult* Hit);
	void PresentExplosionLocal();
};
