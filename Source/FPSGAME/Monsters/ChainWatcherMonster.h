#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "MonsterRagdollPhysics.h"
#include "ChainWatcherMonster.generated.h"

class UAnimSequence;
class UAudioComponent;
class UChainWatcherAnimInstance;
class UDecalComponent;
class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMonsterCombatComponent;
class UPointLightComponent;
class USceneComponent;
class USkeletalMesh;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
class UStaticMeshComponent;

class AChainWatcherMonster;

DECLARE_MULTICAST_DELEGATE_TwoParams(FOnChainWatcherDefeated, AChainWatcherMonster*, AController*);

UENUM(BlueprintType)
enum class EChainWatcherState : uint8
{
	Idle      = 0,
	Chase     = 1,
	Returning = 2,
	Attack    = 3,
	Stagger   = 4,
	Dead      = 5,
};

UENUM(BlueprintType)
enum class EChainWatcherAttackKind : uint8
{
	LanternWhipSweep = 0, // 攻击方式 1：右手 6 链提灯离心广角横甩（物理重击 + 离心击退 + 5 秒 40% 减速 + 破障）
	EyeballLaser     = 1, // 攻击方式 2：复用树精眼球虚空激光（6 灯虹吸蓄能 1.35s → 2.40s 追踪魔伤激光 → 0.65s 收势）
	GroundSlamAOE    = 2, // 攻击方式 3：双手高举裂地砸击 AOE（1.07s 预警圈高举蓄势 → 460 cm 360° 紫色冲击波 + 2 秒全范围眩晕 + 破障）
};

USTRUCT()
struct FChainWatcherActionCue
{
	GENERATED_BODY()
	UPROPERTY() uint8 Serial = 0;
	UPROPERTY() uint8 AttackKind = 0;
	UPROPERTY() uint8 SlamLeadCm = 0;
	UPROPERTY() double StartServerTime = -1.0;
};

/** Replicated server-clock payload for Attack 2 Eyeball Void Laser (reusing RootseerLord SM6 beam/audio assets). */
USTRUCT(BlueprintType)
struct FChainWatcherLaserState
{
	GENERATED_BODY()

	UPROPERTY() uint32 Serial = 0;
	UPROPERTY() bool bActive = false;
	UPROPERTY() bool bFiring = false;
	UPROPERTY() double StartServerTime = 0.0;
	UPROPERTY() FVector_NetQuantizeNormal AimDir = FVector::ForwardVector;
	UPROPERTY() FVector_NetQuantize10 BeamEnd = FVector::ZeroVector;
};

/**
 * 锁链观者 (AChainWatcherMonster — 树篱迷宫异位面 · Lv7 精英级巨型眼球提灯构装体):
 * - 290 cm 高大驼背巨汉：巫婆同款暗灰裂纹皮肤与破烂黑衣、硕大深红血丝眼球头颅（eyeball_core 要害弱点）、
 *   右拳紧攥锻铁总环垂提 6 盏 100% 等大哥特风冷青魔晶铁笼提灯（3->2->1 葡萄串物理结构，47+1 根独立链节与眼球骨）。
 * - 完整接入 IMonsterAIContract + UMonsterCharacterMovementComponent + UMonsterCombatComponent + BT_Monster
 *   四层防卡死寻路（显式解耦 NavAgentProps 50x312 绑定 RecastNavMesh-BlindSupplicantM07）、
 *   客户端 60Hz 6 链弹簧单摆物理摆动与眼球盯防、Miner V4 / Scheme C V2 衰减 SLERP 死亡布娃娃与 UHumanoidRagdollBudget。
 * - 专属攻击 1（甩灯笼横甩 · MotionBricks FP16 × 480Hz 离心物理烘焙）：
 *   2.20s，0.00~0.64s 右外大弧蓄力瞄准 → 0.80~1.18s 跨步 156° 广角高速离心横扫（365 cm 触达、1.35× 物理伤害、强力离心击退 + 冰墙/防御木栅破障）→ 1.35~2.20s 重物自然下垂收势。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API AChainWatcherMonster : public ACharacter, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	AChainWatcherMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Editor authoring: populates 18-body anatomical hitbox + Miner-Standard V4 ragdoll PhysicsAsset on SK_ChainWatcher. */
	UFUNCTION(BlueprintCallable, Category = "ChainWatcher|Authoring")
	static bool PrepareChainWatcherPhysics(USkeletalMesh* InMesh);

	/** Editor authoring: extracts & binds 1:1 coincident Chaos Cloth on SK_ChainWatcher tattered loincloth flaps (WitchRebuilt/LanternHusk standard). */
	UFUNCTION(BlueprintCallable, Category = "ChainWatcher|Authoring")
	static bool PrepareChainWatcherLoinclothCloth(USkeletalMesh* InMesh);

	/** Editor headless audit: spawns AChainWatcherMonster on a flat Z=0 floor, triggers real Scheme C V2 death ragdoll, ticks Chaos 4.5s, and logs exact resting bone Zs. */
	UFUNCTION(BlueprintCallable, Category = "ChainWatcher|Authoring")
	static bool RunHeadlessRagdollFloorAudit();

	/** Editor headless D3D12 visual QA: renders live Chaos Cloth -> Death -> Scheme C V2 Ragdoll -> Frozen Corpse in real D3D12. */
	UFUNCTION(BlueprintCallable, Category = "ChainWatcher|Authoring")
	static bool RunHeadlessDeathD3D12QA(const FString& OutDir, bool bReproduceV38SuspendedCloth = false);

	/** Editor headless D3D12 visual QA: renders Attack 3 GroundSlamAOE purple reused shockwave VFX timeline + verifies 5s Slow / 2s Stun parameters. */
	UFUNCTION(BlueprintCallable, Category = "ChainWatcher|Authoring")
	static bool RunHeadlessPurpleSlamD3D12QA(const FString& OutDir);

	/** Editor headless D3D12 visual & functional QA: audits Lantern Watcher (Lord/eyeball drop/CorpseFollow 0-cloth death), Eyeless Watcher, Frenzied Variant & Crimson Event 「游荡的观者」. */
	UFUNCTION(BlueprintCallable, Category = "ChainWatcher|Authoring")
	static bool RunHeadlessLanternEyelessSuiteQA(const FString& OutDir);

	/** Editor headless D3D12 visual & numeric QA: runs LIVE UChainWatcherAnimInstance + FMonsterSurfaceGroundingNode during AttackEyeBeam on flat & sloped floors. */
	UFUNCTION(BlueprintCallable, Category = "ChainWatcher|Authoring")
	static bool RunHeadlessEyeLaserFootGroundQA(const FString& OutDir);

	/** Giant eyeball head / eyeball_core weakspot check (called by ColdSteelSkills::IsCriticalHit). */
	virtual bool IsWeakpointHit(const FHitResult& Hit) const;

	/** Server-only: promotes to 「发狂的提灯观者」 (HP +50%, ATK +25%, Crit +25%, suppresses eyeball refund drop). */
	void ApplyFrenziedModifier();

	/** Server-only: applies T4 Agility stealth-ambush debuff (HP -50%, ATK -25%). */
	void ApplyAmbushDebuff();

	/** True when this watcher is permitted to cast Attack 2 (Eyeball Void Laser); disabled on AEyelessWatcherMonster. */
	virtual bool AllowsEyeLaserAttack() const { return bCanUseEyeLaser; }

	/** Server-side multicast fired once on authoritative death (used by wanderingWatcher random event). */
	FOnChainWatcherDefeated OnDefeated;

	/** World-space center of the giant eyeball core (shared by laser origin & server fallback). */
	UFUNCTION(BlueprintPure, Category = "ChainWatcher|Combat")
	FVector GetMagicEyeLocation() const;

	/** World-space front cornea exit muzzle for Attack 2 Eyeball Laser. */
	UFUNCTION(BlueprintPure, Category = "ChainWatcher|Combat")
	FVector GetMagicEyeMuzzleLocation() const;

	// ── UHumanoidRagdollBudget Contract ──────────────────────────────────
	int32 SimulatedBodyCount() const;
	bool CanReleaseCorpseBudget() const;
	void FreezeForBudget();

	// ── IMonsterAIContract ───────────────────────────────────────────────
	virtual bool IsMonsterDead() const override { return State == EChainWatcherState::Dead || Health <= 0.f; }
	virtual bool IsMonsterControlled() const override;
	virtual bool IsMonsterBusy() const override { return State == EChainWatcherState::Attack || State == EChainWatcherState::Stagger || State == EChainWatcherState::Dead; }
	virtual bool IsMonsterKnockedDown() const override { return false; }
	virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
	virtual void SetMonsterTarget(APawn* NewTarget) override;
	virtual bool CanMonsterAttack(APawn* Candidate) const override;
	virtual bool TryStartMonsterAttack(APawn* Candidate) override;
	virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) override;
	virtual float GetMonsterAggroRange() const override { return AggroRange; }
	virtual float GetMonsterLeashRange() const override { return LeashRange; }
	virtual float GetMonsterStopRange() const override { return 260.f; }
	virtual FVector GetMonsterHome() const override { return HomeLocation; }
	virtual void OnMonsterReachedHome() override;
	virtual void InterruptMonsterAttack(float Seconds) override;
	virtual void FinishMonsterHitReaction() override;
	virtual void CancelMonsterAttack() override;
	virtual void FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds) override;
	virtual float GetMonsterVerticalTolerance() const override { return 180.f; }
	virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
	virtual bool KeepPathOnMonsterAttackHandoff() const override { return true; }
	virtual bool OwnsMonsterReactionPresentation() const override { return true; }

	// ── Core Stats & Profile (HedgeMaze Lv12 Lord Giant: 提灯观者, +50%~100% over MineCavern) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") FText DisplayName = FText::FromString(TEXT("提灯观者"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") int32 Level = 12;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") EMonsterRank Rank = EMonsterRank::Lord;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats", Replicated) float MaxHealth = 5400.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Stats", Replicated) float Health = 5400.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") int32 PhysicalDefense = 74;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") int32 MagicDefense = 68;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") int32 CriticalResistance = 30;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") float PhysicalAttack = 88.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") float MagicAttack = 88.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") float CritChanceBonusPct = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") float CritDamageBonus = 0.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Stats") int64 ExperienceReward = 980;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser") bool bCanUseEyeLaser = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Loot") bool bDropsHorrificEyeballOnDeath = true;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_VariantKind, Category = "ChainWatcher|Stats") uint8 VariantKind = 0;

	// ── Locomotion & AI Ranges ───────────────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|AI", meta = (Units = "cm")) float AggroRange = 2100.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|AI", meta = (Units = "cm")) float LeashRange = 3800.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|AI", meta = (Units = "cm/s")) float PatrolWalkSpeed = 125.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|AI", meta = (Units = "cm/s")) float ChaseMoveSpeed = 300.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|AI", meta = (Units = "s")) float CorpseSeconds = 14.f;

	// ── Death Presentation & Scheme C V2 Ground-Settling Ragdoll (24 bodies incl. 6 dynamic floor-sprawling lanterns) ─────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|DeathRagdoll") bool bDeathRagdoll = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|DeathRagdoll", meta = (ClampMin = "0.20", ClampMax = "0.80")) float DeathRagdollFraction = 0.54f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|DeathRagdoll", meta = (Units = "cm/s")) float RagdollImpulseSpeed = 110.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|DeathRagdoll", meta = (Units = "kg")) float RagdollTotalMassKg = 185.f;

	// ── Attack 1: 6-Lantern Fast High-Power Centrifugal Whip Sweep (1.60s · 2x Faster Release & Heavy Impact + 5s Slow) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "cm")) float LanternWhipTriggerRange = 325.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "cm")) float LanternWhipHitRange = 365.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip") float LanternWhipHalfArcDeg = 78.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip") float LanternWhipDamageMultiplier = 1.10f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "cm/s")) float LanternWhipKnockbackSpeed = 620.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "cm/s")) float LanternWhipKnockbackLift = 185.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "s", ClampMin = "0")) float LanternWhipSlowSeconds = 5.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (ClampMin = "0", ClampMax = "0.90")) float LanternWhipSlowPercent = 0.40f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "s")) float LanternWhipCooldown = 2.6f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "s")) float LanternWhipTrackUntil = 0.32f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "s")) float LanternWhipHitStart = 0.38f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|LanternWhip", meta = (Units = "s")) float LanternWhipHitEnd = 0.66f;

	// ── Attack 2: Giant Eyeball Void Laser (Reused RootseerLord SM6 Beam + 6-Lantern Siphon) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "cm", ClampMin = "400")) float EyeLaserMaxRange = 1950.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "s", ClampMin = "0.4")) float EyeLaserChargeDuration = 1.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "s", ClampMin = "0.5")) float EyeLaserFireDuration = 2.40f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "s", ClampMin = "0.1")) float EyeLaserRecoverDuration = 0.65f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "s", ClampMin = "0.05")) float EyeLaserTickInterval = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "cm", ClampMin = "12")) float EyeLaserBeamRadius = 34.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (ClampMin = "0.05")) float EyeLaserDamageMultiplier = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "s", ClampMin = "1.0")) float EyeLaserCooldown = 9.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "deg/s")) float EyeLaserChargeTurnRateDeg = 150.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|EyeLaser", meta = (Units = "deg/s")) float EyeLaserFireTrackRateDeg = 40.f;

	// ── Attack 3: Towering Overhead Ground Slam AOE (2.30s · Impact @ 1.07s · 360° Purple Shockwave + 2s Stun) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "cm")) float GroundSlamTriggerRange = 380.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "cm")) float GroundSlamInnerRadius = 260.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "cm")) float GroundSlamOuterRadius = 460.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam") float GroundSlamInnerDamageMultiplier = 1.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam") float GroundSlamOuterDamageMultiplier = 0.95f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "s", ClampMin = "0")) float GroundSlamInnerStunSeconds = 2.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "s", ClampMin = "0")) float GroundSlamOuterStunSeconds = 2.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "cm/s")) float GroundSlamInnerKnockbackSpeed = 540.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "cm/s")) float GroundSlamInnerKnockbackLift = 280.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "cm/s")) float GroundSlamOuterKnockbackSpeed = 360.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "cm/s")) float GroundSlamOuterKnockbackLift = 170.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "s")) float GroundSlamCooldown = 6.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "s")) float GroundSlamTrackUntil = 0.72f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Combat|GroundSlam", meta = (Units = "s")) float GroundSlamImpactTime = 1.07f;

	// ── 60fps Dedicated Animation Suite ───────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> WalkClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> ChaseClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> HitClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> DeathClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> AttackLanternWhipClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> AttackEyeBeamClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "ChainWatcher|Animation") TObjectPtr<UAnimSequence> AttackGroundSlamClip;

	// ── Components ───────────────────────────────────────────────────────
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Components") TObjectPtr<UMonsterCombatComponent> Combat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Visual") TObjectPtr<UPointLightComponent> LanternClusterLight;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Combat|GroundSlam") TObjectPtr<UDynamicMeshComponent> SlamWarningRing;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Laser") TObjectPtr<UInstancedStaticMeshComponent> LaserStreamsISM;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Laser") TObjectPtr<UStaticMeshComponent> LaserBeamMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Laser") TObjectPtr<UStaticMeshComponent> LaserEyeOrbMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Laser") TObjectPtr<UStaticMeshComponent> LaserImpactOrbMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Laser") TObjectPtr<UStaticMeshComponent> LaserImpactRingMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "ChainWatcher|Laser") TObjectPtr<UPointLightComponent> LaserImpactLight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_LaserState, Category = "ChainWatcher|Laser")
	FChainWatcherLaserState LaserState;

protected:
	UFUNCTION() void OnRep_State();
	UFUNCTION() void OnRep_ActionCue();
	UFUNCTION() void OnRep_LaserState();
	UFUNCTION() void OnRep_VariantKind();

	virtual const TCHAR* GetBodyMeshPath() const;
	virtual const TCHAR* GetCorpseMeshPath() const;
	void EnsureAssetsLoaded();
	void ApplyVariantPresentationLocal();
	float ApplyWatcherAttackCrit(APawn* Victim, float RawDamage) const;
	void DropHorrificEyeballOnDeath(AController* EventInstigator);
	bool UseCorpsePresentation();
	double ServerClock() const;
	bool SyncAttackCueFromRep();
	bool SelectAttackFor(APawn* Candidate, EChainWatcherAttackKind& OutKind) const;
	UAnimSequence* GetClipFor(EChainWatcherAttackKind Kind) const;
	float GetDurationFor(EChainWatcherAttackKind Kind) const;
	void StepActiveAttack(float PrevTime, float CurTime, float DeltaSeconds);
	void EvaluateLanternWhipArc();
	void ApplyLocalWhipImpactTremor(float CurTime, float DeltaSeconds);

	// ── Attack 3: Overhead Ground Slam AOE ───────────────────────────────
	void ComputeGroundSlamEpicenter(FVector& OutOrigin, FVector& OutNormal) const;
	void EvaluateGroundSlamAOE();
	void UpdateGroundSlamWarningLocal(float CurTime);
	void HideSlamWarningRing();
	UFUNCTION(NetMulticast, Unreliable)
	void MulticastGroundSlamImpactFX(FVector_NetQuantize SlamOrigin, FVector_NetQuantizeNormal SlamNormal, float RadiusCM);

	// ── Attack 2: Eyeball Void Laser (implemented in ChainWatcherLaserAttack.cpp) ──
	FVector TraceMagicBeam(const FVector& From, const FVector& To) const;
	FVector ComputeCoverSafeLeadPoint(const APawn* Target, const FVector& SightOrigin, float LeadSeconds, float MaxLeadCm, float LeadStrength) const;
	bool CanCastEyeLaser(APawn* Candidate, double Now) const;
	bool StartEyeLaserServer(APawn* Candidate, double Now);
	void TickEyeLaserServer(float DeltaSeconds);
	void ApplyEyeLaserDamageTick(const FVector& From, const FVector& To);
	void StopEyeLaserServer(double Now, bool bWasInterrupted);
	void InitLaserVisualsAndAudioLocal();
	void HideLaserVisualsLocal(bool bPlayTailAudio = false);
	void UpdateLaserPresentationLocal(float DeltaSeconds);
	void UpdateLanternToEyeChargeStreamsLocal(const FVector& EyeMuzzle, float ChargeAlpha, float ClockSec);
	void UpdateLaserFireStreamsLocal(const FVector& EyeMuzzle, const FVector& Dir, float Length, float FireElapsed, bool bHitSolid);
	void UpdateLaserAudioLocal(bool bCharging, bool bFiring, float ChargeAlpha, float FireElapsed, const FVector& EyeMuzzle);
	void StopLaserAudioLocal(bool bWithTail);
	void ApplyLocalBeamImpactCameraTremor(const FVector& EyeMuzzle, const FVector& BeamEnd, float PulseBeat, float DeltaSeconds);
	void SetState(EChainWatcherState NewState);
	void ApplyStatePresentation(bool bForce = false);
	void UpdateLocomotionPresentation(float DeltaSeconds);
	void UpdateClothSimulation(float DeltaSeconds);
	void DisableLoinclothClothPermanently();
	void UpdateLanternVisuals(float DeltaSeconds);
	bool GetLocalViewerLocation(FVector& OutLocation) const;
	UChainWatcherAnimInstance* GetWatcherAnimInstance() const;

	// Death Ragdoll (Scheme C V2)
	void StartDeathPresentation();
	void StartDeathRagdoll();
	void FreezeDeathRagdoll();
	void ReleaseDeathRagdollBudget();
	void ComputeDeathMomentum(FVector& OutExtraLinear, FVector& OutAngular) const;
	bool TraceWalkableDeathFloor(const FVector& Origin, float TraceUp, float TraceDown, FHitResult& OutHit) const;
	bool ComputeLowestDeathSurfaceZ(double& OutLowestSurfaceZ) const;
	float UpdatePreRagdollDeathGrounding(float DeltaSeconds);

	UPROPERTY(ReplicatedUsing = OnRep_State)
	EChainWatcherState State = EChainWatcherState::Idle;

	UPROPERTY(ReplicatedUsing = OnRep_ActionCue)
	FChainWatcherActionCue ActionCue;

	UPROPERTY(Replicated)
	TWeakObjectPtr<APawn> TrackedTarget;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal ReplicatedDeathPushDir = FVector::ZeroVector;

	UPROPERTY(Replicated)
	uint8 ReplicatedDeathHitZone = 0;

private:
	FVector HomeLocation = FVector::ZeroVector;
	bool bAssetsLoaded = false;
	float StateElapsed = 0.f;
	float StaggerDuration = 0.9f;
	float SmoothedSpeed2D = 0.f;
	float PrevYawDeg = 0.f;
	bool bHasPrevYaw = false;

	// Attack runtime state (server-authoritative damage + client cue sync)
	EChainWatcherAttackKind ActiveAttackKind = EChainWatcherAttackKind::LanternWhipSweep;
	uint8 LastHandledCueSerial = 0;
	double NextAnyAttackAt = 0.0;
	double NextLanternWhipAt = 0.0;
	double NextGroundSlamAt = 0.0;
	double NextEyeLaserAt = 0.0;
	bool bPreferGroundSlamNext = false;
	bool bGroundSlamImpacted = false;
	bool bSlamWarningBuilt = false;
	FVector LastSlamWarningLoc = FVector::ZeroVector;
	TSet<TWeakObjectPtr<AActor>> MeleeHitActors;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SlamWarningRingMaterial;
	UPROPERTY(Transient) TObjectPtr<USoundBase> GroundSlamImpactSound;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> GroundSlamAttenuation;
	UPROPERTY(Transient) TObjectPtr<USoundConcurrency> GroundSlamConcurrency;

	// Attack 2 Eyeball Laser runtime state (server + client-only visuals/audio)
	mutable TWeakObjectPtr<APawn> CachedLaserTarget;
	mutable double CachedLaserEvalTime = -100.0;
	mutable bool bCachedLaserReady = false;
	FVector ServerLaserAimDir = FVector::ForwardVector;
	FVector LastVisibleLaserAimPoint = FVector::ZeroVector;
	bool bHasLastVisibleLaserAimPoint = false;
	int32 LaserDamageTicksEmitted = 0;

	bool bLaserVisualsInitialized = false;
	bool bHasSmoothedClientBeamEnd = false;
	FVector SmoothedClientBeamEnd = FVector::ZeroVector;
	float LaserLocalVisualClock = 0.f;
	float LiveLaserChargeAlpha = 0.f;
	float LiveLaserFireAlpha = 0.f;
	float LiveLaserPulseBeat = 0.f;
	uint32 LaserAudioSerial = 0;
	bool bLaserAudioChargeActive = false;
	bool bLaserAudioFireActive = false;
	TArray<FTransform> LaserStreamPoses;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserStreamsMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserBeamMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserEyeOrbMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserImpactOrbMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserImpactRingMID;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> LaserSustainAudio;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> LaserEdgeAudio;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserAttackSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserLoopSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserTailSound;

	// Client-only visuals & MID dirty caching
	UPROPERTY(Transient) TObjectPtr<USkeletalMesh> CorpseVisualMesh;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrystalCoreMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> EyeballMID;
	float GlowPulseClock = 0.f;
	float GlowUpdateAccum = 0.f;
	float LastCoreBoost = -1.f;
	float LastEyeGlow = -1.f;
	float LastLightIntensity = -1.f;

	// Client-only Chaos Cloth runtime hysteresis & divergence guard
	bool bWantsClothSimulation = false;
	bool bCorpseVisualPrepared = false;
	bool bVariantStatsApplied = false;
	float ClothResumeCooldown = 0.f;

	// Death ragdoll runtime state (client-only)
	FVector IncomingHitDirection = FVector::ZeroVector;
	FName IncomingHitBone = NAME_None;
	FTimerHandle DeathRagdollTimer;
	FMonsterRagdollHandoff DeathRagdollHandoff;
	FMonsterMuscleDecayState DeathMuscleDecay;
	float ActiveDeathHandoffTime = -1.f;
	float DeathFallVelocityZ = 0.f;
	float DeathGroundZ = 0.f;
	float SmoothedDeathSlopePitchDeg = 0.f;
	int32 DeathFreezeRetryCount = 0;
	bool bHasDeathGroundZ = false;
	bool bDeathAnimRetired = false;
	bool bDeathPresentationStarted = false;
	bool bDeathRagdollActive = false;
	bool bDeathCorpseFrozen = false;
	bool bDeathRagdollBudgetOwned = false;
};

/**
 * Client-only, zero-replication purple shockwave VFX for AChainWatcherMonster Attack 3 (GroundSlamAOE).
 * Purely reuses existing AlwaysCook shockwave/dust/crater/rubble assets (+0.00 MB VRAM, 0 Dedicated Server cost):
 *   - Primary & secondary trailing expanding purple ground waves (M_SupportBeam_SlamWave MID recolored arcane violet)
 *   - 3D raised electric-violet shockwave crest (SM_RootseerLord_ImpactRing + M_RootseerLord_RuptureFX)
 *   - Purple-tinted billowing stone dust (M_SupportBeam_SlamDust MID) + crater crack decal + slate rock debris
 *   - ue5-lighting-workflow compliant unitless shadow-free purple ground flash (k=7.0) + radial camera shake.
 */
UCLASS(Transient, NotPlaceable)
class FPSGAME_API AChainWatcherSlamVFX : public AActor
{
	GENERATED_BODY()

public:
	AChainWatcherSlamVFX();

	void LaunchPurpleSlam(
		const FVector& Origin,
		const FVector& SurfaceNormal,
		float RadiusCM,
		float ShakeScale = 1.18f,
		const FVector& OverrideCameraLoc = FVector::ZeroVector);

	/** Deterministic analytic evaluation at any timestamp (used by headless D3D12 visual QA). */
	void EvaluateAtAgeForAudit(float AgeSeconds, const FVector& CameraLoc);

	virtual void Tick(float DeltaSeconds) override;

private:
	struct FRockState
	{
		FVector StartOffset = FVector::ZeroVector;
		FVector Vel0 = FVector::ZeroVector;
		FRotator Rot0 = FRotator::ZeroRotator;
		FRotator AngVel = FRotator::ZeroRotator;
		FVector Scale = FVector::OneVector;
		float GroundLocalZ = 5.f;
	};

	struct FDustState
	{
		FVector StartOffset = FVector::ZeroVector;
		FVector Dir = FVector::ForwardVector;
		float Speed = 240.f;
		float RiseSpeed = 80.f;
		float SizeStart = 64.f;
		float SizeEnd = 165.f;
		float Life = 1.0f;
		float Delay = 0.f;
		float Roll0 = 0.f;
		float RollVel = 0.f;
	};

	void UpdateVisuals(float AgeSeconds, const FVector& ViewLoc);

	UPROPERTY(Transient) TObjectPtr<USceneComponent> Root;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> PrimaryWaveRing;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> TrailingWaveRing;
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> CrestRing3D;
	UPROPERTY(Transient) TObjectPtr<UDecalComponent> CrackDecal;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> RockChunks;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> DustPlumes;
	UPROPERTY(Transient) TObjectPtr<UPointLightComponent> FlashLight;

	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PrimaryWaveMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> TrailingWaveMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrestRingMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrackMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> DustMID;

	TArray<FRockState> Rocks;
	TArray<FDustState> Dusts;
	FVector ImpactNormal = FVector::UpVector;
	FVector CachedAuditCamera = FVector::ZeroVector;
	float BlastRadiusCM = 460.f;
	float Elapsed = 0.f;
	bool bLaunched = false;
	bool bHasPrimaryWave = false;
	bool bHasTrailingWave = false;
	bool bHasCrestRing = false;
	bool bHasDustMat = false;
};
