#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "FireTornadoTypes.h"
#include "FPSFireTornado.generated.h"

class UAudioComponent;
class UDecalComponent;
class UMaterialInstanceDynamic;
class UNiagaraComponent;
class UPointLightComponent;
class UStaticMeshComponent;
class UColdSteelStatusModel;
struct FStreamableHandle;

/** Replicated ground-hugging moving Fire Tornado ("火龙卷") actor. */
UCLASS()
class FPSGAME_API AFPSFireTornado : public AActor
{
    GENERATED_BODY()
public:
    AFPSFireTornado();
    bool InitializeTornado(APawn* Shooter, const FFireTornadoCast& Spell, const FVector& InOrigin,
        const FVector& InForward, const TArray<TObjectPtr<UObject>>& Assets);
    void ActivateTornado();
    void FinishForRemoval();

    static constexpr int32 AssetCount = 19;
    static const TCHAR* const* AssetPaths();
    static bool HasBasicAssets(const TArray<TObjectPtr<UObject>>& Assets);

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
protected:
    virtual void Tick(float Delta) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;
private:
    static constexpr float GrowInSeconds = 0.22f;
    static constexpr float DissipateSeconds = 0.85f;
    static constexpr int32 MaxTrailScorches = 6;
    static constexpr float TrailScorchLifetime = 3.2f;

    struct FTrailScorchSlot
    {
        TWeakObjectPtr<UDecalComponent> Decal;
        TWeakObjectPtr<UMaterialInstanceDynamic> MID;
        FVector WorldPos = FVector::ZeroVector;
        float Radius = 160.f;
        float Age = 0.f;
        bool bActive = false;
    };

    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FunnelMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FunnelMID;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> HeatHazeMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HeatHazeMID;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> ColumnFX;
    UPROPERTY(Transient) TObjectPtr<UDecalComponent> ScorchDecal;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> ScorchMID;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> WarmLight;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> LoopAudio;
    TArray<FTrailScorchSlot> TrailScorches;
    int32 NextTrailSlot = 0;

    TWeakObjectPtr<APawn> Caster;
    TWeakObjectPtr<UColdSteelStatusModel> RewardModel;
    FFireTornadoCast CastSnapshot;
    FFireTornadoRewards Rewards;
    TMap<TWeakObjectPtr<AActor>, float> NextTargetTickAt;
    TSet<TWeakObjectPtr<AActor>> UniqueTargetsHit;

    FVector Origin = FVector::ZeroVector;
    FVector Forward = FVector::ForwardVector;
    FVector CurrentPosition = FVector::ZeroVector;
    FVector LastTrailStampPos = FVector::ZeroVector;
    float Age = 0.f;
    float Travelled = 0.f;
    float DamageScanClock = 0.f;
    float DissipateAge = 0.f;
    float SpinYaw = 0.f;
    float GrassStampClock = 0.f;
    float RumbleClock = 0.f;
    float IceWallBurnClock = 0.f;
    bool bActivated = false;
    bool bBlockedStationary = false;
    bool bDissipating = false;
    bool bRewardsSubmitted = false;
    bool bEndAudioPlayed = false;
    bool bLaunchEffectsPlayed = false;
    bool bHasLastTrailPos = false;
    bool bEndBlastTriggered = false;
    bool bEndBlastPresented = false;

    UPROPERTY(Replicated) TObjectPtr<APawn> NetCaster;
    UPROPERTY(Replicated) FFireTornadoCast NetCast;
    UPROPERTY(Replicated) FVector_NetQuantize NetOrigin = FVector::ZeroVector;
    UPROPERTY(Replicated) FVector_NetQuantizeNormal NetForward = FVector::ForwardVector;
    UPROPERTY(Replicated) FVector_NetQuantize NetPosition = FVector::ZeroVector;
    UPROPERTY(Replicated) double NetStartedAt = 0.0;
    UPROPERTY(Replicated) bool bNetActivated = false;
    UPROPERTY(Replicated) bool bNetBlocked = false;
    UPROPERTY(Replicated) bool bNetDissipating = false;

    bool bNetInit = false;
    bool bNetAssetsRequested = false;
    bool bNetAssetsReady = false;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> ActiveAssets;
    TSharedPtr<FStreamableHandle> NetAssetLoad;

    bool IsDedicatedServerHost() const;
    void BuildVisualsAndAudio(const TArray<TObjectPtr<UObject>>& Assets, float InitialAge);
    void TriggerLaunchBurstAndFeedback();
    void TriggerEndBlast();
    void PresentEndBlast();
    void UpdateTrailScorches(float Delta);
    void StampTrailScorch(const FVector& Pos, float StampRadius);
    void TriggerProximityCameraRumble(float BaseScale, float MaxRange);
    void UpdatePresentation(float Delta);
    void DamageScan();
    void BeginDissipate();
    void SubmitRewards();
    void NetInit();
};
