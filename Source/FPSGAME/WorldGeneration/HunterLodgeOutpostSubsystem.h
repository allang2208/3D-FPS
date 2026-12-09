#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "WagonTransferMotion.h"
#include "../NPC/HunterLodgeNpc.h"
#include "HunterLodgeOutpostSubsystem.generated.h"

class ATemperateHillsWorld;
class AFPSWeatherManager;
class ALumberMillTimberWagon;
class AColdSteelDoubleDoor;

/**
 * Authoritative WorldSubsystem driving the Hilltop Hunting Lodge Hunter NPC (AHunterLodgeNpc)
 * in L_ForestPathVillage:
 *  - Daytime (08:30..15:40): patrols woodland glades outside the Hunting Lodge Antler Gate,
 *    draws the official Hunter's Longbow while wildlife prey (Deer Doe / Deer Stag / Fox)
 *    smoothly dithers in, fires a real arrow to fell the prey, walks to the downed carcass,
 *    kneels to harvest it while the corpse dithers out and vanishes.
 *  - Evening commute (15:40): walks down the 90.49 m HunterLodgeSupplyRoute + Lumber Mill
 *    north meadow trail into the Lumber Mill courtyard (arrives ~16:35, ~10 s early), stages
 *    behind the parked ALumberMillTimberWagon rear tailboard, climbs aboard via A_Hunter_BoardRear,
 *    and rides Slot 1 (Y=+28, Yaw=180) of the extended Rear Tailboard Passenger Bench (leaving
 *    Slot 0 free for the Player!).
 *  - Village Tavern overnight (~18:01..06:00): dismounts cleanly via A_Hunter_AlightRear,
 *    walks down the Bay 1<->Bay 2 pedestrian aisle, opens/waits for the Tavern front doors,
 *    and sits overnight on East-Front Table Stool 3 (+348.3, -331.9, Yaw=+77 deg).
 *  - Morning return (06:00 post-raid clear): exits Tavern, holds wagon briefly while boarding
 *    the rear bench, rides back to Lumber Mill, dismounts, and walks uphill home to hunt.
 *  - Grounding: samples walkable WorldStatic + terrain height at every step so capsule boots
 *    contact real surfaces with zero floating and zero mid-air stalling.
 */
UCLASS()
class FPSGAME_API UHunterLodgeOutpostSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()

public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual bool DoesSupportWorldType(EWorldType::Type WorldType) const override;
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;

    // Synchronization hooks invoked by ULumberMillOperationsSubsystem & ATemperateHillsWorld on Authority.
    void OnWagonStartedOutbound(ALumberMillTimberWagon* Wagon, int32 DeliveryDay);
    void OnWagonStartedReturn(ALumberMillTimberWagon* Wagon);
    bool IsHoldingWagonForOutboundBoarding();
    bool IsHoldingWagonForMorningBoarding(int32 CurrentDay, float CurrentHour);
    void OnLumberConvoySettled(int32 DeliveryDay, bool bCatchUp, int32 ScalePct = 100);
    void NotifyOutpostStateChanged(ATemperateHillsWorld* WorldActor);

    AHunterLodgeNpc* GetHunter() const { return Hunter.Get(); }

private:
    static constexpr float HuntStartHour = 8.5f;
    // Dynamic commute deadline anchored to the 16:45 (16.75 h) Timber Wagon departure:
    // computes exact remaining walking distance from Hunter's current forest position to Lumber Mill rear bay
    // at 165 cm/s + 28 s early-arrival safety margin so he can hunt far through the woods and ALWAYS catch the wagon!
    static constexpr float WagonDepartHour = 16.75f;
    static constexpr float CommuteWalkSpeedCmPerSec = 165.0f;
    static constexpr float CommuteSafetyMarginSec = 28.0f;
    static constexpr float AfternoonSweepHour = 14.25f;
    static constexpr float MorningClearHour = 6.0f;
    static constexpr float OutboundHoldTimeoutSec = 16.0f;
    static constexpr float MorningHoldTimeoutSec = 28.0f;

    enum class EHunterStep : uint8
    {
        AtLodgeCampfire = 0,
        WalkingToHuntVantage,
        RaisingBow,
        DrawingBowAndPreyFadeIn,
        HoldingAim,
        ReleasingAndHit,
        WalkingToCorpse,
        HarvestingPrey,
        WalkingToCampfire,
        WalkingToMill,
        WaitingAtMillWagon,
        BoardingAtMill,
        RidingToVillage,
        AlightingAtTavern,
        WalkingIntoTavern,
        SittingInTavern,
        WalkingOutOfTavern,
        BoardingAtTavern,
        RidingToMill,
        AlightingAtMill,
        WalkingToLodge,
    };

    // Dedicated TG_PrePhysics tick registered as prerequisite to AHunterLodgeNpc::PrimaryActorTick
    // so movement always finishes BEFORE BodyMesh / HeadMesh / TG_PostUpdateWork HairStrands -> 0.000 mm Groom lag while walking!
    struct FHunterPrePhysicsTickFunction final : public FTickFunction
    {
        UHunterLodgeOutpostSubsystem* Target = nullptr;
        virtual void ExecuteTick(float DeltaTime, ELevelTick TickType, ENamedThreads::Type CurrentThread, const FGraphEventRef& MyCompletionGraphEvent) override;
        virtual FString DiagnosticMessage() override { return TEXT("UHunterLodgeOutpostSubsystem::PrePhysicsTick"); }
        virtual FName DiagnosticContext(bool bDetailed) override { return FName(TEXT("HunterLodgePrePhysicsTick")); }
    };
    FHunterPrePhysicsTickFunction PrePhysicsTick;
    bool bPrePhysicsTickRegistered = false;
    void EnsurePrePhysicsTickRegistered();
    void UnregisterPrePhysicsTick();
    void TickPrePhysics(float DeltaTime);

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AFPSWeatherManager> Weather;
    TWeakObjectPtr<AHunterLodgeNpc> Hunter;
    TWeakObjectPtr<AColdSteelDoubleDoor> AutoControlledTavernDoor;
    mutable TWeakObjectPtr<AColdSteelDoubleDoor> CachedTavernDoor;
    mutable double NextTavernDoorScanAt = -1.0;

    bool bHunterSpawned = false;
    bool bTavernDoorAutoOpened = false;
    double TavernDoorOpenedAt = -10.0;
    double OutboundHoldStartedAt = -1.0;
    double MorningHoldStartedAt = -1.0;
    int32 TavernArrivalDay = -1;
    int32 CompletedRideDay = -1;
    int32 HuntStationIndex = 0;
    int32 HuntsSinceCampfire = 0;

    EHunterStep Step = EHunterStep::AtLodgeCampfire;
    TArray<FVector> Waypoints;
    int32 WaypointIdx = 0;
    FVector TargetSpot = FVector::ZeroVector;
    float TargetYaw = 0.f;
    float StepTimer = 0.f;
    float ActionStartServerTime = -1.f;
    bool bArrowImpactTriggered = false;
    bool bPreyFadeOutTriggered = false;
    bool bHasCachedCampfirePos = false;
    FVector CachedCampfireStandPos = FVector::ZeroVector;

    FHunterPreyNetState ActivePrey;
    EWagonTransferMode TransferMode = EWagonTransferMode::Seated;
    float TransferStartServerTime = -1.f;
    float TransferTimer = 0.f;

    void ResolveWorldActors();
    void SpawnHunter();
    void DespawnHunter();
    void TickAuthoritySchedule(float DeltaSeconds);
    void SettleDeliveryDayForAllPlayers(int32 DeliveryDay, bool bCatchUp, int32 ScalePct = 100);

    float GetServerNowSec() const;
    double SampleWalkableGroundZ(double WX, double WY, double HintGroundZ) const;
    FVector GroundedActorPos(double WX, double WY, double HintGroundZ = 0.0) const;
    FVector MillLocalToWorld(double LX, double LY, double ZOffset = 88.0) const;

    void ClearPrey();
    double EstimateDistanceToMillBayCm(const FVector& FromWorld) const;
    float ComputeRequiredCommuteDepartHour(const FVector& FromWorld) const;
    int32 PickNextHuntStation(float CurrentHour, bool bWagonAvailable) const;
    void BeginHuntStation(int32 StationIdx);
    void BeginCampfireReturn();
    void BeginCommuteToMill();
    void BeginReturnToLodge();
    void BeginEnterTavern(ALumberMillTimberWagon* Wagon);
    void BeginRetreatIntoTavern();
    void BeginExitTavern(ALumberMillTimberWagon* Wagon);
    void MoveHunterAlongWaypoints(float DeltaSeconds, float SpeedCmPerSec, bool bUseWaypointZ, bool bNarrowPassage = false);

    void ComputeTavernAccessPoints(
        FVector& OutForecourtAisleSouth, FVector& OutForecourtTurn, FVector& OutDoorOuter,
        FVector& OutDoorInner, FVector& OutAisle, FVector& OutSeatPos, float& OutSeatYaw) const;
    FVector ComputeRearWagonStagingSpot(const ALumberMillTimberWagon* Wagon, const FVector& FallbackSpot, float* OutYaw = nullptr) const;
    AColdSteelDoubleDoor* FindTavernFrontDoor() const;
    bool TickTavernDoorForHunter(bool bEntering);
    void CloseAutoControlledTavernDoorIfAny(bool bForce);
};
