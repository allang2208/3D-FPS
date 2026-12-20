#include "IronMineOreWagon.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "FPSWorkerHeadAppearance.h"
#include "IronMineSupplyRoute.h"
#include "TemperateHillsWorld.h"
#include "VillagePresentationView.h"
#include "WagonTransferMotion.h"
#include "HAL/IConsoleManager.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace IronMineWagonGeom
{
    constexpr float RearWheelRadiusCm = 52.f;
    constexpr float FrontWheelScale = 0.72f;
    constexpr float FrontWheelRadiusCm = RearWheelRadiusCm * FrontWheelScale; // 37.44 cm
    constexpr float RearAxleX = -105.f;
    constexpr float RearTrackHalfY = 76.f;
    constexpr float FrontAxleX = 105.f;
    constexpr float FrontTrackHalfY = 72.f;
    constexpr float HorseOffsetFromFrontAxleX = 218.f;
    constexpr float DriverSeatX = 108.f;
    constexpr float DriverSeatZ = 136.f;
    constexpr float ReinTerretX = -8.f;
    constexpr float ReinTerretHalfY = 14.f;
    constexpr float ReinTerretZ = 177.5f;
    constexpr float MaxDrawDistCm = 18000.f;
}

AIronMineOreWagon::AIronMineOreWagon()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PrePhysics;
    bReplicates = true;
    bAlwaysRelevant = true; // Matches LumberMill & Quarry wagons so remote clients track live M-key map & teammate riding across the whole map (parked drops to 0.5 Hz, visuals release >155 m!)
    SetReplicateMovement(false);
    SetCanBeDamaged(false);
    SetNetUpdateFrequency(12.f);

    WagonRoot = CreateDefaultSubobject<USceneComponent>(TEXT("WagonRoot"));
    SetRootComponent(WagonRoot);

    auto SetupMesh = [](UStaticMeshComponent* Comp, bool bSolid)
    {
        Comp->SetCollisionEnabled(bSolid ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
        Comp->SetCollisionObjectType(ECC_WorldDynamic);
        Comp->SetCollisionResponseToAllChannels(ECR_Ignore);
        if (bSolid)
        {
            // Ignore ECC_WorldDynamic (other wagons & wagon NPCs) while preserving full Player/Monster ECC_Pawn & trace collision.
            Comp->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
            Comp->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
        }
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetReceivesDecals(false);
        if (!bSolid)
        {
            Comp->bAffectDistanceFieldLighting = false;
        }
        Comp->LDMaxDrawDistance = IronMineWagonGeom::MaxDrawDistCm;
    };

    ChassisMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChassisMesh"));
    ChassisMesh->SetupAttachment(WagonRoot);
    SetupMesh(ChassisMesh, true);

    OreLoadMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("OreLoadMesh"));
    OreLoadMesh->SetupAttachment(WagonRoot);
    SetupMesh(OreLoadMesh, false);
    OreLoadMesh->SetVisibility(false);

    // Extended rear passenger tailboard footrest, bench walk deck & [E] interactive seating anchor (matching LumberMill & Quarry).
    auto MakeRearWalkBox = [&](const TCHAR* Name, const FVector& LocalPos, const FVector& HalfExtent) -> UBoxComponent*
    {
        UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(Name);
        Box->SetupAttachment(WagonRoot);
        Box->InitBoxExtent(HalfExtent);
        Box->SetRelativeLocation(LocalPos);
        Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        Box->SetCollisionObjectType(ECC_WorldDynamic);
        Box->SetCollisionResponseToAllChannels(ECR_Ignore);
        Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
        Box->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
        Box->CanCharacterStepUpOn = ECB_Yes;
        Box->SetCanEverAffectNavigation(false);
        Box->SetGenerateOverlapEvents(false);
        Box->SetHiddenInGame(true);
        return Box;
    };
    RearFootrestStep = MakeRearWalkBox(TEXT("RearFootrestStep"), FVector(-203.f, 0.f, 46.75f), FVector(12.f, 58.f, 1.75f));
    RearBenchDeck = MakeRearWalkBox(TEXT("RearBenchDeck"), FVector(-167.f, 0.f, 91.f), FVector(20.5f, 61.f, 6.f));

    RearPassengerSeatBox = CreateDefaultSubobject<UBoxComponent>(TEXT("RearPassengerSeatBox"));
    RearPassengerSeatBox->SetupAttachment(WagonRoot);
    RearPassengerSeatBox->InitBoxExtent(FVector(24.f, 62.f, 18.f));
    RearPassengerSeatBox->SetRelativeLocation(FVector(-168.f, 0.f, 99.f));
    RearPassengerSeatBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    RearPassengerSeatBox->SetCollisionObjectType(ECC_WorldDynamic);
    RearPassengerSeatBox->SetCollisionResponseToAllChannels(ECR_Ignore);
    RearPassengerSeatBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    RearPassengerSeatBox->SetCanEverAffectNavigation(false);
    RearPassengerSeatBox->SetGenerateOverlapEvents(false);
    RearPassengerSeatBox->SetHiddenInGame(true);
    RearPassengerSeatBox->ComponentTags.Add(TEXT("Wagon.PlayerSeat"));
    RearPassengerSeatBox->ComponentTags.Add(TEXT("Wagon.PlayerSeat.IronMine"));

    RearLeftWheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RearLeftWheel"));
    RearLeftWheel->SetupAttachment(WagonRoot);
    RearLeftWheel->SetRelativeLocation(FVector(IronMineWagonGeom::RearAxleX, -IronMineWagonGeom::RearTrackHalfY, IronMineWagonGeom::RearWheelRadiusCm));
    RearLeftWheel->SetRelativeRotation(FRotator(0.f, 180.f, 0.f));
    SetupMesh(RearLeftWheel, false);

    RearRightWheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RearRightWheel"));
    RearRightWheel->SetupAttachment(WagonRoot);
    RearRightWheel->SetRelativeLocation(FVector(IronMineWagonGeom::RearAxleX, IronMineWagonGeom::RearTrackHalfY, IronMineWagonGeom::RearWheelRadiusCm));
    SetupMesh(RearRightWheel, false);

    FrontAxlePivot = CreateDefaultSubobject<USceneComponent>(TEXT("FrontAxlePivot"));
    FrontAxlePivot->SetupAttachment(WagonRoot);
    FrontAxlePivot->SetRelativeLocation(FVector(IronMineWagonGeom::FrontAxleX, 0.f, IronMineWagonGeom::FrontWheelRadiusCm));

    FrontAxleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FrontAxleMesh"));
    FrontAxleMesh->SetupAttachment(FrontAxlePivot);
    SetupMesh(FrontAxleMesh, false);

    FrontLeftWheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FrontLeftWheel"));
    FrontLeftWheel->SetupAttachment(FrontAxlePivot);
    FrontLeftWheel->SetRelativeLocation(FVector(0.f, -IronMineWagonGeom::FrontTrackHalfY, 0.f));
    FrontLeftWheel->SetRelativeRotation(FRotator(0.f, 180.f, 0.f));
    FrontLeftWheel->SetRelativeScale3D(FVector(IronMineWagonGeom::FrontWheelScale));
    SetupMesh(FrontLeftWheel, false);

    FrontRightWheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FrontRightWheel"));
    FrontRightWheel->SetupAttachment(FrontAxlePivot);
    FrontRightWheel->SetRelativeLocation(FVector(0.f, IronMineWagonGeom::FrontTrackHalfY, 0.f));
    FrontRightWheel->SetRelativeScale3D(FVector(IronMineWagonGeom::FrontWheelScale));
    SetupMesh(FrontRightWheel, false);

    HorseRoot = CreateDefaultSubobject<USceneComponent>(TEXT("HorseRoot"));
    HorseRoot->SetupAttachment(FrontAxlePivot);
    HorseRoot->SetRelativeLocation(FVector(IronMineWagonGeom::HorseOffsetFromFrontAxleX, 0.f, -IronMineWagonGeom::FrontWheelRadiusCm));

    HorseMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("HorseMesh"));
    HorseMesh->SetupAttachment(HorseRoot);
    HorseMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HorseMesh->SetGenerateOverlapEvents(false);
    HorseMesh->SetReceivesDecals(false);
    HorseMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    HorseMesh->bEnableUpdateRateOptimizations = true;
    HorseMesh->bComponentUseFixedSkelBounds = true;
    HorseMesh->SetBoundsScale(1.25f);
    HorseMesh->LDMaxDrawDistance = IronMineWagonGeom::MaxDrawDistCm;

    HorseManeMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("HorseManeMesh"));
    HorseManeMesh->SetupAttachment(HorseMesh);
    HorseManeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HorseManeMesh->SetGenerateOverlapEvents(false);
    HorseManeMesh->SetReceivesDecals(false);
    HorseManeMesh->bUseAttachParentBound = true;
    HorseManeMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    HorseManeMesh->bEnableUpdateRateOptimizations = true;
    HorseManeMesh->LDMaxDrawDistance = IronMineWagonGeom::MaxDrawDistCm;

    HarnessMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HarnessMesh"));
    HarnessMesh->SetupAttachment(HorseRoot);
    SetupMesh(HarnessMesh, false);

    DriverSeatAnchor = CreateDefaultSubobject<USceneComponent>(TEXT("DriverSeatAnchor"));
    DriverSeatAnchor->SetupAttachment(WagonRoot);
    DriverSeatAnchor->SetRelativeLocation(FVector(IronMineWagonGeom::DriverSeatX, 0.f, IronMineWagonGeom::DriverSeatZ));

    UStaticMesh* ReinUnit = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
    UMaterialInterface* ReinMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableHarnessLeather.M_StableHarnessLeather"));
    auto InitRein = [&](TObjectPtr<UStaticMeshComponent>& Comp, const TCHAR* Name)
    {
        Comp = CreateDefaultSubobject<UStaticMeshComponent>(Name);
        Comp->SetupAttachment(WagonRoot);
        if (ReinUnit) Comp->SetStaticMesh(ReinUnit);
        if (ReinMat) Comp->SetMaterial(0, ReinMat);
        SetupMesh(Comp, false);
        Comp->SetCastShadow(false);
        Comp->SetVisibility(false);
    };
    InitRein(ReinLeftRearMesh, TEXT("ReinLeftRearMesh"));
    InitRein(ReinLeftFrontMesh, TEXT("ReinLeftFrontMesh"));
    InitRein(ReinRightRearMesh, TEXT("ReinRightRearMesh"));
    InitRein(ReinRightFrontMesh, TEXT("ReinRightFrontMesh"));
}

void AIronMineOreWagon::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AIronMineOreWagon, NetState);
    DOREPLIFETIME(AIronMineOreWagon, DriverWorker);
}

void AIronMineOreWagon::BeginPlay()
{
    Super::BeginPlay();
    WagonTransfer::RegisterWagonOrNpcCollisionIgnore(this, true);
    EnsureRouteAndTerrain();
    // Preserve solid QueryAndPhysics ChassisMesh collision across Authority, Dedicated Server & Clients at all times.
    if (ChassisMesh && !ChassisMesh->GetStaticMesh())
    {
        if (auto* ChassisSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_StoneWagon_Chassis.SM_QRY_StoneWagon_Chassis")))
        {
            ChassisMesh->SetStaticMesh(ChassisSM);
        }
    }
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (HorseMesh)
        {
            HorseMesh->SetSkeletalMeshAsset(nullptr);
            HorseMesh->SetVisibility(false, false);
            HorseMesh->SetComponentTickEnabled(false);
        }
        if (HorseManeMesh)
        {
            HorseManeMesh->SetSkeletalMeshAsset(nullptr);
            HorseManeMesh->SetVisibility(false, false);
            HorseManeMesh->SetComponentTickEnabled(false);
        }
        bAssetsBound = false;
    }
    VisualDistanceCm = NetState.DistanceCm;
    bHasInitialNetSync = HasAuthority() || NetState.ServerWorldTime > 0.0;
    const bool bRet = (GetPhase() == EIronMineWagonPhase::ReturningToIronMine);
    ApplyRoutePose(VisualDistanceCm, bRet, 0.f);
    LastAppliedDistanceCm = VisualDistanceCm;
    bLastAppliedReturning = bRet;
    bParkedPoseSettled = !IsInTransit();
    UpdateVisualResidency(true);
    UpdateRayTracingVisibility(true);
}

void AIronMineOreWagon::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ReleaseVisuals();
    Super::EndPlay(EndPlayReason);
}

void AIronMineOreWagon::EnsureVisualPreload()
{
    if (GetNetMode() == NM_DedicatedServer || VisualLoadHandle.IsValid()) return;
    TArray<FSoftObjectPath> Paths;
    Paths.Reserve(16);
    Paths.Emplace(TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_FrontAxle.SM_LM_TimberWagon_FrontAxle"));
    Paths.Emplace(TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Wheel.SM_LM_TimberWagon_Wheel"));
    Paths.Emplace(TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_StoneWagon_StoneLoad.SM_QRY_StoneWagon_StoneLoad"));
    Paths.Emplace(TEXT("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_OreHeap_CrushedIron.MI_IM_OreHeap_CrushedIron"));
    Paths.Emplace(TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_HorseHarness.SM_LM_HorseHarness"));
    Paths.Emplace(TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/SK_StableWarhorse.SK_StableWarhorse"));
    Paths.Emplace(TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/ManeR16/SK_Warhorse_Mane.SK_Warhorse_Mane"));
    Paths.Emplace(TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Animations/A_Warhorse_Idle.A_Warhorse_Idle"));
    Paths.Emplace(TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Animations/A_Warhorse_Walk.A_Warhorse_Walk"));
    for (int32 I = 1; I <= 4; ++I)
    {
        Paths.Emplace(FString::Printf(TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Audio/SW_Hoof_Walk_%02d.SW_Hoof_Walk_%02d"), I, I));
    }
    Paths.Emplace(TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Audio/ATT_StableHoof_Walk.ATT_StableHoof_Walk"));
    VisualLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            UpdateVisualResidency(true);
        }));
}

void AIronMineOreWagon::LoadAndApplyLocalAssets()
{
    if (GetNetMode() == NM_DedicatedServer || bAssetsBound) return;
    UStaticMesh* ChassisSM = ChassisMesh ? ChassisMesh->GetStaticMesh().Get() : nullptr;
    if (!ChassisSM)
    {
        ChassisSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_StoneWagon_Chassis.SM_QRY_StoneWagon_Chassis"));
    }
    auto* FrontAxleSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_FrontAxle.SM_LM_TimberWagon_FrontAxle"));
    auto* WheelSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Wheel.SM_LM_TimberWagon_Wheel"));
    auto* LoadSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_StoneWagon_StoneLoad.SM_QRY_StoneWagon_StoneLoad"));
    auto* LoadMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_OreHeap_CrushedIron.MI_IM_OreHeap_CrushedIron"));
    auto* HarnessSM = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_HorseHarness.SM_LM_HorseHarness"));
    auto* HorseSK = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/SK_StableWarhorse.SK_StableWarhorse"));
    auto* ManeSK = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/ManeR16/SK_Warhorse_Mane.SK_Warhorse_Mane"));
    auto* HIdle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Animations/A_Warhorse_Idle.A_Warhorse_Idle"));
    auto* HWalk = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Animations/A_Warhorse_Walk.A_Warhorse_Walk"));
    TArray<USoundBase*> Hooves;
    for (int32 I = 1; I <= 4; ++I)
    {
        if (auto* S = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Audio/SW_Hoof_Walk_%02d.SW_Hoof_Walk_%02d"), I, I)))
            Hooves.Add(S);
    }
    auto* Atten = LoadObject<USoundAttenuation>(nullptr, TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Audio/ATT_StableHoof_Walk.ATT_StableHoof_Walk"));
    ApplyArtAssets(ChassisSM, FrontAxleSM, WheelSM, LoadSM, LoadMat, HarnessSM, HorseSK, ManeSK, HIdle, HWalk, Hooves, Atten);
    bParkedPoseSettled = false;
    UpdateRayTracingVisibility(true);
}

void AIronMineOreWagon::ReleaseVisuals()
{
    if (VisualLoadHandle.IsValid())
    {
        VisualLoadHandle->CancelHandle();
        VisualLoadHandle.Reset();
    }
    if (GetNetMode() == NM_DedicatedServer)
    {
        bAssetsBound = false;
        return;
    }
    if (HorseManeMesh)
    {
        HorseManeMesh->SetLeaderPoseComponent(nullptr);
        HorseManeMesh->SetSkeletalMeshAsset(nullptr);
        HorseManeMesh->SetVisibility(false, false);
        HorseManeMesh->SetVisibleInRayTracing(false);
        HorseManeMesh->SetComponentTickEnabled(false);
    }
    if (HorseMesh)
    {
        HorseMesh->Stop();
        HorseMesh->AnimationData.AnimToPlay = nullptr;
        HorseMesh->SetAnimInstanceClass(nullptr);
        HorseMesh->SetSkeletalMeshAsset(nullptr);
        HorseMesh->SetVisibility(false, false);
        HorseMesh->SetVisibleInRayTracing(false);
        HorseMesh->SetComponentTickEnabled(false);
    }
    // Keep ChassisMesh bound to preserve solid QueryAndPhysics collision; release all decorative/animated meshes & audio.
    if (OreLoadMesh) OreLoadMesh->EmptyOverrideMaterials();
    for (UStaticMeshComponent* Comp : { OreLoadMesh.Get(), FrontAxleMesh.Get(),
        RearLeftWheel.Get(), RearRightWheel.Get(), FrontLeftWheel.Get(), FrontRightWheel.Get(), HarnessMesh.Get() })
    {
        if (Comp) Comp->SetStaticMesh(nullptr);
    }
    for (UStaticMeshComponent* Rein : { ReinLeftRearMesh.Get(), ReinLeftFrontMesh.Get(), ReinRightRearMesh.Get(), ReinRightFrontMesh.Get() })
    {
        if (Rein) Rein->SetVisibility(false);
    }
    HorseIdleClip = nullptr;
    HorseWalkClip = nullptr;
    HoofWalkSounds.Reset();
    HoofAttenuation = nullptr;
    bAssetsBound = false;
    bHorseWalking = false;
    bReinsVisible = false;
    bWagonRTVisible = false;
}

void AIronMineOreWagon::UpdateVisualResidency(bool bForce)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld()) return;
    const double Now = World->GetTimeSeconds();
    if (!bForce && Now < NextVisualResidencyCheckAt) return;
    NextVisualResidencyCheckAt = Now + 0.50;

    bool bHasView = false;
    const double Dist = VillagePresentationView::Distance(*World, GetActorLocation(), 0., &bHasView);
    const bool bForceKeep = UFPSFurnitureRestComponent::HasSeatedPlayerOnActor(World, this);
    const FPSWorkerHeadAppearance::EOutpostVisualAction Action = FPSWorkerHeadAppearance::EvaluateOutpostResidency(
        Now, Dist, bHasView, bAssetsBound, bForceKeep, /*bHiddenResting*/ false, LastVisualNeededAt);

    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::Release)
    {
        if (bAssetsBound || VisualLoadHandle.IsValid())
        {
            ReleaseVisuals();
        }
        return;
    }
    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::PreloadOnly)
    {
        if (!bAssetsBound)
        {
            EnsureVisualPreload();
        }
        return;
    }
    if (Action == FPSWorkerHeadAppearance::EOutpostVisualAction::KeepOrHydrate && !bAssetsBound)
    {
        if (!bHasView)
        {
            LoadAndApplyLocalAssets();
        }
        else
        {
            EnsureVisualPreload();
            if (!VisualLoadHandle.IsValid() || VisualLoadHandle->HasLoadCompleted())
            {
                LoadAndApplyLocalAssets();
            }
        }
    }
}

void AIronMineOreWagon::ApplyArtAssets(
    UStaticMesh* ChassisSM, UStaticMesh* FrontAxleSM, UStaticMesh* WheelSM, UStaticMesh* OreLoadSM,
    UMaterialInterface* OreLoadMat, UStaticMesh* HarnessSM, USkeletalMesh* HorseSK, USkeletalMesh* HorseManeSK,
    UAnimSequence* HorseIdleAnim, UAnimSequence* HorseWalkAnim,
    const TArray<USoundBase*>& HoofSounds, USoundAttenuation* HoofAtten)
{
    if (ChassisSM) ChassisMesh->SetStaticMesh(ChassisSM);
    if (GetNetMode() == NM_DedicatedServer)
    {
        HorseMesh->SetSkeletalMeshAsset(nullptr);
        HorseMesh->SetVisibility(false, false);
        HorseMesh->SetComponentTickEnabled(false);
        HorseManeMesh->SetSkeletalMeshAsset(nullptr);
        HorseManeMesh->SetVisibility(false, false);
        HorseManeMesh->SetComponentTickEnabled(false);
        bAssetsBound = false;
        return;
    }

    if (FrontAxleSM) FrontAxleMesh->SetStaticMesh(FrontAxleSM);
    if (WheelSM)
    {
        RearLeftWheel->SetStaticMesh(WheelSM);
        RearRightWheel->SetStaticMesh(WheelSM);
        FrontLeftWheel->SetStaticMesh(WheelSM);
        FrontRightWheel->SetStaticMesh(WheelSM);
    }
    if (OreLoadSM)
    {
        OreLoadMesh->SetStaticMesh(OreLoadSM);
        if (OreLoadMat)
        {
            for (int32 S = 0; S < OreLoadMesh->GetNumMaterials(); ++S)
            {
                OreLoadMesh->SetMaterial(S, OreLoadMat);
            }
        }
    }
    if (HarnessSM) HarnessMesh->SetStaticMesh(HarnessSM);

    if (HorseSK)
    {
        HorseMesh->SetSkeletalMeshAsset(HorseSK);
        HorseMesh->SetVisibility(true, false);
        HorseMesh->SetComponentTickEnabled(true);
        const auto& Ref = HorseSK->GetRefSkeleton();
        const int32 Mouth = Ref.FindBoneIndex(TEXT("mouth_socket"));
        const int32 Hip = Ref.FindBoneIndex(TEXT("pelvis"));
        if (Mouth != INDEX_NONE && Hip != INDEX_NONE)
        {
            const FVector Heading = Ref.GetBoneAbsoluteTransform(Mouth).GetLocation() - Ref.GetBoneAbsoluteTransform(Hip).GetLocation();
            HorseMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator(0.f, -Heading.Rotation().Yaw, 0.f));
        }
        if (HorseManeSK)
        {
            HorseManeMesh->SetSkeletalMeshAsset(HorseManeSK);
            HorseManeMesh->SetVisibility(true, false);
            HorseManeMesh->SetLeaderPoseComponent(HorseMesh);
            HorseManeMesh->SetComponentTickEnabled(false);
        }
    }

    HorseIdleClip = HorseIdleAnim;
    HorseWalkClip = HorseWalkAnim;
    HoofWalkSounds = HoofSounds;
    HoofAttenuation = HoofAtten;
    bAssetsBound = true;

    OreLoadMesh->SetVisibility(NetState.bLoaded);
    const bool bMovingNow = IsInTransit() && FMath::Abs(NetState.SpeedCmPerSec) > 5.f;
    bHorseWalking = bMovingNow;
    UAnimSequence* InitClip = bMovingNow ? HorseWalkClip.Get() : HorseIdleClip.Get();
    if (InitClip && HorseMesh->GetSkeletalMeshAsset())
    {
        HorseMesh->PlayAnimation(InitClip, true);
    }
}

void AIronMineOreWagon::EnsureRouteAndTerrain()
{
    if (bRouteBuilt && Hills.IsValid()) return;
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
    if (Hills.IsValid() && Hills->GetVillageSite().bPlaced)
    {
        IronMineSupplyRoute::BuildWorldPolyline(Hills->GetVillageSite(), RoutePoints, RouteCumulativeCm, RouteTotalCm);
        bRouteBuilt = (RoutePoints.Num() >= 2 && RouteTotalCm > 100.0);
    }
}

bool AIronMineOreWagon::IsInTransit() const
{
    const EIronMineWagonPhase P = GetPhase();
    return P == EIronMineWagonPhase::OutboundToVillage || P == EIronMineWagonPhase::ReturningToIronMine;
}

void AIronMineOreWagon::SetAuthoritativeState(EIronMineWagonPhase InPhase, bool bInLoaded, float InDistanceCm, float InSpeedCmPerSec)
{
    if (!HasAuthority()) return;
    EnsureRouteAndTerrain();
    const uint8 NextPhase = static_cast<uint8>(InPhase);
    const float ClampedDist = FMath::Clamp(InDistanceCm, 0.f, float(FMath::Max(1.0, RouteTotalCm)));
    const bool bPhaseChanged = (NetState.Phase != NextPhase) || (NetState.bLoaded != bInLoaded);
    const bool bInTransit = (InPhase == EIronMineWagonPhase::OutboundToVillage || InPhase == EIronMineWagonPhase::ReturningToIronMine);

    if (!bPhaseChanged && !bInTransit &&
        FMath::IsNearlyEqual(NetState.DistanceCm, ClampedDist, 0.5f) &&
        FMath::IsNearlyEqual(NetState.SpeedCmPerSec, InSpeedCmPerSec, 0.5f))
    {
        const float IdleNetHz = 0.5f;
        if (!FMath::IsNearlyEqual(GetNetUpdateFrequency(), IdleNetHz, 0.1f))
        {
            SetNetUpdateFrequency(IdleNetHz);
        }
        return;
    }

    const double Now = GetWorld() && GetWorld()->GetGameState()
        ? GetWorld()->GetGameState()->GetServerWorldTimeSeconds()
        : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
    NetState.Phase = NextPhase;
    NetState.bLoaded = bInLoaded;
    NetState.DistanceCm = ClampedDist;
    NetState.SpeedCmPerSec = InSpeedCmPerSec;
    NetState.ServerWorldTime = Now;
    if (GetNetMode() != NM_DedicatedServer)
    {
        OreLoadMesh->SetVisibility(bInLoaded);
    }

    const float DesiredNetHz = bInTransit ? 12.f : 0.5f;
    if (!FMath::IsNearlyEqual(GetNetUpdateFrequency(), DesiredNetHz, 0.1f))
    {
        SetNetUpdateFrequency(DesiredNetHz);
    }

    if (bPhaseChanged || bInTransit)
    {
        SetActorTickInterval(0.f);
    }
    if (bPhaseChanged)
    {
        bParkedPoseSettled = false;
        ForceNetUpdate();
    }
}

void AIronMineOreWagon::SetSupplyBlockState(bool bInBlocked, bool bInNightInvasion, int32 InRemainingRaiders)
{
    if (!HasAuthority()) return;
    const uint16 ClampedRaiders = uint16(FMath::Clamp(InRemainingRaiders, 0, 65535));
    const bool bChanged = (NetState.bSupplyBlocked != bInBlocked) ||
        (NetState.bNightInvasion != bInNightInvasion) ||
        (NetState.RemainingRaiders != ClampedRaiders);
    NetState.bSupplyBlocked = bInBlocked;
    NetState.bNightInvasion = bInNightInvasion;
    NetState.RemainingRaiders = ClampedRaiders;
    if (bChanged)
    {
        ForceNetUpdate();
    }
}

void AIronMineOreWagon::SetDriverWorker(AActor* InDriver)
{
    if (!HasAuthority()) return;
    if (DriverWorker.Get() == InDriver) return;
    DriverWorker = InDriver;
    WagonTransfer::ApplyMutualCollisionIgnore(this, InDriver);
    ForceNetUpdate();
}

void AIronMineOreWagon::RefreshDynamicReins()
{
    UpdateDynamicReins();
}

void AIronMineOreWagon::OnRep_NetState()
{
    SetActorTickInterval(0.f);
    if (GetNetMode() != NM_DedicatedServer)
    {
        OreLoadMesh->SetVisibility(NetState.bLoaded);
    }
    EnsureRouteAndTerrain();
    bParkedPoseSettled = false;

    float SnapTarget = NetState.DistanceCm;
    const bool bMoving = IsInTransit() && FMath::Abs(NetState.SpeedCmPerSec) > 5.f;
    if (bMoving && bRouteBuilt && GetWorld())
    {
        const double Now = GetWorld()->GetGameState()
            ? GetWorld()->GetGameState()->GetServerWorldTimeSeconds()
            : GetWorld()->GetTimeSeconds();
        const float ExtrapDt = FMath::Clamp(float(Now - NetState.ServerWorldTime), 0.f, 1.5f);
        SnapTarget = FMath::Clamp(NetState.DistanceCm + NetState.SpeedCmPerSec * ExtrapDt, 0.f, float(RouteTotalCm));
    }

    if (!bHasInitialNetSync || FMath::Abs(VisualDistanceCm - SnapTarget) > 900.f)
    {
        VisualDistanceCm = SnapTarget;
        if (bRouteBuilt)
        {
            bHasInitialNetSync = true;
            const bool bRet = (GetPhase() == EIronMineWagonPhase::ReturningToIronMine);
            ApplyRoutePose(VisualDistanceCm, bRet, 0.f);
            LastAppliedDistanceCm = VisualDistanceCm;
            bLastAppliedReturning = bRet;
            bParkedPoseSettled = !bMoving;
        }
    }
}

double AIronMineOreWagon::SampleGroundZ(const FVector2D& XY) const
{
    const double BaseZ = Hills.IsValid() ? Hills->Height(XY.X, XY.Y) : GetActorLocation().Z;
    // Inside the Redridge Iron Mine compound (within 32 m of (3800, -3900)), trace against SM_IM_WorkGround_Terrain
    // so wagon wheels & horse hooves rest 0.0 mm flush on the sculpted compound ground mesh (zero float/sink).
    if (FVector2D::DistSquared(XY, FVector2D(3800.0, -3900.0)) <= FMath::Square(3200.0))
    {
        if (UWorld* World = GetWorld())
        {
            FCollisionQueryParams QParams(SCENE_QUERY_STAT(IronMineWagonGround), false);
            QParams.AddIgnoredActor(this);
            TArray<FHitResult> Hits;
            if (World->LineTraceMultiByChannel(Hits, FVector(XY.X, XY.Y, BaseZ + 140.0), FVector(XY.X, XY.Y, BaseZ - 140.0), ECC_WorldStatic, QParams))
            {
                double BestZ = BaseZ;
                bool bFound = false;
                for (const FHitResult& Hit : Hits)
                {
                    if (!Hit.bBlockingHit || Hit.ImpactNormal.Z < 0.72f) continue;
                    const double Z = Hit.ImpactPoint.Z;
                    if (Z < BaseZ - 110.0 || Z > BaseZ + 110.0) continue;
                    if (!bFound || Z > BestZ)
                    {
                        BestZ = Z;
                        bFound = true;
                    }
                }
                if (bFound) return BestZ;
            }
        }
    }
    return BaseZ;
}

void AIronMineOreWagon::UpdateRayTracingVisibility(bool bForce)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    const double Now = World->GetTimeSeconds();
    if (!bForce && Now < NextWagonRTCheckAt) return;
    NextWagonRTCheckAt = Now + 0.5;

    static const auto* RTDistCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Hills.HorseRayTracingDistCm"));
    const float LimitCm = RTDistCVar ? RTDistCVar->GetFloat() : 2200.f;
    bool bWantRT = LimitCm <= 0.f;
    if (!bWantRT)
    {
        bool bHasView = false;
        const FVector HorseLoc = HorseMesh ? HorseMesh->GetComponentLocation() : GetActorLocation();
        const double Dist = VillagePresentationView::Distance(*World, HorseLoc, 0., &bHasView);
        const double Cutoff = bWagonRTVisible ? (double(LimitCm) + 300.) : double(LimitCm);
        bWantRT = bHasView && Dist <= Cutoff;
    }
    if (bForce || bWantRT != bWagonRTVisible)
    {
        bWagonRTVisible = bWantRT;
        if (HorseMesh) HorseMesh->SetVisibleInRayTracing(bWantRT);
        if (HorseManeMesh) HorseManeMesh->SetVisibleInRayTracing(bWantRT);
    }
}

void AIronMineOreWagon::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateVisualResidency(false);
    if (bAssetsBound)
    {
        UpdateRayTracingVisibility(false);
    }
    EnsureRouteAndTerrain();
    if (!bRouteBuilt) return;

    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
    const EIronMineWagonPhase Phase = GetPhase();
    const bool bMoving = IsInTransit() && FMath::Abs(NetState.SpeedCmPerSec) > 5.f;
    const bool bReturning = (Phase == EIronMineWagonPhase::ReturningToIronMine);

    float TargetDist = NetState.DistanceCm;
    if (!HasAuthority() && bMoving)
    {
        const double Now = GetWorld() && GetWorld()->GetGameState()
            ? GetWorld()->GetGameState()->GetServerWorldTimeSeconds()
            : GetWorld()->GetTimeSeconds();
        const float ExtrapDt = FMath::Clamp(float(Now - NetState.ServerWorldTime), 0.f, 1.5f);
        TargetDist = FMath::Clamp(NetState.DistanceCm + NetState.SpeedCmPerSec * ExtrapDt, 0.f, float(RouteTotalCm));
    }

    const float PrevDist = VisualDistanceCm;
    bool bJustSnapped = false;
    if (HasAuthority())
    {
        VisualDistanceCm = TargetDist;
        bHasInitialNetSync = true;
    }
    else if (!bHasInitialNetSync)
    {
        VisualDistanceCm = TargetDist;
        bHasInitialNetSync = true;
        bJustSnapped = true;
    }
    else if (bMoving)
    {
        const float Predicted = FMath::Clamp(VisualDistanceCm + NetState.SpeedCmPerSec * Dt, 0.f, float(RouteTotalCm));
        VisualDistanceCm = FMath::FInterpTo(Predicted, TargetDist, Dt, 8.f);
    }
    else
    {
        VisualDistanceCm = FMath::FInterpTo(VisualDistanceCm, TargetDist, Dt, 12.f);
    }

    const float DeltaTravelCm = bJustSnapped ? 0.f : FMath::Abs(VisualDistanceCm - PrevDist);
    WheelRollCm += DeltaTravelCm;

    const bool bNeedsPoseUpdate = bMoving || bJustSnapped || !bParkedPoseSettled ||
        !FMath::IsNearlyEqual(VisualDistanceCm, LastAppliedDistanceCm, 0.05f) ||
        (bReturning != bLastAppliedReturning);
    if (bNeedsPoseUpdate)
    {
        ApplyRoutePose(VisualDistanceCm, bReturning, bJustSnapped ? 0.f : Dt);
        LastAppliedDistanceCm = VisualDistanceCm;
        bLastAppliedReturning = bReturning;
        bParkedPoseSettled = !bMoving && FMath::IsNearlyEqual(VisualDistanceCm, TargetDist, 0.05f);
    }

    if (GetNetMode() != NM_DedicatedServer && bAssetsBound)
    {
        UpdateHorseAnimation(bMoving, FMath::Abs(NetState.SpeedCmPerSec));
        if (bMoving || bReinsVisible)
        {
            UpdateDynamicReins();
        }
        if (bMoving)
        {
            TryPlayHoofSound(FMath::Abs(NetState.SpeedCmPerSec));
        }
    }

    const float DesiredTick = (!bMoving && bParkedPoseSettled && !bReinsVisible) ? 0.25f : 0.f;
    if (!FMath::IsNearlyEqual(GetActorTickInterval(), DesiredTick, 0.01f))
    {
        SetActorTickInterval(DesiredTick);
    }
}

void AIronMineOreWagon::ApplyRoutePose(float DistanceCm, bool bFacingReturn, float DeltaSeconds)
{
    if (!bRouteBuilt) return;
    const float Sign = bFacingReturn ? -1.f : 1.f;
    const double CenterD = FMath::Clamp<double>(DistanceCm, 160.0, FMath::Max(161.0, RouteTotalCm - 360.0));
    const double RearD = FMath::Clamp(CenterD - Sign * double(IronMineWagonGeom::FrontAxleX), 0.0, RouteTotalCm);
    const double FrontD = FMath::Clamp(CenterD + Sign * double(IronMineWagonGeom::FrontAxleX), 0.0, RouteTotalCm);
    const double HorseD = FMath::Clamp(FrontD + Sign * double(IronMineWagonGeom::HorseOffsetFromFrontAxleX), 0.0, RouteTotalCm);

    FVector2D RearXY, FrontXY, HorseXY, UnusedTan;
    IronMineSupplyRoute::SampleAtDistance(RoutePoints, RouteCumulativeCm, RearD, RearXY, UnusedTan);
    IronMineSupplyRoute::SampleAtDistance(RoutePoints, RouteCumulativeCm, FrontD, FrontXY, UnusedTan);
    IronMineSupplyRoute::SampleAtDistance(RoutePoints, RouteCumulativeCm, HorseD, HorseXY, UnusedTan);

    const FVector RearP(RearXY.X, RearXY.Y, SampleGroundZ(RearXY));
    const FVector FrontP(FrontXY.X, FrontXY.Y, SampleGroundZ(FrontXY));
    const FVector CenterP = 0.5 * (RearP + FrontP);

    FVector Forward = (FrontP - RearP).GetSafeNormal();
    if (Forward.IsNearlyZero()) Forward = FVector(1.0, 0.0, 0.0);
    FVector RightFlat(-Forward.Y, Forward.X, 0.0);
    RightFlat = RightFlat.GetSafeNormal();
    if (RightFlat.IsNearlyZero()) RightFlat = FVector::RightVector;
    const FVector2D LeftSampleXY(CenterP.X - RightFlat.X * 72.0, CenterP.Y - RightFlat.Y * 72.0);
    const FVector2D RightSampleXY(CenterP.X + RightFlat.X * 72.0, CenterP.Y + RightFlat.Y * 72.0);
    const FVector RightSlope = (FVector(RightSampleXY, SampleGroundZ(RightSampleXY)) - FVector(LeftSampleXY, SampleGroundZ(LeftSampleXY))).GetSafeNormal();
    const FVector Up = FVector::CrossProduct(RightSlope, Forward).GetSafeNormal();
    const FRotator ChassisRot = FRotationMatrix::MakeFromXZ(Forward, Up.Z > 0.3 ? Up : FVector::UpVector).Rotator();

    SetActorLocationAndRotation(CenterP, ChassisRot);

    FVector2D HorseVec = HorseXY - FrontXY;
    const float ChassisYaw = ChassisRot.Yaw;
    float TargetSteerYaw = 0.f;
    if (HorseVec.SizeSquared() > 25.0)
    {
        const float HorseYaw = FMath::RadiansToDegrees(FMath::Atan2(HorseVec.Y, HorseVec.X));
        TargetSteerYaw = FMath::Clamp(FRotator::NormalizeAxis(HorseYaw - ChassisYaw), -30.f, 30.f);
    }
    CurrentSteerYawDeg = (DeltaSeconds > 0.f)
        ? FMath::FInterpTo(CurrentSteerYawDeg, TargetSteerYaw, DeltaSeconds, 5.5f)
        : TargetSteerYaw;

    FrontAxlePivot->SetRelativeRotation(FRotator(0.f, CurrentSteerYawDeg, 0.f));
    const FVector FlatHorseBase = HorseRoot->GetComponentLocation();
    const double HorseGroundZ = SampleGroundZ(FVector2D(FlatHorseBase.X, FlatHorseBase.Y));
    const float TargetShaftPitchDeg = FMath::Clamp(
        FMath::RadiansToDegrees(FMath::Atan2(float(HorseGroundZ - FlatHorseBase.Z), IronMineWagonGeom::HorseOffsetFromFrontAxleX)),
        -12.f, 12.f);
    CurrentShaftPitchDeg = (DeltaSeconds > 0.f)
        ? FMath::FInterpTo(CurrentShaftPitchDeg, TargetShaftPitchDeg, DeltaSeconds, 7.f)
        : TargetShaftPitchDeg;
    FrontAxlePivot->SetRelativeRotation(FRotator(CurrentShaftPitchDeg, CurrentSteerYawDeg, 0.f));

    const FVector HorseLoc = HorseRoot->GetComponentLocation();
    FVector HorseFwdXY = HorseRoot->GetForwardVector();
    HorseFwdXY.Z = 0.0;
    HorseFwdXY = HorseFwdXY.GetSafeNormal();
    if (HorseFwdXY.IsNearlyZero()) HorseFwdXY = FVector(1.0, 0.0, 0.0);
    const double HindZ = SampleGroundZ(FVector2D(HorseLoc.X - HorseFwdXY.X * 75.0, HorseLoc.Y - HorseFwdXY.Y * 75.0));
    const double ForeZ = SampleGroundZ(FVector2D(HorseLoc.X + HorseFwdXY.X * 65.0, HorseLoc.Y + HorseFwdXY.Y * 65.0));
    const float DesiredHorseWorldPitch = FMath::RadiansToDegrees(FMath::Atan2(float(ForeZ - HindZ), 140.f));
    const float CurrentHorseParentPitch = FrontAxlePivot->GetComponentRotation().Pitch;
    const float ResidualHorsePitch = FMath::Clamp(FRotator::NormalizeAxis(DesiredHorseWorldPitch - CurrentHorseParentPitch), -10.f, 10.f);
    HorseRoot->SetRelativeRotation(FRotator(ResidualHorsePitch, 0.f, 0.f));

    const double PostHingeGroundZ = SampleGroundZ(FVector2D(HorseLoc.X, HorseLoc.Y));
    const float MicroZAdj = FMath::Clamp(float(PostHingeGroundZ - HorseLoc.Z), -3.f, 3.f);
    const FVector TargetMicroLoc(0.f, 0.f, MicroZAdj);
    if (!HorseMesh->GetRelativeLocation().Equals(TargetMicroLoc, 0.05))
    {
        HorseMesh->SetRelativeLocation(TargetMicroLoc);
    }
    if (!HarnessMesh->GetRelativeLocation().Equals(TargetMicroLoc, 0.05))
    {
        HarnessMesh->SetRelativeLocation(TargetMicroLoc);
    }

    const float RearAngleDeg = FMath::Fmod((WheelRollCm / IronMineWagonGeom::RearWheelRadiusCm) * (180.f / PI), 360.f);
    const float FrontAngleDeg = FMath::Fmod((WheelRollCm / IronMineWagonGeom::FrontWheelRadiusCm) * (180.f / PI), 360.f);
    RearRightWheel->SetRelativeRotation(FRotator(-RearAngleDeg, 0.f, 0.f));
    RearLeftWheel->SetRelativeRotation(FRotator(RearAngleDeg, 180.f, 0.f));
    FrontRightWheel->SetRelativeRotation(FRotator(-FrontAngleDeg, 0.f, 0.f));
    FrontLeftWheel->SetRelativeRotation(FRotator(FrontAngleDeg, 180.f, 0.f));
}

void AIronMineOreWagon::UpdateHorseAnimation(bool bMoving, float SpeedCmPerSec)
{
    if (!HorseMesh || !HorseMesh->GetSkeletalMeshAsset()) return;
    if (bMoving != bHorseWalking)
    {
        bHorseWalking = bMoving;
        UAnimSequence* Clip = bMoving ? HorseWalkClip : HorseIdleClip;
        if (Clip)
        {
            HorseMesh->PlayAnimation(Clip, true);
        }
    }
    if (bMoving && HorseWalkClip)
    {
        const float Rate = FMath::Clamp(SpeedCmPerSec / 185.f, 0.75f, 1.85f);
        HorseMesh->SetPlayRate(Rate);
    }
    else
    {
        HorseMesh->SetPlayRate(1.f);
    }
}

void AIronMineOreWagon::UpdateDynamicReins()
{
    if (GetNetMode() == NM_DedicatedServer) return;
    AActor* Driver = DriverWorker.Get();
    const bool bDriverSeated = IsValid(Driver) && IsInTransit();
    const bool bShowReins = bDriverSeated && HorseMesh && HorseMesh->GetSkeletalMeshAsset();
    if (!bShowReins)
    {
        if (bReinsVisible)
        {
            for (UStaticMeshComponent* Comp : { ReinLeftRearMesh.Get(), ReinLeftFrontMesh.Get(), ReinRightRearMesh.Get(), ReinRightFrontMesh.Get() })
            {
                if (Comp && Comp->IsVisible()) Comp->SetVisibility(false);
            }
            bReinsVisible = false;
        }
        return;
    }
    if (bReinsVisible && !HorseMesh->WasRecentlyRendered(0.5f))
    {
        return;
    }
    bReinsVisible = true;

    const USkeletalMeshComponent* DriverBody = Driver->FindComponentByClass<USkeletalMeshComponent>();
    if (!DriverBody || !DriverBody->GetSkeletalMeshAsset()) return;

    const FVector MouthPos = HorseMesh->DoesSocketExist(TEXT("mouth_socket"))
        ? HorseMesh->GetSocketLocation(TEXT("mouth_socket"))
        : HorseRoot->GetComponentTransform().TransformPosition(FVector(126.0, 0.0, 152.0));
    const FVector HorseRight = HorseRoot->GetRightVector();
    const FTransform HarnessTf = HarnessMesh->GetComponentTransform();

    auto PlaceSegment = [](UStaticMeshComponent* Comp, const FVector& A, const FVector& B)
    {
        if (!Comp) return;
        const FVector Delta = B - A;
        const float Len = Delta.Size();
        if (Len < 4.f)
        {
            Comp->SetVisibility(false);
            return;
        }
        Comp->SetVisibility(true);
        const FVector Mid = 0.5 * (A + B);
        const FQuat Rot = FRotationMatrix::MakeFromZ(Delta / Len).ToQuat();
        Comp->SetWorldLocationAndRotation(Mid, Rot);
        Comp->SetWorldScale3D(FVector(0.014f, 0.014f, Len / 100.f));
    };

    auto PlaceReinPair = [&](UStaticMeshComponent* RearComp, UStaticMeshComponent* FrontComp, FName HandBone, float SideSign)
    {
        const FVector HandPos = DriverBody->DoesSocketExist(HandBone)
            ? DriverBody->GetSocketLocation(HandBone)
            : DriverSeatAnchor->GetComponentTransform().TransformPosition(FVector(22.0, SideSign * 14.5, 42.0));
        const FVector TerretPos = HarnessTf.TransformPosition(FVector(
            IronMineWagonGeom::ReinTerretX, SideSign * IronMineWagonGeom::ReinTerretHalfY, IronMineWagonGeom::ReinTerretZ));
        const FVector BitPos = MouthPos + HorseRight * (SideSign * 8.0);
        PlaceSegment(RearComp, HandPos, TerretPos);
        PlaceSegment(FrontComp, TerretPos, BitPos);
    };

    PlaceReinPair(ReinLeftRearMesh.Get(), ReinLeftFrontMesh.Get(), TEXT("hand_l"), -1.f);
    PlaceReinPair(ReinRightRearMesh.Get(), ReinRightFrontMesh.Get(), TEXT("hand_r"), +1.f);
}

void AIronMineOreWagon::TryPlayHoofSound(float SpeedCmPerSec)
{
    if (HoofWalkSounds.IsEmpty() || GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    const float Now = World->GetTimeSeconds();
    if (Now < NextHoofSoundAt) return;

    bool bNearListener = false;
    if (APlayerController* LocalPC = World->GetFirstPlayerController())
    {
        if (APawn* P = LocalPC->GetPawn())
        {
            bNearListener = FVector::DistSquared(P->GetActorLocation(), GetActorLocation()) < FMath::Square(4500.f);
        }
    }
    const float StepInterval = FMath::Clamp(115.f / FMath::Max(120.f, SpeedCmPerSec), 0.24f, 0.52f);
    NextHoofSoundAt = Now + StepInterval;
    if (!bNearListener) return;

    USoundBase* Clip = HoofWalkSounds[HoofStepIndex % HoofWalkSounds.Num()];
    ++HoofStepIndex;
    if (Clip)
    {
        UGameplayStatics::PlaySoundAtLocation(
            World, Clip, HorseRoot->GetComponentLocation(), 0.55f,
            FMath::FRandRange(0.92f, 1.08f), 0.f, HoofAttenuation);
    }
}
