#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterCoreStats.h"
#include "SymbioticHeartCombatKit.h"
#include "SymbioticHeartBoss.generated.h"

class UAudioComponent;
class UMaterialInstanceDynamic;
class UMonsterCombatComponent;
class UPointLightComponent;
class USkeletalMesh;
class USphereComponent;
class UStaticMeshComponent;
class USymbioticHeartAnimInstance;
class USymbioticHeartGrabComponent;

UENUM(BlueprintType)
enum class ESymbioticHeartBossState : uint8
{
	Idle           = 0, // Stationary guard facing target; chooses next attack cleanly with zero chase walk
	Awakening      = 1, // 0.85 s pedestal stone-shedding emergence intro
	KickAttack     = 2, // Attack #4: Normal non-linear heavy kick (slow coiled windup -> blazing 0.14s whip)
	CrystalMeteor  = 3, // Attack #2: RitualSway summoning 3 lead-predicted meteor waves (0.50 s interval)
	HeartResonance = 4, // Attack #3: RitualSway (142 BPM!) radiating 6x 0.50 s Magic+SAN shockwaves over 3.0 s
	GrabAttack     = 5, // Attack #1: Delegated exclusively to USymbioticHeartGrabComponent (zero conflict!)
	HitReact       = 6, // Brief stagger recoil
	Stunned        = 7, // Toughness break / external hard stun
	KnockedDown    = 8, // Knockdown -> GetUp recovery
	Dead           = 9, // Terminal state: A_SymbioticHeart_Death + t=0.72 s rupture shatter + heart stops
};

/**
 * White Cliffs Quarry Cavern Secret Boss 「共生心脏 (ASymbioticHeartBoss)」:
 *
 * - Mesh & Anim: `SK_SymbioticHeart` (4 LODs, 27 bones incl. `grab_anchor`, 276 cm tall, Yaw=-90 deg mount)
 *   driven natively by `USymbioticHeartAnimInstance` (13 states / 12x 60fps IK clips + always-on dual-layer
 *   cardiac heartbeat 62 -> 88 -> 96 -> 104 -> 112 -> 142 BPM, halting permanently at Death cardiac rupture).
 * - Stationary Tactical AI (NEVER actively walks toward player):
 *     1) Target stunned by falling Crystal Meteor -> IMMEDIATELY chains into Elden Ring Grab Charge combo!
 *     2) Heart Resonance cooldown elapsed -> IMMEDIATELY unleashes Heart Resonance (reusing RitualSway @ 142 BPM,
 *        6x 0.50 s radial shockwaves over 3.0 s dealing Magic Damage + SAN drain).
 *     3) Grab conditions met (clear LOS, valid range, off cooldown) -> launches Unblockable/Unparriable Grab Charge
 *        (dodge-only evasion w/ late tracking cutoff, slow 2.0 s skyward lift, 5x Magic+SAN ticks, forward throw knockdown).
 *     4) Inside Kick Range (<= 280 cm) -> continuously alternates Non-Linear Heavy Kick (`UEnemyMeleeDamage`) & Grab.
 *     5) Outside Kick Range (> 280 cm) -> continuously casts Crystal Meteor (3x 0.50 s lead-predicted waves of
 *        `SM_SymbioticHeart_CrystalMeteor`, 2.0 s Stun + 2 stacks 15.0 s Magic Vulnerability).
 * - ALL 4 attacks integrate `MonsterSpellAim` lead prediction (`PredictTargetPosition` / `InterceptPoint2D`).
 * - Full SP/MP replication + zero cosmetic/light/VFX overhead on `NM_DedicatedServer`.
 */
UCLASS(Blueprintable)
class FPSGAME_API ASymbioticHeartBoss : public ACharacter
{
	GENERATED_BODY()

public:
	ASymbioticHeartBoss(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

	/** Editor authoring helper: bakes crisp CTF_UseSimpleAsComplex firearm hit capsules/spheres on SK_SymbioticHeart. */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Editor")
	static bool PrepareSymbioticPhysics(USkeletalMesh* InMesh, bool bApply = true);

	/** Exposed pulsing heart core weakspot check -> guaranteed ranged precision crit! */
	bool IsWeakpointHit(const FHitResult& Hit) const;

	/** Authoritative world-space center & outward front normal of the visual beating heart weakspot. */
	FVector GetHeartWeakpointWorldCenter() const;
	FVector GetHeartWeakpointWorldForward() const;

	/** Spatial + directional front-hemisphere weakspot verification (used for component-less / rewind settlement). */
	bool IsPointOnHeartWeakpoint(const FHitResult& Hit) const;

	FVector GetHeartCoreLocalOffset() const { return HeartCoreLocalOffset; }
	FVector GetHeartCoreLocalForward() const { return HeartCoreLocalForward; }
	FVector GetSpine01LocalOffset() const { return Spine01LocalOffset; }
	FVector GetSpine02LocalOffset() const { return Spine02LocalOffset; }

	/** Authority: starts the Awakening stone-pedestal shedding burst when awakened from Symbiotic Altar. */
	void TriggerAwakeningFromAltar(APawn* InstigatorPawn);

	/** Authority callback from ASymbioticCrystalMeteor when a falling crystal stuns a player -> queues Grab combo! */
	void NotifyMeteorStunnedTarget(APawn* StunnedVictim);

	// UMonsterCombatComponent & MonsterBT integration
	bool IsDead() const { return State == ESymbioticHeartBossState::Dead || Health <= 0.f; }
	bool IsControlled() const
	{
		return State == ESymbioticHeartBossState::HitReact
			|| State == ESymbioticHeartBossState::Stunned
			|| State == ESymbioticHeartBossState::KnockedDown;
	}
	bool IsBusy() const;
	bool CanAttackTarget(APawn* Victim) const;
	bool TryStartAttack(APawn* Victim);
	void SetLocomotion(bool bMoving, bool bReturning);
	void SetCombatTarget(APawn* Target) { CombatTarget = Target; }
	void ReachedHome();

	/** Smoothly turns toward Target without ever walking toward them (stationary Boss AI contract). */
	void FaceCombatTarget(APawn* Target, float DeltaSeconds, float TurnRateDegPerSec = 260.f);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "SymbioticHeart")
	TObjectPtr<UMonsterCombatComponent> Combat;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "SymbioticHeart")
	TObjectPtr<USymbioticHeartGrabComponent> GrabComp;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Stats")
	int32 Level = 8;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Stats")
	EMonsterRank Rank = EMonsterRank::Boss;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Stats")
	float MaxHealth = 4800.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Replicated, Category = "SymbioticHeart|Stats")
	float Health = 4800.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Stats")
	int32 ExperienceReward = 550;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|AI")
	float AggroRange = 2800.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|AI")
	float LeashRange = 4200.f;

	/** Active stalking melee stop distance calibrated to MonsterCombatTuning::LongMeleeRange (285 - 50 = 235 cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|AI")
	float StopRange = 235.f;

	/** Melee Kick trigger radius strictly matched to MonsterCombatTuning::LongMeleeRange (190 * 1.5 = 285 cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|AI")
	float KickAttackRangeCm = 285.f;

	/** Regular Grab trigger max distance (pulled back > KickRange && <= 700 cm, 20 s CD). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|AI")
	float GrabMaxRangeCm = 700.f;

	/** Extended Grab combo range when target was just stunned by Crystal Meteor! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|AI")
	float StunGrabMaxRangeCm = 920.f;

	/** Attack #2 Crystal Meteor Tuning (MonsterCombatTuning::MediumLobMin/Max = 320..1600 cm, 15 s CD, 1.25 s chant, 0.25 s pre-spawn lock, 280 cm radius!) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorCooldownSeconds = 15.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorCastDurationSeconds = 1.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorLockBeforeSpawnSeconds = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorMinRangeCm = 320.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorMaxRangeCm = 1600.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorWaveIntervalSeconds = 0.50f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorFallSeconds = 0.62f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorImpactRadiusCm = 280.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorBaseMagicDamage = 48.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorStunSeconds = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	int32 MeteorMagicVulnStacks = 2;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Meteor")
	float MeteorMagicVulnDuration = 15.0f;

	/** Attack #3 Heart Resonance Tuning (reuses raised-arm tremble @ 142 BPM, 6 pulses x 0.50 s = 3.00 s, exact 680 cm magic circle!) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Resonance")
	float ResonanceCooldownSeconds = 16.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Resonance")
	float ResonanceInitialDelaySeconds = 7.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Resonance")
	float ResonanceRadiusCm = 680.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Resonance")
	float ResonancePulseIntervalSeconds = 0.50f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Resonance")
	float ResonancePulseMagicDamage = 26.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Resonance")
	float ResonancePulseSanityDrain = 6.f;

	/** Attack #4 Non-Linear Heavy Kick Tuning (EffectiveReach = 285 + 40 cm grace = 325 cm, matching MinerZombie/SupportBeamBrute!) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Kick")
	float KickBasePhysicalDamage = 58.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Kick")
	float KickHitRangeCm = 325.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Kick")
	float KickKnockbackSpeedCms = 620.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "SymbioticHeart")
	FVector HomeLocation = FVector::ZeroVector;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing = OnRep_State, Category = "SymbioticHeart")
	ESymbioticHeartBossState State = ESymbioticHeartBossState::Idle;

private:
	UFUNCTION()
	void OnRep_State();

	UFUNCTION()
	void OnRep_DeathShattered();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastResonancePulseFX(FVector_NetQuantize Origin, float RadiusCm, int32 PulseIdx);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastStoneShedBurst(FVector_NetQuantize Origin, ESymbioticStoneBurstMode Mode);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastKickImpactFX(FVector_NetQuantize HitLoc);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastHeartWeakpointFlash();

	void PresentDeathModelSplitLocal();

	void EnsureAssetsLoaded();
	void InitVisualsLocal();
	USymbioticHeartAnimInstance* ResolveAnimInstance() const;
	void SyncAnimForCurrentState();
	void SetStateAuthority(ESymbioticHeartBossState NewState);
	void FinishSkillToIdleAuthority(float RecoverySeconds);

	void StartKickAttackAuthority(APawn* Victim);
	void StartCrystalMeteorAuthority(APawn* Victim);
	void StartHeartResonanceAuthority(APawn* Victim);
	bool StartGrabAttackAuthority(APawn* Victim, bool bIgnoreCooldown, bool bBoostedStunCombo);

	void TickActiveStateAuthority(float DeltaSeconds);
	void ExecuteKickImpactAuthority();
	void SpawnMeteorWaveAuthority(int32 WaveIdx);
	void ClearPendingMeteorTimers();
	void ExecuteResonancePulseAuthority(int32 PulseIdx);
	void HandleInterrupt(float DurationSeconds);
	void EnterDeathAuthority();
	void FireDeathRuptureShatterAuthority();
	void FacePointSmooth(const FVector& WorldPoint, float DeltaSeconds, float MaxYawDegPerSec);

	UPROPERTY(VisibleAnywhere, Category = "SymbioticHeart|Combat")
	TObjectPtr<USphereComponent> HeartWeakpointSphere;

	UPROPERTY(VisibleAnywhere, Category = "SymbioticHeart|Visual")
	TObjectPtr<UPointLightComponent> HeartGlowLight;

	/** Ground-aligned ArcaneCirclesV3 magic circle matching exact ResonanceRadiusCm (680 cm) beneath Boss during HeartResonance. */
	UPROPERTY(VisibleAnywhere, Category = "SymbioticHeart|Visual")
	TObjectPtr<UStaticMeshComponent> ResonanceSigilMesh;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ResonanceSigilMID;

	TWeakObjectPtr<UAudioComponent> ActiveResonanceAudio;

	float ResonanceSigilAlpha = 0.f;
	float ResonanceSigilProgress = 0.f;
	float ResonanceSigilPulseFlash = 0.f;
	float HeartWeakpointFlashAlpha = 0.f;

	// Ref-pose bone-local offsets derived from SK_SymbioticHeart RefSkeleton (identical to PrepareSymbioticPhysics).
	FVector HeartCoreLocalOffset = FVector::ZeroVector;
	FVector HeartCoreLocalForward = FVector::ForwardVector;
	FVector Spine01LocalOffset = FVector::ZeroVector;
	FVector Spine02LocalOffset = FVector::ZeroVector;

	void UpdateResonanceSigilLocal(float DeltaSeconds);
	void PlayHeartResonanceAudioLocal();
	void StopHeartResonanceAudioLocal();
	bool HasMeleeSight(const AActor* Target) const;

	UPROPERTY(Replicated)
	uint32 ActionSerial = 0;

	UPROPERTY(ReplicatedUsing = OnRep_DeathShattered)
	bool bDeathShattered = false;

	bool bAwakeningBurstPresentedLocal = false;
	bool bDeathSplitPresentedLocal = false;

	TWeakObjectPtr<APawn> CombatTarget;
	TWeakObjectPtr<APawn> PendingStunGrabTarget;
	TWeakObjectPtr<ASymbioticMeteorBarrage> ActiveMeteorBarrage;
	double PendingStunGrabExpiresAt = 0.0;
	double NextActionAllowedAt = 0.0;
	double NextMeteorReadyAt = 0.0;
	double NextResonanceReadyAt = 0.0;

	float ActionElapsed = 0.f;
	float ControlRemaining = 0.f;
	int32 ResonancePulsesFired = 0;
	bool bKickImpactFired = false;
	bool bKickHeadingLocked = false;
	uint32 LastSeenActionSerial = 0;
	FTimerHandle MeteorWaveTimers[3];
	FTimerHandle DeathShatterTimer;
};
