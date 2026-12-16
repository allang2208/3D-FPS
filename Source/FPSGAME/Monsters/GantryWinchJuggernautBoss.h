#pragma once

#include "CoreMinimal.h"
#include "Animation/PoseSnapshot.h"
#include "GameFramework/Character.h"
#include "MonsterCoreStats.h"
#include "MonsterRagdollPhysics.h"
#include "GantryWinchJuggernautBoss.generated.h"

class AGantryEmpoweredFireball;
class UAnimSequence;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMonsterCombatComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class UPhysicsAsset;
class UPointLightComponent;
class USkeletalMesh;
class USoundBase;
class USphereComponent;

UENUM(BlueprintType)
enum class EGantryJuggernautState : uint8
{
	Idle           = 0,
	Chase          = 1,
	Returning      = 2,
	HookSweep      = 3,
	CrusherSlam    = 4,
	FurnaceBarrage = 5,
	FireballCast   = 6,
	HitReaction    = 7,
	Staggered      = 8,
	Dead           = 9,
};

/**
 * R11 Gantry Winch Boss Hall 首领 「绞骸铁魔」 (`AGantryWinchJuggernautBoss`):
 *
 * - Towering 350 cm hunched riveted cast-iron industrial juggernaut (`SK_GantryWinchJuggernaut`,
 *   38 semantic bones, 4 explicit Non-Nanite LODs, 93.7% single-bone rigid steel/grate/weapon weights).
 * - Secondary-developed 3D Belly Furnace Core (`Slot 1: M_GantryWinchJuggernaut_FurnaceCore`,
 *   `Slot 2: M_GantryWinchJuggernaut_FurnaceFlame`) behind 6 rigid cast-iron grate bars, with live
 *   burning Niagara fire (`NS_CampfireTorchFire`), 1-DC rising molten embers ISM, flickering shadowless
 *   point light, and unobstructed ranged precision weakspot (`winch_core`).
 * - 4 Signature Combat Attacks (2.0s shared internal cooldown):
 *     1. HookSweep      — Miner-standard horizontal crane-hook cleave (Base 250 -> 375 cm, Physical).
 *     2. CrusherSlam    — Miner-standard left twin-jaw floor smash (Base 220 -> 330 cm, Physical).
 *     3. FurnaceBarrage — Arms flung wide open, belly furnace erupts 3 burning molten-slag boulders
 *                         scattered around target with pre-launch ground red-circle indicators;
 *                         hit deals Fire Magic + 1 Burn stack and leaves 8.0s Village Hot Oil
 *                         burning ground (+1 Burn stack every 0.5s while standing in fire).
 *     4. FireballCast   — Left crusher cannon aims straight at target, charges giant 2.15x empowered
 *                         fireball over 1.50s, fires Magic Fire blast applying 3 Burn stacks.
 * - Zero-Float Direct Heavy-Iron Chaos Ragdoll (`PA_GantryWinchJuggernaut_Corpse`, 15 fitted convex
 *   bodies, `PM_GantryJuggernaut_HeavyIron`, no root<->pelvis lock, per-shape collision toggle only,
 *   collapse-gated settle damping, anti-vertical-lock assist, `UMonsterCorpsePoseAnimInstance` freeze).
 */
UCLASS(Blueprintable)
class FPSGAME_API AGantryWinchJuggernautBoss : public ACharacter
{
	GENERATED_BODY()

public:
	AGantryWinchJuggernautBoss(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	static constexpr float CapsuleRadius        = 76.f;
	static constexpr float CapsuleHalfHeight    = 148.f;
	static constexpr float AnimationWalkSpeedCm = 270.f; // Exact 1:1 match with A_Juggernaut_Move (360 cm / 1.3333 s)

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Editor authoring helper: bakes crisp living firearm query hitbox & unobstructed winch_core weakspot. */
	UFUNCTION(BlueprintCallable, Category = "GantryJuggernaut|Editor")
	static bool PrepareJuggernautPhysics(USkeletalMesh* InMesh, bool bApply = true);

	/** Editor authoring helper: bakes 15 vertex-fitted convex hull Heavy-Iron Chaos ragdoll asset (`PA_GantryWinchJuggernaut_Corpse`). */
	UFUNCTION(BlueprintCallable, Category = "GantryJuggernaut|Editor")
	static UPhysicsAsset* BuildCorpsePhysics(USkeletalMesh* InMesh);

	/** Editor/QA hook: jumps to a specific state & normalized phase for offline D3D12 pose inspection. */
	UFUNCTION(BlueprintCallable, Category = "GantryJuggernaut|Debug")
	void SetDebugAnimPoseForQA(EGantryJuggernautState InState, float NormalizedPhase);

	/** Editor/QA hook: runs real UE 5.8 Chaos ragdoll simulation in an isolated Game UWorld (flat or sloped), applies settled pose to this actor, and returns JSON telemetry! */
	UFUNCTION(BlueprintCallable, Category = "GantryJuggernaut|Debug")
	FString SimulateRagdollForQA(float SlopePitchDeg = 0.f, float SimSeconds = 4.5f, FVector ImpulseDir = FVector(1.f, 0.25f, 0.f));

	/** Editor/QA telemetry: returns true once Chaos ragdoll settled and froze on floor. */
	UFUNCTION(BlueprintPure, Category = "GantryJuggernaut|Debug")
	bool IsDeathRagdollActiveForQA() const { return bDeathRagdollActive; }

	UFUNCTION(BlueprintPure, Category = "GantryJuggernaut|Debug")
	bool IsDeathRagdollFrozenForQA() const { return bDeathRagdollFrozen; }

	/** Shared UHumanoidRagdollBudget contract (matches BlueCrystalKnight / BlueCrystalResearcher). */
	int32 SimulatedBodyCount() const;
	bool CanReleaseCorpseBudget() const;
	void FreezeForBudget();

	/** Belly/chest burning furnace core weakspot check -> guaranteed ranged precision crit! */
	bool IsWeakpointHit(const FHitResult& Hit) const;

	// UMonsterCombatComponent & MonsterBT integration
	bool IsDead() const { return State == EGantryJuggernautState::Dead || Health <= 0.f; }
	bool IsControlled() const { return State == EGantryJuggernautState::Staggered || State == EGantryJuggernautState::HitReaction; }
	bool IsBusy() const;
	bool CanAttackTarget(APawn* Victim) const;
	bool TryStartAttack(APawn* Victim);
	float CombatStoppingRange() const;
	void SetLocomotion(bool bMoving, bool bReturning);
	void SetCombatTarget(APawn* Target) { CombatTarget = Target; }
	void FaceCombatTarget(APawn* Target, float DeltaSeconds, float MaxYawDegPerSec = 240.f);
	void ReachedHome();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "GantryJuggernaut")
	TObjectPtr<UMonsterCombatComponent> Combat;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Stats")
	int32 Level = 8;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Stats")
	EMonsterRank Rank = EMonsterRank::Lord;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "GantryJuggernaut|Stats")
	float MaxHealth = 4000.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "GantryJuggernaut|Stats")
	float Health = 4000.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Stats")
	int32 ExperienceReward = 720;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|AI")
	float MoveSpeed = AnimationWalkSpeedCm;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|AI")
	float AggroRange = 2800.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|AI")
	float LeashRange = 5400.f;

	/** Miner Standard base melee distances (scaled by MonsterCombatTuning::AttackDistance = 1.5x). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float HookSweepBaseRangeCm = 250.f;   // AttackDistance = 375 cm -> Trigger 365 cm / Hit max 405 cm

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float CrusherSlamBaseRangeCm = 220.f; // AttackDistance = 330 cm -> Trigger 320 cm / Hit max 360 cm

	/** Ranged fire attack engagement envelopes (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float FurnaceBarrageMaxRangeCm = 2200.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float FireballCastMaxRangeCm = 2600.f;

	/** Minimum shared internal cooldown enforced after every attack completes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat", meta = (Units = "s", ClampMin = "0"))
	float SharedAttackCooldownSeconds = 2.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float HookSweepPhysicalDamage = 66.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float CrusherSlamPhysicalDamage = 88.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float FurnaceBoulderMagicDamage = 58.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float EmpoweredFireballMagicDamage = 102.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "GantryJuggernaut|Combat")
	float BurnStatusMagicAttack = 52.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_State, Category = "GantryJuggernaut|State")
	EGantryJuggernautState State = EGantryJuggernautState::Idle;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "GantryJuggernaut|AI")
	FVector HomeLocation = FVector::ZeroVector;

private:
	void EnsureAssetsLoaded();
	void InitVisualsLocal();
	bool HasMeleeSight(const AActor* Actor) const;
	bool HasRangedSight(const AActor* Actor) const;
	float FeetDeltaZ(const AActor* Other) const;
	float ActiveAttackBaseRange() const;
	void SetStateAuthority(EGantryJuggernautState NewState, bool bBumpActionSerial = true);
	void TickActiveStateAuthority(float DeltaSeconds);
	void ExecuteHookSweepImpactAuthority();
	void ExecuteCrusherSlamImpactAuthority();
	void SpawnFurnaceBarrageBouldersAuthority();
	void BeginFireballChargeAuthority();
	void LaunchChargedFireballAuthority();
	void CancelActiveFireballAuthority();
	void HandleInterrupt(float DurationSeconds);
	void EnterDeathAuthority();
	void BeginDeathPresentationLocal();
	void StartDeathRagdollLocal();
	void TickDeathRagdollLocal(float DeltaSeconds);
	float ComputeTorsoVerticality(float& OutPelvisAboveFloor, float& OutHeadAboveFloor) const;
	bool HasTrueTorsoGroundSupport() const;
	void FreezeDeathRagdollPose(bool bFromPhysics);
	void ReleaseDeathRagdollBudget();
	void ExtinguishFurnacePresentationLocal(float FadeAlpha);
	void UpdateFurnaceEmbersLocal(float DeltaSeconds, bool bActive, bool bSurging);
	void FaceTargetWithLead(APawn* Target, float DeltaSeconds, float MaxYawDegPerSec, float LeadSeconds, float MaxLeadCm);
	void TickAnimationAndVisualsLocal(float DeltaSeconds);
	void PushAnimStateToInstance(float BlendSeconds);

	UFUNCTION() void OnRep_State();
	UFUNCTION() void OnRep_ActionSerial();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastImpactFeedback(FVector_NetQuantize Origin, bool bHeavySlam);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastWeakpointFlare(FVector_NetQuantize HitLocation);

	// Belly Furnace Core Weakspot Sphere (active on Server & Client!)
	UPROPERTY(VisibleAnywhere, Category = "GantryJuggernaut|Weakspot")
	TObjectPtr<USphereComponent> CoreWeakpointSphere;

	// Shadowless Molten-Amber Furnace Core Light (disabled on Dedicated Server!)
	UPROPERTY(VisibleAnywhere, Category = "GantryJuggernaut|Visual")
	TObjectPtr<UPointLightComponent> FurnaceGlowLight;

	// Live Burning Fire Niagara Component inside belly furnace (disabled on Dedicated Server!)
	UPROPERTY(VisibleAnywhere, Category = "GantryJuggernaut|Visual")
	TObjectPtr<UNiagaraComponent> FurnaceFireVFX;

	// 1-DC Rising Glowing Ember Sparks ISM attached to belly furnace (disabled on Dedicated Server!)
	UPROPERTY(VisibleAnywhere, Category = "GantryJuggernaut|Visual")
	TObjectPtr<UInstancedStaticMeshComponent> FurnaceEmbersISM;

	UPROPERTY(Transient) TObjectPtr<USkeletalMesh> BodyMeshAsset;
	UPROPERTY(Transient) TObjectPtr<UPhysicsAsset> CorpsePhysicsAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> BodyMaterialAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> FurnaceCoreMaterialAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> FurnaceFlameMaterialAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> FurnaceEmberMaterialAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> FurnaceFireSystemAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ImpactSfxAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BodyMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FurnaceCoreMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FurnaceFlameMID;

	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipIdle;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipMove;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipHookSweep;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCrusherSlam;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipFurnaceErupt;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipFireballCast;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipHit;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipStagger;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipDeath;

	UPROPERTY(ReplicatedUsing = OnRep_ActionSerial)
	uint32 ActionSerial = 0;

	TWeakObjectPtr<APawn> CombatTarget;
	TWeakObjectPtr<AGantryEmpoweredFireball> ActiveChargingFireball;
	TArray<TWeakObjectPtr<APawn>> HitVictimsThisSwing;

	float StateElapsed = 0.f;
	float ControlRemaining = 0.f;
	float SharedCooldownRemaining = 0.f;
	float HookSweepCooldownRemaining = 0.f;
	float CrusherSlamCooldownRemaining = 0.f;
	float FurnaceBarrageCooldownRemaining = 0.f;
	float FireballCastCooldownRemaining = 0.f;
	int32 ConsecutiveMeleeCount = 0;
	bool bSlamImpactFired = false;
	bool bBarrageBouldersSpawned = false;
	bool bFireballChargeSpawned = false;
	bool bFireballLaunched = false;
	bool bPreferCrusherNext = false;
	bool bPreferFireballNext = false;

	// Direct Zero-Float Heavy-Iron Chaos Ragdoll state (Client / Listen Server / Standalone; zero cost on DedicatedServer!)
	bool bDeathPrepared = false;
	bool bDeathRagdollActive = false;
	bool bDeathRagdollFrozen = false;
	bool bDeathRagdollFallback = false;
	bool bDeathBudgetOwned = false;
	bool bHasDeathFloorZ = false;
	bool bEmbersInitialized = false;
	float DeathFloorZ = 0.f;
	float DeathRagdollElapsed = 0.f;
	float DeathSettleRamp = 0.f;
	float DeathStableElapsed = 0.f;
	FVector LastDamageImpulseDir = FVector::ZeroVector;
	FVector DeathToppleDir = FVector::ForwardVector;
	FMonsterRagdollHandoff DeathHandoff;
	FMonsterMuscleDecayState DeathMuscleDecay;
	FPoseSnapshot FrozenCorpsePose;

	// Local presentation clocks
	float IdleClock = 0.f;
	float MoveClock = 0.f;
	float ActionClock = 0.f;
	float MoveBlendAlpha = 0.f;
	float FurnaceClock = 0.f;
	float WeakpointFlashAlpha = 0.f;
	uint32 LastSeenActionSerial = 0;
	EGantryJuggernautState LastPresentedState = EGantryJuggernautState::Idle;
};
