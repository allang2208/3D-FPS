#include "VillageDivisionDressing.h"
#include "HillsTavernSite.h"
#include "TemperateHillsWorld.h"
#include "TemperateHillsSurface.h"
#include "TemperateVillageLayout.inl"
#include "TownEnergy.h"
#include "VillageMasonry.h"
#include "../FPSWeatherManager.h"
#include "Components/DecalComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureLightProfile.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace
{
static TAutoConsoleVariable<int32> CVarVillageDivisionV2(
    TEXT("fps.Hills.VillageDivisionV2"),
    1,
    TEXT("Enable VillageLayoutV2-R1 Division-style street cover, gate checkpoints, wayfinding, and work-yard vignettes (0/1)."));

enum class EVdv2SolidMesh : uint8
{
    WallLeanToShed,
    TarpCrateStackA,
    TarpCrateStackB,
    ChevalDeFrise,
    TailorLaneArch,
    TimberYardShed,
    OutdoorSupplyStack,
    VillageNoticeBoard,
    OverheadBannerSpan,
    SandbagPile,
    SandbagStack,
    SandbagStackTall,
    WarehouseBarrel,
    WarehouseCrateA,
    GunshopShippingCrate,
    GunshopPowderKegs,
    GunshopWaitingBench,
    FirewoodStack,
    ChoppingBlock,
    LogBench,
    ChoppingStumpA,
    TimberRack,
    WagonWheel,
    CarpenterLogStack,
    CarpenterWashBarrel,
    CarpenterStackedCases,
    MillBarrow,
    MillTiedSack,
    MillMeasure,
    SmithWheelCases,
    SmithTongStand,
    TavernAleCask,
    TavernTapCask,
    TradeWaypost,
    PracticeTarget,
    Count
};

enum class EVdv2VisualMesh : uint8
{
    HangingIronLamp,
    ChapelPathStone,
    IvyV0,
    IvyV1,
    IvyV2,
    GravelCluster01,
    GravelCluster03,
    GravelCluster05,
    CurbMossySmall,
    WeedCurbsideA,
    WeedLeafyA,
    GrassClumpsA,
    Count
};

const FSoftObjectPath& SolidMeshPath(EVdv2SolidMesh Kind)
{
    static const FSoftObjectPath Paths[int32(EVdv2SolidMesh::Count)] = {
        // M1-M5 newly authored Normandy modular assets
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_WallLeanToShed.SM_VDV2_WallLeanToShed")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_A.SM_VDV2_TarpCrateStack_A")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_B.SM_VDV2_TarpCrateStack_B")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_ChevalDeFrise.SM_VDV2_ChevalDeFrise")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TailorLaneArch.SM_VDV2_TailorLaneArch")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TimberYardShed.SM_VDV2_TimberYardShed")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_OutdoorSupplyCrateStack.SM_VDV2_OutdoorSupplyCrateStack")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_VillageNoticeBoard.SM_VDV2_VillageNoticeBoard")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_OverheadPennant_8m.SM_VDV2_OverheadPennant_8m")),
        // Reused village & region tactical/storytelling props (+0 MB VRAM)
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagPile.SM_CAV_M16_SandbagPile")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStack.SM_CAV_M16_SandbagStack")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_M16_SandbagStackTall.SM_CAV_M16_SandbagStackTall")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel.SM_WarehouseQuixel_Barrel")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA.SM_WarehouseQuixel_CrateA")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_ShippingCrate_R3.SM_Gunshop_ShippingCrate_R3")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_PowderKegs_R3.SM_Gunshop_PowderKegs_R3")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageGunshop/Fixtures/SM_Gunshop_WaitingBench_R2.SM_Gunshop_WaitingBench_R2")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_FirewoodStack.SM_HL_FirewoodStack")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_ChoppingBlock.SM_HL_ChoppingBlock")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_LogBench.SM_HL_LogBench")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA.SM_LM_ChoppingStumpA")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_TimberRack.SM_LM_TimberRack")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Wheel.SM_LM_TimberWagon_Wheel")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/SM_CarpenterLogStack.SM_CarpenterLogStack")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel.SM_CarpenterWashBarrel")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterStackedCases.SM_CarpenterStackedCases")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillBarrow.SM_MillBarrow")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillTiedSack.SM_MillTiedSack")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Meshes/SM_MillMeasure.SM_MillMeasure")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithWheelAndCases.SM_SmithWheelAndCases")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/TradeSign/SM_SmithTongStand.SM_SmithTongStand")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/VillageTavern/Service/SM_TavernAleCask.SM_TavernAleCask")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/VillageTavern/Service/SM_TavernTapCask.SM_TavernTapCask")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageTradeSigns/SM_TradeWaypost.SM_TradeWaypost")),
        FSoftObjectPath(TEXT("/Game/Props/PracticeTarget20261002/SM_PracticeTarget.SM_PracticeTarget")),
    };
    return Paths[int32(Kind)];
}

const FSoftObjectPath& VisualMeshPath(EVdv2VisualMesh Kind)
{
    static const FSoftObjectPath Paths[int32(EVdv2VisualMesh::Count)] = {
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Props/hanging_iron_lamp/SM_yf1jear_tier_2/StaticMeshes/SM_WHQ_hanging_iron_lamp.SM_WHQ_hanging_iron_lamp")),
        FSoftObjectPath(TEXT("/Game/WorldGeneration/TemperateHills/OldChapel/Meshes/SM_ChapelYardPathStone.SM_ChapelYardPathStone")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V0.SM_CAV_R3_vine_english_ivy_V0")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V1.SM_CAV_R3_vine_english_ivy_V1")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Meshes/SM_CAV_R3_vine_english_ivy_V2.SM_CAV_R3_vine_english_ivy_V2")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_01.SM_RoadGravelCluster_01")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03.SM_RoadGravelCluster_03")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_05.SM_RoadGravelCluster_05")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_small/Meshes/SM_RoadCurb_MossyNordicB.SM_RoadCurb_MossyNordicB")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarA.SM_uldlfcwja_VarA")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_leafy_a/rbcuh_tier_2/StaticMeshes/SM_rbcuh_VarA.SM_rbcuh_VarA")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_clumps_a/qmBr2_tier_2/StaticMeshes/SM_qmBr2_VarA.SM_qmBr2_VarA")),
    };
    return Paths[int32(Kind)];
}

const FSoftObjectPath GroundWearMatPath = VillageMasonry::CastleMesh(TEXT("M_DefenseGroundWear"));
const FSoftObjectPath WagonRutsDecalPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials/MI_VDV2_Decal_WagonRuts.MI_VDV2_Decal_WagonRuts"));
const FSoftObjectPath HayLitterDecalPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials/MI_VDV2_Decal_HayLitter.MI_VDV2_Decal_HayLitter"));
const FSoftObjectPath WallStainDecalPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials/MI_VDV2_Decal_WallStain.MI_VDV2_Decal_WallStain"));
const FSoftObjectPath LanternIESPath(TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage.IES_LanternCage"));
const FSoftObjectPath LightConeMeshPath(TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/SM_VillageLightCone.SM_VillageLightCone"));
const FSoftObjectPath LightConeMatPath(TEXT("/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone.M_VillageFakeVolumetricCone"));

/**
 * Deterministic Hard Keep-Out Guard in Village-Local Coordinates (cm).
 * Strictly protects:
 *   1. High-Energy Crystal (-940, -1340) R = 550 cm
 *   2. Tavern 3-Wagon Forecourt [-1550..-150] x [+200..+2450]
 *   3. East Street Wagon Corridor [-1100..+6500] x [+480..+1060]
 *   4. West Road Wagon Corridor [-6500..-1100] x [-255..+255]
 *   5. Widened High Wall Ramparts (InsideWidenedHighWallFootprint)
 *   6. OldChapel Courtyard [-40..+4200] x [-3020..+340]
 *   7. All 9 Streamed Buildings (Beds[0..8]), Smelting Yard (Beds[26]), Stone Yard Walls (Beds[127..236])
 *   8. Warehouse, MechanicalWorkshop, Keep Tower (5806, -605)
 *   9. StableBarn & Expanded Stable Yard + CartLane/HorseLane
 *  10. Every Village Road in TemperateVillageLayout::Roads[] (unless bAllowOnRoad for stepping stones / arch span)
 */
struct FHardKeepoutGuard
{
    const FTemperateVillageSite& Site;

    static bool InsideRect(const FVector2D& P, double X0, double X1, double Y0, double Y1, double R)
    {
        return P.X + R > X0 && P.X - R < X1 && P.Y + R > Y0 && P.Y - R < Y1;
    }

    static bool InsideBed(const TemperateVillageLayout::FBox& B, const FVector2D& P, double ScaleHalf, double PadCm)
    {
        const double DX = P.X - B.X;
        const double DY = P.Y - B.Y;
        const double LX = DX * B.Cos + DY * B.Sin;
        const double LY = -DX * B.Sin + DY * B.Cos;
        return FMath::Abs(LX) < (B.HalfX * ScaleHalf + PadCm) && FMath::Abs(LY) < (B.HalfY * ScaleHalf + PadCm);
    }

    bool IsBlocked(const FVector2D& LocalP, double RadiusCm, bool bAllowOnRoad, FString* OutReason = nullptr) const
    {
        auto Reject = [&](const TCHAR* Reason)
        {
            if (OutReason) *OutReason = Reason;
            return true;
        };

        // 1. High-Energy Crystal keep-out (R = 550 cm strictly open!)
        if (FVector2D::DistSquared(LocalP, FVector2D(-940.0, -1340.0)) < FMath::Square(550.0 + RadiusCm))
            return Reject(TEXT("HighEnergyCrystal"));

        // 2. Tavern 3-Wagon Forecourt (100% obstacle-free!)
        if (InsideRect(LocalP, -1550.0, -150.0, 200.0, 2450.0, RadiusCm))
            return Reject(TEXT("TavernWagonForecourt"));

        // 3. East Street Wagon Corridor (Y in [480..1060] up to X=4500, shifting to East Gate Y in [245..755] past X=4500)
        if (!bAllowOnRoad && InsideRect(LocalP, -1100.0, 4500.0, 480.0, 1060.0, RadiusCm))
            return Reject(TEXT("EastStreetWagonCorridor"));
        if (!bAllowOnRoad && InsideRect(LocalP, 4500.0, 6500.0, 245.0, 755.0, RadiusCm))
            return Reject(TEXT("EastGateWagonCorridor"));

        // 4. West Gate & West Road Wagon Corridor (Y in [-255..+255])
        if (!bAllowOnRoad && InsideRect(LocalP, -6500.0, -1100.0, -255.0, 255.0, RadiusCm))
            return Reject(TEXT("WestRoadWagonCorridor"));

        // 5. Widened High Wall Ramparts (prevents clipping when Village High Wall is repaired!)
        if (Site.InsideWidenedHighWallFootprint(LocalP, RadiusCm + 15.0))
            return Reject(TEXT("WidenedHighWall"));

        // 6. OldChapel Courtyard interior (South wall exterior is at Y=+340)
        if (InsideRect(LocalP, -40.0, 4200.0, -3020.0, 340.0, RadiusCm))
            return Reject(TEXT("OldChapelCourtyard"));

        // 7. Streamed Buildings (Beds[0..8]) + Blacksmith Smelting Yard (Beds[26])
        for (int32 I = 0; I <= 8; ++I)
        {
            if (InsideBed(TemperateVillageLayout::Beds[I], LocalP, 1.0, RadiusCm + 15.0))
                return Reject(TEXT("StreamedBuilding"));
        }
        if (InsideBed(TemperateVillageLayout::Beds[26], LocalP, 1.0, RadiusCm + 10.0))
            return Reject(TEXT("BlacksmithSmeltingYard"));

        // Stone Yard Walls (Beds[127..236]): check against true stone wall core (~42% of wide grading bed)
        constexpr int32 NumBeds = UE_ARRAY_COUNT(TemperateVillageLayout::Beds);
        for (int32 I = 127; I <= 236 && I < NumBeds; ++I)
        {
            if (InsideBed(TemperateVillageLayout::Beds[I], LocalP, 0.45, RadiusCm))
                return Reject(TEXT("YardStoneWall"));
        }

        // 8. Warehouse, MechanicalWorkshop, Keep Tower
        if (FTemperateVillageSite::WarehouseBuildingEdge(LocalP) <= RadiusCm + 25.0)
            return Reject(TEXT("Warehouse"));
        if (FTemperateVillageSite::WorkshopEdge(LocalP) <= RadiusCm + 25.0)
            return Reject(TEXT("MechanicalWorkshop"));
        if (FVector2D::DistSquared(LocalP, FVector2D(5806.0, -605.0)) < FMath::Square(420.0 + RadiusCm))
            return Reject(TEXT("EastKeepTower"));

        // 9. StableBarn, Expanded Stable Yard & CartLane/HorseLane
        if (InsideRect(LocalP, 880.0, 5860.0, 3240.0, 4690.0, RadiusCm))
            return Reject(TEXT("StableExpandedYard"));
        if (InsideRect(LocalP, 4500.0, 5860.0, 1600.0, 3260.0, RadiusCm))
            return Reject(TEXT("StableNorthYard"));
        if (InsideRect(LocalP, 4380.0, 5940.0, 740.0, 1815.0, RadiusCm))
            return Reject(TEXT("StableCartLane"));

        // 10. All Village Roads (strictly clear for solid props)
        if (!bAllowOnRoad)
        {
            for (const auto& Road : TemperateVillageLayout::Roads)
            {
                const FVector2D A(Road.X, Road.Y), D(Road.DX, Road.DY);
                const double LenSq = D.SizeSquared();
                if (LenSq < 1.0) continue;
                const double T = FMath::Clamp(FVector2D::DotProduct(LocalP - A, D) / LenSq, 0.0, 1.0);
                const double ClearDist = Road.HalfWidth + RadiusCm;
                if (FVector2D::DistSquared(LocalP, A + D * T) < ClearDist * ClearDist)
                    return Reject(TEXT("VillageRoad"));
            }
        }

        return false;
    }
};

float ComputeStaggeredLanternIgnition(float Hour, float IgniteHour, float ExtinguishHour)
{
    constexpr float RampH = 0.28f;
    if (Hour >= IgniteHour + RampH || Hour <= ExtinguishHour - RampH)
        return 1.0f;
    if (Hour > IgniteHour - RampH && Hour < IgniteHour + RampH)
        return FMath::SmoothStep(IgniteHour - RampH, IgniteHour + RampH, Hour);
    if (Hour > ExtinguishHour - RampH && Hour < ExtinguishHour + RampH)
        return 1.0f - FMath::SmoothStep(ExtinguishHour - RampH, ExtinguishHour + RampH, Hour);
    return 0.0f;
}

uint32 Hash2D(double X, double Y, uint32 Salt)
{
    const uint32 HX = GetTypeHash(FMath::RoundToInt(X * 0.5));
    const uint32 HY = GetTypeHash(FMath::RoundToInt(Y * 0.5));
    return HashCombineFast(HashCombineFast(HX, HY), Salt);
}

double UnitHash(uint32 S)
{
    S ^= S >> 16;
    S *= 0x7feb352dU;
    S ^= S >> 15;
    S *= 0x846ca68bU;
    S ^= S >> 16;
    return double(S & 0xFFFFu) / 65535.0;
}
} // namespace

UVillageDivisionDressing::UVillageDivisionDressing()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;
    PrimaryComponentTick.TickInterval = 0.25f;
    SetMobility(EComponentMobility::Static);
}

void UVillageDivisionDressing::AddBlockingAssetPaths(TArray<FSoftObjectPath>& Paths)
{
    for (int32 I = 0; I < int32(EVdv2SolidMesh::Count); ++I)
    {
        Paths.AddUnique(SolidMeshPath(EVdv2SolidMesh(I)));
    }
}

void UVillageDivisionDressing::AddVisualAssetPaths(TArray<FSoftObjectPath>& Paths)
{
    if (IsRunningDedicatedServer()) return;
    for (int32 I = 0; I < int32(EVdv2VisualMesh::Count); ++I)
    {
        Paths.AddUnique(VisualMeshPath(EVdv2VisualMesh(I)));
    }
    Paths.AddUnique(GroundWearMatPath);
    Paths.AddUnique(WagonRutsDecalPath);
    Paths.AddUnique(HayLitterDecalPath);
    Paths.AddUnique(WallStainDecalPath);
    Paths.AddUnique(LanternIESPath);
    Paths.AddUnique(LightConeMeshPath);
    Paths.AddUnique(LightConeMatPath);
}

void UVillageDivisionDressing::InitializeForWorld(ATemperateHillsWorld& InWorld)
{
    HillsWorld = &InWorld;
    Refresh();
}

void UVillageDivisionDressing::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ClearAll();
    Super::EndPlay(EndPlayReason);
}

void UVillageDivisionDressing::ClearAll()
{
    AActor* Owner = GetOwner();
    auto DestroyOwnedComp = [Owner](UActorComponent* Comp)
    {
        if (!IsValid(Comp)) return;
        if (IsValid(Owner)) Owner->RemoveInstanceComponent(Comp);
        Comp->DestroyComponent();
    };

    for (UInstancedStaticMeshComponent* Comp : SolidCoverGroups)
    {
        DestroyOwnedComp(Comp);
    }
    SolidCoverGroups.Reset();

    for (UInstancedStaticMeshComponent* Comp : VisualGroups)
    {
        DestroyOwnedComp(Comp);
    }
    VisualGroups.Reset();

    for (UDecalComponent* Decal : GroundDecals)
    {
        DestroyOwnedComp(Decal);
    }
    GroundDecals.Reset();

    for (UPointLightComponent* Light : LanternLights)
    {
        DestroyOwnedComp(Light);
    }
    LanternLights.Reset();
    LanternStates.Reset();

    DestroyOwnedComp(VolumetricConeISM);
    VolumetricConeISM = nullptr;
    VolumetricConeMID = nullptr;
    LastConeFogFactor = -1.0f;

    bHasBuiltSolid = false;
    bHasBuiltVisual = false;
    LastSolidHash = 0;
    SetComponentTickEnabled(false);
}

AFPSWeatherManager* UVillageDivisionDressing::ResolveWeatherManager()
{
    if (CachedWeather.IsValid()) return CachedWeather.Get();
    UWorld* World = GetWorld();
    if (!World) return nullptr;
    for (TActorIterator<AFPSWeatherManager> It(World); It; ++It)
    {
        if (IsValid(*It))
        {
            CachedWeather = *It;
            return *It;
        }
    }
    return nullptr;
}

void UVillageDivisionDressing::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    const int32 CurEnabled = CVarVillageDivisionV2.GetValueOnGameThread() != 0 ? 1 : 0;
    if (CurEnabled != LastCvarEnabled)
    {
        Refresh();
        return;
    }

    if (GetNetMode() == NM_DedicatedServer || !bHasBuiltVisual) return;
    UpdateLanternLighting(false);
}

void UVillageDivisionDressing::ApplyLanternState(float Hour, float Wetness, float Rain, bool bForce, float OverrideIgnition)
{
    if (GetNetMode() == NM_DedicatedServer) return;

    const bool bSuppressedByTavern = (OverrideIgnition < 0.0f)
        && UHillsTavernSite::IsLocalViewerStrictlyInsideTavern(GetWorld());
    const bool bPowerOutage = (OverrideIgnition < 0.0f) && !TownEnergy::Online(GetWorld());
    const float TargetSpec = FMath::Lerp(0.14f, 0.24f, Wetness);
    float MaxIgnition = 0.0f;
    for (FCheckpointLantern& L : LanternStates)
    {
        UPointLightComponent* Bulb = L.Light.Get();
        if (!IsValid(Bulb)) continue;

        const float Ign = (bSuppressedByTavern || bPowerOutage) ? 0.0f : ((OverrideIgnition >= 0.0f)
            ? FMath::Clamp(OverrideIgnition, 0.0f, 1.0f)
            : ComputeStaggeredLanternIgnition(Hour, L.IgniteHour, L.ExtinguishHour));
        MaxIgnition = FMath::Max(MaxIgnition, Ign);
        const float TargetInt = L.BaseIntensity * Ign;
        const bool bShouldBeVisible = TargetInt > 0.005f;

        if (Bulb->IsVisible() != bShouldBeVisible)
        {
            Bulb->SetVisibility(bShouldBeVisible);
        }
        if (bForce || FMath::Abs(TargetInt - L.LastAppliedIntensity) > 0.02f)
        {
            Bulb->SetIntensity(TargetInt);
            L.LastAppliedIntensity = TargetInt;
        }
        if (bForce || FMath::Abs(TargetSpec - L.LastAppliedSpecular) > 0.01f)
        {
            Bulb->SetSpecularScale(TargetSpec);
            L.LastAppliedSpecular = TargetSpec;
        }
    }

    if (IsValid(VolumetricConeISM) && IsValid(VolumetricConeMID))
    {
        const float MistBoost = FMath::Clamp(Rain, 0.0f, 1.0f);
        const float TargetConeFog = (MaxIgnition > 0.005f) ? MaxIgnition * FMath::Lerp(0.28f, 0.52f, MistBoost) : 0.0f;
        const bool bShowCones = TargetConeFog > 0.005f;

        if (VolumetricConeISM->IsVisible() != bShowCones)
        {
            VolumetricConeISM->SetVisibility(bShowCones);
        }
        if (bShowCones && (bForce || FMath::Abs(TargetConeFog - LastConeFogFactor) > 0.01f))
        {
            VolumetricConeMID->SetScalarParameterValue(TEXT("ConeFogFactor"), TargetConeFog);
            LastConeFogFactor = TargetConeFog;
        }
        else if (!bShowCones)
        {
            LastConeFogFactor = 0.0f;
        }
    }
}

void UVillageDivisionDressing::UpdateLanternLighting(bool bForce)
{
    if (GetNetMode() == NM_DedicatedServer) return;

    const AFPSWeatherManager* WM = ResolveWeatherManager();
    const float Hour = WM ? FMath::Fmod(WM->NormalizedDayTime * 24.0f + 24.0f, 24.0f) : 12.0f;
    const float Wetness = WM ? FMath::Clamp(WM->GetSurfaceWetness(), 0.0f, 1.0f) : 0.0f;
    const float RainBase = (WM && (WM->CurrentState == EFPSWeatherState::Rain || WM->CurrentState == EFPSWeatherState::Storm))
        ? FMath::Max(0.45f, Wetness) : 0.0f;
    const float CloudyBoost = (WM && WM->CurrentState == EFPSWeatherState::Cloudy) ? 0.20f : 0.0f;
    ApplyLanternState(Hour, Wetness, FMath::Max(RainBase, CloudyBoost), bForce, -1.0f);
}

void UVillageDivisionDressing::SetPreviewLightingState(float NightFactor, float Wetness)
{
    const float Wet = FMath::Clamp(Wetness, 0.0f, 1.0f);
    ApplyLanternState(22.0f, Wet, Wet, true, FMath::Clamp(NightFactor, 0.0f, 1.0f));
}

UVillageDivisionDressing* UVillageDivisionDressing::BuildPreviewInLevel(AActor* HostActor, float GroundZ)
{
    if (!IsValid(HostActor)) return nullptr;
    auto* Comp = NewObject<UVillageDivisionDressing>(HostActor, TEXT("VillageDivisionDressingPreview"), RF_Transient);
    HostActor->AddInstanceComponent(Comp);
    if (HostActor->GetRootComponent())
    {
        Comp->SetupAttachment(HostActor->GetRootComponent());
    }
    Comp->RegisterComponent();

    FTemperateVillageSite PreviewSite;
    PreviewSite.Ground = FVector(0.0, 0.0, double(GroundZ));
    PreviewSite.Axis = FVector2D(1.0, 0.0);
    PreviewSite.PadHalfX = 7000.0;
    PreviewSite.PadHalfY = 5500.0;
    PreviewSite.bHilltop = true;
    PreviewSite.bPlaced = true;

    Comp->BuildLayoutForSite(PreviewSite, [GroundZ](double, double) { return double(GroundZ); }, false, true, true);
    Comp->SetComponentTickEnabled(false);
    return Comp;
}

void UVillageDivisionDressing::Refresh()
{
    ATemperateHillsWorld* Hills = HillsWorld.Get();
    if (!IsValid(Hills)) return;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    if (!Site.bPlaced) return;

    const int32 Enabled = CVarVillageDivisionV2.GetValueOnGameThread() != 0 ? 1 : 0;
    LastCvarEnabled = Enabled;
    if (Enabled == 0)
    {
        if (bHasBuiltSolid || bHasBuiltVisual) ClearAll();
        // Keep lightweight client tick ONLY if we want live CVar re-enable without reload
        SetComponentTickEnabled(GetNetMode() != NM_DedicatedServer);
        return;
    }

    const bool bDedicated = (GetNetMode() == NM_DedicatedServer);
    const bool bWantVisual = !bDedicated && Hills->CanBuildForestWallDetails();

    uint32 SolidHash = 0x56445632u;
    SolidHash = HashCombineFast(SolidHash, GetTypeHash(FMath::RoundToInt(Site.Ground.X)));
    SolidHash = HashCombineFast(SolidHash, GetTypeHash(FMath::RoundToInt(Site.Ground.Y)));
    SolidHash = HashCombineFast(SolidHash, GetTypeHash(FMath::RoundToInt(Site.Ground.Z)));
    SolidHash = HashCombineFast(SolidHash, GetTypeHash(FMath::RoundToInt(Site.Axis.X * 1000.0)));
    SolidHash = HashCombineFast(SolidHash, GetTypeHash(FMath::RoundToInt(Site.Axis.Y * 1000.0)));
    SolidHash = HashCombineFast(SolidHash, uint32(Site.bHilltop ? 1u : 0u));

    if (bHasBuiltSolid && SolidHash == LastSolidHash)
    {
        if (!bWantVisual || bHasBuiltVisual)
        {
            return;
        }
        // Solid cover ISMs already match this site: append client-only visual accents/decals/lanterns
        // without destroying or re-registering solid Chaos collision / Listen-Server NavMesh!
        BuildLayoutForSite(Site, [Hills](double WX, double WY) { return Hills->Height(WX, WY); }, bDedicated, false, true);
        return;
    }

    ClearAll();
    LastSolidHash = SolidHash;
    LastCvarEnabled = Enabled;

    BuildLayoutForSite(Site, [Hills](double WX, double WY) { return Hills->Height(WX, WY); }, bDedicated, true, bWantVisual);
}

void UVillageDivisionDressing::BuildLayoutForSite(
    const FTemperateVillageSite& Site,
    TFunctionRef<double(double, double)> SampleZ,
    bool bDedicated,
    bool bBuildSolid,
    bool bWantVisual)
{
    const FRotator SiteRot = FVector(Site.Axis, 0.0).Rotation();
    const double SiteYawDeg = SiteRot.Yaw;
    const FHardKeepoutGuard Guard{ Site };

    auto LocalToWorldXY = [&](double LX, double LY) -> FVector2D
    {
        return Site.World(LX, LY);
    };

    auto SampleGroundZ = [&](double WX, double WY) -> double
    {
        return SampleZ(WX, WY);
    };

    auto SampleGroundNormal = [&](double WX, double WY) -> FVector
    {
        constexpr double D = 22.0;
        const double HX0 = SampleZ(WX - D, WY);
        const double HX1 = SampleZ(WX + D, WY);
        const double HY0 = SampleZ(WX, WY - D);
        const double HY1 = SampleZ(WX, WY + D);
        return FVector(HX0 - HX1, HY0 - HY1, 2.0 * D).GetSafeNormal();
    };

    TArray<FTransform> SolidBuckets[int32(EVdv2SolidMesh::Count)];
    TArray<FTransform> VisualBuckets[int32(EVdv2VisualMesh::Count)];
    int32 GuardRejected = 0;

    auto PlaceSolid = [&](EVdv2SolidMesh MeshKind, double LX, double LY, double LocalYawDeg, double Scale = 1.0,
                          double SinkCm = 0.0, double GuardRadiusCm = 35.0, double StraddleHalfSpanCm = 0.0)
    {
        if (!bBuildSolid) return;
        const FVector2D LP(LX, LY);
        FString Reason;
        if (StraddleHalfSpanCm > 1.0)
        {
            // Archway or twin-mast banner gantry spanning over a lane: validate its two ground posts (+-StraddleHalfSpanCm along local X)!
            const double Rad = FMath::DegreesToRadians(LocalYawDeg);
            const FVector2D AxisX(FMath::Cos(Rad), FMath::Sin(Rad));
            if (Guard.IsBlocked(LP - AxisX * StraddleHalfSpanCm, GuardRadiusCm, false, &Reason)
                || Guard.IsBlocked(LP + AxisX * StraddleHalfSpanCm, GuardRadiusCm, false, &Reason))
            {
                ++GuardRejected;
                UE_LOG(LogTemp, Warning, TEXT("VILLAGE_DIVISION_V2 guard rejected span kind=%d at (%.0f,%.0f) reason=%s"),
                    int32(MeshKind), LX, LY, *Reason);
                return;
            }
        }
        else if (Guard.IsBlocked(LP, GuardRadiusCm, false, &Reason))
        {
            ++GuardRejected;
            UE_LOG(LogTemp, Warning, TEXT("VILLAGE_DIVISION_V2 guard rejected solid kind=%d at (%.0f,%.0f) reason=%s"),
                int32(MeshKind), LX, LY, *Reason);
            return;
        }

        const FVector2D WXY = LocalToWorldXY(LX, LY);
        const double WZ = SampleGroundZ(WXY.X, WXY.Y) - SinkCm;
        const FTransform Xf(FRotator(0.0, SiteYawDeg + LocalYawDeg, 0.0), FVector(WXY.X, WXY.Y, WZ), FVector(Scale));
        SolidBuckets[int32(MeshKind)].Add(Xf);
    };

    auto PlaceVisual = [&](EVdv2VisualMesh MeshKind, double LX, double LY, double LocalYawDeg, double Scale = 1.0,
                           double ZOffsetCm = 0.0, bool bAlignNormal = false, bool bAllowOnRoad = true, double PitchDeg = 0.0, double RollDeg = 0.0)
    {
        if (!bWantVisual) return;
        const FVector2D WXY = LocalToWorldXY(LX, LY);
        const double WZ = SampleGroundZ(WXY.X, WXY.Y) + ZOffsetCm;
        FQuat Rot = FRotator(PitchDeg, SiteYawDeg + LocalYawDeg, RollDeg).Quaternion();
        if (bAlignNormal)
        {
            const FVector N = SampleGroundNormal(WXY.X, WXY.Y);
            Rot = FQuat::FindBetweenNormals(FVector::UpVector, N) * Rot;
        }
        VisualBuckets[int32(MeshKind)].Add(FTransform(Rot, FVector(WXY.X, WXY.Y, WZ), FVector(Scale)));
    };

    auto AddGroundAccentCluster = [&](double LX, double LY, double RadiusCm, uint32 Salt, int32 Pebbles = 4, int32 Weeds = 3)
    {
        if (!bWantVisual) return;
        for (int32 I = 0; I < Pebbles; ++I)
        {
            const uint32 S = Hash2D(LX + I * 19.0, LY - I * 13.0, Salt + 17u);
            const double Ang = UnitHash(S) * UE_TWO_PI;
            const double Dist = RadiusCm * (0.45 + 0.55 * UnitHash(S ^ 0x31u));
            const double PX = LX + FMath::Cos(Ang) * Dist;
            const double PY = LY + FMath::Sin(Ang) * Dist;
            if (Guard.IsBlocked(FVector2D(PX, PY), 10.0, false)) continue;
            const EVdv2VisualMesh Pick = (I % 3 == 0) ? EVdv2VisualMesh::GravelCluster01
                : ((I % 3 == 1) ? EVdv2VisualMesh::GravelCluster03 : EVdv2VisualMesh::GravelCluster05);
            const double Sc = 0.58 + 0.36 * UnitHash(S ^ 0x77u);
            PlaceVisual(Pick, PX, PY, UnitHash(S ^ 0x99u) * 360.0, Sc, -3.5, true, false);
        }
        for (int32 I = 0; I < Weeds; ++I)
        {
            const uint32 S = Hash2D(LX - I * 23.0, LY + I * 29.0, Salt + 91u);
            const double Ang = UnitHash(S) * UE_TWO_PI;
            const double Dist = RadiusCm * (0.55 + 0.45 * UnitHash(S ^ 0x45u));
            const double PX = LX + FMath::Cos(Ang) * Dist;
            const double PY = LY + FMath::Sin(Ang) * Dist;
            if (Guard.IsBlocked(FVector2D(PX, PY), 10.0, false)) continue;
            const EVdv2VisualMesh Pick = (I % 3 == 0) ? EVdv2VisualMesh::WeedCurbsideA
                : ((I % 3 == 1) ? EVdv2VisualMesh::WeedLeafyA : EVdv2VisualMesh::GrassClumpsA);
            const double Sc = 0.50 + 0.34 * UnitHash(S ^ 0xBBu);
            PlaceVisual(Pick, PX, PY, UnitHash(S ^ 0xDDu) * 360.0, Sc, -2.5, true, false);
        }
    };

    struct FWearDecalSpec
    {
        double LX, LY, LocalYawDeg;
        float HalfX, HalfY;
    };
    TArray<FWearDecalSpec> PendingDecals;
    auto AddWearDecal = [&](double LX, double LY, double LocalYawDeg, float HalfX, float HalfY)
    {
        if (!bWantVisual) return;
        PendingDecals.Add({ LX, LY, LocalYawDeg, HalfX, HalfY });
    };

    // =========================================================================
    // ZONE V2-A (P0): East Street Chapel-Wall Architectural Huggers & Shoulder Cover
    // Strictly north of East Street Wagon Corridor (Y >= 480) and south of Chapel Wall (Y <= 340)!
    // =========================================================================
    // Bay 1 (West-mid Chapel wall, X = 680..1060): Shallow firewood/tool lean-to + barrel + chopping block
    PlaceSolid(EVdv2SolidMesh::WallLeanToShed,    860.0, 346.0, 180.0, 1.00, 0.0, 4.0);
    PlaceSolid(EVdv2SolidMesh::FirewoodStack,     790.0, 392.0, 180.0, 0.88, 3.0, 22.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel,   948.0, 396.0,  18.0, 0.96, 3.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::ChoppingBlock,    1022.0, 412.0,  35.0, 0.92, 4.0, 22.0);
    AddWearDecal(860.0, 405.0, 0.0, 185.0f, 88.0f);
    AddGroundAccentCluster(860.0, 415.0, 140.0, 101u, 5, 3);

    // Bay 2 (Center Chapel wall, X = 1660..2340): Outward-facing street bench + side barrel + waxed-canvas tarp cover + supply crate
    // WaitingBench front is local -Y: Yaw=180 faces SOUTH (+Y) onto East Street with backrest cleanly ~8cm off Chapel stone wall!
    PlaceSolid(EVdv2SolidMesh::GunshopWaitingBench, 1740.0, 384.0, 180.0, 0.96, 2.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel,     1908.0, 388.0,  42.0, 0.96, 3.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::TarpCrateStackB,     2120.0, 412.0, 178.0, 0.84, 0.0, 42.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseCrateA,     2298.0, 396.0,  11.0, 0.92, 3.0, 26.0);
    AddWearDecal(2030.0, 408.0, 0.0, 240.0f, 88.0f);
    AddGroundAccentCluster(2050.0, 418.0, 165.0, 102u, 5, 3);

    // Bay 3 (East-mid Chapel wall, X = 2880..3480): Second wall lean-to + packed outdoor supply/tool crates + sandbag flank
    PlaceSolid(EVdv2SolidMesh::WallLeanToShed,       3065.0, 346.0, 180.0, 1.00, 0.0, 4.0);
    PlaceSolid(EVdv2SolidMesh::GunshopShippingCrate, 2995.0, 392.0,   2.0, 0.88, 3.0, 26.0);
    PlaceSolid(EVdv2SolidMesh::OutdoorSupplyStack,   3135.0, 404.0, 174.0, 1.00, 1.5, 26.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel,      3242.0, 402.0,  68.0, 0.95, 3.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::SandbagStack,         3368.0, 416.0, 174.0, 0.92, 5.0, 32.0);
    AddWearDecal(3120.0, 405.0, 0.0, 210.0f, 88.0f);
    AddGroundAccentCluster(3140.0, 415.0, 155.0, 103u, 5, 3);

    // Chapel South Wall climbing ivy accents (client-only visual softening of the 42m stone span)
    PlaceVisual(EVdv2VisualMesh::IvyV0,  480.0, 348.0,  90.0, 0.92,  70.0);
    PlaceVisual(EVdv2VisualMesh::IvyV1, 1310.0, 348.0,  90.0, 1.05,  88.0);
    PlaceVisual(EVdv2VisualMesh::IvyV2, 2530.0, 348.0,  90.0, 0.96,  75.0);
    PlaceVisual(EVdv2VisualMesh::IvyV1, 3690.0, 348.0,  90.0, 0.88,  65.0);

    // East Street South Shoulder: sheltered supply pocket behind south yard wall (X=1960..2320)
    PlaceSolid(EVdv2SolidMesh::TarpCrateStackB, 2140.0, 1310.0,   6.0, 0.88, 0.0, 42.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel, 2290.0, 1295.0,  55.0, 0.96, 3.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::SandbagPile,     1985.0, 1300.0, -12.0, 0.92, 5.0, 28.0);
    AddWearDecal(2135.0, 1305.0, 0.0, 175.0f, 110.0f);
    AddGroundAccentCluster(2140.0, 1305.0, 130.0, 104u, 4, 3);

    // =========================================================================
    // ZONE V2-B (P0): Real West Gate Garrison Checkpoint (X in [-6140..-5530])
    // Strictly inside widened high wall (X >= -6266) and outside 5.4m road (|Y| >= 270)!
    // =========================================================================
    // North Flank: Garrison Timber Sentry Shelter + crates/barrels + angled Cheval-de-Frise + sandbags
    PlaceSolid(EVdv2SolidMesh::TimberYardShed,   -5840.0, -560.0, 180.0, 1.00, 0.0, 75.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel,  -5890.0, -475.0,  12.0, 0.98, 3.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseCrateA,    -5770.0, -485.0,  14.0, 0.95, 3.0, 26.0);
    PlaceSolid(EVdv2SolidMesh::OutdoorSupplyStack, -5965.0, -515.0, 172.0, 1.00, 1.5, 26.0);
    PlaceSolid(EVdv2SolidMesh::ChevalDeFrise,    -6075.0, -355.0,  22.0, 0.95, 0.0, 45.0);
    PlaceSolid(EVdv2SolidMesh::SandbagStackTall, -5600.0, -372.0, -14.0, 0.95, 5.0, 34.0);
    PlaceSolid(EVdv2SolidMesh::SandbagPile,      -5530.0, -448.0,  24.0, 0.94, 5.0, 30.0);
    AddWearDecal(-5840.0, -490.0, 0.0, 255.0f, 175.0f);
    AddGroundAccentCluster(-5840.0, -470.0, 220.0, 201u, 6, 4);

    // South Flank: Signature waxed-canvas tarp supply stack + mirror Cheval-de-Frise + sandbags
    PlaceSolid(EVdv2SolidMesh::TarpCrateStackA,  -5875.0,  465.0,  -8.0, 0.98, 0.0, 58.0);
    PlaceSolid(EVdv2SolidMesh::ChevalDeFrise,    -6085.0,  360.0, -22.0, 0.95, 0.0, 45.0);
    PlaceSolid(EVdv2SolidMesh::SandbagStack,     -5665.0,  390.0,  14.0, 0.95, 5.0, 32.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel,  -5712.0,  495.0,  82.0, 0.96, 3.0, 24.0);
    AddWearDecal(-5865.0, 445.0, 0.0, 235.0f, 155.0f);
    AddGroundAccentCluster(-5870.0, 440.0, 210.0, 202u, 6, 4);

    // =========================================================================
    // ZONE V2-C (P1): Real East Gate Tight Flank Checkpoint (X in [+5930..+6165])
    // Strictly inside widened high wall (X <= 6266), clear of MechanicalWorkshop, Keep Tower & Stable CartLane!
    // =========================================================================
    // North Flank (Y in [+60..+235])
    PlaceSolid(EVdv2SolidMesh::TarpCrateStackB,  6055.0,  130.0, 176.0, 0.86, 0.0, 42.0);
    PlaceSolid(EVdv2SolidMesh::SandbagStack,     5940.0,  175.0, 162.0, 0.92, 5.0, 30.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel,  6155.0,  160.0,  28.0, 0.94, 3.0, 22.0);
    AddWearDecal(6055.0, 155.0, 0.0, 155.0f, 95.0f);
    AddGroundAccentCluster(6055.0, 160.0, 130.0, 301u, 4, 3);

    // South Flank (Y in [+775..+985])
    PlaceSolid(EVdv2SolidMesh::ChevalDeFrise,    6075.0,  860.0,  18.0, 0.88, 0.0, 42.0);
    PlaceSolid(EVdv2SolidMesh::SandbagPile,        6035.0,  965.0, -10.0, 0.92, 5.0, 28.0);
    PlaceSolid(EVdv2SolidMesh::OutdoorSupplyStack, 6148.0,  920.0, -96.0, 1.00, 1.5, 24.0);
    PlaceSolid(EVdv2SolidMesh::TradeWaypost,     6005.0,  798.0, 170.0, 1.00, 6.0, 18.0);
    AddWearDecal(6065.0, 880.0, 0.0, 155.0f, 115.0f);
    AddGroundAccentCluster(6065.0, 880.0, 135.0, 302u, 4, 3);

    // =========================================================================
    // ZONE V2-D1 (P1): Tailor Lane Oak Archway & Stepping-Stone Wayfinder
    // Strictly north of High-Energy Crystal R=5.5m keep-out (Y = -1890 -> +250cm clear!)
    // =========================================================================
    PlaceSolid(EVdv2SolidMesh::TailorLaneArch,  -480.0, -2140.0,  4.0, 1.00, 0.0, 22.0, /*StraddleHalfSpanCm=*/178.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseBarrel, -290.0, -2225.0, 34.0, 0.95, 3.0, 24.0);
    PlaceVisual(EVdv2VisualMesh::IvyV1,         -306.0, -2138.0, 180.0, 0.78, 35.0);
    AddGroundAccentCluster(-655.0, -2140.0, 85.0, 401u, 3, 2);
    AddGroundAccentCluster(-305.0, -2140.0, 85.0, 402u, 3, 2);

    // Subtle flat stepping stones along Tailor Lane leading straight to 08 Tailor Shop (-480, -3340)
    for (int32 S = 0; S < 9; ++S)
    {
        const double T = double(S) / 8.0;
        const double SY = FMath::Lerp(-2010.0, -3100.0, T);
        const double SX = FMath::Lerp(-515.0, -482.0, T) + ((S % 2 == 0) ? -14.0 : 14.0);
        const uint32 H = Hash2D(SX, SY, 410u + uint32(S));
        PlaceVisual(EVdv2VisualMesh::ChapelPathStone, SX, SY, UnitHash(H) * 360.0, 0.72 + 0.16 * UnitHash(H ^ 0x19u), 1.5, true, true);
    }

    // =========================================================================
    // ZONE V2-D2 (P1): Gunshop Lane Target Stand, Signpost & Outdoor Tool/Supply Cover Accent
    // Frames turnoff from West Road into 09 Gunshop (-5100, +920)
    // =========================================================================
    PlaceSolid(EVdv2SolidMesh::PracticeTarget,     -5380.0, 520.0, -72.0, 1.00, 4.0, 28.0);
    PlaceSolid(EVdv2SolidMesh::TradeWaypost,       -5265.0, 310.0,  35.0, 1.00, 6.0, 18.0);
    PlaceSolid(EVdv2SolidMesh::OutdoorSupplyStack, -5340.0, 378.0,  22.0, 1.00, 1.5, 26.0);
    PlaceSolid(EVdv2SolidMesh::GunshopPowderKegs,-5408.0, 430.0, -25.0, 0.92, 3.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::TarpCrateStackB,  -4845.0, 438.0, -94.0, 0.86, 0.0, 42.0);
    AddWearDecal(-5355.0, 445.0, 0.0, 130.0f, 135.0f);
    AddGroundAccentCluster(-5355.0, 455.0, 125.0, 451u, 4, 3);
    AddGroundAccentCluster(-4845.0, 438.0, 110.0, 452u, 3, 2);

    // =========================================================================
    // ZONE V2-E1 (P2): NW Cart-Repair & Firewood Work Shed
    // Real open flat clearing between NW garden wall (X <= -3002) and Herbalist west yard wall (X >= -2160)
    // =========================================================================
    PlaceSolid(EVdv2SolidMesh::TimberYardShed,     -2640.0, -2540.0, 180.0, 1.00, 0.0, 75.0);
    PlaceSolid(EVdv2SolidMesh::FirewoodStack,      -2750.0, -2575.0, 180.0, 0.95, 3.0, 28.0);
    PlaceSolid(EVdv2SolidMesh::TimberRack,         -2520.0, -2575.0, 180.0, 0.90, 4.0, 32.0);
    PlaceSolid(EVdv2SolidMesh::ChoppingBlock,      -2690.0, -2315.0,  20.0, 0.96, 4.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::ChoppingStumpA,     -2610.0, -2255.0, -35.0, 0.92, 4.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::MillBarrow,         -2450.0, -2310.0, 145.0, 0.96, 2.0, 34.0);
    PlaceSolid(EVdv2SolidMesh::WagonWheel,         -2835.0, -2420.0,  72.0, 0.96, 3.0, 22.0);
    PlaceSolid(EVdv2SolidMesh::SmithWheelCases,    -2415.0, -2445.0, -25.0, 0.92, 3.0, 30.0);
    PlaceSolid(EVdv2SolidMesh::CarpenterWashBarrel,-2865.0, -2615.0,  15.0, 0.96, 3.0, 26.0);
    PlaceSolid(EVdv2SolidMesh::LogBench,           -2540.0, -2165.0,  12.0, 0.96, 3.0, 28.0);
    AddWearDecal(-2635.0, -2425.0, 0.0, 290.0f, 235.0f);
    AddGroundAccentCluster(-2635.0, -2425.0, 265.0, 501u, 7, 5);

    // =========================================================================
    // ZONE V2-E2 (P2): SW Carpenter Timber & Supply Annex
    // Verified open yard pocket across SW lane behind 04 Carpenter (>= 10m west of Tavern Forecourt!)
    // =========================================================================
    PlaceSolid(EVdv2SolidMesh::CarpenterLogStack,  -3240.0, 2760.0, -12.0, 0.95, 4.0, 52.0);
    PlaceSolid(EVdv2SolidMesh::TimberRack,         -2920.0, 2620.0, 168.0, 0.95, 4.0, 36.0);
    PlaceSolid(EVdv2SolidMesh::TarpCrateStackA,    -3520.0, 2640.0,  14.0, 0.96, 0.0, 56.0);
    PlaceSolid(EVdv2SolidMesh::FirewoodStack,      -2720.0, 2540.0, 172.0, 0.96, 3.0, 28.0);
    PlaceSolid(EVdv2SolidMesh::MillBarrow,         -3110.0, 2525.0, -45.0, 0.96, 2.0, 34.0);
    PlaceSolid(EVdv2SolidMesh::CarpenterWashBarrel,-3410.0, 2520.0,  40.0, 0.96, 3.0, 26.0);
    PlaceSolid(EVdv2SolidMesh::ChoppingBlock,      -2840.0, 2490.0,  18.0, 0.95, 4.0, 24.0);
    AddWearDecal(-3140.0, 2630.0, 0.0, 420.0f, 210.0f);
    AddGroundAccentCluster(-3140.0, 2630.0, 320.0, 502u, 7, 5);

    // =========================================================================
    // ZONE V2-F (VillageAB Part B): Overhead Skyline Pennant Spans, Garrison Notice Boards & Shopfront Micro-Vignettes
    // Every solid prop passes FHardKeepoutGuard; overhead spans clear >= 340 cm above every wagon corridor!
    // =========================================================================
    // 1) 2 Hero 3A Normandy Garrison Notice & Bounty Boards (front = local -Y!)
    PlaceSolid(EVdv2SolidMesh::VillageNoticeBoard, -5465.0, -345.0, 158.0, 1.00, 2.0, 26.0);  // West Gate inner plaza
    PlaceSolid(EVdv2SolidMesh::VillageNoticeBoard,   485.0,  392.0, 172.0, 1.00, 2.0, 24.0);  // Chapel Square / East Street west entrance
    AddWearDecal(-5465.0, -345.0, 0.0, 115.0f, 95.0f);
    AddWearDecal(  485.0,  395.0, 0.0, 115.0f, 95.0f);

    // 2) Self-Supporting Twin-Mast Overhead Cross-Street Pennant Spans (7.6 m span, rope at Z=+442 cm -> lowest tip >= +342 cm!)
    //    100% grounded on twin limestone-plinth oak masts (zero dependency on repairable wall/building states!)
    PlaceSolid(EVdv2SolidMesh::OverheadBannerSpan, -4660.0,   0.0, 90.0, 1.00, 0.0, 18.0, /*StraddleHalfSpanCm=*/380.0); // West Road entry
    PlaceSolid(EVdv2SolidMesh::OverheadBannerSpan,  1495.0, 770.0, 90.0, 1.00, 0.0, 16.0, /*StraddleHalfSpanCm=*/380.0); // East Street west-mid
    PlaceSolid(EVdv2SolidMesh::OverheadBannerSpan,  2625.0, 775.0, 90.0, 1.00, 0.0, 16.0, /*StraddleHalfSpanCm=*/380.0); // East Street east-mid

    // 3) 4 Shopfront Identity Micro-Vignettes (+0 MB VRAM, 1.00x real-scale approved props!)
    // 01 Blacksmith roadfront forging & wheelwork corner (north of West Road, south of smelting yard)
    PlaceSolid(EVdv2SolidMesh::SmithTongStand,        -3740.0, -375.0, 176.0, 1.00, 2.0, 22.0);
    PlaceSolid(EVdv2SolidMesh::SmithWheelCases,       -3610.0, -385.0, -14.0, 1.00, 2.0, 28.0);
    PlaceSolid(EVdv2SolidMesh::FirewoodStack,         -3470.0, -385.0,  90.0, 0.96, 3.0, 22.0);
    AddWearDecal(-3620.0, -382.0, 0.0, 220.0f, 80.0f);
    AddGroundAccentCluster(-3620.0, -380.0, 145.0, 601u, 4, 3);

    // 02 Tavern west yard cask & bench corner (strictly west of 3-wagon forecourt X <= -1550!)
    PlaceSolid(EVdv2SolidMesh::TavernAleCask,         -1920.0, 2320.0,  22.0, 1.00, 2.0, 28.0);
    PlaceSolid(EVdv2SolidMesh::TavernTapCask,         -2035.0, 2245.0, -35.0, 1.00, 2.0, 32.0);
    PlaceSolid(EVdv2SolidMesh::LogBench,              -1880.0, 2460.0,  86.0, 0.98, 2.0, 26.0);
    AddWearDecal(-1955.0, 2340.0, 0.0, 185.0f, 155.0f);
    AddGroundAccentCluster(-1955.0, 2340.0, 150.0, 602u, 4, 3);

    // 03 Herbalist east yard botanical drying & grain staging corner (beside Tailor Lane, strictly north of Crystal keep-out!)
    PlaceSolid(EVdv2SolidMesh::MillTiedSack,          -1005.0, -2250.0,  18.0, 1.00, 2.0, 20.0);
    PlaceSolid(EVdv2SolidMesh::WarehouseCrateA,        -970.0, -2155.0, -12.0, 1.00, 2.0, 24.0);
    PlaceSolid(EVdv2SolidMesh::MillMeasure,            -935.0, -2235.0,  34.0, 1.00, 1.0, 16.0);
    AddWearDecal(-1000.0, -2190.0, 0.0, 120.0f, 125.0f);
    AddGroundAccentCluster(-1000.0, -2190.0, 105.0, 603u, 3, 3);

    // 04 Carpenter roadfront woodworking & axe-chopping yard (south of stone curb wall, north of Carpenter workshop!)
    PlaceSolid(EVdv2SolidMesh::CarpenterStackedCases, -3540.0,  485.0,  -8.0, 1.00, 2.0, 28.0);
    PlaceSolid(EVdv2SolidMesh::ChoppingBlock,         -3390.0,  495.0,  28.0, 1.00, 4.0, 26.0);
    PlaceSolid(EVdv2SolidMesh::CarpenterWashBarrel,   -3275.0,  480.0, -20.0, 1.00, 2.0, 24.0);
    AddWearDecal(-3405.0, 488.0, 0.0, 215.0f, 95.0f);
    AddGroundAccentCluster(-3405.0, 490.0, 155.0, 604u, 4, 3);

    // 4) Narrative Life-Trace Decals (Wagon Ruts, Scattered Hay Litter, Vertical Wall Rain-Drip Stains — client-only!)
    struct FNarrativeDecalSpec
    {
        double LX, LY, ZOffsetCm, LocalYawDeg;
        float Depth, HalfY, HalfZ;
        uint8 Kind; // 0 = WagonRuts, 1 = HayLitter, 2 = WallStain (vertical!)
    };
    TArray<FNarrativeDecalSpec> NarrativeDecals;
    if (bWantVisual)
    {
        // Wagon Wheel Mud Tracks following West Road, Tavern Forecourt curve, East Street 38 m boulevard & East Gate!
        const double RutSpecs[][4] = {
            { -5700.0,    0.0,   0.0, 410.0 },
            { -4700.0,    0.0,   0.0, 420.0 },
            { -3500.0,  -35.0,  -6.0, 420.0 },
            { -2300.0,  -45.0,   6.0, 410.0 },
            { -1285.0, 1340.0,  86.0, 390.0 }, // Tavern wagon forecourt approach
            {   950.0,  775.0,   3.0, 430.0 }, // East Street west
            {  1980.0,  800.0,   0.0, 430.0 }, // East Street mid
            {  3120.0,  805.0,   1.0, 430.0 }, // East Street east
            {  5300.0,  500.0,   0.0, 410.0 }, // East Gate entry
        };
        for (const auto& R : RutSpecs)
        {
            // Pitch=-90 aligns Decal local Z (HalfZ) along Yaw road direction and local Y (HalfY) across road width!
            NarrativeDecals.Add({ R[0], R[1], -12.0, R[2], 42.0f, 155.0f, float(R[3]), 0 });
        }

        // Scattered Golden Hay/Straw Litter under Tavern 3 feed troughs (flat decal, zero blocking!) + Windmill + Stable!
        const double HaySpecs[][4] = {
            { -1740.0, 2175.0,  18.0, 135.0 },
            { -1580.0, 2185.0, -24.0, 140.0 },
            { -1420.0, 2195.0,  42.0, 135.0 },
            {  1610.0, 2560.0,  15.0, 155.0 },
            {  1765.0, 2450.0, -35.0, 145.0 },
            {  4520.0, 1750.0,  12.0, 155.0 },
        };
        for (const auto& H : HaySpecs)
        {
            NarrativeDecals.Add({ H[0], H[1], -10.0, H[2], 38.0f, float(H[3]), float(H[3] * 0.92), 1 });
        }

        // Vertical Wall Rain-Drip & Moss Runoff Stains projected onto Chapel South Wall, Gate Flanks & Shop Stone Corners!
        const double WallSpecs[][5] = {
            {   560.0,  338.0, 118.0, -90.0, 145.0 }, // Chapel south wall bay 0
            {  1180.0,  338.0, 122.0, -90.0, 155.0 }, // Chapel south wall bay 1
            {  1850.0,  338.0, 118.0, -90.0, 150.0 }, // Chapel south wall bay 2
            {  2480.0,  338.0, 122.0, -90.0, 155.0 }, // Chapel south wall bay 2-3
            {  3260.0,  338.0, 118.0, -90.0, 150.0 }, // Chapel south wall bay 3
            {  3840.0,  338.0, 120.0, -90.0, 145.0 }, // Chapel south wall east
            { -6190.0, -325.0, 195.0, -90.0, 165.0 }, // West Gate north stone flank
            { -6190.0,  325.0, 195.0,  90.0, 165.0 }, // West Gate south stone flank
            { -5120.0,  795.0, 155.0,  90.0, 155.0 }, // Gunshop front stone wall
            { -3200.0, -460.0, 155.0, -90.0, 155.0 }, // Blacksmith south stone wall
        };
        for (const auto& W : WallSpecs)
        {
            NarrativeDecals.Add({ W[0], W[1], W[2], W[3], 58.0f, float(W[4]), 122.0f, 2 });
        }
    }

    // =========================================================================
    // 3 COMPLIANT DUSK/NIGHT HANGING LANTERNS (Visual-only, client-side, 0 shadows!)
    //   #1 West Gate Sentry Shed hook:  (-5675, -436, +234 cm)
    //   #2 East Gate Waypost bracket:   ( 6005,  798, +246 cm)
    //   #3 Tailor Lane Arch iron hook:  ( -368, -2132, +268 cm)
    // =========================================================================
    struct FLanternAnchor
    {
        double LX, LY, HeightAboveGroundCm;
        float IgniteHour, ExtinguishHour;
    };
    const FLanternAnchor LanternAnchors[3] = {
        { -5675.0,  -436.0, 218.0, 16.85f, 5.95f }, // West Gate Sentry Shed hook
        {  6005.0,   798.0, 228.0, 16.98f, 5.82f }, // East Gate Waypost bracket
        {  -368.0, -2132.0, 248.0, 17.10f, 5.72f }, // Tailor Lane Oak Arch hook
    };
    if (bWantVisual)
    {
        for (int32 I = 0; I < 3; ++I)
        {
            const auto& A = LanternAnchors[I];
            // Hanging wrought-iron lantern fixture mesh (NoCollision, RT/DF excluded)
            PlaceVisual(EVdv2VisualMesh::HangingIronLamp, A.LX, A.LY, double(I) * 45.0, 1.0, A.HeightAboveGroundCm, false, true);
        }
    }

    // =========================================================================
    // MATERIALIZE SOLID TACTICAL COVER ISMs (BOTH Server and Client!)
    // =========================================================================
    int32 TotalSolid = 0;
    AActor* Owner = GetOwner();
    if (bBuildSolid)
    {
        const bool bNavAuth = IsValid(Owner) && Owner->HasAuthority();
        for (int32 KindIdx = 0; KindIdx < int32(EVdv2SolidMesh::Count); ++KindIdx)
        {
            const TArray<FTransform>& Xfs = SolidBuckets[KindIdx];
            if (Xfs.IsEmpty()) continue;

            UStaticMesh* Mesh = Cast<UStaticMesh>(SolidMeshPath(EVdv2SolidMesh(KindIdx)).TryLoad());
            if (!Mesh)
            {
                UE_LOG(LogTemp, Warning, TEXT("VILLAGE_DIVISION_V2 missing solid mesh: %s"), *SolidMeshPath(EVdv2SolidMesh(KindIdx)).ToString());
                continue;
            }

            const FName CompName(*FString::Printf(TEXT("VDV2_SolidISM_%d"), KindIdx));
            auto* ISM = NewObject<UInstancedStaticMeshComponent>(Owner, CompName, RF_Transient);
            Owner->AddInstanceComponent(ISM);
            ISM->SetupAttachment(this);
            ISM->SetMobility(EComponentMobility::Static);
            ISM->SetStaticMesh(Mesh);
            ISM->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
            ISM->SetGenerateOverlapEvents(false);
            ISM->SetCanEverAffectNavigation(bNavAuth);
            ISM->SetVisibility(!bDedicated);
            ISM->SetCastShadow(!bDedicated);
            // Reuse HillsTavernSite / VillagePerfOpt guardrails: Rigid VSM static cache, zero RT BLAS & MeshSDF bloat,
            // and tight distance culling so village props never compete with Tavern indoor VSM/RT/Lumen budgets!
            const bool bMajorArch = (KindIdx == int32(EVdv2SolidMesh::WallLeanToShed))
                || (KindIdx == int32(EVdv2SolidMesh::TailorLaneArch))
                || (KindIdx == int32(EVdv2SolidMesh::TimberYardShed))
                || (KindIdx == int32(EVdv2SolidMesh::OverheadBannerSpan))
                || (KindIdx == int32(EVdv2SolidMesh::VillageNoticeBoard));
            ISM->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
            ISM->bAffectDistanceFieldLighting = false;
            ISM->SetVisibleInRayTracing(false);
            ISM->SetReceivesDecals(bMajorArch);
            ISM->SetCullDistances(bMajorArch ? 10000 : 4800, bMajorArch ? 11500 : 5800);
            ISM->PreAllocateInstancesMemory(Xfs.Num());
            for (const FTransform& T : Xfs)
            {
                ISM->AddInstance(T, true);
            }
            ISM->RegisterComponent();
            SolidCoverGroups.Add(ISM);
            TotalSolid += Xfs.Num();
        }
        bHasBuiltSolid = true;
    }

    // =========================================================================
    // MATERIALIZE CLIENT-ONLY VISUAL ACCENTS, DECALS & 3 COMPLIANT LANTERNS
    // =========================================================================
    int32 TotalVisual = 0;
    if (bWantVisual)
    {
        for (int32 KindIdx = 0; KindIdx < int32(EVdv2VisualMesh::Count); ++KindIdx)
        {
            const TArray<FTransform>& Xfs = VisualBuckets[KindIdx];
            if (Xfs.IsEmpty()) continue;

            UStaticMesh* Mesh = Cast<UStaticMesh>(VisualMeshPath(EVdv2VisualMesh(KindIdx)).TryLoad());
            if (!Mesh) continue;

            const FName CompName(*FString::Printf(TEXT("VDV2_VisualISM_%d"), KindIdx));
            auto* ISM = NewObject<UInstancedStaticMeshComponent>(Owner, CompName, RF_Transient);
            Owner->AddInstanceComponent(ISM);
            ISM->SetupAttachment(this);
            ISM->SetMobility(EComponentMobility::Static);
            ISM->SetStaticMesh(Mesh);
            ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            ISM->SetGenerateOverlapEvents(false);
            ISM->SetCanEverAffectNavigation(false);
            ISM->bAffectDistanceFieldLighting = false;
            ISM->SetVisibleInRayTracing(false);
            ISM->bReceivesDecals = false;
            const bool bIsSteppingStone = (KindIdx == int32(EVdv2VisualMesh::ChapelPathStone));
            ISM->SetCastShadow(KindIdx == int32(EVdv2VisualMesh::HangingIronLamp));
            ISM->SetCullDistances(0, bIsSteppingStone ? 8500 : 6200);
            ISM->PreAllocateInstancesMemory(Xfs.Num());
            for (const FTransform& T : Xfs)
            {
                ISM->AddInstance(T, true);
            }
            ISM->RegisterComponent();
            VisualGroups.Add(ISM);
            TotalVisual += Xfs.Num();
        }

        // Ground wear decals (M_DefenseGroundWear — feathered via DecalColor = (InnerHalfX/1024, InnerHalfY/1024, Margin/256, 0.45))
        if (UMaterialInterface* WearMat = Cast<UMaterialInterface>(GroundWearMatPath.TryLoad()))
        {
            constexpr float FeatherMarginCm = 75.0f;
            for (int32 I = 0; I < PendingDecals.Num(); ++I)
            {
                const auto& Spec = PendingDecals[I];
                const FVector2D WXY = LocalToWorldXY(Spec.LX, Spec.LY);
                const double WZ = SampleGroundZ(WXY.X, WXY.Y);
                const FName DName(*FString::Printf(TEXT("VDV2_WearDecal_%d"), I));
                auto* Decal = NewObject<UDecalComponent>(Owner, DName, RF_Transient);
                Owner->AddInstanceComponent(Decal);
                Decal->SetupAttachment(this);
                Decal->SetMobility(EComponentMobility::Static);
                Decal->SetDecalMaterial(WearMat);
                Decal->DecalSize = FVector(46.0f, Spec.HalfX + FeatherMarginCm, Spec.HalfY + FeatherMarginCm);
                Decal->SetDecalColor(FLinearColor(
                    FMath::Clamp(Spec.HalfX / 1024.0f, 0.04f, 0.95f),
                    FMath::Clamp(Spec.HalfY / 1024.0f, 0.04f, 0.95f),
                    FeatherMarginCm / 256.0f,
                    0.45f));
                Decal->SetWorldLocationAndRotation(
                    FVector(WXY.X, WXY.Y, WZ - 14.0),
                    FRotator(-90.0, SiteYawDeg + Spec.LocalYawDeg, 0.0));
                Decal->FadeScreenSize = 0.0008f;
                Decal->SetSortOrder(-1);
                Decal->RegisterComponent();
                GroundDecals.Add(Decal);
            }
        }

        // Narrative life-trace decals (Wagon Ruts, Hay Litter, Vertical Wall Rain-Drip Stains)
        UMaterialInterface* NarrMats[3] = {
            Cast<UMaterialInterface>(WagonRutsDecalPath.TryLoad()),
            Cast<UMaterialInterface>(HayLitterDecalPath.TryLoad()),
            Cast<UMaterialInterface>(WallStainDecalPath.TryLoad()),
        };
        for (int32 I = 0; I < NarrativeDecals.Num(); ++I)
        {
            const auto& Spec = NarrativeDecals[I];
            UMaterialInterface* DMat = (Spec.Kind < 3) ? NarrMats[Spec.Kind] : nullptr;
            if (!DMat) continue;

            const FVector2D WXY = LocalToWorldXY(Spec.LX, Spec.LY);
            const double WZ = SampleGroundZ(WXY.X, WXY.Y) + Spec.ZOffsetCm;
            const FName DName(*FString::Printf(TEXT("VDV2_NarrDecal_%d"), I));
            auto* Decal = NewObject<UDecalComponent>(Owner, DName, RF_Transient);
            Owner->AddInstanceComponent(Decal);
            Decal->SetupAttachment(this);
            Decal->SetMobility(EComponentMobility::Static);
            Decal->SetDecalMaterial(DMat);
            Decal->DecalSize = FVector(Spec.Depth, Spec.HalfY, Spec.HalfZ);
            if (Spec.Kind == 2)
            {
                // Vertical wall projection (+X into wall, +Y horizontal width, +Z vertical drip top->bottom!)
                Decal->SetWorldLocationAndRotation(
                    FVector(WXY.X, WXY.Y, WZ),
                    FRotator(0.0, SiteYawDeg + Spec.LocalYawDeg, 0.0));
                Decal->SetSortOrder(1);
            }
            else
            {
                // Ground projection (-Z downward)
                Decal->SetWorldLocationAndRotation(
                    FVector(WXY.X, WXY.Y, WZ),
                    FRotator(-90.0, SiteYawDeg + Spec.LocalYawDeg, 0.0));
                Decal->SetSortOrder(Spec.Kind == 1 ? 1 : 0);
            }
            Decal->FadeScreenSize = 0.0012f;
            Decal->RegisterComponent();
            GroundDecals.Add(Decal);
        }

        // 3 Compliant Dusk/Night Hanging Lanterns (Unitless, I=2.65, k=8.0, R=1750, InvExp=0.76, NoShadow, IES_LanternCage)
        UTextureLightProfile* IES = Cast<UTextureLightProfile>(LanternIESPath.TryLoad());
        UStaticMesh* ConeMesh = Cast<UStaticMesh>(LightConeMeshPath.TryLoad());
        UMaterialInterface* ConeMat = Cast<UMaterialInterface>(LightConeMatPath.TryLoad());
        if (ConeMesh && ConeMat)
        {
            VolumetricConeMID = UMaterialInstanceDynamic::Create(ConeMat, Owner);
            VolumetricConeMID->SetScalarParameterValue(TEXT("ConeFogFactor"), 0.0f);

            VolumetricConeISM = NewObject<UHierarchicalInstancedStaticMeshComponent>(Owner, TEXT("VDV2_LanternConeISM"), RF_Transient);
            Owner->AddInstanceComponent(VolumetricConeISM);
            VolumetricConeISM->SetupAttachment(this);
            VolumetricConeISM->SetMobility(EComponentMobility::Movable);
            VolumetricConeISM->SetStaticMesh(ConeMesh);
            VolumetricConeISM->SetMaterial(0, VolumetricConeMID);
            VolumetricConeISM->SetNumCustomDataFloats(3);
            VolumetricConeISM->SetCastShadow(false);
            VolumetricConeISM->bAffectDynamicIndirectLighting = false;
            VolumetricConeISM->bAffectDistanceFieldLighting = false;
            VolumetricConeISM->SetVisibleInRayTracing(false);
            VolumetricConeISM->bReceivesDecals = false;
            VolumetricConeISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            VolumetricConeISM->SetCullDistances(0, 6800);
            VolumetricConeISM->SetVisibility(false);
        }

        for (int32 I = 0; I < 3; ++I)
        {
            const auto& A = LanternAnchors[I];
            const FVector2D WXY = LocalToWorldXY(A.LX, A.LY);
            const double WZ = SampleGroundZ(WXY.X, WXY.Y) + A.HeightAboveGroundCm - 24.0;
            const FVector LightLoc(WXY.X, WXY.Y, WZ);

            const FName LName(*FString::Printf(TEXT("VDV2_LanternLight_%d"), I));
            auto* Bulb = NewObject<UPointLightComponent>(Owner, LName, RF_Transient);
            Owner->AddInstanceComponent(Bulb);
            Bulb->SetupAttachment(this);
            Bulb->SetMobility(EComponentMobility::Movable);
            Bulb->SetWorldLocationAndRotation(LightLoc, FRotator(-90.0, SiteYawDeg, 0.0));
            Bulb->SetUseInverseSquaredFalloff(false);
            Bulb->SetIntensityUnits(ELightUnits::Unitless);
            Bulb->SetLightFalloffExponent(8.0f);
            Bulb->SetAttenuationRadius(1750.0f);
            Bulb->SetSourceRadius(28.0f);
            Bulb->SetSoftSourceRadius(56.0f);
            Bulb->SetInverseExposureBlend(0.76f);
            Bulb->SetUseTemperature(true);
            Bulb->SetTemperature(3250.0f);
            Bulb->SetSpecularScale(0.14f);
            Bulb->SetCastShadows(false);
            Bulb->SetCastVolumetricShadow(false);
            Bulb->SetVolumetricScatteringIntensity(0.0f);
            Bulb->bAffectGlobalIllumination = false;
            Bulb->bAffectReflection = false;
            Bulb->bAffectTranslucentLighting = false;
            Bulb->SetIndirectLightingIntensity(0.0f);
            Bulb->SetMaxDrawDistance(6800.0f);
            Bulb->SetMaxDistanceFadeRange(1400.0f);
            if (IES)
            {
                Bulb->SetIESTexture(IES);
                Bulb->bUseIESBrightness = false;
            }
            Bulb->SetIntensity(0.0f);
            Bulb->SetVisibility(false);
            Bulb->RegisterComponent();
            LanternLights.Add(Bulb);

            FCheckpointLantern State;
            State.Light = Bulb;
            State.BaseIntensity = 2.65f;
            State.IgniteHour = A.IgniteHour;
            State.ExtinguishHour = A.ExtinguishHour;
            LanternStates.Add(State);

            if (VolumetricConeISM)
            {
                const FTransform ConeT(FQuat::Identity, LightLoc + FVector(0.0, 0.0, 6.0), FVector(0.95f, 0.95f, 1.75f));
                const int32 Idx = VolumetricConeISM->AddInstance(ConeT, true);
                const float ConeData[3] = { 0.068f, 0.56f, 2.40f };
                VolumetricConeISM->SetCustomData(Idx, MakeArrayView(ConeData, 3), I == 2);
            }
        }

        if (VolumetricConeISM)
        {
            VolumetricConeISM->RegisterComponent();
            VolumetricConeISM->BuildTreeIfOutdated(true, false);
        }

        bHasBuiltVisual = true;
        UpdateLanternLighting(true);
        SetComponentTickEnabled(true);
    }

    UE_LOG(LogTemp, Display,
        TEXT("VILLAGE_DIVISION_V2 built solid=%d visual=%d decals=%d lanterns=%d guard_rejected=%d dedicated=%d"),
        TotalSolid, TotalVisual, GroundDecals.Num(), LanternLights.Num(), GuardRejected, bDedicated ? 1 : 0);
}

void ATemperateHillsWorld::RefreshVillageDivisionDressing()
{
    if (!VillageSite.bPlaced) return;
    if (IsVillageBindingInProgress()) return;

    if (!VillageDivisionDressing)
    {
        VillageDivisionDressing = NewObject<UVillageDivisionDressing>(this, TEXT("VillageDivisionDressing"));
        AddInstanceComponent(VillageDivisionDressing);
        VillageDivisionDressing->SetupAttachment(RootComponent);
        VillageDivisionDressing->RegisterComponent();
    }
    VillageDivisionDressing->InitializeForWorld(*this);
}
