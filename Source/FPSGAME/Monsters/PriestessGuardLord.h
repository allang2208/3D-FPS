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

UENUM()
enum class EPriestessMotion : uint8
{
    Idle, Walk, Run, IdleToWalk, WalkToIdle, WalkToRun, RunToWalk,
    Thrust, Sweep, Chop, ChargeThrust, Whirlwind,
    Hit, HitToStun, StunIn, Stun, StunOut, StunToDown, Knockdown, GetUp, Dead
};

USTRUCT()
struct FPriestessAction
{
    GENERATED_BODY()
    UPROPERTY() EPriestessMotion Motion = EPriestessMotion::Idle;
    UPROPERTY() double Started = 0.;
    UPROPERTY() uint16 Serial = 0;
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
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorController, AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals);
    static const TCHAR* MeshPath();

    UPROPERTY(VisibleAnywhere) TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(EditAnywhere, Category="Guard") FText DisplayName = FText::FromString(TEXT("祭师守卫"));
    UPROPERTY(EditAnywhere, Category="Guard") EMonsterRank Rank = EMonsterRank::Lord;
    UPROPERTY(EditAnywhere, Category="Guard") int32 Level = 9;
    UPROPERTY(EditAnywhere, Category="Guard", Replicated) float MaxHealth = 2800.f;
    UPROPERTY(VisibleAnywhere, Category="Guard", Replicated) float Health = 2800.f;
    UPROPERTY(EditAnywhere, Category="Guard") int32 PhysicalDefense = 68;
    UPROPERTY(EditAnywhere, Category="Guard") int32 MagicDefense = 52;
    UPROPERTY(EditAnywhere, Category="Guard") int32 CriticalResistance = 28;
    UPROPERTY(EditAnywhere, Category="Guard") float PhysicalAttack = 38.f;
    UPROPERTY(EditAnywhere, Category="Guard") int64 ExperienceReward = 680;
    UPROPERTY(EditAnywhere, Category="Guard") float AggroRange = 2400.f;
    UPROPERTY(EditAnywhere, Category="Guard") float LeashRange = 4200.f;
    UPROPERTY(EditAnywhere, Category="Guard", meta=(Units="s",ClampMin="0")) float WhirlwindCooldown = 20.f;
    UPROPERTY(EditAnywhere, Category="Guard", meta=(Units="s",ClampMin="0")) float ChargeCooldown = 10.f;

    virtual bool IsMonsterDead() const override { return Health <= 0.f || Action.Motion == EPriestessMotion::Dead; }
    virtual bool IsMonsterBusy() const override;
    virtual bool IsMonsterControlled() const override;
    virtual bool IsMonsterKnockedDown() const override;
    virtual bool TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds) override;
    virtual void ExtendMonsterKnockdownControl(float Seconds) override;
    virtual bool GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const override;
    virtual void SetMonsterTarget(APawn* Target) override { PursuitTarget = Target; }
    virtual bool CanMonsterAttack(APawn* Target) const override;
    virtual bool TryStartMonsterAttack(APawn* Target) override;
    virtual void SetMonsterLocomotion(bool bMoving, bool bReturning) override;
    virtual float GetMonsterAggroRange() const override { return AggroRange; }
    virtual float GetMonsterLeashRange() const override { return LeashRange; }
    virtual float GetMonsterStopRange() const override { return 124.f; }
    virtual float GetMonsterVerticalTolerance() const override { return 115.f; }
    virtual FVector GetMonsterHome() const override { return Home; }
    virtual void OnMonsterReachedHome() override;
    virtual void InterruptMonsterAttack(float Seconds) override;
    virtual void FinishMonsterHitReaction() override;
    virtual void CancelMonsterAttack() override;
    virtual void FaceMonsterCombatTarget(APawn* Target, float DeltaSeconds) override;
    virtual bool HasMonsterCloseSight(APawn* Target) const override;
    virtual bool KeepPathOnMonsterAttackHandoff() const override { return false; }

    const FPriestessAction& CurrentAction() const { return Action; }
    float ActionTime() const;
    UAnimSequence* Clip(EPriestessMotion Motion) const;

private:
    friend class UPriestessGuardAuditCommandlet;
    UPROPERTY(ReplicatedUsing=OnRep_Action) FPriestessAction Action;
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Wake;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Wind;
    UFUNCTION() void OnRep_Action();

    FVector Home = FVector::ZeroVector;
    TWeakObjectPtr<APawn> PursuitTarget;
    TWeakObjectPtr<APawn> StrikeTarget;
    TSet<TWeakObjectPtr<APawn>> HitVictims;
    EPriestessMotion LastRegular = EPriestessMotion::Idle;
    double SpinReady = 0., ChargeReady = 0., AttackReady = 0., ControlUntil = 0.;
    float LastFrame = 0.f;
    bool bStopped = false;

    double Clock() const;
    void Enter(EPriestessMotion Motion, float OffsetSeconds = 0.f);
    void UpdateWake();
    EPriestessMotion SelectStrike(APawn* Target) const;
    FVector Lead(APawn* Target, EPriestessMotion Motion, float Frame) const;
    void AimAt(const FVector& Location, float Degrees);
    void AdvanceStrike(float Frame);
    void ApplyBlade(int32 Frame, const FVector& Feet, const TArray<APawn*>& Victims);
    void MoveStrike(float Distance, const TArray<APawn*>& Close);
    bool HasHardControl() const;
};
