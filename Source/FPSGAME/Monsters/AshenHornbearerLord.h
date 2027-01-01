#pragma once

#include "CoreMinimal.h"
#include "Animation/PoseSnapshot.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "MonsterRagdollPhysics.h"
#include "AshenHornbearerLord.generated.h"

class AAshenBrazierFireball;
class AAshenChargeFireTrail;
class UAnimSequence;
class UAshenHornbearerAnimInstance;
class UMonsterCombatComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class USkeletalMesh;
class USoundAttenuation;
class USoundBase;

/** Replicated high-level behavioral state machine for LORD Monster 「烬角圣鹿 (AshenHornbearer)」. */
UENUM(BlueprintType)
enum class EAshenHornbearerState : uint8
{
	Idle      = 0 UMETA(DisplayName = "待机"),
	Walk      = 1 UMETA(DisplayName = "巡逻行走"),
	Chase     = 2 UMETA(DisplayName = "追击奔跑"),
	Returning = 3 UMETA(DisplayName = "返回归巢"),
	HitReact  = 4 UMETA(DisplayName = "受击硬直"),
	Stun      = 5 UMETA(DisplayName = "眩晕"),
	Knockdown = 6 UMETA(DisplayName = "击倒"),
	DownLoop  = 7 UMETA(DisplayName = "倒地"),
	GetUp        = 8  UMETA(DisplayName = "爬起"),
	ChargeStart  = 9  UMETA(DisplayName = "冲刺蓄力"),
	ChargeRush   = 10 UMETA(DisplayName = "鹿角冲刺"),
	ChargeImpact = 11 UMETA(DisplayName = "冲撞挑飞"),
	Attack          = 12 UMETA(DisplayName = "近战双蹄蹬踏"),
	BrazierFireCast = 13 UMETA(DisplayName = "摇头火碗火焰攻击"),
	SpinHindKick    = 14 UMETA(DisplayName = "旋身后蹄飞踢"),
	Dead            = 15 UMETA(DisplayName = "死亡"),
};

/**
 * 烬角圣鹿 (AAshenHornbearerLord — LORD 领主级四足圣鹿首领):
 *
 * - 骨架与形体：`SK_AshenHornbearer`（74 根语义骨骼、3 级 Non-Nanite LOD、275.5 cm 鹿角冠高 / 186 cm 肩高，
 *   头骨面具与双巨角火盆刚性绑定于 `head`，6 条重建红丝带共 30 根独立物理骨 + 重建古铜垂链；
 *   胶囊 62×204 cm 严格匹配 `HandBrain` 既有 NavAgent，零导航冲突）。
 * - 双巨角活火盆：严格复用项目认可的 `/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire`
 *   挂载于 `brazier_l / brazier_r`（世界竖直向上飘焰、距离门控 `<34m`、`13.3 Hz` 暖橙火光摇曳、死亡渐熄、专服零开销）。
 * - 实时丝带物理：客户端 60Hz 四子步帧率无关世界空间 Verlet 丝带求解器（随风自然飘动 + 随头部/动作/布娃娃惯性甩动 + 倒地/死亡贴地铺展，
 *   专服零物理开销，冻结/石化自动暂停）。
 * - 死亡物理布娃娃（方案 C V2 原生 Chaos 衰减式 SLERP 肌张力）：23 体 / 22 根单向四足解剖限位关节
 *   （肘仅前屈、腕仅后折、膝仅后屈、踝仅前折、鹿角刚性锁颅），`0.42s` 濒死踉跄后无缝移交物理并自适应坡面/台阶，
 *   落稳自动冻结为 `0.00 ms` 零开销尸体（预算耗尽或 CVar 置 0 时无损回退至全解剖精修死亡动画）。
 * - 完整基础状态机：`Idle / Walk / Chase / Returning / HitReact / Stun / Knockdown -> DownLoop -> GetUp / Dead`
 *   全量权威复制与客户端流畅过渡，完整实现 `IMonsterAIContract` 四层防卡死寻路与战斗契约，并预留后续攻击技能扩展槽。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API AAshenHornbearerLord : public ACharacter, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	AAshenHornbearerLord(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void MoveBlockedBy(const FHitResult& Impact) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual FVector GetPawnViewLocation() const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Editor authoring: populates 23 anatomical quadruped bodies + 22 strict single-sided hinge constraints for hitboxes & Scheme C V2 ragdoll. */
	UFUNCTION(BlueprintCallable, Category = "AshenHornbearer|Authoring")
	static bool PrepareAshenHornbearerPhysics(USkeletalMesh* InMesh);

	/** Carved bone skull mask (head/snout) & glowing amber chest medallion (chest_medallion_01/02) weakpoint check. */
	virtual bool IsWeakpointHit(const FHitResult& Hit) const;

	/** Server-authoritative debug/script helper to preview any basic state (HitReact, Stun, Knockdown, Death, Idle). */
	UFUNCTION(BlueprintCallable, Category = "AshenHornbearer|State")
	void TriggerStateForPreview(EAshenHornbearerState DesiredState, float DurationSeconds = 2.0f);

	// ── IMonsterAIContract ────────────────────────────────────────────────
	virtual bool IsMonsterDead() const override { return State == EAshenHornbearerState::Dead || Health <= 0.f; }
	virtual bool IsMonsterControlled() const override;
	bool IsChargingState() const
	{
		return State == EAshenHornbearerState::ChargeStart
			|| State == EAshenHornbearerState::ChargeRush
			|| State == EAshenHornbearerState::ChargeImpact;
	}
	virtual bool IsMonsterBusy() const override
	{
		return State == EAshenHornbearerState::HitReact
			|| State == EAshenHornbearerState::Stun
			|| State == EAshenHornbearerState::Knockdown
			|| State == EAshenHornbearerState::DownLoop
			|| State == EAshenHornbearerState::GetUp
			|| IsChargingState()
			|| State == EAshenHornbearerState::Attack
			|| State == EAshenHornbearerState::BrazierFireCast
			|| State == EAshenHornbearerState::SpinHindKick
			|| State == EAshenHornbearerState::Dead;
	}
	virtual bool IsMonsterKnockedDown() const override
	{
		return State == EAshenHornbearerState::Knockdown
			|| State == EAshenHornbearerState::DownLoop
			|| State == EAshenHornbearerState::GetUp;
	}
	virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
	virtual void SetMonsterTarget(APawn* NewTarget) override;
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
	virtual float GetMonsterVerticalTolerance() const override { return 165.f; }
	virtual bool HasMonsterCloseSight(APawn* Target) const override { return HasUnobstructedCombatSight(Target); }
	virtual float GetMonsterStopHoldGrace() const override;
	virtual bool UsesMonsterOmniSight() const override { return true; }
	virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
	virtual bool KeepPathOnMonsterAttackHandoff() const override { return true; }
	virtual bool OwnsMonsterReactionPresentation() const override { return true; }
	virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds) override;
	virtual void ExtendMonsterKnockdownControl(float Seconds) override;

	// ── Core LORD Stats (Lv9 烬角圣鹿 · 领主) ─────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") FText DisplayName = FText::FromString(TEXT("烬角圣鹿"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") int32 Level = 12;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") EMonsterRank Rank = EMonsterRank::Lord;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats", Replicated) float MaxHealth = 9400.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AshenHornbearer|Stats", Replicated) float Health = 9400.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") int32 PhysicalDefense = 76;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") int32 MagicDefense = 78;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") int32 CriticalResistance = 32;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") float PhysicalAttack = 152.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") float MagicAttack = 122.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Stats") int64 ExperienceReward = 1060;

	// ── Locomotion & AI Ranges (Envelope-Aware: 3-Node Boss Contact 170..174 cm -> Stop=285 cm, Melee=325/370 cm, SpinKick=345/400 cm) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "cm")) float AggroRange = 2400.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "cm")) float LeashRange = 4200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "cm")) float StopRange = 285.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "cm/s")) float PatrolWalkSpeed = 190.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "cm/s")) float ChaseRunSpeed = 480.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "s")) float HitReactDuration = 0.68f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "s")) float KnockdownFallDuration = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "s")) float DefaultDownLoopSeconds = 1.80f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "s")) float GetUpDuration = 1.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|AI", meta = (Units = "s")) float CorpseSeconds = 18.f;

	// ── Boss Antler Charge & Gore-Toss Attack (鹿角加速冲刺 + 甩头冲撞挑飞 · CD 20s) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "cm")) float ChargeMinRange = 460.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "cm")) float ChargeMaxRange = 1450.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "s"))  float ChargeStartDuration = 1.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "cm/s")) float ChargeSpeed = 860.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "cm")) float ChargeMaxDistance = 1350.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "s"))  float ChargeImpactDuration = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "s"))  float ChargeImpactHitTime = 0.34f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "cm")) float ChargeTriggerImpactRange = 265.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "cm")) float ChargeGoreRadius = 385.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "s"))  float ChargeCooldown = 20.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge") float ChargeDamageMultiplier = 1.65f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "s"))  float ChargeStunSeconds = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Charge", meta = (Units = "cm")) float ChargeKnockbackDistance = 260.f;

	// ── Charge Attack M-440 Incendiary Fire Trail (冲刺沿途 M-440 铝热燃烧弹火带) ───────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|ChargeFireTrail", meta = (Units = "cm")) float FireTrailNodeSpacingCm = 220.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|ChargeFireTrail", meta = (Units = "cm")) float FireTrailNodeRadiusCm = 195.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|ChargeFireTrail", meta = (Units = "s"))  float FireTrailNodeDurationSec = 6.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|ChargeFireTrail") float FireTrailContactDamageMultiplier = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|ChargeFireTrail") int32 FireTrailBurnStacks = 1;

	// ── Boss Basic Melee Attack (马匹起扬前蹄来回蹬踏两次 · 包络感知攻距 325/370 cm) ───────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee", meta = (Units = "cm")) float MeleeMaxRange = 325.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee", meta = (Units = "s"))  float MeleeDuration = 1.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee", meta = (Units = "s"))  float MeleeHit1Time = 0.52f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee", meta = (Units = "s"))  float MeleeHit2Time = 0.81f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee", meta = (Units = "cm")) float MeleeHitRadius = 370.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee", meta = (Units = "s"))  float MeleeCooldown = 2.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee") float MeleeHit1DamageMultiplier = 0.90f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee") float MeleeHit2DamageMultiplier = 1.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|Melee", meta = (Units = "s"))  float MeleeHit2StunSeconds = 0.50f;

	// ── Boss 3rd Attack: Head-Shake Twin-Brazier Fireball Attack (摇头火碗双发火球 · CD 10s) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "cm")) float BrazierFireMinRange = 420.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "cm")) float BrazierFireMaxRange = 2200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "s"))  float BrazierFireDuration = 2.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "s"))  float BrazierFireChargeStartSec = 0.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "s"))  float BrazierFireLaunchLeftSec = 1.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "s"))  float BrazierFireLaunchRightSec = 1.65f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "cm")) float BrazierFireExplosionRadiusCm = 260.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire", meta = (Units = "s"))  float BrazierFireCooldown = 10.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire") float BrazierFireMagicDamageMultiplier = 1.05f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|BrazierFire") int32 BrazierFireBurnStacks = 2;

	// ── Boss 4th Attack: 180° Spin Double-Barrel Hind Buck Kick (旋身后蹄飞踢 · 包络感知攻距 345/400 cm · 眩晕1.5s + 击退5m) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "cm")) float SpinHindKickMaxRange = 345.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "s"))  float SpinHindKickDuration = 1.85f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "s"))  float SpinHindKickHitTime = 0.87f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "cm")) float SpinHindKickHitRadius = 400.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "s"))  float SpinHindKickCooldown = 4.2f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick") float SpinHindKickDamageMultiplier = 1.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "s"))  float SpinHindKickStunSeconds = 1.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "cm")) float SpinHindKickKnockbackDistance = 500.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "AshenHornbearer|SpinHindKick", meta = (Units = "cm/s")) float SpinHindKickKnockbackLift = 430.f;

	// ── Components ────────────────────────────────────────────────────────
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AshenHornbearer|Components") TObjectPtr<UMonsterCombatComponent> Combat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AshenHornbearer|Visual") TObjectPtr<UPointLightComponent> BrazierLightL;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AshenHornbearer|Visual") TObjectPtr<UPointLightComponent> BrazierLightR;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AshenHornbearer|Visual") TObjectPtr<UNiagaraComponent> BrazierFireL;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "AshenHornbearer|Visual") TObjectPtr<UNiagaraComponent> BrazierFireR;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_State, Category = "AshenHornbearer|State")
	EAshenHornbearerState State = EAshenHornbearerState::Idle;

	UPROPERTY(VisibleAnywhere, ReplicatedUsing = OnRep_State, Category = "AshenHornbearer|State")
	uint32 StateSerial = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "AshenHornbearer|State")
	TWeakObjectPtr<APawn> TrackedTarget;

	UPROPERTY(Replicated) uint8 ReplicatedDeathHitZone = 0;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal ReplicatedDeathImpulseDir = FVector::ForwardVector;
	UPROPERTY(Replicated) uint8 ReplicatedDeathAudioVariant = 0;
	UPROPERTY(Replicated) double ReplicatedDeathServerTime = 0.0;

protected:
	UFUNCTION() void OnRep_State();
	UFUNCTION(NetMulticast, Unreliable) void MulticastPlayAggroRoar(uint8 VariantIndex);
	UFUNCTION(NetMulticast, Unreliable) void MulticastPlayAttackHitSound(FVector_NetQuantize HitLocation, uint8 AttackKind);

	void EnsureAssetsLoaded();
	void EnsureAudioLoadedLocal();
	void PlayAshenSoundLocal(USoundBase* Sound, const FVector& Location, float Volume, float Pitch, bool bVocalRange = false);
	void PlayStateEntryAudioLocal();
	void UpdateHoofstepAudioLocal(const UAshenHornbearerAnimInstance* Anim, float DeltaSeconds);
	void SetState(EAshenHornbearerState NewState, bool bForceRestart = false);
	void ApplyStatePresentation(bool bForce = false);
	void UpdateLocomotionPresentation(float DeltaSeconds);
	void SetupBrazierFiresLocal();
	void SetBrazierFiresActiveLocal(bool bActive, bool bImmediate = false);
	void UpdateBrazierFiresAndLightsLocal(float DeltaSeconds);
	void StartDeathPresentation();
	void StartDeathRagdollLocal();
	void TickDeathRagdollLocal(float DeltaSeconds);
	void FreezeDeathRagdollLocal(bool bFromPhysics);
	void ReleaseDeathRagdollBudget();
	bool CanMeleeTarget(APawn* Candidate) const;
	bool CanSpinHindKickTarget(APawn* Candidate) const;
	bool CanChargeTarget(APawn* Candidate) const;
	bool CanBrazierFireTarget(APawn* Candidate) const;
	bool HasUnobstructedCombatSight(const APawn* Target, const TArray<APawn*>* IgnoredOpponents = nullptr) const;
	void TickMeleeAttack(float DeltaSeconds);
	void ExecuteMeleeStompHit(bool bSecondStrike);
	void TickSpinHindKick(float DeltaSeconds);
	void ExecuteSpinHindKickHit();
	void BeginChargeRush();
	void StopChargeMotion();
	void TickCharge(float DeltaSeconds);
	void ExecuteChargeGoreHit();
	void StartChargeFireTrailAuthority();
	void TryAppendChargeFireTrailNodeAuthority(bool bForce = false);
	void EndChargeFireTrailAuthority();
	void TickBrazierFireCast(float DeltaSeconds);
	void BeginBrazierFireChargeAuthority();
	void LaunchBrazierFireballAuthority(bool bRightBowl);
	void CancelActiveBrazierFireballsAuthority();
	void NotifyAIResumedFromActionAuthority();
	UAshenHornbearerAnimInstance* GetStagAnim() const;

private:
	UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> BrazierFireSystemAsset;
	UPROPERTY(Transient) FPoseSnapshot FrozenDeathPose;

	// Client-only spatial body & vocal audio assets (0 Dedicated Server cost; Roar A/B & Death A/B randomized; hits reuse player S_MeleeHit_Quick!)
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> BodyAudioAttenuation;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> VocalAudioAttenuation;
	UPROPERTY(Transient) TObjectPtr<USoundBase> HoofWalkSounds[4];
	UPROPERTY(Transient) TObjectPtr<USoundBase> HoofGallopSounds[4];
	UPROPERTY(Transient) TObjectPtr<USoundBase> AggroRoarSounds[2];
	UPROPERTY(Transient) TObjectPtr<USoundBase> ChargeStartSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> ChargeImpactSwingSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> MeleeStompSwingSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SpinHindKickSwingSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> BrazierCastShakeSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> HitReactSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> StunSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> DeathSounds[2];
	UPROPERTY(Transient) TObjectPtr<USoundBase> PlayerMeleeHitQuickSound;

	FVector HomeLocation = FVector::ZeroVector;
	bool bAssetsLoaded = false;
	bool bAudioLoaded = false;
	bool bDeathAwarded = false;
	bool bDeathPresentationStarted = false;
	bool bBrazierFiresExtinguished = false;
	bool bBrazierFiresActive = false;
	bool bHasPrevYaw = false;
	float PrevYawDeg = 0.f;
	float SmoothedSpeed2D = 0.f;
	float StateElapsed = 0.f;
	float ActiveControlDuration = 0.f;
	float PendingDownSeconds = 1.80f;
	float LightPulseClock = 0.f;
	float LightUpdateAccum = 0.f;
	float FireRangeCheckAccum = 0.f;
	float LastPushedLightIntensity = -1.f;
	uint32 LastAppliedStateSerial = 0;

	// Audio pacing / anti-stacking runtime state
	float AggroRoarCooldownLeft = 0.f;
	float LastHitReactSoundTime = -10.f;
	float LastStunSoundTime = -10.f;
	float LastHoofSoundTime = -10.f;
	float PrevWalkAudioPhase = 0.f;
	float PrevRunAudioPhase = 0.f;
	float PrevChargeAudioPhase = 0.f;
	bool bAudioPhaseInitialized = false;
	int32 LastWalkHoofIndex = -1;
	int32 LastGallopHoofIndex = -1;

	// Scheme C V2 Chaos Death Ragdoll runtime state (client-only, 0 Dedicated Server cost!)
	bool bDeathRagdollActive = false;
	bool bDeathRagdollFrozen = false;
	bool bDeathRagdollFallback = false;
	bool bDeathBudgetOwned = false;
	bool bHavePrevDeathPelvis = false;
	FTransform PrevDeathPelvisWorld = FTransform::Identity;
	FVector RecordedDeathPelvisVel = FVector::ZeroVector;
	FVector RecordedDeathPelvisAngVel = FVector::ZeroVector;
	float DeathFloorZ = 0.f;
	float DeathRagdollAge = 0.f;
	float DeathRagdollProbeAccum = 0.f;
	float DeathRagdollStableAge = 0.f;
	int32 DeathSimulatedBodyCount = 0;
	FMonsterRagdollHandoff DeathRagdollHandoff;
	FMonsterMuscleDecayState DeathMuscleDecay;

	// Server-authoritative Antler Charge & Gore-Toss combat runtime state
	TWeakObjectPtr<APawn> ChargeLockedTarget;
	FVector ChargeDirection = FVector::ForwardVector;
	FVector ChargeStartLoc = FVector::ZeroVector;
	FVector ChargePrevLoc = FVector::ZeroVector;
	uint16 ChargeMotionID = 0;
	float ChargeCooldownLeft = 0.f;
	float ChargeBlockedSeconds = 0.f;
	bool bChargeDirectionLocked = false;
	bool bChargeImpactHitConsumed = false;
	bool bChargeBlockedByObstacle = false;
	bool bChargePreviewAuto = false;

	// Server-authoritative Melee Double-Stomp basic attack runtime state
	TWeakObjectPtr<APawn> MeleeTarget;
	float MeleeCooldownLeft = 0.f;
	bool bMeleeHit1Consumed = false;
	bool bMeleeHit2Consumed = false;

	// Server-authoritative Charge Burning Fire Trail runtime state
	TWeakObjectPtr<AAshenChargeFireTrail> ActiveChargeFireTrail;
	FVector LastFireTrailNodeLoc = FVector::ZeroVector;
	bool bHasLastFireTrailNode = false;

	// Server-authoritative 3rd Attack: Head-Shake Twin-Brazier Fireball runtime state
	TWeakObjectPtr<APawn> BrazierFireTarget;
	TWeakObjectPtr<AAshenBrazierFireball> ChargingFireballL;
	TWeakObjectPtr<AAshenBrazierFireball> ChargingFireballR;
	float BrazierFireCooldownLeft = 0.f;
	bool bBrazierChargeSpawned = false;
	bool bBrazierLeftLaunched = false;
	bool bBrazierRightLaunched = false;
	bool bPreferBrazierFireNext = false;

	// Server-authoritative 4th Attack: 180° Spin Double-Barrel Hind Buck Kick runtime state
	TWeakObjectPtr<APawn> SpinHindKickTarget;
	float SpinHindKickCooldownLeft = 0.f;
	float CloseAttackCadenceLeft = 0.f;
	bool bSpinHindKickHitConsumed = false;
	bool bPreferSpinHindKickNext = false;
};
