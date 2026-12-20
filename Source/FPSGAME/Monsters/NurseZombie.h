#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Engine/NetSerialization.h"
#include "MonsterCoreStats.h"
#include "MonsterArcPathing.h"
#include "NurseZombie.generated.h"

class UAnimSequence;
class UAudioComponent;
class USkeletalMesh;
class USoundAttenuation;
class USoundBase;
UENUM(BlueprintType)
enum class ENurseState : uint8 { Idle, Chase, Attack, Stagger, Dead, Recovery, KnockedDown, GettingUp };

UCLASS(Blueprintable)
class FPSGAME_API ANurseZombie : public ACharacter, public IAPS_MoveToInterface
{
    GENERATED_BODY()
public:
    /** Called only before native registration on an unfinished deferred spawn. */
    void PrepareDeferredAllocation();
    ANurseZombie(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    // APS arc shaping on the Nurse nav data; subclasses tune or disable it through ArcPathing.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Pathing") FMonsterArcPathingTuning ArcPathing;
    virtual void GetMoveToParameters_Implementation(float& ArcStrength, int32& NumMidPoints, EAPSArcMidpointMode& MidpointMode, float& LaneOffset) const override;
    virtual void FindCustomPath_Implementation(FVector const& StartLocation, FVector const& EndLocation, TArray<FVector>& OutPath, float ArcStrength, UWorld* World, bool& bUseCustomPath, bool& bFound) const override;
    friend class UMonsterCombatComponent;
    friend class UHumanoidKnockdownComponent;
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Nurse|Combat") TObjectPtr<class UMonsterCombatComponent> Combat;
    UPROPERTY(VisibleAnywhere,BlueprintReadOnly,Category="Nurse|Combat") TObjectPtr<class UHumanoidKnockdownComponent> Knockdown;
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void BeginPlay() override;
    virtual bool IsNetRelevantFor(const AActor* RealViewer,const AActor* ViewTarget,const FVector& SrcLocation) const override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Animation") TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Animation") TObjectPtr<USkeletalMesh> VisualMesh;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Animation") TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Animation") TObjectPtr<UAnimSequence> AttackClip;
    UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float MaxHealth = 250.f;
    // Source: tutorial-runtime.json enemyXp.zombie[0]. Tunable per encounter.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Rewards") int32 ExperienceReward = 241;
    // 配置等级与品阶（原 enemy-config 口径；奖励按等级/品阶核算，见 MonsterCoreStats）。
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Rewards") int32 Level = 3;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Rewards") EMonsterRank Rank = EMonsterRank::Normal;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float AttackDamage = 22.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float AggroRadius = 1200.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float AttackRange = 145.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float ContactTime = 1.4f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float ContactEnd = 1.7f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float RecoveryTime = .8f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float WalkSpeed = 90.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Combat") float CorpseSeconds = 15.f;
    UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category="Nurse|Combat") float Health = 250.f;
    // Shared HumanoidAudioV1 palette (CC0 OpenGameArt mixes); all NurseZombie
    // subclasses and M-01 staff BPs inherit the same fields and playback edges.
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> NurseIdleSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> NurseChaseSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> AttackSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> HitSoundA;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> HitSoundB;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> NurseDeathSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> StepSoundA;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<USoundBase> StepSoundB;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<UAudioComponent> BodyVoice;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Nurse|Audio") TObjectPtr<UAudioComponent> StepVoice;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0", Units="s")) float ChaseSoundCooldown = 6.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0", ClampMax="2")) float ChaseSoundVolume = 0.9f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0.4", ClampMax="1.6")) float ChaseSoundPitchMin = 0.96f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0.4", ClampMax="1.6")) float ChaseSoundPitchMax = 1.04f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="20", Units="cm")) float StepStrideDistanceCM = 55.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0.1", Units="s")) float MinStepIntervalSeconds = 0.22f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0", ClampMax="2")) float StepSoundVolume = 0.45f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0.4", ClampMax="1.6")) float StepPitchMin = 0.96f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="0.4", ClampMax="1.6")) float StepPitchMax = 1.04f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Nurse|Audio", meta=(ClampMin="100", Units="cm")) float StepFalloffDistanceCM = 700.f;
    /** 复制给远端：客户端 OnRep 重放 SetState 驱动同款动画/表现切换。 */
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Nurse|Combat", ReplicatedUsing=OnRep_State) ENurseState State = ENurseState::Idle;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Nurse|Combat") int32 SuccessfulHits = 0;
    UPROPERTY(Transient, VisibleAnywhere, BlueprintReadOnly, Category="Nurse|Combat") FVector SpawnPosition;
    UFUNCTION(BlueprintCallable, Category="Nurse|Combat") virtual void InterruptAttack(float Seconds = .25f);
    // Editor pipeline: call only on a separately duplicated clip, preserving the downloaded source.
    UFUNCTION(BlueprintCallable, Category="Nurse|Animation") static bool PrepareInPlaceAnimation(UAnimSequence* Clip);
    UFUNCTION(BlueprintCallable, Category="Nurse|Placement", meta=(WorldContext="WorldContextObject"))
    static bool FindTestSpawn(UObject* WorldContextObject, FVector Origin, FRotator Facing, float PreferredDistance, float Side, FVector& Location);
    static void GatherSharedHumanoidAudioPaths(TArray<FSoftObjectPath>& Out);
protected:
    UFUNCTION(NetMulticast, Unreliable)
    void MulticastPounceLanding(FVector_NetQuantize Location, FVector_NetQuantizeNormal Normal,
        FVector_NetQuantizeNormal Forward, float Radius, float Angle, bool bPlaySound, double StartedAt);
    void CancelAttackForLocomotion();
    virtual void StartDeathPresentation();
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration);
    virtual void SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining);
    virtual void StartStateAnimation(UAnimSequence* Clip,bool bLoop);
    virtual void SetAttackAnimationTime(float Seconds);
    virtual float GetAttackDuration() const;
    virtual void ProcessAttackContact(float Previous, float Current);
    bool AttackCooldownReady() const { return Cooldown <= 0.f; }
    void SetAttackCooldown(float Seconds) { Cooldown = FMath::Max(Cooldown, Seconds); }
    APawn* CombatTarget() const { return Target.Get(); }
    virtual void SetWalkAnimationRate(float Rate);
    // Called once after the shared contact checks consume this attack.
    virtual float ApplyMeleeDamage(APawn* Victim);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual bool UsesSharedHumanoidAudio() const { return true; }
    virtual bool UsesSharedHumanoidAttackSound() const { return true; }
private:
    void EnsureSharedHumanoidAudioLoaded();
    TArray<TWeakObjectPtr<UActorComponent>> DeferredRegistration;
    void SetState(ENurseState NewState);
    UPROPERTY(Replicated) double NetworkStateStarted=0.;
 UFUNCTION() void OnRep_State();
    bool CanSee(const AActor* Actor) const;
    void TryMelee();
    USoundAttenuation* OneShotAttenuation(float Falloff) const;
    void UpdateVoice();
    void UpdateClothSimulationBudget(bool bForce = false);
    float AudioStepClock = 0.f;
    float LastChaseSoundTime = -100.f;
    float NextClothCheckAt = -1.f;
    bool bAudioStepAlt = false;
    bool bAudioHitAlt = false;
    bool bClothActorsCreated = false;
    bool bClothSuspended = false;
    TWeakObjectPtr<APawn> Target;
    // Clip currently owned by the single-node reaction/state player, so repeated
    // bullets can refresh the pose instead of rebuilding the player per hit.
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PresentedClip;
    float StateTime = 0.f;
    float Cooldown = 0.f;
    float StaggerSeconds = .25f;
    bool bAttackConsumed = false;
};
