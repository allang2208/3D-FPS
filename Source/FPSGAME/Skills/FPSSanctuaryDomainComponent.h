#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "SanctuaryDomainTypes.h"
#include "FPSLeftHandNotice.h"
#include "FPSSanctuaryDomainComponent.generated.h"

class UColdSteelStatusModel;
class UFPSFireballComponent;
class USceneComponent;
class UDynamicMeshComponent;
class USplineComponent;
class UNiagaraComponent;
class UNiagaraSystem;
class UPointLightComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class USoundBase;

UCLASS(ClassGroup=(Skills), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSSanctuaryDomainComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSSanctuaryDomainComponent();

    void Trigger();
    void Cancel();
    void FinishForRemoval();

    bool HasQueuedAction() const { return bQueued; }
    bool HasUnreleasedCast() const { return bCommitted; }
    bool IsActive() const { return Remaining() > 0.f; }
    float Remaining() const;
    FVector DomainOrigin() const;
    float DamageTakenMultiplier() const;
    float MoveSpeedMultiplier() const;
    FString StatusText() const;
    float CooldownFraction() const;

    bool IsHandOccupiedNotice() const;
    float HandNoticeAlpha() const;
    float HandNoticeRise() const;

    bool NetRelease(APawn* Caster, const struct FColdSteelNetCastRequest& Request, UColdSteelStatusModel* OwnerModel, const FSanctuaryDomainCast& Spell);
    void NetCastResult(uint8 Phase, uint8 Code, uint32 CastId);

protected:
    virtual void BeginPlay() override;
    virtual void TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Tick) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Props) const override;

private:
    UPROPERTY(ReplicatedUsing=OnRep_State) FSanctuaryDomainState State;
    UFUNCTION() void OnRep_State();

    UPROPERTY(ReplicatedUsing=OnRep_Pulse) FSanctuaryDomainPulseEvent PulseEvent;
    UFUNCTION() void OnRep_Pulse();

    FSanctuaryDomainState Prediction;
    FSanctuaryDomainCast Pending;
    uint32 LocalCastId = 0, ConfirmedCastId = 0, RejectedCastId = 0;
    uint32 LastPlayedSoundSerial = 0, LastPulseSerial = 0;
    bool bQueued = false, bCommitted = false, bAwaiting = false;
    float PendingRefund = 0.f;

    // Authority gameplay clocks
    float TickClock = 0.f, CleanseClock = 0.f;
    int32 TickCount = 0, RefluxUsed = 0;
    TWeakObjectPtr<UColdSteelStatusModel> RewardModel;
    FSanctuaryDomainRewards Rewards;

    // Feedback & left-hand notice
    double MessageUntil = 0.0;
    FString Message;
    FFPSLeftHandNotice HandNotice;

    // Client visual state (strictly skipped on NM_DedicatedServer)
    bool bVisualBuilt = false;
    float VisualRadiusCM = 0.f;
    bool bVisualAnchored = false;
    bool bVisualCitadel = false;
    bool bVisualBlazing = false;
    FVector VisualOrigin = FVector::ZeroVector;
    double VisualStartedAt = -1000.0;
    double VisualFadeStartAt = -1000.0;
    double PulseVisualAt = -1000.0;
    uint8 PulseVisualKind = 0;
    float PulseVisualRadiusCM = 360.f;
    float RingYaw = 0.f;

    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> PoolMaterial;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> BeamMaterial;
    UPROPERTY(Transient) TObjectPtr<UNiagaraSystem> MoteSystem;
    UPROPERTY(Transient) TObjectPtr<USoundBase> CastSound;

    UPROPERTY(Transient) TObjectPtr<USceneComponent> VisualRoot;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> GroundPool;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> RuneRings;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> Curtain;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> Shockwave;
    UPROPERTY(Transient) TObjectPtr<UDynamicMeshComponent> FinaleColumn;
    UPROPERTY(Transient) TObjectPtr<USplineComponent> MoteSpline;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> Motes;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> DomainLight;

    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PoolMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> RingsMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CurtainMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ShockwaveMID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FinaleMID;

    UColdSteelStatusModel* Model() const;
    UFPSFireballComponent* Hands() const;
    double Clock() const;
    const FSanctuaryDomainState& View() const;
    FVector SampleGroundOrigin(const FVector& Reference) const;

    void ServiceQueue();
    void Release();
    void Start(const FSanctuaryDomainCast& Spell, uint32 CastId, UColdSteelStatusModel* OwnerModel, const FVector& Anchor);
    void End(bool bTrain, bool bAllowFinale);
    void ExecuteDomainTick();
    void ExecuteCleanseTick();
    void ExecuteJudgmentPulse();
    void ExecuteBlazingFinale();
    void GrantReflux(int32 Count);
    void EmitPulse(uint8 Kind, const FVector& Origin, float RadiusCM);
    void HandlePulseVisual(uint8 Kind, const FVector& Origin, float RadiusCM);
    void RefreshStatus();
    void BuildVisuals(const FSanctuaryDomainCast& Spell, const FVector& Origin);
    void UpdateVisuals(float Delta);
    void ClearVisuals();
    void Feedback(const TCHAR* Text);
};
