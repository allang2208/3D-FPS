#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterCoreStats.h"
#include "MagicCrystalConstructBoss.generated.h"

class AConstructPurpleVolleyArray;
class ASymbioticMeteorBarrage;
class UAnimSequence;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMonsterCombatComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USceneComponent;
class USkeletalMesh;
class USoundBase;
class USphereComponent;
class UStaticMesh;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ECrystalConstructPhase : uint8
{
	Phase1Mound     = 0,
	PhaseTransition = 1,
	Phase2Awakened  = 2,
};

UENUM(BlueprintType)
enum class ECrystalConstructState : uint8
{
	Idle            = 0,
	Chase           = 1,
	Returning       = 2,
	PhaseTransition = 3,
	CrystalSlam     = 4,
	CrystalVolley   = 5,
	ResonancePulse  = 6,
	GroundEruption  = 7,
	HitReaction       = 8,
	Staggered         = 9,
	Dead              = 10,
	SummonSpiders     = 11,
	CrystalGreatsword = 12,
	CrystalMeteor     = 13,
};

/**
 * Dual-Phase QuarryCavern Mine Dungeon Boss 「魔晶构造体」 (`AMagicCrystalConstructBoss`):
 *
 * - Phase 1 (100% -> 50% HP): Grounded mountain-shaped sapphire crystal & dark quarry basalt mound
 *   (`SM_MagicCrystalConstruct_Phase1Mound`). Completely immovable, 100% immune to all debuffs, CC,
 *   knockback, parry, and toughness break. Defends itself with ResonancePulse, cascading GroundEruption
 *   vein spikes, and CrystalVolley from the summit.
 * - 50% HP Transition (`PhaseTransition`, 1.35s): Clamps at 50% HP, becomes briefly invulnerable while
 *   fissure glow surges & rocks tremble (0.00-0.60s), then detonates 360° into 32 Chaos physics
 *   basalt+crystal shatter chunks (`SM_MagicCrystalConstruct_Debris_01..04`) + shockwave burst,
 *   cleanly revealing the awakened Phase 2 Construct with `A_Construct_Phase2Emerge`.
 * - Phase 2 (50% -> 0% HP): Floating 389 cm (1.25x scaled) photorealistic royal-sapphire crystal humanoid construct
 *   (`SK_MagicCrystalConstruct_Phase2`, 39 rigid bones, 10 authored 60fps AnimSequences). Full mobility,
 *   takes normal debuffs & toughness breaks, fights with CrystalSlam, CrystalVolley (10s purple sigil),
 *   ResonancePulse, GlacialDomain, SummonSpiders, and 3.75x Colossal Greatsword, surrounded by ethereal
 *   orbiting blue glow veils (`M_MagicCrystalConstruct_EtherealAura`), 44 rising sapphire motes
 *   (`M_BlueCrystalKnight_AuraMote`), and shadowless compliant cool sapphire core lighting.
 * - +0 MB crystal/rock texture VRAM (reuses approved `M_BlueCrystalKnight_Crystal`,
 *   `M_BlueCrystalSpider_HostRock`, and `M_BlueCrystalKnight_AuraMote`).
 * - Full SP/MP replication + zero cosmetic/VFX/light/audio overhead on `NM_DedicatedServer`.
 */
UCLASS(Blueprintable)
class FPSGAME_API AMagicCrystalConstructBoss : public ACharacter
{
	GENERATED_BODY()

public:
	AMagicCrystalConstructBoss(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	/** Uniform +25% Boss stature & combat scale factor shared across meshes, hitboxes, attack ranges, and VFX. */
	static constexpr float ModelScale        = 1.25f;
	static constexpr float CapsuleRadius     = 75.f;   // 60 * 1.25
	static constexpr float CapsuleHalfHeight = 128.f;  // ceil(102 * 1.25)

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer) override;
	virtual void LaunchCharacter(FVector LaunchVelocity, bool bXYOverride, bool bZOverride) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Editor/QA hook: refreshes current phase visuals & aura for offline capture. */
	UFUNCTION(BlueprintCallable, Category = "CrystalConstruct|Debug")
	void RefreshVisualsForQA();

	/** Editor/QA hook: forces Phase 1 -> 50% explosion -> Phase 2 immediately. */
	UFUNCTION(BlueprintCallable, Category = "CrystalConstruct|Debug")
	void TriggerPhaseTransitionImmediate();

	/** Editor authoring helper: bakes crisp CTF_UseSimpleAsComplex hit capsules on SK_MagicCrystalConstruct_Phase2. */
	UFUNCTION(BlueprintCallable, Category = "CrystalConstruct|Editor")
	static bool PrepareConstructPhysics(USkeletalMesh* InMesh, bool bApply = true);

	/** Central glowing mana core weakspot check (Phase 1 front geode core & Phase 2 chest core -> guaranteed ranged crit!). */
	bool IsWeakpointHit(const FHitResult& Hit) const;
	/** World-space aim point follows the geode and then the awakened chest. */
	FVector GetCoreWorldCenter() const;

	// UMonsterCombatComponent & MonsterBT integration
	bool IsDead() const { return State == ECrystalConstructState::Dead || Health <= 0.f; }
	bool IsPhase1Immovable() const { return Phase != ECrystalConstructPhase::Phase2Awakened; }
	bool IsControlled() const { return State == ECrystalConstructState::Staggered || State == ECrystalConstructState::HitReaction; }
	bool IsBusy() const;
	bool CanAttackTarget(APawn* Victim) const;
	bool TryStartAttack(APawn* Victim);
	void SetLocomotion(bool bMoving, bool bReturning);
	void SetCombatTarget(APawn* Target) { CombatTarget = Target; }
	void FaceCombatTarget(APawn* Target, float DeltaSeconds, float MaxYawDegPerSec = 260.f);
	void ReachedHome();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "CrystalConstruct")
	TObjectPtr<UMonsterCombatComponent> Combat;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|Stats")
	int32 Level = 10;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|Stats")
	EMonsterRank Rank = EMonsterRank::Boss;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "CrystalConstruct|Stats")
	float MaxHealth = 11000.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "CrystalConstruct|Stats")
	float Health = 11000.f;

	/** 二阶段觉醒后生命池倍率（2026-12-13 用户拍板：P2 生命值 ×1.5，5,500→8,250，血条维持 50% 连续衔接）。 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|Stats", meta = (ClampMin = "1.0"))
	float Phase2HealthMultiplier = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|Stats")
	int32 ExperienceReward = 500;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|AI")
	float MoveSpeed = 350.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|AI")
	float AggroRange = 2800.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|AI")
	float LeashRange = 5400.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|AI")
	float StopRange = 450.f;

	/** Shared internal cooldown enforced after every attack/spell finishes (mirrors AScorchedFireMage::SharedSpellCooldownSeconds). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrystalConstruct|Combat", meta = (Units = "s", ClampMin = "0"))
	float SharedAttackCooldownSeconds = 2.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_Phase, Category = "CrystalConstruct|State")
	ECrystalConstructPhase Phase = ECrystalConstructPhase::Phase1Mound;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_State, Category = "CrystalConstruct|State")
	ECrystalConstructState State = ECrystalConstructState::Idle;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "CrystalConstruct|AI")
	FVector HomeLocation = FVector::ZeroVector;

private:
	void EnsureAssetsLoaded();
	void SnapPhase1ToFloorAuthority();
	void ApplyPhase1ImmunityAndLock(bool bEnableImmovableImmunity);
	void ApplyPhaseVisualsLocal();
	void InitDynamicGlowMIDsAndMotesLocal();
	void TickEtherealAuraVFXLocal(float DeltaSeconds);
	void TickCoreVFXLocal(float DeltaSeconds, float CoreIntensity, float ChargeAlpha);
	void TickPhase2AnimationLocal(float DeltaSeconds);
	void SyncAnimationForCurrentState(bool bForceRestart = false);
	FVector GetCoreWorldForward() const;

	void StartPhaseTransitionAuthority();
	void ExecuteTransitionExplosionAuthority();
	void CompletePhaseTransitionAuthority();

	void StartSkill(ECrystalConstructState NewSkill);
	void FinishSkillToIdleAuthority();
	void TickActiveSkill(float DeltaSeconds);
	void ExecuteCrystalSlamImpact();
	void ExecuteResonancePulseImpact();
	void ExecuteGroundEruptionSpawn();
	void ExecuteSummonSpidersAuthority();
	void ExecuteCrystalGreatswordSpawn();
	int32 CountLivingSummonedSpiders();
	bool FindSpiderSummonSpot(const FVector& Origin, const FVector& Forward, float AngleDeg, float DistCM, const TArray<FVector>& UsedSpots, FVector& OutGround) const;
	void HandleInterrupt(float DurationSeconds);
	void EnterDeath();
	void SpawnDebrisExplosionLocal(int32 Count, float SpeedMin, float SpeedMax, float UpMin, float UpMax, float ScaleMin, float ScaleMax);
	void PlayDeathShatterLocal();
	void FaceTargetSmooth(float DeltaSeconds, float MaxYawDegPerSec, float LeadSeconds = 0.f, float MaxLeadCm = 0.f);

	UFUNCTION() void OnRep_Phase();
	UFUNCTION() void OnRep_State();
	UFUNCTION() void OnRep_SkillCue();
	UFUNCTION() void OnRep_TransitionExploded();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastImpactBurst(FVector_NetQuantize Origin, bool bLargePulse);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastCoreWeakspotFlash(FVector_NetQuantize HitLoc);

	UFUNCTION(NetMulticast, Reliable)
	void MulticastPhaseExplosion(bool bDetonation);

	// Central Glowing Core Weakspot Hit Volume (Phase 1 geode cavity / Phase 2 ChestVortex socket; active on Server & Client!)
	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Weakspot")
	TObjectPtr<USphereComponent> CoreWeakpointSphere;

	// Multi-Layer AAA Central Sapphire Mana Singularity VFX Assembly (skipped on DedicatedServer)
	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<USceneComponent> CoreVisualRoot;

	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> CoreAbyssMesh;

	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> CoreSingularityMesh;

	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> CoreVortexSwirlMesh;

	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> CoreArcRingsMesh;

	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> CoreCoronaRaysMesh;

	// 1-Draw-Call Swirling Inward Core Plasma Sparks ISM (24 instances, skipped on DedicatedServer)
	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UInstancedStaticMeshComponent> CoreSparksISM;

	UPROPERTY(Transient)
	TObjectPtr<UNiagaraComponent> CoreInwardMistFX;

	// Phase 1 Mountain StaticMesh + Orbiting Ethereal Blue Glow Veil
	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> Phase1MoundMesh;

	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> Phase1AuraMesh;

	// Phase 2 Orbiting Ethereal Blue Glow Veil (attached to GetMesh() = SK_MagicCrystalConstruct_Phase2)
	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UStaticMeshComponent> Phase2AuraMesh;

	// 1-Draw-Call Orbiting Rising Sapphire Motes ISM (44 instances, skipped on DedicatedServer)
	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UInstancedStaticMeshComponent> AuraMotesISM;

	// Compliant Shadowless Cool Sapphire Core Glow Light (ue5-lighting-workflow, skipped on DedicatedServer)
	UPROPERTY(VisibleAnywhere, Category = "CrystalConstruct|Visual")
	TObjectPtr<UPointLightComponent> CoreAuraLight;

	// Loaded Asset References
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> Phase1MoundAsset;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> Phase1AuraAsset;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> Phase2AuraAsset;
	UPROPERTY(Transient) TObjectPtr<USkeletalMesh> Phase2MeshAsset;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> DebrisMeshAssets;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> ShardMeshAsset;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> AuraMoteMatAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> PulseSoundAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> DeathSoundAsset;
	UPROPERTY(Transient) TObjectPtr<USoundBase> VolleyCastSoundAsset;

	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CoreAbyssAsset;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CoreSingularityAsset;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CoreVortexSwirlAsset;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CoreArcRingsAsset;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> CoreCoronaRaysAsset;
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> CoreInwardMistAsset;

	UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> MoveClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> EmergeClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> SlamClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> VolleyClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PulseClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> EruptionClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> HitClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> StaggerClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> DeathClip;

	UPROPERTY(Transient) TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> CrystalGlowMIDs;
	UPROPERTY(Transient) TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> VortexCoreMIDs;
	UPROPERTY(Transient) TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> EtherealAuraMIDs;
	UPROPERTY(Transient) TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> CoreDynamicMIDs;

	UPROPERTY(ReplicatedUsing = OnRep_SkillCue)
	uint16 SkillCueSerial = 0;

	UPROPERTY(ReplicatedUsing = OnRep_TransitionExploded)
	bool bTransitionExploded = false;

	TWeakObjectPtr<APawn> CombatTarget;
	TWeakObjectPtr<AConstructPurpleVolleyArray> ActivePurpleVolleyArray;
	TWeakObjectPtr<ASymbioticMeteorBarrage> ActiveMeteorBarrage;
	TArray<TWeakObjectPtr<AActor>> SummonedSpiders;
	FTimerHandle DeathShatterTimer;
	float ActionElapsed = 0.f;
	float ControlRemaining = 0.f;
	float AuraClock = 0.f;
	float ExplosionFlashRemaining = 0.f;
	float CoreHitFlashRemaining = 0.f;
	float CoreChargeAlpha = 0.f;
	float AnimIdleTime = 0.f;
	float AnimMoveTime = 0.f;
	float AnimMoveAlpha = 0.f;
	float AnimStaggerTime = 0.f;
	float AnimDeathTime = 0.f;
	float AnimEmergeTime = 0.f;
	uint32 AnimActionSerial = 0;
	float GlobalSkillCooldownRemaining = 0.f;
	float SlamCooldownRemaining = 0.f;
	float VolleyCooldownRemaining = 2.5f;
	float PulseCooldownRemaining = 5.0f;
	float EruptionCooldownRemaining = 3.8f;
	float SummonCooldownRemaining = 8.0f;
	float GreatswordCooldownRemaining = 4.5f;
	float MeteorCooldownRemaining = 3.2f;
	static constexpr float MinGlobalAttackCooldown = 2.0f;
	static constexpr int32 MaxLivingSummonedSpiders = 2;
	uint16 LastSeenSkillCue = 0;
	bool bAssetsLoaded = false;
	bool bAuraVfxInitialized = false;
	// Authority only: first accepted hit per companion per phase, never per-frame logging.
	uint8 ReportedAllyHits = 0;
	bool bPhase1ImmunityActive = false;
	bool bPhase2HealthScaled = false;
	bool bSkillImpactFired = false;
	bool bTransitionVfxExplodedLocal = false;
	bool bDeathShatterPlayed = false;
	bool bPhase2EmergeSettling = false;
	float Phase2EmergeHoldRemaining = 0.f;

	static constexpr float TransitionExplodeTime = 0.60f;
	static constexpr float TransitionTotalTime   = 1.35f;
	static constexpr float DeathShatterDelay     = 0.42f;
};
