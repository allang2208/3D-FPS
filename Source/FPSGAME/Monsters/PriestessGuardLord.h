#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Engine/NetSerialization.h"
#include "MonsterAIContract.h"
#include "MonsterCoreStats.h"
#include "PriestessGuardLord.generated.h"

class UAnimSequence;
class UMaterialInstanceDynamic;
class UMonsterCombatComponent;
class UStaticMeshComponent;
class UCapsuleComponent;
class USoundBase;
class USoundAttenuation;
struct FStreamableHandle;
struct FPriestessGuardAudio;

UENUM()
enum class EPriestessMotion : uint8
{
    Idle, Walk, Run, IdleToWalk, WalkToIdle, WalkToRun, RunToWalk,
    Thrust, Sweep, Chop, ChargeThrust, Whirlwind,
    Hit, HitToStun, StunIn, Stun, StunOut, StunToDown, Knockdown, GetUp, Dead, StepBack
};

// Shared sampling state for visual animation and the lightweight server hit volumes.
struct FPriestessPlayback
{
    EPriestessMotion Active = EPriestessMotion::Idle, From = EPriestessMotion::Idle, Gait = EPriestessMotion::Idle;
    uint16 Serial = 0;
    uint32 Revision = 0;
    float Time = 0.f, FromTime = 0.f, Rate = 1.f, FromRate = 1.f;
    float BlendTime = 0.f, BlendLength = 0.f, Alpha = 1.f;
    uint8 StepCm = 0, FromStepCm = 0;
    bool bSnapshot = false;
};

struct FPriestessShotPose
{
    FVector Point[5]{};
    double At = 0.;
};

USTRUCT()
struct FPriestessAction
{
    GENERATED_BODY()
    UPROPERTY() EPriestessMotion Motion = EPriestessMotion::Idle;
    // Only used in free locomotion. Never advances the attack serial.
    UPROPERTY() EPriestessMotion Gait = EPriestessMotion::Idle;
    UPROPERTY() double Started = 0.;
    UPROPERTY() uint16 Serial = 0;
    UPROPERTY() uint8 StepCm = 0;
    UPROPERTY() bool bReactionBridge = false;
    UPROPERTY() float Heading = 0.f;
    UPROPERTY() FVector_NetQuantize10 WakeOrigin = FVector::ZeroVector;
    UPROPERTY() float BlockedFrame = -1.f;
    bool NetSerialize(FArchive& Ar, UPackageMap* Map, bool& Success);
};

template<> struct TStructOpsTypeTraits<FPriestessAction> : TStructOpsTypeTraitsBase2<FPriestessAction>
{
    enum { WithNetSerializer = true };
};

/** 祭师守卫. Locomotion is evaluated locally, strikes and travel share the authoritative R9 clock. */
UCLASS()
class FPSGAME_API APriestessGuardLord : public ACharacter, public IMonsterAIContract
{
    GENERATED_BODY()
public:
    explicit APriestessGuardLord(const FObjectInitializer& Initializer);
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals);
    static const TCHAR* MeshPath();

    UPROPERTY(VisibleAnywhere) TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(EditAnywhere, Category="Guard") FText DisplayName = FText::FromString(TEXT("祭师守卫"));
    UPROPERTY(EditAnywhere, Category="Guard") EMonsterRank Rank = EMonsterRank::Lord;
    UPROPERTY(EditAnywhere, Category="Guard") int32 Level = 12;
    UPROPERTY(EditAnywhere, Category="Guard", Replicated) float MaxHealth = 9400.f;
    UPROPERTY(VisibleAnywhere, Category="Guard", Replicated) float Health = 9400.f;
    UPROPERTY(EditAnywhere, Category="Guard") int32 PhysicalDefense = 86;
    UPROPERTY(EditAnywhere, Category="Guard") int32 MagicDefense = 68;
    UPROPERTY(EditAnywhere, Category="Guard") int32 CriticalResistance = 32;
    UPROPERTY(EditAnywhere, Category="Guard") float PhysicalAttack = 156.f;
    UPROPERTY(EditAnywhere, Category="Guard") float SweepDamageMultiplier = 1.00f;
    UPROPERTY(EditAnywhere, Category="Guard") float ThrustDamageMultiplier = 1.15f;
    UPROPERTY(EditAnywhere, Category="Guard") float ChopDamageMultiplier = 1.45f;
    UPROPERTY(EditAnywhere, Category="Guard") float ChargeThrustDamageMultiplier = 1.65f;
    UPROPERTY(EditAnywhere, Category="Guard") float WhirlwindHitDamageMultiplier = 0.90f;
    UPROPERTY(EditAnywhere, Category="Guard") int64 ExperienceReward = 1060;
    UPROPERTY(EditAnywhere, Category="Guard") float AggroRange = 2400.f;
    UPROPERTY(EditAnywhere, Category="Guard") float LeashRange = 4200.f;
    UPROPERTY(EditAnywhere, Category="Guard", meta=(Units="s",ClampMin="0")) float WhirlwindCooldown = 20.f;
    UPROPERTY(EditAnywhere, Category="Guard", meta=(Units="s",ClampMin="0")) float ChargeCooldown = 10.f;
    UPROPERTY(EditAnywhere, Category="Guard", meta=(Units="s",ClampMin="0")) float ThrustCooldown = 3.2f;
    UPROPERTY(EditAnywhere, Category="Guard", meta=(Units="s",ClampMin="0")) float SweepCooldown = 2.4f;
    UPROPERTY(EditAnywhere, Category="Guard", meta=(Units="s",ClampMin="0")) float ChopCooldown = 3.f;

    virtual bool IsMonsterDead() const override { return Health <= 0.f || Action.Motion == EPriestessMotion::Dead; }
    virtual bool IsMonsterBusy() const override;
    virtual bool IsMonsterControlled() const override;
    virtual bool IsMonsterKnockedDown() const override;
    virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds) override;
    virtual void ExtendMonsterKnockdownControl(float Seconds) override;
    virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
    virtual void SetMonsterTarget(APawn* Target) override;
    virtual bool CanMonsterAttack(APawn* Target) const override;
    virtual bool TryStartMonsterAttack(APawn* Target) override;
    virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) override;
    virtual float GetMonsterAggroRange() const override { return AggroRange; }
    virtual float GetMonsterLeashRange() const override { return LeashRange; }
    virtual float GetMonsterStopRange() const override;
    virtual float GetMonsterStopHoldGrace() const override;
    virtual float GetMonsterVerticalTolerance() const override { return 115.f; }
    virtual FVector GetMonsterHome() const override { return Home; }
    virtual void OnMonsterReachedHome() override;
    virtual void InterruptMonsterAttack(float Seconds) override;
    virtual void FinishMonsterHitReaction() override;
    virtual void CancelMonsterAttack() override;
    virtual void FaceMonsterCombatTarget(APawn* Target, float DeltaSeconds) override;
    virtual bool HasMonsterCloseSight(APawn* Target) const override;
    virtual bool KeepPathOnMonsterAttackHandoff() const override { return false; }
    bool HasStraightApproach(APawn* Target, float StopDistance);
    float CurrentAttackPush() const { return AuthoredPush; }

    const FPriestessAction& CurrentAction() const { return Action; }
    const FPriestessPlayback& Playback() const { return MotionClock; }
    bool IsHelmetHit(const FHitResult& Hit) const;
    bool ResolveGunHit(FHitResult& Hit, double At) const;
    float ActionTime() const;
    UAnimSequence* Clip(EPriestessMotion Motion) const;

private:
    friend class UPriestessGuardAuditCommandlet;
    UPROPERTY(ReplicatedUsing=OnRep_Action) FPriestessAction Action;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(Transient) TObjectPtr<class UStaticMesh> DropMesh;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> DroppedHalberd;
    FVector DropPivot=FVector::ZeroVector, DropShift=FVector::ZeroVector;
    FQuat DropTilt=FQuat::Identity;
    void UpdateDeathProp();
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Wake;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Wind;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> HelmetQuery;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> CuirassQuery;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> LowerQuery;
    UFUNCTION() void OnRep_Action();

    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> GuardSounds;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> GuardAttenuation;
    TSharedPtr<FStreamableHandle> GuardAudioLoad;
    TSharedPtr<FPriestessGuardAudio> GuardAudio;
    static void GatherGuardSounds(TArray<FSoftObjectPath>& Out);
    void PrepareGuardAudio();
    void GuardAudioReady();
    void PresentGuardAudio();
    void EmitGuardContact(bool bSecondPass, const FVector& At, double ContactTime);
    void EmitGuardHurt();
    UFUNCTION(NetMulticast, Unreliable)
    void MulticastGuardSound(uint8 Cue, FVector_NetQuantize At, double ServerTime);
    uint8 SoundedPasses = 0;
    uint8 HurtVariant = 0;
    double NextGuardHurt = 0.;
    double NextGuardAlert = 0.;

    FVector Home = FVector::ZeroVector;
    TWeakObjectPtr<APawn> PursuitTarget;
    TWeakObjectPtr<APawn> StrikeTarget;
    TSet<TWeakObjectPtr<APawn>> HitVictims;
    TSet<TWeakObjectPtr<APawn>> WhirlwindDownVictims;
    FVector StrikeOrigin = FVector::ZeroVector;
    float PursuitAllowance = 0.f;
    float AuthoredPush = 0.f;
    EPriestessMotion LastRegular = EPriestessMotion::Idle;
    double ThrustReady = 0., SweepReady = 0., ChopReady = 0.;
    double SpinReady = 0., ChargeReady = 0., AttackReady = 0., ControlUntil = 0.;
    float LastFrame = 0.f;
    bool bStopped = false;
    double StepReady = 0.;
    bool bTravelRequested = false, bReturnTravel = false, bWalkingIn = false;
    float MovingTime = 0.f, StoppedTime = 0.f, RunningTime = 0.f, SlowingTime = 0.f;
    TWeakObjectPtr<APawn> ApproachTarget;
    FVector ApproachFrom = FVector::ZeroVector, ApproachTo = FVector::ZeroVector;
    double NextApproachProbe = 0.;
    bool bStraightApproach = false;
    void UpdateApproachSpeed();
    void UpdateTravelGait(float Dt);
    FPriestessPlayback MotionClock;
    FPriestessShotPose CurrentShape, InterruptedShape;
    FQuat Spine[9], InterruptedSpine[9];
    TArray<FPriestessShotPose> ShotHistory;
    void InitShotVolumes();
    void UpdatePlayback(float Dt);
    void UpdateShotVolumes();
    void StepAway(float Dt);

    double Clock() const;
    void Enter(EPriestessMotion Motion, float OffsetSeconds = 0.f);
    void UpdateWake();
    EPriestessMotion SelectStrike(APawn* Target, bool bCommit) const;
    FVector Lead(APawn* Target, EPriestessMotion Motion, float Frame) const;
    void AimAt(const FVector& Location, float Degrees);
    void AdvanceStrike(float Frame);
    void ApplyBlade(int32 Frame, const FVector& Feet, const TArray<APawn*>& Victims);
    void LandBlade(APawn* Victim, float Damage, const FVector& Direction, FHitResult& Hit, bool bSecondPass, double ContactTime);
    uint8 PlanAttackStep(EPriestessMotion Motion) const;
    void MoveStrike(float Distance, const TArray<APawn*>& Close);
    bool HasHardControl() const;
};
