#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterCoreStats.h"
#include "AbyssalChoirMatriarch.generated.h"

class UMonsterCombatComponent;
class UMonsterCorpseRagdollComponent;
class UCombatStatusFormula;
class UAnimSequence;
class USkeletalMesh;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UAudioComponent;
class UInstancedStaticMeshComponent;
class USoundBase;
class USoundAttenuation;

UENUM()
// Rake is the original left-wing strike. Append the right side to keep network IDs stable.
enum class EChoirAction : uint8 { Free, Alert, Bite, Rake, Hit, Stagger, Stun, Death, RakeRight, Sonic, WingVolley };

USTRUCT()
struct FChoirActionClock
{
    GENERATED_BODY()
    UPROPERTY() EChoirAction Action = EChoirAction::Free;
    UPROPERTY() double Start = 0.;
    UPROPERTY() float Duration = 0.f;
    UPROPERTY() uint16 Serial = 0;
    UPROPERTY() bool bAimLocked = false;
    UPROPERTY() FVector_NetQuantize10 AimOrigin = FVector::ZeroVector;
    UPROPERTY() float AimYaw = 0.f;
};

/** Grounded wing-walking boss. The shared monster tree owns perception and pursuit. */
UCLASS()
class FPSGAME_API AAbyssalChoirMatriarch : public ACharacter
{
    GENERATED_BODY()
public:
    AAbyssalChoirMatriarch(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Amount, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bVisual = true);
    UFUNCTION(BlueprintCallable,Category="Choir|Authoring")
    static bool BuildChoirPhysics(USkeletalMesh* MeshAsset);

    UPROPERTY(EditDefaultsOnly,Category="Choir") float MaxHealth = 3600.f;
    UPROPERTY(Replicated) float Health = 3600.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") int32 Level = 8;
    UPROPERTY(EditDefaultsOnly,Category="Choir") EMonsterRank Rank = EMonsterRank::Lord;
    UPROPERTY(EditDefaultsOnly,Category="Choir") int32 ExperienceReward = 660;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float AggroRange = 3400.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float LeashRange = 5500.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float WalkSpeed = 154.8f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float RunSpeed = 408.f;
    // Unscaled bases, just like MinerZombie::AttackRange.
    UPROPERTY(EditDefaultsOnly,Category="Choir",meta=(Units="cm")) float BiteReach = 320.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir",meta=(Units="cm")) float RakeReach = 360.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float BiteDamage = 66.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float RakeDamage = 58.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir",meta=(Units="cm",ClampMin="0")) float RakePushCM = 350.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float AttackInterval = .85f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float RakeCooldown = 5.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir|Sonic",meta=(ClampMin="0")) float SonicDamage = 30.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir|Sonic",meta=(ClampMin="0",Units="s")) float SonicCooldown = 12.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir|Sonic",meta=(ClampMin="300",Units="cm")) float SonicRangeCM = 2500.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir|Volley",meta=(ClampMin="0")) float VolleyDamage = 48.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir|Volley",meta=(ClampMin="0",Units="s")) float VolleyCooldown = 8.f;
    UPROPERTY(EditDefaultsOnly,Category="Choir") float CorpseSeconds = 15.f;
    FVector HomeLocation = FVector::ZeroVector;
    bool IsDead() const { return Clock.Action == EChoirAction::Death; }
    bool IsControlled() const;
    bool IsBusy() const { return Clock.Action != EChoirAction::Free; }
    bool CanAttackTarget(APawn* Victim) const;
    bool TryStartAttack(APawn* Victim);
    float CombatStoppingRange() const;
    bool ShouldHoldForMelee(const APawn* Victim, float& OutStop) const;
    void SetCombatTarget(APawn* Target);
    void SetLocomotion(bool bMoving, bool bReturning);
    void ReachedHome();
    void FaceTarget(APawn* Target, float Delta);
private:
    friend class UChoirReachCommandlet;
    UPROPERTY(VisibleAnywhere,Category="Choir") TObjectPtr<UMonsterCombatComponent> Combat;
    UPROPERTY(VisibleAnywhere,Category="Choir") TObjectPtr<UCombatStatusFormula> Status;
    UPROPERTY(VisibleAnywhere,Category="Choir") TObjectPtr<UMonsterCorpseRagdollComponent> Corpse;
    UPROPERTY(Transient) TMap<FName,TObjectPtr<UAnimSequence>> Clips;
    UPROPERTY(ReplicatedUsing=OnRep_Clock) FChoirActionClock Clock;
    UFUNCTION() void OnRep_Clock();
    double Now() const;
    void Enter(EChoirAction Action, float Duration = 0.f);
    void Interrupt(float Seconds);
    void TickAuthority(float Age, float Delta);
    void Present(float Age, float Delta);
    void Contact(bool bRake);
    void StartDeathPresentation();
    bool HasMeleeSight(const APawn* Victim) const;
    bool InMeleeArc(const APawn* Victim, float Reach, float CosLimit) const;
    bool InRangedArc(const APawn* Victim, float Reach, float CosLimit, float BelowCentre, float HeightLimit) const;
    bool RakeReady() const;
    float AvailableMeleeReach() const;
    EChoirAction ChooseAttack(APawn* Victim) const;
    bool HardControl() const;
    void StopTravel();
    void FacePoint(const FVector& Point,float Delta);
    static void GatherVolleyAssets(TArray<FSoftObjectPath>& Out);
    void PrepareVolley();
    bool CanVolley(APawn* Victim) const;
    void BeginVolley(APawn* Victim);
    void AdvanceVolley(float Age,float Delta);
    void ShowVolley(float Age);
    void StopVolley();
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> WingShards;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShardFlightMaterial;
    UPROPERTY(Transient) TObjectPtr<USoundBase> VolleySound;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> VolleyAttenuation;
    TSet<TWeakObjectPtr<APawn>> VolleyContacts;
    TArray<FTransform> ShardPoses;
    TArray<float> ShardLimits;
    double NextVolley = 0.;
    float LastVolleyAge = 0.f;
    static void GatherSonicAssets(TArray<FSoftObjectPath>& Out);
    void PrepareSonic();
    bool CanCall(APawn* Victim) const;
    void AdvanceCall(float Age,float Delta);
    void ShowCall(float Age);
    void StopCall();
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> CallFronts;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> CallMaterials;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> ThroatLight;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> CallVoice;
    TMap<TWeakObjectPtr<APawn>,uint8> ReachedByCall;
    double NextCall = 0.;
    float LastCallAge = 0.f;
    bool bVoiceStarted = false;

    TWeakObjectPtr<APawn> AttackTarget;
    double NextAttack = 0., NextRake = 0.;
    bool bLastRakeWasRight = true;
    bool bDidContact = false;
    bool bAwake = false;
    bool bChasing = false;
    bool bDeathStarted = false;
    bool bCorpseStarted = false;
    float FallbackFallSpeed = 0.f;
    float PreviousYaw = 0.f;
    float TravelPhase = 0.f;
    float TurnPhase = 0.f;
    float SmoothedSpeed = 0.f;
    float MovingYaw = 0.f;
    uint16 PresentedSerial = 0;
    uint16 ReceivedFXSerial = 0;
    FName PresentedClip;
};
