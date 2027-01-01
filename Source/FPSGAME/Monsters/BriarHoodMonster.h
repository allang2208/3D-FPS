#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterAIContract.h"
#include "MonsterContextSteering.h"
#include "MonsterCoreStats.h"
#include "BriarHoodMonster.generated.h"

class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class USoundBase;
class USoundAttenuation;
class UAudioComponent;
class UAnimSequence;
struct FStreamableHandle;

UENUM()
enum class EBriarAction : uint8
{
    Idle, Walk, Run, Hit, Stun, Knockdown, GetUp, Death, AttackClip, AttackRush, AttackFlurry
};

USTRUCT()
struct FBriarActionCue
{
    GENERATED_BODY()
    UPROPERTY() EBriarAction Action=EBriarAction::Idle;
    UPROPERTY() uint16 Serial=0;
    UPROPERTY() double Start=0.;
    UPROPERTY() float RushStoppedAt=-1.f;
    // Sparse authority samples, independent of the client's GameState clock estimator.
    UPROPERTY() uint16 SampleMs=0;
    // Redundant latest contact while this action is active. A lost multicast
    // must not silence a bite while waiting for its reliable retransmission.
    UPROPERTY() uint8 LastBeatPlusOne=0;
    UPROPERTY() uint16 ContactMs=0;
    UPROPERTY() FVector_NetQuantize ContactPoint=FVector::ZeroVector;
    UPROPERTY() bool bAlreadyDown=false;
};

UCLASS(Blueprintable,Placeable)
class FPSGAME_API ABriarHoodMonster : public ACharacter, public IMonsterAIContract
{
    GENERATED_BODY()
public:
    ABriarHoodMonster(const FObjectInitializer& Init=FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage,const FDamageEvent& Event,AController* EventInstigator,AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out,bool bIncludeVisuals=true);
    UFUNCTION(BlueprintCallable,Category="BriarHood|Authoring")
    static bool PrepareBriarPhysics(USkeletalMesh* MeshAsset);

    UPROPERTY(EditAnywhere,Category="Combat") int32 Level=10;
    UPROPERTY(EditAnywhere,Category="Combat") EMonsterRank Rank=EMonsterRank::Lord;
    UPROPERTY(EditAnywhere,Category="Combat") float AttackDamage=126.f;
    UPROPERTY(EditAnywhere,Category="Combat") float ClipDamageMultiplier=1.00f;
    UPROPERTY(EditAnywhere,Category="Combat") float RushDamageMultiplier=1.35f;
    UPROPERTY(EditAnywhere,Category="Combat") float FlurryTickDamageMultiplier=0.35f;
    UPROPERTY(EditAnywhere,Category="Combat") float FlurryFinisherDamageMultiplier=0.80f;
    UPROPERTY(EditAnywhere,Category="Combat") int32 ExperienceReward=520;
    UPROPERTY(EditAnywhere,Replicated,Category="Combat") float MaxHealth=4800.f;
    UPROPERTY(VisibleAnywhere,Replicated,Category="Combat") float Health=4800.f;
    UPROPERTY(VisibleAnywhere,Category="Combat") TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(VisibleAnywhere,Category="Combat") TObjectPtr<UMonsterCorpseRagdollComponent> Corpse;

    virtual bool IsMonsterDead() const override { return Health<=0.f || Cue.Action==EBriarAction::Death; }
    virtual bool IsMonsterControlled() const override;
    virtual bool IsMonsterBusy() const override;
    virtual bool IsMonsterKnockedDown() const override;
    virtual bool TryStartMonsterKnockdown(APawn* Attacker,const FVector& VelocityImpulse,float DownSeconds) override;
    virtual void ExtendMonsterKnockdownControl(float Seconds) override;
    virtual bool GetMonsterVitals(float& Current,float& Maximum,FText& Name) const override;
    virtual void SetMonsterTarget(APawn* Pawn) override;
    virtual bool CanMonsterAttack(APawn* Pawn) const override;
    virtual bool TryStartMonsterAttack(APawn* Pawn) override;
    virtual void SetMonsterLocomotion(bool bMoving,bool bReturning) override;
    virtual float GetMonsterAggroRange() const override { return 1850.f; }
    virtual float GetMonsterLeashRange() const override { return 3400.f; }
    virtual float GetMonsterStopRange() const override;
    virtual float GetMonsterVerticalTolerance() const override { return 145.f; }
    virtual FVector GetMonsterHome() const override { return Home; }
    virtual void OnMonsterReachedHome() override;
    virtual void InterruptMonsterAttack(float Seconds) override;
    virtual void FinishMonsterHitReaction() override;
    virtual void CancelMonsterAttack() override;
    virtual void FaceMonsterCombatTarget(APawn* Pawn,float Dt) override;
    virtual bool KeepPathOnMonsterAttackHandoff() const override { return false; }

private:
    friend class ABriarWireMode;
    friend class ABriarWireController;
    UPROPERTY(ReplicatedUsing=OnRep_Cue) FBriarActionCue Cue;
    UFUNCTION() void OnRep_Cue();
    // One confirmation per blade closure, even when several bodies are struck.
    UFUNCTION(NetMulticast,Reliable) void MulticastContact(uint16 Serial,uint8 Beat,double ServerAt,FVector_NetQuantize Position);
    void QueueContact(uint16 Serial,uint8 Beat,double ServerAt,const FVector& Position);
    struct FContactSound
    {
        uint16 Serial;
        uint8 Beat;
        double ServerAt;
        FVector Position;
    };
    TArray<FContactSound,TInlineAllocator<5>> PendingSounds;
    uint8 ConfirmedMask=0,PlayedMask=0;
    float PresentedAge=0.f;
    double ReceivedSampleAt=-1.;
    uint32 SampleToken=0;
    bool bHeardBrake=false;
    void PumpContactAudio();
    UPROPERTY(Transient) TArray<TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<USoundBase>> Waves;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> Attenuation;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ActionVoice;
    TSharedPtr<FStreamableHandle> Loading;
    FVector Home=FVector::ZeroVector;
    TWeakObjectPtr<APawn> Target;
    TWeakObjectPtr<APawn> StrikeTarget;
    TSet<TWeakObjectPtr<AActor>> RushHits;
    FMonsterSteerMemory Steering;
    double NextSwing=0.,NextFlurry=0.,NextRush=0.,ReleaseAt=0.;
    float PreviousTime=0.f,AudioTime=-.001f,StrideTime=0.f;
    bool bLoaded=false,bRushBlocked=false,bPreferFlurry=false,bPresented=false;
    uint16 PresentedSerial=0;
    EBriarAction PresentedAction=EBriarAction::Idle;
    double Clock() const;
    bool Attacking() const;
    void Enter(EBriarAction Action,bool bFromGround=false);
    void AssetsReady();
    void Present(float Seconds);
    void StepAudio(float From,float To);
    void Sound(FName Id,FVector Point,float Gain,float Pitch=1.f,bool bFollow=false);
    void UpdatePresentation(float Dt,float Age);
    void StepAttack(float From,float To,float Dt);
    void AdvanceRush(float From,float To);
    bool ClearSight(const AActor* Victim) const;
    bool SelectAttack(APawn* Victim,EBriarAction& Action) const;
    void Strike(float Scale,float HalfWidth,bool bRush,const FVector& PrevOrigin,uint8 Beat=0);
};
