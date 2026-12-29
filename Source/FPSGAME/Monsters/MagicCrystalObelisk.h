#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MonsterCoreStats.h"
#include "MagicCrystalObelisk.generated.h"

class AObeliskResearcher;
class UAudioComponent;
class USoundBase;
class UMaterialInstanceDynamic;
class UPavelCrystalNovaFX;
class UInstancedStaticMeshComponent;
class UMonsterCombatComponent;
class UNiagaraComponent;
class UPointLightComponent;
class UStaticMeshComponent;
struct FStreamableHandle;

UENUM()
enum class EObeliskSpell : uint8 { Idle, Lance, Summon, ShockRing, RotatingGate };

USTRUCT()
struct FObeliskCast
{
    GENERATED_BODY()

    UPROPERTY() EObeliskSpell Spell = EObeliskSpell::Idle;
    UPROPERTY() uint32 Serial = 0;
    UPROPERTY() double Start = 0.;
    UPROPERTY() float Yaw = 0.f;
    UPROPERTY() bool bEmitting = false;
    UPROPERTY() uint8 LiftCM = 0;
    UPROPERTY() float GateStartYaw = 0.f;
    UPROPERTY() bool bClockwise = false;
    UPROPERTY() FVector_NetQuantize10 End = FVector::ZeroVector;
};

/** A stationary boss. Only the floating crystal faces targets. */
UCLASS()
class FPSGAME_API AMagicCrystalObelisk : public ACharacter
{
    GENERATED_BODY()

public:
    AMagicCrystalObelisk();
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals);

    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    virtual void LaunchCharacter(FVector, bool, bool) override {}
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer) override;
    virtual void Tick(float DeltaSeconds) override;

    UFUNCTION(BlueprintPure, Category="Obelisk")
    bool IsDead() const { return Health <= 0.f; }

    UFUNCTION(BlueprintPure, Category="Obelisk")
    FVector GetEyeLocation() const;
    bool IsWeakpointHit(const FHitResult& Hit) const;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Obelisk")
    int32 Level = 8;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Obelisk")
    EMonsterRank Rank = EMonsterRank::Boss;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Replicated, Category="Obelisk")
    float MaxHealth = 5200.f;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, ReplicatedUsing=OnRep_Health, Category="Obelisk")
    float Health = 5200.f;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Obelisk")
    TObjectPtr<UMonsterCombatComponent> Combat;


    UPROPERTY(EditDefaultsOnly, Category="Obelisk|Combat", meta=(ClampMin="1"))
    float MagicDamagePerPulse = 24.f;

    UPROPERTY(EditDefaultsOnly, Category="Obelisk|Combat", meta=(Units="cm", ClampMin="500"))
    float AttackRange = 3000.f;

    UPROPERTY(EditDefaultsOnly, Category="Obelisk|Combat", meta=(ClampMin="1"))
    float ShockDamage = 96.f;

    UPROPERTY(EditDefaultsOnly, Category="Obelisk|Combat", meta=(ClampMin="1"))
    float GateMagicDamage = 24.f;

#if WITH_EDITOR
    UFUNCTION(BlueprintCallable, Category="Obelisk|Authoring")
    bool PreviewLance(const FVector& Impact, float Age);

    UFUNCTION(BlueprintCallable, CallInEditor, Category="Obelisk|Authoring")
    static FString CaptureShatterDeathShowcaseD3D12(const FString& OutDir);
#endif

    bool IsCasting() const { return CastState.Spell != EObeliskSpell::Idle; }
    bool IsControlled() const;
    bool CanAttackTarget(APawn* Victim) const;
    bool TryStartAttack(APawn* Victim);

private:
    UPROPERTY(Replicated) FObeliskCast CastState;
    UPROPERTY(Replicated) double CollapseAt = -1.;
    TArray<FTransform> FilamentPoses;
    UPROPERTY(VisibleAnywhere, Category="Obelisk") TObjectPtr<USceneComponent> Crystal;
    UPROPERTY(VisibleAnywhere, Category="Obelisk") TObjectPtr<USceneComponent> Debris;
    UPROPERTY(VisibleAnywhere, Category="Obelisk") TObjectPtr<UInstancedStaticMeshComponent> Filaments;
    UPROPERTY(VisibleAnywhere, Category="Obelisk") TObjectPtr<UStaticMeshComponent> Beam;
    UPROPERTY(VisibleAnywhere, Category="Obelisk") TObjectPtr<UStaticMeshComponent> Flare;
    UPROPERTY(VisibleAnywhere, Category="Obelisk") TObjectPtr<UStaticMeshComponent> ContactGlow;
    TWeakObjectPtr<APawn> Focus;
    TArray<TWeakObjectPtr<AObeliskResearcher>> Researchers;
    double NextAction = 0.;
    double NextOpponentScan = 0.;
    double NextSummon = 0.;
    double InterruptedUntil = 0.;
    EObeliskSpell NextSpell = EObeliskSpell::Lance;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShockMaterial;
    UPROPERTY(Transient) TObjectPtr<UPavelCrystalNovaFX> ShockFX;
    TArray<TWeakObjectPtr<APawn>> WavePending;
    bool bShowingShock = false;
    uint8 AvailableLiftCM() const;
    FVector ShockCenter() const;
    void AdvanceShock(double Now, float Age);
    void PresentShock(float Age);
    void ResetShock();
    void SetCrystalHeat(float Heat);
    float LastCrystalHeat = 0.f;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> ToneVoice;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> EdgeVoice;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ToneOn;
    UPROPERTY(Transient) TObjectPtr<USoundBase> ToneOff;
    uint32 ToneSerial = 0;
    bool bToneActive = false;
    static void GatherAttackAudio(TArray<FSoftObjectPath>& Out);
    void BindAttackAudio();
    void StartAttackAudio(float Elapsed);
    void StopAttackAudio(bool bWithTail);
    struct FGateContact
    {
        FVector Previous = FVector::ZeroVector;
        float LastAge = -1.f;
        float NextDamage = 0.f;
    };
    TMap<TWeakObjectPtr<APawn>,FGateContact> GateContacts;
    UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> GateWalls;
    UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> GateSpalls;
    TArray<FTransform> GateSpallTransforms;
    bool bShowingGate = false;
    static void GatherGateAssets(TArray<FSoftObjectPath>& Out);
    void BuildGateWalls();
    void StartGate(const APawn* Victim);
    void AdvanceGate(double Now, float Age);
    void PresentGate(float Age);
    void HideGate();
    float GateAngle(float Age) const;
    float GateSpan(const FVector& Axis, float* ContactHeight=nullptr) const;
    bool GateSheltered(const FVector& Local) const;
    void UpdateGateSpalls(int32 WallIndex, const FVector& Axis, float Span, float HitZ, float Age, float Power);
    void SweepGate(APawn* Player, float Age);
    bool bLoaded = false;
    int32 Pulses = 0;
    FVector Aim = FVector::ZeroVector;
    float VisualYaw = 0.f;
    double Clock() const;
    void UpdateFloat(double Now, float Dt);
    void AdvanceCast(double Now, float Dt);
    void StopCast(double Now, float Recovery);
    void Interrupt(float Seconds);
    APawn* FindOpponent() const;
    FVector TraceMagicPath(const FVector& From, const FVector& To) const;
    void DamageBeam(const FVector& From, const FVector& To);
    bool SummonPair();
    void ReleaseSummons();
    void PresentCast(double Now);
    void HideCast();
    void GatherLines(float Alpha);
    void LanceLines(const FVector& Eye, const FVector& Direction, float Length, float Time, bool bHit);

    UPROPERTY(VisibleAnywhere, Category="Obelisk")
    TObjectPtr<USceneComponent> Base;

    UPROPERTY(VisibleAnywhere, Category="Obelisk")
    TArray<TObjectPtr<UStaticMeshComponent>> Parts;

    UPROPERTY(VisibleAnywhere, Category="Obelisk")
    TObjectPtr<UPointLightComponent> EyeGlow;

    TSharedPtr<FStreamableHandle> VisualLoad;
    void BindMeshes();
    UFUNCTION()
    void OnRep_Health(float PreviousHealth);
    float ReactionTime = 1.f;

    // ShatterDeathV11 (client-only presentation; zero Dedicated Server allocation or tick)
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> ShatterPlinth;
    UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> ShatterISMs;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ShatterVFX;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShatterCrystalMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShatterCoreMID;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DeathOverloadPulseSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DeathOverloadCrackleSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DeathShatterSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DeathRuptureSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> DeathSubTailSfx;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> DeathShatterAtten;
    TArray<TArray<FTransform>> ShatterBucketTransforms;
    TArray<int32> ShatterShardBucketSlot;
    float DeathFloorZ = 0.f;
    float DeathCrystalYaw = 0.f;
    bool bShatterBuilt = false;
    bool bDeathOverloadStarted = false;
    bool bDeathDetonated = false;
    bool bDeathVFXActivated = false;
    bool bDeathClatterA = false;
    bool bDeathClatterB = false;
    bool bDeathFloorSampled = false;
    bool bDeathQASilent = false;

    static void GatherDeathAssets(TArray<FSoftObjectPath>& Out);
    void BuildDeathShatter();
    void SampleDeathFloor();
    void UpdateDeathShatter(float DeathAge, float Dt);
    void UpdateDeathOverloadFilaments(float Progress, float DeathAge);
    void UpdateDeathDetonationFilaments(float BurstAge);
    void UpdateShatterPieces(float DeathAge, float BurstAge);
};
