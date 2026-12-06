#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "QuarryStoneWagon.generated.h"

class USceneComponent;
class UBoxComponent;
class UStaticMeshComponent;
class USkeletalMeshComponent;
class ATemperateHillsWorld;
class UAnimSequence;
class USoundBase;
class USoundAttenuation;
struct FStreamableHandle;

UENUM()
enum class EQuarryWagonPhase : uint8
{
    ParkedAtQuarry = 0,
    OutboundToVillage,
    ParkedAtTavern,
    ReturningToQuarry,
};

USTRUCT()
struct FQuarryWagonNetState
{
    GENERATED_BODY()

    UPROPERTY() uint8 Phase = 0;
    UPROPERTY() bool bLoaded = false;
    UPROPERTY() bool bSupplyBlocked = false;
    UPROPERTY() bool bNightInvasion = false;
    UPROPERTY() uint16 RemainingRaiders = 0;
    UPROPERTY() float DistanceCm = 0.f;
    UPROPERTY() float SpeedCmPerSec = 0.f;
    UPROPERTY() double ServerWorldTime = 0.0;
};

/**
 * Articulated horse-drawn Heavy Stone Wagon travelling along the ~715 m QuarrySupplyRoute
 * between the restored White Cliffs Quarry Camp and the dedicated second Village Tavern
 * forecourt bay at 17:00 daily (+50 stone to Host & all connected clients).
 *
 * Shares the exact R56 axle, turntable, horse singletree, driver seat, and articulated rein
 * datums with ALumberMillTimberWagon while using SM_QRY_StoneWagon_Chassis & SM_QRY_StoneWagon_StoneLoad.
 */
UCLASS()
class FPSGAME_API AQuarryStoneWagon : public AActor
{
    GENERATED_BODY()

public:
    AQuarryStoneWagon();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    // Server-side authoritative drive API (called by UQuarryOperationsSubsystem).
    void SetAuthoritativeState(EQuarryWagonPhase InPhase, bool bInLoaded, float InDistanceCm, float InSpeedCmPerSec);
    void SetSupplyBlockState(bool bInBlocked, bool bInNightInvasion, int32 InRemainingRaiders);
    void SetDriverWorker(AActor* InDriver);
    void RefreshDynamicReins();

    EQuarryWagonPhase GetPhase() const { return static_cast<EQuarryWagonPhase>(NetState.Phase); }
    bool IsLoaded() const { return NetState.bLoaded; }
    bool IsSupplyBlocked() const { return NetState.bSupplyBlocked; }
    bool IsNightInvasionBlocking() const { return NetState.bNightInvasion; }
    int32 GetBlockingRaiderCount() const { return int32(NetState.RemainingRaiders); }
    float GetCurrentDistanceCm() const { return VisualDistanceCm; }
    float GetRouteTotalCm() const { return RouteTotalCm; }
    bool IsInTransit() const;

    USceneComponent* GetDriverSeatAnchor() const { return DriverSeatAnchor; }
    void ApplyArtAssets(
        class UStaticMesh* ChassisSM,
        class UStaticMesh* FrontAxleSM,
        class UStaticMesh* WheelSM,
        class UStaticMesh* StoneLoadSM,
        class UStaticMesh* HarnessSM,
        class USkeletalMesh* HorseSK,
        class USkeletalMesh* HorseManeSK,
        UAnimSequence* HorseIdleAnim,
        UAnimSequence* HorseWalkAnim,
        const TArray<USoundBase*>& HoofSounds,
        USoundAttenuation* HoofAtten);

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> WagonRoot;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> ChassisMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> StoneLoadMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> RearFootrestStep;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> RearBenchDeck;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> RearPassengerSeatBox;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RearLeftWheel;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RearRightWheel;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> FrontAxlePivot;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrontAxleMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrontLeftWheel;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FrontRightWheel;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> HorseRoot;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> HorseMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> HorseManeMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> HarnessMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> DriverSeatAnchor;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> ReinLeftRearMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> ReinLeftFrontMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> ReinRightRearMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> ReinRightFrontMesh;

    UPROPERTY(ReplicatedUsing=OnRep_NetState) FQuarryWagonNetState NetState;
    UFUNCTION() void OnRep_NetState();

    UPROPERTY(Replicated) TWeakObjectPtr<AActor> DriverWorker;

    UPROPERTY(Transient) TObjectPtr<UAnimSequence> HorseIdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> HorseWalkClip;
    UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> HoofWalkSounds;
    UPROPERTY(Transient) TObjectPtr<USoundAttenuation> HoofAttenuation;

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TArray<FVector2D> RoutePoints;
    TArray<double> RouteCumulativeCm;
    double RouteTotalCm = 0.0;
    bool bRouteBuilt = false;
    bool bAssetsBound = false;
    bool bHorseWalking = false;
    bool bHasInitialNetSync = false;
    bool bParkedPoseSettled = false;
    bool bLastAppliedReturning = false;
    bool bReinsVisible = false;

    float VisualDistanceCm = 0.f;
    float LastAppliedDistanceCm = -1.f;
    float WheelRollCm = 0.f;
    float CurrentSteerYawDeg = 0.f;
    float CurrentShaftPitchDeg = 0.f;
    float NextHoofSoundAt = 0.f;
    int32 HoofStepIndex = 0;
    bool bWagonRTVisible = true;
    double NextWagonRTCheckAt = -1.;
    double NextVisualResidencyCheckAt = -1.;
    double LastVisualNeededAt = -1.;
    TSharedPtr<FStreamableHandle> VisualLoadHandle;
    void UpdateRayTracingVisibility(bool bForce = false);
    void EnsureVisualPreload();
    void LoadAndApplyLocalAssets();
    void ReleaseVisuals();
    void UpdateVisualResidency(bool bForce = false);

    void EnsureRouteAndTerrain();
    void ApplyRoutePose(float DistanceCm, bool bFacingReturn, float DeltaSeconds);
    void UpdateHorseAnimation(bool bMoving, float SpeedCmPerSec);
    void UpdateDynamicReins();
    void TryPlayHoofSound(float SpeedCmPerSec);
    double SampleGroundZ(const FVector2D& XY) const;
};
