#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "SymbioticHeartGrabComponent.generated.h"

class ACharacter;
class APawn;
class APlayerController;
class UAudioComponent;
class USkeletalMeshComponent;
class USymbioticHeartAnimInstance;

UENUM(BlueprintType)
enum class ESymbioticHeartGrabPhase : uint8
{
	None      = 0,
	Telegraph = 1, // 0.00..0.72 s: deep crouch + wide-open claw tell + continuous target lock-on
	Charging  = 2, // 0.72..1.38 s: relentless homing charge + outstretched arms (late tracking cutoff!)
	Snatching = 3, // 0.22 s active unblockable capture window (< 0.40 s player dodge i-frames!)
	Holding   = 4, // 0.00..2.52 s: clamped between both zombie hands, slowly lifted Z=142->236 cm, 5x Magic+SAN ticks
	Throwing  = 5, // 2.52..3.20 s: explosive forward throw + forced knockdown + follow-through recovery
	Whiffing  = 6, // 1.00 s: missed/dodged punish recovery window with exposed heart!
};

/**
 * Victim-owned replicated restraint component during Boss 「共生心脏」 Grab Hold:
 * - Suspends player cleanly at the Boss skeletal socket `grab_anchor` via swept motion (zero wall/ceiling clip).
 * - Locks move/dodge/action inputs while held; unconditionally restores Walking & inputs on throw/death/cancel/EndPlay.
 */
UCLASS(Transient)
class FPSGAME_API USymbioticHeartGrabVictimComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	USymbioticHeartGrabVictimComponent();

	static USymbioticHeartGrabVictimComponent* GetOrAdd(ACharacter* Victim);
	static bool IsGrabbed(const AActor* Victim);

	bool BeginHold(ACharacter* InCaptor);
	void ReleaseHold(ACharacter* InCaptor, bool bLaunchForThrow, const FVector& LaunchVelocity, const FVector& ThrowDir2D);
	bool IsHeld() const { return bHeld && Captor.IsValid(); }
	bool IsHeldBy(const AActor* Candidate) const;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	UFUNCTION()
	void OnRep_HeldState();

	void ApplyRestraint();
	void ClearRestraint();
	FVector ComputeSmoothHoldLocationWorld() const;
	FVector ComputeSteadyHeartAimWorld() const;

	UPROPERTY(ReplicatedUsing = OnRep_HeldState)
	TWeakObjectPtr<ACharacter> Captor;

	UPROPERTY(ReplicatedUsing = OnRep_HeldState)
	bool bHeld = false;

	bool bAppliedLocalRestraint = false;
	bool bOverrodePawnCollision = false;
	ECollisionResponse SavedPawnCollisionResponse = ECR_Block;
	float HoldElapsed = 0.f;
	TWeakObjectPtr<APlayerController> LockedPC;
	TWeakObjectPtr<ACharacter> IgnoredCaptor;
};

/**
 * Elden Ring-Style Unblockable / Unparriable Grab Attack Component for Boss 「共生心脏 (SymbioticHeart)」:
 * - Unmistakable wide-open claw crouch telegraph (0.72 s) with live target lock-on.
 * - Relentless homing rush (640 cm/s) continuously steering toward target, with Elden Ring late-tracking cutoff
 *   right before the snatch snap so timed dodge rolls cleanly evade.
 * - Unblockable & unparriable (`ParryImmune` tag + direct forward capture cone bypassing shields/guards).
 * - ONLY negatable via Dodge i-frames (`IsDodging()` / `IsInvulnerable()`) or spacing; active snatch window (0.22 s)
 *   is strictly shorter than player dodge duration (0.40 s), rewarding timed dodges with a 1.00 s `GrabWhiff` punish window.
 * - On catch: slowly hoists victim up to Z~236 cm on `grab_anchor` over 2.00 s while dealing 5 continuous unblockable
 *   Magic Damage ticks (mdef-mitigated) + SAN drain (-35 total), then hurls victim forward into forced knockdown (`UPlayerKnockdownComponent`).
 */
UCLASS(ClassGroup = (Combat), meta = (BlueprintSpawnableComponent))
class FPSGAME_API USymbioticHeartGrabComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	USymbioticHeartGrabComponent();

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Authority: checks whether Target meets all valid Grab conditions (range, LOS, alive, not already held, optional cooldown). */
	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Grab")
	bool CanGrabTarget(const APawn* Target, float MaxRangeCm = 680.f, bool bIgnoreCooldown = false) const;

	/** Authority: starts the full Elden Ring Grab Attack sequence against Target.
	 *  @param bIgnoreCooldownForCombo  When true (e.g. target stunned by Crystal Meteor), bypasses regular cooldown!
	 *  @param bBoostedStunCombo        Boosts charge distance/speed up to 920 cm so stunned mid-range victims get snatched! */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Grab")
	bool TryStartGrab(APawn* Target, bool bIgnoreCooldownForCombo = false, bool bBoostedStunCombo = false);

	/** Authority: immediately interrupts an active grab (on Boss death / toughness break / stun) & safely frees victim. */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Grab")
	void CancelGrab(bool bResetAnimToLocomotion = false);

	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Grab")
	bool IsGrabActive() const { return Phase != ESymbioticHeartGrabPhase::None; }

	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Grab")
	bool IsOnCooldown() const;

	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Grab")
	ESymbioticHeartGrabPhase GetPhase() const { return Phase; }

	/** Tunable Elden Ring Grab Contract Parameters (+30% high-speed predatory approach!) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Timing")
	float TelegraphSeconds = 0.62f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Timing")
	float ChargeMaxSeconds = 0.70f;

	/** Strictly shorter than player's 0.40 s DodgeDuration for fair Elden Ring i-frame evasion! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Timing")
	float ActiveSnatchWindowSeconds = 0.22f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Timing")
	float WhiffDurationSeconds = 1.00f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Timing")
	float ThrowReleaseTimeSeconds = 2.52f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Timing")
	float HoldThrowTotalSeconds = 3.20f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Timing")
	float CooldownSeconds = 20.0f;

	/** +30% faster predatory approach speed (640 -> 835 cm/s)! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Homing")
	float ChargeSpeedCms = 835.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Homing")
	float TelegraphTurnRateDegPerSec = 380.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Homing")
	float ChargeTurnRateDegPerSec = 290.f;

	/** Elden Ring late tracking cutoff scaled cleanly for 835 cm/s rush (~0.38 s before impact -> fair dodge!). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Homing")
	float LateTrackingCutoffDistCm = 315.f;

	/** Proximity trigger entering the 0.22 s snatch clasp early once rush reaches the target. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Hitbox")
	float SnatchTriggerProximityCm = 215.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Hitbox")
	float SnatchForwardOffsetCm = 120.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Hitbox")
	float SnatchRadiusCm = 105.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Hitbox")
	float SnatchMinForwardDot = 0.35f;

	/** Continuous unblockable Magic Damage & SAN drain applied 5 times during the 2.00 s slow skyward lift. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Damage")
	float MagicDamagePerDrainTick = 28.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Damage")
	float SanityDrainPerTick = 7.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Damage")
	float ThrowImpactMagicDamage = 34.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Throw")
	float ThrowForwardSpeedCms = 880.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "SymbioticHeart|Grab|Throw")
	float ThrowUpSpeedCms = 280.f;

private:
	UFUNCTION()
	void OnRep_Phase();

	void SetPhaseAuthority(ESymbioticHeartGrabPhase NewPhase);
	void SyncOwnerAnimForPhase(ESymbioticHeartGrabPhase InPhase);
	void SteerTowardTarget(float DeltaTime, float TurnRateDegPerSec);
	bool TryCaptureTargetInSnatchCone();
	void ApplyUnblockableMagicAndSanity(ACharacter* Victim, float RawMagicDamage, float SanityDrain);
	void ExecuteForwardThrow();
	void FinishAndCleanup(bool bResetAnimToLocomotion);
	void PlayGrabStartAudioLocal();
	void StopGrabAudioLocal();
	USymbioticHeartAnimInstance* ResolveAnimInstance() const;

	UPROPERTY(ReplicatedUsing = OnRep_Phase)
	ESymbioticHeartGrabPhase Phase = ESymbioticHeartGrabPhase::None;

	TWeakObjectPtr<UAudioComponent> ActiveGrabAudio;

	TWeakObjectPtr<APawn> LockedTarget;
	TWeakObjectPtr<ACharacter> CapturedVictim;
	TSet<TWeakObjectPtr<AActor>> EvadedByDodgeThisAttempt;
	FVector LockedChargeDir = FVector::ForwardVector;
	bool bHeadingLockedForSnatch = false;
	bool bChargeBlockedByObstacle = false;
	bool bDodgedWarningLogged = false;
	bool bThrowReleased = false;
	bool bAppliedParryImmuneTag = false;
	float PhaseElapsed = 0.f;
	float ChargeTotalElapsed = 0.f;
	float ChargeBlockedSeconds = 0.f;
	float ActiveChargeSpeedCms = 640.f;
	float ActiveChargeMaxSeconds = 0.78f;
	int32 NextDrainTickIndex = 0;
	double CooldownEndsAt = 0.0;
};
