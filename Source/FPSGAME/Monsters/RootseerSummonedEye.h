#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "RootseerLordMonster.h"
#include "RootseerSummonedEye.generated.h"

class UAudioComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMonsterCombatComponent;
class UPointLightComponent;
class USoundBase;
class USphereComponent;
class UStaticMeshComponent;

/**
 * Independent Destroyable Summoned Magic Eye (「召唤魔眼」) conjured symmetrically above left/right of
 * LORD Monster 「魔眼菌丝树精 (ARootseerLordMonster)」 via Skill 3.
 *
 * - Visuals & Materialization (Client-Only, Zero Dedicated Server Cost):
 *     - Dedicated 3-LOD eyeball totem mesh (`SM_RootseerLord_SummonEye`, Ø ~59 cm matching Rootseer's central Magic Eye).
 *     - Spawns via a 1.35 s purple-particle inward coalesce vortex (48 ISM streams) + smooth organic dissolve fade-in
 *       (`M_RootseerLord_SummonEye` `MaterializeAlpha: 0 -> 1` with glowing violet dissolve rim).
 * - Independent Health & Combat Targetability:
 *     - Implements `IMonsterAIContract` + `UMonsterCombatComponent` + `Enemy` tag + 34 cm `ECC_Pawn`/`ECC_Visibility`
 *       spherical hitbox so gunfire, melee, spells, arrows, damage numbers, crosshair HP bar, and multiplayer hit
 *       validation work natively; players can focus-fire and shatter each eye independently!
 * - Secondary Purple Laser Attack (1.5 s beam, 7.0 s CD, Unified Lead Prediction):
 *     - Follows Rootseer smoothly at symmetric left/right upper crown flank offsets (with obstacle pull-in clearance).
 *     - Fires a secondary purple void-laser matching Rootseer's signature beam (0.95 s gather -> 1.50 s continuous beam
 *       pulsing every 0.25 s for pure `UStatusMagicDamage` -> 0.30 s recover, 7.0 s CD) using `MonsterSpellAim`
 *       lead prediction with 3-tier cover-safe fallback (`1.0x -> 0.5x -> 0.0x`).
 */
UCLASS(NotBlueprintable)
class FPSGAME_API ARootseerSummonedEye : public AActor, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	ARootseerSummonedEye();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Authoritative initialization invoked by ARootseerLordMonster on Skill 3 entry (slots 0..1 Phase 1, 0..3 Phase 2 Rooted). */
	void InitializeSummonedEyeServer(
		ARootseerLordMonster* InOwnerBoss,
		int8 InSideSign,
		float InMaxHealth,
		float InLaserFireDuration,
		float InLaserCooldown,
		float InInitialFireDelay,
		uint8 InSlotIndex = 0);

	/** Shatters/dismisses this eye cleanly when parent Rootseer dies, returns home, or cast is interrupted mid-materialize. */
	void DismissWithOwnerServer(bool bShowRuptureBurst);

	bool IsManifested() const;
	int8 GetSideSign() const { return SideSign; }
	FVector GetCorneaMuzzleLocation() const;

	// ── IMonsterAIContract (native HP bar, gun/melee/spell targeting, zero AIController needed) ──
	virtual bool IsMonsterDead() const override { return bDead || Health <= 0.f; }
	virtual bool IsMonsterControlled() const override;
	virtual bool IsMonsterBusy() const override { return LaserState.bActive || !IsManifested() || bDead; }
	virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
	virtual void InterruptMonsterAttack(float Seconds) override;
	virtual void CancelMonsterAttack() override;

#if WITH_EDITOR
	/** Editor D3D12 visual QA helper: deterministically evaluates materialize fade-in & secondary laser visuals. */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	bool PreviewSummonedEyeStage(float SummonAgeSec, float LaserAgeSec, const FVector& TargetWorldPos);
#endif

	// ── Stats & Formation ─────────────────────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats") FText DisplayName = FText::FromString(TEXT("召唤魔眼"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats") int32 Level = 12;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats") EMonsterRank Rank = EMonsterRank::Normal;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats", Replicated) float MaxHealth = 900.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye|Stats", Replicated) float Health = 900.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats") int32 PhysicalDefense = 36;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats") int32 MagicDefense = 48;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats") int32 CriticalResistance = 16;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Stats") float MagicAttack = 60.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Formation", meta = (Units = "s")) float MaterializeDuration = 1.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Formation", meta = (Units = "cm")) float FollowForwardOffset = 38.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Formation", meta = (Units = "cm")) float FollowLateralOffset = 195.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Formation", meta = (Units = "cm")) float FollowHeightOffset = 170.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Formation") float FollowInterpSpeed = 5.5f;

	// ── Secondary Purple Laser (1.5 s beam, 7.0 s CD, Unified Lead Aim) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "cm")) float SecondaryLaserMaxRange = 2200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "s")) float SecondaryLaserChargeDuration = 0.95f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "s")) float SecondaryLaserFireDuration = 1.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "s")) float SecondaryLaserRecoverDuration = 0.30f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "s")) float SecondaryLaserTickInterval = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "cm")) float SecondaryLaserBeamRadius = 24.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser") float SecondaryLaserDamageMultiplier = 0.30f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "s")) float SecondaryLaserCooldown = 7.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "deg/s")) float SecondaryLaserChargeTurnRateDeg = 185.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerEye|Laser", meta = (Units = "deg/s")) float SecondaryLaserFireTrackRateDeg = 52.f;

	// ── Components ────────────────────────────────────────────────────────
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye") TObjectPtr<USphereComponent> HitSphere;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye") TObjectPtr<UStaticMeshComponent> EyeMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye") TObjectPtr<UMonsterCombatComponent> Combat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye|VFX") TObjectPtr<UPointLightComponent> EyeLight;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye|VFX") TObjectPtr<UInstancedStaticMeshComponent> StreamsISM;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye|VFX") TObjectPtr<UStaticMeshComponent> BeamMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye|VFX") TObjectPtr<UStaticMeshComponent> EyeOrbMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye|VFX") TObjectPtr<UStaticMeshComponent> ImpactOrbMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerEye|VFX") TObjectPtr<UStaticMeshComponent> ImpactRingMesh;

protected:
	UPROPERTY(Replicated) TWeakObjectPtr<ARootseerLordMonster> OwnerBoss;
	UPROPERTY(Replicated) int8 SideSign = -1;
	UPROPERTY(Replicated) uint8 SlotIndex = 0;
	UPROPERTY(Replicated) double SummonServerTime = 0.0;
	UPROPERTY(ReplicatedUsing = OnRep_Dead) bool bDead = false;
	UPROPERTY(Replicated) bool bSilentDismiss = false;
	UPROPERTY(ReplicatedUsing = OnRep_HitFlash) uint8 HitFlashSerial = 0;
	UPROPERTY(ReplicatedUsing = OnRep_LaserState) FRootseerLaserState LaserState;

private:
	double GetServerClockSeconds() const;
	FVector ComputeDesiredAnchorWorld(float TimeSec) const;
	FVector TraceMagicBeam(const FVector& From, const FVector& To) const;
	FVector ComputeLedAimPoint(const APawn* Target, const FVector& EyePos, float LeadSec, float MaxLeadCm, float LeadStrength) const;
	APawn* ResolveCombatTargetServer() const;
	void TickFollowAndCombatServer(float DeltaSeconds);
	void StartSecondaryLaserServer(APawn* Target, double Now);
	void TickSecondaryLaserServer(float DeltaSeconds, double Now);
	void ApplySecondaryLaserDamageTick(const FVector& From, const FVector& To);
	void StopSecondaryLaserServer(double Now, bool bWasInterrupted);
	void HandleDeathServer(AController* KillerController, bool bShowRuptureBurst);

	void InitVisualsAndAudioLocal();
	void HideLaserVisualsLocal(bool bPlayTailAudio);
	void UpdatePresentationLocal(float DeltaSeconds, float ForcedSummonAge = -1.f, float ForcedLaserAge = -1.f);
	void UpdateCoalesceVortexLocal(const FVector& Center, float MatAlpha, float ClockSec);
	void UpdateChargeStreamsLocal(const FVector& Muzzle, const FVector& Dir, float ChargeAlpha, float ClockSec);
	void UpdateFireStreamsLocal(const FVector& Muzzle, const FVector& Dir, float Length, float FireElapsed, bool bHitSolid);
	void UpdateLaserAudioLocal(bool bCharging, bool bFiring, float ChargeAlpha, float FireElapsed, const FVector& Muzzle);
	void StopLaserAudioLocal(bool bWithTail);
	void SpawnRuptureBurstLocal();

	UFUNCTION() void OnRep_Dead();
	UFUNCTION() void OnRep_HitFlash();
	UFUNCTION() void OnRep_LaserState();

	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> EyeMeshMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BeamMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> EyeOrbMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ImpactOrbMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ImpactRingMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> StreamsMID;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> LaserSustainAudio;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> LaserEdgeAudio;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserAttackSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserLoopSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserTailSound;

	TArray<FTransform> StreamPoses;
	TWeakObjectPtr<APawn> ActiveTarget;
	TWeakObjectPtr<APawn> RecentAttacker;
	double AttackerUntil = -1.;
	FVector ServerAimDir = FVector::ForwardVector;
	FVector LastVisibleAimPoint = FVector::ZeroVector;
	FVector SmoothedClientBeamEnd = FVector::ZeroVector;
	double NextLaserReadyTime = 0.0;
	int32 LaserDamageTicksEmitted = 0;
	float LocalVisualClock = 0.f;
	float HitFlashTimer = 0.f;
	float LastPushedMatAlpha = -1.f;
	float LastPushedEyeGlow = -1.f;
	float LastPushedMycelium = -1.f;
	float LastPushedChargeViolet = -1.f;
	float LastPushedHitFlash = -1.f;
	uint32 LaserAudioSerial = 0;
	bool bHasLastVisibleAimPoint = false;
	bool bVisualsInitialized = false;
	bool bRuptureSpawnedLocal = false;
	bool bAudioChargeActive = false;
	bool bAudioFireActive = false;
	bool bHasSmoothedBeamEnd = false;
};
