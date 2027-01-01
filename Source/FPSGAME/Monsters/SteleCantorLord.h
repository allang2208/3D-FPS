#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "MonsterRagdollPhysics.h"
#include "SteleCantorLord.generated.h"

class UAnimSequence;
class UDNWaterData;
class UDNWaterSurface;
class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class USkeletalMesh;
class USoundBase;
class USoundAttenuation;
struct FSteleCantorAudio;
struct FStreamableHandle;

/** Authoritative state machine for T5 Whispering Boundary-Stele Garden Lord 「千唇聆渊者 (ASteleCantorLord)」. */
UENUM(BlueprintType)
enum class ESteleCantorAction : uint8
{
	Idle             = 0,
	Walk             = 1,
	Chase            = 2,
	HitReact         = 3,
	Stun             = 4,
	Knockdown        = 5,
	DownLoop         = 6,
	GetUp            = 7,
	Death            = 8,
	WideCombo        = 9,   // Normal Attack: Right bronze-ring -> Left bare-claw continuous 2-hit sweep combo
	WideSweepR       = 10,  // Single Right bronze-ring 205-deg sweep
	WideSweepL       = 11,  // Single Left clawed 205-deg upward-diagonal sweep
	AbyssSpraySweep  = 12,  // Wide-Area 126-deg Black-Crimson Liquid Deluge (CD 8s, Magic + SAN)
	PounceWindup     = 13,  // Pounce Grab Phase 1 (CD 20s): 0% closed face quadruped coil & broken-doll snap
	PounceFlight     = 14,  // Pounce Grab Phase 2: ballistic corkscrew bound with FPawnPassthroughLease
	PouncePinSpray   = 15,  // Pounce Grab Phase 3: 1P lying pin + DNW2 Beer-Lambert spray (3x Magic + SAN)
	PounceBackstep   = 16,  // Pounce Grab Phase 4: seamless diagonal back-side vault-hop disengagement!
	PounceWhiff      = 17,  // Missed/dodged pounce brief recovery
};

USTRUCT()
struct FSteleCantorMotion
{
	GENERATED_BODY()
	UPROPERTY() ESteleCantorAction Action = ESteleCantorAction::Idle;
	UPROPERTY() uint16 Serial = 0;
	UPROPERTY() double Start = 0.0;
	UPROPERTY() uint32 ElapsedMs = 0;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() FVector_NetQuantize10 Origin = FVector::ZeroVector;
	/** 37-sector radial obstruction distances (cm, -90..+90 deg @ 5 deg step) for UDNWaterSurface stele/wall clipping. */
	UPROPERTY() TArray<uint16> Limits;
	/** +1 = back-right vault, -1 = back-left vault (automatically chosen for clear arena space). */
	UPROPERTY() int8 BackstepSideSign = 1;
	/** Replicated ballistic flight duration (s) so remote clients sync PounceFlight animation 1:1 with server arc. */
	UPROPERTY() float FlightSeconds = 0.62f;
	/** True when killed already knocked down or airborne: skip upright death lead and hand off directly to ragdoll. */
	UPROPERTY() bool bImmediateRagdoll = false;
};

/**
 * 千唇聆渊者（ASteleCantorLord — T5 低语界碑花园领主 · 340 cm 石像裂颅怪物）
 *
 * - 完整实现 `IMonsterAIContract` 四层防卡死寻路（显式 Boss `NavAgentProps` 62×204，窄根胶囊 46×124 + 独立 `UEntityContactSubsystem`
 *   不可移动多珠玩家互斥包络 & 客机独占 `HeadCamShield` 相机护盾）。
 * - 默认严格闭合完整蒙纱石像人脸（`A_SC_Idle_Closed`，0%），仅在裂颅大招、扑倒喷射及死亡痉挛时沿正中轴绽裂。
 * - 三大战斗招式与冷却：
 *     1) 普通连击：`A_SC_Attack_WideSweep_Combo`（右青铜刺环横扫 → 左巨爪斜上反撕无停顿二连，包络感知标准攻距）；
 *     2) 投技飞扑（CD 20 s）：1:1 复刻 `MimicSpritePounce` + `UPlayerKnockdownComponent` 仰躺稳态 1P 镜头 + 裂颅黑红水瀑 3 段魔法伤害/降 SAN
 *        → 无缝衔接 `A_SC_Pounce_Backstep` 后侧向跃步脱身（壁面/悬崖安全扫描位移）；
 *     3) 广域黑红渊潮喷射（CD 8 s）：双手自扒裂颅前摇 → `126° / 8.2 m` 拉格朗日甩尾横扫喷射，经 37 扇区 `Limits` 与 `MagicOcclusion`
 *        支持界碑石柱遮挡，命中持续造成魔法伤害 + 降 SAN。
 * - 认可水体系统：复用 `UDNWaterSurface`（`DNW2` 20B/顶双槽缓存 `DA_SC_AbyssFlow`：槽 0 扑倒喷射 / 槽 1 广域横扫）+ `M_SC_AbyssFluid`
 *   （溺亡修女 `water.ush` 同源 + 统一比尔-朗伯黑红光学厚度吸收，专服 0 渲染开销）。
 * - 死亡物理布娃娃：原生接入 **Powered Ragdoll V3**（`UMonsterCorpseRagdollComponent` 18 体解剖约束 + 44% 活体动画驱动 SLERP 肌张力衰减
 *   + 受击部位创伤 + 触地 2.4× 加速松弛 + `UHumanoidRagdollBudget` 客机预算与 0.00 ms 自动冻结 + 专服 0 物理短路）。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API ASteleCantorLord : public ACharacter, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	ASteleCantorLord(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void Landed(const FHitResult& Hit) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual FVector GetPawnViewLocation() const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Editor authoring: builds 18-body anatomical humanoid UPhysicsAsset tuned for Powered Ragdoll V3 (zero 100x scale blowup, yoke/ring excluded from floor propping). */
	UFUNCTION(BlueprintCallable, Category = "SteleCantor|Authoring")
	static bool PrepareSteleCantorPhysics(USkeletalMesh* BodyMesh);

	/** Editor authoring: packages merged SC_AbyssFlow_DNW2.bin (Slot 0 PinSpray + Slot 1 WideSpraySweep) into /Game/Monsters/SteleCantor/Water/DA_SC_AbyssFlow. */
	UFUNCTION(BlueprintCallable, Category = "SteleCantor|Authoring")
	static UDNWaterData* PrepareSteleCantorWater(const FString& FileName);

	/** Weakpoint check: split marble skull (`head`, `head_split_l/r`, `neck_01`) and exposed vocal abyss (`chasm_core`). */
	virtual bool IsWeakpointHit(const FHitResult& Hit) const;

	/** Authority healing hook invoked by T5 WhisperGarden Green Mist steles (+1% MaxHP/s). */
	float ApplyArenaMistHeal(float Amount);

	// ── IMonsterAIContract ────────────────────────────────────────────────
	virtual bool IsMonsterDead() const override { return Health <= 0.f || Motion.Action == ESteleCantorAction::Death; }
	virtual bool IsMonsterControlled() const override;
	virtual bool IsMonsterBusy() const override;
	virtual bool IsMonsterKnockedDown() const override
	{
		return Motion.Action == ESteleCantorAction::Knockdown
			|| Motion.Action == ESteleCantorAction::DownLoop
			|| Motion.Action == ESteleCantorAction::GetUp;
	}
	virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds) override;
	virtual void ExtendMonsterKnockdownControl(float Seconds) override;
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
	virtual float GetMonsterVerticalTolerance() const override { return 205.f; }
	virtual bool HasMonsterCloseSight(APawn* Candidate) const override;
	virtual bool UsesMonsterOmniSight() const override { return true; }
	virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
	virtual bool KeepPathOnMonsterAttackHandoff() const override { return false; }
	virtual bool OwnsMonsterReactionPresentation() const override { return true; }

	// ── Core LORD Stats (Lv9 千唇聆渊者 · 低语界碑花园领主) ──────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") FText DisplayName = FText::FromString(TEXT("千唇聆渊者"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") int32 Level = 12;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") EMonsterRank Rank = EMonsterRank::Lord;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats", Replicated) float MaxHealth = 9200.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "SteleCantor|Stats", Replicated) float Health = 9200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") int32 PhysicalDefense = 68;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") int32 MagicDefense = 84;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") int32 CriticalResistance = 32;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") float PhysicalAttack = 148.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") float MagicAttack = 124.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Stats") int32 ExperienceReward = 1040;

	// ── Locomotion & AI Ranges ───────────────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|AI", meta = (Units = "cm")) float AggroRange = 2400.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|AI", meta = (Units = "cm")) float LeashRange = 4000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|AI", meta = (Units = "cm/s")) float PatrolWalkSpeed = 165.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|AI", meta = (Units = "cm/s")) float ChaseRunSpeed = 435.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|AI", meta = (Units = "s")) float CorpseSeconds = 24.f;

	// ── Attack 1: Normal 2-Hit Wide Sweep Combo (包络感知标准攻距) ───────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Melee", meta = (Units = "cm")) float MeleeTriggerRange = 275.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Melee", meta = (Units = "cm")) float MeleeHit1Reach = 295.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Melee", meta = (Units = "cm")) float MeleeHit2Reach = 330.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Melee", meta = (Units = "s")) float MeleeCooldownSeconds = 2.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Melee") float MeleeHit1Multiplier = 1.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Melee") float MeleeHit2Multiplier = 1.30f;

	// ── Attack 2: Pounce Grab + Pin Spray -> Backstep Vault (CD 20 s) ────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce", meta = (Units = "cm")) float PounceMinRange = 360.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce", meta = (Units = "cm")) float PounceMaxRange = 1350.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce", meta = (Units = "cm")) float PounceCaptureRadiusCm = 165.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce", meta = (Units = "s")) float PounceCooldownSeconds = 20.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce", meta = (Units = "s")) float PouncePinDurationSeconds = 3.60f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce") float PounceSprayBurstMagicMultiplier = 0.65f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce") float PounceSprayBurstSanityDrain = 11.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce", meta = (Units = "cm")) float BackstepBackwardDistanceCm = 310.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|Pounce", meta = (Units = "cm")) float BackstepLateralDistanceCm = 120.f;

	// ── Attack 3: Wide-Area 126-deg Black-Crimson Liquid Spray Sweep (CD 8 s) ─
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|WideSpray", meta = (Units = "cm")) float WideSprayMinRange = 220.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|WideSpray", meta = (Units = "cm")) float WideSprayMaxRange = 820.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|WideSpray", meta = (Units = "s")) float WideSprayCooldownSeconds = 8.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|WideSpray", meta = (Units = "s")) float WideSprayTickInterval = 0.22f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|WideSpray") float WideSprayTickMagicMultiplier = 0.40f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SteleCantor|WideSpray") float WideSprayTickSanityDrain = 8.f;

	// ── Components ────────────────────────────────────────────────────────
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "SteleCantor|Components") TObjectPtr<UMonsterCombatComponent> Combat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "SteleCantor|Components") TObjectPtr<UMonsterCorpseRagdollComponent> Corpse;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "SteleCantor|Visual") TObjectPtr<UDNWaterSurface> AbyssWater;

private:
	UPROPERTY(ReplicatedUsing = OnRep_Motion) FSteleCantorMotion Motion;
	UPROPERTY(Replicated) uint8 ReplicatedDeathHitZone = 0;
	UPROPERTY(Replicated) FVector_NetQuantizeNormal ReplicatedDeathImpulseDir = FVector::ForwardVector;

	UFUNCTION() void OnRep_Motion();
	friend class UMineMonsterDeathAuditCommandlet;

	UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
	TSharedPtr<FStreamableHandle> Loading;

	// Local presentation only. One Motion serial drives pose, fluid and action audio.
	UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> CantorSounds;
	UPROPERTY(Transient) TObjectPtr<USoundAttenuation> CantorAttenuation;
	TSharedPtr<FSteleCantorAudio> CantorAudio;
	static void GatherCantorAudio(TArray<FSoftObjectPath>& Paths);
	void BindCantorAudio();
	void StopCantorAudio();
	void PresentCantorAudio(float Age, float SampleAge, float Length);
	void PlayCantorAt(uint8 CueId, const FVector& Where, float Gain, float Offset = 0.f);
	void NotifyCantorContact(const FVector& Where, bool bClaw);
	void NotifyCantorHurt();
	void NotifyCantorLanding(const FVector& Where);
	void UpdateCantorAlert(double Now);
	void WatchRingContact(bool bEnable);
	UFUNCTION() void OnRingContact(UPrimitiveComponent* Part, AActor* Other, UPrimitiveComponent* OtherPart,
		FVector NormalImpulse, const FHitResult& Hit);
	UFUNCTION(NetMulticast, Unreliable)
	void MulticastCantorSound(uint8 CueId, FVector_NetQuantize Where, double ServerAt);
	double LastAudioPursuit = -100.;
	double NextHurtAudio = 0.;
	uint8 HurtAudioIndex = 0;
	bool bAwaitPounceLanding = false;

	FVector HomeLocation = FVector::ZeroVector;
	TWeakObjectPtr<APawn> Target;
	TWeakObjectPtr<APawn> AttackTarget;
	TWeakObjectPtr<ACharacter> PinnedVictim;
	TSet<TWeakObjectPtr<AActor>> EvadedPounceThisAttempt;
	TSet<TWeakObjectPtr<AActor>> MeleeHitSet;
	TMap<TWeakObjectPtr<AActor>, double> SprayLastTickByVictim;

	double SampleAt = -1.0;
	double UnlockAt = 0.0;
	double NextMeleeAt = 0.0;
	double NextWideSprayAt = 0.0;
	double NextPounceAt = 0.0;
	double DownEndsAt = 0.0;

	float LastActionAge = 0.f;
	float PresentedAge = 0.f;
	float ActivePounceFlightSeconds = 0.62f;
	float BackstepProgressApplied = 0.f;
	FVector BackstepOriginWorld = FVector::ZeroVector;
	FVector BackstepDeltaWorld = FVector::ZeroVector;
	FVector BackstepLookDir = FVector::ForwardVector;

	int32 PinSprayBurstsApplied = 0;
	int32 MeleeMixCounter = 0;
	uint16 PresentedSerial = 0;
	bool bLoaded = false;
	bool bPresented = false;
	bool bHit1Consumed = false;
	bool bHit2Consumed = false;
	bool bPounceCollisionIgnored = false;
	bool bSavedPounceMovement = false;
	bool bSavedPounceOrient = true;
	float SavedPounceAirControl = 0.f;

	double Clock() const;
	bool IsAttackAction(ESteleCantorAction A) const;
	void AssetsReady();
	void Enter(ESteleCantorAction Next, int8 InBackstepSide = 1);
	void Present(float DeltaSeconds);
	UAnimSequence* ClipForAction(ESteleCantorAction A) const;

	// Attack Selection & Combat Helpers (SteleCantorAttacks.cpp)
	bool SelectAttack(APawn* Enemy, ESteleCantorAction& OutAction) const;
	bool HasUnobstructedSight(const AActor* Candidate) const;
	void StepActiveAttack(float FromAge, float ToAge, float DeltaSeconds);
	void ExecuteMeleeArcHit(float ReachCm, float MinDot, float DamageMultiplier, float KnockbackCm, bool bStrongKnockback);
	void StepWideSpraySweep(float ToAge);
	void CaptureWideSprayLimits();
	void ApplyAbyssMagicAndSanityDamage(AActor* Victim, float RawMagicDamage, float SanityDrain);

	// Pounce Grab + Pin Spray + Backstep Helpers (SteleCantorAttacks.cpp)
	bool BuildPounceVelocity(APawn* Victim, FVector& OutVelocity) const;
	bool TryCaptureVictimInPounce(const FVector& Center);
	void BeginPinOnVictim(ACharacter* Victim);
	void UpdatePinAndSprayBursts(float PinElapsed);
	void ReleasePinnedVictim();
	void StartPostPinBackstep();
	void StepPostPinBackstep(float ToAge, float DeltaSeconds);
	void CancelPounceState(bool bReleaseVictim);
	int8 ChooseClearBackstepSide(const FVector& BackDir, const FVector& RightDir) const;
};
