#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "WagonTransferMotion.h"
#include "IronMineOperationsSubsystem.generated.h"

class ATemperateHillsWorld;
class AFPSWeatherManager;
class AIronMineWorker;
class AIronMineOreWagon;
class AVillageDefenseSection;
class AColdSteelDoubleDoor;
struct FStreamableHandle;

/**
 * Orchestrates post-repair operations of the restored Redridge Iron Mine in L_ForestPathVillage:
 *  - Spawns 3 distinct iron-mine workers (Role 0 Open-Cut Pit Miner, Role 1 Crusher & Smelter, Role 2 Ore Hauler & Wagon Driver)
 *  - Drives 09:00..18:15 shifts with distinct collision-audited work stations & walking loops (zero clipping/floating)
 *  - On off-duty hours, Roles 0..2 walk indoors into the 2-story Worker Shelter (auto-opening IronMineCampDoor) and rest seated on 1F Mess Hall stools (ZERO invisible vanishing)
 *  - Dispatches the loaded Heavy Iron Ore Wagon at 15:50 along the meandering ~665 m IronMineSupplyRoute
 *    at 360/435/470 cm/s -> arrives at Village Tavern Bay 3 around 18:00 every day (~17:57 / 17:36 / 17:28, 63m before 19:00 raid!)
 *  - Credits daily iron_ore (+ upgraded forged ingots & alloy ores) to Host and ALL connected clients' personal warehouses
 *  - Role 2 dismounts & sits inside the Village Tavern on an unoccupied East-Front table stool overnight until 06:30 morning clear
 *  - Coordinates shared East Gate & Tavern front door across LumberMill, Quarry, WitchHut, and IronMine commuters
 *  - Exposes live Iron Ore Wagon position & supply blockage state for the M-key World Map
 */
UCLASS()
class FPSGAME_API UIronMineOperationsSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()

public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual bool DoesSupportWorldType(EWorldType::Type WorldType) const override;
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void OnWorldBeginPlay(UWorld& InWorld) override;
    virtual void Deinitialize() override;
    virtual ETickableTickType GetTickableTickType() const override { return ETickableTickType::Never; }
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;

    void NotifyIronMineStateChanged(ATemperateHillsWorld* WorldActor);

    bool TryGetActiveWagonMapMarker(FVector2D& OutXY, FString& OutLabel, FString& OutSubtitle) const;
    void GetSupplyRouteStatus(bool& bOutBlocked, bool& bOutNightInvasion, int32& OutRemainingRaiders, FString& OutBlockedReason) const;

    static constexpr int32 DailyBaseIronOreQuota = 40;
    static constexpr float ShiftStartHour = 9.0f;
    static constexpr float DispatchHour = 15.833f;   // 15:50 depart -> 665 m @ 360/435/470 cm/s -> clears Gate ~17:38, arrives Tavern ~17:57 / 17:36 / 17:28 (63m before 19:00 raid!)
    static constexpr float MorningClearHour = 6.50f; // 06:30 return clear (staggered 15 min after Quarry 06:15 & Lumber 06:00)

private:
    enum class EWorkerStep : uint8
    {
        RestingInShelter = 0,
        WalkingToShelter,
        WalkingOutOfShelter,
        WalkingToPrimary,
        WorkingPrimary,
        WalkingToSecondary,
        WorkingSecondary,
        WalkingToWagonBay,
        WalkingToWagonSeat,
        BoardingAtIronMine,
        AlightingAtIronMine,
        DrivingWagon,
        AlightingAtTavern,
        WalkingIntoTavern,
        SittingInTavern,
        WalkingOutOfTavern,
        BoardingAtTavern,
    };

    struct FOpsPrePhysicsTickFunction final : public FTickFunction
    {
        UIronMineOperationsSubsystem* Target = nullptr;
        virtual void ExecuteTick(float DeltaTime, ELevelTick TickType, ENamedThreads::Type CurrentThread, const FGraphEventRef& MyCompletionGraphEvent) override;
        virtual FString DiagnosticMessage() override { return TEXT("UIronMineOperationsSubsystem::PrePhysicsTick"); }
        virtual FName DiagnosticContext(bool bDetailed) override { return FName(TEXT("IronMineOpsPrePhysicsTick")); }
    };
    FOpsPrePhysicsTickFunction PrePhysicsTick;
    bool bPrePhysicsTickRegistered = false;
    void EnsurePrePhysicsTickRegistered();
    void UnregisterPrePhysicsTick();
    void TickPrePhysics(float DeltaTime);

    struct FWorkerPlan
    {
        EWorkerStep Step = EWorkerStep::RestingInShelter;
        TArray<FVector> Waypoints;
        int32 WaypointIdx = 0;
        int32 IndoorWaypointStartIdx = 0;
        float StepTimer = 0.f;
        FVector WorkSpot = FVector::ZeroVector;
        float WorkYaw = 0.f;
        FVector ImpactPoint = FVector::ZeroVector;
        bool bSeatedFromRealBuilding = false;
        bool bRecalibratedOnArrival = false;
        EWagonTransferMode TransferMode = EWagonTransferMode::Seated;
        float TransferStartServerTime = -1.f;
    };

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AFPSWeatherManager> Weather;
    mutable TWeakObjectPtr<AIronMineOreWagon> Wagon;
    TWeakObjectPtr<AIronMineWorker> Workers[3];
    FWorkerPlan Plans[3];
    TSharedPtr<FStreamableHandle> AssetPreload;

    bool bAssetsReady = false;
    bool bOpsSpawned = false;
    bool bSettledInitialDayBaseline = false;
    int32 AssetFailures = 0;
    double NextAssetRetryAt = 0.0;
    int32 ActiveDeliveryDay = -1;
    int32 TavernArrivalDay = -1;
    int32 BlockedNoticeDay = -1;
    float WagonDistanceCm = 0.f;

    TWeakObjectPtr<AVillageDefenseSection> CachedEastGate;
    double NextEastGateScanAt = -1.0;
    TWeakObjectPtr<AVillageDefenseSection> AutoControlledGate;
    bool bGateAutoOpenedForPass = false;

    mutable TWeakObjectPtr<AColdSteelDoubleDoor> CachedTavernDoor;
    mutable double NextTavernDoorScanAt = -1.0;
    TWeakObjectPtr<AColdSteelDoubleDoor> AutoControlledTavernDoor;
    bool bTavernDoorAutoOpened = false;
    double TavernDoorOpenedAt = -1.0;

    mutable TWeakObjectPtr<AActor> CachedIronMineCompound;
    mutable double NextCompoundScanAt = -1.0;
    mutable TWeakObjectPtr<AColdSteelDoubleDoor> CachedShelterDoor;
    mutable double NextShelterDoorScanAt = -1.0;
    TWeakObjectPtr<AColdSteelDoubleDoor> AutoControlledShelterDoor;
    bool bShelterDoorAutoOpened = false;
    double ShelterDoorOpenedAt = -1.0;

    mutable double NextClientWagonScanAt = -1.0;
    double NextClientResolveAt = -1.0;

    void ResolveWorldActors();
    void RequestOpsAssets();
    void SpawnCampOperations();
    void DespawnCampOperations();
    void TickAuthoritySchedule(float DeltaSeconds);
    void TickWagonJourney(float DeltaSeconds, int32 CurrentDay, float CurrentHour, bool bInvasionBlocked, bool bNightRaid, int32 RemainingRaiders);
    void TickWorkerRoutine(int32 RoleIdx, float DeltaSeconds, float CurrentHour, bool bInvasionBlocked);
    void MoveWorkerAlongWaypoints(int32 RoleIdx, float DeltaSeconds, float SpeedCmPerSec, bool bCarryingOre, bool bUseWaypointZ = false);
    void SettleDeliveryDayForAllPlayers(int32 DeliveryDay, bool bCatchUp, int32 ScalePct = 100);
    bool TickEastGateForWagon(AIronMineOreWagon* W, bool bReturning);
    void CloseAutoControlledGateIfAny();
    bool IsAnyOtherSupplyWagonNearGate(const AVillageDefenseSection* Gate) const;
    AColdSteelDoubleDoor* FindTavernFrontDoor() const;
    bool TickTavernDoorForWorker(AIronMineWorker* Worker, bool bEntering);
    void CloseAutoControlledTavernDoorIfAny(bool bForce = false);
    bool IsAnyPlayerNearIronMine(float RadiusCm) const;
    AActor* FindIronMineCompoundActor() const;
    AColdSteelDoubleDoor* FindShelterFrontDoor() const;
    bool TickShelterDoorForWorker(AIronMineWorker* Worker, bool bEntering);
    void CloseAutoControlledShelterDoorIfAny(bool bForce = false);
    bool ComputeShelterAccessPoints(int32 RoleIdx, TArray<FVector>& OutEnterWaypoints, TArray<FVector>& OutExitWaypoints, FVector& OutSeatPos, float& OutSeatYaw) const;
    void ComputeTavernAccessPoints(FVector& OutForecourtTurn, FVector& OutDoorOuter, FVector& OutDoorInner, FVector& OutAisle, FVector& OutSeatPos, float& OutSeatYaw) const;
    void BroadcastSupplyBlockedNotice(bool bNightInvasion, int32 RemainingRaiders);
    const AIronMineOreWagon* ResolveWagonActor() const;
    double SampleGroundZ(double WorldX, double WorldY) const;
    FVector IronMineLocalToWorld(double LocalX, double LocalY, double ZOffset = 0.0) const;
    void ComputeOreStrikePose(double ApproachLX, double ApproachLY, double OreLX, double OreLY,
        FVector& OutWorkSpot, float& OutWorkYaw, FVector& OutImpactPoint) const;
};
