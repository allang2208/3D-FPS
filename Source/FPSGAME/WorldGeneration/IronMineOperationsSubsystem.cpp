#include "IronMineOperationsSubsystem.h"
#include "FPSWorkerHeadAppearance.h"
#include "ForestVillageMap.h"
#include "HighVillageDefense.h"
#include "HillsNightRaidSubsystem.h"
#include "IronMineOreWagon.h"
#include "IronMineSupplyRoute.h"
#include "IronMineWorkerActor.h"
#include "LumberMillTimberWagon.h"
#include "LumberMillWorkerActor.h"
#include "QuarryStoneWagon.h"
#include "QuarryWorkerActor.h"
#include "TemperateHillsWorld.h"
#include "VillageDefenseSection.h"
#include "VillageOutpostUpgrades.h"
#include "../Building/ColdSteelDoubleDoor.h"
#include "../FPSWeatherManager.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../NPC/WitchHutResearcher.h"
#include "../NPC/HunterLodgeNpc.h"
#include "../Tasks/IronMineQuestTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/Level.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace IronMineOpsPaths
{
    // CenterD = 160 cm along IronMineSupplyRoute -> WagonRoot at local (-228, 1599, relZ=0.0 cm), Horse at (-262, 1922) inside Gate Arch!
    constexpr float IronMineStagingDistCm = 160.f;
    constexpr float DispatchCutoffHour = 18.85f;
}

bool UIronMineOperationsSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    return Super::ShouldCreateSubsystem(Outer) && ForestVillageMap::Is(Cast<UWorld>(Outer));
}

bool UIronMineOperationsSubsystem::DoesSupportWorldType(EWorldType::Type WorldType) const
{
    return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UIronMineOperationsSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UIronMineOperationsSubsystem, STATGROUP_Tickables);
}

void UIronMineOperationsSubsystem::FOpsPrePhysicsTickFunction::ExecuteTick(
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

void UIronMineOperationsSubsystem::EnsurePrePhysicsTickRegistered()
{
    if (bPrePhysicsTickRegistered) return;
    UWorld* World = GetWorld();
    if (!World || !World->PersistentLevel) return;
    PrePhysicsTick.Target = this;
    PrePhysicsTick.bCanEverTick = true;
    PrePhysicsTick.bStartWithTickEnabled = true;
    PrePhysicsTick.bTickEvenWhenPaused = false;
    PrePhysicsTick.TickInterval = (World->GetNetMode() == NM_Client) ? 1.0f : 0.0f;
    PrePhysicsTick.TickGroup = TG_PrePhysics;
    PrePhysicsTick.EndTickGroup = TG_PrePhysics;
    PrePhysicsTick.RegisterTickFunction(World->PersistentLevel);
    bPrePhysicsTickRegistered = true;
}

void UIronMineOperationsSubsystem::UnregisterPrePhysicsTick()
{
    if (bPrePhysicsTickRegistered)
    {
        PrePhysicsTick.UnRegisterTickFunction();
        bPrePhysicsTickRegistered = false;
    }
    PrePhysicsTick.Target = nullptr;
}

void UIronMineOperationsSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    EnsurePrePhysicsTickRegistered();
}

void UIronMineOperationsSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
    Super::OnWorldBeginPlay(InWorld);
    EnsurePrePhysicsTickRegistered();
}

void UIronMineOperationsSubsystem::Deinitialize()
{
    CloseAutoControlledGateIfAny();
    CloseAutoControlledTavernDoorIfAny(true);
    CloseAutoControlledShelterDoorIfAny(true);
    DespawnCampOperations();
    UnregisterPrePhysicsTick();
    AssetPreload.Reset();
    Super::Deinitialize();
}

void UIronMineOperationsSubsystem::NotifyIronMineStateChanged(ATemperateHillsWorld* WorldActor)
{
    EnsurePrePhysicsTickRegistered();
    if (IsValid(WorldActor)) Hills = WorldActor;
    ResolveWorldActors();
    if (!Hills.IsValid()) return;
    if (!Hills->IsIronMineRepaired())
    {
        if (GetWorld() && GetWorld()->GetNetMode() != NM_Client)
        {
            DespawnCampOperations();
        }
        return;
    }
    if (!bAssetsReady)
    {
        RequestOpsAssets();
    }
}

void UIronMineOperationsSubsystem::ResolveWorldActors()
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

double UIronMineOperationsSubsystem::SampleGroundZ(double WorldX, double WorldY) const
{
    const double BaseZ = Hills.IsValid() ? Hills->Height(WorldX, WorldY) : IronMineQuest::LevelOrigin.Z;
    UWorld* World = GetWorld();
    if (!World) return BaseZ;

    // Skip expensive multi-hit static collision traces when no player is within 160 m of the sample point
    // (especially when L_ForestIronMine sublevel is streamed out >390 m away).
    bool bAnyNearSample = false;
    const FVector SampleXY(WorldX, WorldY, BaseZ);
    const double NearSq = FMath::Square(16000.0);
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        const APlayerController* PC = It->Get();
        const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), SampleXY) <= NearSq)
        {
            bAnyNearSample = true;
            break;
        }
    }
    if (!bAnyNearSample) return BaseZ;

    FCollisionQueryParams QParams(SCENE_QUERY_STAT(IronMineWorkerGround), false);
    for (int32 I = 0; I < 3; ++I)
    {
        if (const AIronMineWorker* W = Workers[I].Get()) QParams.AddIgnoredActor(W);
    }
    if (const AIronMineOreWagon* W = Wagon.Get()) QParams.AddIgnoredActor(W);

    TArray<FHitResult> Hits;
    const FVector Start(WorldX, WorldY, BaseZ + 160.0);
    const FVector End(WorldX, WorldY, BaseZ - 160.0);
    if (World->LineTraceMultiByChannel(Hits, Start, End, ECC_WorldStatic, QParams))
    {
        double BestZ = BaseZ;
        bool bFound = false;
        for (const FHitResult& Hit : Hits)
        {
            if (!Hit.bBlockingHit || Hit.ImpactNormal.Z < 0.72f) continue;
            const double Z = Hit.ImpactPoint.Z;
            if (Z < BaseZ - 120.0 || Z > BaseZ + 120.0) continue;
            if (!bFound || Z > BestZ)
            {
                BestZ = Z;
                bFound = true;
            }
        }
        if (bFound) return BestZ;
    }
    return BaseZ;
}

FVector UIronMineOperationsSubsystem::IronMineLocalToWorld(double LocalX, double LocalY, double ZOffset) const
{
    const FVector W = IronMineQuest::LocalToWorld(FVector(LocalX, LocalY, 0.0));
    const double GroundZ = SampleGroundZ(W.X, W.Y);
    return FVector(W.X, W.Y, GroundZ + ZOffset);
}

void UIronMineOperationsSubsystem::ComputeOreStrikePose(double ApproachLX, double ApproachLY, double OreLX, double OreLY,
    FVector& OutWorkSpot, float& OutWorkYaw, FVector& OutImpactPoint) const
{
    // Calibrated to A_IM_PickaxeMine_Loop (f=24 impact tip at Fwd=87.33 cm, Z_world=31.80 cm above pit floor).
    // Stand 85.0 cm back from exact rock surface hit -> 2.3 cm solid pickaxe-tip bite right into low pit-floor iron ore crystals!
    constexpr double StrikeReachCm = 85.0;
    constexpr double StrikeHeightCm = 32.0;
    constexpr double FallbackRockRadiusCm = 52.0;

    const FVector ApproachBase = IronMineLocalToWorld(ApproachLX, ApproachLY, 0.0);
    const FVector OreBase = IronMineLocalToWorld(OreLX, OreLY, 0.0);
    FVector2D Dir2D(OreBase.X - ApproachBase.X, OreBase.Y - ApproachBase.Y);
    if (!Dir2D.Normalize()) Dir2D = FVector2D(-1.0, 0.0);

    const FVector2D OreXY(OreBase.X, OreBase.Y);
    FVector2D HitXY = OreXY - Dir2D * FallbackRockRadiusCm;
    double HitZ = OreBase.Z + StrikeHeightCm;

    if (UWorld* World = GetWorld(); World && IsAnyPlayerNearIronMine(38000.f))
    {
        FCollisionQueryParams QParams(SCENE_QUERY_STAT(IronMineOreStrikeCalib), true);
        for (int32 I = 0; I < 3; ++I)
        {
            if (const AIronMineWorker* W = Workers[I].Get()) QParams.AddIgnoredActor(W);
        }
        if (const AIronMineOreWagon* W = Wagon.Get()) QParams.AddIgnoredActor(W);

        // Cast ray at exact 32 cm pickaxe impact height from 205 cm outside the ore center straight into the crystal face
        // (anchored strictly to OreBase.Z + 32 cm so ALL pit veins — Ore[12] +51cm & Ore[21] +44.5cm — hit solid ore rock!)
        const FVector2D RayStartXY = OreXY - Dir2D * 205.0;
        const double RayStartZ = OreBase.Z + StrikeHeightCm + 4.0;
        const double RayEndZ = OreBase.Z + StrikeHeightCm - 2.0;
        const FVector RayStart(RayStartXY.X, RayStartXY.Y, RayStartZ);
        const FVector RayEnd(OreXY.X + Dir2D.X * 40.0, OreXY.Y + Dir2D.Y * 40.0, RayEndZ);

        TArray<FHitResult> Hits;
        if (World->LineTraceMultiByChannel(Hits, RayStart, RayEnd, ECC_WorldStatic, QParams))
        {
            const FHitResult* BestOreHit = nullptr;
            for (const FHitResult& H : Hits)
            {
                if (!H.bBlockingHit) continue;
                const UPrimitiveComponent* Comp = H.GetComponent();
                if (!Comp) continue;
                const bool bIsOre = Comp->ComponentHasTag(TEXT("ForestHarvestOre"));
                const double DistToOre = FVector2D::Distance(FVector2D(H.ImpactPoint.X, H.ImpactPoint.Y), OreXY);
                if (bIsOre && DistToOre <= 165.0)
                {
                    BestOreHit = &H;
                    break;
                }
            }
            if (BestOreHit)
            {
                HitXY = FVector2D(BestOreHit->ImpactPoint.X, BestOreHit->ImpactPoint.Y);
                HitZ = BestOreHit->ImpactPoint.Z;
            }
        }
    }

    FVector2D StandXY = HitXY - Dir2D * StrikeReachCm;
    // Safety floor: keep worker capsule center at least 115 cm from ore center so body/feet never clip rock skirt
    const double MinCenterDist = 115.0;
    const double CurCenterDist = FVector2D::Distance(StandXY, OreXY);
    if (CurCenterDist < MinCenterDist)
    {
        StandXY = OreXY - Dir2D * MinCenterDist;
    }

    const double StandGroundZ = SampleGroundZ(StandXY.X, StandXY.Y);
    OutWorkSpot = FVector(StandXY.X, StandXY.Y, StandGroundZ + 88.0);
    OutWorkYaw = FMath::RadiansToDegrees(FMath::Atan2(HitXY.Y - StandXY.Y, HitXY.X - StandXY.X));
    OutImpactPoint = FVector(HitXY.X, HitXY.Y, FMath::Clamp(HitZ, StandGroundZ + 22.0, StandGroundZ + 48.0));
}

void UIronMineOperationsSubsystem::RequestOpsAssets()
{
    // Workers & Iron Ore Wagon self-manage distance-gated async visual loading and grace-delayed release;
    // avoid pinning 40+ worker/groom/horse assets permanently on subsystem or Dedicated Server.
    if (AssetPreload.IsValid())
    {
        AssetPreload->CancelHandle();
        AssetPreload.Reset();
    }
    bAssetsReady = true;
}

bool UIronMineOperationsSubsystem::IsAnyPlayerNearIronMine(float RadiusCm) const
{
    UWorld* World = GetWorld();
    if (!World) return false;
    const FVector Origin = IronMineQuest::CompoundCenter;
    const double RadSq = FMath::Square(double(RadiusCm));
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        const APlayerController* PC = It->Get();
        const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), Origin) <= RadSq)
        {
            return true;
        }
    }
    return false;
}

AActor* UIronMineOperationsSubsystem::FindIronMineCompoundActor() const
{
    UWorld* World = GetWorld();
    if (!World) return nullptr;
    if (AActor* Cached = CachedIronMineCompound.Get())
    {
        if (!Cached->IsActorBeingDestroyed()) return Cached;
        CachedIronMineCompound.Reset();
    }
    const double Now = World->GetTimeSeconds();
    if (Now < NextCompoundScanAt) return nullptr;
    NextCompoundScanAt = Now + 1.0;

    if (!IsAnyPlayerNearIronMine(42000.f)) return nullptr;

    for (TActorIterator<AActor> It(World); It; ++It)
    {
        if (It->ActorHasTag(TEXT("IronMine.R1")))
        {
            CachedIronMineCompound = *It;
            return *It;
        }
    }
    return nullptr;
}

AColdSteelDoubleDoor* UIronMineOperationsSubsystem::FindShelterFrontDoor() const
{
    UWorld* World = GetWorld();
    if (!World) return nullptr;
    if (AColdSteelDoubleDoor* Cached = CachedShelterDoor.Get())
    {
        if (!Cached->IsActorBeingDestroyed()) return Cached;
        CachedShelterDoor.Reset();
    }
    const double Now = World->GetTimeSeconds();
    if (Now < NextShelterDoorScanAt) return nullptr;
    NextShelterDoorScanAt = Now + 1.0;
    if (!IsAnyPlayerNearIronMine(42000.f)) return nullptr;

    // SM_QRY_WorkerShelter front door sits near iron-mine local (-1351.4, 1380.9)
    const FVector ExpectedLoc = IronMineQuest::LocalToWorld(FVector(-1351.4, 1380.9, 0.0));
    AColdSteelDoubleDoor* Best = nullptr;
    double BestDistSq = FMath::Square(320.0);
    for (TActorIterator<AColdSteelDoubleDoor> It(World); It; ++It)
    {
        AColdSteelDoubleDoor* Door = *It;
        if (!IsValid(Door) || Door->IsActorBeingDestroyed() || !Door->ActorHasTag(TEXT("IronMineCampDoor"))) continue;
        const double DSq = FVector::DistSquared2D(Door->GetActorLocation(), ExpectedLoc);
        if (DSq < BestDistSq)
        {
            BestDistSq = DSq;
            Best = Door;
        }
    }
    CachedShelterDoor = Best;
    return Best;
}

void UIronMineOperationsSubsystem::CloseAutoControlledShelterDoorIfAny(bool bForce)
{
    if (!bShelterDoorAutoOpened) return;
    UWorld* World = GetWorld();
    AColdSteelDoubleDoor* Door = AutoControlledShelterDoor.Get();
    if (!IsValid(Door))
    {
        bShelterDoorAutoOpened = false;
        AutoControlledShelterDoor.Reset();
        return;
    }
    if (!bForce && World)
    {
        const FVector DoorLoc = Door->GetActorLocation();
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            const APlayerController* PC = It->Get();
            const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
            if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), DoorLoc) < FMath::Square(185.0))
            {
                return;
            }
        }
        for (int32 I = 0; I < 3; ++I)
        {
            if (const AIronMineWorker* W = Workers[I].Get())
            {
                if (Plans[I].Step == EWorkerStep::WalkingToShelter || Plans[I].Step == EWorkerStep::WalkingOutOfShelter)
                {
                    if (FVector::DistSquared2D(W->GetActorLocation(), DoorLoc) < FMath::Square(240.0))
                    {
                        return;
                    }
                }
            }
        }
    }
    Door->SetDoorOpenAuto(false, 1.f, !bForce);
    bShelterDoorAutoOpened = false;
    AutoControlledShelterDoor.Reset();
}

bool UIronMineOperationsSubsystem::TickShelterDoorForWorker(AIronMineWorker* Worker, bool bEntering)
{
    UWorld* World = GetWorld();
    if (!World || !IsValid(Worker)) return false;
    AColdSteelDoubleDoor* Door = AutoControlledShelterDoor.Get();
    if (!IsValid(Door)) Door = FindShelterFrontDoor();
    if (!IsValid(Door)) return false;

    const FVector Local = Door->GetActorTransform().InverseTransformPosition(Worker->GetActorLocation());
    const float TravelSign = bEntering ? 1.f : -1.f;
    const float SignedAlong = float(Local.X) * TravelSign;
    const float Lateral = FMath::Abs(float(Local.Y));
    const double Now = World->GetTimeSeconds();

    if (SignedAlong >= -210.f && SignedAlong <= 150.f && Lateral <= 160.f)
    {
        if (!Door->IsWindowOpen())
        {
            if (Door->SetDoorOpenAuto(true, TravelSign, true))
            {
                AutoControlledShelterDoor = Door;
                bShelterDoorAutoOpened = true;
                ShelterDoorOpenedAt = Now;
            }
        }
        const bool bDoorStillSwinging = !Door->IsDoorSwingClear() || (bShelterDoorAutoOpened && (Now - ShelterDoorOpenedAt) < 0.65);
        if (bDoorStillSwinging && SignedAlong >= -145.f && SignedAlong <= 30.f)
        {
            Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
            return true;
        }
        return false;
    }

    if (bShelterDoorAutoOpened && (SignedAlong > 165.f || FVector::DistSquared2D(Worker->GetActorLocation(), Door->GetActorLocation()) > FMath::Square(250.0)))
    {
        CloseAutoControlledShelterDoorIfAny(false);
    }
    return false;
}

bool UIronMineOperationsSubsystem::ComputeShelterAccessPoints(
    int32 RoleIdx, TArray<FVector>& OutEnterWaypoints, TArray<FVector>& OutExitWaypoints,
    FVector& OutSeatPos, float& OutSeatYaw) const
{
    OutEnterWaypoints.Reset();
    OutExitWaypoints.Reset();

    // Resolve exact runtime transform of SM_QRY_WorkerShelter (WS_XY=(-1700, 1240), WS_YAW=-68 deg, WS_Z=+29.5, 1F floor=+16 cm).
    FTransform ShelterTf;
    bool bFoundShelter = false;
    if (AActor* Compound = FindIronMineCompoundActor())
    {
        TInlineComponentArray<UStaticMeshComponent*> Meshes(Compound);
        for (const UStaticMeshComponent* Part : Meshes)
        {
            if (Part && Part->GetStaticMesh() && Part->GetStaticMesh()->GetFName() == FName(TEXT("SM_QRY_WorkerShelter")))
            {
                ShelterTf = Part->GetComponentTransform();
                bFoundShelter = true;
                break;
            }
        }
    }
    if (!bFoundShelter)
    {
        const FVector BaseW = IronMineLocalToWorld(-1700.0, 1240.0, 29.5);
        ShelterTf = FTransform(FRotator(0.f, IronMineQuest::LocalYawToWorld(-68.f), 0.f), BaseW);
    }

    // 1F Floor Z = +16.0 cm above Shelter origin; BodyMesh Z=-85.2 -> FloorZ + 87.7 cm seats boot soles 0.01 cm flush on 1F oak boards!
    const FVector YardOuter = ShelterTf.TransformPosition(FVector(0.0, 620.0, 88.0 - 20.0));
    const FVector StoopFoot = ShelterTf.TransformPosition(FVector(0.0, 560.0, -16.0 + 88.0));
    const FVector PorchTop  = ShelterTf.TransformPosition(FVector(0.0, 445.0,  16.0 + 88.0));
    const FVector DoorInner = ShelterTf.TransformPosition(FVector(0.0, 260.0,  16.0 + 88.0));

    FVector YardGrounded = YardOuter;
    YardGrounded.Z = SampleGroundZ(YardOuter.X, YardOuter.Y) + 88.0;

    const int32 Clamped = FMath::Clamp(RoleIdx, 0, 2);
    FVector SeatLocal;
    double SeatLocalYaw = 0.0;
    TArray<FVector> ExtraInner;
    if (Clamped == 0)
    {
        // South stool (88, -30) facing +Y (+90 deg): route cleanly west of Stool_N/Table/Stool_W -> ZERO furniture clipping!
        SeatLocal = FVector(88.0, -30.0, 16.0 + 87.7);
        SeatLocalYaw = 90.0;
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(-85.0, 210.0, 16.0 + 88.0)));
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(-95.0,  52.0, 16.0 + 88.0)));
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(-75.0, -85.0, 16.0 + 88.0)));
        ExtraInner.Add(ShelterTf.TransformPosition(FVector( 88.0, -85.0, 16.0 + 88.0)));
    }
    else if (Clamped == 1)
    {
        // West stool (6, 52) facing +X (0 deg): route cleanly west of Stool_N/Table -> ZERO furniture clipping!
        SeatLocal = FVector(6.0, 52.0, 16.0 + 87.7);
        SeatLocalYaw = 0.0;
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(-85.0, 210.0, 16.0 + 88.0)));
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(-85.0,  52.0, 16.0 + 88.0)));
    }
    else
    {
        // East stool (170, 52) facing -X (180 deg): route wide north-east clear of Stool_N (88,134) & bench (292,-36)!
        SeatLocal = FVector(170.0, 52.0, 16.0 + 87.7);
        SeatLocalYaw = 180.0;
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(195.0, 215.0, 16.0 + 88.0)));
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(225.0, 135.0, 16.0 + 88.0)));
        ExtraInner.Add(ShelterTf.TransformPosition(FVector(225.0,  60.0, 16.0 + 88.0)));
    }

    OutSeatPos = ShelterTf.TransformPosition(SeatLocal);
    OutSeatYaw = FRotator::NormalizeAxis(float(ShelterTf.GetRotation().Rotator().Yaw + SeatLocalYaw));

    OutEnterWaypoints = { YardGrounded, StoopFoot, PorchTop, DoorInner };
    for (const FVector& P : ExtraInner) OutEnterWaypoints.Add(P);
    OutEnterWaypoints.Add(OutSeatPos);

    for (int32 I = ExtraInner.Num() - 1; I >= 0; --I) OutExitWaypoints.Add(ExtraInner[I]);
    OutExitWaypoints.Add(DoorInner);
    OutExitWaypoints.Add(PorchTop);
    OutExitWaypoints.Add(StoopFoot);
    OutExitWaypoints.Add(YardGrounded);
    return bFoundShelter;
}

void UIronMineOperationsSubsystem::SpawnCampOperations()
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client || !Hills.IsValid() || !bAssetsReady || bOpsSpawned) return;
    if (!Hills->GetVillageSite().bPlaced) return;

    FActorSpawnParameters Params;
    Params.Owner = Hills.Get();
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

    // 1) Spawn Heavy Iron Ore Wagon on the dead-flat Gate Forecourt bay (local (-228, 1599), relZ=0.0 cm, +82.9..98.5 cm clear)
    const FVector WagonPos = IronMineLocalToWorld(-228.0, 1599.0, 0.0);
    AIronMineOreWagon* SpawnedWagon = World->SpawnActor<AIronMineOreWagon>(
        AIronMineOreWagon::StaticClass(), FTransform(FRotator(0.f, 96.f, 0.f), WagonPos), Params);
    if (!SpawnedWagon) return;

    WagonDistanceCm = IronMineOpsPaths::IronMineStagingDistCm;
    SpawnedWagon->SetAuthoritativeState(EIronMineWagonPhase::ParkedAtIronMine, false, WagonDistanceCm, 0.f);
    if (bPrePhysicsTickRegistered)
    {
        SpawnedWagon->PrimaryActorTick.AddPrerequisite(this, PrePhysicsTick);
    }
    Wagon = SpawnedWagon;

    // 2) Spawn 3 distinct Iron Mine Workers (visibly seated on SE camp stools off-duty, or cleanly at audited start aprons on-duty!)
    const float CurHourAtSpawn = Weather.IsValid() ? FMath::Clamp(Weather->NormalizedDayTime * 24.f, 0.f, 24.f) : 10.0f;
    const bool bSpawnOnDuty = (CurHourAtSpawn >= ShiftStartHour && CurHourAtSpawn < 18.25f);
    const FVector DayStartSpots[3] = {
        IronMineLocalToWorld(-1020.0, 1060.0, 88.0), // Role 0 PitMiner: ramp approach apron
        IronMineLocalToWorld( -260.0,-1295.0, 88.0), // Role 1 CrusherSmelter: crusher sorting apron (80 cm clear of CrusherShed!)
        IronMineLocalToWorld(  330.0,  220.0, 88.0), // Role 2 OreHaulerAndDriver: MineCart #2 unloading apron
    };
    const float DayStartYaws[3] = {
        IronMineQuest::LocalYawToWorld(-90.f),
        IronMineQuest::LocalYawToWorld(-3.5f),
        IronMineQuest::LocalYawToWorld(180.f),
    };
    for (int32 Role = 0; Role < 3; ++Role)
    {
        TArray<FVector> EnterWps, ExitWps;
        FVector SeatPos;
        float SeatYaw = 0.f;
        const bool bFromReal = ComputeShelterAccessPoints(Role, EnterWps, ExitWps, SeatPos, SeatYaw);

        const FVector SpawnLoc = bSpawnOnDuty ? DayStartSpots[Role] : SeatPos;
        const float SpawnYaw = bSpawnOnDuty ? DayStartYaws[Role] : SeatYaw;
        AIronMineWorker* Worker = World->SpawnActor<AIronMineWorker>(
            AIronMineWorker::StaticClass(), FTransform(FRotator(0.f, SpawnYaw, 0.f), SpawnLoc), Params);
        if (Worker)
        {
            Worker->InitializeRole(static_cast<EIronMineWorkerRole>(Role));
            if (bPrePhysicsTickRegistered)
            {
                Worker->PrimaryActorTick.AddPrerequisite(this, PrePhysicsTick);
            }
            Workers[Role] = Worker;
        }
        Plans[Role] = FWorkerPlan{};
        if (bSpawnOnDuty)
        {
            Plans[Role].Step = EWorkerStep::WalkingToPrimary;
            Plans[Role].WaypointIdx = 0;
            Plans[Role].Waypoints.Reset();
            if (Role == 0)
            {
                ComputeOreStrikePose(-550.0, 395.0, -720.0, 320.0, Plans[Role].WorkSpot, Plans[Role].WorkYaw, Plans[Role].ImpactPoint);
                Plans[Role].Waypoints = {
                    IronMineLocalToWorld(-620.0, 1055.0, 88.0),
                    IronMineLocalToWorld(-600.0,  760.0, 88.0),
                    IronMineLocalToWorld(-600.0,  490.0, 88.0),
                    Plans[Role].WorkSpot,
                };
            }
            else if (Role == 1)
            {
                Plans[Role].Waypoints = {
                    IronMineLocalToWorld(-500.0, -1310.0, 88.0),
                    IronMineLocalToWorld(-660.0, -1290.0, 88.0),
                    IronMineLocalToWorld(-710.0, -1210.0, 88.0),
                };
                Plans[Role].WorkSpot = IronMineLocalToWorld(-710.0, -1210.0, 88.0);
                Plans[Role].WorkYaw = IronMineQuest::LocalYawToWorld(164.0f);
                Plans[Role].ImpactPoint = IronMineLocalToWorld(-765.0, -1192.0, 64.0);
            }
            else
            {
                Plans[Role].Waypoints = { IronMineLocalToWorld(330.0, 220.0, 88.0) };
                Plans[Role].WorkSpot = IronMineLocalToWorld(330.0, 220.0, 88.0);
                Plans[Role].WorkYaw = IronMineQuest::LocalYawToWorld(180.f);
            }
        }
        else
        {
            Plans[Role].Step = EWorkerStep::RestingInShelter;
            Plans[Role].WorkSpot = SeatPos;
            Plans[Role].WorkYaw = SeatYaw;
            Plans[Role].bSeatedFromRealBuilding = bFromReal;
        }
    }

    bSettledInitialDayBaseline = false;
    bOpsSpawned = true;
    UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS spawned 3 workers + heavy iron ore wagon at restored Redridge Iron Mine (onDuty=%d)"), bSpawnOnDuty ? 1 : 0);
}

void UIronMineOperationsSubsystem::DespawnCampOperations()
{
    CloseAutoControlledGateIfAny();
    CloseAutoControlledTavernDoorIfAny(true);
    CloseAutoControlledShelterDoorIfAny(true);
    if (AIronMineOreWagon* W = Wagon.Get())
    {
        if (bPrePhysicsTickRegistered) W->PrimaryActorTick.RemovePrerequisite(this, PrePhysicsTick);
        if (!W->IsActorBeingDestroyed()) W->Destroy();
    }
    Wagon.Reset();

    for (int32 I = 0; I < 3; ++I)
    {
        if (AIronMineWorker* Worker = Workers[I].Get())
        {
            if (bPrePhysicsTickRegistered) Worker->PrimaryActorTick.RemovePrerequisite(this, PrePhysicsTick);
            if (!Worker->IsActorBeingDestroyed()) Worker->Destroy();
        }
        Workers[I].Reset();
        Plans[I] = FWorkerPlan{};
    }
    bOpsSpawned = false;
    bSettledInitialDayBaseline = false;
    ActiveDeliveryDay = -1;
    TavernArrivalDay = -1;
    BlockedNoticeDay = -1;
    WagonDistanceCm = 0.f;
    CachedEastGate.Reset();
    CachedTavernDoor.Reset();
    CachedIronMineCompound.Reset();
    CachedShelterDoor.Reset();
}

void UIronMineOperationsSubsystem::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
}

void UIronMineOperationsSubsystem::TickPrePhysics(float DeltaTime)
{
    UWorld* World = GetWorld();
    if (!World) return;

    // On multiplayer clients, resolve Hills (1s throttle); replicated workers & wagon self-manage async visuals.
    if (World->GetNetMode() == NM_Client)
    {
        const double Now = World->GetTimeSeconds();
        if (Now >= NextClientResolveAt)
        {
            NextClientResolveAt = Now + 1.0;
            ResolveWorldActors();
        }
        return;
    }

    ResolveWorldActors();
    if (!Hills.IsValid() || !Hills->bSurfaceReady) return;

    if (!Hills->IsIronMineRepaired())
    {
        if (bOpsSpawned) DespawnCampOperations();
        return;
    }

    if (!bAssetsReady)
    {
        RequestOpsAssets();
        return;
    }

    if (!bOpsSpawned)
    {
        SpawnCampOperations();
        if (!bOpsSpawned) return;
    }

    TickAuthoritySchedule(FMath::Clamp(DeltaTime, 0.f, 0.25f));
}

bool UIronMineOperationsSubsystem::IsAnyOtherSupplyWagonNearGate(const AVillageDefenseSection* Gate) const
{
    UWorld* World = GetWorld();
    if (!World || !IsValid(Gate)) return false;
    const FVector GateLoc = Gate->GetActorLocation();
    const double KeepOpenDistSq = FMath::Square(1850.0);
    for (TActorIterator<ALumberMillTimberWagon> It(World); It; ++It)
    {
        if (IsValid(*It) && !It->IsActorBeingDestroyed() && It->IsInTransit() &&
            FVector::DistSquared2D(It->GetActorLocation(), GateLoc) <= KeepOpenDistSq)
        {
            return true;
        }
    }
    for (TActorIterator<AQuarryStoneWagon> It(World); It; ++It)
    {
        if (IsValid(*It) && !It->IsActorBeingDestroyed() && It->IsInTransit() &&
            FVector::DistSquared2D(It->GetActorLocation(), GateLoc) <= KeepOpenDistSq)
        {
            return true;
        }
    }
    return false;
}

void UIronMineOperationsSubsystem::CloseAutoControlledGateIfAny()
{
    if (!bGateAutoOpenedForPass) return;
    if (AVillageDefenseSection* Gate = AutoControlledGate.Get())
    {
        if (IsAnyOtherSupplyWagonNearGate(Gate))
        {
            bGateAutoOpenedForPass = false;
            AutoControlledGate.Reset();
            return;
        }
        if (Gate->GetHealth() > 0.f)
        {
            if (auto* WoodGate = Cast<AVillageDefenseGate>(Gate)) WoodGate->SetDoorOpen(false);
            else if (auto* IronGate = Cast<AHighVillageGate>(Gate)) IronGate->SetDoorOpen(false);
        }
    }
    bGateAutoOpenedForPass = false;
    AutoControlledGate.Reset();
}

bool UIronMineOperationsSubsystem::TickEastGateForWagon(AIronMineOreWagon* W, bool bReturning)
{
    UWorld* World = GetWorld();
    if (!World || !IsValid(W) || !Hills.IsValid() || !Hills->GetVillageSite().bPlaced) return false;

    const auto& Village = Hills->GetVillageSite();
    const FVector2D EastGateXY = Village.World(Village.WallHalfSize().X, Village.GateY(1.0));
    const FVector2D InwardDir(-Village.Axis.X, -Village.Axis.Y);
    const FVector2D TravelDir = bReturning ? Village.Axis : InwardDir;
    const FVector2D SideDir(-TravelDir.Y, TravelDir.X);

    AVillageDefenseSection* EastGate = CachedEastGate.Get();
    if (!IsValid(EastGate) || EastGate->IsActorBeingDestroyed() || EastGate->GetHealth() <= 0.f)
    {
        EastGate = nullptr;
        CachedEastGate.Reset();
        const double Now = World->GetTimeSeconds();
        if (Now >= NextEastGateScanAt)
        {
            NextEastGateScanAt = Now + 1.0;
            double BestDistSq = FMath::Square(1200.0);
            auto ConsiderGate = [&](AVillageDefenseSection* Candidate)
            {
                if (!IsValid(Candidate) || Candidate->IsActorBeingDestroyed() || Candidate->GetHealth() <= 0.f) return;
                const FVector Loc = Candidate->GetActorLocation();
                const double DSq = FVector2D::DistSquared(FVector2D(Loc.X, Loc.Y), EastGateXY);
                if (DSq < BestDistSq)
                {
                    BestDistSq = DSq;
                    EastGate = Candidate;
                }
            };
            for (TActorIterator<AVillageDefenseGate> It(World); It; ++It) ConsiderGate(*It);
            for (TActorIterator<AHighVillageGate> It(World); It; ++It) ConsiderGate(*It);
            CachedEastGate = EastGate;
        }
    }

    if (!EastGate)
    {
        bGateAutoOpenedForPass = false;
        AutoControlledGate.Reset();
        return false;
    }

    const FVector GateLoc = EastGate->GetActorLocation();
    const FVector WagonLoc = W->GetActorLocation();
    const FVector2D Delta(WagonLoc.X - GateLoc.X, WagonLoc.Y - GateLoc.Y);
    const double SignedAlong = FVector2D::DotProduct(Delta, TravelDir);
    const double Lateral = FMath::Abs(FVector2D::DotProduct(Delta, SideDir));

    if (SignedAlong >= -1600.0 && SignedAlong <= 1050.0 && Lateral <= 700.0)
    {
        bool bIsOpen = true;
        if (auto* WoodGate = Cast<AVillageDefenseGate>(EastGate))
        {
            WoodGate->SetDoorOpen(true);
            bIsOpen = WoodGate->IsDoorOpen() && !WoodGate->BlocksPassage();
        }
        else if (auto* IronGate = Cast<AHighVillageGate>(EastGate))
        {
            IronGate->SetDoorOpen(true);
            bIsOpen = IronGate->IsDoorOpen() && !IronGate->BlocksPassage();
        }
        AutoControlledGate = EastGate;
        bGateAutoOpenedForPass = true;

        if (!bIsOpen && SignedAlong >= -700.0 && SignedAlong <= 120.0)
        {
            return true;
        }
        return false;
    }

    if (bGateAutoOpenedForPass && (SignedAlong > 1050.0 || Delta.SizeSquared() > FMath::Square(1850.0)))
    {
        CloseAutoControlledGateIfAny();
    }
    return false;
}

AColdSteelDoubleDoor* UIronMineOperationsSubsystem::FindTavernFrontDoor() const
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

void UIronMineOperationsSubsystem::CloseAutoControlledTavernDoorIfAny(bool bForce)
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
            if (IsValid(Pawn) && FVector::DistSquared2D(Pawn->GetActorLocation(), DoorLoc) < FMath::Square(185.0))
            {
                return;
            }
        }
        for (TActorIterator<ALumberMillWorker> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0))
            {
                return;
            }
        }
        for (TActorIterator<AQuarryWorker> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0))
            {
                return;
            }
        }
        for (TActorIterator<AWitchHutResearcher> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0))
            {
                return;
            }
        }
        for (TActorIterator<AHunterLodgeNpc> It(World); It; ++It)
        {
            if (IsValid(*It) && FVector::DistSquared2D(It->GetActorLocation(), DoorLoc) < FMath::Square(220.0))
            {
                return;
            }
        }
    }
    Door->SetDoorOpenAuto(false, 1.f, !bForce);
    bTavernDoorAutoOpened = false;
    AutoControlledTavernDoor.Reset();
}

bool UIronMineOperationsSubsystem::TickTavernDoorForWorker(AIronMineWorker* Worker, bool bEntering)
{
    UWorld* World = GetWorld();
    if (!World || !IsValid(Worker)) return false;

    AColdSteelDoubleDoor* Door = AutoControlledTavernDoor.Get();
    if (!IsValid(Door)) Door = FindTavernFrontDoor();
    if (!IsValid(Door)) return false;

    const FVector Local = Door->GetActorTransform().InverseTransformPosition(Worker->GetActorLocation());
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
        const bool bDoorStillSwinging = !Door->IsDoorSwingClear() || (bTavernDoorAutoOpened && (Now - TavernDoorOpenedAt) < 0.72);
        if (bDoorStillSwinging && SignedAlong >= -145.f && SignedAlong <= 30.f)
        {
            Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
            return true;
        }
        return false;
    }

    if (bTavernDoorAutoOpened && (SignedAlong > 165.f || FVector::DistSquared2D(Worker->GetActorLocation(), Door->GetActorLocation()) > FMath::Square(250.0)))
    {
        CloseAutoControlledTavernDoorIfAny(false);
    }
    return false;
}

void UIronMineOperationsSubsystem::ComputeTavernAccessPoints(
    FVector& OutForecourtTurn, FVector& OutDoorOuter, FVector& OutDoorInner, FVector& OutAisle, FVector& OutSeatPos, float& OutSeatYaw) const
{
    if (Hills.IsValid())
    {
        if (AActor* Tavern = Hills->GetStreamedTavern())
        {
            const FTransform Tf = Tavern->GetActorTransform();
            const bool bRepaired = Hills->IsTavernRepaired();
            // Dedicated unoccupied 4th Tavern stool at East-Front Table (367, -251, -1.7), 165-deg R=80 stool:
            //   - Tavern local (+289.7, -230.3, FloorZ=-2.3) -> SeatZ = -2.3 + 87.7 = +85.4 cm, facing -15 deg into table!
            //   - Zero overlap with LumberMill (+61.2,+49.3), Quarry (+165.7,+26.8), or WitchHut (+124,+180) at Center Table T4_C!
            // Bay 2<->Bay 3 pedestrian aisle turn point (+745, -635) routes IronMine driver straight north from Bay 3's
            // Left (-Y) side completely clear of Bay 2 & Bay 3 draft horses before turning west onto the Tavern apron!
            const FVector TurnL(745.0, -635.0, 88.0);
            const FVector DoorOutL(0.0, -585.0, 88.0);
            const FVector DoorInL(0.0, -315.0, 88.0);
            const FVector AisleL = bRepaired ? FVector(165.0, -245.0, 88.0) : FVector(120.0, -210.0, 88.0);
            const FVector SeatL = bRepaired ? FVector(289.7, -230.3, 85.4) : FVector(255.0, -210.0, 86.5);
            const double LocalYaw = -15.0;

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
        const double Z = SampleGroundZ(W.X, W.Y);
        return FVector(W.X, W.Y, Z + ZOff);
    };
    OutForecourtTurn = VPt(-504.0, 2261.0, 88.0);
    OutDoorOuter = VPt(-1235.0, 2380.0, 88.0);
    OutDoorInner = VPt(-1215.0, 2620.0, 88.0);
    OutAisle = VPt(-1045.0, 2690.0, 88.0);
    OutSeatPos = VPt(-920.0, 2705.0, 85.8);
    OutSeatYaw = -15.f;
}

void UIronMineOperationsSubsystem::BroadcastSupplyBlockedNotice(bool bNightInvasion, int32 RemainingRaiders)
{
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client) return;
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        if (!IsValid(PC)) continue;
        if (PC->IsLocalController())
        {
            if (auto* GI = World->GetGameInstance())
            {
                if (auto* Model = GI->GetSubsystem<UColdSteelStatusModel>())
                {
                    const FString Detail = (RemainingRaiders > 0)
                        ? FString::Printf(TEXT("仍有 %d 只入侵怪物未清除 · 运铁马车无法通行，今日暂停供矿"), RemainingRaiders)
                        : (bNightInvasion ? TEXT("夜间怪物入侵进行中 · 运铁车队暂避酒馆，清剿后自动恢复")
                                          : TEXT("村庄入侵威胁未解除 · 运铁车队暂停通行"));
                    Model->PostBannerNotice(TEXT("铁矿补给线受阻"), Detail, TEXT("Icons/iron_ore.png"), 5.2f, EColdSteelNoticeTone::Danger);
                }
            }
        }
        else if (auto* PS = PC->GetPlayerState<AColdSteelPlayerState>())
        {
            PS->ClientNotifyIronMineSupplyBlocked(bNightInvasion, RemainingRaiders);
        }
    }
}

void UIronMineOperationsSubsystem::TickAuthoritySchedule(float DeltaSeconds)
{
    if (!Hills.IsValid() || !Weather.IsValid()) return;
    const auto* Raid = GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
    if (Raid && !Raid->GetVillageAlert().IsSet()) return;
    const int32 CurrentDay = Weather->GetScheduleDay();
    const float CurrentHour = FMath::Clamp(Weather->NormalizedDayTime * 24.f, 0.f, 24.f);

    if (!bSettledInitialDayBaseline)
    {
        bSettledInitialDayBaseline = true;
        if (Hills->GetIronMineLastSettledDay() < 0)
        {
            const int32 InitialSettled = (CurrentHour >= DispatchHour) ? CurrentDay : (CurrentDay - 1);
            if (InitialSettled >= 0)
            {
                Hills->CommitIronMineLastSettledDay(InitialSettled);
            }
        }
    }

    const bool bInvasionBlocked = Raid && Raid->HasUnresolvedInvasion();
    const bool bNightRaid = Raid && Raid->IsNightRaidActive();
    const int32 RemainingRaiders = Raid ? Raid->GetLivingRaiderCount() : 0;

    TickWagonJourney(DeltaSeconds, CurrentDay, CurrentHour, bInvasionBlocked, bNightRaid, RemainingRaiders);
    for (int32 Role = 0; Role < 3; ++Role)
    {
        TickWorkerRoutine(Role, DeltaSeconds, CurrentHour, bInvasionBlocked);
    }
}

void UIronMineOperationsSubsystem::TickWagonJourney(float DeltaSeconds, int32 CurrentDay, float CurrentHour,
    bool bInvasionBlocked, bool bNightRaid, int32 RemainingRaiders)
{
    AIronMineOreWagon* W = Wagon.Get();
    if (!IsValid(W) || !Hills.IsValid()) return;

    W->SetSupplyBlockState(bInvasionBlocked, bNightRaid, RemainingRaiders);

    const float RouteLen = FMath::Max(1000.f, W->GetRouteTotalCm());
    const float TavernStopDistCm = FMath::Max(IronMineOpsPaths::IronMineStagingDistCm + 100.f, RouteLen - 360.f);
    const EIronMineWagonPhase Phase = W->GetPhase();
    const int32 LastSettledDay = Hills->GetIronMineLastSettledDay();
    const uint64 ExtRanks = Hills->GetOutpostUpgradeRanksExt();
    const float LoadedSpeedCm = VillageOutpostUpgrades::IronMineLoadedSpeedCmPerSec(ExtRanks);
    const float EmptySpeedCm = VillageOutpostUpgrades::IronMineEmptySpeedCmPerSec(ExtRanks);
    const bool bHasRescueConvoy = VillageOutpostUpgrades::HasEmergencyConvoy(ExtRanks, VillageOutpostUpgrades::EOutpost::IronMine);

    // 1. Day-skip / sleep catch-up, unresolved-invasion forfeit, or Lv2 Emergency Convoy 70% noon rescue!
    if (bInvasionBlocked)
    {
        const bool bFinishingInVillage = (Phase == EIronMineWagonPhase::OutboundToVillage) && (WagonDistanceCm >= RouteLen * 0.80f);
        const int32 ForfeitDay = (CurrentHour >= IronMineOpsPaths::DispatchCutoffHour && !bFinishingInVillage) ? CurrentDay : (CurrentDay - 1);
        if (ForfeitDay > LastSettledDay)
        {
            if (!Hills->RecordConvoyForfeit(false, ForfeitDay, bHasRescueConvoy, true)) return;
            UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS Day %d iron ore delivery blocked by invasion (raiders=%d, night=%d, rescueEligible=%d)"),
                ForfeitDay, RemainingRaiders, bNightRaid ? 1 : 0, bHasRescueConvoy ? 1 : 0);
        }
    }
    else
    {
        const int32 MaxCatchUpDay = (CurrentHour >= IronMineOpsPaths::DispatchCutoffHour && Phase == EIronMineWagonPhase::ParkedAtIronMine)
            ? CurrentDay : (CurrentDay - 1);
        if (MaxCatchUpDay > LastSettledDay)
        {
            const int32 StartDay = FMath::Max(LastSettledDay + 1, MaxCatchUpDay - 13);
            for (int32 D = StartDay; D <= MaxCatchUpDay; ++D)
            {
                SettleDeliveryDayForAllPlayers(D, true, 100);
            }
        }
    }

    const int32 UpdatedSettled = Hills->GetIronMineLastSettledDay();

    if (Phase == EIronMineWagonPhase::ParkedAtIronMine)
    {
        const bool bDueToday = (CurrentHour >= DispatchHour) && (CurrentDay > UpdatedSettled);
        if (bDueToday)
        {
            if (bInvasionBlocked)
            {
                if (BlockedNoticeDay != CurrentDay)
                {
                    BlockedNoticeDay = CurrentDay;
                    BroadcastSupplyBlockedNotice(bNightRaid, RemainingRaiders);
                    UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS Day %d 15:50 dispatch BLOCKED (raiders=%d, night=%d)"),
                        CurrentDay, RemainingRaiders, bNightRaid ? 1 : 0);
                }
                W->SetDriverWorker(nullptr);
                W->SetAuthoritativeState(EIronMineWagonPhase::ParkedAtIronMine, true, IronMineOpsPaths::IronMineStagingDistCm, 0.f);
                return;
            }

            if (CurrentHour < IronMineOpsPaths::DispatchCutoffHour)
            {
                // Wait for Role 2 to walk up and finish climbing onto the driver seat!
                const FWorkerPlan& DriverPlan = Plans[2];
                const AIronMineWorker* Driver = Workers[2].Get();
                const bool bDriverBoarded = !IsValid(Driver)
                    || (DriverPlan.Step == EWorkerStep::BoardingAtIronMine && DriverPlan.StepTimer <= 0.f)
                    || DriverPlan.Step == EWorkerStep::DrivingWagon;
                if (bDriverBoarded)
                {
                    ActiveDeliveryDay = CurrentDay;
                    WagonDistanceCm = IronMineOpsPaths::IronMineStagingDistCm;
                    W->SetDriverWorker(Workers[2].Get());
                    W->SetAuthoritativeState(EIronMineWagonPhase::OutboundToVillage, true, WagonDistanceCm, LoadedSpeedCm);
                    UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS Day %d 15:50 loaded iron ore wagon departed Redridge Iron Mine (%.0f cm/s, ETA ~17:57)!"),
                        CurrentDay, LoadedSpeedCm);
                }
                else
                {
                    W->SetDriverWorker((DriverPlan.Step == EWorkerStep::BoardingAtIronMine) ? Workers[2].Get() : nullptr);
                    W->SetAuthoritativeState(EIronMineWagonPhase::ParkedAtIronMine, true, IronMineOpsPaths::IronMineStagingDistCm, 0.f);
                }
                return;
            }
        }

        const bool bShowPreload = (CurrentDay > UpdatedSettled) && (CurrentHour >= 13.5f && CurrentHour < DispatchHour);
        W->SetDriverWorker(nullptr);
        W->SetAuthoritativeState(EIronMineWagonPhase::ParkedAtIronMine, bShowPreload, IronMineOpsPaths::IronMineStagingDistCm, 0.f);
        return;
    }

    if (Phase == EIronMineWagonPhase::OutboundToVillage)
    {
        if (bInvasionBlocked && WagonDistanceCm < RouteLen * 0.80f)
        {
            if (BlockedNoticeDay != CurrentDay)
            {
                BlockedNoticeDay = CurrentDay;
                BroadcastSupplyBlockedNotice(bNightRaid, RemainingRaiders);
            }
            W->SetAuthoritativeState(EIronMineWagonPhase::OutboundToVillage, true, WagonDistanceCm, 0.f);
            return;
        }

        const bool bWaitGate = TickEastGateForWagon(W, false);
        if (bWaitGate)
        {
            W->SetAuthoritativeState(EIronMineWagonPhase::OutboundToVillage, true, WagonDistanceCm, 0.f);
            return;
        }

        WagonDistanceCm += LoadedSpeedCm * DeltaSeconds;
        if (WagonDistanceCm >= TavernStopDistCm)
        {
            WagonDistanceCm = TavernStopDistCm;
            const int32 CreditDay = (ActiveDeliveryDay >= 0) ? ActiveDeliveryDay : CurrentDay;
            SettleDeliveryDayForAllPlayers(CreditDay, false, 100);
            TavernArrivalDay = CurrentDay;
            ActiveDeliveryDay = -1;
            W->SetDriverWorker(nullptr);
            W->SetAuthoritativeState(EIronMineWagonPhase::ParkedAtTavern, false, WagonDistanceCm, 0.f);
            CloseAutoControlledGateIfAny();
            UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS iron ore wagon arrived at Tavern Bay 3 (Day %d, %.2fh, +%d iron_ore); Role 2 resting overnight"),
                CreditDay, CurrentHour, VillageOutpostUpgrades::DailyIronOreQuota(ExtRanks));
        }
        else
        {
            W->SetAuthoritativeState(EIronMineWagonPhase::OutboundToVillage, true, WagonDistanceCm, LoadedSpeedCm);
        }
        return;
    }

    if (Phase == EIronMineWagonPhase::ParkedAtTavern)
    {
        const FWorkerPlan& DriverPlan = Plans[2];
        W->SetDriverWorker((DriverPlan.Step == EWorkerStep::BoardingAtTavern) ? Workers[2].Get() : nullptr);
        W->SetAuthoritativeState(EIronMineWagonPhase::ParkedAtTavern, false, TavernStopDistCm, 0.f);

        if (bInvasionBlocked)
        {
            if (CurrentHour >= DispatchHour && CurrentDay > Hills->GetIronMineLastSettledDay() && BlockedNoticeDay != CurrentDay)
            {
                BlockedNoticeDay = CurrentDay;
                BroadcastSupplyBlockedNotice(bNightRaid, RemainingRaiders);
                UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS Day %d iron ore quota blocked: wagon stranded at Tavern by %d raiders"),
                    CurrentDay, RemainingRaiders);
            }
            return;
        }

        const bool bNextMorningReady = (CurrentHour >= MorningClearHour) &&
            (CurrentDay > TavernArrivalDay || (TavernArrivalDay < 0) || CurrentHour < 13.5f);
        if (bNextMorningReady)
        {
            const bool bDriverBoarded = !Workers[2].IsValid() ||
                (DriverPlan.Step == EWorkerStep::BoardingAtTavern && DriverPlan.StepTimer <= 0.f);
            if (bDriverBoarded)
            {
                WagonDistanceCm = TavernStopDistCm;
                W->SetDriverWorker(Workers[2].Get());
                W->SetAuthoritativeState(EIronMineWagonPhase::ReturningToIronMine, false, WagonDistanceCm, -EmptySpeedCm);
                UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS morning clear (Day %d %.2fh): Role 2 boarded empty ore wagon for return to Redridge Iron Mine (%.0f cm/s)"),
                    CurrentDay, CurrentHour, EmptySpeedCm);
            }
        }
        return;
    }

    if (Phase == EIronMineWagonPhase::ReturningToIronMine)
    {
        const bool bWaitGate = TickEastGateForWagon(W, true);
        if (bWaitGate)
        {
            W->SetAuthoritativeState(EIronMineWagonPhase::ReturningToIronMine, false, WagonDistanceCm, 0.f);
            return;
        }

        WagonDistanceCm -= EmptySpeedCm * DeltaSeconds;
        if (WagonDistanceCm <= IronMineOpsPaths::IronMineStagingDistCm)
        {
            WagonDistanceCm = IronMineOpsPaths::IronMineStagingDistCm;
            ActiveDeliveryDay = -1;
            W->SetDriverWorker(nullptr);
            W->SetAuthoritativeState(EIronMineWagonPhase::ParkedAtIronMine, false, WagonDistanceCm, 0.f);
            CloseAutoControlledGateIfAny();
            UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS empty iron ore wagon returned to Redridge Iron Mine Gate Forecourt bay"));
        }
        else
        {
            W->SetAuthoritativeState(EIronMineWagonPhase::ReturningToIronMine, false, WagonDistanceCm, -EmptySpeedCm);
        }
    }
}

void UIronMineOperationsSubsystem::SettleDeliveryDayForAllPlayers(int32 DeliveryDay, bool bCatchUp, int32 ScalePct)
{
    const bool bRescue = (ScalePct > 0 && ScalePct < 100);
    if (!Hills.IsValid() || (!bRescue && DeliveryDay <= Hills->GetIronMineLastSettledDay())) return;
    UWorld* World = GetWorld();
    if (!World || World->GetNetMode() == NM_Client) return;

    const FGuid WorldId = Hills->WorldId;
    const uint32 Generation = Hills->GetIronMineQuestState().Generation;
    const uint64 ExtRanks = Hills->GetOutpostUpgradeRanksExt();
    const int32 BaseQuota = VillageOutpostUpgrades::ScaledCount(VillageOutpostUpgrades::DailyIronOreQuota(ExtRanks), ScalePct);

    if (!bRescue && !Hills->CommitIronMineLastSettledDay(DeliveryDay))
    {
        UE_LOG(LogTemp, Warning, TEXT("IRONMINE_OPS aborted credit for Day %d: failed saving IronMineLastSettledDay"), DeliveryDay);
        return;
    }

    int32 CreditedPeers = 0;
    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        APlayerController* PC = It->Get();
        if (!IsValid(PC)) continue;
        if (AColdSteelPlayerState* PS = PC->GetPlayerState<AColdSteelPlayerState>())
        {
            PS->GrantIronMineOreDelivery(WorldId, Generation, DeliveryDay, BaseQuota, ExtRanks, ScalePct);
            ++CreditedPeers;
        }
    }

    UE_LOG(LogTemp, Display, TEXT("IRONMINE_OPS settled Day %d (+%d iron_ore x %d players, catchUp=%d, scale=%d%%, extRanks=0x%llx)"),
        DeliveryDay, BaseQuota, CreditedPeers, bCatchUp ? 1 : 0, ScalePct, ExtRanks);
}

void UIronMineOperationsSubsystem::MoveWorkerAlongWaypoints(int32 RoleIdx, float DeltaSeconds, float SpeedCmPerSec, bool bCarryingOre, bool bUseWaypointZ)
{
    AIronMineWorker* Worker = Workers[RoleIdx].Get();
    FWorkerPlan& Plan = Plans[RoleIdx];
    if (!IsValid(Worker) || Plan.WaypointIdx >= Plan.Waypoints.Num()) return;

    const FVector Current = Worker->GetActorLocation();
    const FVector Target = Plan.Waypoints[Plan.WaypointIdx];
    FVector Delta = Target - Current;
    Delta.Z = 0.0;
    const double Dist2D = Delta.Size();

    const bool bIsFinalWaypoint = (Plan.WaypointIdx + 1 >= Plan.Waypoints.Num());
    const double ArriveDistCm = bIsFinalWaypoint ? 6.0 : 18.0;
    if (Dist2D <= ArriveDistCm)
    {
        if (bIsFinalWaypoint && Dist2D > 0.5)
        {
            const double FinalZ = bUseWaypointZ ? Target.Z : (SampleGroundZ(Target.X, Target.Y) + 88.0);
            Worker->SetActorLocation(FVector(Target.X, Target.Y, FinalZ));
        }
        ++Plan.WaypointIdx;
        return;
    }

    const float Tempo = Hills.IsValid()
        ? VillageOutpostUpgrades::WorkerActionRateScale(Hills->GetOutpostUpgradeRanksExt(), VillageOutpostUpgrades::EOutpost::IronMine)
        : 1.f;
    const float ScaledSpeed = SpeedCmPerSec * Tempo;
    const double Step = FMath::Min(Dist2D, double(ScaledSpeed) * double(DeltaSeconds));
    const FVector Dir = Delta / Dist2D;
    const FVector NextXY = Current + Dir * Step;
    double NextZ = Current.Z;
    if (bUseWaypointZ)
    {
        const double AlphaZ = FMath::Clamp(Step / FMath::Max(1.0, Dist2D), 0.0, 1.0);
        NextZ = FMath::Lerp(Current.Z, Target.Z, AlphaZ);
    }
    else
    {
        const double GroundZ = SampleGroundZ(NextXY.X, NextXY.Y);
        NextZ = GroundZ + 88.0;
    }
    const FVector NextPos(NextXY.X, NextXY.Y, NextZ);
    const FRotator GoalRot(0.f, FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X)), 0.f);
    const FRotator NewRot = FMath::RInterpTo(Worker->GetActorRotation(), GoalRot, DeltaSeconds, 7.5f);

    Worker->SetActorLocationAndRotation(NextPos, NewRot);
    Worker->SetServerPresentation(
        bCarryingOre ? EQuarryWorkerAnimState::CarryStoneWalk : EQuarryWorkerAnimState::Walk,
        bCarryingOre ? EIronMineWorkerTool::CarriedIronOre : EIronMineWorkerTool::None,
        ScaledSpeed,
        false,
        FVector::ZeroVector,
        nullptr);
}

void UIronMineOperationsSubsystem::TickWorkerRoutine(int32 RoleIdx, float DeltaSeconds, float CurrentHour, bool bInvasionBlocked)
{
    AIronMineWorker* Worker = Workers[RoleIdx].Get();
    if (!IsValid(Worker)) return;
    const float WorkerTempo = Hills.IsValid()
        ? VillageOutpostUpgrades::WorkerActionRateScale(Hills->GetOutpostUpgradeRanksExt(), VillageOutpostUpgrades::EOutpost::IronMine)
        : 1.f;
    Worker->SetWorkTempoScale(WorkerTempo);
    FWorkerPlan& Plan = Plans[RoleIdx];

    // Role 2 (OreHaulerAndDriver): grounded boarding, wagon driving, alighting, Tavern overnight sit on East-front stool, 06:30 return!
    if (RoleIdx == 2 && Wagon.IsValid())
    {
        auto GetServerNow = [this]() -> float
        {
            UWorld* W = GetWorld();
            if (W && W->GetGameState()) return float(W->GetGameState()->GetServerWorldTimeSeconds());
            return W ? float(W->GetTimeSeconds()) : 0.f;
        };
        auto ComputeWagonSideStage = [&](bool bRightSide, FVector& OutLoc, FRotator& OutRot)
        {
            const FVector StageXY = WagonTransfer::ComputeGroundStagingXYWorld(Wagon.Get(), bRightSide);
            const double GroundZ = SampleGroundZ(StageXY.X, StageXY.Y);
            WagonTransfer::ComputeGroundStagingPose(Wagon.Get(), bRightSide, GroundZ, OutLoc, OutRot);
        };

        const EIronMineWagonPhase WPhase = Wagon->GetPhase();
        if (WPhase == EIronMineWagonPhase::OutboundToVillage || WPhase == EIronMineWagonPhase::ReturningToIronMine)
        {
            Plan.Step = EWorkerStep::DrivingWagon;
            Plan.TransferMode = EWagonTransferMode::Seated;
            Plan.TransferStartServerTime = -1.f;
            Worker->SetServerPresentation(
                EQuarryWorkerAnimState::DriveWagon,
                EIronMineWorkerTool::None,
                0.f,
                false,
                FVector::ZeroVector,
                Wagon.Get());
            return;
        }
        if (WPhase == EIronMineWagonPhase::ParkedAtTavern)
        {
            const int32 CurrentDay = Weather.IsValid() ? Weather->GetScheduleDay() : 0;
            const bool bNextMorningReady = (CurrentHour >= MorningClearHour) &&
                (CurrentDay > TavernArrivalDay || (TavernArrivalDay < 0) || CurrentHour < 13.5f) &&
                !bInvasionBlocked;

            if (Plan.Step == EWorkerStep::SittingInTavern && !bNextMorningReady)
            {
                CloseAutoControlledTavernDoorIfAny(false);
                if (FVector::DistSquared(Worker->GetActorLocation(), Plan.WorkSpot) > 4.0)
                {
                    Worker->SetActorLocationAndRotation(Plan.WorkSpot, FRotator(0.f, Plan.WorkYaw, 0.f));
                }
                Worker->SetServerPresentation(EQuarryWorkerAnimState::SitTavern, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
                return;
            }

            FVector ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos;
            float SeatYaw = 0.f;
            ComputeTavernAccessPoints(ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos, SeatYaw);

            // IronMine driver alights/boards on Bay 3 Left (-Y) side into the Bay 2<->Bay 3 pedestrian aisle!
            FVector StageLoc;
            FRotator StageRot;
            ComputeWagonSideStage(/*bRightSide=*/false, StageLoc, StageRot);

            if (Plan.Step == EWorkerStep::DrivingWagon)
            {
                Plan.Step = EWorkerStep::AlightingAtTavern;
                Plan.TransferMode = EWagonTransferMode::AlightLeft;
                Plan.TransferStartServerTime = GetServerNow();
                Plan.StepTimer = WagonTransfer::AlightDurationSec;
                Plan.WorkSpot = SeatPos;
                Plan.WorkYaw = SeatYaw;
                Worker->SetServerPresentation(EQuarryWorkerAnimState::AlightWagonL, EIronMineWorkerTool::None, 0.f, false,
                    FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                return;
            }

            if (Plan.Step == EWorkerStep::AlightingAtTavern)
            {
                Plan.StepTimer -= DeltaSeconds;
                if (Plan.StepTimer > 0.f)
                {
                    Worker->SetServerPresentation(EQuarryWorkerAnimState::AlightWagonL, EIronMineWorkerTool::None, 0.f, false,
                        FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                    return;
                }
                // Clear MountedWagon synchronously BEFORE moving to StageLoc -> zero floating!
                Plan.TransferMode = EWagonTransferMode::Seated;
                Plan.TransferStartServerTime = -1.f;
                Worker->SetServerPresentation(EQuarryWorkerAnimState::Walk, EIronMineWorkerTool::None, 138.f, false, FVector::ZeroVector, nullptr);
                Worker->SetActorLocationAndRotation(StageLoc, StageRot);
                Plan.Step = EWorkerStep::WalkingIntoTavern;
                Plan.WaypointIdx = 0;
                Plan.Waypoints = { ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos };
                Plan.WorkSpot = SeatPos;
                Plan.WorkYaw = SeatYaw;
                return;
            }

            if (Plan.Step != EWorkerStep::WalkingIntoTavern &&
                Plan.Step != EWorkerStep::SittingInTavern &&
                Plan.Step != EWorkerStep::WalkingOutOfTavern &&
                Plan.Step != EWorkerStep::BoardingAtTavern)
            {
                Worker->SetServerPresentation(EQuarryWorkerAnimState::Walk, EIronMineWorkerTool::None, 138.f, false, FVector::ZeroVector, nullptr);
                Worker->SetActorLocationAndRotation(StageLoc, StageRot);
                Plan.Step = EWorkerStep::WalkingIntoTavern;
                Plan.WaypointIdx = 0;
                Plan.Waypoints = { ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos };
                Plan.WorkSpot = SeatPos;
                Plan.WorkYaw = SeatYaw;
            }

            if (Plan.Step == EWorkerStep::WalkingIntoTavern)
            {
                if (!TickTavernDoorForWorker(Worker, true))
                {
                    MoveWorkerAlongWaypoints(2, DeltaSeconds, 138.f, false, true);
                }
                if (Plan.WaypointIdx >= Plan.Waypoints.Num())
                {
                    CloseAutoControlledTavernDoorIfAny(false);
                    Plan.Step = EWorkerStep::SittingInTavern;
                    Worker->SetActorLocationAndRotation(Plan.WorkSpot, FRotator(0.f, Plan.WorkYaw, 0.f));
                }
                return;
            }

            if (Plan.Step == EWorkerStep::SittingInTavern)
            {
                CloseAutoControlledTavernDoorIfAny(false);
                Plan.Step = EWorkerStep::WalkingOutOfTavern;
                Plan.WaypointIdx = 0;
                Plan.Waypoints = { Aisle, DoorInner, DoorOuter, ForecourtTurn, StageLoc };
            }

            if (Plan.Step == EWorkerStep::WalkingOutOfTavern)
            {
                if (bInvasionBlocked)
                {
                    Plan.Step = EWorkerStep::WalkingIntoTavern;
                    Plan.WaypointIdx = 0;
                    Plan.Waypoints = { ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos };
                    Plan.WorkSpot = SeatPos;
                    Plan.WorkYaw = SeatYaw;
                    return;
                }
                if (!TickTavernDoorForWorker(Worker, false))
                {
                    MoveWorkerAlongWaypoints(2, DeltaSeconds, 145.f, false, true);
                }
                if (Plan.WaypointIdx >= Plan.Waypoints.Num())
                {
                    CloseAutoControlledTavernDoorIfAny(false);
                    Plan.Step = EWorkerStep::BoardingAtTavern;
                    Plan.TransferMode = EWagonTransferMode::BoardLeft;
                    Plan.TransferStartServerTime = GetServerNow();
                    Plan.StepTimer = WagonTransfer::BoardDurationSec;
                    Worker->SetServerPresentation(EQuarryWorkerAnimState::BoardWagonL, EIronMineWorkerTool::None, 0.f, false,
                        FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                }
                return;
            }

            if (Plan.Step == EWorkerStep::BoardingAtTavern)
            {
                if (bInvasionBlocked)
                {
                    Plan.TransferMode = EWagonTransferMode::Seated;
                    Plan.TransferStartServerTime = -1.f;
                    Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
                    Worker->SetActorLocationAndRotation(StageLoc, StageRot);
                    Plan.Step = EWorkerStep::WalkingIntoTavern;
                    Plan.WaypointIdx = 0;
                    Plan.Waypoints = { ForecourtTurn, DoorOuter, DoorInner, Aisle, SeatPos };
                    Plan.WorkSpot = SeatPos;
                    Plan.WorkYaw = SeatYaw;
                    return;
                }
                Plan.StepTimer -= DeltaSeconds;
                if (Plan.StepTimer > 0.f)
                {
                    Worker->SetServerPresentation(EQuarryWorkerAnimState::BoardWagonL, EIronMineWorkerTool::None, 0.f, false,
                        FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                }
                else
                {
                    Plan.TransferMode = EWagonTransferMode::Seated;
                    Plan.TransferStartServerTime = -1.f;
                    Worker->SetServerPresentation(EQuarryWorkerAnimState::DriveWagon, EIronMineWorkerTool::None, 0.f, false,
                        FVector::ZeroVector, Wagon.Get());
                }
                return;
            }
        }

        // Wagon parked at Redridge Iron Mine: finish alighting smoothly on return OR walk up & climb aboard before 14:30!
        if (WPhase == EIronMineWagonPhase::ParkedAtIronMine)
        {
            const bool bMineRight = WagonTransfer::ChooseRightSide(Wagon.Get(), IronMineLocalToWorld(-70.0, 1590.0, 88.0));
            const EWagonTransferMode CampBoardMode = bMineRight ? EWagonTransferMode::BoardRight : EWagonTransferMode::BoardLeft;
            const EWagonTransferMode CampAlightMode = bMineRight ? EWagonTransferMode::AlightRight : EWagonTransferMode::AlightLeft;
            const EQuarryWorkerAnimState CampBoardAnim = bMineRight ? EQuarryWorkerAnimState::BoardWagonR : EQuarryWorkerAnimState::BoardWagonL;
            const EQuarryWorkerAnimState CampAlightAnim = bMineRight ? EQuarryWorkerAnimState::AlightWagonR : EQuarryWorkerAnimState::AlightWagonL;
            FVector CampStageLoc;
            FRotator CampStageRot;
            ComputeWagonSideStage(bMineRight, CampStageLoc, CampStageRot);

            if (Plan.Step == EWorkerStep::DrivingWagon)
            {
                Plan.Step = EWorkerStep::AlightingAtIronMine;
                Plan.TransferMode = CampAlightMode;
                Plan.TransferStartServerTime = GetServerNow();
                Plan.StepTimer = WagonTransfer::AlightDurationSec;
                Worker->SetServerPresentation(CampAlightAnim, EIronMineWorkerTool::None, 0.f, false,
                    FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                return;
            }
            if (Plan.Step == EWorkerStep::AlightingAtIronMine)
            {
                Plan.StepTimer -= DeltaSeconds;
                if (Plan.StepTimer > 0.f)
                {
                    Worker->SetServerPresentation(CampAlightAnim, EIronMineWorkerTool::None, 0.f, false,
                        FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                    return;
                }
                Plan.TransferMode = EWagonTransferMode::Seated;
                Plan.TransferStartServerTime = -1.f;
                Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
                Worker->SetActorLocationAndRotation(CampStageLoc, CampStageRot);
                // Fall through cleanly into Shelter (off-duty) or WalkingToPrimary (on-duty)!
            }

            // If Role 2 is still inside the Worker Shelter (e.g., after time-skip), let WalkingOutOfShelter exit through the front door first!
            const int32 CurrentDay = Weather.IsValid() ? Weather->GetScheduleDay() : 0;
            const bool bInsideShelter = (Plan.Step == EWorkerStep::RestingInShelter || Plan.Step == EWorkerStep::WalkingToShelter ||
                (Plan.Step == EWorkerStep::WalkingOutOfShelter && Plan.WaypointIdx < Plan.Waypoints.Num()));
            const bool bDueToBoard = !bInsideShelter &&
                Hills.IsValid() && (CurrentDay > Hills->GetIronMineLastSettledDay()) &&
                (CurrentHour >= DispatchHour - 0.12f) && (CurrentHour < IronMineOpsPaths::DispatchCutoffHour) && !bInvasionBlocked;
            if (bDueToBoard)
            {
                if (Plan.Step == EWorkerStep::BoardingAtIronMine)
                {
                    Plan.StepTimer -= DeltaSeconds;
                    if (Plan.StepTimer > 0.f)
                    {
                        Worker->SetServerPresentation(CampBoardAnim, EIronMineWorkerTool::None, 0.f, false,
                            FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                    }
                    else
                    {
                        Plan.TransferMode = EWagonTransferMode::Seated;
                        Plan.TransferStartServerTime = -1.f;
                        Worker->SetServerPresentation(EQuarryWorkerAnimState::DriveWagon, EIronMineWorkerTool::None, 0.f, false,
                            FVector::ZeroVector, Wagon.Get());
                    }
                    return;
                }

                if (Plan.Step != EWorkerStep::WalkingToWagonSeat)
                {
                    Plan.Step = EWorkerStep::WalkingToWagonSeat;
                    Plan.WaypointIdx = 0;
                    Plan.Waypoints.Reset();
                    const double CurLX = Worker->GetActorLocation().X - IronMineQuest::LevelOrigin.X;
                    const double CurLY = Worker->GetActorLocation().Y - IronMineQuest::LevelOrigin.Y;
                    if (CurLX < -650.0)
                    {
                        // Exiting from Worker Shelter YardOuter (-1125, 1472) -> audited connector clear of Kerb_SE1, Crate_3 & Barrel_2!
                        Plan.Waypoints.Add(IronMineLocalToWorld(-1040.0, 1260.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld( -980.0, 1070.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld( -620.0, 1055.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld( -280.0, 1040.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(   30.0, 1010.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(  -20.0, 1340.0, 88.0));
                    }
                    else
                    {
                        if (CurLY < 900.0)
                        {
                            Plan.Waypoints.Add(IronMineLocalToWorld(310.0, 680.0, 88.0));
                            Plan.Waypoints.Add(IronMineLocalToWorld( 30.0, 1010.0, 88.0));
                        }
                        if (CurLY < 1300.0)
                        {
                            Plan.Waypoints.Add(IronMineLocalToWorld(-20.0, 1340.0, 88.0));
                        }
                    }
                    Plan.Waypoints.Add(CampStageLoc);
                }
                if (Plan.WaypointIdx < Plan.Waypoints.Num())
                {
                    MoveWorkerAlongWaypoints(2, DeltaSeconds, 150.f, false, false);
                }
                else
                {
                    Plan.Step = EWorkerStep::BoardingAtIronMine;
                    Plan.TransferMode = CampBoardMode;
                    Plan.TransferStartServerTime = GetServerNow();
                    Plan.StepTimer = WagonTransfer::BoardDurationSec;
                    Worker->SetServerPresentation(CampBoardAnim, EIronMineWorkerTool::None, 0.f, false,
                        FVector::ZeroVector, Wagon.Get(), Plan.TransferMode, Plan.TransferStartServerTime);
                }
                return;
            }
            else if (Plan.Step == EWorkerStep::BoardingAtIronMine)
            {
                Plan.TransferMode = EWagonTransferMode::Seated;
                Plan.TransferStartServerTime = -1.f;
                Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
                Worker->SetActorLocationAndRotation(CampStageLoc, CampStageRot);
                Plan.Step = EWorkerStep::WalkingToWagonSeat;
            }
        }
    }

    // Off-duty night hours (before 09:00 or after 18:15): walk cleanly indoors into 1F Worker Shelter & sit at the Mess Hall table!
    // ZERO instant teleporting and ZERO SetActorHiddenInGame(true) vanishing!
    const bool bOnDuty = (CurrentHour >= ShiftStartHour && CurrentHour < 18.25f);
    if (!bOnDuty)
    {
        if (Plan.Step == EWorkerStep::RestingInShelter)
        {
            CloseAutoControlledShelterDoorIfAny(false);
            if (!Plan.bSeatedFromRealBuilding && FindIronMineCompoundActor() != nullptr)
            {
                TArray<FVector> EnterWps, ExitWps;
                FVector SeatPos;
                float SeatYaw = 0.f;
                if (ComputeShelterAccessPoints(RoleIdx, EnterWps, ExitWps, SeatPos, SeatYaw))
                {
                    Plan.WorkSpot = SeatPos;
                    Plan.WorkYaw = SeatYaw;
                    Plan.bSeatedFromRealBuilding = true;
                }
            }
            if (FVector::DistSquared(Worker->GetActorLocation(), Plan.WorkSpot) > 4.0)
            {
                Worker->SetActorLocationAndRotation(Plan.WorkSpot, FRotator(0.f, Plan.WorkYaw, 0.f));
            }
            Worker->SetServerPresentation(EQuarryWorkerAnimState::SitTavern, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
            return;
        }

        if (Plan.Step != EWorkerStep::WalkingToShelter)
        {
            TArray<FVector> EnterWps, ExitWps;
            FVector SeatPos;
            float SeatYaw = 0.f;
            Plan.bSeatedFromRealBuilding = ComputeShelterAccessPoints(RoleIdx, EnterWps, ExitWps, SeatPos, SeatYaw);

            Plan.Step = EWorkerStep::WalkingToShelter;
            Plan.WaypointIdx = 0;
            Plan.Waypoints.Reset();

            const FVector CurLoc = Worker->GetActorLocation();
            const FVector PorchApproach = EnterWps.Num() > 0 ? EnterWps[0] : SeatPos;
            if (FVector::DistSquared2D(CurLoc, PorchApproach) > FMath::Square(320.0))
            {
                const double CurLX = CurLoc.X - IronMineQuest::LevelOrigin.X;
                const double CurLY = CurLoc.Y - IronMineQuest::LevelOrigin.Y;
                if (RoleIdx == 0)
                {
                    // Reverse cleanly out of Open-Cut Pit up the wide East Pit Haulage Ramp -> Shelter Porch!
                    if (CurLY < 200.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(-565.0, -80.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-540.0, 210.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-610.0, 370.0, 88.0));
                    }
                    if (CurLY < 650.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(-600.0, 490.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-600.0, 760.0, 88.0));
                    }
                    if (CurLY < 1030.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(-620.0, 1055.0, 88.0));
                    }
                }
                else if (RoleIdx == 1)
                {
                    // Reverse cleanly from West Smelting/Crusher Terrace across flush rail gap Y=-820 -> East Yard -> Shelter Porch!
                    if (CurLY < -1150.0 && CurLX < -320.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(-660.0, -1290.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-500.0, -1310.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-260.0, -1295.0, 88.0));
                    }
                    if (CurLY < -840.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(-260.0, -1100.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(  10.0, -1100.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(  10.0,  -880.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld( 180.0,  -820.0, 88.0));
                    }
                    if (CurLY < 500.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld( 480.0,  -760.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld( 520.0,  -160.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld( 550.0,   460.0, 88.0));
                    }
                    if (CurLY < 960.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld( 360.0,   860.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(  30.0,  1010.0, 88.0));
                    }
                    if (CurLX > -900.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(-280.0,  1040.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-620.0,  1055.0, 88.0));
                    }
                }
                else
                {
                    // Role 2: reverse cleanly from Cart Pickup / Wagon Apron -> Shelter Porch!
                    if (CurLY > 1300.0 && CurLX > -650.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(-20.0, 1340.0, 88.0));
                    }
                    else if (CurLY < 800.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(310.0, 680.0, 88.0));
                    }
                    if (CurLX > -650.0)
                    {
                        Plan.Waypoints.Add(IronMineLocalToWorld(  30.0, 1010.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-280.0, 1040.0, 88.0));
                        Plan.Waypoints.Add(IronMineLocalToWorld(-620.0, 1055.0, 88.0));
                    }
                }
                // Shared audited Shelter connector clear of Kerb_SE1, Crate_3, TallyBooth & Shelter apron props (+63.2 cm min clearance!)
                Plan.Waypoints.Add(IronMineLocalToWorld( -980.0, 1070.0, 88.0));
                Plan.Waypoints.Add(IronMineLocalToWorld(-1040.0, 1260.0, 88.0));
            }

            // YardGrounded (EnterWps[0]) tracks outdoor Landscape Z; StoopFoot..SeatPos (EnterWps[1..]) track exact 3-step & 1F floor Z!
            Plan.IndoorWaypointStartIdx = Plan.Waypoints.Num() + 1;
            for (const FVector& Pt : EnterWps) Plan.Waypoints.Add(Pt);
            Plan.WorkSpot = SeatPos;
            Plan.WorkYaw = SeatYaw;
        }

        if (Plan.Step == EWorkerStep::WalkingToShelter)
        {
            if (!TickShelterDoorForWorker(Worker, true))
            {
                const bool bUseZ = (Plan.WaypointIdx >= Plan.IndoorWaypointStartIdx);
                MoveWorkerAlongWaypoints(RoleIdx, DeltaSeconds, 140.f, false, bUseZ);
            }
            if (Plan.WaypointIdx >= Plan.Waypoints.Num())
            {
                CloseAutoControlledShelterDoorIfAny(false);
                Plan.Step = EWorkerStep::RestingInShelter;
                Worker->SetActorLocationAndRotation(Plan.WorkSpot, FRotator(0.f, Plan.WorkYaw, 0.f));
            }
            return;
        }
        return;
    }

    // Morning shift start: smoothly walk out of 1F Worker Shelter through the front door before starting yard tasks!
    if (Plan.Step == EWorkerStep::RestingInShelter || Plan.Step == EWorkerStep::WalkingToShelter)
    {
        TArray<FVector> EnterWps, ExitWps;
        FVector SeatPos;
        float SeatYaw = 0.f;
        ComputeShelterAccessPoints(RoleIdx, EnterWps, ExitWps, SeatPos, SeatYaw);

        Plan.Step = EWorkerStep::WalkingOutOfShelter;
        Plan.WaypointIdx = 0;
        Plan.Waypoints = ExitWps;
        Plan.StepTimer = 0.f;
    }

    if (Plan.Step == EWorkerStep::WalkingOutOfShelter && Plan.WaypointIdx < Plan.Waypoints.Num())
    {
        if (!TickShelterDoorForWorker(Worker, false))
        {
            MoveWorkerAlongWaypoints(RoleIdx, DeltaSeconds, 140.f, false, true);
        }
        if (Plan.WaypointIdx >= Plan.Waypoints.Num())
        {
            CloseAutoControlledShelterDoorIfAny(false);
        }
        return;
    }

    // Transition from Shelter Exit / Wagon / Tavern into audited 09:00..18:15 active shift routes!
    if (Plan.Step == EWorkerStep::WalkingOutOfShelter ||
        Plan.Step == EWorkerStep::DrivingWagon || Plan.Step == EWorkerStep::WalkingToWagonSeat ||
        Plan.Step == EWorkerStep::BoardingAtIronMine || Plan.Step == EWorkerStep::AlightingAtIronMine ||
        Plan.Step == EWorkerStep::AlightingAtTavern ||
        Plan.Step == EWorkerStep::WalkingIntoTavern || Plan.Step == EWorkerStep::SittingInTavern ||
        Plan.Step == EWorkerStep::WalkingOutOfTavern || Plan.Step == EWorkerStep::BoardingAtTavern)
    {
        Plan.Step = EWorkerStep::WalkingToPrimary;
        Plan.WaypointIdx = 0;
        Plan.StepTimer = 0.f;
        Plan.bRecalibratedOnArrival = false;
        Plan.Waypoints.Reset();

        if (RoleIdx == 0)
        {
            // Role 0 (PitMiner): Shelter YardOuter (-1125,1472) -> wide East Pit Haulage Ramp -> Open-Cut Pit Floor Ore[12] (-720, 320)!
            ComputeOreStrikePose(-550.0, 395.0, -720.0, 320.0, Plan.WorkSpot, Plan.WorkYaw, Plan.ImpactPoint);
            Plan.Waypoints = {
                IronMineLocalToWorld(-1040.0, 1260.0, 88.0),
                IronMineLocalToWorld( -980.0, 1070.0, 88.0),
                IronMineLocalToWorld( -620.0, 1055.0, 88.0),
                IronMineLocalToWorld( -600.0,  760.0, 88.0),
                IronMineLocalToWorld( -600.0,  490.0, 88.0),
                Plan.WorkSpot,
            };
        }
        else if (RoleIdx == 1)
        {
            // Role 1 (CrusherSmelter): Shelter YardOuter -> East Corridor -> Rail-Gap Y=-820 -> Crusher Apron -> PigIron IngotStack #1!
            Plan.Waypoints = {
                IronMineLocalToWorld(-1040.0, 1260.0, 88.0),
                IronMineLocalToWorld( -980.0, 1070.0, 88.0),
                IronMineLocalToWorld( -620.0, 1055.0, 88.0),
                IronMineLocalToWorld( -280.0, 1040.0, 88.0),
                IronMineLocalToWorld(   30.0, 1010.0, 88.0),
                IronMineLocalToWorld(  360.0,  860.0, 88.0),
                IronMineLocalToWorld(  550.0,  460.0, 88.0),
                IronMineLocalToWorld(  520.0, -160.0, 88.0),
                IronMineLocalToWorld(  480.0, -760.0, 88.0),
                IronMineLocalToWorld(  180.0, -820.0, 88.0),
                IronMineLocalToWorld(   10.0, -880.0, 88.0),
                IronMineLocalToWorld(   10.0,-1100.0, 88.0),
                IronMineLocalToWorld( -260.0,-1100.0, 88.0),
                IronMineLocalToWorld( -260.0,-1295.0, 88.0),
                IronMineLocalToWorld( -500.0,-1310.0, 88.0),
                IronMineLocalToWorld( -660.0,-1290.0, 88.0),
                IronMineLocalToWorld( -710.0,-1210.0, 88.0),
            };
            Plan.WorkSpot = IronMineLocalToWorld(-710.0, -1210.0, 88.0);
            Plan.WorkYaw = IronMineQuest::LocalYawToWorld(164.0f);
            Plan.ImpactPoint = IronMineLocalToWorld(-765.0, -1192.0, 64.0);
        }
        else
        {
            // Role 2 (OreHaulerAndDriver): from Shelter YardOuter (-1125,1472) OR Wagon Apron (-70, 1590) -> MineCart #2 Pickup (330, 220)!
            const double CurLX = Worker->GetActorLocation().X - IronMineQuest::LevelOrigin.X;
            if (CurLX < -650.0)
            {
                Plan.Waypoints.Add(IronMineLocalToWorld(-1040.0, 1260.0, 88.0));
                Plan.Waypoints.Add(IronMineLocalToWorld( -980.0, 1070.0, 88.0));
                Plan.Waypoints.Add(IronMineLocalToWorld( -620.0, 1055.0, 88.0));
                Plan.Waypoints.Add(IronMineLocalToWorld( -280.0, 1040.0, 88.0));
            }
            else
            {
                Plan.Waypoints.Add(IronMineLocalToWorld(-20.0, 1340.0, 88.0));
            }
            Plan.Waypoints.Add(IronMineLocalToWorld( 30.0, 1010.0, 88.0));
            Plan.Waypoints.Add(IronMineLocalToWorld(310.0,  680.0, 88.0));
            Plan.Waypoints.Add(IronMineLocalToWorld(330.0,  220.0, 88.0));
            Plan.WorkSpot = IronMineLocalToWorld(330.0, 220.0, 88.0);
            Plan.WorkYaw = IronMineQuest::LocalYawToWorld(180.f);
        }
    }

    // -------------------------------------------------------------------------
    // ROLE 0: Open-Cut Pit Miner (Pickaxe Mine Ore[12] <-> Pickaxe Mine SW Pit Ore[21], 100% obstacle-audited!)
    // -------------------------------------------------------------------------
    if (RoleIdx == 0)
    {
        if (Plan.Step == EWorkerStep::WalkingToPrimary)
        {
            MoveWorkerAlongWaypoints(0, DeltaSeconds, 140.f, false);
            if (Plan.WaypointIdx >= Plan.Waypoints.Num())
            {
                // Re-calibrate ONCE against live streamed ForestHarvestOre rock surface on arrival for <=2 cm pickaxe contact!
                // Guarded with bRecalibratedOnArrival + 20 cm > 6 cm final-waypoint arrival radius so Role 0 can NEVER livelock walking in place.
                if (!Plan.bRecalibratedOnArrival)
                {
                    Plan.bRecalibratedOnArrival = true;
                    FVector LiveSpot, LiveImpact;
                    float LiveYaw = Plan.WorkYaw;
                    ComputeOreStrikePose(-550.0, 395.0, -720.0, 320.0, LiveSpot, LiveYaw, LiveImpact);
                    Plan.WorkSpot = LiveSpot;
                    Plan.WorkYaw = LiveYaw;
                    Plan.ImpactPoint = LiveImpact;
                    if (FVector::DistSquared2D(Worker->GetActorLocation(), LiveSpot) > FMath::Square(20.0))
                    {
                        Plan.Waypoints = { LiveSpot };
                        Plan.WaypointIdx = 0;
                        return;
                    }
                    Worker->SetActorLocation(LiveSpot);
                }
                Plan.Step = EWorkerStep::WorkingPrimary;
                Plan.StepTimer = 28.f;
            }
        }
        else if (Plan.Step == EWorkerStep::WorkingPrimary)
        {
            Worker->SetActorRotation(FMath::RInterpTo(Worker->GetActorRotation(), FRotator(0.f, Plan.WorkYaw, 0.f), DeltaSeconds, 6.f));
            Worker->SetServerPresentation(EQuarryWorkerAnimState::PickaxeMine, EIronMineWorkerTool::Pickaxe, 0.f, false, Plan.ImpactPoint, nullptr);
            Plan.StepTimer -= DeltaSeconds;
            if (Plan.StepTimer <= 0.f)
            {
                ComputeOreStrikePose(-595.0, -110.0, -453.6, -228.2, Plan.WorkSpot, Plan.WorkYaw, Plan.ImpactPoint);
                Plan.Step = EWorkerStep::WalkingToSecondary;
                Plan.WaypointIdx = 0;
                Plan.bRecalibratedOnArrival = false;
                Plan.Waypoints = {
                    IronMineLocalToWorld(-540.0,  210.0, 88.0),
                    IronMineLocalToWorld(-565.0,  -80.0, 88.0),
                    Plan.WorkSpot,
                };
            }
        }
        else if (Plan.Step == EWorkerStep::WalkingToSecondary)
        {
            MoveWorkerAlongWaypoints(0, DeltaSeconds, 134.f, false);
            if (Plan.WaypointIdx >= Plan.Waypoints.Num())
            {
                if (!Plan.bRecalibratedOnArrival)
                {
                    Plan.bRecalibratedOnArrival = true;
                    FVector LiveSpot, LiveImpact;
                    float LiveYaw = Plan.WorkYaw;
                    ComputeOreStrikePose(-595.0, -110.0, -453.6, -228.2, LiveSpot, LiveYaw, LiveImpact);
                    Plan.WorkSpot = LiveSpot;
                    Plan.WorkYaw = LiveYaw;
                    Plan.ImpactPoint = LiveImpact;
                    if (FVector::DistSquared2D(Worker->GetActorLocation(), LiveSpot) > FMath::Square(20.0))
                    {
                        Plan.Waypoints = { LiveSpot };
                        Plan.WaypointIdx = 0;
                        return;
                    }
                    Worker->SetActorLocation(LiveSpot);
                }
                Plan.Step = EWorkerStep::WorkingSecondary;
                Plan.StepTimer = 22.f;
            }
        }
        else if (Plan.Step == EWorkerStep::WorkingSecondary)
        {
            Worker->SetActorRotation(FMath::RInterpTo(Worker->GetActorRotation(), FRotator(0.f, Plan.WorkYaw, 0.f), DeltaSeconds, 6.f));
            Worker->SetServerPresentation(EQuarryWorkerAnimState::PickaxeMine, EIronMineWorkerTool::Pickaxe, 0.f, false, Plan.ImpactPoint, nullptr);
            Plan.StepTimer -= DeltaSeconds;
            if (Plan.StepTimer <= 0.f)
            {
                ComputeOreStrikePose(-550.0, 395.0, -720.0, 320.0, Plan.WorkSpot, Plan.WorkYaw, Plan.ImpactPoint);
                Plan.Step = EWorkerStep::WalkingToPrimary;
                Plan.WaypointIdx = 0;
                Plan.bRecalibratedOnArrival = false;
                Plan.Waypoints = {
                    IronMineLocalToWorld(-565.0, -80.0, 88.0),
                    IronMineLocalToWorld(-540.0, 210.0, 88.0),
                    Plan.WorkSpot,
                };
            }
        }
        return;
    }

    // -------------------------------------------------------------------------
    // ROLE 1: Crusher & Blast Furnace Smelter (IngotStack #1 Dressing <-> OreCrusherShed Apron!)
    // -------------------------------------------------------------------------
    if (RoleIdx == 1)
    {
        if (Plan.Step == EWorkerStep::WalkingToPrimary)
        {
            MoveWorkerAlongWaypoints(1, DeltaSeconds, 138.f, false);
            if (Plan.WaypointIdx >= Plan.Waypoints.Num())
            {
                Plan.Step = EWorkerStep::WorkingPrimary;
                Plan.StepTimer = 30.f;
            }
        }
        else if (Plan.Step == EWorkerStep::WorkingPrimary)
        {
            Worker->SetActorRotation(FMath::RInterpTo(Worker->GetActorRotation(), FRotator(0.f, Plan.WorkYaw, 0.f), DeltaSeconds, 6.f));
            Worker->SetServerPresentation(EQuarryWorkerAnimState::ChiselStone, EIronMineWorkerTool::HammerAndChisel, 0.f, false, Plan.ImpactPoint, nullptr);
            Plan.StepTimer -= DeltaSeconds;
            if (Plan.StepTimer <= 0.f)
            {
                Plan.Step = EWorkerStep::WalkingToSecondary;
                Plan.WaypointIdx = 0;
                Plan.Waypoints = {
                    IronMineLocalToWorld(-660.0, -1290.0, 88.0),
                    IronMineLocalToWorld(-500.0, -1310.0, 88.0),
                    IronMineLocalToWorld(-260.0, -1295.0, 88.0),
                };
                Plan.WorkYaw = IronMineQuest::LocalYawToWorld(-11.0f);
                Plan.ImpactPoint = IronMineLocalToWorld(-165.0, -1315.0, 72.0);
            }
        }
        else if (Plan.Step == EWorkerStep::WalkingToSecondary)
        {
            MoveWorkerAlongWaypoints(1, DeltaSeconds, 134.f, false);
            if (Plan.WaypointIdx >= Plan.Waypoints.Num())
            {
                Plan.Step = EWorkerStep::WorkingSecondary;
                Plan.StepTimer = 14.f;
            }
        }
        else if (Plan.Step == EWorkerStep::WorkingSecondary)
        {
            Worker->SetActorRotation(FMath::RInterpTo(Worker->GetActorRotation(), FRotator(0.f, Plan.WorkYaw, 0.f), DeltaSeconds, 6.f));
            Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
            Plan.StepTimer -= DeltaSeconds;
            if (Plan.StepTimer <= 0.f)
            {
                Plan.Step = EWorkerStep::WalkingToPrimary;
                Plan.WaypointIdx = 0;
                Plan.Waypoints = {
                    IronMineLocalToWorld(-500.0, -1310.0, 88.0),
                    IronMineLocalToWorld(-660.0, -1290.0, 88.0),
                    IronMineLocalToWorld(-710.0, -1210.0, 88.0),
                };
                Plan.WorkYaw = IronMineQuest::LocalYawToWorld(164.0f);
                Plan.ImpactPoint = IronMineLocalToWorld(-765.0, -1192.0, 64.0);
            }
        }
        return;
    }

    // -------------------------------------------------------------------------
    // ROLE 2: Ore Hauler & 14:30 Wagon Driver (Carries Crushed Iron Ore MineCart #2 <-> Gate Forecourt Wagon Bay!)
    // -------------------------------------------------------------------------
    if (Plan.Step == EWorkerStep::WalkingToPrimary)
    {
        MoveWorkerAlongWaypoints(2, DeltaSeconds, 146.f, false);
        if (Plan.WaypointIdx >= Plan.Waypoints.Num())
        {
            Plan.Step = EWorkerStep::WorkingPrimary;
            Plan.StepTimer = 3.5f;
        }
    }
    else if (Plan.Step == EWorkerStep::WorkingPrimary)
    {
        Worker->SetActorRotation(FMath::RInterpTo(Worker->GetActorRotation(), FRotator(0.f, IronMineQuest::LocalYawToWorld(180.f), 0.f), DeltaSeconds, 6.f));
        Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
        Plan.StepTimer -= DeltaSeconds;
        if (Plan.StepTimer <= 0.f)
        {
            Plan.Step = EWorkerStep::WalkingToWagonBay;
            Plan.WaypointIdx = 0;
            Plan.Waypoints = {
                IronMineLocalToWorld(310.0,  680.0, 88.0),
                IronMineLocalToWorld( 30.0, 1010.0, 88.0),
                IronMineLocalToWorld(-20.0, 1340.0, 88.0),
                IronMineLocalToWorld(-70.0, 1590.0, 88.0),
            };
        }
    }
    else if (Plan.Step == EWorkerStep::WalkingToWagonBay)
    {
        MoveWorkerAlongWaypoints(2, DeltaSeconds, 118.f, true);
        if (Plan.WaypointIdx >= Plan.Waypoints.Num())
        {
            Plan.Step = EWorkerStep::WorkingSecondary;
            Plan.StepTimer = 4.5f;
        }
    }
    else if (Plan.Step == EWorkerStep::WorkingSecondary)
    {
        Worker->SetActorRotation(FMath::RInterpTo(Worker->GetActorRotation(), FRotator(0.f, IronMineQuest::LocalYawToWorld(186.f), 0.f), DeltaSeconds, 6.f));
        Worker->SetServerPresentation(EQuarryWorkerAnimState::Idle, EIronMineWorkerTool::None, 0.f, false, FVector::ZeroVector, nullptr);
        Plan.StepTimer -= DeltaSeconds;
        if (Plan.StepTimer <= 0.f)
        {
            Plan.Step = EWorkerStep::WalkingToPrimary;
            Plan.WaypointIdx = 0;
            Plan.Waypoints = {
                IronMineLocalToWorld(-20.0, 1340.0, 88.0),
                IronMineLocalToWorld( 30.0, 1010.0, 88.0),
                IronMineLocalToWorld(310.0,  680.0, 88.0),
                IronMineLocalToWorld(330.0,  220.0, 88.0),
            };
        }
    }
}

const AIronMineOreWagon* UIronMineOperationsSubsystem::ResolveWagonActor() const
{
    AIronMineOreWagon* W = Wagon.Get();
    if (!IsValid(W))
    {
        if (UWorld* World = GetWorld())
        {
            const double Now = World->GetTimeSeconds();
            if (Now >= NextClientWagonScanAt)
            {
                NextClientWagonScanAt = Now + 0.5;
                for (TActorIterator<AIronMineOreWagon> It(World); It; ++It)
                {
                    W = *It;
                    Wagon = W;
                    break;
                }
            }
        }
    }
    return IsValid(W) ? W : nullptr;
}

void UIronMineOperationsSubsystem::GetSupplyRouteStatus(bool& bOutBlocked, bool& bOutNightInvasion, int32& OutRemainingRaiders, FString& OutBlockedReason) const
{
    bOutBlocked = false;
    bOutNightInvasion = false;
    OutRemainingRaiders = 0;
    OutBlockedReason.Reset();

    if (const AIronMineOreWagon* W = ResolveWagonActor())
    {
        bOutBlocked = W->IsSupplyBlocked();
        bOutNightInvasion = W->IsNightInvasionBlocking();
        OutRemainingRaiders = W->GetBlockingRaiderCount();
    }
    else if (UWorld* World = GetWorld(); World && World->GetNetMode() != NM_Client)
    {
        if (const UHillsNightRaidSubsystem* Raid = World->GetSubsystem<UHillsNightRaidSubsystem>())
        {
            bOutBlocked = Raid->HasUnresolvedInvasion();
            bOutNightInvasion = Raid->IsNightRaidActive();
            OutRemainingRaiders = Raid->GetLivingRaiderCount();
        }
    }

    if (bOutBlocked)
    {
        if (OutRemainingRaiders > 0)
        {
            OutBlockedReason = FString::Printf(TEXT("仍有 %d 只入侵怪物未清除，运输受阻且暂停供矿"), OutRemainingRaiders);
        }
        else if (bOutNightInvasion)
        {
            OutBlockedReason = TEXT("夜间怪物入侵进行中，运铁车队暂避酒馆");
        }
        else
        {
            OutBlockedReason = TEXT("入侵威胁尚未解除，运铁路线暂时受阻");
        }
    }
}

bool UIronMineOperationsSubsystem::TryGetActiveWagonMapMarker(FVector2D& OutXY, FString& OutLabel, FString& OutSubtitle) const
{
    const AIronMineOreWagon* W = ResolveWagonActor();
    if (!W) return false;

    const EIronMineWagonPhase Phase = W->GetPhase();
    if (Phase == EIronMineWagonPhase::ParkedAtIronMine && !W->IsSupplyBlocked()) return false;

    const FVector Loc = W->GetActorLocation();
    OutXY = FVector2D(Loc.X, Loc.Y);
    const bool bBlocked = W->IsSupplyBlocked();
    const int32 Raiders = W->GetBlockingRaiderCount();
    const uint64 ExtRanks = Hills.IsValid() ? Hills->GetOutpostUpgradeRanksExt() : uint64(0);
    const int32 OreQuota = VillageOutpostUpgrades::DailyIronOreQuota(ExtRanks);
    const FString Manifest = VillageOutpostUpgrades::OutpostDailyManifestSummary(VillageOutpostUpgrades::EOutpost::IronMine, ExtRanks);

    if (Phase == EIronMineWagonPhase::ParkedAtIronMine)
    {
        OutLabel = TEXT("运铁马车 · 滞留矿场");
        OutSubtitle = (Raiders > 0)
            ? FString::Printf(TEXT("入侵受阻（余 %d 怪）· 无法发车且暂停每日 %d 铁矿"), Raiders, OreQuota)
            : TEXT("夜间入侵受阻 · 清剿全部入侵怪物后恢复发车");
    }
    else if (Phase == EIronMineWagonPhase::OutboundToVillage)
    {
        OutLabel = TEXT("运铁马车 · 驶向酒馆");
        OutSubtitle = FString::Printf(TEXT("满载 %s · 沿赤岭谷道驶往村镇（约 18:00 抵城）"), *Manifest);
    }
    else if (Phase == EIronMineWagonPhase::ParkedAtTavern)
    {
        if (bBlocked)
        {
            OutLabel = TEXT("运铁马车 · 滞留酒馆");
            OutSubtitle = (Raiders > 0)
                ? FString::Printf(TEXT("仍有 %d 只入侵怪物未清除 · 运输工暂避酒馆无法返营"), Raiders)
                : TEXT("夜间怪物入侵中 · 运输工在酒馆休整，天亮清剿后返营");
        }
        else
        {
            OutLabel = TEXT("运铁马车 · 停靠酒馆");
            OutSubtitle = TEXT("铁矿已入仓 · 运输工在酒馆休整，次晨 06:30 返营");
        }
    }
    else
    {
        OutLabel = TEXT("运铁马车 · 返程回矿");
        OutSubtitle = TEXT("入侵已肃清 · 空车经东门返回赤岭铁矿场");
    }
    return true;
}
