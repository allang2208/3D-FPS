#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "RootseerLordMonster.generated.h"

class ARootseerRootEntangleActor;
class ARootseerSporeDomainActor;
class ARootseerSummonedEye;
class UAnimSequence;
class UAudioComponent;
class UCombatStatusFormula;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMonsterCombatComponent;
class UPointLightComponent;
class URootseerLordAnimInstance;
class USkeletalMesh;
class USoundBase;
class UStaticMeshComponent;

/** Replicated high-level behavioral state machine for LORD Monster 「魔眼菌丝树精 (RootseerLord)」. */
UENUM(BlueprintType)
enum class ERootseerLordState : uint8
{
	Idle        = 0, // Levitating hover idle (+52 cm clearance)
	Awaken      = 1, // First-aggro 1.25 s levitation flare & antler intimidation
	DriftPatrol = 2, // Serene spectral gliding patrol (200 cm/s)
	DriftChase  = 3, // Predatory fast gliding pursuit (420 cm/s)
	Returning   = 4, // Gliding return to home anchor with full recovery on arrival
	Attack      = 5, // LORD skill state: Laser / SporeDomain / SummonEyes / RootEntangle
	Stagger     = 6, // HitReact / Toughness Break / Explicit Stun
	Dead        = 7, // Terminal ground-collapse death & corpse cleanup
	Rooting     = 8, // Skill 4 Phase 2 transition (<=50% HP): slowly descends & roots permanently into ground!
};

/** Active LORD combat skill selector inside ERootseerLordState::Attack. */
UENUM(BlueprintType)
enum class ERootseerLordAttackKind : uint8
{
	None         = 0,
	VoidLaser    = 1, // Skill 1: Branch gather -> 3.0s (+1.0s rooted = 4.0s) purple laser (CD 10s, lead aim)
	SporeDomain  = 2, // Skill 2: Left-right shake -> 30m x 10s (+5s rooted = 15s) purple spore domain (CD 40s, lead aim)
	SummonEyes   = 3, // Skill 3: Symmetric floating eyes (2 -> 4 rooted, 1.5s secondary laser CD 7s, lead aim)
	RootEntangle = 4, // Skill 5 (Phase 2 Rooted Exclusive): 1.5s purple magic circle -> root eruption (3s bind + physical DoT)
};

/** Replicated server-clock payload for Skill 5 Root Entangle boss cast animation. */
USTRUCT(BlueprintType)
struct FRootseerRootEntangleCastState
{
	GENERATED_BODY()

	UPROPERTY() uint32 Serial = 0;
	UPROPERTY() bool bActive = false;
	UPROPERTY() double StartServerTime = 0.0;
};

/** Replicated server-clock payload for Skill 2 left-right canopy shaking cast presentation. */
USTRUCT(BlueprintType)
struct FRootseerSporeCastState
{
	GENERATED_BODY()

	UPROPERTY() uint32 Serial = 0;
	UPROPERTY() bool bActive = false;
	UPROPERTY() bool bReleased = false;
	UPROPERTY() double StartServerTime = 0.0;
};

/** Replicated server-clock payload for Skill 3 twin eyeball summoning cast presentation. */
USTRUCT(BlueprintType)
struct FRootseerSummonCastState
{
	GENERATED_BODY()

	UPROPERTY() uint32 Serial = 0;
	UPROPERTY() bool bActive = false;
	UPROPERTY() double StartServerTime = 0.0;
};

/** Replicated server-clock payload for the Void-Mycelium Purple Laser (shared single source of truth across server & clients). */
USTRUCT(BlueprintType)
struct FRootseerLaserState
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
 * 魔眼菌丝树精 (ARootseerLordMonster — LORD 首领级浮空漂移型暗黑奇幻树精):
 *
 * - 骨架与形体：`SK_RootseerLord`（29 根语义骨骼、4 级 Non-Nanite LOD、277.6 cm 本体高度 + 42 cm 悬浮净空 = 320 cm 压迫感，
 *   胶囊 50×312 cm 原生复用 `BlindSupplicantM07` NavAgent 零导航冲突）。
 * - 状态机与表现：由原生 C++ `URootseerLordAnimInstance` 驱动 7 条 60fps 非匀速动画（浮空待机、慢速漂移、高速追击漂移、
 *   警觉苏醒、受击硬直、破韧眩晕、坠地死亡），叠加程序化侧倾过弯与中央魔眼（`eye_ball`）实时凝视追踪；中央巨眼为精确弱点（必暴）。
 * - 接入标准：`IMonsterAIContract` + `UMonsterCharacterMovementComponent` + `UMonsterCombatComponent` + `BT_Monster` 四层防卡墙体系，
 *   完整联机复制、专服零光照/零材质/零动画开销、已留好 `Attack` 技能扩展入口。
 */
UCLASS(Blueprintable, Placeable)
class FPSGAME_API ARootseerLordMonster : public ACharacter, public IMonsterAIContract
{
	GENERATED_BODY()

public:
	ARootseerLordMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
	virtual void LaunchCharacter(FVector LaunchVelocity, bool bXYOverride, bool bZOverride) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual FVector GetPawnViewLocation() const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** World-space center of the central Magic Eye (shared by AI sight, gaze tracking, and laser origin). */
	UFUNCTION(BlueprintPure, Category = "RootseerLord")
	FVector GetMagicEyeLocation() const;

	/** World-space front cornea exit muzzle for the purple void laser. */
	UFUNCTION(BlueprintPure, Category = "RootseerLord")
	FVector GetMagicEyeMuzzleLocation() const;

	/** Editor authoring: populates tight 16-body CTF_UseSimpleAsComplex hitbox PhysicsAsset (with central Magic Eye weakpoint sphere). */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	static bool PrepareRootseerPhysics(USkeletalMesh* InMesh, bool bApply = true);

#if WITH_EDITOR
	/** Editor D3D12 visual QA helper: forces deterministic laser stage (Charge/Fire/Recover) & updates bone tremor + VFX. */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	bool PreviewLaserStage(float StageAgeSec, const FVector& TargetWorldPos);

	/** Editor D3D12 visual QA helper: forces deterministic Skill 2 left-right spore shake cast stage & updates bone sway + shedding motes. */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	bool PreviewSporeCastStage(float StageAgeSec);

	/** Editor D3D12 visual QA helper: forces deterministic Skill 3 twin-eye summoning pose & antler flare. */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	bool PreviewSummonCastStage(float StageAgeSec);

	/** Editor D3D12 visual QA helper: forces deterministic Skill 4 Phase 2 Rooted Tree Form descent & upper-torso yaw! */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	bool PreviewPhase2RootedStage(float RootingAgeSec, float UpperAimYawOffsetDeg);

	/** Paired CPU pose sampling in an unsaved editor world. No combat or playback. */
	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	FString SampleWaistMotion(FName Motion, float AtSeconds, float TargetYaw, float Dt, bool bReference);

	UFUNCTION(BlueprintCallable, Category = "RootseerLord|Authoring")
	static bool ExportWaistGeometry(const FString& OutputDirectory);
#endif

	/** Callback invoked by ARootseerSummonedEye when shot down or dismissed so Boss tracks open eye slots. */
	void OnSummonedEyeDestroyed(ARootseerSummonedEye* Eye);

	/** Number of living summoned eyes currently accompanying Rootseer (0..2 in Phase 1, 0..4 in Phase 2 Rooted). */
	int32 GetLivingSummonedEyeCount() const;

	/** Phase 2 Rooted Tree Form helpers & live skill empowerment getters. */
	bool IsRootedTreeForm() const { return bIsRootedTreeForm; }
	float GetUpperAimYaw() const { return bIsRootedTreeForm ? RootedUpperAimYaw : float(GetActorRotation().Yaw); }
	FVector GetUpperAimForwardVector() const { return FRotator(0.f, GetUpperAimYaw(), 0.f).Vector(); }
	float GetEffectiveLaserFireDuration() const { return LaserFireDuration + (bIsRootedTreeForm ? Phase2BonusLaserDuration : 0.f); }
	float GetEffectiveSporeDomainDuration() const { return SporeDomainDuration + (bIsRootedTreeForm ? Phase2BonusSporeDuration : 0.f); }
	int32 GetEffectiveMaxSummonedEyes() const { return bIsRootedTreeForm ? FMath::Clamp(Phase2MaxSummonedEyes, 2, 4) : 2; }

	/** Shared cover-safe target lead prediction (MonsterSpellAim::PredictTargetPosition + 1.0x->0.5x->0.0x fallback). */
	FVector ComputeCoverSafeLeadPoint(const APawn* Target, const FVector& SightOrigin, float LeadSeconds, float MaxLeadCm, float LeadStrength) const;

	/** Giant central Magic Eye (`eye_socket` / `eye_ball`) weakpoint check -> guaranteed precision critical hit! */
	bool IsWeakpointHit(const FHitResult& Hit) const;

	// ── IMonsterAIContract ────────────────────────────────────────────────
	virtual bool IsMonsterDead() const override { return State == ERootseerLordState::Dead || Health <= 0.f; }
	virtual bool IsMonsterControlled() const override;
	virtual bool IsMonsterBusy() const override
	{
		return State == ERootseerLordState::Awaken
			|| State == ERootseerLordState::Rooting
			|| State == ERootseerLordState::Attack
			|| State == ERootseerLordState::Stagger
			|| State == ERootseerLordState::Dead;
	}
	virtual bool IsMonsterKnockedDown() const override { return false; }
	virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
	virtual void SetMonsterTarget(APawn* NewTarget) override;
	virtual bool CanMonsterAttack(APawn* Candidate) const override;
	virtual bool TryStartMonsterAttack(APawn* Candidate) override;
	virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) override;
	virtual float GetMonsterAggroRange() const override { return AggroRange; }
	virtual float GetMonsterLeashRange() const override { return LeashRange; }
	virtual float GetMonsterStopRange() const override { return bIsRootedTreeForm ? 3400.f : StopRange; }
	virtual bool IsMonsterAnchored() const override { return bIsRootedTreeForm; }
	virtual FVector GetMonsterHome() const override { return bIsRootedTreeForm ? RootedAnchorLocation : HomeLocation; }
	virtual void OnMonsterReachedHome() override;
	virtual void InterruptMonsterAttack(float Seconds) override;
	virtual void FinishMonsterHitReaction() override;
	virtual void CancelMonsterAttack() override;
	virtual void FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds) override;
	virtual float GetMonsterVerticalTolerance() const override { return 340.f; }
	virtual bool UsesMonsterOmniSight() const override { return true; }
	virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
	virtual bool KeepPathOnMonsterAttackHandoff() const override { return false; }
	virtual bool OwnsMonsterReactionPresentation() const override { return true; }

	// ── Core LORD Stats ───────────────────────────────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") FText DisplayName = FText::FromString(TEXT("魔眼菌丝树精"));
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") int32 Level = 12;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") EMonsterRank Rank = EMonsterRank::Lord;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats", Replicated) float MaxHealth = 9000.f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Stats", Replicated) float Health = 9000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") int32 PhysicalDefense = 72;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") int32 MagicDefense = 88;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") int32 CriticalResistance = 32;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") float PhysicalAttack = 144.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") float MagicAttack = 124.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Stats") int64 ExperienceReward = 1080;

	// ── Floating / Drifting Locomotion & AI Ranges ────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "cm")) float AggroRange = 2600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "cm")) float LeashRange = 4600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "cm")) float StopRange = 760.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "cm/s")) float PatrolDriftSpeed = 200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "cm/s")) float ChaseDriftSpeed = 420.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "s")) float AwakenDuration = 1.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "s")) float DeathSlamTimeSec = 1.22f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|AI", meta = (Units = "s")) float CorpseSeconds = 20.f;

	// ── Skill 1: Void-Mycelium Purple Laser Attack ────────────────────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "cm", ClampMin = "400")) float LaserMaxRange = 2200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "s", ClampMin = "0.4")) float LaserChargeDuration = 1.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "s", ClampMin = "0.5")) float LaserFireDuration = 3.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "s", ClampMin = "0.1")) float LaserRecoverDuration = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "s", ClampMin = "0.05")) float LaserTickInterval = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "cm", ClampMin = "12")) float LaserBeamRadius = 38.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (ClampMin = "0.05")) float LaserDamageMultiplier = 0.24f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "s", ClampMin = "1.0")) float LaserCooldown = 10.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "deg/s")) float LaserChargeTurnRateDeg = 165.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Laser", meta = (Units = "deg/s")) float LaserFireTrackRateDeg = 44.f;

	// ── Skill 2: Left-Right Shake -> 30 m x 10 s Purple Spore Dust Domain ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (Units = "s", ClampMin = "1.0")) float SporeDomainCooldown = 40.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (Units = "cm", ClampMin = "400")) float SporeDomainTriggerRange = 2750.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (Units = "cm", ClampMin = "300")) float SporeDomainRadius = 3000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (Units = "s", ClampMin = "1.0")) float SporeDomainDuration = 10.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (Units = "s", ClampMin = "0.2")) float SporeDomainTickInterval = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (ClampMin = "0.05")) float SporeDomainMagicDamageMultiplier = 0.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (ClampMin = "0", ClampMax = "100")) float SporeDomainSanLossPercentPerSec = 2.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (ClampMin = "0", ClampMax = "50")) float SporeDomainDrunkStacksPerSec = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (Units = "s", ClampMin = "0.3")) float SporeCastWindup = 1.15f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SporeDomain", meta = (Units = "s", ClampMin = "0.1")) float SporeCastRecover = 0.55f;

	// ── Skill 3: Summon Symmetric Twin Floating Eyes (1.5s Secondary Laser, CD 7s) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SummonEyes", meta = (Units = "s", ClampMin = "2.0")) float SummonEyesCooldown = 28.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SummonEyes", meta = (Units = "cm", ClampMin = "400")) float SummonEyesTriggerRange = 2600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SummonEyes", meta = (Units = "s", ClampMin = "0.4")) float SummonEyesCastDuration = 1.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SummonEyes", meta = (ClampMin = "50")) float SummonEyeMaxHealth = 900.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SummonEyes", meta = (Units = "s", ClampMin = "0.5")) float SummonEyeLaserDuration = 1.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|SummonEyes", meta = (Units = "s", ClampMin = "1.0")) float SummonEyeLaserCooldown = 7.0f;

	// ── Skill 4: Phase 2 Permanent Rooted Tree Form (<= 50% HP) ───────────
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (ClampMin = "0.1", ClampMax = "0.9")) float Phase2HealthThresholdRatio = 0.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (Units = "s", ClampMin = "0.5")) float RootingTransitionDuration = 2.20f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (Units = "s", ClampMin = "1.0")) float RootedFastRegenDuration = 20.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (ClampMin = "0")) float RootedFastRegenPercentPerSec = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (ClampMin = "0")) float RootedSlowRegenPercentPerSec = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (Units = "s", ClampMin = "0")) float Phase2BonusLaserDuration = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (Units = "s", ClampMin = "0")) float Phase2BonusSporeDuration = 5.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|Phase2Rooted", meta = (ClampMin = "2", ClampMax = "4")) int32 Phase2MaxSummonedEyes = 4;

	// ── Skill 5 (Phase 2 Exclusive): Root Entangle (1.5s Purple Magic Circle -> 3s Bind + Physical DoT) ──
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (Units = "s", ClampMin = "2.0")) float RootEntangleCooldown = 14.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (Units = "cm", ClampMin = "400")) float RootEntangleMaxRange = 2600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (Units = "cm", ClampMin = "100")) float RootEntangleRadiusCm = 260.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (Units = "s", ClampMin = "0.5")) float RootEntangleTelegraphSec = 1.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (Units = "s", ClampMin = "0.1")) float RootEntangleLockBeforeEruptSec = 0.45f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (Units = "s", ClampMin = "0.5")) float RootEntangleBindDurationSec = 3.00f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (ClampMin = "0.05")) float RootEntanglePhysicalDmgMultiplier = 0.50f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RootseerLord|RootEntangle", meta = (Units = "s", ClampMin = "0.2")) float RootEntangleCastDuration = 0.85f;

	// ── Components ────────────────────────────────────────────────────────
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord") TObjectPtr<UMonsterCombatComponent> Combat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|VFX") TObjectPtr<UPointLightComponent> EyeGlowLight;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Laser") TObjectPtr<UInstancedStaticMeshComponent> LaserStreamsISM;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Laser") TObjectPtr<UStaticMeshComponent> LaserBeamMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Laser") TObjectPtr<UStaticMeshComponent> LaserEyeOrbMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Laser") TObjectPtr<UStaticMeshComponent> LaserImpactOrbMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Laser") TObjectPtr<UStaticMeshComponent> LaserImpactRingMesh;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Laser") TObjectPtr<UPointLightComponent> LaserImpactLight;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|SporeDomain") TObjectPtr<UInstancedStaticMeshComponent> SporeCastMotesISM;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RootseerLord|Phase2Rooted") TObjectPtr<UStaticMeshComponent> AnchoredRootsMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_State, Category = "RootseerLord|State")
	ERootseerLordState State = ERootseerLordState::Idle;

	/** Replicated target actor so remote clients smoothly aim the central Magic Eye at the same victim. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "RootseerLord|State")
	TWeakObjectPtr<APawn> TrackedTarget;

	/** Replicated ground-slam shatter flag so remote clients launch Chaos branch/bark/root debris in sync. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_DeathSlamTriggered, Category = "RootseerLord|State")
	bool bDeathSlamTriggered = false;

	/** Replicated server-clock Void-Mycelium Laser state (Branch Charge -> 3.0s Beam -> Recover). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_LaserState, Category = "RootseerLord|Laser")
	FRootseerLaserState LaserState;

	/** Replicated server-clock Skill 2 Spore Shake state (1.15s Left-Right Shake -> Domain Eruption -> 0.55s Recover). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_SporeCastState, Category = "RootseerLord|SporeDomain")
	FRootseerSporeCastState SporeCastState;

	/** Replicated server-clock Skill 3 Twin Eye Summon cast state (1.35s Levitation & Antler Channel). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_SummonCastState, Category = "RootseerLord|SummonEyes")
	FRootseerSummonCastState SummonCastState;

	/** Replicated server-clock Skill 5 Root Entangle cast state (Phase 2 Exclusive). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_RootEntangleCastState, Category = "RootseerLord|RootEntangle")
	FRootseerRootEntangleCastState RootEntangleCastState;

	/** Replicated Skill 4 Phase 2 Rooted Tree Form state (permanent until killed!). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_RootedTreeForm, Category = "RootseerLord|Phase2Rooted")
	bool bIsRootedTreeForm = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "RootseerLord|Phase2Rooted")
	double RootedStartServerTime = 0.0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "RootseerLord|Phase2Rooted")
	float RootedBaseYaw = 0.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "RootseerLord|Phase2Rooted")
	float RootedUpperAimYaw = 0.f;

private:
	void ConfigureMonsterAIController(AController* InController);
	void EnsureAssetsLoaded();
	URootseerLordAnimInstance* GetRootseerAnim() const;
	double GetServerClockSeconds() const;
	void SetState(ERootseerLordState NewState);
	void ApplyStatePresentation(bool bForce = false);
	void PresentMidAirRuptureLocal();
	void PresentGroundSlamScatterLocal();
	void UpdateDriftPresentation(float DeltaSeconds);
	void UpdateEyeLightVisuals(float DeltaSeconds);

	// ── Skill 1: Void-Mycelium Purple Laser (implemented in RootseerLordLaserAttack.cpp) ──
	FVector TraceMagicBeam(const FVector& From, const FVector& To) const;
	bool CanCastLaserAttack(APawn* Candidate, double Now) const;
	bool StartLaserAttackServer(APawn* Candidate, double Now);
	void TickLaserAttackServer(float DeltaSeconds);
	void ApplyLaserBeamDamageTick(const FVector& From, const FVector& To);
	void StopLaserAttackServer(double Now, bool bWasInterrupted);
	void InitLaserVisualsAndAudioLocal();
	void HideLaserVisualsLocal(bool bPlayTailAudio = false);
	void UpdateLaserPresentationLocal(float DeltaSeconds);
	void UpdateBranchToEyeChargeStreamsLocal(const FVector& EyeMuzzle, float ChargeAlpha, float ClockSec);
	void UpdateLaserFireStreamsLocal(const FVector& EyeMuzzle, const FVector& Dir, float Length, float FireElapsed, bool bHitSolid);
	void UpdateLaserAudioLocal(bool bCharging, bool bFiring, float ChargeAlpha, float FireElapsed, const FVector& EyeMuzzle);
	void StopLaserAudioLocal(bool bWithTail);
	void ApplyLocalBeamImpactCameraTremor(const FVector& EyeMuzzle, const FVector& BeamEnd, float PulseBeat, float DeltaSeconds);

	// ── Skill 2: Left-Right Shake -> 30 m x 10 s Purple Spore Dust Domain (implemented in RootseerLordSporeDomain.cpp) ──
	bool CanCastSporeDomainAttack(APawn* Candidate, double Now) const;
	ERootseerLordAttackKind SelectMonsterAttackKind(APawn* Candidate, double Now) const;
	bool StartSporeCastServer(APawn* Candidate, double Now);
	void TickSporeCastServer(float DeltaSeconds);
	void SpawnSporeDomainServer();
	void StopSporeCastServer(double Now, bool bWasInterrupted);
	void StopActiveAttackServer(double Now, bool bWasInterrupted);
	void InitSporeCastVisualsAndAudioLocal();
	void HideSporeCastVisualsLocal();
	void UpdateSporeCastPresentationLocal(float DeltaSeconds);
	void UpdateBranchSporeSheddingLocal(float ShakeAlpha, float BurstAlpha, float ClockSec);

	// ── Skill 3: Summon Twin Floating Eyes (implemented in RootseerSummonedEye.cpp) ──
	bool CanCastSummonEyesAttack(APawn* Candidate, double Now) const;
	bool StartSummonEyesCastServer(APawn* Candidate, double Now);
	void TickSummonEyesCastServer(float DeltaSeconds);
	void StopSummonEyesCastServer(double Now, bool bWasInterrupted);
	void DismissSummonedEyesServer(bool bOnlyUnmanifested, bool bShowRuptureBurst);
	void HideSummonCastVisualsLocal();
	void UpdateSummonCastPresentationLocal(float DeltaSeconds);

	// ── Skill 4 & 5: Phase 2 Rooted Tree Form & Root Entangle (implemented in RootseerRootEntangle.cpp) ──
	void EnterRootedTreeFormServer();
	void TickRootedTreeFormServer(float DeltaSeconds);
	void UpdateRootedTreePresentationLocal(float DeltaSeconds, float ForcedRootingAge = -1.f);
	void SyncRootedWaistVibrationLocal(bool bForceZero = false);
	void BindRootedPoseLocal();
	void FollowFinalRootedPose();
	void UpdateRootedReactionLocal(URootseerLordAnimInstance& Anim);
	void InitAnchoredRootsVisualsLocal();
	bool CanCastRootEntangleAttack(APawn* Candidate, double Now) const;
	bool StartRootEntangleCastServer(APawn* Candidate, double Now);
	void TickRootEntangleCastServer(float DeltaSeconds);
	void StopRootEntangleCastServer(double Now, bool bWasInterrupted);
	void ApplyUpperOrActorYawTurn(float DesiredYawDeg, float RateDegPerSec, float DeltaSeconds);

	UFUNCTION() void OnRep_State();
	UFUNCTION() void OnRep_DeathSlamTriggered();
	UFUNCTION() void OnRep_LaserState();
	UFUNCTION() void OnRep_SporeCastState();
	UFUNCTION() void OnRep_SummonCastState();
	UFUNCTION() void OnRep_RootEntangleCastState();
	UFUNCTION() void OnRep_RootedTreeForm();

	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserBeamMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserEyeOrbMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserImpactOrbMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserImpactRingMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> LaserStreamsMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> SporeCastMotesMID;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> AnchoredRootsMID;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> LaserSustainAudio;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> LaserEdgeAudio;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> SporeShakeAudio;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserAttackSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserLoopSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> LaserTailSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SporeWoodSound;

	TArray<FTransform> LaserStreamPoses;
	TArray<FTransform> SporeCastMotePoses;
	TWeakObjectPtr<ARootseerSporeDomainActor> ActiveSporeDomain;
	TWeakObjectPtr<ARootseerSummonedEye> SummonedEyes[4];
	TWeakObjectPtr<ARootseerRootEntangleActor> ActiveRootEntangle;
	FVector HomeLocation = FVector::ZeroVector;
	FVector RootedAnchorLocation = FVector::ZeroVector;
	FVector PrevActorLocation = FVector::ZeroVector;
	FVector ServerLaserAimDir = FVector::ForwardVector;
	FVector LastVisibleLaserAimPoint = FVector::ZeroVector;
	FVector SmoothedClientBeamEnd = FVector::ZeroVector;
	double NextLaserReadyTime = 0.0;
	double NextSporeDomainReadyTime = 0.0;
	double NextSummonEyesReadyTime = 0.0;
	double NextRootEntangleReadyTime = 0.0;
	int32 LaserDamageTicksEmitted = 0;
	int32 RootedRegenTicksEmitted = 0;
	int32 SporeLastCreakHalfCycle = -1;
	mutable TWeakObjectPtr<APawn> CachedAttackTarget;
	mutable double CachedAttackEvalTime = -100.0;
	mutable bool bCachedAttackReady = false;

	ERootseerLordAttackKind ActiveAttackKind = ERootseerLordAttackKind::None;
	float PrevActorYaw = 0.f;
	float SmoothedSpeed2D = 0.f;
	float SmoothedYawRate = 0.f;
	float StateElapsed = 0.f;
	float StaggerDuration = 0.60f;
	float LightPulseClock = 0.f;
	float LaserLocalVisualClock = 0.f;
	float SporeLocalVisualClock = 0.f;
	float SummonLocalVisualClock = 0.f;
	float LiveLaserChargeAlpha = 0.f;
	float LiveLaserFireAlpha = 0.f;
	float LiveLaserPulseBeat = 0.f;
	float LiveSporeShakeAlpha = 0.f;
	float LiveSporeBurstPulse = 0.f;
	float LiveSummonCastAlpha = 0.f;
	FVector LastPushedWaistJitter = FVector(FLT_MAX);
	FDelegateHandle WaistFinalized;
	FTransform RestWaistCS = FTransform::Identity;
	int32 WaistIndex = INDEX_NONE;
	bool bUsePoseWaist = false;
	FVector LastWaistColumns[4] = {};
	FVector LastHangingColumns[6] = {};
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HangingMID;
	int32 PresentedRootHit = INDEX_NONE;
	float SmoothedClientUpperYaw = 0.f;
	float SmoothedWaistTorqueRad = 0.f;
	float LastPushedWaistTorqueRad = FLT_MAX;
	uint32 LaserAudioSerial = 0;
	uint32 SporeAudioSerial = 0;
	bool bAssetsLoaded = false;
	bool bHasAwakened = false;
	bool bHasCastLaserOnce = false;
	bool bPrevLocationValid = false;
	bool bMidAirRupturePresentedLocal = false;
	bool bGroundSlamPresentedLocal = false;
	bool bHasLastVisibleLaserAimPoint = false;
	bool bLaserVisualsInitialized = false;
	bool bSporeVisualsInitialized = false;
	bool bAnchoredRootsInitialized = false;
	bool bRootedBurstPlayedLocal = false;
	bool bDeadRootedVisualsSettled = false;
	bool bHasSmoothedClientUpperYaw = false;
	bool bLaserAudioChargeActive = false;
	bool bLaserAudioFireActive = false;
	bool bHasSmoothedClientBeamEnd = false;
};
