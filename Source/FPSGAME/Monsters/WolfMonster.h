#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterCoreStats.h"
#include "MonsterArcPathing.h"
#include "WolfMonster.generated.h"

class UQuadrupedAnimationSet;
class UQuadrupedTemplateAnimInstance;
class UMonsterCombatComponent;
class USkeletalMesh;
class UZombieDogAppearanceComponent;
class UHillsWildlifeAudio;
class UWildlifeDistanceActivity;

UENUM(BlueprintType)
enum class EWolfState : uint8 { Idle, Howl, Chase, Returning, Bite, Pounce, Stagger, Recovery, Dying, Ragdoll, Flee };

USTRUCT()
struct FWildlifeWolfHitPresentation
{
    GENERATED_BODY()
    UPROPERTY() FName Action;
    UPROPERTY() double StartedAt=0.;
    UPROPERTY() float Duration=0.f;
    UPROPERTY() uint32 Revision=0;
};

/** Ground predator. The shared behavior tree chooses actions; this owns their execution. */
UCLASS(Blueprintable)
class FPSGAME_API AWolfMonster : public ACharacter, public IAPS_MoveToInterface
{
    GENERATED_BODY()
    friend class AHillsMultiplayerClosure;
public:
    AWolfMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    // APS arc shaping: the per-instance lane split spreads a pursuing pack off one line.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pathing") FMonsterArcPathingTuning ArcPathing;
    virtual void GetMoveToParameters_Implementation(float& ArcStrength, int32& NumMidPoints, EAPSArcMidpointMode& MidpointMode, float& LaneOffset) const override;
    virtual void FindCustomPath_Implementation(FVector const& StartLocation, FVector const& EndLocation, TArray<FVector>& OutPath, float ArcStrength, UWorld* World, bool& bUseCustomPath, bool& bFound) const override;
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void PostInitializeComponents() override;
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wolf") TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wolf|Appearance") TObjectPtr<UZombieDogAppearanceComponent> WoundAppearance;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Wolf|Animation") TObjectPtr<UQuadrupedAnimationSet> AnimationSet;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Identity") FText MonsterDisplayName = FText::FromString(TEXT("野狼"));
    UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category="Wolf|Stats") float MaxHealth = 220.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Stats") float PhysicalDefense = 12.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Stats") float MagicDefense = 8.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Stats") float CriticalResistance = 5.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Stats") int32 ExperienceReward = 180;
    // 配置等级/品阶对照原 blackWolf（L5 normal）；六维反解见 MonsterCoreStats。
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Stats") int32 Level = 5;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Stats") EMonsterRank Rank = EMonsterRank::Normal;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Movement", meta=(Units="cm/s")) float WalkSpeed = 100.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Movement", meta=(Units="cm/s")) float ChaseSpeed = 380.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|AI", meta=(Units="cm")) float AggroRadius = 1500.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|AI", meta=(Units="cm")) float LeashRadius = 2200.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|AI") bool bHowlOnEncounter = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|AI", meta=(Units="cm")) float PackAlertRadius = 1100.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|AI", meta=(Units="s")) float PackAlertTime = 1.2f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Bite") float BiteDamage = 22.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Bite", meta=(Units="cm")) float BiteTriggerRange = 195.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Bite", meta=(Units="cm")) float ContactRadius = 30.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Bite", meta=(Units="s")) float BiteWindup = .12f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Bite", meta=(Units="s")) float BiteCooldown = 1.25f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Bite", meta=(Units="s")) float BiteRecovery = .3f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce") float PounceDamage = 36.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="cm")) float PounceMinRange = 260.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="cm")) float PounceMaxRange = 600.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="s")) float PounceWindup = .3f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="s")) float PounceCooldown = 4.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="s")) float PounceRecovery = .6f;
    /** Source-animation seconds: translation happens during the existing jump. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="s")) float PounceTravelStart = .1f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="s")) float PounceTravelEnd = .5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Pounce", meta=(Units="cm")) float PounceArcHeight = 25.f;
    /** Opt-in hunting profile; enabled by the infected dog, reusable by other canine variants. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting") bool bUsePredictiveHunting = false;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="0", ClampMax="1.5")) float PounceLeadStrength = 1.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="0", Units="cm")) float PounceMaxLeadDistance = 260.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="0", Units="cm")) float PounceStandOff = 85.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="0", Units="cm")) float BiteContactSlack = 20.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="1", ClampMax="180", Units="deg")) float BiteContactAngle = 130.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="1", Units="cm")) float PounceContactReach = 190.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="1", ClampMax="180", Units="deg")) float PounceContactAngle = 130.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="0", Units="cm")) float HuntingHeightTolerance = 90.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Hunting", meta=(ClampMin="0", Units="deg/s")) float AttackTrackingYawRate = 540.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Death", meta=(Units="s")) float CorpseSeconds = 15.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Death", meta=(ClampMin="0", ClampMax="1")) float DeathAnimationFraction = .6f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Wolf|Death") bool bUseRagdoll = true;
    UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category="Wolf") float Health = 220.f;
    /** 复制给远端：客户端 OnRep 重放 EnterState 驱动同款动画/表现切换。 */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wolf", ReplicatedUsing=OnRep_State) EWolfState State = EWolfState::Idle;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wolf") float StateSeconds = 0.f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wolf") FVector Home;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wolf") int32 SuccessfulHits = 0;

    bool Dead() const { return State == EWolfState::Dying || State == EWolfState::Ragdoll; }
    bool IsBiteCooldownReady() const { return BiteCooldownLeft <= 0.f; }
    bool IsWildlifeWolf() const { return bWildlifeWolf; }
    void ResumeWildlifeStateClock();
    void RememberWildlifeThreat(const FVector& Source);
    UFUNCTION(NetMulticast, Unreliable) void MulticastWildlifeGunHit(FName Bone, FVector_NetQuantize Point,
        FVector_NetQuantizeNormal Direction, float Damage);
    virtual bool Busy() const;
    virtual bool CanAttack(APawn* Victim) const;
    /** Range is from the hunter center to the target capsule surface, independent of cooldown. */
    virtual bool CanBiteFrom(const APawn* Victim, const FVector& From, float Range) const;
    virtual bool StartAttack(APawn* Victim);
    void SetTarget(APawn* Victim) { Target = Victim; }
    void SetLocomotion(bool bMoving, bool bReturning);
    void ReachedHome();
    UFUNCTION(BlueprintCallable, Category="Wolf|Combat") void InterruptAttack(float Seconds = .45f);
    virtual void StartHitPresentation();
    virtual void SetHitPresentationTime(float Elapsed, float Remaining);
    void FinishHitReaction();
    /** Author only the gameplay copy's bone hit queries, retaining its existing body shapes. */
    UFUNCTION(BlueprintCallable, Category="Wolf|Authoring") static bool PrepareCombatPhysics(USkeletalMesh* InMesh);
 protected:
    virtual void OnAttackLanded(APawn* Victim) {}
    virtual bool HasAttackSupport() const;
    virtual void FaceAttackDirection(const FVector& Direction, float TurnSeconds = -1.f);
    virtual bool BuildHuntingPounce(APawn* Victim, FVector& Landing) const;
    virtual bool HuntingContact(const APawn* Victim, bool bPounce) const;
    virtual FVector PouncePathPoint(const FVector& Start, const FVector& End, float Alpha) const;
    /** Real flight duration; default retains the authored source-time duration. */
    virtual float PounceFlightDuration(const FVector& Start, const FVector& End) const;
    virtual void OnPounceFlightStarted() {}
    virtual void FinishPounceMovement();
    virtual bool ShouldPlaySoftDeathLeadIn() const { return false; }
    virtual bool UsesCustomSchemeCDeath() const { return false; }
    virtual bool ShouldBrakeSmoothlyToIdle() const { return false; }
    virtual void OnDeathPresentationStarted() {}
    virtual void AlignVisual();
    virtual void OnPrepareMeleeAttack(APawn* Victim, float Distance2D) {}
    virtual FName ResolveMeleeActionName() const { return TEXT("AttackBite"); }
    virtual void AdvanceMeleeLunge(float PreviousSeconds, float CurrentSeconds) {}
    virtual void AdvancePounceWindup(float PreviousSeconds, float CurrentSeconds) {}
    virtual void AdjustPounceAirSteering(const FVector& Origin, float Alpha, float DeltaSourceSeconds, FVector& InOutDirection, FVector& InOutEndPoint) {}
    virtual void AdvancePounceLandingSkid(float PreviousSeconds, float CurrentSeconds) {}
    virtual float ActiveMeleeContactAngle() const { return BiteContactAngle; }
    virtual bool IsMeleeContactTimeAllowed(float SourceSeconds) const { return true; }
    virtual bool ShouldResetComboContact(float PreviousSeconds, float CurrentSeconds) const { return false; }
    virtual bool ShouldAllowComboReAimTracking(float SourceSeconds) const { return false; }
    virtual float ActiveMeleeDamageScale() const { return 1.f; }
    APawn* ActiveAttackTarget() const { return Target.Get(); }
    FVector ActiveAttackDirection() const { return AttackDirection; }
    bool HuntingSightFrom(const APawn* Victim, const FVector& From) const;
    FVector PredictHuntingTarget(APawn* Victim, float Seconds, float MaxDistance) const;
    UQuadrupedTemplateAnimInstance* Animation() const;
    float ClipLength(FName Action) const;
    bool HasAlerted() const { return bHasAlerted; }
    void MarkAlerted() { bHasAlerted = true; }
    float ReactionSeconds = 0.f;
    FName ReactionAction;
 private:
    void EnterState(EWolfState NewState);
 protected:
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
 private:
    UPROPERTY(Replicated) double NetworkStateStarted=0.;
 UFUNCTION() void OnRep_State();
    bool CanSee(const AActor* Actor) const;
    FVector Mouth() const;
    void SampleAction(FName Action, float SourceSeconds);
    void AdvanceAttack(float PreviousSeconds);
    void AdvancePounce(float SourceSeconds);
    void TryContact(float SourceSeconds);
    void TrackHuntingWindup(float PreviousSeconds);
    void AlertPack();
    void Die(AController* Killer);
    void EnterRagdoll();

    TWeakObjectPtr<APawn> Target;
    FVector IncomingHitDirection = FVector::ZeroVector;
    FVector AttackDirection = FVector::ForwardVector;
    FVector PounceOrigin = FVector::ZeroVector;
    float PounceDistance = 0.f;
    float PounceHeightDelta = 0.f;
    float LastPounceSourceTime = 0.f;
    UPROPERTY(Replicated) float ActivePounceFlightSeconds = 0.f;
    float BiteCooldownLeft = 0.f;
    float PounceCooldownLeft = 0.f;
    float RecoverySeconds = 0.f;
    // One snapshot carries direction and event identity, including consecutive same-side hits.
    UPROPERTY(ReplicatedUsing=OnRep_WildlifeHitPresentation) FWildlifeWolfHitPresentation WildlifeHitPresentation;
    UFUNCTION() void OnRep_WildlifeHitPresentation();
    bool bAttackConsumed = false;
    bool bAttackAnimationStarted = false;
    bool bPounceMovement = false;
    bool bPounceBlocked = false;
    bool bHasAlerted = false;
    bool bPackAlertSent = false;
    UPROPERTY() TObjectPtr<UHillsWildlifeAudio> WildlifeAudio;
    UPROPERTY() TObjectPtr<UWildlifeDistanceActivity> DistanceActivity;
    bool bWildlifeWolf = false;
    double FleeUntil = -1.;
    double ReturnHitGraceUntil = -1.;
    double NextEscapeStep = 0.;
    FVector WildlifeThreat = FVector::ZeroVector;
    FVector EscapeStep = FVector::ZeroVector;
public:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Wolf|Death") TObjectPtr<class UMonsterCorpseRagdollComponent> CorpseRagdoll;
private:
    // Captured before releasing surface support; clients use the same decision.
    UPROPERTY(Replicated) float SoftDeathLeadSeconds = 0.f;
};
