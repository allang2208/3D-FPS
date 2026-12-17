#include "VillageWallRootDressing.h"
#include "VillageDistantGlow.h"
#include "TemperateHillsWorld.h"
#include "TemperateHillsSurface.h"
#include "TemperateVillageLayout.inl"
#include "HillsWindmill.h"
#include "VillageMasonry.h"
#include "VillageDefenseSection.h"
#include "VillageDefenseStairs.h"
#include "HighVillageDefense.h"
#include "../Building/BuildingDaylight.h"
#include "Components/BoxComponent.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"

namespace
{
static TAutoConsoleVariable<int32> CVarVillageWallRoots(
    TEXT("fps.Hills.VillageWallRoots"),
    1,
    TEXT("Enable Chapel-matched village building wall-root plinths and dressing (0/1)."));

const FSoftObjectPath PlinthBayPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageWallRoots/SM_VillagePlinthBay.SM_VillagePlinthBay"));
const FSoftObjectPath PlinthCornerPath(TEXT("/Game/WorldGeneration/TemperateHills/VillageWallRoots/SM_VillagePlinthCorner.SM_VillagePlinthCorner"));
const FSoftObjectPath GroundWearMatPath = VillageMasonry::CastleMesh(TEXT("M_DefenseGroundWear"));

enum class ERootDetail : uint8
{
    Chips,
    PathStone,
    GravelSmall,
    Fieldstone,
    CurbMossyLarge,
    GrassLow,
    GrassTuft,
    GrassRough,
    Herb,
    Count
};

const FSoftObjectPath& DetailMeshPath(ERootDetail Kind)
{
    // Hills-calibrated, MPC_FPS_Weather rain-reactive VergeR58 grounding triad assets (zero-WPO matte weeds + half-buried gravel/mossy curbs)
    static const FSoftObjectPath Paths[int32(ERootDetail::Count)] = {
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_jagged_pack/Meshes/SM_RoadGravelCluster_05.SM_RoadGravelCluster_05")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_pebbles_pack_e/Meshes/SM_RoadGravelCluster_01.SM_RoadGravelCluster_01")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/gravel_small_stones/Meshes/SM_RoadGravelCluster_03.SM_RoadGravelCluster_03")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_small/Meshes/SM_RoadCurb_MossyNordicB.SM_RoadCurb_MossyNordicB")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Gravel/curb_mossy_nordic_01/Meshes/SM_RoadCurb_MossyNordicA.SM_RoadCurb_MossyNordicA")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_curbside_a/uldlfcwja_tier_2/StaticMeshes/SM_uldlfcwja_VarA.SM_uldlfcwja_VarA")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_leafy_a/rbcuh_tier_2/StaticMeshes/SM_rbcuh_VarA.SM_rbcuh_VarA")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/grass_clumps_a/qmBr2_tier_2/StaticMeshes/SM_qmBr2_VarA.SM_qmBr2_VarA")),
        FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Weeds/weed_wood_sorrel/wcwmchzja_tier_2/StaticMeshes/SM_wcwmchzja_VarA.SM_wcwmchzja_VarA")),
    };
    return Paths[int32(Kind)];
}

bool IsFoliageDetail(ERootDetail Kind)
{
    return Kind >= ERootDetail::GrassLow;
}

struct FWallGap
{
    double Lo = 0.;
    double Hi = 0.;
};

struct FWallRun
{
    FVector2D A; // Local building XY start
    FVector2D B; // Local building XY end
    FVector2D Outward; // Unit outward normal in local XY
    TArray<FWallGap> Gaps; // Intervals along [0..Length] where plinth & dressing are suppressed (doorways/arcades)
    bool bDressWall = true; // Whether to place Chapel chips/pebbles/sheltered tufts along this wall
    double Shelter = 0.7; // 0..1 sheltered grass/herb weight (lower on busy street fronts)
};

struct FCornerSpec
{
    FVector2D Pos; // Local XY corner vertex
    double YawDeg = 0.; // Orientation so mesh (-X, -Y) outward faces match the two adjacent walls
    bool bDressPocket = true;
    double Shelter = 0.85;
};

struct FBuildingRootPlan
{
    const TCHAR* Name = TEXT("Building");
    FTransform Frame; // World transform of building frame (Z at ground/floor datum; plinth uses live terrain Z!)
    FVector2D WearCenterLocal = FVector2D::ZeroVector;
    float WearHalfX = 400.f;
    float WearHalfY = 400.f;
    float WearMargin = 92.f;
    float WearYawOffsetDeg = 0.f; // Aligns M_DefenseGroundWear +Y door opening to real doorway
    bool bAddWearDecal = true;
    bool bCircular = false;
    double CircleRadius = 0.;
    double CircleDoorAngleDeg = 90.;
    double CircleDoorHalfArcDeg = 18.;
    bool bHasInteriorKeepout = false;
    FVector2D InteriorMin = FVector2D::ZeroVector; // Walkable interior room box in Frame local XY
    FVector2D InteriorMax = FVector2D::ZeroVector;
    TArray<FWallRun> Walls;
    TArray<FCornerSpec> Corners;
    int32 SeedSalt = 1;
};

struct FInteriorKeepout2D
{
    FTransform InvFrame2D; // World XY (Z=0) -> keepout local XY centered at (0,0)
    FVector2D HalfExtent = FVector2D::ZeroVector;
    FString Label;

    bool Contains(const FVector2D& WorldXY, double PadCm = 0.) const
    {
        const FVector Local = InvFrame2D.TransformPosition(FVector(WorldXY.X, WorldXY.Y, 0.));
        return FMath::Abs(Local.X) < (HalfExtent.X + PadCm) && FMath::Abs(Local.Y) < (HalfExtent.Y + PadCm);
    }
};

bool ClearsVillageRoads(const FTemperateVillageSite& Site, const FVector2D& WorldPt, double Margin)
{
    const FVector2D Local = Site.Local(WorldPt.X, WorldPt.Y);
    for (const auto& Road : TemperateVillageLayout::Roads)
    {
        const FVector2D A(Road.X, Road.Y), D(Road.DX, Road.DY);
        const double LenSq = D.SizeSquared();
        if (LenSq < 1.) continue;
        const double T = FMath::Clamp(FVector2D::DotProduct(Local - A, D) / LenSq, 0., 1.);
        const double ClearDist = Road.HalfWidth + Margin;
        if (FVector2D::DistSquared(Local, A + D * T) < ClearDist * ClearDist)
            return false;
    }
    return true;
}

// Helper: construct a 4-wall axis-aligned rectangular plan in local coordinates [X0..X1] x [Y0..Y1]
// Front wall is Y = Y0 (outward = (0, -1)), Back wall is Y = Y1 (outward = (0, +1)),
// West wall is X = X0 (outward = (-1, 0)), East wall is X = X1 (outward = (+1, 0)).
void AddBoxWallsAndCorners(
    FBuildingRootPlan& Plan,
    double X0, double X1, double Y0, double Y1,
    const TArray<FWallGap>& FrontGaps,
    const TArray<FWallGap>& BackGaps,
    const TArray<FWallGap>& WestGaps,
    const TArray<FWallGap>& EastGaps,
    bool bFrontSolid = true, bool bBackSolid = true, bool bWestSolid = true, bool bEastSolid = true,
    double FrontShelter = 0.25, double BackShelter = 0.88, double SideShelter = 0.72,
    double CornerInset = 18.0)
{
    const auto ClipGap = [](const TArray<FWallGap>& In, double StartCoord, double MaxLen, bool bReverse)
    {
        TArray<FWallGap> Out;
        for (const FWallGap& G : In)
        {
            const double A = bReverse ? FMath::Clamp(StartCoord - G.Hi, 0., MaxLen)
                                      : FMath::Clamp(G.Lo - StartCoord, 0., MaxLen);
            const double B = bReverse ? FMath::Clamp(StartCoord - G.Lo, 0., MaxLen)
                                      : FMath::Clamp(G.Hi - StartCoord, 0., MaxLen);
            if (B > A + 1.) Out.Add({A, B});
        }
        return Out;
    };

    // Corners (mesh outward faces are -X and -Y at yaw=0):
    //   (X0, Y0) outward (-X, -Y) => yaw =   0
    //   (X1, Y0) outward (+X, -Y) => yaw =  90 (-X -> -Y, -Y -> +X)
    //   (X1, Y1) outward (+X, +Y) => yaw = 180
    //   (X0, Y1) outward (-X, +Y) => yaw = -90 (-X -> +Y, -Y -> -X)
    const bool cSW = bFrontSolid && bWestSolid;
    const bool cSE = bFrontSolid && bEastSolid;
    const bool cNE = bBackSolid && bEastSolid;
    const bool cNW = bBackSolid && bWestSolid;
    if (cSW) Plan.Corners.Add({{X0, Y0},   0., true, FMath::Max(FrontShelter, SideShelter)});
    if (cSE) Plan.Corners.Add({{X1, Y0},  90., true, FMath::Max(FrontShelter, SideShelter)});
    if (cNE) Plan.Corners.Add({{X1, Y1}, 180., true, FMath::Max(BackShelter, SideShelter)});
    if (cNW) Plan.Corners.Add({{X0, Y1}, -90., true, FMath::Max(BackShelter, SideShelter)});

    if (bFrontSolid)
    {
        const double A = X0 + (cSW ? CornerInset : 0.);
        const double B = X1 - (cSE ? CornerInset : 0.);
        if (B > A + 10.)
        {
            Plan.Walls.Add({{A, Y0}, {B, Y0}, {0., -1.}, ClipGap(FrontGaps, A, B - A, false), true, FrontShelter});
        }
    }
    if (bBackSolid)
    {
        const double A = X1 - (cNE ? CornerInset : 0.);
        const double B = X0 + (cNW ? CornerInset : 0.);
        if (A > B + 10.)
        {
            Plan.Walls.Add({{A, Y1}, {B, Y1}, {0., 1.}, ClipGap(BackGaps, A, A - B, true), true, BackShelter});
        }
    }
    if (bWestSolid)
    {
        const double A = Y1 - (cNW ? CornerInset : 0.);
        const double B = Y0 + (cSW ? CornerInset : 0.);
        if (A > B + 10.)
        {
            Plan.Walls.Add({{X0, A}, {X0, B}, {-1., 0.}, ClipGap(WestGaps, A, A - B, true), true, SideShelter});
        }
    }
    if (bEastSolid)
    {
        const double A = Y0 + (cSE ? CornerInset : 0.);
        const double B = Y1 - (cNE ? CornerInset : 0.);
        if (B > A + 10.)
        {
            Plan.Walls.Add({{X1, A}, {X1, B}, {1., 0.}, ClipGap(EastGaps, A, B - A, false), true, SideShelter});
        }
    }
}
}

UVillageWallRootDressing::UVillageWallRootDressing()
{
    PrimaryComponentTick.bCanEverTick = false;
    SetMobility(EComponentMobility::Static);
}

void UVillageWallRootDressing::AddAssetPaths(TArray<FSoftObjectPath>& Paths)
{
    if (IsRunningDedicatedServer()) return;
    Paths.AddUnique(PlinthBayPath);
    Paths.AddUnique(PlinthCornerPath);
    Paths.AddUnique(GroundWearMatPath);
    for (int32 I = 0; I < int32(ERootDetail::Count); ++I)
    {
        Paths.AddUnique(DetailMeshPath(ERootDetail(I)));
    }
}

void UVillageWallRootDressing::InitializeForWorld(ATemperateHillsWorld& InWorld)
{
    HillsWorld = &InWorld;
    Refresh();
}

void UVillageWallRootDressing::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ClearAll();
    Super::EndPlay(EndPlayReason);
}

void UVillageWallRootDressing::ClearAll()
{
    AActor* Owner = GetOwner();
    for (UInstancedStaticMeshComponent* Comp : InstancedGroups)
    {
        if (!IsValid(Comp)) continue;
        if (IsValid(Owner)) Owner->RemoveInstanceComponent(Comp);
        Comp->DestroyComponent();
    }
    InstancedGroups.Reset();
    for (UDecalComponent* Decal : WearDecals)
    {
        if (!IsValid(Decal)) continue;
        if (IsValid(Owner)) Owner->RemoveInstanceComponent(Decal);
        Decal->DestroyComponent();
    }
    WearDecals.Reset();
    bHasBuilt = false;
}

void UVillageWallRootDressing::Refresh()
{
    ATemperateHillsWorld* Hills = HillsWorld.Get();
    if (!IsValid(Hills) || Hills->GetNetMode() == NM_DedicatedServer || !Hills->GetVillageSite().bPlaced)
        return;

    const FTemperateVillageSite& Site = Hills->GetVillageSite();
    const bool bSmithRep = Hills->IsVillageBlacksmithRepaired();
    const bool bCarpRep = Hills->IsVillageCarpenterRepaired();
    const bool bTavernRep = Hills->IsTavernRepaired();
    const bool bHerbRep = Hills->IsHerbalistRepaired();
    const bool bMillRep = Hills->IsWindmillRepaired();
    const bool bBakeryRep = Hills->IsBakeryRepaired();
    const bool bGunRep = Hills->IsGunshopRepaired();
    const bool bMagicRep = Hills->IsMagicShopRepaired();
    const bool bTailorRep = Hills->IsTailorShopRepaired();
    const bool bWorkshop = Hills->IsVillagePlanUnlocked(TEXT("garrison_mechanics"));
    const bool bWallRep = Hills->IsVillageWallRepaired();

    const bool bEnabled = CVarVillageWallRoots.GetValueOnGameThread() != 0;
    if (!bEnabled)
    {
        ClearAll();
        LastStateHash = 0;
        return;
    }

    AActor* StreamTavern = Hills->GetStreamedTavern();
    AActor* StreamWindmill = Hills->GetStreamedWindmill();
    AActor* StreamBakery = Hills->GetStreamedBakery();
    AActor* StreamGunshop = Hills->GetStreamedGunshop();
    AActor* StreamMagic = Hills->GetStreamedMagicShop();
    AActor* StreamTailor = Hills->GetStreamedTailorShop();

    auto HashActorTransform2D = [](uint32 Hash, const AActor* Act) -> uint32
    {
        if (!IsValid(Act)) return HashCombineFast(Hash, 0x13579bdfu);
        const FVector Loc = Act->GetActorLocation();
        const double Yaw = Act->GetActorRotation().Yaw;
        Hash = HashCombineFast(Hash, GetTypeHash(FMath::RoundToInt(Loc.X * 10.)));
        Hash = HashCombineFast(Hash, GetTypeHash(FMath::RoundToInt(Loc.Y * 10.)));
        return HashCombineFast(Hash, GetTypeHash(FMath::RoundToInt(Yaw * 10.)));
    };

    uint32 StateHash = HashCombineFast(GetTypeHash(Site.Ground), uint32(Hills->Seed));
    StateHash = HashCombineFast(StateHash,
        (uint32(bSmithRep) << 0) | (uint32(bCarpRep) << 1) | (uint32(bTavernRep) << 2) |
        (uint32(bHerbRep) << 3) | (uint32(bMillRep) << 4) | (uint32(bBakeryRep) << 5) |
        (uint32(bGunRep) << 6) | (uint32(bMagicRep) << 7) | (uint32(bWorkshop) << 8) | (uint32(bWallRep) << 9) | (uint32(bTailorRep) << 10));
    StateHash = HashActorTransform2D(StateHash, StreamTavern);
    StateHash = HashActorTransform2D(StateHash, StreamWindmill);
    StateHash = HashActorTransform2D(StateHash, StreamBakery);
    StateHash = HashActorTransform2D(StateHash, StreamGunshop);
    StateHash = HashActorTransform2D(StateHash, StreamMagic);
    StateHash = HashActorTransform2D(StateHash, StreamTailor);
    int32 PerimeterCount = 0, HighWallCount = 0;
    if (UWorld* WorldForHash = Hills->GetWorld())
    {
        for (TActorIterator<AVillageDefenseSection> It(WorldForHash); It; ++It)
        {
            if (IsValid(*It) && !It->IsActorBeingDestroyed())
            {
                ++PerimeterCount;
                if (It->IsA<AHighVillageWall>() || It->IsA<AHighVillageGate>()) ++HighWallCount;
            }
        }
    }
    StateHash = HashCombineFast(StateHash, uint32((PerimeterCount << 12) ^ HighWallCount));
    if (bHasBuilt && StateHash == LastStateHash)
        return;

    ClearAll();
    LastStateHash = StateHash;
    bHasBuilt = true;

    UStaticMesh* PlinthBayMesh = Cast<UStaticMesh>(PlinthBayPath.TryLoad());
    UStaticMesh* PlinthCornerMesh = Cast<UStaticMesh>(PlinthCornerPath.TryLoad());
    UMaterialInterface* WearMat = Cast<UMaterialInterface>(GroundWearMatPath.TryLoad());

    UStaticMesh* DetailMeshes[int32(ERootDetail::Count)] = {};
    FBox DetailBoxes[int32(ERootDetail::Count)];
    for (int32 I = 0; I < int32(ERootDetail::Count); ++I)
    {
        DetailMeshes[I] = Cast<UStaticMesh>(DetailMeshPath(ERootDetail(I)).TryLoad());
        if (DetailMeshes[I]) DetailBoxes[I] = DetailMeshes[I]->GetBoundingBox();
    }

    const double VillageYaw = FMath::RadiansToDegrees(FMath::Atan2(Site.Axis.Y, Site.Axis.X));
    auto SiteFrame = [&](double LX, double LY, double LocalYawDeg) -> FTransform
    {
        const FVector2D W = Site.World(LX, LY);
        return FTransform(FRotator(0., VillageYaw + LocalYawDeg, 0.), FVector(W.X, W.Y, Site.Ground.Z));
    };
    // Prefer the real streamed building actor's world transform so wall-root plinths can NEVER
    // drift from the building mesh if a plot moves or gets refit in L_AbandonedVillage.umap.
    auto ActorOrSiteFrame = [&](const AActor* StreamedActor, double FallbackLX, double FallbackLY, double FallbackYawDeg) -> FTransform
    {
        if (IsValid(StreamedActor))
        {
            const FVector Loc = StreamedActor->GetActorLocation();
            const double Yaw = StreamedActor->GetActorRotation().Yaw;
            return FTransform(FRotator(0., Yaw, 0.), FVector(Loc.X, Loc.Y, Site.Ground.Z));
        }
        return SiteFrame(FallbackLX, FallbackLY, FallbackYawDeg);
    };

    TArray<FBuildingRootPlan> Plans;

    // 1. 01 Blacksmith (LoftR3: rear + right walls solid, left rear bay solid, front & west-front arcade open!)
    {
        FBuildingRootPlan P;
        P.Name = TEXT("01_Blacksmith");
        P.Frame = SiteFrame(-3200., -900., 178.);
        P.WearHalfX = 410.f; P.WearHalfY = 410.f; P.WearMargin = 96.f; P.WearYawOffsetDeg = 180.f;
        P.bHasInteriorKeepout = true; P.InteriorMin = {-346., -390.}; P.InteriorMax = {351., 345.};
        P.SeedSalt = 101;
        // Raw local coords: rear chimney cutout X in [+115..+285], west front arcade gap Y in [-405..+10]
        AddBoxWallsAndCorners(P, -402., 406., -403., 403.,
            {}, {{115., 285.}}, {{-405., 10.}}, {},
            /*Front*/false, /*Back*/true, /*West*/true, /*East*/true,
            0.0, 0.85, 0.65);
        // Also wrap the front-east corner (+406, -403)
        P.Corners.Add({{406., -403.}, 90., false, 0.3});
        Plans.Add(MoveTemp(P));
    }

    // 2. 02 Tavern (bound to live Village_02_Tavern actor origin (-1178.02, 2961.28, yaw -6), NOT Beds[1] center!)
    {
        FBuildingRootPlan P;
        P.Name = TEXT("02_Tavern");
        P.Frame = ActorOrSiteFrame(StreamTavern, -1178.02, 2961.28, -6.);
        P.WearYawOffsetDeg = 180.f;
        P.WearMargin = 104.f;
        P.SeedSalt = 102;
        if (bTavernRep)
        {
            // ThreeStoreyInn / HallRoadR3 repaired: outer masonry/timber frame [-734..+654] x [-444..+844]
            P.WearCenterLocal = FVector2D(-40., 200.);
            P.WearHalfX = 698.f; P.WearHalfY = 648.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-678., -380.}; P.InteriorMax = {598., 806.};
            AddBoxWallsAndCorners(P, -734., 654., -444., 844.,
                {{-120., 120.}}, {}, {}, {},
                true, true, true, true,
                0.22, 0.90, 0.78);
        }
        else
        {
            // Ruined tavern: 2-bay Normandy stone shell ends at back wall Y=+444 (no rear extension!)
            P.WearCenterLocal = FVector2D(-40., 0.);
            P.WearHalfX = 698.f; P.WearHalfY = 448.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-678., -380.}; P.InteriorMax = {598., 378.};
            AddBoxWallsAndCorners(P, -734., 654., -444., 444.,
                {{-120., 120.}}, {}, {}, {},
                true, true, true, true,
                0.28, 0.90, 0.78);
        }
        Plans.Add(MoveTemp(P));
    }

    // 3. 03 Herbalist (Normandy TypeA_00B at (-1500, -2400) yaw 166, scale 1.2 -> +-364 cm; front doorway X in [-260..-92])
    {
        FBuildingRootPlan P;
        P.Name = TEXT("03_Herbalist");
        P.Frame = SiteFrame(-1500., -2400., 166.);
        P.WearHalfX = 370.f; P.WearHalfY = 370.f; P.WearMargin = 92.f; P.WearYawOffsetDeg = 180.f;
        P.bHasInteriorKeepout = true; P.InteriorMin = {-306., -305.}; P.InteriorMax = {312., 312.};
        P.SeedSalt = 103;
        AddBoxWallsAndCorners(P, -364., 364., -364., 364.,
            {{-260., -92.}}, {}, {}, {},
            true, true, true, true,
            0.25, 0.88, 0.72);
        Plans.Add(MoveTemp(P));
    }

    // 4. 04 Carpenter (LoftR3: rear + both rear side bays solid; front & front side bays open workshop!)
    {
        FBuildingRootPlan P;
        P.Name = TEXT("04_Carpenter");
        P.Frame = SiteFrame(-3400., 1400., 7.);
        P.WearHalfX = 410.f; P.WearHalfY = 410.f; P.WearMargin = 96.f; P.WearYawOffsetDeg = 180.f;
        P.bHasInteriorKeepout = true; P.InteriorMin = {-346., -390.}; P.InteriorMax = {350., 348.};
        P.SeedSalt = 104;
        AddBoxWallsAndCorners(P, -402., 406., -403., 403.,
            {}, {}, {{-405., 10.}}, {{-405., 10.}},
            /*Front*/false, /*Back*/true, /*West*/true, /*East*/true,
            0.0, 0.88, 0.70);
        Plans.Add(MoveTemp(P));
    }

    // 5. 05 Windmill (bound to live Village_05_Windmill actor at (2285.76, 2380.67, yaw +6.0))
    {
        FBuildingRootPlan P;
        P.Name = TEXT("05_Windmill");
        P.Frame = ActorOrSiteFrame(StreamWindmill, 2285.76, 2380.67, 6.);
        P.SeedSalt = 105;
        if (bMillRep)
        {
            // Circular stone tower (outer R=376.5, inner R=315.0); arched door at local (0, +335) -> +90 deg
            P.WearHalfX = 382.f; P.WearHalfY = 382.f; P.WearMargin = 98.f; P.WearYawOffsetDeg = 0.f;
            P.bCircular = true;
            P.CircleRadius = 378.;
            P.CircleDoorAngleDeg = 90.;
            P.CircleDoorHalfArcDeg = 20.;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-295., -295.}; P.InteriorMax = {295., 295.};
        }
        else
        {
            // Ruined Normandy TypeB_01A in Windmill actor frame: X=[-536..+536], Y=[-334..+388], door on +Y wall X in [-128..+96]
            P.WearCenterLocal = FVector2D(0., 27.);
            P.WearHalfX = 538.f; P.WearHalfY = 365.f; P.WearMargin = 92.f; P.WearYawOffsetDeg = 0.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-494., -286.}; P.InteriorMax = {494., 344.};
            AddBoxWallsAndCorners(P, -536., 536., -334., 388.,
                {}, {{-128., 96.}}, {}, {},
                true, true, true, true,
                0.70, 0.25, 0.72);
        }
        Plans.Add(MoveTemp(P));
    }

    // 6. 06 Bakery (bound to live Village_06_Bakery actor at (2850.05, 1474.03, yaw -90))
    {
        FBuildingRootPlan P;
        P.Name = TEXT("06_Bakery");
        P.Frame = ActorOrSiteFrame(StreamBakery, 2850.05, 1474.03, -90.);
        P.SeedSalt = 106;
        if (bBakeryRep)
        {
            // Restored longhouse: outer stone/bay shell [-412..+412] x [-16..+922], interior [-367..+367] x [+13..+876]
            P.WearCenterLocal = FVector2D(0., 453.);
            P.WearHalfX = 416.f; P.WearHalfY = 472.f; P.WearMargin = 96.f; P.WearYawOffsetDeg = 180.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-366., 14.}; P.InteriorMax = {366., 876.};
            AddBoxWallsAndCorners(P, -412., 412., -16., 922.,
                {{-112., 112.}}, {}, {}, {},
                true, true, true, true,
                0.20, 0.85, 0.72);
        }
        else
        {
            // Ruined Normandy TypeB_01A in Bakery actor frame: X=[-384..+345], Y=[-96..+998], door on +X wall Y in [-6..+218]
            P.WearCenterLocal = FVector2D(-20., 451.);
            P.WearHalfX = 368.f; P.WearHalfY = 550.f; P.WearMargin = 92.f; P.WearYawOffsetDeg = -90.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-322., -32.}; P.InteriorMax = {284., 935.};
            AddBoxWallsAndCorners(P, -384., 345., -96., 998.,
                {}, {}, {}, {{-6., 218.}},
                true, true, true, true,
                0.72, 0.85, 0.35);
        }
        Plans.Add(MoveTemp(P));
    }

    // 7. 07 MagicShop (bound to live Village_07_MagicShop actor at (582.25, 1357.29, yaw -9); shared shell repaired/ruined)
    {
        FBuildingRootPlan P;
        P.Name = TEXT("07_MagicShop");
        P.Frame = ActorOrSiteFrame(StreamMagic, 582.25, 1357.29, -9.);
        P.WearCenterLocal = FVector2D(0., 460.);
        P.WearHalfX = 450.f; P.WearHalfY = 472.f; P.WearMargin = 96.f; P.WearYawOffsetDeg = 180.f;
        P.bHasInteriorKeepout = true; P.InteriorMin = {-415., 25.}; P.InteriorMax = {415., 895.};
        P.SeedSalt = 107;
        // Outer dado shell [-446..+446] x [-8..+928], interior walls [-416..+416] x [+24..+896]
        AddBoxWallsAndCorners(P, -446., 446., -8., 928.,
            {{-112., 112.}}, {}, {}, {},
            true, true, true, true,
            0.22, 0.88, 0.74);
        Plans.Add(MoveTemp(P));
    }

    // 8. 08 North Tailor Shop (relocated east of Herbalist to (-480, -3380), yaw 180, facing Chapel Front Plaza)
    {
        FBuildingRootPlan P;
        P.Name = TEXT("08_TailorShop");
        P.SeedSalt = 108;
        if (bTailorRep)
        {
            P.Frame = ActorOrSiteFrame(StreamTailor, -480., -3380., 180.);
            P.WearCenterLocal = FVector2D(0., 460.);
            P.WearHalfX = 448.f; P.WearHalfY = 468.f; P.WearMargin = 98.f; P.WearYawOffsetDeg = 180.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-416., 24.}; P.InteriorMax = {416., 896.};
            AddBoxWallsAndCorners(P, -444., 444., -6., 926.,
                {{-116., 116.}}, {}, {}, {},
                true, true, true, true,
                0.18, 0.88, 0.78);
        }
        else
        {
            P.Frame = FTransform(FVector(-78.2, 470., 0.)) * ActorOrSiteFrame(StreamTailor, -480., -3380., 180.);
            P.WearHalfX = 370.f; P.WearHalfY = 370.f; P.WearMargin = 92.f; P.WearYawOffsetDeg = 180.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-314., -314.}; P.InteriorMax = {314., 314.};
            AddBoxWallsAndCorners(P, -364., 364., -364., 364.,
                {{-260., -92.}}, {}, {}, {},
                true, true, true, true,
                0.40, 0.90, 0.80);
        }
        Plans.Add(MoveTemp(P));
    }

    // 9. 09 Gunshop (bound to live Village_09_Gunshop actor at (-5100, 920, yaw 0))
    {
        FBuildingRootPlan P;
        P.Name = TEXT("09_Gunshop");
        P.Frame = ActorOrSiteFrame(StreamGunshop, -5100., 920., 0.);
        P.SeedSalt = 109;
        if (bGunRep)
        {
            // Restored roadside shop: stone apron outer [-506..+506] x [-19..+931], interior wainscot [-475..+475] x [+12..+900]
            P.WearCenterLocal = FVector2D(0., 456.);
            P.WearHalfX = 510.f; P.WearHalfY = 478.f; P.WearMargin = 102.f; P.WearYawOffsetDeg = 180.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-474., 13.}; P.InteriorMax = {474., 899.};
            AddBoxWallsAndCorners(P, -506., 506., -19., 931.,
                {{-114., 114.}}, {}, {}, {},
                true, true, true, true,
                0.18, 0.88, 0.76);
        }
        else
        {
            // Ruined Normandy TypeB_01A in Gunshop actor frame: X=[-366..+364], Y=[-98..+996], door on -X wall Y in [+682..+906]
            P.WearCenterLocal = FVector2D(0., 449.);
            P.WearHalfX = 368.f; P.WearHalfY = 550.f; P.WearMargin = 96.f; P.WearYawOffsetDeg = 90.f;
            P.bHasInteriorKeepout = true; P.InteriorMin = {-306., -36.}; P.InteriorMax = {302., 933.};
            AddBoxWallsAndCorners(P, -366., 364., -98., 996.,
                {}, {}, {{682., 906.}}, {},
                true, true, true, true,
                0.78, 0.88, 0.35);
        }
        Plans.Add(MoveTemp(P));
    }

    // 10. Stablemaster Cabin (1650, 4120, yaw 0; 2x2 bay +-302 cm, front doorway on Y=-302 at X in [-230..-64])
    {
        FBuildingRootPlan P;
        P.Name = TEXT("10_StableMaster");
        P.Frame = SiteFrame(1650., 4120., 0.);
        P.WearHalfX = 308.f; P.WearHalfY = 308.f; P.WearMargin = 88.f; P.WearYawOffsetDeg = 180.f;
        P.bHasInteriorKeepout = true; P.InteriorMin = {-255., -255.}; P.InteriorMax = {255., 255.};
        P.SeedSalt = 110;
        AddBoxWallsAndCorners(P, -302., 302., -302., 302.,
            {{-230., -64.}}, {}, {}, {},
            true, true, true, true,
            0.22, 0.85, 0.75);
        Plans.Add(MoveTemp(P));
    }

    // 11. Stable Barn (rear wall Y=4363 & west/east 19 cm gables X=3272..5528 solid; front stall doors stay 100% open!)
    {
        FBuildingRootPlan P;
        P.Name = TEXT("11_StableBarn");
        P.Frame = SiteFrame(4400., 3950., 0.);
        P.bAddWearDecal = false; // Stable already has M_StableTraffic ground decal!
        P.bHasInteriorKeepout = true; P.InteriorMin = {-1109., -388.}; P.InteriorMax = {1109., 385.};
        P.SeedSalt = 111;
        AddBoxWallsAndCorners(P, -1128., 1128., -410., 413.,
            {}, {}, {}, {},
            /*Front*/false, /*Back*/true, /*West*/true, /*East*/true,
            0.0, 0.82, 0.55);
        Plans.Add(MoveTemp(P));
    }

    // Build permanent runtime interior-keepout volumes from (a) every active plan's explicit walkable floor
    // and (b) live ground-floor ABuildingDaylight volumes matching the current repair state.
    // Guarantees no wall-root plinth, corner, stone chip, or grass tuft can ever spawn inside a walkable room!
    TArray<FInteriorKeepout2D> InteriorKeepouts;
    InteriorKeepouts.Reserve(Plans.Num() + 12);
    for (const FBuildingRootPlan& Plan : Plans)
    {
        if (!Plan.bHasInteriorKeepout) continue;
        const FVector2D CenterL = 0.5 * (Plan.InteriorMin + Plan.InteriorMax);
        const FVector2D HalfL = 0.5 * (Plan.InteriorMax - Plan.InteriorMin);
        const FVector CenterW = Plan.Frame.TransformPosition(FVector(CenterL.X, CenterL.Y, 0.));
        const FTransform BoxWorld2D(FRotator(0., Plan.Frame.Rotator().Yaw, 0.), FVector(CenterW.X, CenterW.Y, 0.));
        InteriorKeepouts.Add({BoxWorld2D.Inverse(), HalfL, FString::Printf(TEXT("Plan:%s"), Plan.Name)});
    }
    if (UWorld* World = Hills->GetWorld())
    {
        const FVector TavernLocW = ActorOrSiteFrame(StreamTavern, -1178.02, 2961.28, -6.).GetLocation();
        const FVector BakeryLocW = ActorOrSiteFrame(StreamBakery, 2850.05, 1474.03, -90.).GetLocation();
        const FVector GunshopLocW = ActorOrSiteFrame(StreamGunshop, -5100., 920., 0.).GetLocation();
        for (TActorIterator<ABuildingDaylight> It(World); It; ++It)
        {
            const ABuildingDaylight* Daylight = *It;
            if (!IsValid(Daylight)) continue;
            // Skip expanded-repaired BuildingDaylight shells while that plot is still in its smaller ruined footprint
            // (world-proximity check works identically in Editor, Standalone, and packaged Shipping builds!).
            const FVector DL = Daylight->GetActorLocation();
            const bool bNearTavern = Daylight->ActorHasTag(TEXT("VillageTavern.Vision")) || FVector2D::DistSquared(FVector2D(DL), FVector2D(TavernLocW)) < 650. * 650.;
            const bool bNearBakery = FVector2D::DistSquared(FVector2D(DL), FVector2D(BakeryLocW)) < 750. * 750.;
            const bool bNearGunshop = FVector2D::DistSquared(FVector2D(DL), FVector2D(GunshopLocW)) < 750. * 750.;
            if ((bNearTavern && !bTavernRep) || (bNearBakery && !bBakeryRep) || (bNearGunshop && !bGunRep))
                continue;

            TInlineComponentArray<UBoxComponent*> Boxes(Daylight);
            for (const UBoxComponent* Box : Boxes)
            {
                if (!IsValid(Box)) continue;
                const FVector Ext = Box->GetScaledBoxExtent();
                const FVector Loc = Box->GetComponentLocation();
                // Ground-floor interior volumes only (ignore 2F-only lofts above +180 cm)
                if ((Loc.Z - Ext.Z) > Site.Ground.Z + 180.) continue;
                // Inset by 22 cm so legacy Normandy wall-centerline daylight boxes never false-trigger on
                // properly flush exterior plinths, while catching any >22 cm coordinate/frame drift immediately!
                const FVector2D SafeHalf(FMath::Max(Ext.X - 22., 50.), FMath::Max(Ext.Y - 22., 50.));
                const FTransform BoxWorld2D(FRotator(0., Box->GetComponentRotation().Yaw, 0.), FVector(Loc.X, Loc.Y, 0.));
                InteriorKeepouts.Add({BoxWorld2D.Inverse(), SafeHalf, FString::Printf(TEXT("Daylight:%s"), *Daylight->GetName())});
            }
        }
    }

    auto OverlapsAnyInterior = [&](const FVector2D& WorldXY, double PadCm, FString* OutHit) -> bool
    {
        for (const FInteriorKeepout2D& K : InteriorKeepouts)
        {
            if (K.Contains(WorldXY, PadCm))
            {
                if (OutHit) *OutHit = K.Label;
                return true;
            }
        }
        return false;
    };

    // 12. VillageWarehouse & MechanicalWorkshop: already have custom stone plinths + M_DefenseGroundWear decals;
    //     add ONLY subtle Chapel-style corner stone chips & sheltered grass tufts outside their plinth edges!
    struct FExtraDressingHost
    {
        FTransform Frame;
        double X0, X1, Y0, Y1;
        bool bActive;
        int32 Salt;
    };
    const FExtraDressingHost ExtraHosts[] = {
        {SiteFrame(FTemperateVillageSite::WarehouseCenter.X, FTemperateVillageSite::WarehouseCenter.Y, 180.),
            -422., 422., -416., 416., true, 201},
        {SiteFrame(FTemperateVillageSite::WorkshopCenter.X, FTemperateVillageSite::WorkshopCenter.Y, 180.),
            -198., 392., -600., 600., bWorkshop, 202},
    };

    TArray<FTransform> BayPoses;
    TArray<FTransform> CornerPoses;
    TArray<FTransform> DetailPoses[int32(ERootDetail::Count)];
    int32 GuardRejectedBays = 0;
    int32 GuardRejectedCorners = 0;

    auto PlaceDetail = [&](ERootDetail Kind, const FVector2D& WorldXY, double WidthCm, double HeightCm, double YawDeg, double SinkCm)
    {
        const int32 Idx = int32(Kind);
        if (!DetailMeshes[Idx] || !DetailBoxes[Idx].IsValid) return;
        if (OverlapsAnyInterior(WorldXY, WidthCm * 0.25, nullptr)) return;
        const FBox& Box = DetailBoxes[Idx];
        const FVector Span = Box.GetSize();
        const double ScaleXY = WidthCm / FMath::Max(1., FMath::Max(Span.X, Span.Y));
        const double ScaleZ = HeightCm / FMath::Max(1., Span.Z);
        const FVector Normal = Hills->SurfaceNormal(WorldXY.X, WorldXY.Y);
        const FVector Up = IsFoliageDetail(Kind)
            ? FMath::Lerp(FVector::UpVector, Normal, 0.35).GetSafeNormal()
            : Normal;
        const FQuat Rot = FQuat(Up, FMath::DegreesToRadians(YawDeg)) * FQuat::FindBetweenNormals(FVector::UpVector, Up);
        const FVector S(ScaleXY, ScaleXY, ScaleZ);
        const FVector Root = FVector(Box.GetCenter().X, Box.GetCenter().Y, Box.Min.Z) * S;
        const double GroundZ = Hills->Height(WorldXY.X, WorldXY.Y);
        DetailPoses[Idx].Emplace(Rot, FVector(WorldXY.X, WorldXY.Y, GroundZ - SinkCm) - Rot.RotateVector(Root), S);
    };

    auto DressCornerPocket = [&](const FTransform& Frame, const FVector2D& LocalCorner, const FVector2D& OutDir, double Shelter, FRandomStream& Rng)
    {
        if (Shelter <= 0.05) return;
        const FVector2D Out = OutDir.GetSafeNormal();
        const FVector2D Tang(-Out.Y, Out.X);
        const auto ToWorld2D = [&](const FVector2D& P) -> FVector2D
        {
            const FVector W = Frame.TransformPosition(FVector(P.X, P.Y, 0.));
            return FVector2D(W.X, W.Y);
        };
        const FVector2D ChipW = ToWorld2D(LocalCorner + Out * 26.);
        if (ClearsVillageRoads(Site, ChipW, 24.))
        {
            const double ChipWcm = Rng.FRandRange(24.f, 38.f);
            PlaceDetail(ERootDetail::Chips, ChipW, ChipWcm, 5.5, Rng.FRandRange(-180.f, 180.f), 2.6);
            const int32 Pebbles = Rng.RandRange(3, 6);
            for (int32 K = 0; K < Pebbles; ++K)
            {
                const double Drift = Rng.FRand();
                const FVector2D PLocal = LocalCorner + Out * (24. + Drift * 44.) + Tang * Rng.FRandRange(-36.f, 36.f);
                const FVector2D PW = ToWorld2D(PLocal);
                if (!ClearsVillageRoads(Site, PW, 18.)) continue;
                const bool bCurb = (K % 3 == 0);
                const double Wcm = bCurb
                    ? Rng.FRandRange(18.f, 28.f)
                    : Rng.FRandRange(14.f, 24.f) * (1. - 0.35 * Drift);
                const double Hcm = bCurb ? Wcm * Rng.FRandRange(0.42f, 0.54f) : Wcm * Rng.FRandRange(0.24f, 0.34f);
                const double Sink = bCurb ? 4.2 : 2.6;
                PlaceDetail(bCurb ? ERootDetail::Fieldstone : (K % 2 == 0 ? ERootDetail::PathStone : ERootDetail::GravelSmall),
                    PW, Wcm, Hcm, Rng.FRandRange(-180.f, 180.f), Sink);
            }
        }
        const int32 Tufts = Rng.RandRange(2, 4);
        for (int32 K = 0; K < Tufts; ++K)
        {
            if (Rng.FRand() > Shelter) continue;
            const FVector2D PLocal = LocalCorner + Out * Rng.FRandRange(24.f, 54.f) + Tang * Rng.FRandRange(-48.f, 48.f);
            const FVector2D PW = ToWorld2D(PLocal);
            if (!ClearsVillageRoads(Site, PW, 36.)) continue;
            const ERootDetail GrassKind = (K == 0 && Rng.FRand() < 0.45f)
                ? ERootDetail::Herb
                : (Rng.FRand() < 0.35f ? ERootDetail::GrassTuft : ERootDetail::GrassLow);
            const double Wcm = GrassKind == ERootDetail::Herb ? Rng.FRandRange(20.f, 32.f) : Rng.FRandRange(26.f, 44.f);
            const double Hcm = GrassKind == ERootDetail::Herb ? Rng.FRandRange(15.f, 25.f) : Rng.FRandRange(10.f, 20.f);
            PlaceDetail(GrassKind, PW, Wcm, Hcm, Rng.FRandRange(0.f, 360.f), 1.6);
        }
    };

    for (const FBuildingRootPlan& Plan : Plans)
    {
        FRandomStream Rng(Hills->Seed ^ (Plan.SeedSalt * 0x9e3779b1));
        const FQuat FrameQuat = Plan.Frame.GetRotation();
        const double FrameYaw = Plan.Frame.Rotator().Yaw;

        auto ToWorld2D = [&](const FVector2D& LocalXY) -> FVector2D
        {
            const FVector W = Plan.Frame.TransformPosition(FVector(LocalXY.X, LocalXY.Y, 0.));
            return FVector2D(W.X, W.Y);
        };

        // 1) Ground-Wear Contact Decal (M_DefenseGroundWear)
        if (Plan.bAddWearDecal && WearMat)
        {
            const FVector2D WorldCenter = ToWorld2D(Plan.WearCenterLocal);
            const double GroundZ = Hills->Height(WorldCenter.X, WorldCenter.Y);
            auto* Decal = NewObject<UDecalComponent>(Hills, NAME_None, RF_Transient);
            Hills->AddInstanceComponent(Decal);
            Decal->SetupAttachment(this);
            Decal->SetWorldLocationAndRotation(
                FVector(WorldCenter.X, WorldCenter.Y, GroundZ - 14.),
                FRotator(-90.f, float(FrameYaw + Plan.WearYawOffsetDeg), 0.f));
            Decal->DecalSize = FVector(36., Plan.WearHalfY + Plan.WearMargin, Plan.WearHalfX + Plan.WearMargin);
            Decal->SetDecalColor(FLinearColor(Plan.WearHalfX / 1024.f, Plan.WearHalfY / 1024.f, Plan.WearMargin / 256.f, 0.5f));
            Decal->SetDecalMaterial(WearMat);
            Decal->SetSortOrder(-1);
            Decal->SetFadeScreenSize(0.001f);
            Decal->RegisterComponent();
            WearDecals.Add(Decal);
        }

        // 2) Circular building plinth (Repaired Windmill tower)
        if (Plan.bCircular && PlinthBayMesh)
        {
            constexpr int32 Segments = 14;
            const double StepDeg = 360.0 / Segments;
            const double Chord = 2.0 * Plan.CircleRadius * FMath::Sin(FMath::DegreesToRadians(StepDeg * 0.5)) + 6.0;
            for (int32 S = 0; S < Segments; ++S)
            {
                const double AngDeg = S * StepDeg;
                const double Diff = FMath::Abs(FMath::FindDeltaAngleDegrees(AngDeg, Plan.CircleDoorAngleDeg));
                if (Diff < Plan.CircleDoorHalfArcDeg + StepDeg * 0.45) continue;
                const double Rad = FMath::DegreesToRadians(AngDeg);
                const FVector2D OutDir(FMath::Cos(Rad), FMath::Sin(Rad));
                const FVector2D LocalMid = OutDir * Plan.CircleRadius;
                const FVector2D WorldMid = ToWorld2D(LocalMid);
                const FVector2D InnerProbe = ToWorld2D(LocalMid - OutDir * 12.0);
                FString HitLabel;
                if (OverlapsAnyInterior(InnerProbe, 0., &HitLabel))
                {
                    ++GuardRejectedBays;
                    UE_LOG(LogTemp, Error, TEXT("VILLAGE_WALL_ROOTS_GUARD blocked circular bay (%s) intruding into %s at (%.1f, %.1f)"),
                        Plan.Name, *HitLabel, InnerProbe.X, InnerProbe.Y);
                    continue;
                }
                const double Z = Hills->Height(WorldMid.X, WorldMid.Y);
                // PlinthBay outward normal is -Y -> align -Y to (cos, sin) => yaw = AngDeg + 90
                BayPoses.Emplace(
                    FRotator(0., FrameYaw + AngDeg + 90., 0.),
                    FVector(WorldMid.X, WorldMid.Y, Z),
                    FVector(Chord / 200.0, 1.0, 1.0));
                // Subtle Chapel-style stone chips & sheltered grass tufts around the circular stone base
                if (Rng.FRand() < 0.65f)
                {
                    DressCornerPocket(Plan.Frame, LocalMid, OutDir, 0.72, Rng);
                }
            }
            continue;
        }

        // 3) Wrapped 90-degree building corners
        if (PlinthCornerMesh)
        {
            for (const FCornerSpec& C : Plan.Corners)
            {
                const FVector2D WorldC = ToWorld2D(C.Pos);
                // SM_VillagePlinthCorner L-shaped mortar/stone arms embed max +12.0 cm normal to each wall
                const FVector2D ArmA = ToWorld2D(C.Pos + FVector2D(24., 11.5).GetRotated(C.YawDeg));
                const FVector2D ArmB = ToWorld2D(C.Pos + FVector2D(11.5, 24.).GetRotated(C.YawDeg));
                const FVector2D Core = ToWorld2D(C.Pos + FVector2D(11.5, 11.5).GetRotated(C.YawDeg));
                FString HitLabel;
                if (OverlapsAnyInterior(ArmA, 0., &HitLabel) ||
                    OverlapsAnyInterior(ArmB, 0., &HitLabel) ||
                    OverlapsAnyInterior(Core, 0., &HitLabel))
                {
                    ++GuardRejectedCorners;
                    UE_LOG(LogTemp, Error, TEXT("VILLAGE_WALL_ROOTS_GUARD blocked corner (%s) intruding into %s at (%.1f, %.1f)"),
                        Plan.Name, *HitLabel, WorldC.X, WorldC.Y);
                    continue;
                }
                const double Z = Hills->Height(WorldC.X, WorldC.Y);
                CornerPoses.Emplace(FRotator(0., FrameYaw + C.YawDeg, 0.), FVector(WorldC.X, WorldC.Y, Z), FVector::OneVector);
                if (C.bDressPocket)
                {
                    const FVector2D Diag = FVector2D(-0.7071, -0.7071).GetRotated(C.YawDeg);
                    DressCornerPocket(Plan.Frame, C.Pos, Diag, C.Shelter, Rng);
                }
            }
        }

        // 4) Stepped cut-stone wall bays + sheltered wall-foot chips/pebbles/grass
        for (const FWallRun& Run : Plan.Walls)
        {
            const FVector2D Delta = Run.B - Run.A;
            const double TotalLen = Delta.Size();
            if (TotalLen < 20.) continue;
            const FVector2D Dir = Delta / TotalLen;
            // PlinthBay local +X runs along the wall, local -Y points outward!
            // With Yaw rotation: local -Y = (sin(Yaw), -cos(Yaw)) == Outward => local +X = (-Outward.Y, Outward.X).
            const FVector2D LocalX(-Run.Outward.Y, Run.Outward.X);
            const double BayYaw = FrameYaw + FMath::RadiansToDegrees(FMath::Atan2(LocalX.Y, LocalX.X));

            // Split [0..TotalLen] around Gaps
            TArray<FWallGap> SortedGaps = Run.Gaps;
            SortedGaps.Sort([](const FWallGap& L, const FWallGap& R) { return L.Lo < R.Lo; });
            TArray<FWallGap> SolidSpans;
            double Cursor = 0.;
            for (const FWallGap& G : SortedGaps)
            {
                if (G.Lo > Cursor + 15.) SolidSpans.Add({Cursor, G.Lo});
                Cursor = FMath::Max(Cursor, G.Hi);
            }
            if (TotalLen > Cursor + 15.) SolidSpans.Add({Cursor, TotalLen});

            for (const FWallGap& Span : SolidSpans)
            {
                const double SpanLen = Span.Hi - Span.Lo;
                const int32 Count = FMath::Max(1, FMath::CeilToInt(SpanLen / 205.));
                const double Step = SpanLen / Count;
                if (PlinthBayMesh)
                {
                    for (int32 I = 0; I < Count; ++I)
                    {
                        const double U = Span.Lo + (I + 0.5) * Step;
                        const FVector2D LocalMid = Run.A + Dir * U;
                        const FVector2D WorldMid = ToWorld2D(LocalMid);
                        // Test inner face (+12.0 cm opposite Outward) at left/mid/right of bay against all interiors
                        const FVector2D Inward = -Run.Outward * 12.0;
                        const FVector2D ProbeMid = ToWorld2D(LocalMid + Inward);
                        const FVector2D ProbeL = ToWorld2D(LocalMid + Inward - Dir * (Step * 0.45));
                        const FVector2D ProbeR = ToWorld2D(LocalMid + Inward + Dir * (Step * 0.45));
                        FString HitLabel;
                        if (OverlapsAnyInterior(ProbeMid, 0., &HitLabel) ||
                            OverlapsAnyInterior(ProbeL, 0., &HitLabel) ||
                            OverlapsAnyInterior(ProbeR, 0., &HitLabel))
                        {
                            ++GuardRejectedBays;
                            UE_LOG(LogTemp, Error, TEXT("VILLAGE_WALL_ROOTS_GUARD blocked plinth bay (%s) intruding into %s at (%.1f, %.1f)"),
                                Plan.Name, *HitLabel, ProbeMid.X, ProbeMid.Y);
                            continue;
                        }
                        const double Z = Hills->Height(WorldMid.X, WorldMid.Y);
                        BayPoses.Emplace(
                            FRotator(0., BayYaw, 0.),
                            FVector(WorldMid.X, WorldMid.Y, Z),
                            FVector((Step + 1.2) / 200.0, 1.0, 1.0));
                    }
                }

                // Restrained Chapel-style wall-foot pockets along solid stretches (broken by noise, never a uniform strip!)
                if (Run.bDressWall && Run.Shelter > 0.12 && SpanLen > 120.)
                {
                    const int32 Pockets = FMath::Clamp(FMath::RoundToInt(SpanLen / 280.), 1, 5);
                    for (int32 PIdx = 0; PIdx < Pockets; ++PIdx)
                    {
                        if (Rng.FRand() > Run.Shelter * 0.85f) continue;
                        const double U = Span.Lo + (PIdx + 0.25 + 0.50 * Rng.FRand()) * (SpanLen / Pockets);
                        const FVector2D BaseLocal = Run.A + Dir * U;
                        const FVector2D WorldProbe = ToWorld2D(BaseLocal + Run.Outward * 28.);
                        if (!ClearsVillageRoads(Site, WorldProbe, 34.)) continue;

                        if (Rng.FRand() < 0.55f)
                        {
                            const double ChipW = Rng.FRandRange(22.f, 34.f);
                            PlaceDetail(ERootDetail::Chips, WorldProbe, ChipW, 5.2, BayYaw + Rng.FRandRange(-25.f, 25.f), 2.5);
                            for (int32 K = 0; K < 3; ++K)
                            {
                                const double Drift = Rng.FRand();
                                const FVector2D PW = ToWorld2D(BaseLocal + Dir * Rng.FRandRange(-32.f, 32.f) + Run.Outward * (24. + Drift * 34.));
                                if (!ClearsVillageRoads(Site, PW, 20.)) continue;
                                const double Wcm = Rng.FRandRange(6.5f, 13.f) * (1. - 0.45 * Drift);
                                PlaceDetail(ERootDetail::PathStone, PW, Wcm, Wcm * 0.38, Rng.FRandRange(-180.f, 180.f), Wcm * 0.22);
                            }
                        }
                        const int32 Clump = Rng.RandRange(1, 3);
                        for (int32 K = 0; K < Clump; ++K)
                        {
                            const FVector2D PW = ToWorld2D(BaseLocal + Dir * Rng.FRandRange(-44.f, 44.f) + Run.Outward * Rng.FRandRange(22.f, 52.f));
                            if (!ClearsVillageRoads(Site, PW, 36.)) continue;
                            const bool bTall = Run.Shelter > 0.72 && K == 0 && Rng.FRand() < 0.30f;
                            const ERootDetail Kind = bTall ? ERootDetail::GrassRough
                                : (Rng.FRand() < 0.28f ? ERootDetail::Herb
                                : (Rng.FRand() < 0.45f ? ERootDetail::GrassTuft : ERootDetail::GrassLow));
                            const double Wcm = bTall ? Rng.FRandRange(30.f, 46.f) : Rng.FRandRange(22.f, 40.f);
                            const double Hcm = bTall ? Rng.FRandRange(22.f, 34.f) : Rng.FRandRange(9.f, 19.f);
                            PlaceDetail(Kind, PW, Wcm, Hcm, Rng.FRandRange(0.f, 360.f), 1.5);
                        }
                    }
                }
            }
        }
    }

    // 5) Corner chips & sheltered tufts for Warehouse & MechanicalWorkshop (they already own stone plinths + GroundWear)
    for (const FExtraDressingHost& Host : ExtraHosts)
    {
        if (!Host.bActive) continue;
        FRandomStream Rng(Hills->Seed ^ (Host.Salt * 0x85ebca6b));
        // Rear corners & side corners (keep front -Y cargo/doorway entrance open!)
        DressCornerPocket(Host.Frame, {Host.X0, Host.Y1}, {-0.707, 0.707}, 0.85, Rng);
        DressCornerPocket(Host.Frame, {Host.X1, Host.Y1}, {0.707, 0.707}, 0.85, Rng);
        DressCornerPocket(Host.Frame, {Host.X0, 0.}, {-1., 0.}, 0.65, Rng);
        DressCornerPocket(Host.Frame, {Host.X1, 0.}, {1., 0.}, 0.65, Rng);
    }

    // 6) Grounding Triad along Village Perimeter High Curtain Walls, Low Perimeter Walls & West/East Gates
    int32 PerimeterPockets = 0;
    int32 YardWallPockets = 0;
    int32 OutpostGatePiers = 0;
    if (UWorld* World = Hills->GetWorld())
    {
        for (TActorIterator<AVillageDefenseSection> It(World); It; ++It)
        {
            AVillageDefenseSection* Sec = *It;
            if (!IsValid(Sec) || Sec->IsActorBeingDestroyed() || Sec->IsGateCovered() || Sec->IsA<AVillageDefenseStairs>())
                continue;
            const FTransform SecXf = Sec->GetActorTransform();
            const FVector AxisX = SecXf.GetUnitAxis(EAxis::X);
            const FVector AxisY = SecXf.GetUnitAxis(EAxis::Y);
            const FVector Origin = SecXf.GetTranslation();
            const FVector2D Orig2D(Origin.X, Origin.Y);
            const FVector2D Tang(AxisX.X, AxisX.Y);
            const FVector2D Norm(AxisY.X, AxisY.Y);
            const bool bIsGate = Sec->GetFortificationKind() == EVillageFortificationKind::Gate;
            const bool bIsHigh = Sec->IsA<AHighVillageWall>() || Sec->IsA<AHighVillageGate>();
            FRandomStream Rng(Hills->Seed ^ (uint32(Sec->GetSectionId() + 137) * 0x45d9f3bu));

            if (bIsGate)
            {
                // Flank both left & right stone gate piers strictly outside the road clearway!
                const double PierOffsetX = bIsHigh ? 495. : 295.;
                for (double SideSign : {-1., 1.})
                {
                    for (double FaceSign : {-1., 1.})
                    {
                        const FVector2D PierBase = Orig2D + Tang * (SideSign * PierOffsetX) + Norm * (FaceSign * (bIsHigh ? 145. : 72.));
                        if (!ClearsVillageRoads(Site, PierBase, 42.)) continue;
                        PlaceDetail(ERootDetail::CurbMossyLarge, PierBase + Tang * (SideSign * Rng.FRandRange(10.f, 34.f)),
                            Rng.FRandRange(30.f, 44.f), Rng.FRandRange(14.f, 22.f), Rng.FRandRange(-180.f, 180.f), 5.5);
                        for (int32 K = 0; K < 3; ++K)
                        {
                            const FVector2D GP = PierBase + Tang * (SideSign * Rng.FRandRange(-18.f, 62.f)) + Norm * (FaceSign * Rng.FRandRange(14.f, 64.f));
                            if (!ClearsVillageRoads(Site, GP, 28.)) continue;
                            const ERootDetail Gk = K == 0 ? ERootDetail::Chips : (K == 1 ? ERootDetail::PathStone : ERootDetail::GravelSmall);
                            const double Gw = Rng.FRandRange(18.f, 34.f);
                            PlaceDetail(Gk, GP, Gw, Gw * 0.24, Rng.FRandRange(-180.f, 180.f), 3.0);
                        }
                        for (int32 K = 0; K < 3; ++K)
                        {
                            const FVector2D WP = PierBase + Tang * (SideSign * Rng.FRandRange(-12.f, 70.f)) + Norm * (FaceSign * Rng.FRandRange(22.f, 78.f));
                            if (!ClearsVillageRoads(Site, WP, 38.)) continue;
                            const ERootDetail Wk = K == 0 ? ERootDetail::GrassTuft : (K == 1 ? ERootDetail::Herb : ERootDetail::GrassLow);
                            PlaceDetail(Wk, WP, Rng.FRandRange(24.f, 40.f), Rng.FRandRange(12.f, 24.f), Rng.FRandRange(0.f, 360.f), 1.8);
                        }
                    }
                }
                continue;
            }

            // Standing wall bay: noise-gated natural pockets (never robotic uniform strips!)
            if (Rng.FRand() > 0.68f) continue;
            const double HalfThick = bIsHigh ? 172. : 54.;
            for (double FaceSign : {-1., 1.})
            {
                if (Rng.FRand() > 0.72f) continue;
                const double U = Rng.FRandRange(-105.f, 105.f);
                const FVector2D BasePt = Orig2D + Tang * U + Norm * (FaceSign * (HalfThick + Rng.FRandRange(24.f, 46.f)));
                if (!ClearsVillageRoads(Site, BasePt, 36.)) continue;
                ++PerimeterPockets;

                // 1) Half-buried VergeR58 gravel spill + occasional mossy curb stone hugging the wall plinth
                const double Gw0 = Rng.FRandRange(22.f, 38.f);
                PlaceDetail(Rng.FRand() < 0.55f ? ERootDetail::Chips : ERootDetail::PathStone,
                    BasePt, Gw0, Gw0 * 0.24, Rng.FRandRange(-180.f, 180.f), 2.8);
                if (Rng.FRand() < 0.42f)
                {
                    const FVector2D CurbPt = BasePt + Tang * Rng.FRandRange(-42.f, 42.f) - Norm * (FaceSign * 8.);
                    if (ClearsVillageRoads(Site, CurbPt, 30.))
                    {
                        PlaceDetail(ERootDetail::Fieldstone, CurbPt, Rng.FRandRange(22.f, 34.f), Rng.FRandRange(11.f, 17.f),
                            Rng.FRandRange(-180.f, 180.f), 4.5);
                    }
                }
                for (int32 K = 0; K < 2; ++K)
                {
                    const FVector2D Gp = BasePt + Tang * Rng.FRandRange(-54.f, 54.f) + Norm * (FaceSign * Rng.FRandRange(8.f, 38.f));
                    if (!ClearsVillageRoads(Site, Gp, 24.)) continue;
                    PlaceDetail(ERootDetail::GravelSmall, Gp, Rng.FRandRange(14.f, 24.f), Rng.FRandRange(4.f, 7.f),
                        Rng.FRandRange(-180.f, 180.f), 2.2);
                }
                // 2) Matte rosette weeds / wood sorrel / corner grass tucked against the damp plinth
                const int32 WCount = Rng.RandRange(2, 3);
                for (int32 K = 0; K < WCount; ++K)
                {
                    const FVector2D Wp = BasePt + Tang * Rng.FRandRange(-62.f, 62.f) + Norm * (FaceSign * Rng.FRandRange(6.f, 44.f));
                    if (!ClearsVillageRoads(Site, Wp, 38.)) continue;
                    const float Pick = Rng.FRand();
                    const ERootDetail Wk = Pick < 0.30f ? ERootDetail::GrassLow
                        : (Pick < 0.58f ? ERootDetail::GrassTuft
                        : (Pick < 0.80f ? ERootDetail::Herb : ERootDetail::GrassRough));
                    PlaceDetail(Wk, Wp, Rng.FRandRange(22.f, 42.f), Rng.FRandRange(10.f, 24.f), Rng.FRandRange(0.f, 360.f), 1.6);
                }
            }
        }

        // 7) Grounding Triad pockets along Village Yard Low Walls (SM_H_StoneWall_00A_* in L_AbandonedVillage)
        for (TActorIterator<AActor> It(World); It; ++It)
        {
            AActor* Act = *It;
            if (!IsValid(Act)) continue;
            TInlineComponentArray<UInstancedStaticMeshComponent*> ISMs(Act);
            for (UInstancedStaticMeshComponent* ISM : ISMs)
            {
                UStaticMesh* SM = ISM ? ISM->GetStaticMesh() : nullptr;
                if (!SM || !SM->GetName().StartsWith(TEXT("SM_H_StoneWall_00A"))) continue;
                const int32 N = ISM->GetInstanceCount();
                for (int32 Idx = 0; Idx < N; ++Idx)
                {
                    FTransform InstXf;
                    if (!ISM->GetInstanceTransform(Idx, InstXf, true)) continue;
                    const FVector P = InstXf.GetTranslation();
                    const uint32 Key = HashCombineFast(GetTypeHash(FMath::RoundToInt(P.X * 0.1)), GetTypeHash(FMath::RoundToInt(P.Y * 0.1)));
                    FRandomStream Rng(Hills->Seed ^ Key);
                    if (Rng.FRand() > 0.52f) continue;
                    const FVector AX = InstXf.GetUnitAxis(EAxis::X);
                    const FVector AY = InstXf.GetUnitAxis(EAxis::Y);
                    const FVector2D Tang(AX.X, AX.Y), Norm(AY.X, AY.Y);
                    const double Side = Rng.FRand() < 0.5f ? -1. : 1.;
                    const FVector2D BasePt = FVector2D(P.X, P.Y) + Tang * Rng.FRandRange(-45.f, 45.f) + Norm * (Side * Rng.FRandRange(30.f, 48.f));
                    if (!ClearsVillageRoads(Site, BasePt, 32.)) continue;
                    ++YardWallPockets;
                    PlaceDetail(Rng.FRand() < 0.5f ? ERootDetail::GravelSmall : ERootDetail::PathStone,
                        BasePt, Rng.FRandRange(15.f, 26.f), Rng.FRandRange(4.f, 7.5f), Rng.FRandRange(-180.f, 180.f), 2.4);
                    const ERootDetail Wk = Rng.FRand() < 0.36f ? ERootDetail::Herb
                        : (Rng.FRand() < 0.68f ? ERootDetail::GrassTuft : ERootDetail::GrassLow);
                    const FVector2D Wp = BasePt + Tang * Rng.FRandRange(-32.f, 32.f) + Norm * (Side * Rng.FRandRange(4.f, 22.f));
                    if (ClearsVillageRoads(Site, Wp, 34.))
                    {
                        PlaceDetail(Wk, Wp, Rng.FRandRange(20.f, 36.f), Rng.FRandRange(10.f, 20.f), Rng.FRandRange(0.f, 360.f), 1.5);
                    }
                }
            }
        }

        // 8) Outpost Camp Gates Grounding Triad (LumberMill, Quarry, IronMine auto-detected from real gate arch actors + HunterLodge & WitchHut)
        const FString MapName = World->GetMapName();
        if (MapName.Contains(TEXT("ForestPathVillage")))
        {
            struct FOutpostGateSpec
            {
                FVector2D CenterCm;
                FVector2D PierAxis; // Unit vector from gate center to right pier
                double PierHalfSpanCm;
                int32 Salt;
            };
            TArray<FOutpostGateSpec> OutpostGates;
            bool bFoundLM = false, bFoundQry = false, bFoundIM = false;
            for (TActorIterator<AActor> It(World); It; ++It)
            {
                AActor* Act = *It;
                if (!IsValid(Act)) continue;
                TInlineComponentArray<UStaticMeshComponent*> SMCs(Act);
                for (UStaticMeshComponent* SMC : SMCs)
                {
                    if (!SMC || !SMC->IsVisible() || SMC->bHiddenInGame) continue;
                    UStaticMesh* SM = SMC->GetStaticMesh();
                    if (!SM) continue;
                    const FString N = SM->GetName();
                    double HalfSpan = 0.;
                    int32 Salt = 0;
                    if (N.StartsWith(TEXT("SM_LM_CampGateArch"))) { HalfSpan = 315.; Salt = 901; bFoundLM = true; }
                    else if (N.StartsWith(TEXT("SM_QRY_CampGateArch"))) { HalfSpan = 320.; Salt = 902; bFoundQry = true; }
                    else if (N.StartsWith(TEXT("SM_IM_GateArch"))) { HalfSpan = 305.; Salt = 903; bFoundIM = true; }
                    if (HalfSpan > 0.)
                    {
                        const FTransform Xf = SMC->GetComponentTransform();
                        const FVector Loc = Xf.GetTranslation();
                        const FVector Ax = Xf.GetUnitAxis(EAxis::X);
                        OutpostGates.Add({FVector2D(Loc.X, Loc.Y), FVector2D(Ax.X, Ax.Y).GetSafeNormal(), HalfSpan, Salt});
                    }
                }
            }
            if (!bFoundLM)  OutpostGates.Add({{ 15400.,  7420.}, {1., 0.}, 315., 901});
            if (!bFoundQry) OutpostGates.Add({{-45820., 29000.}, {0., 1.}, 310., 902});
            if (!bFoundIM)  OutpostGates.Add({{  3550., -2100.}, {1., 0.}, 305., 903});
            OutpostGates.Add({{22955., 10300.}, {0., 1.}, 285., 904}); // HunterLodge Gate Arch
            OutpostGates.Add({{15580., -3720.}, {1., 0.}, 215., 905}); // WitchHut Footpath Threshold
            for (const FOutpostGateSpec& Gate : OutpostGates)
            {
                const FVector2D RoadDir(-Gate.PierAxis.Y, Gate.PierAxis.X);
                FRandomStream Rng(Hills->Seed ^ (Gate.Salt * 0x27d4eb2du));
                for (double SideSign : {-1., 1.})
                {
                    const FVector2D PierPt = Gate.CenterCm + Gate.PierAxis * (SideSign * Gate.PierHalfSpanCm);
                    ++OutpostGatePiers;
                    // 1) Wet-responsive M_DefenseGroundWear contact stain + mossy rim under each gate pier
                    if (WearMat)
                    {
                        const double GZ = Hills->Height(PierPt.X, PierPt.Y);
                        auto* Decal = NewObject<UDecalComponent>(Hills, NAME_None, RF_Transient);
                        Hills->AddInstanceComponent(Decal);
                        Decal->SetupAttachment(this);
                        Decal->SetWorldLocationAndRotation(
                            FVector(PierPt.X, PierPt.Y, GZ - 14.),
                            FRotator(-90.f, float(FMath::RadiansToDegrees(FMath::Atan2(Gate.PierAxis.Y, Gate.PierAxis.X))), 0.f));
                        Decal->DecalSize = FVector(42., 165., 165.);
                        Decal->SetDecalColor(FLinearColor(85.f / 1024.f, 85.f / 1024.f, 75.f / 256.f, 0.5f));
                        Decal->SetDecalMaterial(WearMat);
                        Decal->SetSortOrder(-1);
                        Decal->SetFadeScreenSize(0.0008f);
                        Decal->RegisterComponent();
                        WearDecals.Add(Decal);
                    }
                    // 2) Half-buried VergeR58 mossy curb stones + angular gravel spill hugging gate pier footings
                    PlaceDetail(ERootDetail::CurbMossyLarge,
                        PierPt + Gate.PierAxis * (SideSign * Rng.FRandRange(22.f, 44.f)) + RoadDir * Rng.FRandRange(-42.f, 42.f),
                        Rng.FRandRange(34.f, 48.f), Rng.FRandRange(15.f, 23.f), Rng.FRandRange(-180.f, 180.f), 6.0);
                    PlaceDetail(ERootDetail::Fieldstone,
                        PierPt + Gate.PierAxis * (SideSign * Rng.FRandRange(10.f, 38.f)) + RoadDir * Rng.FRandRange(-70.f, 70.f),
                        Rng.FRandRange(24.f, 34.f), Rng.FRandRange(11.f, 17.f), Rng.FRandRange(-180.f, 180.f), 4.5);
                    for (int32 K = 0; K < 4; ++K)
                    {
                        const FVector2D Gp = PierPt
                            + Gate.PierAxis * (SideSign * Rng.FRandRange(-12.f, 88.f))
                            + RoadDir * Rng.FRandRange(-105.f, 105.f);
                        const ERootDetail Gk = K == 0 ? ERootDetail::Chips : (K < 3 ? ERootDetail::PathStone : ERootDetail::GravelSmall);
                        const double Gw = Rng.FRandRange(18.f, 36.f);
                        PlaceDetail(Gk, Gp, Gw, Gw * 0.25, Rng.FRandRange(-180.f, 180.f), 3.0);
                    }
                    // 3) Matte VergeR58 rosette weeds, wood sorrel & grass clumps tucked into shaded pier corners
                    for (int32 K = 0; K < 4; ++K)
                    {
                        const FVector2D Wp = PierPt
                            + Gate.PierAxis * (SideSign * Rng.FRandRange(8.f, 96.f))
                            + RoadDir * Rng.FRandRange(-110.f, 110.f);
                        const ERootDetail Wk = K == 0 ? ERootDetail::GrassRough
                            : (K == 1 ? ERootDetail::GrassTuft
                            : (K == 2 ? ERootDetail::Herb : ERootDetail::GrassLow));
                        PlaceDetail(Wk, Wp, Rng.FRandRange(24.f, 46.f), Rng.FRandRange(12.f, 28.f), Rng.FRandRange(0.f, 360.f), 1.8);
                    }
                }
            }
        }
    }

    auto SpawnBatch = [&](UStaticMesh* Mesh, const TArray<FTransform>& Transforms, bool bCastShadow, int32 StartCull, int32 EndCull)
    {
        if (!Mesh || Transforms.IsEmpty()) return;
        auto* ISM = NewObject<UInstancedStaticMeshComponent>(Hills, NAME_None, RF_Transient);
        Hills->AddInstanceComponent(ISM);
        ISM->SetupAttachment(this);
        ISM->SetMobility(EComponentMobility::Static);
        ISM->SetStaticMesh(Mesh);
        ISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ISM->SetCollisionProfileName(TEXT("NoCollision"));
        ISM->SetGenerateOverlapEvents(false);
        ISM->SetCanEverAffectNavigation(false);
        ISM->SetReceivesDecals(false);
        ISM->SetCastShadow(bCastShadow);
        if (bCastShadow)
        {
            ISM->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Rigid;
        }
        ISM->SetAffectDistanceFieldLighting(false);
        ISM->SetVisibleInRayTracing(false);
        if (EndCull > 0) ISM->SetCullDistances(StartCull, EndCull);
        ISM->RegisterComponent();
        ISM->AddInstances(Transforms, false, true);
        InstancedGroups.Add(ISM);
    };

    SpawnBatch(PlinthBayMesh, BayPoses, true, 0, 0);
    SpawnBatch(PlinthCornerMesh, CornerPoses, true, 0, 0);
    for (int32 I = 0; I < int32(ERootDetail::Count); ++I)
    {
        const ERootDetail Kind = ERootDetail(I);
        const bool bFol = IsFoliageDetail(Kind);
        // Only larger curb boulders cast Rigid VSM shadows; tiny half-buried gravel/pebbles skip VSM shadow cost.
        const bool bCast = (Kind == ERootDetail::Fieldstone || Kind == ERootDetail::CurbMossyLarge);
        SpawnBatch(DetailMeshes[I], DetailPoses[I], bCast, bFol ? 2800 : 3400, bFol ? 4200 : 4800);
    }

    UE_LOG(LogTemp, Display, TEXT("VILLAGE_WALL_ROOTS built plinth_bays=%d corners=%d decals=%d detail_groups=%d keepouts=%d guard_rejected=%d/%d perim_pockets=%d yard_pockets=%d outpost_gate_piers=%d"),
        BayPoses.Num(), CornerPoses.Num(), WearDecals.Num(), InstancedGroups.Num(), InteriorKeepouts.Num(),
        GuardRejectedBays, GuardRejectedCorners, PerimeterPockets, YardWallPockets, OutpostGatePiers);
}

void ATemperateHillsWorld::RefreshVillageWallRoots()
{
    if (GetNetMode() == NM_DedicatedServer || !VillageSite.bPlaced || !CanBuildForestWallDetails()) return;
    if (IsVillageBindingInProgress() || IsActorBeingDestroyed()) return;
    if (!VillageWallRoots)
    {
        VillageWallRoots = NewObject<UVillageWallRootDressing>(this, TEXT("VillageWallRoots"));
        AddInstanceComponent(VillageWallRoots);
        VillageWallRoots->SetupAttachment(RootComponent);
        VillageWallRoots->RegisterComponent();
    }
    VillageWallRoots->InitializeForWorld(*this);
    if (VillageDistantGlow) VillageDistantGlow->RequestAnchorRefresh();
}
