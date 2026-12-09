#include "HunterLodgeOutpostSubsystem.h"
#include "ForestVillageMap.h"
#include "HillsNightRaidSubsystem.h"
#include "HunterLodgeSupplyRoute.h"
#include "IronMineWorkerActor.h"
#include "LumberMillOperationsSubsystem.h"
#include "LumberMillTimberWagon.h"
#include "LumberMillWorkerActor.h"
#include "QuarryWorkerActor.h"
#include "TemperateHillsWorld.h"
#include "VillageOutpostUpgrades.h"
#include "WitchHutSupplyFootpath.h"
#include "../Building/ColdSteelDoubleDoor.h"
#include "../FPSWeatherManager.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../NPC/WitchHutResearcher.h"
#include "../Tasks/LumberMillQuestTypes.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

namespace HunterOutpostConst
{
    struct FHuntingStation
    {
        FVector2D VantageXY;
        FVector2D PreyXY;
        EHunterPreySpecies Species;
        int32 NearestTrailKnotIdx; // Index in HunterLodgeSupplyRoute::TrailKnotsCm (0..23)
    };

    // Home rest/staging hub inside the spacious R3 Hunting Lodge courtyard (in front of cabin porch steps, clear of gate & props).
    inline const FVector2D CampfireStandXY(23480.0, 10020.0);
    inline constexpr float CampfireStandYaw = 195.f;

    // Mandatory Antler Gate Arch choke waypoints so Hunter NEVER walks through perimeter fence panels!
    inline const FVector2D GateInnerXY(23140.0, 10220.0);
    inline const FVector2D GateCenterXY(22955.0, 10300.0);
    inline const FVector2D GateOuterXY(22730.0, 10440.0);

    // 8 UE-raycast-verified wide-range woodland hunting glades spanning 14.2 m .. 55.9 m from the Hunting Lodge
    // across knots 4..20 of HunterLodgeSupplyRoute (clear LOS, clear walk, gentle slope <=13 deg, |dZ|<=84 cm).
    inline const FHuntingStation HuntStations[] = {
        // 0: Upper east pine edge glade (14.2 m from Lodge, DeerDoe, 8.3 m shot, dZ=+2.1 cm, knot 20)
        { { 22500.0, 10982.0 }, { 23241.0, 11356.0 }, EHunterPreySpecies::DeerDoe,  20 },
        // 1: North-west ridge bend clearing (22.4 m from Lodge, DeerStag, 8.9 m shot, dZ=+15.2 cm, knot 18)
        { { 21933.0, 11593.0 }, { 22400.0, 12351.0 }, EHunterPreySpecies::DeerStag, 18 },
        // 2: Mid-upper woodland saddle (27.5 m from Lodge, Fox, 8.7 m shot, dZ=-34.6 cm, knot 16)
        { { 21064.0, 11095.0 }, { 21028.0, 11964.0 }, EHunterPreySpecies::Fox,      16 },
        // 3: Deep central pine slope clearing (33.1 m from Lodge, DeerStag, 8.3 m shot, dZ=+84.1 cm, knot 10)
        { { 20680.0,  8688.0 }, { 21508.0,  8643.0 }, EHunterPreySpecies::DeerStag, 10 },
        // 4: Mid-lower forest terrace margin (40.1 m from Lodge, DeerDoe, 8.7 m shot, dZ=+78.3 cm, knot 8)
        { { 20281.0,  7977.0 }, { 21126.0,  8182.0 }, EHunterPreySpecies::DeerDoe,   8 },
        // 5: Lower ridge stream-side glade (48.6 m from Lodge, Fox, 8.7 m shot, dZ=-3.1 cm, knot 6)
        { { 19546.0,  7543.0 }, { 20325.0,  7155.0 }, EHunterPreySpecies::Fox,       6 },
        // 6: Far lower woods approaching Mill trail (55.9 m from Lodge, DeerStag, 9.2 m shot, dZ=+26.7 cm, knot 4)
        { { 18737.0,  7489.0 }, { 19580.0,  7850.0 }, EHunterPreySpecies::DeerStag,  4 },
        // 7: South-west ridge spur overlooking clearing (15.1 m from Lodge, DeerDoe, 8.7 m shot, dZ=-39.6 cm, knot 20)
        { { 22278.0, 10781.0 }, { 22213.0,  9913.0 }, EHunterPreySpecies::DeerDoe,  20 },
    };

    // Exact shared north-meadow link from Lumber Mill NE junction (17210, 7665) through the
    // 5.6 m Grand Timber Gateway Arch (15400, 7420) into Lumber Mill courtyard (15400, 7050).
    // Synced 1:1 with WitchHutSupplyFootpath::FootpathKnotsCm[27..31].
    inline const FVector2D JunctionToMillCourtyardXY[] = {
        { 16738.1, 7849.3 },
        { 16251.0, 7879.6 },
        { 15765.8, 7822.0 },
        { 15420.0, 7640.0 },
        { 15400.0, 7050.0 },
    };

    inline constexpr float BowRaiseSec = 0.55f;
    inline constexpr float BowDrawSec = 1.80f;
    inline constexpr float BowHoldSec = 0.85f;
    inline constexpr float BowReleaseSec = 0.68f;
    inline constexpr float ArrowImpactDelaySec = 0.22f;
    inline constexpr float PreyDeathDurationSec = 2.35f;
    inline constexpr float HarvestDurationSec = 2.40f;
    inline constexpr float HarvestFadeOutTriggerSec = 0.72f;
    inline constexpr float CampfireRestSec = 10.0f;
}

bool UHunterLodgeOutpostSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    return Super::ShouldCreateSubsystem(Outer) && ForestVillageMap::Is(Cast<UWorld>(Outer));
}

bool UHunterLodgeOutpostSubsystem::DoesSupportWorldType(EWorldType::Type WorldType) const
{
    return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UHunterLodgeOutpostSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UHunterLodgeOutpostSubsystem, STATGROUP_Tickables);
}

void UHunterLodgeOutpostSubsystem::FHunterPrePhysicsTickFunction::ExecuteTick(
    float DeltaTime, ELevelTick TickType, ENamedThreads::Type CurrentThread, const FGraphEventRef& MyCompletionGraphEvent)
{
    if (Target && IsValid(Target) && TickType != LEVELTICK_ViewportsOnly)
    {
        UWorld* World = Target->GetWorld();
        if (World && !World->bIsTearingDown)
        {
            Target->TickPrePhysics(DeltaTime);
        }
    }
}

void UHunterLodgeOutpostSubsystem::EnsurePrePhysicsTickRegistered()
{
    if (bPrePhysicsTickRegistered) return;
    UWorld* World = GetWorld();
    if (!World || !World->PersistentLevel) return;
    PrePhysicsTick.Target = this;
    PrePhysicsTick.bCanEverTick = true;
    PrePhysicsTick.bStartWithTickEnabled = true;
    PrePhysicsTick.bTickEvenWhenPaused = false;
    PrePhysicsTick.TickGroup = TG_PrePhysics;
    PrePhysicsTick.EndTickGroup = TG_PrePhysics;
    PrePhysicsTick.RegisterTickFunction(World->PersistentLevel);
    bPrePhysicsTickRegistered = true;
}

void UHunterLodgeOutpostSubsystem::UnregisterPrePhysicsTick()
{
    if (!bPrePhysicsTickRegistered) return;
    if (AHunterLodgeNpc* H = Hunter.Get())
    {
        H->PrimaryActorTick.RemovePrerequisite(this, PrePhysicsTick);
    }
    PrePhysicsTick.UnRegisterTickFunction();
    PrePhysicsTick.Target = nullptr;
    bPrePhysicsTickRegistered = false;
}

void UHunterLodgeOutpostSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
}

void UHunterLodgeOutpostSubsystem::Deinitialize()
{
    DespawnHunter();
    UnregisterPrePhysicsTick();
    Super::Deinitialize();
}

float UHunterLodgeOutpostSubsystem::GetServerNowSec() const
{
    if (const UWorld* World = GetWorld())
    {
        if (const AGameStateBase* GS = World->GetGameState())
        {
            return float(GS->GetServerWorldTimeSeconds());
        }
        return float(World->GetTimeSeconds());
    }
    return 0.f;
}

void UHunterLodgeOutpostSubsystem::ResolveWorldActors()
{
    UWorld* World = GetWorld();
    if (!World) return;
    if (!Hills.IsValid())
    {
        for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
        {
            if (It->IsForestVillage())
            {
                Hills = *It;
                break;
            }
        }
    }
    if (!Weather.IsValid())
    {
        for (TActorIterator<AFPSWeatherManager> It(World); It; ++It)
        {
            Weather = *It;
            break;
        }
    }
}

double UHunterLodgeOutpostSubsystem::SampleWalkableGroundZ(double WX, double WY, double HintGroundZ) const
{
    const double TerrainZ = Hills.IsValid() ? Hills->Height(WX, WY) : HintGroundZ;
    const UWorld* World = GetWorld();
    if (!World) return TerrainZ;

    const double TopZ = FMath::Max(TerrainZ, HintGroundZ) + 125.0;
    const double BotZ = TerrainZ - 65.0;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(HunterGroundSample), false);
    if (const AHunterLodgeNpc* H = Hunter.Get())
    {
        Params.AddIgnoredActor(H);
    }
    FHitResult Hit;
    if (World->LineTraceSingleByChannel(Hit, FVector(WX, WY, TopZ), FVector(WX, WY, BotZ), ECC_WorldStatic, Params))
    {
        if (Hit.ImpactNormal.Z >= 0.65f && Hit.ImpactPoint.Z >= TerrainZ - 20.0 && Hit.ImpactPoint.Z <= TerrainZ + 115.0)
        {
            return double(Hit.ImpactPoint.Z);
        }
    }
    return TerrainZ;
}

FVector UHunterLodgeOutpostSubsystem::GroundedActorPos(double WX, double WY, double HintGroundZ) const
{
    const double GroundZ = SampleWalkableGroundZ(WX, WY, HintGroundZ);
    return FVector(WX, WY, GroundZ + double(AHunterLodgeNpc::CapsuleHalfHeightCm));
}

FVector UHunterLodgeOutpostSubsystem::MillLocalToWorld(double LX, double LY, double ZOffset) const
{
    const double WX = LumberMillQuest::CompoundOrigin.X + LX;
    const double WY = LumberMillQuest::CompoundOrigin.Y + LY;
    const double GroundZ = SampleWalkableGroundZ(WX, WY, LumberMillQuest::CompoundOrigin.Z);
    return FVector(WX, WY, GroundZ + ZOffset);
}

void UHunterLodgeOutpostSubsystem::SpawnHunter()
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client || bHunterSpawned || !Hills.IsValid()) return;

    const FVector SpawnLoc = GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
    FActorSpawnParameters Params;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    AHunterLodgeNpc* NewHunter = World->SpawnActor<AHunterLodgeNpc>(
        AHunterLodgeNpc::StaticClass(), SpawnLoc, FRotator(0.f, HunterOutpostConst::CampfireStandYaw, 0.f), Params);
    if (!NewHunter) return;

    Hunter = NewHunter;
    if (bPrePhysicsTickRegistered)
    {
        NewHunter->PrimaryActorTick.AddPrerequisite(this, PrePhysicsTick);
    }
    bHunterSpawned = true;
    Step = EHunterStep::AtLodgeCampfire;
    StepTimer = 2.0f;
    HuntStationIndex = 0;
    HuntsSinceCampfire = 0;
    Waypoints.Reset();
    WaypointIdx = 0;
    OutboundHoldStartedAt = -1.0;
    MorningHoldStartedAt = -1.0;
    ClearPrey();
    UE_LOG(LogTemp, Display, TEXT("HUNTER_OUTPOST Hilltop Hunter spawned at Hunting Lodge (%.1f, %.1f, %.1f)"),
        SpawnLoc.X, SpawnLoc.Y, SpawnLoc.Z);
}

void UHunterLodgeOutpostSubsystem::DespawnHunter()
{
    CloseAutoControlledTavernDoorIfAny(true);
    if (UWorld* World = GetWorld())
    {
        if (auto* LumberOps = World->GetSubsystem<ULumberMillOperationsSubsystem>())
        {
            if (ALumberMillTimberWagon* W = LumberOps->GetActiveWagon())
            {
                if (W->GetRearPassengerWorker() == Hunter.Get())
                {
                    W->SetRearPassengerWorker(nullptr);
                }
                W->SetRearSeatReservedForHunter(false);
            }
        }
    }
    if (AHunterLodgeNpc* H = Hunter.Get())
    {
        if (bPrePhysicsTickRegistered)
        {
            H->PrimaryActorTick.RemovePrerequisite(this, PrePhysicsTick);
        }
        H->Destroy();
    }
    Hunter.Reset();
    bHunterSpawned = false;
    Step = EHunterStep::AtLodgeCampfire;
    Waypoints.Reset();
    WaypointIdx = 0;
    OutboundHoldStartedAt = -1.0;
    MorningHoldStartedAt = -1.0;
    TavernArrivalDay = -1;
    CompletedRideDay = -1;
}

void UHunterLodgeOutpostSubsystem::ClearPrey()
{
    ActivePrey = FHunterPreyNetState{};
    ActivePrey.Stage = static_cast<uint8>(EHunterPreyStage::Hidden);
    bArrowImpactTriggered = false;
    bPreyFadeOutTriggered = false;
    if (AHunterLodgeNpc* H = Hunter.Get())
    {
        H->SetServerPreyState(ActivePrey);
    }
}

void UHunterLodgeOutpostSubsystem::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client) return;
    EnsurePrePhysicsTickRegistered();
}

void UHunterLodgeOutpostSubsystem::TickPrePhysics(float DeltaTime)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client) return;

    ResolveWorldActors();
    if (!Hills.IsValid() || !Hills->bSurfaceReady) return;

    if (!bHunterSpawned || !Hunter.IsValid())
    {
        bHunterSpawned = false;
        SpawnHunter();
        if (!bHunterSpawned) return;
    }

    TickAuthoritySchedule(FMath::Clamp(DeltaTime, 0.f, 0.25f));
}

void UHunterLodgeOutpostSubsystem::ComputeTavernAccessPoints(
    FVector& OutForecourtAisleSouth, FVector& OutForecourtTurn, FVector& OutDoorOuter,
    FVector& OutDoorInner, FVector& OutAisle, FVector& OutSeatPos, float& OutSeatYaw) const
{
    if (Hills.IsValid())
    {
        if (AActor* Tavern = Hills->GetStreamedTavern())
        {
            const FTransform Tf = Tavern->GetActorTransform();
            const bool bRepaired = Hills->IsTavernRepaired();
            // Bay 1<->Bay 2 pedestrian aisle (+475 X) routes cleanly north from behind Bay 1 (-1420 Y)
            // straight to the Tavern apron (-650 Y) without crossing any wagon or draft horse!
            const FVector AisleSouthL(475.0, -1420.0, 88.0);
            const FVector TurnL(475.0, -650.0, 88.0);
            const FVector DoorOutL(0.0, -585.0, 88.0);
            const FVector DoorInL(0.0, -315.0, 88.0);
            // Dedicated UNOCCUPIED East-Front Table Stool 3 (HillsTavernInterior.cpp line 162:
            // Center=(367,-251), Angle=257 deg, R=83, FloorZ=-1.3 -> (+348.33, -331.87), ActorZ=-1.3+87.7=+86.4, Yaw=+77 deg!).
            // Clear of IronMine Driver at Stool 2 (+289.7, -230.3) and all 3 Center Table occupants!
            const FVector AisleL = bRepaired ? FVector(215.0, -335.0, 88.0) : FVector(120.0, -325.0, 88.0);
            const FVector SeatL = bRepaired ? FVector(348.33, -331.87, 86.4) : FVector(245.0, -325.0, 86.4);
            const double LocalYaw = bRepaired ? 77.0 : 65.0;

            OutForecourtAisleSouth = Tf.TransformPosition(AisleSouthL);
            OutForecourtTurn = Tf.TransformPosition(TurnL);
            OutDoorOuter = Tf.TransformPosition(DoorOutL);
            OutDoorInner = Tf.TransformPosition(DoorInL);
            OutAisle = Tf.TransformPosition(AisleL);
            OutSeatPos = Tf.TransformPosition(SeatL);
            OutSeatYaw = FRotator::NormalizeAxis(float(Tf.GetRotation().Rotator().Yaw + LocalYaw));
            return;
        }
    }

    const auto& Village = Hills->GetVillageSite();
    auto VPt = [&](double VX, double VY, double ZOff)
    {
        const FVector2D W = Village.World(VX, VY);
        const double Z = SampleWalkableGroundZ(W.X, W.Y, 0.0);
        return FVector(W.X, W.Y, Z + ZOff);
    };
    OutForecourtAisleSouth = VPt(-780.0, 1495.0, 88.0);
    OutForecourtTurn = VPt(-772.0, 2264.0, 88.0);
    OutDoorOuter = VPt(-1235.0, 2365.0, 88.0);
    OutDoorInner = VPt(-1215.0, 2635.0, 88.0);
    OutAisle = VPt(-1000.0, 2615.0, 88.0);
    OutSeatPos = VPt(-870.0, 2620.0, 86.4);
    OutSeatYaw = 77.f;
}

FVector UHunterLodgeOutpostSubsystem::ComputeRearWagonStagingSpot(
    const ALumberMillTimberWagon* Wagon, const FVector& FallbackSpot, float* OutYaw) const
{
    if (!IsValid(Wagon))
    {
        if (OutYaw) *OutYaw = 90.f;
        return FallbackSpot;
    }
    const FVector StageXY = WagonTransfer::ComputeRearGroundStagingXYWorld(Wagon, WagonTransfer::RearSeatYCm);
    const double GroundZ = SampleWalkableGroundZ(StageXY.X, StageXY.Y, Wagon->GetActorLocation().Z);
    FVector StageLoc;
    FRotator StageRot;
    WagonTransfer::ComputeRearGroundStagingPose(Wagon, GroundZ, StageLoc, StageRot, true, WagonTransfer::RearSeatYCm);
    if (OutYaw) *OutYaw = StageRot.Yaw;
    return StageLoc;
}

AColdSteelDoubleDoor* UHunterLodgeOutpostSubsystem::FindTavernFrontDoor() const
{
    UWorld* World = GetWorld();
    if (!World || !Hills.IsValid()) return nullptr;
    if (AColdSteelDoubleDoor* Cached = CachedTavernDoor.Get())
    {
        if (!Cached->IsActorBeingDestroyed() && Cached->IsRepairAvailable()) return Cached;
        CachedTavernDoor.Reset();
    }
    const double Now = World->GetTimeSeconds();
    if (Now < NextTavernDoorScanAt) return nullptr;
    NextTavernDoorScanAt = Now + 1.0;

    AActor* Tavern = Hills->GetStreamedTavern();
    if (!IsValid(Tavern)) return nullptr;
    const FVector ExpectedLoc = Tavern->GetActorTransform().TransformPosition(FVector(0.0, -427.0, 0.0));
    AColdSteelDoubleDoor* Best = nullptr;
    double BestDistSq = FMath::Square(260.0);
    for (TActorIterator<AColdSteelDoubleDoor> It(World); It; ++It)
    {
        AColdSteelDoubleDoor* Door = *It;
        if (!IsValid(Door) || Door->IsActorBeingDestroyed() || !Door->IsRepairAvailable()) continue;
        const double DSq = FVector::DistSquared2D(Door->GetActorLocation(), ExpectedLoc);
        if (DSq < BestDistSq)
        {
            BestDistSq = DSq;
            Best = Door;
        }
    }
    CachedTavernDoor = Best;
    return Best;
}

void UHunterLodgeOutpostSubsystem::CloseAutoControlledTavernDoorIfAny(bool bForce)
{
    if (!bTavernDoorAutoOpened) return;
    UWorld* World = GetWorld();
    AColdSteelDoubleDoor* Door = AutoControlledTavernDoor.Get();
    if (!IsValid(Door))
    {
        bTavernDoorAutoOpened = false;
        AutoControlledTavernDoor.Reset();
        return;
    }

    if (!bForce && World)
    {
        const FVector DoorLoc = Door->GetActorLocation();
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            const APlayerController* PC = It->Get();
            const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
            if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), DoorLoc) < FMath::Square(190.0))
            {
                return;
            }
        }
        for (TActorIterator<ALumberMillWorker> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0)) return;
        }
        for (TActorIterator<AQuarryWorker> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0)) return;
        }
        for (TActorIterator<AIronMineWorker> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0)) return;
        }
        for (TActorIterator<AWitchHutResearcher> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0)) return;
        }
    }

    Door->SetDoorOpenAuto(false, 1.f, !bForce);
    bTavernDoorAutoOpened = false;
    AutoControlledTavernDoor.Reset();
}

bool UHunterLodgeOutpostSubsystem::TickTavernDoorForHunter(bool bEntering)
{
    UWorld* World = GetWorld();
    AHunterLodgeNpc* H = Hunter.Get();
    if (!World || !IsValid(H)) return false;

    AColdSteelDoubleDoor* Door = AutoControlledTavernDoor.Get();
    if (!IsValid(Door)) Door = FindTavernFrontDoor();
    if (!IsValid(Door)) return false;

    const FVector Local = Door->GetActorTransform().InverseTransformPosition(H->GetActorLocation());
    const float TravelSign = bEntering ? 1.f : -1.f;
    const float SignedAlong = float(Local.X) * TravelSign;
    const float Lateral = FMath::Abs(float(Local.Y));
    const double Now = World->GetTimeSeconds();

    if (SignedAlong >= -220.f && SignedAlong <= 155.f && Lateral <= 170.f)
    {
        if (!Door->IsWindowOpen())
        {
            if (Door->SetDoorOpenAuto(true, TravelSign, true))
            {
                AutoControlledTavernDoor = Door;
                bTavernDoorAutoOpened = true;
                TavernDoorOpenedAt = Now;
            }
        }
        const bool bDoorStillSwinging = !Door->IsDoorSwingClear() || (bTavernDoorAutoOpened && (Now - TavernDoorOpenedAt) < 0.68);
        if (bDoorStillSwinging && SignedAlong >= -155.f && SignedAlong <= 30.f)
        {
            const FVector LookDir = (Door->GetActorLocation() - H->GetActorLocation()).GetSafeNormal2D();
            if (!LookDir.IsNearlyZero())
            {
                H->SetActorRotation(FRotator(0.f, FMath::RadiansToDegrees(FMath::Atan2(LookDir.Y, LookDir.X)), 0.f));
            }
            H->SetServerPresentation(EHunterNpcAnimState::Idle, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, -1.f, true);
            return true;
        }
        return false;
    }

    if (bTavernDoorAutoOpened && (SignedAlong > 165.f || FVector::DistSquared2D(H->GetActorLocation(), Door->GetActorLocation()) > FMath::Square(260.0)))
    {
        CloseAutoControlledTavernDoorIfAny(false);
    }
    return false;
}

void UHunterLodgeOutpostSubsystem::MoveHunterAlongWaypoints(float DeltaSeconds, float SpeedCmPerSec, bool bUseWaypointZ, bool bNarrowPassage)
{
    AHunterLodgeNpc* H = Hunter.Get();
    if (!IsValid(H) || WaypointIdx >= Waypoints.Num()) return;

    const FVector Current = H->GetActorLocation();
    const FVector Target = Waypoints[WaypointIdx];
    FVector Delta = Target - Current;
    Delta.Z = 0.0;
    const double Dist2D = Delta.Size();
    if (Dist2D <= 18.0)
    {
        ++WaypointIdx;
        return;
    }

    const float Tempo = Hills.IsValid()
        ? VillageOutpostUpgrades::WorkerActionRateScale(Hills->GetOutpostUpgradeRanksExt(), VillageOutpostUpgrades::EOutpost::HunterLodge)
        : 1.f;
    const float EffectiveSpeed = SpeedCmPerSec * Tempo;
    const double StepDist = FMath::Min(Dist2D, double(EffectiveSpeed) * double(DeltaSeconds));
    const FVector Dir = Delta / Dist2D;
    const FVector NextXY = Current + Dir * StepDist;

    double NextZ = Current.Z;
    if (bUseWaypointZ)
    {
        const double AlphaZ = FMath::Clamp(StepDist / FMath::Max(1.0, Dist2D), 0.0, 1.0);
        NextZ = FMath::Lerp(Current.Z, Target.Z, AlphaZ);
    }
    else
    {
        const double HintGround = Current.Z - double(AHunterLodgeNpc::CapsuleHalfHeightCm);
        const double GroundZ = SampleWalkableGroundZ(NextXY.X, NextXY.Y, HintGround);
        NextZ = GroundZ + double(AHunterLodgeNpc::CapsuleHalfHeightCm);
    }

    const FRotator GoalRot(0.f, FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X)), 0.f);
    const FRotator NewRot = FMath::RInterpTo(H->GetActorRotation(), GoalRot, DeltaSeconds, 7.5f);
    H->SetActorLocationAndRotation(FVector(NextXY.X, NextXY.Y, NextZ), NewRot);
    H->SetServerPresentation(EHunterNpcAnimState::Walk, EffectiveSpeed, nullptr, EWagonTransferMode::Seated, -1.f, -1.f, bNarrowPassage);
}

double UHunterLodgeOutpostSubsystem::EstimateDistanceToMillBayCm(const FVector& FromWorld) const
{
    constexpr int32 NumKnots = int32(UE_ARRAY_COUNT(HunterLodgeSupplyRoute::TrailKnotsCm));
    const FVector2D CurXY(FromWorld.X, FromWorld.Y);
    double TotalCm = 0.0;
    int32 StartKnot = NumKnots - 3; // Knot 21 outside Antler Gate

    if (HunterLodgeSupplyRoute::IsInsideTerracePad2D(CurXY.X, CurXY.Y, 40.0))
    {
        TotalCm += FVector2D::Distance(CurXY, HunterOutpostConst::GateCenterXY);
        TotalCm += FVector2D::Distance(HunterOutpostConst::GateCenterXY, HunterLodgeSupplyRoute::TrailKnotsCm[StartKnot]);
    }
    else
    {
        double BestSq = TNumericLimits<double>::Max();
        for (int32 K = 0; K <= NumKnots - 3; ++K)
        {
            const double D2 = FVector2D::DistSquared(CurXY, HunterLodgeSupplyRoute::TrailKnotsCm[K]);
            if (D2 < BestSq) { BestSq = D2; StartKnot = K; }
        }
        TotalCm += FMath::Sqrt(BestSq);
    }

    for (int32 K = StartKnot; K > 0; --K)
    {
        TotalCm += FVector2D::Distance(HunterLodgeSupplyRoute::TrailKnotsCm[K], HunterLodgeSupplyRoute::TrailKnotsCm[K - 1]);
    }

    FVector2D Prev = HunterLodgeSupplyRoute::TrailKnotsCm[0];
    for (const FVector2D& Pt : HunterOutpostConst::JunctionToMillCourtyardXY)
    {
        TotalCm += FVector2D::Distance(Prev, Pt);
        Prev = Pt;
    }

    // Lumber Mill East courtyard lane -> rear tailboard staging behind parked Timber Wagon (~15.5 m)
    TotalCm += 1550.0;
    return TotalCm;
}

float UHunterLodgeOutpostSubsystem::ComputeRequiredCommuteDepartHour(const FVector& FromWorld) const
{
    const double DistCm = EstimateDistanceToMillBayCm(FromWorld);
    const double NeedSec = (DistCm / double(CommuteWalkSpeedCmPerSec)) + double(CommuteSafetyMarginSec);
    const double RealSecPerDay = Weather.IsValid() ? FMath::Max(240.0, double(Weather->RealSecondsPerGameDay)) : 2160.0;
    const double RealSecPerHour = RealSecPerDay / 24.0;
    const float NeedHours = float(NeedSec / RealSecPerHour);
    return FMath::Clamp(WagonDepartHour - NeedHours, 15.00f, 16.40f);
}

int32 UHunterLodgeOutpostSubsystem::PickNextHuntStation(float CurrentHour, bool bWagonAvailable) const
{
    constexpr int32 NumStations = int32(UE_ARRAY_COUNT(HunterOutpostConst::HuntStations));
    if (bWagonAvailable && CurrentHour >= AfternoonSweepHour)
    {
        // Afternoon sweep: progressively hunt lower-ridge woodland stations (33..56 m from Lodge) closer to Lumber Mill!
        const int32 CurKnot = HunterOutpostConst::HuntStations[FMath::Clamp(HuntStationIndex, 0, NumStations - 1)].NearestTrailKnotIdx;
        int32 BestIdx = -1;
        int32 BestKnot = -1;
        for (int32 I = 0; I < NumStations; ++I)
        {
            const int32 K = HunterOutpostConst::HuntStations[I].NearestTrailKnotIdx;
            if (K < CurKnot && K > BestKnot)
            {
                BestKnot = K;
                BestIdx = I;
            }
        }
        if (BestIdx >= 0) return BestIdx;
        // Already at lowest ridge glade -> oscillate cleanly among lower woods stations 3..6
        return (HuntStationIndex >= 3 && HuntStationIndex < 6) ? (HuntStationIndex + 1) : 3;
    }
    return (HuntStationIndex + 1) % NumStations;
}

void UHunterLodgeOutpostSubsystem::BeginHuntStation(int32 StationIdx)
{
    ClearPrey();
    AHunterLodgeNpc* H = Hunter.Get();
    constexpr int32 NumStations = int32(UE_ARRAY_COUNT(HunterOutpostConst::HuntStations));
    HuntStationIndex = ((StationIdx % NumStations) + NumStations) % NumStations;
    const auto& St = HunterOutpostConst::HuntStations[HuntStationIndex];

    Waypoints.Reset();
    WaypointIdx = 0;

    constexpr int32 NumKnots = int32(UE_ARRAY_COUNT(HunterLodgeSupplyRoute::TrailKnotsCm));
    const int32 MaxTrailK = NumKnots - 3; // Knot 21 outside Antler Gate
    const int32 DstK = FMath::Clamp(St.NearestTrailKnotIdx, 0, MaxTrailK);
    const FVector Cur = IsValid(H) ? H->GetActorLocation() : GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);

    int32 CurK = MaxTrailK;
    if (HunterLodgeSupplyRoute::IsInsideTerracePad2D(Cur.X, Cur.Y, 40.0))
    {
        // Always exit the fenced Hunting Lodge terrace cleanly through the 4.7 m Antler Gate Arch!
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateInnerXY.X, HunterOutpostConst::GateInnerXY.Y, 1970.0));
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateCenterXY.X, HunterOutpostConst::GateCenterXY.Y, 1970.0));
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateOuterXY.X, HunterOutpostConst::GateOuterXY.Y, 1965.0));
        CurK = MaxTrailK;
    }
    else
    {
        // Join cleared forest ridge trail at nearest knot (0..21) so long-range woodland hops avoid tree trunks!
        double BestSq = TNumericLimits<double>::Max();
        for (int32 K = 0; K <= MaxTrailK; ++K)
        {
            const FVector2D& Kt = HunterLodgeSupplyRoute::TrailKnotsCm[K];
            const double D2 = FVector2D::DistSquared(FVector2D(Cur.X, Cur.Y), Kt);
            if (D2 < BestSq) { BestSq = D2; CurK = K; }
        }
    }

    if (CurK != DstK)
    {
        const int32 DirK = (DstK >= CurK) ? 1 : -1;
        for (int32 K = CurK; ; K += DirK)
        {
            const FVector2D& Kt = HunterLodgeSupplyRoute::TrailKnotsCm[K];
            Waypoints.Add(GroundedActorPos(Kt.X, Kt.Y, 1550.0));
            if (K == DstK) break;
        }
    }
    else if (!HunterLodgeSupplyRoute::IsInsideTerracePad2D(Cur.X, Cur.Y, 40.0))
    {
        const FVector2D& Kt = HunterLodgeSupplyRoute::TrailKnotsCm[DstK];
        Waypoints.Add(GroundedActorPos(Kt.X, Kt.Y, 1550.0));
    }

    const FVector VantagePos = GroundedActorPos(St.VantageXY.X, St.VantageXY.Y, 1550.0);
    Waypoints.Add(VantagePos);
    TargetSpot = VantagePos;
    const FVector2D ToPrey = (St.PreyXY - St.VantageXY).GetSafeNormal();
    TargetYaw = FMath::RadiansToDegrees(FMath::Atan2(ToPrey.Y, ToPrey.X));
    Step = EHunterStep::WalkingToHuntVantage;
}

void UHunterLodgeOutpostSubsystem::BeginCampfireReturn()
{
    ClearPrey();
    AHunterLodgeNpc* H = Hunter.Get();
    Waypoints.Reset();
    WaypointIdx = 0;

    const FVector Cur = IsValid(H) ? H->GetActorLocation() : GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
    if (!HunterLodgeSupplyRoute::IsInsideTerracePad2D(Cur.X, Cur.Y, -30.0))
    {
        // Follow full cleared forest ridge trail (0..21) uphill cleanly back to the Antler Gate Arch!
        constexpr int32 NumKnots = int32(UE_ARRAY_COUNT(HunterLodgeSupplyRoute::TrailKnotsCm));
        const int32 MaxTrailK = NumKnots - 3;
        int32 StartK = MaxTrailK;
        double BestSq = TNumericLimits<double>::Max();
        for (int32 K = 0; K <= MaxTrailK; ++K)
        {
            const double D2 = FVector2D::DistSquared(FVector2D(Cur.X, Cur.Y), HunterLodgeSupplyRoute::TrailKnotsCm[K]);
            if (D2 < BestSq) { BestSq = D2; StartK = K; }
        }
        for (int32 K = StartK; K <= MaxTrailK; ++K)
        {
            const FVector2D& Kt = HunterLodgeSupplyRoute::TrailKnotsCm[K];
            Waypoints.Add(GroundedActorPos(Kt.X, Kt.Y, 1550.0));
        }
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateOuterXY.X, HunterOutpostConst::GateOuterXY.Y, 1965.0));
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateCenterXY.X, HunterOutpostConst::GateCenterXY.Y, 1970.0));
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateInnerXY.X, HunterOutpostConst::GateInnerXY.Y, 1970.0));
    }

    const FVector CampPos = GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
    Waypoints.Add(CampPos);
    TargetSpot = CampPos;
    TargetYaw = HunterOutpostConst::CampfireStandYaw;
    Step = EHunterStep::WalkingToCampfire;
}

void UHunterLodgeOutpostSubsystem::BeginCommuteToMill()
{
    ClearPrey();
    AHunterLodgeNpc* H = Hunter.Get();
    Waypoints.Reset();
    WaypointIdx = 0;

    const FVector Cur = IsValid(H) ? H->GetActorLocation() : GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
    constexpr int32 NumKnots = int32(UE_ARRAY_COUNT(HunterLodgeSupplyRoute::TrailKnotsCm));
    int32 StartKnot = NumKnots - 2; // Knot 22 = Gate Arch

    if (HunterLodgeSupplyRoute::IsInsideTerracePad2D(Cur.X, Cur.Y, 40.0))
    {
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateInnerXY.X, HunterOutpostConst::GateInnerXY.Y, 1970.0));
        Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateCenterXY.X, HunterOutpostConst::GateCenterXY.Y, 1970.0));
        StartKnot = NumKnots - 3; // Knot 21 outside gate
    }
    else
    {
        // Join the 90.49 m road at the nearest downhill knot so Hunter never backtracks uphill!
        double BestSq = TNumericLimits<double>::Max();
        for (int32 K = 0; K <= NumKnots - 3; ++K)
        {
            const double D2 = FVector2D::DistSquared(FVector2D(Cur.X, Cur.Y), HunterLodgeSupplyRoute::TrailKnotsCm[K]);
            if (D2 < BestSq) { BestSq = D2; StartKnot = K; }
        }
    }

    // Walk downhill along the 90.49 m HunterLodgeSupplyRoute (StartKnot -> 0 at Lumber Mill NE junction 17210, 7665)
    for (int32 K = StartKnot; K >= 0; --K)
    {
        const FVector2D& Pt = HunterLodgeSupplyRoute::TrailKnotsCm[K];
        Waypoints.Add(GroundedActorPos(Pt.X, Pt.Y, 1500.0));
    }

    // Continue along the cleared north-meadow trail through Lumber Mill Grand Timber Gateway Arch into courtyard
    for (const FVector2D& Pt : HunterOutpostConst::JunctionToMillCourtyardXY)
    {
        Waypoints.Add(GroundedActorPos(Pt.X, Pt.Y, LumberMillQuest::CompoundOrigin.Z));
    }

    // Arc cleanly down the wide unobstructed East courtyard corridor past the parked Warhorse & Wagon
    // to the exact Rear Tailboard Bench ground staging spot behind the rear footrest!
    Waypoints.Add(MillLocalToWorld(225.0, 760.0, 88.0));
    Waypoints.Add(MillLocalToWorld(225.0, 120.0, 88.0));
    Waypoints.Add(MillLocalToWorld(85.0, 58.0, 88.0));

    float StageYaw = 90.f;
    FVector StageSpot = MillLocalToWorld(-28.0, 52.0, 88.0);
    if (UWorld* W = GetWorld())
    {
        if (auto* LumberOps = W->GetSubsystem<ULumberMillOperationsSubsystem>())
        {
            if (ALumberMillTimberWagon* ActiveWagon = LumberOps->GetActiveWagon())
            {
                StageSpot = ComputeRearWagonStagingSpot(ActiveWagon, StageSpot, &StageYaw);
            }
        }
    }
    Waypoints.Add(StageSpot);
    TargetSpot = StageSpot;
    TargetYaw = StageYaw;
    OutboundHoldStartedAt = -1.0;
    Step = EHunterStep::WalkingToMill;
    UE_LOG(LogTemp, Display, TEXT("HUNTER_OUTPOST Hunter departed for Lumber Mill rear wagon bay (est %.1f m remaining)"),
        EstimateDistanceToMillBayCm(Cur) * 0.01);
}

void UHunterLodgeOutpostSubsystem::BeginReturnToLodge()
{
    ClearPrey();
    Waypoints.Reset();
    WaypointIdx = 0;

    // Exit cleanly around East side of parked Timber Wagon & Warhorse -> Lumber Mill Grand Timber Gateway Arch!
    Waypoints.Add(MillLocalToWorld(85.0, 58.0, 88.0));
    Waypoints.Add(MillLocalToWorld(225.0, 120.0, 88.0));
    Waypoints.Add(MillLocalToWorld(225.0, 760.0, 88.0));

    constexpr int32 LinkCount = int32(UE_ARRAY_COUNT(HunterOutpostConst::JunctionToMillCourtyardXY));
    for (int32 I = LinkCount - 1; I >= 0; --I)
    {
        const FVector2D& Pt = HunterOutpostConst::JunctionToMillCourtyardXY[I];
        Waypoints.Add(GroundedActorPos(Pt.X, Pt.Y, LumberMillQuest::CompoundOrigin.Z));
    }

    // Climb all 24 knots of HunterLodgeSupplyRoute back up to the Hunting Lodge Antler Gate!
    constexpr int32 NumKnots = int32(UE_ARRAY_COUNT(HunterLodgeSupplyRoute::TrailKnotsCm));
    for (int32 K = 0; K < NumKnots - 1; ++K)
    {
        const FVector2D& Pt = HunterLodgeSupplyRoute::TrailKnotsCm[K];
        Waypoints.Add(GroundedActorPos(Pt.X, Pt.Y, 1500.0));
    }

    Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateCenterXY.X, HunterOutpostConst::GateCenterXY.Y, 1970.0));
    Waypoints.Add(GroundedActorPos(HunterOutpostConst::GateInnerXY.X, HunterOutpostConst::GateInnerXY.Y, 1970.0));
    const FVector CampPos = GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
    Waypoints.Add(CampPos);
    TargetSpot = CampPos;
    TargetYaw = HunterOutpostConst::CampfireStandYaw;
    Step = EHunterStep::WalkingToLodge;
    UE_LOG(LogTemp, Display, TEXT("HUNTER_OUTPOST Hunter walking 90.5m ridge road home to Hilltop Hunting Lodge"));
}

void UHunterLodgeOutpostSubsystem::BeginEnterTavern(ALumberMillTimberWagon* Wagon)
{
    AHunterLodgeNpc* H = Hunter.Get();
    if (!IsValid(H)) return;

    if (IsValid(Wagon) && Wagon->GetRearPassengerWorker() == H)
    {
        Wagon->SetRearPassengerWorker(nullptr);
    }

    FVector ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos;
    float SeatYaw = 77.f;
    ComputeTavernAccessPoints(ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos, SeatYaw);

    // Clear MountedWagon synchronously BEFORE moving to rear ground stage -> zero mid-air float!
    TransferMode = EWagonTransferMode::Seated;
    TransferStartServerTime = -1.f;
    TransferTimer = 0.f;
    H->SetServerPresentation(EHunterNpcAnimState::Walk, 142.f, nullptr, EWagonTransferMode::Seated, -1.f, -1.f, true);
    H->SetActorLocation(ComputeRearWagonStagingSpot(Wagon, ForecourtAisleSouth));
    H->NotifyMovedForHeadGrooms();

    Waypoints = { ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos };
    WaypointIdx = 0;
    TargetSpot = SeatPos;
    TargetYaw = SeatYaw;
    MorningHoldStartedAt = -1.0;
    Step = EHunterStep::WalkingIntoTavern;
    UE_LOG(LogTemp, Display, TEXT("HUNTER_OUTPOST Hunter dismounted rear wagon bench at Tavern; walking to East-Front Table Stool 3"));
}

void UHunterLodgeOutpostSubsystem::BeginRetreatIntoTavern()
{
    AHunterLodgeNpc* H = Hunter.Get();
    if (!IsValid(H)) return;

    FVector ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos;
    float SeatYaw = 77.f;
    ComputeTavernAccessPoints(ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos, SeatYaw);

    // Never teleport through the Tavern wall: join nearest inward leg from Hunter's exact current position!
    const FVector Cur = H->GetActorLocation();
    const TArray<FVector> FullInward = { ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos };
    int32 BestIdx = 0;
    double BestDistSq = TNumericLimits<double>::Max();
    for (int32 I = 0; I < FullInward.Num(); ++I)
    {
        const double DSq = FVector::DistSquared2D(Cur, FullInward[I]);
        if (DSq < BestDistSq) { BestDistSq = DSq; BestIdx = I; }
    }
    Waypoints.Reset();
    for (int32 I = BestIdx; I < FullInward.Num(); ++I)
    {
        Waypoints.Add(FullInward[I]);
    }
    WaypointIdx = 0;
    TargetSpot = SeatPos;
    TargetYaw = SeatYaw;
    MorningHoldStartedAt = -1.0;
    Step = EHunterStep::WalkingIntoTavern;
}

void UHunterLodgeOutpostSubsystem::BeginExitTavern(ALumberMillTimberWagon* Wagon)
{
    FVector ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos;
    float SeatYaw = 77.f;
    ComputeTavernAccessPoints(ForecourtAisleSouth, ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos, SeatYaw);

    float StageYaw = 84.f;
    const FVector BoardSpot = ComputeRearWagonStagingSpot(Wagon, ForecourtAisleSouth, &StageYaw);
    Waypoints = { Aisle, DoorInner, DoorOuter, ForecourtTurn, ForecourtAisleSouth, BoardSpot };
    WaypointIdx = 0;
    TargetSpot = BoardSpot;
    TargetYaw = StageYaw;
    MorningHoldStartedAt = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    Step = EHunterStep::WalkingOutOfTavern;
}

void UHunterLodgeOutpostSubsystem::OnWagonStartedOutbound(ALumberMillTimberWagon* Wagon, int32 DeliveryDay)
{
    AHunterLodgeNpc* H = Hunter.Get();
    if (!IsValid(H) || !IsValid(Wagon)) return;

    ClearPrey();
    CloseAutoControlledTavernDoorIfAny(true);
    TransferMode = EWagonTransferMode::Seated;
    TransferStartServerTime = -1.f;
    TransferTimer = 0.f;
    Wagon->SetRearPassengerWorker(H);
    H->SetServerPresentation(EHunterNpcAnimState::RideRearBench, 0.f, Wagon);
    Step = EHunterStep::RidingToVillage;
    TavernArrivalDay = DeliveryDay;
    CompletedRideDay = DeliveryDay;
    OutboundHoldStartedAt = -1.0;
    MorningHoldStartedAt = -1.0;
    Waypoints.Reset();
    WaypointIdx = 0;
    UE_LOG(LogTemp, Display, TEXT("HUNTER_OUTPOST Hunter seated on Timber Wagon rear bench Slot 1 (Day %d outbound)"), DeliveryDay);
}

void UHunterLodgeOutpostSubsystem::OnWagonStartedReturn(ALumberMillTimberWagon* Wagon)
{
    AHunterLodgeNpc* H = Hunter.Get();
    if (!IsValid(H) || !IsValid(Wagon)) return;

    // Only board return wagon if Hunter actually rode into town / stayed overnight at Tavern!
    if (Step != EHunterStep::WalkingOutOfTavern && Step != EHunterStep::BoardingAtTavern &&
        Step != EHunterStep::SittingInTavern && Step != EHunterStep::WalkingIntoTavern &&
        Step != EHunterStep::AlightingAtTavern)
    {
        return;
    }

    CloseAutoControlledTavernDoorIfAny(false);
    TransferMode = EWagonTransferMode::Seated;
    TransferStartServerTime = -1.f;
    TransferTimer = 0.f;
    Wagon->SetRearPassengerWorker(H);
    H->SetServerPresentation(EHunterNpcAnimState::RideRearBench, 0.f, Wagon);
    Step = EHunterStep::RidingToMill;
    MorningHoldStartedAt = -1.0;
    Waypoints.Reset();
    WaypointIdx = 0;
    UE_LOG(LogTemp, Display, TEXT("HUNTER_OUTPOST Hunter seated on Timber Wagon rear bench Slot 1 (morning return to Mill)"));
}

bool UHunterLodgeOutpostSubsystem::IsHoldingWagonForOutboundBoarding()
{
    AHunterLodgeNpc* H = Hunter.Get();
    if (!IsValid(H)) return false;

    if (Step == EHunterStep::WaitingAtMillWagon)
    {
        UWorld* W = GetWorld();
        auto* LumberOps = W ? W->GetSubsystem<ULumberMillOperationsSubsystem>() : nullptr;
        ALumberMillTimberWagon* ActiveWagon = LumberOps ? LumberOps->GetActiveWagon() : nullptr;
        if (IsValid(ActiveWagon))
        {
            TransferMode = EWagonTransferMode::BoardRear;
            TransferStartServerTime = GetServerNowSec();
            TransferTimer = WagonTransfer::RearBoardDurationSec;
            Step = EHunterStep::BoardingAtMill;
            ActiveWagon->SetRearPassengerWorker(H);
            H->SetServerPresentation(EHunterNpcAnimState::BoardRear, 0.f,
                ActiveWagon, TransferMode, TransferStartServerTime);
            return true;
        }
        return false;
    }
    if (Step == EHunterStep::BoardingAtMill)
    {
        return TransferTimer > 0.f;
    }
    if (Step != EHunterStep::WalkingToMill) return false;

    // If Hunter is already inside/near Lumber Mill courtyard (within 35 m), hold departure briefly so he climbs aboard visibly!
    const double DistToBayCm = FVector::Dist2D(H->GetActorLocation(), TargetSpot);
    if (DistToBayCm > 3500.0) return false;

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    if (OutboundHoldStartedAt < 0.0) OutboundHoldStartedAt = Now;
    return (Now - OutboundHoldStartedAt) < OutboundHoldTimeoutSec;
}

bool UHunterLodgeOutpostSubsystem::IsHoldingWagonForMorningBoarding(int32 CurrentDay, float CurrentHour)
{
    AHunterLodgeNpc* H = Hunter.Get();
    if (!IsValid(H)) return false;

    if (Step == EHunterStep::SittingInTavern)
    {
        if (auto* LumberOps = GetWorld() ? GetWorld()->GetSubsystem<ULumberMillOperationsSubsystem>() : nullptr)
        {
            BeginExitTavern(LumberOps->GetActiveWagon());
            return true;
        }
        return false;
    }
    if (Step == EHunterStep::WalkingOutOfTavern)
    {
        const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
        if (MorningHoldStartedAt > 0.0 && (Now - MorningHoldStartedAt) >= MorningHoldTimeoutSec)
        {
            return false;
        }
        if (WaypointIdx >= Waypoints.Num())
        {
            UWorld* W = GetWorld();
            auto* LumberOps = W ? W->GetSubsystem<ULumberMillOperationsSubsystem>() : nullptr;
            ALumberMillTimberWagon* ActiveWagon = LumberOps ? LumberOps->GetActiveWagon() : nullptr;
            if (IsValid(ActiveWagon))
            {
                CloseAutoControlledTavernDoorIfAny(false);
                TransferMode = EWagonTransferMode::BoardRear;
                TransferStartServerTime = GetServerNowSec();
                TransferTimer = WagonTransfer::RearBoardDurationSec;
                Step = EHunterStep::BoardingAtTavern;
                ActiveWagon->SetRearPassengerWorker(H);
                H->SetServerPresentation(EHunterNpcAnimState::BoardRear, 0.f,
                    ActiveWagon, TransferMode, TransferStartServerTime);
                return true;
            }
            return false;
        }
        return true;
    }
    if (Step == EHunterStep::BoardingAtTavern)
    {
        const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
        if (MorningHoldStartedAt > 0.0 && (Now - MorningHoldStartedAt) >= MorningHoldTimeoutSec + 3.0)
        {
            return false;
        }
        return TransferTimer > 0.f;
    }
    return false;
}

void UHunterLodgeOutpostSubsystem::OnLumberConvoySettled(int32 DeliveryDay, bool bCatchUp, int32 ScalePct)
{
    SettleDeliveryDayForAllPlayers(DeliveryDay, bCatchUp, ScalePct);
}

void UHunterLodgeOutpostSubsystem::NotifyOutpostStateChanged(ATemperateHillsWorld* WorldActor)
{
    if (WorldActor)
    {
        Hills = WorldActor;
    }
}

void UHunterLodgeOutpostSubsystem::SettleDeliveryDayForAllPlayers(int32 DeliveryDay, bool bCatchUp, int32 ScalePct)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client || !Hills.IsValid() || !Hills->IsHunterLodgeOperational()) return;

    const bool bRescue = (ScalePct > 0 && ScalePct < 100);
    if (!bRescue && DeliveryDay <= Hills->GetHunterLodgeLastSettledDay()) return;

    if (!bRescue && !Hills->CommitHunterLodgeLastSettledDay(DeliveryDay))
    {
        UE_LOG(LogTemp, Warning, TEXT("HUNTER_OUTPOST aborted credit for Day %d: failed saving HunterLodgeLastSettledDay"), DeliveryDay);
        return;
    }

    const FGuid WorldId = Hills->WorldId;
    const uint32 Generation = Hills->GetLumberMillQuestState().Generation;
    const uint64 OutpostRanksExt = Hills->GetOutpostUpgradeRanksExt();

    int32 CreditedPeers = 0;
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        if (!IsValid(PC)) continue;
        if (AColdSteelPlayerState* PS = PC->GetPlayerState<AColdSteelPlayerState>())
        {
            PS->GrantHunterLodgeDelivery(WorldId, Generation, DeliveryDay, OutpostRanksExt, ScalePct);
            ++CreditedPeers;
        }
    }

    UE_LOG(LogTemp, Display, TEXT("HUNTER_OUTPOST settled Day %d (x%d players, catchUp=%d, scale=%d%%, ext=0x%llx)"),
        DeliveryDay, CreditedPeers, bCatchUp ? 1 : 0, ScalePct, OutpostRanksExt);
}

void UHunterLodgeOutpostSubsystem::TickAuthoritySchedule(float DeltaSeconds)
{
    UWorld* World = GetWorld();
    AHunterLodgeNpc* H = Hunter.Get();
    if (!World || !IsValid(H) || !Hills.IsValid() || !Weather.IsValid()) return;

    const UHillsNightRaidSubsystem* Raid = World->GetSubsystem<UHillsNightRaidSubsystem>();
    if (Raid && !Raid->GetVillageAlert().IsSet()) return;

    const int32 CurrentDay = Weather->GetScheduleDay();
    const float CurrentHour = FMath::Clamp(Weather->NormalizedDayTime * 24.f, 0.f, 24.f);
    if (Hills->IsHunterLodgeOperational() && Hills->GetHunterLodgeLastSettledDay() < 0)
    {
        // Align first settled day with the Lumber Mill ledger so existing saves settle cleanly starting from the next 16:45 wagon.
        const int32 InitialSettled = FMath::Max(Hills->GetLumberMillLastSettledDay(), CurrentHour >= 18.25f ? CurrentDay : (CurrentDay - 1));
        Hills->CommitHunterLodgeLastSettledDay(InitialSettled);
    }
    const bool bInvasionBlocked = Raid && Raid->HasUnresolvedInvasion();
    const float ServerNow = GetServerNowSec();

    ULumberMillOperationsSubsystem* LumberOps = World->GetSubsystem<ULumberMillOperationsSubsystem>();
    ALumberMillTimberWagon* Wagon = LumberOps ? LumberOps->GetActiveWagon() : nullptr;
    const ELumberWagonPhase WPhase = IsValid(Wagon) ? Wagon->GetPhase() : ELumberWagonPhase::ParkedAtMill;

    if (IsValid(Wagon))
    {
        // Reserve rear right bench slot (Slot 1, Y=+28) across Host & Clients during Hunter's entire commute/boarding/overnight window
        // so a player boarding at 16:30 never collides with the Hunter climbing aboard at 16:45!
        const bool bReserveRearSeat = (Step == EHunterStep::WalkingToMill
            || Step == EHunterStep::WaitingAtMillWagon
            || Step == EHunterStep::BoardingAtMill
            || Step == EHunterStep::RidingToVillage
            || Step == EHunterStep::AlightingAtTavern
            || Step == EHunterStep::WalkingIntoTavern
            || Step == EHunterStep::SittingInTavern
            || Step == EHunterStep::WalkingOutOfTavern
            || Step == EHunterStep::BoardingAtTavern
            || Step == EHunterStep::RidingToMill
            || Step == EHunterStep::AlightingAtMill);
        Wagon->SetRearSeatReservedForHunter(bReserveRearSeat);
    }

    auto ReturnCleanlyToLodge = [&]()
    {
        ClearPrey();
        CloseAutoControlledTavernDoorIfAny(true);
        TransferMode = EWagonTransferMode::Seated;
        TransferStartServerTime = -1.f;
        TransferTimer = 0.f;
        if (IsValid(Wagon) && Wagon->GetRearPassengerWorker() == H)
        {
            Wagon->SetRearPassengerWorker(nullptr);
        }
        const FVector HomePos = GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
        H->SetServerPresentation(EHunterNpcAnimState::Idle, 0.f, nullptr);
        H->SetActorLocationAndRotation(HomePos, FRotator(0.f, HunterOutpostConst::CampfireStandYaw, 0.f));
        H->NotifyMovedForHeadGrooms();
        Step = EHunterStep::AtLodgeCampfire;
        StepTimer = 4.0f;
    };

    // -------------------------------------------------------------------------
    // 1. Timber Wagon Outbound / Tavern Overnight / Morning Return Sync
    // -------------------------------------------------------------------------
    if (IsValid(Wagon) && WPhase == ELumberWagonPhase::OutboundToVillage)
    {
        if (Step != EHunterStep::RidingToVillage)
        {
            OnWagonStartedOutbound(Wagon, LumberOps ? LumberOps->GetActiveDeliveryDay() : CurrentDay);
        }
        H->SetServerPresentation(EHunterNpcAnimState::RideRearBench, 0.f, Wagon);
        return;
    }

    if (Step == EHunterStep::RidingToVillage)
    {
        if (!IsValid(Wagon))
        {
            TavernArrivalDay = (LumberOps && LumberOps->GetTavernArrivalDay() >= 0) ? LumberOps->GetTavernArrivalDay() : CurrentDay;
            BeginEnterTavern(nullptr);
        }
        else if (WPhase == ELumberWagonPhase::ParkedAtTavern)
        {
            TavernArrivalDay = (LumberOps && LumberOps->GetTavernArrivalDay() >= 0) ? LumberOps->GetTavernArrivalDay() : CurrentDay;
            TransferMode = EWagonTransferMode::AlightRear;
            TransferStartServerTime = ServerNow;
            TransferTimer = WagonTransfer::RearAlightDurationSec;
            Step = EHunterStep::AlightingAtTavern;
            H->SetServerPresentation(EHunterNpcAnimState::AlightRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
        }
        else if (WPhase == ELumberWagonPhase::ParkedAtMill)
        {
            TransferMode = EWagonTransferMode::AlightRear;
            TransferStartServerTime = ServerNow;
            TransferTimer = WagonTransfer::RearAlightDurationSec;
            Step = EHunterStep::AlightingAtMill;
            H->SetServerPresentation(EHunterNpcAnimState::AlightRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
        }
        else if (WPhase == ELumberWagonPhase::ReturningToMill)
        {
            Wagon->SetRearPassengerWorker(H);
            Step = EHunterStep::RidingToMill;
        }
        return;
    }

    if (Step == EHunterStep::AlightingAtTavern)
    {
        if (IsValid(Wagon) && WPhase == ELumberWagonPhase::ReturningToMill)
        {
            OnWagonStartedReturn(Wagon);
            return;
        }
        if (!IsValid(Wagon) || WPhase == ELumberWagonPhase::ParkedAtMill)
        {
            ReturnCleanlyToLodge();
            return;
        }
        TransferTimer -= DeltaSeconds;
        if (TransferTimer > 0.f)
        {
            H->SetServerPresentation(EHunterNpcAnimState::AlightRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
            return;
        }
        BeginEnterTavern(Wagon);
        return;
    }

    if (Step == EHunterStep::WalkingIntoTavern)
    {
        if (IsValid(Wagon) && WPhase == ELumberWagonPhase::ReturningToMill)
        {
            OnWagonStartedReturn(Wagon);
            return;
        }
        if (!IsValid(Wagon) || WPhase == ELumberWagonPhase::ParkedAtMill)
        {
            ReturnCleanlyToLodge();
            return;
        }
        if (!TickTavernDoorForHunter(true))
        {
            MoveHunterAlongWaypoints(DeltaSeconds, 142.f, true, true);
        }
        if (WaypointIdx >= Waypoints.Num())
        {
            CloseAutoControlledTavernDoorIfAny(false);
            Step = EHunterStep::SittingInTavern;
            H->SetActorLocationAndRotation(TargetSpot, FRotator(0.f, TargetYaw, 0.f));
            H->NotifyMovedForHeadGrooms();
            H->SetServerPresentation(EHunterNpcAnimState::SitTavern, 0.f, nullptr);
        }
        return;
    }

    if (Step == EHunterStep::SittingInTavern)
    {
        CloseAutoControlledTavernDoorIfAny(false);
        if (IsValid(Wagon) && WPhase == ELumberWagonPhase::ReturningToMill)
        {
            OnWagonStartedReturn(Wagon);
            return;
        }
        if (!IsValid(Wagon) || WPhase == ELumberWagonPhase::ParkedAtMill)
        {
            ReturnCleanlyToLodge();
            return;
        }
        const bool bNextMorningReady = (CurrentHour >= MorningClearHour) &&
            (CurrentDay > TavernArrivalDay || TavernArrivalDay < 0 || CurrentHour < 16.0f) &&
            !bInvasionBlocked;
        if (bNextMorningReady)
        {
            BeginExitTavern(Wagon);
            return;
        }
        H->SetActorLocationAndRotation(TargetSpot, FRotator(0.f, TargetYaw, 0.f));
        H->SetServerPresentation(EHunterNpcAnimState::SitTavern, 0.f, nullptr);
        return;
    }

    if (Step == EHunterStep::WalkingOutOfTavern)
    {
        if (IsValid(Wagon) && WPhase == ELumberWagonPhase::ReturningToMill)
        {
            OnWagonStartedReturn(Wagon);
            return;
        }
        if (!IsValid(Wagon) || WPhase == ELumberWagonPhase::ParkedAtMill)
        {
            ReturnCleanlyToLodge();
            return;
        }
        if (bInvasionBlocked)
        {
            BeginRetreatIntoTavern();
            return;
        }
        if (!TickTavernDoorForHunter(false))
        {
            MoveHunterAlongWaypoints(DeltaSeconds, 148.f, true, true);
        }
        if (WaypointIdx >= Waypoints.Num())
        {
            CloseAutoControlledTavernDoorIfAny(false);
            TransferMode = EWagonTransferMode::BoardRear;
            TransferStartServerTime = ServerNow;
            TransferTimer = WagonTransfer::RearBoardDurationSec;
            Step = EHunterStep::BoardingAtTavern;
            Wagon->SetRearPassengerWorker(H);
            H->SetServerPresentation(EHunterNpcAnimState::BoardRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
        }
        return;
    }

    if (Step == EHunterStep::BoardingAtTavern)
    {
        if (IsValid(Wagon) && WPhase == ELumberWagonPhase::ReturningToMill)
        {
            OnWagonStartedReturn(Wagon);
            return;
        }
        if (!IsValid(Wagon) || WPhase == ELumberWagonPhase::ParkedAtMill)
        {
            ReturnCleanlyToLodge();
            return;
        }
        if (bInvasionBlocked)
        {
            TransferMode = EWagonTransferMode::Seated;
            TransferStartServerTime = -1.f;
            TransferTimer = 0.f;
            if (Wagon->GetRearPassengerWorker() == H) Wagon->SetRearPassengerWorker(nullptr);
            H->SetServerPresentation(EHunterNpcAnimState::Idle, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, -1.f, true);
            H->SetActorLocation(ComputeRearWagonStagingSpot(Wagon, TargetSpot));
            H->NotifyMovedForHeadGrooms();
            BeginRetreatIntoTavern();
            return;
        }
        TransferTimer -= DeltaSeconds;
        if (TransferTimer > 0.f)
        {
            H->SetServerPresentation(EHunterNpcAnimState::BoardRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
        }
        else
        {
            TransferMode = EWagonTransferMode::Seated;
            TransferStartServerTime = -1.f;
            H->SetServerPresentation(EHunterNpcAnimState::RideRearBench, 0.f, Wagon);
        }
        return;
    }

    if (Step == EHunterStep::RidingToMill)
    {
        if (!IsValid(Wagon))
        {
            H->SetServerPresentation(EHunterNpcAnimState::Walk, 165.f, nullptr);
            H->SetActorLocation(MillLocalToWorld(-28.0, 52.0, 88.0));
            BeginReturnToLodge();
            return;
        }
        if (WPhase == ELumberWagonPhase::ParkedAtMill)
        {
            TransferMode = EWagonTransferMode::AlightRear;
            TransferStartServerTime = ServerNow;
            TransferTimer = WagonTransfer::RearAlightDurationSec;
            Step = EHunterStep::AlightingAtMill;
            H->SetServerPresentation(EHunterNpcAnimState::AlightRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
            return;
        }
        H->SetServerPresentation(EHunterNpcAnimState::RideRearBench, 0.f, Wagon);
        return;
    }

    if (Step == EHunterStep::AlightingAtMill)
    {
        TransferTimer -= DeltaSeconds;
        if (IsValid(Wagon) && TransferTimer > 0.f)
        {
            H->SetServerPresentation(EHunterNpcAnimState::AlightRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
            return;
        }
        TransferMode = EWagonTransferMode::Seated;
        TransferStartServerTime = -1.f;
        TransferTimer = 0.f;
        // Clear MountedWagon synchronously BEFORE moving to ground staging -> zero floating!
        H->SetServerPresentation(EHunterNpcAnimState::Walk, 165.f, nullptr);
        if (IsValid(Wagon))
        {
            if (Wagon->GetRearPassengerWorker() == H) Wagon->SetRearPassengerWorker(nullptr);
            H->SetActorLocation(ComputeRearWagonStagingSpot(Wagon, MillLocalToWorld(-28.0, 52.0, 88.0)));
        }
        else
        {
            H->SetActorLocation(MillLocalToWorld(-28.0, 52.0, 88.0));
        }
        H->NotifyMovedForHeadGrooms();
        BeginReturnToLodge();
        return;
    }

    if (Step == EHunterStep::BoardingAtMill)
    {
        if (!IsValid(Wagon) || WPhase != ELumberWagonPhase::ParkedAtMill || bInvasionBlocked || CurrentHour >= 18.92f || CurrentHour < 14.9f)
        {
            TransferMode = EWagonTransferMode::Seated;
            TransferStartServerTime = -1.f;
            TransferTimer = 0.f;
            if (IsValid(Wagon) && Wagon->GetRearPassengerWorker() == H) Wagon->SetRearPassengerWorker(nullptr);
            H->SetServerPresentation(EHunterNpcAnimState::Idle, 0.f, nullptr);
            H->SetActorLocation(ComputeRearWagonStagingSpot(Wagon, MillLocalToWorld(-28.0, 52.0, 88.0)));
            H->NotifyMovedForHeadGrooms();
            if (CurrentHour >= 18.92f || CurrentHour < 14.9f)
            {
                BeginReturnToLodge();
            }
            else
            {
                Step = EHunterStep::WaitingAtMillWagon;
            }
            return;
        }
        TransferTimer -= DeltaSeconds;
        if (TransferTimer > 0.f)
        {
            H->SetServerPresentation(EHunterNpcAnimState::BoardRear, 0.f, Wagon, TransferMode, TransferStartServerTime);
        }
        else
        {
            TransferMode = EWagonTransferMode::Seated;
            TransferStartServerTime = -1.f;
            H->SetServerPresentation(EHunterNpcAnimState::RideRearBench, 0.f, Wagon);
        }
        return;
    }

    // -------------------------------------------------------------------------
    // 2. 90.49 m Ridge Road Commute (15:40 Outbound -> Wait -> Return)
    // -------------------------------------------------------------------------
    if (Step == EHunterStep::WalkingToMill)
    {
        MoveHunterAlongWaypoints(DeltaSeconds, 165.f, false);
        if (WaypointIdx >= Waypoints.Num())
        {
            OutboundHoldStartedAt = -1.0;
            Step = EHunterStep::WaitingAtMillWagon;
        }
        return;
    }

    if (Step == EHunterStep::WaitingAtMillWagon)
    {
        H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 6.f));
        H->SetServerPresentation(EHunterNpcAnimState::Idle, 0.f, nullptr);
        if (CurrentHour >= 18.92f || CurrentHour < 14.9f)
        {
            BeginReturnToLodge();
        }
        return;
    }

    if (Step == EHunterStep::WalkingToLodge)
    {
        MoveHunterAlongWaypoints(DeltaSeconds, 165.f, false);
        if (WaypointIdx >= Waypoints.Num())
        {
            Step = EHunterStep::AtLodgeCampfire;
            StepTimer = 5.0f;
            TargetSpot = GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
            TargetYaw = HunterOutpostConst::CampfireStandYaw;
        }
        return;
    }

    // -------------------------------------------------------------------------
    // 3. Dynamic Evening Commute Trigger (computed from Hunter's live distance to Lumber Mill!)
    //    Guarantees early arrival before the 16:45 Timber Wagon from ANY of the 8 wide woodland glades
    //    while still letting an active bow shot or prey harvest finish gracefully!
    // -------------------------------------------------------------------------
    const bool bMidActiveShotOrHarvest = (Step == EHunterStep::DrawingBowAndPreyFadeIn
        || Step == EHunterStep::HoldingAim
        || Step == EHunterStep::ReleasingAndHit
        || Step == EHunterStep::HarvestingPrey);
    const bool bWagonAvailable = Hills->IsLumberMillRepaired() && IsValid(Wagon) && WPhase == ELumberWagonPhase::ParkedAtMill;
    const bool bAlreadyRodeToday = (CompletedRideDay >= CurrentDay) || (CurrentDay <= Hills->GetLumberMillLastSettledDay());
    const float DynCommuteHour = ComputeRequiredCommuteDepartHour(H->GetActorLocation());
    const float HardCommuteHour = FMath::Min(16.48f, DynCommuteHour + 0.14f);
    const bool bShouldCommuteToMill = bWagonAvailable && !bInvasionBlocked && !bAlreadyRodeToday
        && (CurrentHour >= DynCommuteHour && CurrentHour < 18.4f)
        && (!bMidActiveShotOrHarvest || CurrentHour >= HardCommuteHour);

    if (bShouldCommuteToMill)
    {
        BeginCommuteToMill();
        return;
    }

    // -------------------------------------------------------------------------
    // 4. Daytime Wide-Range Woodland Hunting Loop (14 m .. 56 m from Lodge)
    // -------------------------------------------------------------------------
    const float HuntEndHour = bWagonAvailable ? (bMidActiveShotOrHarvest ? HardCommuteHour : DynCommuteHour) : 18.25f;
    const bool bHuntingHours = (CurrentHour >= HuntStartHour && CurrentHour < HuntEndHour);

    if (!bHuntingHours)
    {
        ClearPrey();
        if (!bHasCachedCampfirePos)
        {
            CachedCampfireStandPos = GroundedActorPos(HunterOutpostConst::CampfireStandXY.X, HunterOutpostConst::CampfireStandXY.Y, 1970.0);
            bHasCachedCampfirePos = true;
        }
        const FVector CampPos = CachedCampfireStandPos;
        if (Step != EHunterStep::AtLodgeCampfire && Step != EHunterStep::WalkingToCampfire)
        {
            BeginCampfireReturn();
            return;
        }
        if (Step == EHunterStep::WalkingToCampfire)
        {
            MoveHunterAlongWaypoints(DeltaSeconds, 145.f, false);
            if (WaypointIdx >= Waypoints.Num())
            {
                Step = EHunterStep::AtLodgeCampfire;
            }
            return;
        }
        if (FVector::DistSquared2D(H->GetActorLocation(), CampPos) > FMath::Square(65.0))
        {
            H->SetActorLocationAndRotation(CampPos, FRotator(0.f, HunterOutpostConst::CampfireStandYaw, 0.f));
            H->NotifyMovedForHeadGrooms();
        }
        else
        {
            H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, HunterOutpostConst::CampfireStandYaw, 0.f), DeltaSeconds, 5.f));
        }
        H->SetServerPresentation(EHunterNpcAnimState::Idle, 0.f, nullptr);
        return;
    }

    if (Step == EHunterStep::AtLodgeCampfire)
    {
        StepTimer -= DeltaSeconds;
        H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, HunterOutpostConst::CampfireStandYaw, 0.f), DeltaSeconds, 5.f));
        H->SetServerPresentation(EHunterNpcAnimState::Idle, 0.f, nullptr);
        if (StepTimer <= 0.f)
        {
            BeginHuntStation(HuntStationIndex);
        }
        return;
    }

    if (Step == EHunterStep::WalkingToCampfire)
    {
        MoveHunterAlongWaypoints(DeltaSeconds, 145.f, false);
        if (WaypointIdx >= Waypoints.Num())
        {
            Step = EHunterStep::AtLodgeCampfire;
            StepTimer = HunterOutpostConst::CampfireRestSec;
        }
        return;
    }

    if (Step == EHunterStep::WalkingToHuntVantage)
    {
        MoveHunterAlongWaypoints(DeltaSeconds, 148.f, false);
        if (WaypointIdx >= Waypoints.Num())
        {
            Step = EHunterStep::RaisingBow;
            StepTimer = HunterOutpostConst::BowRaiseSec;
            ActionStartServerTime = ServerNow;
        }
        return;
    }

    const auto& ActiveStation = HunterOutpostConst::HuntStations[HuntStationIndex];

    if (Step == EHunterStep::RaisingBow)
    {
        H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 8.f));
        H->SetServerPresentation(EHunterNpcAnimState::BowCarry, 0.f, nullptr);
        StepTimer -= DeltaSeconds;
        if (StepTimer <= 0.f)
        {
            // Begin bow draw AND simultaneously fade in the woodland prey (0 -> 1 dither dissolve)!
            const double PreyGroundZ = SampleWalkableGroundZ(ActiveStation.PreyXY.X, ActiveStation.PreyXY.Y, H->GetActorLocation().Z - 88.0);
            ActivePrey = FHunterPreyNetState{};
            ActivePrey.Species = static_cast<uint8>(ActiveStation.Species);
            ActivePrey.Stage = static_cast<uint8>(EHunterPreyStage::FadingIn);
            ActivePrey.WorldPos = FVector(ActiveStation.PreyXY.X, ActiveStation.PreyXY.Y, PreyGroundZ);
            // Orient prey broadside to Hunter for a classic clean hunting silhouette
            ActivePrey.YawDeg = FRotator::NormalizeAxis(TargetYaw + 78.f);
            ActivePrey.StageStartServerTime = ServerNow;
            ActivePrey.ArrowLaunchServerTime = -1.f;
            H->SetServerPreyState(ActivePrey);

            Step = EHunterStep::DrawingBowAndPreyFadeIn;
            StepTimer = HunterOutpostConst::BowDrawSec;
            ActionStartServerTime = ServerNow;
            H->SetServerPresentation(EHunterNpcAnimState::BowDraw, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, ActionStartServerTime);
        }
        return;
    }

    if (Step == EHunterStep::DrawingBowAndPreyFadeIn)
    {
        H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 8.f));
        H->SetServerPresentation(EHunterNpcAnimState::BowDraw, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, ActionStartServerTime);
        StepTimer -= DeltaSeconds;
        if (StepTimer <= 0.f)
        {
            ActivePrey.Stage = static_cast<uint8>(EHunterPreyStage::AliveTarget);
            ActivePrey.StageStartServerTime = ServerNow;
            H->SetServerPreyState(ActivePrey);

            Step = EHunterStep::HoldingAim;
            StepTimer = HunterOutpostConst::BowHoldSec;
            H->SetServerPresentation(EHunterNpcAnimState::BowHold, 0.f, nullptr);
        }
        return;
    }

    if (Step == EHunterStep::HoldingAim)
    {
        H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 8.f));
        H->SetServerPresentation(EHunterNpcAnimState::BowHold, 0.f, nullptr);
        StepTimer -= DeltaSeconds;
        if (StepTimer <= 0.f)
        {
            const FVector HunterFwd = H->GetActorForwardVector().GetSafeNormal2D();
            ActivePrey.ShotOrigin = H->GetActorLocation() + HunterFwd * 36.0 + FVector(0.0, 0.0, 44.0);
            ActivePrey.ArrowLaunchServerTime = ServerNow;
            H->SetServerPreyState(ActivePrey);

            bArrowImpactTriggered = false;
            Step = EHunterStep::ReleasingAndHit;
            StepTimer = HunterOutpostConst::BowReleaseSec;
            ActionStartServerTime = ServerNow;
            H->SetServerPresentation(EHunterNpcAnimState::BowRelease, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, ActionStartServerTime);
        }
        return;
    }

    if (Step == EHunterStep::ReleasingAndHit)
    {
        H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 6.f));
        H->SetServerPresentation(EHunterNpcAnimState::BowRelease, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, ActionStartServerTime);
        const float Elapsed = HunterOutpostConst::BowReleaseSec - StepTimer;
        if (!bArrowImpactTriggered && Elapsed >= HunterOutpostConst::ArrowImpactDelaySec)
        {
            bArrowImpactTriggered = true;
            ActivePrey.Stage = static_cast<uint8>(EHunterPreyStage::Dying);
            ActivePrey.StageStartServerTime = ServerNow;
            H->SetServerPreyState(ActivePrey);
        }
        StepTimer -= DeltaSeconds;
        if (StepTimer <= 0.f)
        {
            // Walk directly to 132 cm short of the downed animal carcass so Hunter kneels cleanly beside (never into) the flank!
            const FVector FromHunter = (ActivePrey.WorldPos - H->GetActorLocation()).GetSafeNormal2D();
            const FVector StopXY = ActivePrey.WorldPos - FromHunter * 132.0;
            const FVector HarvestSpot = GroundedActorPos(StopXY.X, StopXY.Y, ActivePrey.WorldPos.Z);
            Waypoints = { HarvestSpot };
            WaypointIdx = 0;
            TargetSpot = HarvestSpot;
            TargetYaw = FMath::RadiansToDegrees(FMath::Atan2(FromHunter.Y, FromHunter.X));
            Step = EHunterStep::WalkingToCorpse;
        }
        return;
    }

    if (Step == EHunterStep::WalkingToCorpse)
    {
        if (ActivePrey.Stage == static_cast<uint8>(EHunterPreyStage::Dying)
            && (ServerNow - ActivePrey.StageStartServerTime) >= HunterOutpostConst::PreyDeathDurationSec)
        {
            ActivePrey.Stage = static_cast<uint8>(EHunterPreyStage::DownedCorpse);
            ActivePrey.StageStartServerTime = ServerNow;
            H->SetServerPreyState(ActivePrey);
        }
        MoveHunterAlongWaypoints(DeltaSeconds, 152.f, false);
        if (WaypointIdx >= Waypoints.Num())
        {
            if (ActivePrey.Stage == static_cast<uint8>(EHunterPreyStage::Dying))
            {
                ActivePrey.Stage = static_cast<uint8>(EHunterPreyStage::DownedCorpse);
                ActivePrey.StageStartServerTime = ServerNow;
                H->SetServerPreyState(ActivePrey);
            }
            bPreyFadeOutTriggered = false;
            Step = EHunterStep::HarvestingPrey;
            StepTimer = HunterOutpostConst::HarvestDurationSec;
            ActionStartServerTime = ServerNow;
            H->SetServerPresentation(EHunterNpcAnimState::PickupPrey, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, ActionStartServerTime);
        }
        return;
    }

    if (Step == EHunterStep::HarvestingPrey)
    {
        H->SetActorRotation(FMath::RInterpTo(H->GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 8.f));
        H->SetServerPresentation(EHunterNpcAnimState::PickupPrey, 0.f, nullptr, EWagonTransferMode::Seated, -1.f, ActionStartServerTime);
        const float Elapsed = HunterOutpostConst::HarvestDurationSec - StepTimer;
        if (!bPreyFadeOutTriggered && Elapsed >= HunterOutpostConst::HarvestFadeOutTriggerSec)
        {
            bPreyFadeOutTriggered = true;
            ActivePrey.Stage = static_cast<uint8>(EHunterPreyStage::FadingOut);
            ActivePrey.StageStartServerTime = ServerNow;
            H->SetServerPreyState(ActivePrey);
        }
        StepTimer -= DeltaSeconds;
        if (StepTimer <= 0.f)
        {
            ClearPrey();
            ++HuntsSinceCampfire;
            HuntStationIndex = PickNextHuntStation(CurrentHour, bWagonAvailable);
            const bool bAllowLodgeRest = !(bWagonAvailable && CurrentHour >= AfternoonSweepHour);
            if (bAllowLodgeRest && HuntsSinceCampfire >= 3)
            {
                HuntsSinceCampfire = 0;
                BeginCampfireReturn();
            }
            else
            {
                BeginHuntStation(HuntStationIndex);
            }
        }
        return;
    }
}
