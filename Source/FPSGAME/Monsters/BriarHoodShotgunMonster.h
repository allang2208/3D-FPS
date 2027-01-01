#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "FatZombieAnimInstance.h"
#include "MonsterAIContract.h"
#include "MonsterContextSteering.h"
#include "MonsterCoreStats.h"
#include "BriarHoodShotgunMonster.generated.h"

class AMonsterAIController;
class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class UFPSWeaponFXComponent;
class USoundBase;
class USoundAttenuation;
class UAudioComponent;
class UAnimSequence;
struct FStreamableHandle;

UENUM()
enum class EBriarShotgunAction : uint8
{
    Idle,
    Walk,
    Run,
    StrafeLeft,
    StrafeRight,
    Backpedal,
    Hit,
    Stun,
    Knockdown,
    GetUp,
    Death,
    AimSingle,
    AimDouble,
    FireSingle,
    FireDouble,
    ReloadEmpty,
    MeleeBash
};

UENUM()
enum class EBriarShotgunTactic : uint8
{
    Open,
    PressChase,
    FlankMove,
    SeekCover,
    Sheltered,
    MoveToPeek,
    Peeking
};

USTRUCT()
struct FBriarShotgunActionCue
{
    GENERATED_BODY()
    UPROPERTY() EBriarShotgunAction Action = EBriarShotgunAction::Idle;
    UPROPERTY() uint16 Serial = 0;
    UPROPERTY() double Start = 0.;
    UPROPERTY() uint16 SampleMs = 0;
    UPROPERTY() uint8 AmmoInTube = 2;
    UPROPERTY() bool bAlreadyDown = false;

    // Parallel upper-body break-action reload channel (runs simultaneously with Idle/Walk/Run locomotion).
    UPROPERTY() bool bReloading = false;
    UPROPERTY() uint16 ReloadSerial = 0;
    UPROPERTY() double ReloadStart = 0.;

    // True while actively engaged with a combat target (mirrors UnknownHumanoid::bCombatFacing:
    // keeps actor facing target, upper body aimed/reloading, and lower-body orientation-warped for lateral strafing).
    UPROPERTY() bool bCombatFacing = false;
};

/** Split upper/lower-body AnimInstance for BriarHoodShotgun:
 *  - Lower body (pelvis + legs) plays original garden-shears Walk/Run with smooth pelvis orientation warping
 *    (±58 deg) so lateral left/right strafing and diagonal advances stride cleanly along travel velocity.
 *  - Upper body (spine_01..spine_03) counter-distributes pelvis yaw and overlays AimIdle or ReloadEmpty
 *    with rigid 0.0000 mm spine_03->WPN_root lock so torso, head, and 725 shotgun stay aimed straight at target. */
UCLASS(Transient)
class FPSGAME_API UBriarShotgunAnimInstance : public UFatZombieAnimInstance
{
    GENERATED_BODY()
public:
    void SetUpperOverlay(UAnimSequence* Clip, float TimeSeconds, float Alpha, float PelvisWarpDegrees = 0.f);

    UPROPERTY(Transient) TObjectPtr<UAnimSequence> UpperOverlayClip;
    float UpperOverlayTime = 0.f;
    float UpperOverlayAlpha = 0.f;
    float PelvisWarpDeg = 0.f;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};

UCLASS(Blueprintable, Placeable)
class FPSGAME_API ABriarHoodShotgunMonster : public ACharacter, public IMonsterAIContract
{
    GENERATED_BODY()
public:
    ABriarHoodShotgunMonster(const FObjectInitializer& Init = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);

    UFUNCTION(BlueprintCallable, Category = "BriarHoodShotgun|Authoring")
    static bool PrepareBriarShotgunPhysics(USkeletalMesh* MeshAsset);

    // Core stats (Lord tier variant matching original BriarHood; 12-pellet 725 proximity buckshot math)
    UPROPERTY(EditAnywhere, Category = "Combat") int32 Level = 10;
    UPROPERTY(EditAnywhere, Category = "Combat") EMonsterRank Rank = EMonsterRank::Lord;
    UPROPERTY(EditAnywhere, Category = "Combat") float AttackDamage = 122.f;
    UPROPERTY(EditAnywhere, Category = "Combat") float SinglePelletDamageMultiplier = 0.16f;
    UPROPERTY(EditAnywhere, Category = "Combat") float SingleMaxBurstMultiplier = 2.50f;
    UPROPERTY(EditAnywhere, Category = "Combat") float DoublePelletDamageMultiplier = 0.125f;
    UPROPERTY(EditAnywhere, Category = "Combat") float DoubleMaxBurstMultiplier = 3.80f;
    UPROPERTY(EditAnywhere, Category = "Combat") float BashDamageMultiplier = 1.05f;
    UPROPERTY(EditAnywhere, Category = "Combat", meta = (ClampMin = "100.0", Units = "cm")) float BashKnockbackDistanceCm = 600.f;
    UPROPERTY(EditAnywhere, Category = "Combat") int32 SinglePelletCount = 12;
    UPROPERTY(EditAnywhere, Category = "Combat") int32 DoublePelletCount = 24;
    UPROPERTY(EditAnywhere, Category = "Combat") float SingleSpreadHalfAngleDeg = 4.2f;
    UPROPERTY(EditAnywhere, Category = "Combat") float DoubleSpreadHalfAngleDeg = 5.2f;
    UPROPERTY(EditAnywhere, Category = "Combat") int32 ExperienceReward = 520;
    UPROPERTY(EditAnywhere, Replicated, Category = "Combat") float MaxHealth = 4500.f;
    UPROPERTY(VisibleAnywhere, Replicated, Category = "Combat") float Health = 4500.f;

    UPROPERTY(VisibleAnywhere, Category = "Combat") TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(VisibleAnywhere, Category = "Combat") TObjectPtr<UMonsterCorpseRagdollComponent> Corpse;
    UPROPERTY(VisibleAnywhere, Category = "Combat") TObjectPtr<UFPSWeaponFXComponent> WeaponFX;

    // Dedicated close-quarters shotgun combat navigation called by BT_Monster Pursue task
    // (aggressive close-in pursuit, fleeing-target intercept, high-frequency natural-run flanking, close reload cover).
    void NavigateCombat(AMonsterAIController& AI, APawn* VisibleTarget, const FVector& LastKnown, float Dt);

    virtual bool IsMonsterDead() const override { return Health <= 0.f || Cue.Action == EBriarShotgunAction::Death; }
    virtual bool IsMonsterControlled() const override;
    virtual bool IsMonsterBusy() const override;
    virtual bool IsMonsterKnockedDown() const override;
    virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& VelocityImpulse, float DownSeconds) override;
    virtual void ExtendMonsterKnockdownControl(float Seconds) override;
    virtual bool GetMonsterVitals(float& Current, float& Maximum, FText& Name) const override;
    virtual void SetMonsterTarget(APawn* Pawn) override;
    virtual bool CanMonsterAttack(APawn* Pawn) const override;
    virtual bool TryStartMonsterAttack(APawn* Pawn) override;
    virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) override;
    virtual float GetMonsterAggroRange() const override { return 2400.f; }
    virtual float GetMonsterLeashRange() const override { return 3800.f; }
    virtual float GetMonsterStopRange() const override;
    virtual float GetMonsterVerticalTolerance() const override { return 360.f; }
    virtual bool HasMonsterCloseSight(APawn* Pawn) const override { return ClearSight(Pawn); }
    virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
    virtual FVector GetMonsterHome() const override { return Home; }
    virtual void OnMonsterReachedHome() override;
    virtual void InterruptMonsterAttack(float Seconds) override;
    virtual void FinishMonsterHitReaction() override;
    virtual void CancelMonsterAttack() override;
    virtual void FaceMonsterCombatTarget(APawn* Pawn, float Dt) override;
    virtual bool KeepPathOnMonsterAttackHandoff() const override { return false; }

private:
    UPROPERTY(ReplicatedUsing = OnRep_Cue) FBriarShotgunActionCue Cue;
    UFUNCTION() void OnRep_Cue();

    // Cosmetic muzzle flash, pellet tracer fan, and 3D 725 report (zero gameplay authority).
    UFUNCTION(NetMulticast, Unreliable)
    void MulticastShotBurst(uint16 Serial, FVector_NetQuantize MuzzlePos, FVector_NetQuantizeNormal AimDir, bool bDoubleBarrel, uint16 SpreadSeed);

    // Confirmed stock-bash melee contact sound.
    UFUNCTION(NetMulticast, Unreliable)
    void MulticastBashContact(uint16 Serial, FVector_NetQuantize ContactPoint);

    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(Transient) TMap<FName, TObjectPtr<USoundBase>> Waves;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Attenuation;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ActionVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ReloadVoice;
    TSharedPtr<FStreamableHandle> Loading;

    FVector Home = FVector::ZeroVector;
    TWeakObjectPtr<APawn> Target;
    TWeakObjectPtr<APawn> StrikeTarget;
    FVector LockedAimDir = FVector::ForwardVector;
    FMonsterSteerMemory Steering;

    // Close-quarters pursuit, aggressive flank & cover state (server-authoritative only).
    EBriarShotgunTactic TacticMode = EBriarShotgunTactic::Open;
    FVector CoverPoint = FVector::ZeroVector;
    FVector PeekPoint = FVector::ZeroVector;
    FVector FlankPoint = FVector::ZeroVector;
    FVector PlannedTargetLoc = FVector::ZeroVector;
    FVector FailedCoverPoint = FVector::ZeroVector;
    double AvoidCoverUntil = 0.;
    double NextCoverSearchAt = 0.;
    double NextFlankSearchAt = 0.;
    double TacticHoldUntil = 0.;
    double FlankStartedAt = 0.;
    double FlankCommitUntil = 0.;
    double LastIncomingHitAt = -100.;
    double LastTargetSeenAt = -100.;
    double CoverTransitStartedAt = 0.;
    double LastMotionSampleAt = -100.;
    float LastTargetDist2D = 0.f;
    float SmoothedDistGrowth = 0.f;
    float ClosingStallTime = 0.f;
    float BestChaseDist2D = 99999.f;
    float StrafeSign = 1.f;
    bool bHasCoverPair = false;
    bool bTargetFleeing = false;
    bool bWantsPostShotFlank = false;

    double NextActionAt = 0.;
    double NextDoubleAt = 0.;
    double NextBashAt = 0.;
    double ReleaseAt = 0.;
    float PreviousTime = 0.f;
    float PreviousReloadTime = 0.f;
    float AudioTime = -.001f;
    float StrideTime = 0.f;
    float PresentedAge = 0.f;
    float PresentedOverlayAlpha = 0.f;
    float PresentedOverlayTime = 0.f;
    float PresentedPelvisWarpDeg = 0.f;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PresentedOverlayClip;
    double ReceivedSampleAt = -1.;
    uint32 SampleToken = 0;

    uint8 AmmoInTube = 2;
    bool bLoaded = false;
    bool bPresented = false;
    bool bActionTriggered = false;
    bool bReloadRefilled = false;
    bool bPresentedReloading = false;
    uint16 PresentedSerial = 0;
    uint16 PresentedReloadSerial = 0;
    EBriarShotgunAction PresentedAction = EBriarShotgunAction::Idle;

    double Clock() const;
    bool Attacking() const;
    bool IsReloadingOverlay() const { return Cue.bReloading; }
    bool IsLocomotionAction(EBriarShotgunAction Action) const;
    int32 ClipIndexFor(EBriarShotgunAction Action) const;
    void Enter(EBriarShotgunAction Action, bool bFromGround = false);
    void SetCombatFacingState(bool bEngaged);
    void StartReloadOverlay();
    void CancelReloadOverlay();
    void StepReload(float From, float To);
    void AssetsReady();
    void Present(float Seconds);
    void StepAudio(float From, float To);
    void Sound(FName Id, FVector Point, float Gain, float Pitch = 1.f, bool bFollow = false);
    void UpdatePresentation(float Dt, float Age);
    void StepAction(float From, float To, float Dt);
    bool ClearSight(const AActor* Victim) const;
    bool ClearSightFrom(const FVector& FeetOrigin, const AActor* Victim) const;
    bool SelectAction(APawn* Victim, EBriarShotgunAction& OutAction) const;
    FVector ComputeMuzzleLocation() const;
    FVector ComputeLowerMuzzleLocation(const FVector& UpperMuzzle, const FVector& AimDir) const;
    FVector ComputeAimDirection(const AActor* Victim, const FVector& MuzzlePos, bool bUseLead) const;
    FVector ComputePelletDirection(const FVector& AimDir, int32 PelletIndex, bool bDoubleBarrel, float PatternTwistRad, FRandomStream& Stream) const;
    float PelletProximityMultiplier(float DistanceCm) const;
    void ExecuteShotgunBurst(bool bDoubleBarrel);
    void ExecuteMeleeBash();
    void ResetTactics(bool bMarkFailedCover = false);
    void UpdateTargetMotionMetrics(APawn* Victim, float Dist2D, float Dt);
    bool FindTacticalCover(AMonsterAIController& AI, APawn* Victim, bool bUrgentCover);
    bool FindAggressiveFlankPoint(AMonsterAIController& AI, APawn* Victim, bool bTooClose);
    FVector ComputeInterceptDestination(AMonsterAIController& AI, APawn* Victim, const FVector& Feet, const FVector& TargetFeet, float Dist2D) const;
};
