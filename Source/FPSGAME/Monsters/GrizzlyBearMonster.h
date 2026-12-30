#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "GrizzlyTuning.h"
#include "MonsterCoreStats.h"
#include "GrizzlyBearMonster.generated.h"

class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class UQuadrupedAnimationSet;
class UQuadrupedTemplateAnimInstance;
class UNiagaraSystem;
class UInstancedStaticMeshComponent;
class USoundBase;
class USoundAttenuation;

USTRUCT()
struct FGrizzlyActionClock
{
    GENERATED_BODY()
    UPROPERTY() FName Action;
    UPROPERTY() double Start = 0.;
    UPROPERTY() float Rate = 1.f;
    // Replicated with the start time so clients stretch only the airborne keys.
    UPROPERTY() float AirScale = 1.f;
    UPROPERTY() float PausedAt = -1.f;
    UPROPERTY() uint32 Serial = 0;
};

// Native BT_Monster pawn. The quadruped graph only samples poses.
UCLASS(Blueprintable)
class FPSGAME_API AGrizzlyBearMonster : public ACharacter, public IMonsterAIContract
{
    GENERATED_BODY()
public:
    AGrizzlyBearMonster(const FObjectInitializer& Initializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float Dt) override;
    virtual void PossessedBy(AController* NewController) override;
    virtual float TakeDamage(float Damage,const FDamageEvent& Event,AController* Source,AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual FVector GetPawnViewLocation() const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bVisuals=true);

    UFUNCTION(BlueprintCallable,Category="Grizzly|Authoring")
    static bool PrepareGrizzlyPhysics(USkeletalMesh* InMesh);

    /** Transient contact/locomotion probe for the grizzly, no map writes. */
    UFUNCTION(BlueprintCallable,Category="Grizzly|Authoring")
    static bool InspectGrizzlyAttacks();

    virtual bool IsMonsterDead() const override;
    virtual bool IsMonsterControlled() const override;
    virtual bool IsMonsterBusy() const override;
    virtual bool IsMonsterKnockedDown() const override;
    virtual bool TryStartMonsterKnockdown(APawn* Attacker,const FVector& VelocityCM,float Seconds) override;
    virtual void ExtendMonsterKnockdownControl(float Seconds) override;
    virtual bool GetMonsterVitals(float& HP,float& Maximum,FText& Name) const override;
    virtual void SetMonsterTarget(APawn* Target) override;
    virtual bool CanMonsterAttack(APawn* Target) const override;
    virtual bool TryStartMonsterAttack(APawn* Target) override;
    virtual void SetMonsterLocomotion(bool Moving,bool Returning) override;
    virtual float GetMonsterAggroRange() const override { return AggroRange; }
    virtual float GetMonsterLeashRange() const override { return LeashRange; }
    virtual float GetMonsterStopRange() const override;
    virtual FVector GetMonsterHome() const override { return Home; }
    virtual void OnMonsterReachedHome() override;
    virtual void InterruptMonsterAttack(float Seconds) override;
    virtual void FinishMonsterHitReaction() override;
    virtual void CancelMonsterAttack() override;
    virtual void FaceMonsterCombatTarget(APawn* Target,float Dt) override;
    virtual float GetMonsterVerticalTolerance() const override { return 148.f; }
    virtual bool HasMonsterCloseSight(APawn* Target) const override;
    virtual bool UsesMonsterOmniSight() const override { return false; }
    virtual bool UsesMonsterFriendTransparentSight() const override { return true; }
    virtual bool KeepPathOnMonsterAttackHandoff() const override { return true; }
    virtual bool OwnsMonsterReactionPresentation() const override { return true; }

    UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Grizzly") TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Grizzly") FText DisplayName = FText::FromString(TEXT("灰熊"));
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Grizzly") int32 Level = 7;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="Grizzly") EMonsterRank Rank = EMonsterRank::Elite;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Replicated,Category="Grizzly") float MaxHealth = 1650.f;
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Replicated,Category="Grizzly") float Health = 1650.f;
    UPROPERTY(EditAnywhere,Category="Grizzly") int32 PhysicalDefense = 46;
    UPROPERTY(EditAnywhere,Category="Grizzly") int32 MagicDefense = 27;
    UPROPERTY(EditAnywhere,Category="Grizzly") int32 CriticalResistance = 23;
    UPROPERTY(EditAnywhere,Category="Grizzly") int64 ExperienceReward = 480;
    UPROPERTY(EditAnywhere,Category="Grizzly|AI") float AggroRange = 2100.f;
    UPROPERTY(EditAnywhere,Category="Grizzly|AI") float LeashRange = 3650.f;
    UPROPERTY(EditAnywhere,Category="Grizzly|AI") float RunSpeed = GrizzlyTuning::RunSpeed;
    UPROPERTY(EditAnywhere,Category="Grizzly|Combat") float PhysicalAttack = 46.f;
    UPROPERTY(EditAnywhere,Category="Grizzly|Combat",meta=(ClampMin="1",Units="s")) float PounceCooldown = 12.f;
    UPROPERTY(EditAnywhere,Category="Grizzly|Combat",meta=(Units="cm")) float PounceRadius = 255.f*GrizzlyTuning::Size;
    UPROPERTY(EditAnywhere,Category="Grizzly|Combat") float PounceDamageScale = 1.45f;
    UPROPERTY(EditAnywhere,Category="Grizzly|Combat") float AttackInterval = .65f;
    UPROPERTY(EditAnywhere,Category="Grizzly") float CorpseSeconds = 16.f;

private:
    UPROPERTY() TObjectPtr<UMonsterCorpseRagdollComponent> Corpse;
    UPROPERTY() TObjectPtr<UQuadrupedAnimationSet> Motions;
    UPROPERTY() TObjectPtr<UNiagaraSystem> Dust;
    UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Stones;
    UPROPERTY() TObjectPtr<USoundAttenuation> Falloff;
    UPROPERTY() TMap<FName,TObjectPtr<USoundBase>> Sounds;
    UPROPERTY(ReplicatedUsing=OnRep_Clock) FGrizzlyActionClock Clock;
    UFUNCTION() void OnRep_Clock();
    UFUNCTION(NetMulticast,Unreliable) void MulticastBeat(FName Cue,FVector_NetQuantize Point,
        FVector_NetQuantizeNormal Normal,float Radius);
    TWeakObjectPtr<APawn> Tracked;
    TWeakObjectPtr<APawn> StrikeTarget;
    FVector Home=FVector::ZeroVector;
    FVector StrikeDir=FVector::ForwardVector;
    double NextPounce=0., NextAttack=0., NextPain=0.;
    uint32 VisualSerial=0;
    bool bWasBound=false;
    float LastFrame=-1.f, ControlSeconds=0.f, DownSeconds=0.f;
    float StepLeft=0.f, BreathLeft=0.f, RockAge=10.f, RockSize=0.f;
    FVector RockOrigin=FVector::ZeroVector;
    FQuat RockFrame=FQuat::Identity;
    bool bAlternate=false,bDeadVisual=false,bCorpseAttempted=false,bReturningHome=false;
    float ApproachAdjustment=0.f, TravelRemainder=0.f, LostTravel=0.f, MovedCM=0.f;
    uint8 HitBits=0;
    double Now() const;
    float Age() const;
    bool Attacking() const;
    bool Immobilized() const;
    void Enter(FName Action,float Speed=1.f,float StartKey=0.f);
    void StartPounceClip(APawn* Target,bool bRunning);
    void UpdateRush(float Dt);
    void ShowState();
    void RunAuthority(float Dt);
    void UpdateAttack(float Dt,float EndFrame);
    void Resume();
    float Reach(const APawn* Target,bool bContact) const;
    bool VisibleFrom(FVector At,const APawn* Target,const FVector& Aim) const;
    FVector Predict(const APawn* Target,float Left,bool bDash) const;
    void Steer(APawn* Target,float Dt,float TimeToHit,bool bDash);
    bool CanPounce(APawn* Target,bool bFollowSweep=false) const;
    void BeginPounce(APawn* Target,bool bFollowSweep);
    bool OpenLane(const APawn* Target,const FVector& Direction,float DistanceCM) const;
    bool Ground(FVector Test,FHitResult& Result) const;
    bool Travel(float Amount);
    float Clearance(const APawn* Target) const;
    void YieldSpace(APawn* Target,float Dt);
    bool Advance(const FVector& Direction,float Amount,float& Moved);
    void Hit(int32 Beat,const FVector& Center,bool bArea);
    void Impact(bool bPounce);
    void LoadPresentation();
    void UpdateStones(float Dt);
    void PlayCue(FName Cue,FVector At);
    void OnDeath();
};
