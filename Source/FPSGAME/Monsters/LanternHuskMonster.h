#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "MonsterRagdollPhysics.h"
#include "LanternHuskMonster.generated.h"

class UAnimSequence;
class UCombatStatusFormula;
class UFatZombieAnimInstance;
class UMaterialInstanceDynamic;
class UMonsterCombatComponent;
class UNiagaraComponent;
class UPointLightComponent;
class USkeletalMesh;
struct FHuskAudio;

UENUM(BlueprintType)
enum class ELanternHuskState : uint8
{
	Idle      = 0,
	Chase     = 1,
	Returning = 2,
	Attack    = 3,
	Stagger   = 4,
	Dead      = 5,
};

UENUM(BlueprintType)
enum class ELanternHuskAttackKind : uint8
{
	LeftAxeCleave           = 0, // 攻击方式 1：左手碳钢战斧大范围劈砍（物理，身体大范围带出）
	RightHookSlash          = 1, // 攻击方式 2：右手铁枝修剪钩横向劈砍 / 持烛魔偶单手横扫（物理）
	HeadArcaneOrb           = 2, // 攻击方式 3：头部提灯发射冷蓝能量球（魔法，命中附带 5s 减速）
	CandleChargeThrustC3    = 3, // 持烛魔偶专属：双手腰胸水平冲刺直刺 A（C3/C4 随机，冲刺过程 5 次连续物理判定）
	CandleChargeThrustC4    = 4, // 持烛魔偶专属：双手腰胸水平冲刺直刺 B（C3/C4 随机，冲刺过程 5 次连续物理判定）
	CandleBurstDoubleThrust = 5, // 持烛魔偶专属：双手爆发二连刺（B4，2 次独立物理判定 + 二段重击击退）
};

USTRUCT()
struct FLanternHuskActionCue
{
	GENERATED_BODY()
	UPROPERTY() uint8 Serial = 0;
	UPROPERTY() uint8 AttackKind = 0;
	UPROPERTY() double StartServerTime = -1.0;
};

/**
 * 提灯畸偶 (ALanternHuskMonster — 树篱迷宫异位面 · Lv5 普通级中距魔导构装体):
 * - 复用巫婆黑化破旧长袍躯体 + 哥特六角锻铁提灯笼头模 + 笼内苍绿断手紧攥 7 晶簇冷青魔晶 + 缝合苍绿前臂与黑铁腕箍；
 *   左手持原厂碳钢战斧，右手持焦黑弯刃铁枝修剪钩；待机为双臂自然左右张开、适当驼背备战姿。
 * - 接入 IMonsterAIContract + UMonsterCharacterMovementComponent + UMonsterCombatComponent + BT_Monster 四层防卡死寻路与打断契约。
 * - 三套专属攻击方式：
 *     1) 左手斧头劈砍（物理）：1.55s，身体大范围带出（射程 285 cm、±72° 宽弧、1.35× 物理伤害）。
 *     2) 右手修剪钩横向劈砍（物理）：1.25s，胸高横向斩击、身体中等范围带出（射程 245 cm、±58°、0.95× 物理伤害）。
 *     3) 头部能量球攻击（魔法）：1.50s，张臂后仰蓄能（头灯晶簇增亮）→ 0.74s 猛然前顶头发射冷蓝魔导能量球，命中造成魔法伤害并施加 5.0s 减速（-40% 移速）。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API ALanternHuskMonster : public ACharacter, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	ALanternHuskMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);
	void NotifyHuskOrbImpact(const FVector& Point);

	/** Editor authoring: populates 16-body hitbox PhysicsAsset (with full lantern-cage headshot volume) on SK_LanternHusk. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static bool PrepareLanternHuskPhysics(USkeletalMesh* InMesh);

	/** Editor authoring: extracts & binds stabilized dual-layer Chaos Cloth (LowerRobe + UpperRobe) matching WitchRebuilt. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static bool BuildLanternHuskDrape(USkeletalMesh* InMesh);

	/** Editor authoring: configures 3-level non-Nanite distance LODs preserving LOD0 stabilized Chaos Cloth mapping. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static bool ConfigureLanternHuskDistanceLODs(USkeletalMesh* InMesh);

	/** Editor diagnostic: reports exact barycentric stabilization stats for bound Chaos Cloth sections. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static FString InspectLanternHuskDrapeMapping(USkeletalMesh* InMesh);

	/** Editor QA helper: synchronously steps real USkeletalMeshComponent Chaos Cloth simulation in headless D3D12 QA. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static FVector StepLanternHuskClothForQA(USkeletalMeshComponent* Comp, float DeltaTime, int32 NumSteps, bool bResetFirst);

	/** Editor authoring: writes exact mesh-level sockets on bone weapon_r from UE RefPose component-space coordinates. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static bool SetCandleHuskWickSockets(
		USkeletalMesh* InMesh,
		const TArray<FName>& SocketNames,
		const TArray<FVector>& CompSpaceLocations,
		const TArray<FVector>& CompSpaceUpDirs);

	/** Editor authoring: writes exact 3D weapon-drop anchor socket (Origin + X + Z axes) on bone weapon_r. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static bool SetCandleHuskDropAnchorSocket(
		USkeletalMesh* InMesh,
		FName SocketName,
		FVector CompSpaceOrigin,
		FVector CompSpaceAxisX,
		FVector CompSpaceAxisZ);

	/** Editor QA helper: advances solo Niagara flame components and flushes end-of-frame render buffers for headless D3D12 capture. */
	UFUNCTION(BlueprintCallable, Category = "LanternHusk|Authoring")
	static int32 StepCandleFlamesForQA(const TArray<UNiagaraComponent*>& Comps, int32 NumSteps, float DeltaTime);

	// ── UHumanoidRagdollBudget Contract (covers LanternHusk + CandleHusk) ──
	int32 SimulatedBodyCount() const;
	bool CanReleaseCorpseBudget() const;
	void FreezeForBudget();

	// ── IMonsterAIContract ────────────────────────────────────────────────
	virtual bool IsMonsterDead() const override { return State == ELanternHuskState::Dead || Health <= 0.f; }
	virtual bool IsMonsterControlled() const override;
	virtual bool IsMonsterBusy() const override { return State == ELanternHuskState::Attack || State == ELanternHuskState::Stagger || State == ELanternHuskState::Dead; }
	virtual bool IsMonsterKnockedDown() const override { return false; }
	virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
	virtual void SetMonsterTarget(APawn* NewTarget) override { Target = NewTarget; }
	virtual bool CanMonsterAttack(APawn* Candidate) const override;
	virtual bool TryStartMonsterAttack(APawn* Candidate) override;
	virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) override;
	virtual float GetMonsterAggroRange() const override { return AggroRange; }
	virtual float GetMonsterLeashRange() const override { return LeashRange; }
	virtual float GetMonsterStopRange() const override;
	virtual FVector GetMonsterHome() const override { return HomeLocation; }
	virtual void OnMonsterReachedHome() override;
	virtual void InterruptMonsterAttack(float Seconds) override;
	virtual void FinishMonsterHitReaction() override;
	virtual void CancelMonsterAttack() override;
	virtual void FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds) override;
	virtual float GetMonsterVerticalTolerance() const override { return 160.f; }
	virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
	virtual bool KeepPathOnMonsterAttackHandoff() const override { return true; }
	virtual bool OwnsMonsterReactionPresentation() const override { return true; }

	// ── Core Stats & Profile (HedgeMaze Lv8 Normal, +50%~100% over MineCavern) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") FText DisplayName = FText::FromString(TEXT("提灯畸偶"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") int32 Level = 8;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") EMonsterRank Rank = EMonsterRank::Normal;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats", Replicated) float MaxHealth = 450.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "LanternHusk|Stats", Replicated) float Health = 450.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") int32 PhysicalDefense = 42;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") int32 MagicDefense = 52;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") int32 CriticalResistance = 22;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") float PhysicalAttack = 42.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") float MagicAttack = 44.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Stats") int64 ExperienceReward = 380;

	// ── Locomotion & AI Ranges ────────────────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|AI", meta = (Units = "cm")) float AggroRange = 1900.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|AI", meta = (Units = "cm")) float LeashRange = 3600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|AI", meta = (Units = "cm/s")) float PatrolWalkSpeed = 135.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|AI", meta = (Units = "cm/s")) float ChaseMoveSpeed = 340.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|AI", meta = (Units = "s")) float CorpseSeconds = 12.f;

	// ── Miner-Standard Scheme C V2 Death Animation -> Ragdoll Tuning ──────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|DeathRagdoll") bool bDeathRagdoll = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|DeathRagdoll", meta = (ClampMin = "0.20", ClampMax = "0.80")) float DeathRagdollFraction = 0.38f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|DeathRagdoll", meta = (Units = "cm/s")) float RagdollImpulseSpeed = 165.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|DeathRagdoll", meta = (Units = "kg")) float RagdollTotalMassKg = 82.f;

	// ── Attack 1: Left Carbon-Steel Battleaxe Wide Cleave (Physical) ──────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|LeftAxe", meta = (Units = "cm")) float LeftAxeTriggerRange = 270.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|LeftAxe", meta = (Units = "cm")) float LeftAxeHitRange = 285.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|LeftAxe") float LeftAxeHalfArcDeg = 72.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|LeftAxe") float LeftAxeDamageMultiplier = 1.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|LeftAxe", meta = (Units = "s")) float LeftAxeCooldown = 3.4f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|LeftAxe", meta = (Units = "s")) float LeftAxeHitStart = 0.54f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|LeftAxe", meta = (Units = "s")) float LeftAxeHitEnd = 0.72f;

	// ── Attack 2: Right Pruning Hook Horizontal Slash (Physical) ──────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|RightHook", meta = (Units = "cm")) float RightHookTriggerRange = 240.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|RightHook", meta = (Units = "cm")) float RightHookHitRange = 245.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|RightHook") float RightHookHalfArcDeg = 58.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|RightHook") float RightHookDamageMultiplier = 0.90f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|RightHook", meta = (Units = "s")) float RightHookCooldown = 2.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|RightHook", meta = (Units = "s")) float RightHookHitStart = 0.36f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|RightHook", meta = (Units = "s")) float RightHookHitEnd = 0.52f;

	// ── Attack 3: Head Blue Arcane Energy Orb (Magic + 5s Slow) ───────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb") float OrbDamageMultiplier = 1.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb", meta = (Units = "cm")) float OrbMinRange = 300.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb", meta = (Units = "cm")) float OrbMaxRange = 1500.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb", meta = (Units = "cm/s")) float OrbSpeed = 1150.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb", meta = (Units = "s")) float OrbCooldown = 5.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb", meta = (Units = "s")) float OrbLaunchTime = 0.74f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb", meta = (Units = "s")) float OrbSlowSeconds = 5.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Combat|ArcaneOrb") float OrbSlowPercent = 0.40f;

	// ── 60fps Dedicated Animation Suite ───────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> WalkClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> ChaseClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> AttackLeftAxeClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> AttackRightHookClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> AttackArcaneOrbClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> HitClip;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "LanternHusk|Animation") TObjectPtr<UAnimSequence> DeathClip;

	// ── Components ────────────────────────────────────────────────────────
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "LanternHusk|Components") TObjectPtr<UMonsterCombatComponent> Combat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "LanternHusk|Visual") TObjectPtr<UPointLightComponent> LanternGlowLight;

protected:
	static void GatherHuskSounds(TArray<FSoftObjectPath>& Out, bool bCandelabra);
	void SoundMeleeContact(const FVector& Point, bool bHeavy);
	TSharedPtr<FHuskAudio> HuskAudio;
	bool bContactSoundSent = false;

	UFUNCTION() void OnRep_State();
	UFUNCTION() void OnRep_ActionCue();

	virtual const TCHAR* GetVisualMeshPath() const;
	virtual const TCHAR* GetCorpseMeshPath() const;
	virtual void EnsureAssetsLoaded();
	virtual void UpdateLanternGlowVisuals(float DeltaSeconds);
	virtual bool UseCorpsePresentation();
	virtual bool SelectAttackFor(APawn* Candidate, ELanternHuskAttackKind& OutKind) const;
	virtual float GetDurationFor(ELanternHuskAttackKind Kind) const;
	virtual UAnimSequence* GetClipFor(ELanternHuskAttackKind Kind) const;
	virtual void StepActiveAttack(float PrevTime, float CurTime, float DeltaSeconds);
	virtual void OnAttackStarted(ELanternHuskAttackKind Kind, double Now);
	virtual void OnAttackEndedOrInterrupted();
	virtual void ReleaseWeaponsOnDeath(const FVector& HandoffLinearVelocity);

	void StartDeathPresentation();
	void StartDeathRagdoll();
	void FreezeDeathRagdoll();
	void ReleaseDeathRagdollBudget();
	void ComputeDeathMomentum(FVector& OutExtraLinear, FVector& OutAngular) const;
	bool TraceWalkableDeathFloor(const FVector& Origin, float TraceUp, float TraceDown, FHitResult& OutHit) const;
	bool ComputeLowestDeathSurfaceZ(double& OutLowestSurfaceZ) const;
	float UpdatePreRagdollDeathGrounding(float DeltaSeconds);

	ELanternHuskState GetMonsterState() const { return State; }
	const FLanternHuskActionCue& GetHuskActionCue() const { return ActionCue; }
	ELanternHuskAttackKind GetActiveAttackKind() const { return ActiveAttackKind; }
	float GetStateElapsed() const { return StateElapsed; }
	APawn* GetMonsterTarget() const { return Target.Get(); }
	TSet<TWeakObjectPtr<AActor>>& GetMeleeHitActors() { return MeleeHitActors; }
	UFatZombieAnimInstance* GetLanternAnimInstance() const;
	void SetState(ELanternHuskState NewState);
	void EvaluateMeleeArc(float HitRange, float HalfArcDeg, float DamageMultiplier, float KnockbackSpeed);
	void LaunchHeadArcaneOrb();
	bool IsOrbLaunched() const { return bOrbLaunched; }
	bool HasOrbLineOfSight(const APawn* Candidate) const;
	bool GetLocalViewerLocation(FVector& OutLocation) const;
	double ServerClock() const;

	double NextLeftAxeAt = 0.0;
	double NextRightHookAt = 0.0;
	double NextOrbAt = 0.0;
	double NextAnyAttackAt = 0.0;

private:
	void StartHuskAudio();
	void StopHuskAudio(bool bDying);
	void UpdateHuskAudio(bool bControlled);
	void SoundHuskHurt();
	void ListenForLanternContact(bool bListen);
	UFUNCTION()
	void OnLanternContact(UPrimitiveComponent* Part, AActor* Other, UPrimitiveComponent* OtherPart,
		FVector NormalImpulse, const FHitResult& Hit);
	UFUNCTION(NetMulticast, Unreliable)
	void MulticastHuskSound(uint8 SoundId, FVector_NetQuantize Point, double EventTime);
	double NextHurtSound = 0.;
	double LastPursuitTime = -100.;
	uint8 HurtVariant = 0;

	void ApplyStatePresentation(bool bForce = false);
	bool SyncAttackCueFromRep();
	void UpdateLocomotionPresentation(float DeltaSeconds);
	void UpdateClothSimulation(float DeltaSeconds);
	FVector GetHeadOrbOrigin() const;

	UPROPERTY(ReplicatedUsing = OnRep_State)
	ELanternHuskState State = ELanternHuskState::Idle;

	UPROPERTY(ReplicatedUsing = OnRep_ActionCue)
	FLanternHuskActionCue ActionCue;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal ReplicatedDeathPushDir = FVector::ZeroVector;

	UPROPERTY(Replicated)
	uint8 ReplicatedDeathHitZone = 0;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> CrystalCoreMID;

	UPROPERTY()
	TObjectPtr<USkeletalMesh> CorpseVisualMesh;

	FVector HomeLocation = FVector::ZeroVector;
	TWeakObjectPtr<APawn> Target;
	ELanternHuskAttackKind ActiveAttackKind = ELanternHuskAttackKind::LeftAxeCleave;
	float StateElapsed = 0.f;
	float StaggerDuration = 0.f;
	float SmoothedSpeed2D = 0.f;
	float GlowPulseClock = 0.f;
	float GlowUpdateAccumulator = 0.f;
	float LastAppliedCoreBoost = -1.f;
	float LastAppliedLanternIntensity = -1.f;
	float ClothResumeCooldown = 0.f;
	uint8 LastHandledCueSerial = 0;
	double LastHandledCueStart = -1.;
	bool bOrbLaunched = false;
	bool bAssetsLoaded = false;
	bool bWantsClothSimulation = false;
	bool bCorpseVisualPrepared = false;
	bool bDeathPresentationStarted = false;
	bool bDeathRagdollActive = false;
	bool bDeathCorpseFrozen = false;
	bool bDeathRagdollBudgetOwned = false;

	FVector IncomingHitDirection = FVector::ZeroVector;
	FName IncomingHitBone = NAME_None;
	float ActiveDeathHandoffTime = -1.f;
	float DeathFallVelocityZ = 0.f;
	int32 DeathFreezeRetryCount = 0;
	FTimerHandle DeathRagdollTimer;
	FMonsterRagdollHandoff DeathRagdollHandoff;
	FMonsterMuscleDecayState DeathMuscleDecay;

	TSet<TWeakObjectPtr<AActor>> MeleeHitActors;
};
