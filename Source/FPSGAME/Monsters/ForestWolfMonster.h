#pragma once

#include "CoreMinimal.h"
#include "Animation/PoseSnapshot.h"
#include "MonsterRagdollPhysics.h"
#include "WolfMonster.h"
#include "ForestWolfMonster.generated.h"

class UAnimSequence;
class UQuadrupedAnimationSet;
class USkeletalMesh;

/**
 * Realistic Forest Wolf (Canine Quadruped Master Template - SKEL_CanineMaster).
 * Built on AWolfMonster replication, AI, pack arc-pathing, 3-gait Idle/Walk/Trot/Run locomotion,
 * moving & in-place turns, full melee variety (Bite / RunBite / Claw / Pounce), Howl, 3D-welded
 * Hit reactions & StunLoop, plus Scheme X rhythmic death lead-in -> native M14SoftBodyDeath
 * continuous tetrahedral XPBD corpse collapse (0.00 ms frozen corpse on settle).
 */
UCLASS(Blueprintable)
class FPSGAME_API AForestWolfMonster : public AWolfMonster
{
    GENERATED_BODY()
public:
    AForestWolfMonster(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    virtual void StartHitPresentation() override;
    virtual void SetHitPresentationTime(float Elapsed, float Remaining) override;

    /** Extra room between the forward body envelope and the victim's capsule. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForestWolf|Combat", meta=(ClampMin="20", Units="cm"))
    float MeleeCameraClearance = 66.f;

    /** Target overshoot distance behind victim for pass-through parabolic pounce (falls back cleanly if a wall is behind target). */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="ForestWolf|Pounce", meta=(ClampMin="60", Units="cm"))
    float PounceOvershootDistance = 125.f;

    /** Combat stopping distance, camera-safe stand-off, tactical backstep when crowded, and smooth target tracking. */
    float CombatStoppingRange() const;
    float MeleeMinStandOff(const APawn* Victim) const;
    bool MaintainCombatSpacing(const APawn* Victim, float DeltaSeconds);
    void FaceCombatTarget(const APawn* Victim, float DeltaSeconds, float TurnRateDeg = 420.f);

    /** Presentation target pawn for runtime head/jaw camera-aim during attacks (Host & Remote Clients). */
    const APawn* GetAimTargetForPresentation() const;

    /** UHumanoidRagdollBudget client interface (allows Scheme C V2 Chaos corpse simulation within global body cap). */
    int32 SimulatedBodyCount() const { return DeathSimulatedBodyCount; }
    bool CanReleaseCorpseBudget() const { return bDeathRagdollActive && DeathRagdollAge >= 1.15f; }
    void FreezeForBudget() { if (bDeathRagdollActive && !bDeathRagdollFrozen) FreezeDeathRagdollLocal(true); }

    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals);

    /** Bake 25 anatomical canine bodies & 24 strict single-sided hinges on SK_ForestWolf_PhysicsAsset (Editor only). */
    UFUNCTION(BlueprintCallable, Category="ForestWolf|Authoring")
    static bool PrepareForestWolfPhysics(USkeletalMesh* InMesh);

    /** Populate DA_ForestWolf_AnimSet with verified locomotion clips (Editor only). */
    UFUNCTION(BlueprintCallable, Category="ForestWolf|Authoring")
    static bool ConfigureForestWolfAnimSet(
        UQuadrupedAnimationSet* AnimSet,
        USkeletalMesh* ReferenceMesh,
        UAnimSequence* IdleSeq,
        UAnimSequence* WalkSeq,
        UAnimSequence* TrotSeq,
        UAnimSequence* RunSeq);

    /** Register all Batch 2 turning, howl, combat, hit, stun, and death clips with authored contact windows (Editor only). */
    UFUNCTION(BlueprintCallable, Category="ForestWolf|Authoring")
    static bool ConfigureForestWolfBatch2Actions(
        UQuadrupedAnimationSet* AnimSet,
        const TMap<FName, UAnimSequence*>& Clips);

protected:
    virtual void AlignVisual() override;
    virtual void OnPrepareMeleeAttack(APawn* Victim, float Distance2D) override;
    virtual FName ResolveMeleeActionName() const override;
    virtual void AdvanceMeleeLunge(float PreviousSeconds, float CurrentSeconds) override;
    virtual void AdvancePounceWindup(float PreviousSeconds, float CurrentSeconds) override;
    virtual void AdjustPounceAirSteering(const FVector& Origin, float Alpha, float DeltaSourceSeconds, FVector& InOutDirection, FVector& InOutEndPoint) override;
    virtual void AdvancePounceLandingSkid(float PreviousSeconds, float CurrentSeconds) override;
    virtual float ActiveMeleeContactAngle() const override;
    virtual bool IsMeleeContactTimeAllowed(float SourceSeconds) const override;
    virtual bool ShouldResetComboContact(float PreviousSeconds, float CurrentSeconds) const override;
    virtual bool ShouldAllowComboReAimTracking(float SourceSeconds) const override;
    virtual float ActiveMeleeDamageScale() const override;
    virtual void OnAttackLanded(APawn* Victim) override;
    virtual bool CanAttack(APawn* Victim) const override;
    virtual bool StartAttack(APawn* Victim) override;
    virtual bool BuildHuntingPounce(APawn* Victim, FVector& Landing) const override;
    virtual bool HuntingContact(const APawn* Victim, bool bPounce) const override;
    virtual FVector PouncePathPoint(const FVector& Start, const FVector& End, float Alpha) const override;
    virtual float PounceFlightDuration(const FVector& Start, const FVector& End) const override;
    virtual void OnPounceFlightStarted() override;
    virtual void FinishPounceMovement() override;
    virtual bool ShouldPlaySoftDeathLeadIn() const override;
    virtual bool UsesCustomSchemeCDeath() const override;
    virtual bool ShouldBrakeSmoothlyToIdle() const override { return true; }
    virtual void OnDeathPresentationStarted() override;

private:
    void EnsureAnimationSetLoaded();
    bool ShouldPlayStunLoop() const;
    void SetPouncePassThrough(bool bEnable);
    void ApplyPouncePassThroughCollision(bool bEnable);
    bool IsOverlappingOtherPawn() const;
    void TickPendingPounceCollisionRestore(float DeltaSeconds);
    UFUNCTION() void OnRep_ActiveMeleeVariant();
    UFUNCTION() void OnRep_PouncePassThrough();

    // ── Scheme C V2 Chaos Decaying SLERP Death Ragdoll (AshenHornbearer Standard) ──
    void StartDeathRagdollLocal();
    void TickDeathRagdollLocal(float DeltaSeconds);
    void FreezeDeathRagdollLocal(bool bFromPhysics);
    void ReleaseDeathRagdollBudget();

    /** Replicated combat target pawn so Host & Remote Clients smoothly aim the raised head/jaws at the target player's camera. */
    UPROPERTY(Replicated)
    TWeakObjectPtr<APawn> ReplicatedAimTarget;

    /** Replicated close-combat variant (0=ER_DoubleSnapBite, 1=ER_DashCarveBite, 2=AttackClaw, 3=AttackQuickBite). */
    UPROPERTY(ReplicatedUsing=OnRep_ActiveMeleeVariant)
    uint8 ActiveMeleeVariant = 0;

    /** Replicated ceiling-adaptive parabolic jump height (cm) chosen for the current pounce (76 / 54 / 32 cm). */
    UPROPERTY(Replicated)
    float ActivePounceArcHeight = 76.f;

    /** Initial horizontal direction captured at pounce takeoff (bounds mid-air fair homing to +/-16 deg). */
    FVector PounceLaunchDirection = FVector::ForwardVector;
    // Signed server-side lane offset. Zero denotes a front landing.
    float PounceLaneOffset = 0.f;

    /** Replicated pass-through state: while airborne in pounce, ignore ECC_Pawn (preserving all hard-surface walls/floors!). */
    UPROPERTY(ReplicatedUsing=OnRep_PouncePassThrough)
    bool bPouncePassThroughActive = false;

    ECollisionResponse SavedPouncePawnResponse = ECR_Block;
    bool bPendingRestorePouncePawnCollision = false;
    float PounceRestoreWaitSeconds = 0.f;

    /** Replicated 1-byte killing hit zone & impulse direction for Host/Client synchronized Scheme C ragdoll. */
    UPROPERTY(Replicated)
    uint8 ReplicatedDeathHitZone = 0;

    UPROPERTY(Replicated)
    FVector_NetQuantizeNormal ReplicatedDeathImpulseDir = FVector::RightVector;

    uint8 MeleeCycleCounter = 0;

    bool bDeathPresentationStarted = false;
    bool bDeathRagdollActive = false;
    bool bDeathRagdollFrozen = false;
    bool bDeathRagdollFallback = false;
    bool bDeathBudgetOwned = false;
    bool bHavePrevDeathPelvis = false;
    int32 DeathSimulatedBodyCount = 0;
    float DeathPresentationElapsed = 0.f;
    float DeathRagdollAge = 0.f;
    float DeathRagdollProbeAccum = 0.f;
    float DeathRagdollStableAge = 0.f;
    FTransform PrevDeathPelvisWorld = FTransform::Identity;
    FVector RecordedDeathPelvisVel = FVector::ZeroVector;
    FVector RecordedDeathPelvisAngVel = FVector::ZeroVector;
    FMonsterRagdollHandoff DeathRagdollHandoff;
    FMonsterMuscleDecayState DeathMuscleDecay;
    UPROPERTY(Transient)
    FPoseSnapshot FrozenDeathPose;
};
