#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MothStroke.h"
#include "MonsterCoreStats.h"
#include "CrimsonAntlerMoth.generated.h"

class UAnimSequence;
class UCrimsonAntlerMothAnimInstance;
class UMonsterCombatComponent;
class UMothFilament;
class USkeletalMesh;
struct FCrimsonMothAudio;

/** Replicated high-level behavioral state machine for Elite Hovering Moth 「赤角飞蛾 (CrimsonAntlerMoth)」. */
UENUM(BlueprintType)
enum class ECrimsonAntlerMothState : uint8
{
	Idle             = 0  UMETA(DisplayName = "待机悬停"),
	Chase            = 1  UMETA(DisplayName = "飞行追击"),
	Returning        = 2  UMETA(DisplayName = "返回归巢"),
	Hit              = 3  UMETA(DisplayName = "受击硬直"),
	Stun             = 4  UMETA(DisplayName = "眩晕失衡"),
	Knockdown        = 5  UMETA(DisplayName = "击倒坠地"),
	DownedLoop       = 6  UMETA(DisplayName = "倒地挣扎"),
	KnockdownRecover = 7  UMETA(DisplayName = "倒地起身"),
	AttackAntlerRam  = 8  UMETA(DisplayName = "普攻：赤角重撞"),
	AttackMeleeSweep = 9  UMETA(DisplayName = "普攻：翼爪横扫二连"),
	AttackDive       = 10 UMETA(DisplayName = "普攻：低空掠袭爪斩"),
	AttackWingGust   = 11 UMETA(DisplayName = "技能：绯尘翼风"),
	SkillLullaby     = 12 UMETA(DisplayName = "技能：琥珀催眠礼赞"),
	Dead             = 13 UMETA(DisplayName = "死亡"),
};

/** Atomic replicated state + serial + server start timestamp so clients stay ping-aligned and late-joiners never replay old corpses or ghost VFX. */
USTRUCT(BlueprintType)
struct FCrimsonAntlerMothStateRep
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "CrimsonAntlerMoth|State")
	ECrimsonAntlerMothState State = ECrimsonAntlerMothState::Idle;

	UPROPERTY(VisibleAnywhere, Category = "CrimsonAntlerMoth|State")
	uint32 Serial = 0;

	UPROPERTY(VisibleAnywhere, Category = "CrimsonAntlerMoth|State")
	double StartServerTime = 0.0;
	UPROPERTY() float PausedAge = -1.f;
	UPROPERTY() bool bBrokenSong = false;
};

// Short lived world-space fields survive an animation change. A late client
// reconstructs the leading edge from server time, never from packet arrival.
USTRUCT()
struct FMothField
{
	GENERATED_BODY()
	UPROPERTY() FVector_NetQuantize10 Origin = FVector::ZeroVector;
	UPROPERTY() double Start = 0.;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() float Radius = 0.f;
	UPROPERTY() float HalfAngle = 0.f;
	UPROPERTY() float Duration = 0.f;
	UPROPERTY() uint8 Kind = 0; // 1 wind, 2 return wind, 3 song, 4 pollen
	// A wave is a single wire unit: a second front cannot reuse the
	// previous origin, radius or timestamp under loss / late relevance.
	bool NetSerialize(FArchive& Ar,UPackageMap* Map,bool& bOutSuccess)
	{
		Ar.SerializeBits(&Kind,3);
		bool bValid=true;
		if(Kind)
		{
			Origin.NetSerialize(Ar,Map,bValid);
			Ar << Start << Yaw << Radius << HalfAngle << Duration;
		}
		else if(Ar.IsLoading()) *this=FMothField{};
		bOutSuccess=bValid && !Ar.IsError() && Kind<=4;
		return true;
	}
	float Age(double Now) const { return float(Now - Start); }
	bool Alive(double Now) const { return Kind && Age(Now)>=0.f && Age(Now)<Duration; }
	float Reach(double Now) const { return Radius * FMath::Clamp(Age(Now)/FMath::Max(.001f,Duration),0.f,1.f); }
};

template<> struct TStructOpsTypeTraits<FMothField> : TStructOpsTypeTraitsBase2<FMothField>
{
	enum { WithNetSerializer = true };
};

/**
 * 赤角飞蛾 (ACrimsonAntlerMoth — Lv6 精英级巨型浮空虫兽 · R8 3× 体型与 2× 贴地悬停高度版):
 *
 * - 资产与形态：复用 `SK_CrimsonAntlerMoth`（36 骨、3 级 Non-Nanite LOD、+X 朝前、1.0 原生厘米母本）运行时 3.0× 缩放
 *   （翼展 570.3 cm、体长 217.0 cm、本体高 351.4 cm），并叠加状态感知浮空抬升（+60 cm 世界高度，贴地巡飞净空翻倍至 ~96..142 cm；
 *   近战下扑顺滑压低贴合玩家胸高，击倒/倒地/死亡顺滑归零 100% 贴地无悬空），配 `UCrimsonAntlerMothAnimInstance` 全 13 条 60 fps 动作。
 * - 认可寻路体系：完整实现 `IMonsterAIContract` + `UMonsterCharacterMovementComponent` + `UMonsterCombatComponent`
 *   + `AMonsterAIController`（自动兜底 `/Game/Monsters/AI/BT_Monster`），物理胶囊 62×148 cm 并通过 `ConfigureWideBodyStairs(62, 204)`
 *   显式绑定 `HandBrain` 导航规格，接入四层防卡死寻路、友军透明索敌、冰墙/村防破障与控制打断。
 * - 认可玩家↔怪物体积互斥体系：在 `UEntityContactSubsystem` 注册 3× 胸翼 3 珠重型包络与客户端独占 3× 缩放 `HeadCamShield`/`TorsoCamShield`；
 *   突进走 `ClampMeleeLungeDelta()` 防穿身，近战命中与停距走 `ComputeEnvelopeAwareHitReach()` / `ComputeMinCombatStopRange()` 防空挥，死亡当帧注销。
 * - 统一动作与攻距时钟：全部攻击/受创/倒地/死亡采用统一 `ActionPlayRate`（默认 0.82× 巨兽重量感）与剪辑秒合同，
 *   所有近战触发距、突进行程、命中半径、特效尺度与提前量均按 3× 实测骨架与 15..240 Hz 零空挥不变量同步标定。见 MothStroke.h。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API ACrimsonAntlerMoth : public ACharacter, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	ACrimsonAntlerMoth(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual FVector GetPawnViewLocation() const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Bone skull mask (`head`) always counts as weakpoint; during Skill_Lullaby channel, exposed amber chest (`thorax`) also counts! */
	virtual bool IsWeakpointHit(const FHitResult& Hit) const;

	/** True during Skill_Lullaby channeling window where the glowing amber thorax core is bared to gunfire. */
	UFUNCTION(BlueprintPure, Category = "CrimsonAntlerMoth|Combat")
	bool IsLullabyChestExposed() const;

	/** Server-authoritative debug/audit helper to preview or test any state cleanly. */
	UFUNCTION(BlueprintCallable, Category = "CrimsonAntlerMoth|State")
	void TriggerStateForAudit(ECrimsonAntlerMothState DesiredState, APawn* InTarget = nullptr, float DurationSeconds = 2.0f);

	/** Editor authoring entry: builds tight bone-fitted CTF_UseSimpleAsComplex gunfire/weakpoint hit bodies on SK_CrimsonAntlerMoth_PhysicsAsset and verifies 3-LOD screen sizes. */
	UFUNCTION(BlueprintCallable, Category = "CrimsonAntlerMoth|Authoring")
	static bool PrepareMothPhysics(USkeletalMesh* InMesh);

	/** Editor headless C++ audit: verifies AIController/BT_Monster, 3-bead EntityContact, PhysicsAsset hitscan, standard ranges, lead prediction, CDs, normal attack interval, WingGust mist, Lullaby chest-weakpoint knockdown, frozen-death & Death cleanup. */
	UFUNCTION(BlueprintCallable, Category = "CrimsonAntlerMoth|Authoring")
	static bool RunHeadlessGameplayAudit();

	// ── IMonsterAIContract ────────────────────────────────────────────────
	virtual bool IsMonsterDead() const override { return State == ECrimsonAntlerMothState::Dead || Health <= 0.f; }
	virtual bool IsMonsterControlled() const override;
	bool IsAttackingState() const
	{
		return State == ECrimsonAntlerMothState::AttackAntlerRam
			|| State == ECrimsonAntlerMothState::AttackMeleeSweep
			|| State == ECrimsonAntlerMothState::AttackDive
			|| State == ECrimsonAntlerMothState::AttackWingGust
			|| State == ECrimsonAntlerMothState::SkillLullaby;
	}
	virtual bool IsMonsterBusy() const override
	{
		return IsAttackingState()
			|| State == ECrimsonAntlerMothState::Hit
			|| State == ECrimsonAntlerMothState::Stun
			|| State == ECrimsonAntlerMothState::Knockdown
			|| State == ECrimsonAntlerMothState::DownedLoop
			|| State == ECrimsonAntlerMothState::KnockdownRecover
			|| State == ECrimsonAntlerMothState::Dead;
	}
	virtual bool IsMonsterKnockedDown() const override
	{
		return State == ECrimsonAntlerMothState::Knockdown
			|| State == ECrimsonAntlerMothState::DownedLoop
			|| State == ECrimsonAntlerMothState::KnockdownRecover;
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
	virtual float GetMonsterVerticalTolerance() const override { return 260.f; }
	virtual bool HasMonsterCloseSight(APawn* Target) const override;
	virtual float GetMonsterStopHoldGrace() const override;
	virtual bool UsesMonsterOmniSight() const override { return false; }
	virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
	virtual bool KeepPathOnMonsterAttackHandoff() const override { return true; }
	virtual bool OwnsMonsterReactionPresentation() const override { return true; }
	virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds) override;
	virtual void ExtendMonsterKnockdownControl(float Seconds) override;

	// ── Core Stats & Profile (Lv10 Lord: 赤角飞蛾, HedgeMaze T8 ×2 +50%~100% over MineCavern) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") FText DisplayName = FText::FromString(TEXT("赤角飞蛾"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") int32 Level = 10;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") EMonsterRank Rank = EMonsterRank::Lord;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats", Replicated) float MaxHealth = 5000.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "CrimsonAntlerMoth|Stats", Replicated) float Health = 5000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") int32 PhysicalDefense = 54;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") int32 MagicDefense = 68;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") int32 CriticalResistance = 28;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") float PhysicalAttack = 130.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") float MagicAttack = 108.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Stats") int64 ExperienceReward = 560;

	// ── Locomotion, Scale, Hover Altitude & Cadence (R8 3x Giant + 2x Flight Clearance) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Scale", meta = (ClampMin = "0.5", ClampMax = "6.0")) float BodyScale = MothStroke::BodyScale;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Scale", meta = (Units = "cm", ClampMin = "0.0", ClampMax = "240.0")) float AirborneHoverLiftWorldCm = MothStroke::AirborneHoverLiftWorldCm;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Scale", meta = (ClampMin = "0.45", ClampMax = "1.5")) float ActionPlayRate = MothStroke::ActionPlayRate;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Scale", meta = (ClampMin = "0.50", ClampMax = "1.5")) float ControlReactPlayRate = MothStroke::ControlReactPlayRate;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "cm")) float AggroRange = 2800.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "cm")) float LeashRange = 5200.f;
	/** Pursuit stand-off stays well outside 3x thorax envelope (168 cm floor) and inside AntlerRam stationary reach (360 cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "cm")) float StopRange = 315.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "cm/s")) float PatrolWalkSpeed = 285.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "cm/s")) float ChaseMoveSpeed = 540.f;
	/** Global normal melee attack recovery interval so giant attacks maintain crisp readable spacing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "s", ClampMin = "0.2")) float NormalAttackInterval = 1.65f;
	/** Global cooldown shared between special skills (WingGust / Lullaby) to avoid oppressive back-to-back casting. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "s", ClampMin = "0.5")) float SkillGlobalCooldown = 3.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "s")) float HitReactDuration = 0.70f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "s")) float KnockdownFallDuration = 1.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "s")) float DefaultDownLoopSeconds = 2.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "s")) float KnockdownRecoverDuration = 1.40f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|AI", meta = (Units = "s")) float CorpseSeconds = 14.f;

	// ── Normal Attack 1: Attack_AntlerRam (贴身赤角重撞 · 1.20s clip @ 0.82x = 1.46s · 3x antler reach 308+42 cm) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "cm")) float AntlerRamTriggerRange = MothStroke::Short;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "cm")) float AntlerRamHitRange = 360.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam") float AntlerRamHalfArcDeg = 50.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam") float AntlerRamDamageMultiplier = 1.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "s")) float AntlerRamCooldown = 3.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "s")) float AntlerRamDuration = 1.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "s")) float AntlerRamHitStart = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "s")) float AntlerRamHitEnd = 0.54f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "cm/s")) float AntlerRamLungeSpeed = 900.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "cm/s")) float AntlerRamKnockbackSpeed = 480.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|AntlerRam", meta = (Units = "cm/s")) float AntlerRamKnockbackLift = 175.f;

	// ── Normal Attack 2: Attack_MeleeSweep (贴身翼爪横扫二连 · 1.40s clip @ 0.82x = 1.71s · 3x wing reach 400..430+42 cm · ±84° anti-flank) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep", meta = (Units = "cm")) float MeleeSweepTriggerRange = MothStroke::Sweep;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep", meta = (Units = "cm")) float MeleeSweepHitRange = 445.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep") float MeleeSweepHalfArcDeg = 84.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep") float MeleeSweepHit1DamageMultiplier = 0.85f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep") float MeleeSweepHit2DamageMultiplier = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep", meta = (Units = "s")) float MeleeSweepCooldown = 4.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep", meta = (Units = "s")) float MeleeSweepDuration = 1.40f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep", meta = (Units = "s")) float MeleeSweepHit1Time = 0.38f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|MeleeSweep", meta = (Units = "s")) float MeleeSweepHit2Time = 0.78f;

	// ── Normal Attack 3: Attack_Dive (中近距掠袭爪斩 · 1.30s clip @ 0.82x = 1.59s · 3x pounce 440..780 cm, 406 cm stroke) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "cm")) float DiveMinRange = 440.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "cm")) float DiveMaxRange = 780.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "cm")) float DiveHitRange = MothStroke::Long;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive") float DiveHalfArcDeg = 60.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive") float DiveDamageMultiplier = 1.40f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "s")) float DiveCooldown = 5.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "s")) float DiveDuration = 1.30f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "s")) float DiveHitStart = 0.58f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "s")) float DiveHitEnd = 0.71f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Combat|Dive", meta = (Units = "cm/s")) float DiveLungeSpeed = 1450.f;

	// ── Skill 1: Attack_WingGust (中距技能：绯尘翼风 + 动态落点滞留眠雾 · 1.40s clip @ 0.82x = 1.71s · CD 9.5s) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "cm")) float WingGustMinRange = 520.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "cm")) float WingGustMaxRange = 1180.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "cm")) float WingGustConeRange = 1320.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust") float WingGustHalfArcDeg = 46.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust") float WingGustPrimaryDamageMultiplier = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust") float WingGustFollowupDamageMultiplier = 0.65f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustCooldown = 9.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustDuration = 1.40f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustVfxTime = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustPrimaryHitTime = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustFollowupHitTime = 0.96f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "cm/s")) float WingGustKnockbackSpeed = 580.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustSlowSeconds = 4.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (ClampMin = "0.05", ClampMax = "0.80")) float WingGustSlowPercent = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustMistDuration = 2.80f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "cm")) float WingGustMistRadius = 420.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust", meta = (Units = "s")) float WingGustMistTickInterval = 0.65f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|WingGust") float WingGustMistTickDamageMultiplier = 0.20f;

	// ── Skill 2: Skill_Lullaby (中远距技能：琥珀催眠礼赞 × 提前量引导 + 弱点击落 · 2.00s clip @ 0.82x = 2.44s · CD 14.5s) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "cm")) float LullabyMinRange = 760.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "cm")) float LullabyMaxRange = 1950.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "cm")) float LullabyWaveRange = 2160.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby") float LullabyHalfArcDeg = 38.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby") float LullabyDamageMultiplier = 1.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "s")) float LullabyCooldown = 14.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "s")) float LullabyDuration = 2.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "s")) float LullabyVfxTime = 0.267f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "s")) float LullabyReleaseTime = 1.433f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "s")) float LullabyStunSeconds = 1.80f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "s")) float LullabySlowSeconds = 5.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (ClampMin = "0.05", ClampMax = "0.80")) float LullabySlowPercent = 0.35f;
	/** Cumulative weakpoint damage on exposed amber chest/head during channel required to shatter Lullaby into Knockdown! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby") float LullabyInterruptDamageThreshold = 240.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "CrimsonAntlerMoth|Skills|Lullaby", meta = (Units = "s")) float LullabyInterruptDownSeconds = 2.40f;

	// ── Components & Replicated State ─────────────────────────────────────
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "CrimsonAntlerMoth|Components") TObjectPtr<UMonsterCombatComponent> Combat;

	/** Authoritative atomic wire state + serial (prevents client State/Serial split-order missed animations). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_StateRep, Category = "CrimsonAntlerMoth|State")
	FCrimsonAntlerMothStateRep StateRep;

	/** Local/server cached state mirror (always kept in lockstep with StateRep.State). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "CrimsonAntlerMoth|State")
	ECrimsonAntlerMothState State = ECrimsonAntlerMothState::Idle;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "CrimsonAntlerMoth|State")
	TWeakObjectPtr<APawn> TrackedTarget;

	// Shared clip-space time cursor for authored combat/landing phases, including control pauses.
	float ActionRateForState(ECrimsonAntlerMothState InState) const;
	float MotionAge() const { return StateElapsed * ActionRateForState(State); }
	float GetAirborneHoverLiftMeshCm() const { return AirborneHoverLiftWorldCm / FMath::Max(0.25f, BodyScale); }

	// Diagnostic readouts for automated audits / tuning
	float GetNormalAttackIntervalLeft() const { return NormalAttackIntervalLeft; }
	float GetSkillGlobalCooldownLeft() const { return SkillGlobalCooldownLeft; }
	float GetWingGustCooldownLeft() const { return WingGustCooldownLeft; }
	float GetLullabyCooldownLeft() const { return LullabyCooldownLeft; }
	bool HasActiveMistZone() const { return Pollen.Alive(CurrentSyncedServerTime()); }
	FVector GetMistZoneCenter() const { return Pollen.Origin; }

protected:
	UFUNCTION() void OnRep_StateRep();
	UFUNCTION(NetMulticast, Unreliable)
	void MulticastMothSound(FVector_NetQuantize Point, uint8 CueId, double EventTime);
	UFUNCTION(NetMulticast, Unreliable) void MulticastMothExposure(APawn* Victim, bool bSong);

	void EnsureAssetsLoaded();
	static void GatherAudioPaths(TArray<FSoftObjectPath>& Out);
	void StartMothAudio();
	void StopMothAudio();
	void TickMothAudio(float DeltaSeconds, bool bFrozen);
	void NotifyMothContact(const FVector& Point, uint8 SoundKind);
	void NotifyMothHurt();
	void UpdateMothAlert();
	UCrimsonAntlerMothAnimInstance* GetMothAnim() const;

	void SetState(ECrimsonAntlerMothState NewState, bool bForceRestart = false);
	void ApplyStatePresentation(bool bForceRestart, float InitialAgeSeconds = 0.f);
	double CurrentSyncedServerTime() const;
	void NotifyAIResumedFromActionAuthority();

	// ── Predictive Lead Aiming (MonsterSpellAim wall-clamped & jump-immune) ─
	FVector ResolveAimPoint(const APawn* Target, float LeadSeconds, float MaxLeadCm, float LeadStrength) const;
	FVector ResolveStrokeAim(const APawn* Target, bool bDive) const;
	void FaceAimPoint2D(const FVector& AimPoint, float DeltaSeconds, float TurnRateDegPerSec);

	// ── Target & Sight Evaluation (with 80ms zero-alloc decision cache) ───
	bool HasUnobstructedCombatSight(const APawn* Target, const TArray<APawn*>* IgnoredOpponents = nullptr) const;
	bool CanAntlerRamTarget(APawn* Candidate) const;
	bool CanMeleeSweepTarget(APawn* Candidate) const;
	bool CanDiveTarget(APawn* Candidate) const;
	bool CanWingGustTarget(APawn* Candidate) const;
	bool CanLullabyTarget(APawn* Candidate) const;
	bool CanAdvance() const;
	float AvailableStroke(const APawn* Candidate,const FVector& Direction,float Travel,bool bCheckCeiling) const;
	bool HasDiveCorridorClearance(const APawn* Candidate, const FVector& Direction) const;
	bool CanCloseGap(const APawn* Candidate,float Reach,float MaxStep) const;

	// ── Server-Authoritative Combat Clocks & Hit Execution ────────────────
	void TickAuthorityState(float DeltaSeconds);
	void TickAttackAntlerRam(float DeltaSeconds);
	void TickAttackMeleeSweep(float DeltaSeconds);
	void TickAttackDive(float DeltaSeconds);
	void TickAttackWingGust(float DeltaSeconds);
	void TickSkillLullaby(float DeltaSeconds);
	void TickMistZoneAuthority(float DeltaSeconds);
	void StepBoundedMeleeLunge(const FVector& LungeDir2D, float StepCm);

	void ExecuteConeMeleeHit(float BaseReachCm, float MinSurfaceSwingCm, float HalfArcDeg,
		float DamageMultiplier, float DamageCap, float KnockbackSpeed, float KnockbackLift,
		bool bApplyBleed, uint8 SoundKind, TSet<TWeakObjectPtr<AActor>>& HitSet);
	void ReleaseFront(uint8 Kind, float EventTime);
	void TickFrontAuthority();
	bool ClearFieldPath(const FVector& Origin, APawn* Victim, const TArray<APawn*>& Others) const;
	void BeginAttackCommonAuthority(APawn* Candidate, ECrimsonAntlerMothState AttackState);
	void FinishAttackCommonAuthority(bool bWasNormalAttack);

	friend class UMothFilament;
	friend class AMothWireController;
	void StartDeathPresentation(float InitialAgeSeconds = 0.f);
	UPROPERTY(Transient) TObjectPtr<USkeletalMesh> LoadedMesh;
	UPROPERTY(Transient) TObjectPtr<UMothFilament> Filament;
	TSharedPtr<FCrimsonMothAudio> MothAudio;
	double LastPursuitAudioTime = -100.;
	double NextHurtAudioTime = 0.;
	uint8 HurtSoundIndex = 0;
	uint8 SoundedStrikes = 0;

	FVector HomeLocation = FVector::ZeroVector;
	TWeakObjectPtr<APawn> ActiveAttackTarget;
	FVector LockedAttackDir2D = FVector::ForwardVector;

	// Cooldowns (all committed on attack START to guarantee zero-CD interrupt exploits are impossible!)
	float NormalAttackIntervalLeft = 0.f;
	float SkillGlobalCooldownLeft  = 0.f;
	float AntlerRamCooldownLeft    = 0.f;
	float MeleeSweepCooldownLeft   = 0.f;
	float DiveCooldownLeft         = 0.f;
	float WingGustCooldownLeft     = 0.f;
	float LullabyCooldownLeft      = 0.f;
	bool  bPreferSweepNext         = false;

	// State progression & per-attack hit latches
	float StateElapsed = 0.f;
	float ActiveControlDuration = 0.f;
	float PendingDownSeconds = 1.80f;
	uint32 LastAppliedStateSerial = 0;
	bool bDeathPresentationStarted = false;
	bool bDeathAwarded = false;
	bool bAssetsLoaded = false;

	bool bHit1Consumed = false;
	bool bHit2Consumed = false;
	bool bIceWallHitThisSwing = false;
	float LastStrokeAge = 0.f;
	bool bBoundLastTick = false;
	bool bStrokeLocked = false;
	mutable bool bCachedCanAdvance = false;
	float LullabyWeakpointDamageTaken = 0.f;
	float PendingMistZoneForwardDist = 560.f;
	TSet<TWeakObjectPtr<AActor>> ActiveSwingHitSet;

	UPROPERTY(Replicated) FMothField Front;
	UPROPERTY(Replicated) FMothField Pollen;
	float LastWaveReach = -1.f;
	int32 MistTicks = 0;
	TSet<TWeakObjectPtr<AActor>> WaveHits;

	// Client locomotion smoothing & 50ms motion-invalidated CanMonsterAttack decision cache
	float SmoothedSpeed2D = 0.f;
	float PrevYawDeg = 0.f;
	bool bHasPrevYaw = false;
	mutable double CachedCanAttackTime = -10.0;
	mutable TWeakObjectPtr<APawn> CachedCanAttackCandidate;
	mutable FVector CachedCanAttackSelfLoc = FVector::ZeroVector;
	mutable FVector CachedCanAttackTargetLoc = FVector::ZeroVector;
	mutable bool bCachedCanAttackResult = false;
};
