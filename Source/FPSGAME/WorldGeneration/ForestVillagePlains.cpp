#include "ForestVillageRegion.h"
#include "ForestNaniteAuthoring.h"
#include "ForestVillageGrassCover.h"
#include "ForestVillageMap.h"
#include "ForestNaniteAuthoring.h"
#include "TemperateHillsWorld.h"
#include "Algo/AllOf.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Data/PCGBasePointData.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "PCGComponent.h"
#include "PCGContext.h"
#include "PCGElement.h"
#include "PCGGraph.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Editor.h"
#include "Elements/PCGMergeElement.h"
#include "Elements/PCGStaticMeshSpawner.h"
#include "LevelEditorViewport.h"
#include "MeshDescription.h"
#include "MeshSelectors/PCGMeshSelectorWeighted.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "PCGNode.h"
#include "PhysicsEngine/BodySetup.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshCompiler.h"
#include "UObject/SavePackage.h"
#include "WorldPartition/WorldPartitionHelpers.h"
#endif

namespace
{
struct FPlainsFileHeader
{
    char Magic[4];
    uint32 Version;
    int32 OriginXM;
    int32 OriginYM;
    int32 SizeXM;
    int32 SizeYM;
    int32 StepM;
    int32 GridW;
    int32 GridH;
    float LabelXCm;
    float LabelYCm;
};
static_assert(sizeof(FPlainsFileHeader) == 44);

// High-grassland streaming lattice: 16m cells, 42x46 hex-jittered clumps (1,932 sites/cell = 7.55 clumps/m^2)
// reusing resident 4-LOD SM_RainforestGrass{Tall,Spreading,Low} elongated to chest-high (102..180 cm) +
// 11 diverse botanical Quixel wildflower species across 15 independent 4-bit streaming slots!
constexpr int32 PlainsGrassCols = 42;
constexpr int32 PlainsGrassRows = 46;
constexpr int32 PlainsGrassPerTile = PlainsGrassCols * PlainsGrassRows;
constexpr double PlainsGrassCellCm = 1600.0;
constexpr int32 PlainsGrassNumSlots = 15;
const FName PlainsGrassPins[PlainsGrassNumSlots] = {
    TEXT("TallMeadowA"),     // 0: SM_RainforestGrassTall
    TEXT("TallMeadowB"),     // 1: SM_RainforestGrassSpreading
    TEXT("LushUnderstory"),  // 2: SM_RainforestGrassLow
    TEXT("TallPrairieMid"),  // 3: SM_RainforestGrassTall mid-range wave (62..92 m)
    TEXT("FlGoldenrod"),     // 4: Goldenrods (tall golden plumes, natively 141..173cm!)
    TEXT("FlButtercup"),     // 5: Bermuda Buttercup (dainty golden meadow blooms)
    TEXT("FlRushDaffodil"),  // 6: Rush Daffodil (slender yellow narcissus)
    TEXT("FlChamomile"),     // 7: Tall Chamomile VarA (white-and-gold daisy stalks)
    TEXT("FlSeaCampion"),    // 8: Sea Campion (frothy white meadow clusters)
    TEXT("FlWindflower"),    // 9: White Windflower (tall graceful white blooms)
    TEXT("FlBlueLupin"),     // 10: Blue Lupin (majestic blue-violet vertical spikes, natively 112..139cm!)
    TEXT("FlFieldPoppy"),    // 11: Field Poppy (vivid scarlet-crimson meadow blooms)
    TEXT("FlHerbRobert"),    // 12: Herb Robert (rose-pink five-petal wildflowers)
    TEXT("FlNativeViolet"),  // 13: Native Violet (deep purple meadow & edge violets)
    TEXT("FlWallIris"),      // 14: Wall Iris (dramatic blue-purple sword-leafed pond-halo & swale irises)
};
// Nominal target world height (cm) per slot (HeightMult in [0.80..1.32]).
constexpr double PlainsGrassTargetHeightCm[PlainsGrassNumSlots] = {
    128.0, // 0: TallMeadowA    (102..169 cm)
    114.0, // 1: TallMeadowB    (91..150 cm)
     74.0, // 2: LushUnderstory (59..98 cm)
    136.0, // 3: TallPrairieMid (109..180 cm)
    130.0, // 4: FlGoldenrod    (104..171 cm, weaves organically with grass tips!)
    104.0, // 5: FlButtercup    (83..137 cm)
    108.0, // 6: FlRushDaffodil (86..142 cm)
    114.0, // 7: FlChamomile    (91..150 cm)
     96.0, // 8: FlSeaCampion   (77..127 cm)
    122.0, // 9: FlWindflower   (98..161 cm, ~1.25x native!)
    122.0, // 10: FlBlueLupin   (98..161 cm, graceful luminous spikes!)
    106.0, // 11: FlFieldPoppy  (85..140 cm, delicate scarlet blooms!)
     98.0, // 12: FlHerbRobert  (78..129 cm)
     86.0, // 13: FlNativeViolet (69..114 cm)
    114.0, // 14: FlWallIris    (91..150 cm, pond halo & moist swales!)
};
// Controlled slender horizontal-to-vertical aspect ratio so grass & flowers stay crisp & natural up close!
constexpr double PlainsGrassWidthRatio[PlainsGrassNumSlots] = {
    0.54,  // 0: TallMeadowA
    0.48,  // 1: TallMeadowB
    0.46,  // 2: LushUnderstory
    0.66,  // 3: TallPrairieMid
    0.84,  // 4: FlGoldenrod
    0.52,  // 5: FlButtercup
    0.62,  // 6: FlRushDaffodil
    0.58,  // 7: FlChamomile
    0.54,  // 8: FlSeaCampion
    0.76,  // 9: FlWindflower
    0.74,  // 10: FlBlueLupin   (keeps palm foliage nested cleanly inside grass!)
    0.60,  // 11: FlFieldPoppy  (delicate botanical petals!)
    0.54,  // 12: FlHerbRobert
    0.50,  // 13: FlNativeViolet
    0.58,  // 14: FlWallIris
};

struct FPlainsPondsFileHeader
{
    char Magic[4];
    uint32 Version;
    int32 GridW;
    int32 GridH;
    uint32 NumAudio;
    float LabelXCm;
    float LabelYCm;
};
static_assert(sizeof(FPlainsPondsFileHeader) == 28);

uint32 PlainsSiteHash(uint32 Index)
{
    uint32 H = (Index + 841297u) * 0x9e3779b1u;
    H ^= H >> 16;
    H *= 0x85ebca6bu;
    H ^= H >> 13;
    return H;
}

class FPlainsGrassElement final : public IPCGElement
{
    virtual bool IsCacheable(const UPCGSettings*) const override { return false; }
    virtual bool CanExecuteOnlyOnMainThread(FPCGContext*) const override { return true; }
    virtual bool ExecuteInternal(FPCGContext* Context) const override
    {
        auto* Cell = Cast<AForestPlainsGrassCell>(Context->GetTargetActor(nullptr));
        auto* Region = IsValid(Cell) ? Cast<AForestVillageRegion>(Cell->GetOwner()) : nullptr;
        if (!IsValid(Region)) return true;
        Region->BuildPlainsGrassPoints(Cell->Cell, *Context);
        return true;
    }
};
}

AForestPlainsGrassCell::AForestPlainsGrassCell()
{
    auto* Bounds = CreateDefaultSubobject<UBoxComponent>(TEXT("PlainsGrassCellBounds"));
    Bounds->SetBoxExtent(FVector(PlainsGrassCellCm * 0.5, PlainsGrassCellCm * 0.5, 6000.));
    Bounds->SetMobility(EComponentMobility::Static);
    Bounds->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Bounds->SetGenerateOverlapEvents(false);
    Bounds->SetCanEverAffectNavigation(false);
    SetRootComponent(Bounds);
    PCG = CreateDefaultSubobject<UPCGComponent>(TEXT("PlainsGrassPCG"));
    PCG->GenerationTrigger = EPCGComponentGenerationTrigger::GenerateOnDemand;
    PCG->SetIsPartitioned(false);
}

TArray<FPCGPinProperties> UPlainsGrassSitesSettings::OutputPinProperties() const
{
    TArray<FPCGPinProperties> Pins;
    for (const FName& Name : PlainsGrassPins)
        Pins.Emplace(Name, EPCGDataType::Point);
    return Pins;
}

FPCGElementPtr UPlainsGrassSitesSettings::CreateElement() const
{
    return MakeShared<FPlainsGrassElement>();
}

FBox2D AForestVillageRegion::GetWorldBounds() const
{
    FBox2D B = ForestVillageMap::Bounds();
    if (HasPlains())
    {
        B.Min.X = FMath::Min(B.Min.X, double(PlainsOriginM.X) * 100.);
        B.Max.X = FMath::Max(B.Max.X, double(PlainsOriginM.X + PlainsSizeM.X) * 100.);
        B.Min.Y = FMath::Min(B.Min.Y, double(PlainsOriginM.Y) * 100.);
        B.Max.Y = FMath::Max(B.Max.Y, double(PlainsOriginM.Y + PlainsSizeM.Y) * 100.);
    }
    return B;
}

double AForestVillageRegion::PlainsOpenWeight(double X, double Y) const
{
    if (!HasPlains() || PlainsOpenMask.Num() != PlainsGridW * PlainsGridH) return 0.;
    const double XM = X * 0.01;
    const double YM = Y * 0.01;
    if (YM < 582.0 || YM > double(PlainsOriginM.Y + PlainsSizeM.Y)) return 0.;

    // Organic domain-warped meandering biome ecotone across Y in [594..835] m (eliminates straight Y=704m border!)
    // Includes natural Bridge-Gateway Meadow Funnel around X=52m so crossing East Bridge opens immediately into
    // lush continuous sunlit grassland while keeping northern/southern flanks organically meandering!
    // Matches plains_meadow_blend.ush, import_plains_r1.py & prepare_plains_r1.py 1:1!
    const double BridgePull = -112.0 * FMath::Exp(-FMath::Square((XM - 52.0) / 175.0));
    const double YEdge = 696.0 + BridgePull
        + 46.0 * FMath::Sin(XM * 0.0115 + 0.65)
        + 28.0 * FMath::Cos(XM * 0.0245 - 1.15)
        + 16.0 * FMath::Sin(XM * 0.0530 + 2.10)
        +  9.0 * FMath::Cos(XM * 0.0970 - 0.45);
    const double Patch = 24.0 * FMath::Sin(XM * 0.029 + YM * 0.025) * FMath::Cos(XM * 0.021 - YM * 0.033)
        + 14.0 * FMath::Sin(XM * 0.063 - YM * 0.055 + 1.4)
        +  8.0 * FMath::Cos(XM * 0.115 + YM * 0.095 - 0.7);
    const double Intrude = FMath::SmoothStep(-32.0, 38.0, (YM - YEdge) + Patch);
    const double LakeSouthGuard = FMath::SmoothStep(-275.0, -185.0, XM);

    if (YM < double(PlainsOriginM.Y))
    {
        if (IsRiverLakeWet(X, Y)) return 0.;
        // Keep west of East Creek strictly forest; open lush sunlit meadow immediately east of East Bridge (Y>=596m)!
        const double EastBank = FMath::SmoothStep(594.0, 622.0, YM);
        return Intrude * EastBank * LakeSouthGuard * 0.94;
    }

    const double GX = FMath::Clamp((XM - double(PlainsOriginM.X)) / double(FMath::Max(1, PlainsStepM)), 0., double(PlainsGridW - 1));
    const double GY = FMath::Clamp((YM - double(PlainsOriginM.Y)) / double(FMath::Max(1, PlainsStepM)), 0., double(PlainsGridH - 1));
    const int32 I0 = FMath::Clamp(FMath::FloorToInt(GX), 0, PlainsGridW - 2);
    const int32 J0 = FMath::Clamp(FMath::FloorToInt(GY), 0, PlainsGridH - 2);
    const double U = GX - double(I0);
    const double V = GY - double(J0);
    const int32 Id00 = J0 * PlainsGridW + I0;
    const double A = PlainsOpenMask[Id00], B = PlainsOpenMask[Id00 + 1];
    const double C = PlainsOpenMask[Id00 + PlainsGridW], D = PlainsOpenMask[Id00 + PlainsGridW + 1];
    const double RawOpen = (((A * (1. - U) + B * U) * (1. - V)) + ((C * (1. - U) + D * U) * V)) / 255.;
    // Let organic woodland tongues intrude eastward past Y=704m before opening fully into the eastern plain!
    const double FarEast = FMath::SmoothStep(735.0, 835.0, YM);
    const double SeamMask = FMath::Lerp(Intrude * FMath::Lerp(LakeSouthGuard, 1.0, FMath::SmoothStep(704.0, 775.0, YM)), 1.0, FarEast);
    return RawOpen * SeamMask;
}

void AForestVillageRegion::BuildPlainsGrassPoints(FIntPoint Cell, FPCGContext& Context) const
{
    if (PlainsGrassRestZ.Num() != PlainsGrassNumSlots ||
        Cell.X < 0 || Cell.X >= PlainsGrassTiles.X ||
        Cell.Y < 0 || Cell.Y >= PlainsGrassTiles.Y ||
        PlainsGrassMask.Num() != PlainsGrassTiles.X * PlainsGrassTiles.Y * PlainsGrassPerTile)
    {
        return;
    }

    const int32 Start = (Cell.Y * PlainsGrassTiles.X + Cell.X) * PlainsGrassPerTile;
    int32 Counts[PlainsGrassNumSlots] = {};
    for (int32 I = Start; I < Start + PlainsGrassPerTile; ++I)
    {
        const uint8 Val = PlainsGrassMask[I];
        const int32 Slot = int32(Val & 15u) - 1;
        if (Slot >= 0 && Slot < PlainsGrassNumSlots)
            ++Counts[Slot];
    }

    FPCGPointTransform::ValueRange Transforms[PlainsGrassNumSlots];
    FPCGPointSeed::ValueRange Seeds[PlainsGrassNumSlots];
    int32 Next[PlainsGrassNumSlots] = {};
    for (int32 Slot = 0; Slot < PlainsGrassNumSlots; ++Slot)
    {
        if (!Counts[Slot]) continue;
        auto* Data = FPCGContext::NewPointData_AnyThread(&Context);
        Data->SetNumPoints(Counts[Slot], true);
        Data->AllocateProperties(EPCGPointNativeProperties::Transform | EPCGPointNativeProperties::Seed);
        Transforms[Slot] = Data->GetTransformValueRange(false);
        Seeds[Slot] = Data->GetSeedValueRange(false);
        auto& Out = Context.OutputData.TaggedData.Emplace_GetRef();
        Out.Pin = PlainsGrassPins[Slot];
        Out.Data = Data;
    }

    const double OrigX = double(PlainsGrassOriginM.X) * 100.0;
    const double OrigY = double(PlainsGrassOriginM.Y) * 100.0;
    const double StepX = PlainsGrassCellCm / double(PlainsGrassCols);
    const double StepY = PlainsGrassCellCm / double(PlainsGrassRows);

    for (int32 Row = 0; Row < PlainsGrassRows; ++Row)
    {
        for (int32 Col = 0; Col < PlainsGrassCols; ++Col)
        {
            const int32 Index = Start + Row * PlainsGrassCols + Col;
            const uint8 Val = PlainsGrassMask[Index];
            const int32 Slot = int32(Val & 15u) - 1;
            if (Slot < 0 || Slot >= PlainsGrassNumSlots) continue;

            const uint32 H = PlainsSiteHash(uint32(Index));
            const double Jx = (double(H & 255u) / 255.0 - 0.5) * 0.42;
            const double Jy = (double((H >> 8) & 255u) / 255.0 - 0.5) * 0.42;
            const double X = OrigX + double(Cell.X) * PlainsGrassCellCm + (double(Col) + 0.25 + 0.5 * double(Row & 1) + Jx) * StepX;
            const double Y = OrigY + double(Cell.Y) * PlainsGrassCellCm + (double(Row) + 0.5 + Jy) * StepY;

            const double ScaleT = double(Val >> 4) / 15.0;
            const double HeightMult = FMath::Lerp(0.80, 1.32, ScaleT);
            const double TargetZ = PlainsGrassTargetHeightCm[Slot] * HeightMult;
            const double RawScaleZ = TargetZ / FMath::Max(1.0, double(PlainsGrassRestZ[Slot].Y));
            const double ScaleZ = (Slot >= 4) ? FMath::Min(RawScaleZ, 3.8) : RawScaleZ;
            const double ScaleXY = (Slot >= 4) ? FMath::Min(ScaleZ * PlainsGrassWidthRatio[Slot], 2.15) : (ScaleZ * PlainsGrassWidthRatio[Slot]);
            const FVector Scale3D(ScaleXY, ScaleXY, ScaleZ);

            const double GZ = GroundHeight(X, Y);
            const FVector Normal(
                GroundHeight(X - 45.0, Y) - GroundHeight(X + 45.0, Y),
                GroundHeight(X, Y - 45.0) - GroundHeight(X, Y + 45.0),
                90.0);
            const FVector Up = FMath::Lerp(FVector::UpVector, Normal.GetSafeNormal(), 0.36).GetSafeNormal();
            const FVector Root(X, Y, GZ - 3.5);
            const FQuat Rot = FQuat(Up, double(H >> 16) * (2.0 * PI / 65536.0)) * FQuat::FindBetweenNormals(FVector::UpVector, Up);
            const int32 Dest = Next[Slot]++;
            Transforms[Slot][Dest] = FTransform(Rot, Root - Up * double(PlainsGrassRestZ[Slot].X) * ScaleZ, Scale3D);
            Seeds[Slot][Dest] = int32(H);
        }
    }
}

void AForestVillageRegion::ReleasePlainsGrassCells()
{
    for (auto& Pair : PlainsGrassCells)
    {
        if (auto* Cell = Pair.Value.Get())
            Cell->Destroy();
    }
    PlainsGrassCells.Reset();
    SettledPlainsGrassViews.Reset();
}

void AForestVillageRegion::UpdatePlainsGrassCells()
{
    if (!PlainsGrassGraph || PlainsGrassTiles.X <= 0 || PlainsGrassTiles.Y <= 0 ||
        OccupiedPlainsGrassTiles.Num() != PlainsGrassTiles.X * PlainsGrassTiles.Y || !HasGround())
    {
        return;
    }

    TArray<FVector2D, TInlineAllocator<2>> Views;
#if WITH_EDITOR
    if (GetWorld()->WorldType == EWorldType::Editor)
    {
        if (GEditor && !GEditor->PlayWorld && GCurrentLevelEditingViewportClient &&
            GCurrentLevelEditingViewportClient->IsPerspective() && GCurrentLevelEditingViewportClient->GetWorld() == GetWorld())
        {
            Views.Emplace(GCurrentLevelEditingViewportClient->GetViewLocation());
        }
    }
    else
#endif
    {
        for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
            if (auto* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
                Views.Emplace(PC->PlayerCameraManager->GetCameraLocation());
    }

    if (Views.IsEmpty()) return;
    if (Views == SettledPlainsGrassViews &&
        Algo::AllOf(PlainsGrassCells, [](const auto& Pair) { return Pair.Value.IsValid(); }))
    {
        return;
    }
    SettledPlainsGrassViews.Reset();

    const FVector2D Origin(double(PlainsGrassOriginM.X) * 100.0, double(PlainsGrassOriginM.Y) * 100.0);
    auto DistanceSq = [&Origin](FIntPoint Key, const FVector2D& View)
    {
        const FVector2D Low = Origin + FVector2D(Key.X, Key.Y) * PlainsGrassCellCm;
        const FVector2D Closest(FMath::Clamp(View.X, Low.X, Low.X + PlainsGrassCellCm),
                                FMath::Clamp(View.Y, Low.Y, Low.Y + PlainsGrassCellCm));
        return FVector2D::DistSquared(Closest, View);
    };

    int32 InFlight = 0;
    for (auto It = PlainsGrassCells.CreateIterator(); It; ++It)
    {
        auto* Cell = It.Value().Get();
        if (!Cell || !Views.ContainsByPredicate([&](const FVector2D& V) { return DistanceSq(It.Key(), V) < FMath::Square(10200.0); }))
        {
            if (Cell) Cell->Destroy();
            It.RemoveCurrent();
        }
        else if (Cell->PCG->IsGenerating())
        {
            ++InFlight;
        }
    }
    if (InFlight >= 4) return;

    FIntPoint Best(-1, -1);
    double BestDist = FMath::Square(8800.0);
    for (const auto& View : Views)
    {
        const int32 CX = FMath::FloorToInt((View.X - Origin.X) / PlainsGrassCellCm);
        const int32 CY = FMath::FloorToInt((View.Y - Origin.Y) / PlainsGrassCellCm);
        for (int32 Y = FMath::Max(0, CY - 6); Y <= FMath::Min(PlainsGrassTiles.Y - 1, CY + 6); ++Y)
        {
            for (int32 X = FMath::Max(0, CX - 6); X <= FMath::Min(PlainsGrassTiles.X - 1, CX + 6); ++X)
            {
                const FIntPoint Key(X, Y);
                if (!OccupiedPlainsGrassTiles[Y * PlainsGrassTiles.X + X] || PlainsGrassCells.Contains(Key)) continue;
                const double D = DistanceSq(Key, View);
                if (D < BestDist)
                {
                    BestDist = D;
                    Best = Key;
                }
            }
        }
    }
    if (Best.X < 0)
    {
        if (!InFlight) SettledPlainsGrassViews = Views;
        return;
    }

    const FVector2D Center = Origin + FVector2D(Best.X + 0.5, Best.Y + 0.5) * PlainsGrassCellCm;
    FActorSpawnParameters P;
    P.Owner = this;
    P.OverrideLevel = GetLevel();
    P.ObjectFlags = RF_Transient | RF_DuplicateTransient | RF_TextExportTransient;
#if WITH_EDITOR
    P.bHideFromSceneOutliner = true;
    P.bTemporaryEditorActor = GetWorld()->WorldType == EWorldType::Editor;
    P.bCreateActorPackage = false;
#endif
    P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Cell = GetWorld()->SpawnActor<AForestPlainsGrassCell>(
        AForestPlainsGrassCell::StaticClass(),
        FVector(Center.X, Center.Y, GroundHeight(Center.X, Center.Y)),
        FRotator::ZeroRotator, P);
    if (!Cell) return;
    Cell->Cell = Best;
    Cell->PCG->SetGraph(PlainsGrassGraph);
    if (Cell->PCG->GenerateLocalGetTaskId(true) == InvalidPCGTaskId)
    {
        Cell->Destroy();
        return;
    }
    PlainsGrassCells.Add(Best, Cell);
}

int32 AForestVillageRegion::WarmPlainsGrassAt(FVector Location, float RadiusCm)
{
#if WITH_EDITOR
    if (!PlainsGrassGraph || PlainsGrassTiles.X <= 0 || PlainsGrassTiles.Y <= 0 ||
        OccupiedPlainsGrassTiles.Num() != PlainsGrassTiles.X * PlainsGrassTiles.Y || !HasGround())
    {
        return 0;
    }
    ReleasePlainsGrassCells();
    const FVector2D View(Location.X, Location.Y);
    const FVector2D Origin(double(PlainsGrassOriginM.X) * 100.0, double(PlainsGrassOriginM.Y) * 100.0);
    const double MaxSq = FMath::Square(double(FMath::Max(1600.f, RadiusCm)));
    const int32 RadCells = FMath::CeilToInt(RadiusCm / float(PlainsGrassCellCm)) + 1;
    const int32 CX = FMath::FloorToInt((View.X - Origin.X) / PlainsGrassCellCm);
    const int32 CY = FMath::FloorToInt((View.Y - Origin.Y) / PlainsGrassCellCm);
    int32 Spawned = 0;

    for (int32 Y = FMath::Max(0, CY - RadCells); Y <= FMath::Min(PlainsGrassTiles.Y - 1, CY + RadCells); ++Y)
    {
        for (int32 X = FMath::Max(0, CX - RadCells); X <= FMath::Min(PlainsGrassTiles.X - 1, CX + RadCells); ++X)
        {
            if (!OccupiedPlainsGrassTiles[Y * PlainsGrassTiles.X + X]) continue;
            const FVector2D Low = Origin + FVector2D(X, Y) * PlainsGrassCellCm;
            const FVector2D Closest(FMath::Clamp(View.X, Low.X, Low.X + PlainsGrassCellCm),
                                    FMath::Clamp(View.Y, Low.Y, Low.Y + PlainsGrassCellCm));
            if (FVector2D::DistSquared(Closest, View) > MaxSq) continue;

            const FVector2D Center = Low + FVector2D(PlainsGrassCellCm * 0.5, PlainsGrassCellCm * 0.5);
            FActorSpawnParameters P;
            P.Owner = this;
            P.OverrideLevel = GetLevel();
            P.ObjectFlags = RF_Transient | RF_DuplicateTransient | RF_TextExportTransient;
            P.bHideFromSceneOutliner = true;
            P.bTemporaryEditorActor = true;
            P.bCreateActorPackage = false;
            P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
            auto* Cell = GetWorld()->SpawnActor<AForestPlainsGrassCell>(
                AForestPlainsGrassCell::StaticClass(),
                FVector(Center.X, Center.Y, GroundHeight(Center.X, Center.Y)),
                FRotator::ZeroRotator, P);
            if (!Cell) continue;
            Cell->Cell = FIntPoint(X, Y);
            Cell->PCG->SetGraph(PlainsGrassGraph);
            if (Cell->PCG->GenerateLocalGetTaskId(true) == InvalidPCGTaskId)
            {
                Cell->Destroy();
                continue;
            }
            PlainsGrassCells.Add(FIntPoint(X, Y), Cell);
            ++Spawned;
        }
    }

    UWorld* World = GetWorld();
    const double Deadline = FPlatformTime::Seconds() + 30.0;
    while (FPlatformTime::Seconds() < Deadline)
    {
        bool bAny = false;
        for (const auto& Pair : PlainsGrassCells)
        {
            if (auto* Cell = Pair.Value.Get(); Cell && Cell->PCG->IsGenerating())
            {
                bAny = true;
                break;
            }
        }
        if (!bAny) break;
        FWorldPartitionHelpers::FakeEngineTick(World);
        FPlatformProcess::Sleep(0.004f);
    }
    return Spawned;
#else
    return 0;
#endif
}

bool AForestVillageRegion::InstallPlainsGrassCover(const FString& MaskFile, const TArray<UStaticMesh*>& Meshes,
    const TArray<UMaterialInterface*>& Materials, int32 OriginXM, int32 OriginYM, int32 TilesX, int32 TilesY)
{
#if WITH_EDITOR
    if (Meshes.Num() != PlainsGrassNumSlots || TilesX <= 0 || TilesY <= 0) return false;
    TArray<uint8> Mask;
    const int64 Expected = int64(TilesX) * int64(TilesY) * int64(PlainsGrassPerTile);
    if (!FFileHelper::LoadFileToArray(Mask, *MaskFile) || Mask.Num() != Expected)
    {
        UE_LOG(LogTemp, Error, TEXT("InstallPlainsGrassCover: mask size %d != %lld"), Mask.Num(), Expected);
        return false;
    }

    TArray<uint8> Occupied;
    Occupied.Init(0, TilesX * TilesY);
    int32 ActiveTiles = 0;
    for (int32 T = 0; T < TilesX * TilesY; ++T)
    {
        const int32 Base = T * PlainsGrassPerTile;
        for (int32 K = 0; K < PlainsGrassPerTile; ++K)
        {
            const uint8 S = Mask[Base + K] & 15u;
            if (S != 0 && S <= PlainsGrassNumSlots)
            {
                Occupied[T] = 1;
                ++ActiveTiles;
                break;
            }
        }
    }

    const FString Path = TEXT("/Game/ForestPathStudy/VillageRegion/Plains/PCG_PlainsGrassNear");
    UPackage* Package = CreatePackage(*Path);
    Package->FullyLoad();
    auto* Graph = FindObject<UPCGGraph>(Package, TEXT("PCG_PlainsGrassNear"));
    if (!Graph)
    {
        Graph = NewObject<UPCGGraph>(Package, TEXT("PCG_PlainsGrassNear"), RF_Public | RF_Standalone | RF_Transactional);
        FAssetRegistryModule::AssetCreated(Graph);
    }
    TArray<UPCGNode*> Old;
    for (auto* N : Graph->GetNodes()) Old.Add(N);
    Graph->RemoveNodes(Old);
    Graph->RemoveEdge(Graph->GetInputNode(), TEXT("In"), Graph->GetOutputNode(), TEXT("Out"));

    UPlainsGrassSitesSettings* SourceSettings = nullptr;
    auto* Source = Graph->AddNodeOfType(SourceSettings);
    UPCGMergeSettings* MergeSettings = nullptr;
    auto* Merge = Graph->AddNodeOfType(MergeSettings);
    Merge->SetNodePosition(760, 260);
    Graph->GetOutputNode()->SetNodePosition(1040, 260);
    if (!Graph->AddEdge(Merge, TEXT("Out"), Graph->GetOutputNode(), TEXT("Out"))) return false;

    static constexpr int32 StartCull[PlainsGrassNumSlots] = {
        5400, 5600, 4200, 6400,
        4400, 3400, 3400, 3800, 3200, 4000, 4400, 4200, 3200, 3000, 4200
    };
    static constexpr int32 EndCull[PlainsGrassNumSlots] = {
        7800, 8200, 6200, 8800,
        6600, 5200, 5200, 5600, 5000, 5800, 6600, 6400, 5000, 4800, 6200
    };
    static constexpr int32 WpoCap[PlainsGrassNumSlots] = {
        3600, 3600, 3000, 3600,
        1400, 1400, 1400, 1400, 1400, 1400, 1400, 1400, 1400, 1400, 1400
    };

    TArray<FVector2f> Rest;
    Rest.Reserve(PlainsGrassNumSlots);
    for (int32 I = 0; I < PlainsGrassNumSlots; ++I)
    {
        UStaticMesh* Mesh = Meshes[I];
        if (!Mesh) return false;
        const FBox Box = Mesh->GetBoundingBox();
        const float Low = float(Box.Min.Z + Mesh->GetNegativeBoundsExtension().Z);
        const float Span = FMath::Max(1.f, float(Box.Max.Z - Mesh->GetPositiveBoundsExtension().Z) - Low);
        Rest.Emplace(Low, Span);

        UPCGStaticMeshSpawnerSettings* Spawn = nullptr;
        auto* Node = Graph->AddNodeOfType(Spawn);
        Spawn->SetMeshSelectorType(UPCGMeshSelectorWeighted::StaticClass());
        auto* Selector = CastChecked<UPCGMeshSelectorWeighted>(Spawn->MeshSelectorParameters);
        Selector->MeshEntries.Reset();
        auto& D = Selector->MeshEntries.Emplace_GetRef(TSoftObjectPtr<UStaticMesh>(Mesh), 1).Descriptor;
        D.ComponentClass = UHierarchicalInstancedStaticMeshComponent::StaticClass();
        D.Mobility = EComponentMobility::Static;
        D.InstanceStartCullDistance = StartCull[I];
        D.InstanceEndCullDistance = EndCull[I];
        D.WorldPositionOffsetDisableDistance = WpoCap[I];
        if (Materials.IsValidIndex(I) && Materials[I])
            D.OverrideMaterials.Add(Materials[I]);
        D.bUseDefaultCollision = false;
        D.BodyInstance.SetCollisionProfileName(TEXT("NoCollision"));
        D.bCanEverAffectNavigation = false;
        D.bCastShadow = false;
        D.bVisibleInRayTracing = false;
        D.bAffectDistanceFieldLighting = false;
        D.bAffectDynamicIndirectLighting = false;
        D.bReceivesDecals = false;
        D.bEnableDensityScaling = true;
        Node->SetNodePosition(340, I * 150);
        Node->SetNodeTitle(PlainsGrassPins[I]);
        if (!Graph->AddEdge(Source, PlainsGrassPins[I], Node, TEXT("In")) ||
            !Graph->AddEdge(Node, TEXT("Out"), Merge, TEXT("In")))
        {
            return false;
        }
    }

    Package->MarkPackageDirty();
    FSavePackageArgs Save;
    Save.TopLevelFlags = RF_Standalone | RF_Public;
    if (!UPackage::SavePackage(Package, Graph, *FPackageName::LongPackageNameToFilename(Path, FPackageName::GetAssetPackageExtension()), Save))
    {
        return false;
    }

    ReleasePlainsGrassCells();
    Modify();
    PlainsGrassGraph = Graph;
    PlainsGrassOriginM = FIntPoint(OriginXM, OriginYM);
    PlainsGrassTiles = FIntPoint(TilesX, TilesY);
    PlainsGrassRestZ = MoveTemp(Rest);
    PlainsGrassMask = MoveTemp(Mask);
    OccupiedPlainsGrassTiles = MoveTemp(Occupied);
    MarkPackageDirty();

    UE_LOG(LogTemp, Display, TEXT("INSTALL_PLAINS_GRASS OK: origin=(%d,%d) tiles=%dx%d active=%d"),
        OriginXM, OriginYM, TilesX, TilesY, ActiveTiles);
    return true;
#else
    return false;
#endif
}

bool AForestVillageRegion::InstallPlainsTerrain(const FString& Directory, UMaterialInterface* Material)
{
#if WITH_EDITOR
    if (!Material) return false;
    TArray<uint8> Bytes;
    const FString FilePath = Directory / TEXT("plains.bin");
    if (!FFileHelper::LoadFileToArray(Bytes, *FilePath) || Bytes.Num() < int32(sizeof(FPlainsFileHeader)))
    {
        UE_LOG(LogTemp, Error, TEXT("InstallPlainsTerrain: failed reading %s"), *FilePath);
        return false;
    }

    FPlainsFileHeader Hdr;
    FMemory::Memcpy(&Hdr, Bytes.GetData(), sizeof(Hdr));
    if (FMemory::Memcmp(Hdr.Magic, "FPL1", 4) != 0 || Hdr.Version != 1 ||
        Hdr.SizeXM <= 0 || Hdr.SizeYM <= 0 || (Hdr.SizeXM % 128) != 0 || (Hdr.SizeYM % 128) != 0 ||
        Hdr.StepM <= 0 || Hdr.GridW != Hdr.SizeXM / Hdr.StepM + 1 || Hdr.GridH != Hdr.SizeYM / Hdr.StepM + 1)
    {
        UE_LOG(LogTemp, Error, TEXT("InstallPlainsTerrain: bad header in %s"), *FilePath);
        return false;
    }

    const int64 Cells = int64(Hdr.GridW) * int64(Hdr.GridH);
    const int64 ExpectedBytes = int64(sizeof(Hdr)) + Cells * 2 + Cells + Cells;
    if (Bytes.Num() != ExpectedBytes)
    {
        UE_LOG(LogTemp, Error, TEXT("InstallPlainsTerrain: size mismatch %d != %lld"), Bytes.Num(), ExpectedBytes);
        return false;
    }

    Modify();
    PlainsOriginM = FIntPoint(Hdr.OriginXM, Hdr.OriginYM);
    PlainsSizeM = FIntPoint(Hdr.SizeXM, Hdr.SizeYM);
    PlainsStepM = Hdr.StepM;
    PlainsGridW = Hdr.GridW;
    PlainsGridH = Hdr.GridH;
    PlainsLabelXYCm = FVector2D(Hdr.LabelXCm, Hdr.LabelYCm);
    PlainsSurface = Material;

    const uint8* Ptr = Bytes.GetData() + sizeof(Hdr);
    PlainsHeightCm.SetNumUninitialized(int32(Cells));
    FMemory::Memcpy(PlainsHeightCm.GetData(), Ptr, int32(Cells * 2));
    Ptr += Cells * 2;
    PlainsRoadPaint.SetNumUninitialized(int32(Cells));
    FMemory::Memcpy(PlainsRoadPaint.GetData(), Ptr, int32(Cells));
    Ptr += Cells;
    PlainsOpenMask.SetNumUninitialized(int32(Cells));
    FMemory::Memcpy(PlainsOpenMask.GetData(), Ptr, int32(Cells));

    const int32 TilesX = PlainsSizeM.X / 128;
    const int32 TilesY = PlainsSizeM.Y / 128;
    const int32 QuadsPerTile = 128 / PlainsStepM;

    for (int32 TY = 0; TY < TilesY; ++TY)
    {
        for (int32 TX = 0; TX < TilesX; ++TX)
        {
            const int32 I0 = TX * QuadsPerTile;
            const int32 J0 = TY * QuadsPerTile;
            const int32 TileOrigXM = PlainsOriginM.X + TX * 128;
            const int32 TileOrigYM = PlainsOriginM.Y + TY * 128;

            FMeshDescription Desc;
            FStaticMeshAttributes Attr(Desc);
            Attr.Register();
            auto Positions = Attr.GetVertexPositions();
            auto Normals = Attr.GetVertexInstanceNormals();
            auto UVs = Attr.GetVertexInstanceUVs();
            UVs.SetNumChannels(5);
            const FPolygonGroupID Group = Desc.CreatePolygonGroup();
            Attr.GetPolygonGroupMaterialSlotNames()[Group] = TEXT("Ground");

            TMap<int32, FVertexInstanceID> Verts;
            Verts.Reserve((QuadsPerTile + 1) * (QuadsPerTile + 1));

            auto GetVert = [&](int32 I, int32 J)
            {
                const int32 Id = J * PlainsGridW + I;
                if (const auto* Old = Verts.Find(Id)) return *Old;
                const FVertexID V = Desc.CreateVertex();
                const int32 MX = PlainsOriginM.X + I * PlainsStepM;
                const int32 MY = PlainsOriginM.Y + J * PlainsStepM;
                const float Z = float(PlainsHeightCm[Id]);
                Positions[V] = FVector3f(float((I - I0) * PlainsStepM * 100), float((J - J0) * PlainsStepM * 100), Z);
                const FVertexInstanceID VI = Desc.CreateVertexInstance(V);

                const int32 IL = FMath::Max(0, I - 1);
                const int32 IR = FMath::Min(PlainsGridW - 1, I + 1);
                const int32 JU = FMath::Min(PlainsGridH - 1, J + 1);
                const float ZL = float(PlainsHeightCm[J * PlainsGridW + IL]);
                const float ZR = float(PlainsHeightCm[J * PlainsGridW + IR]);
                const float ZU = float(PlainsHeightCm[JU * PlainsGridW + I]);
                // Keep exact C1 continuous lighting normal right across the Y=704m seam!
                const float ZD = (J > 0)
                    ? float(PlainsHeightCm[(J - 1) * PlainsGridW + I])
                    : float(GroundHeight(double(MX) * 100.0, double(MY - PlainsStepM) * 100.0));
                const float SpanX = float((IR - IL) * PlainsStepM * 100);
                const float SpanY = float(((J > 0 ? (JU - (J - 1)) : (JU + 1))) * PlainsStepM * 100);
                Normals[VI] = FVector3f(-(ZR - ZL) / FMath::Max(1.f, SpanX),
                                        -(ZU - ZD) / FMath::Max(1.f, SpanY), 1.f).GetSafeNormal();

                // Match ForestVillageRegion's exact 5-channel MI_ForestTilePacked UV layout so
                // M_PlainsMeadowTile (cloned from M_ForestReferenceMesh) runs 100% identical MF_TrailDirt R48 Forest Road!
                UVs.Set(VI, 0, FVector2f(float(MX + 252), float(MY + 252)));
                UVs.Set(VI, 1, FVector2f(float(MX + 252), (Z - 100.f) / 10.f));
                UVs.Set(VI, 2, FVector2f(float(MY + 252), (Z - 100.f) / 10.f));
                const FVector2f PV(float(PlainsRoadPaint[Id]) / 255.f, 0.f);
                UVs.Set(VI, 3, PV);
                UVs.Set(VI, 4, PV);
                Verts.Add(Id, VI);
                return VI;
            };

            auto SealPlainsEdge = [&](FVertexInstanceID P, FVertexInstanceID Q, FVector3f OutP, FVector3f OutQ)
            {
                // Tangent-plane-parallel outward overlap apron (75cm wide, -4cm beneath neighbor's tangent plane):
                // zero 90-deg vertical drop so Nanite's DAG simplifier never pulls tile borders downward into black creases!
                auto MakePt = [&](FVertexInstanceID Top, FVector3f OutXY, float ExtraDrop)
                {
                    const auto V = Desc.CreateVertex();
                    const FVector3f N = Normals[Top];
                    const float SlopeZ = -(N.X * OutXY.X + N.Y * OutXY.Y) / FMath::Max(0.25f, N.Z);
                    const float DropZ = FMath::Min(ExtraDrop, SlopeZ + ExtraDrop);
                    Positions[V] = Positions[Desc.GetVertexInstanceVertex(Top)] + FVector3f(OutXY.X, OutXY.Y, DropZ);
                    const auto VI = Desc.CreateVertexInstance(V);
                    Normals[VI] = N;
                    for (int32 Ch = 0; Ch < 5; ++Ch) UVs.Set(VI, Ch, UVs.Get(Top, Ch));
                    return VI;
                };
                const auto U1 = MakePt(P, OutP, -3.5f);
                const auto V1 = MakePt(Q, OutQ, -3.5f);
                const FVertexInstanceID S0[] = { P, U1, Q }, S1[] = { Q, U1, V1 };
                Desc.CreateTriangle(Group, MakeArrayView(S0));
                Desc.CreateTriangle(Group, MakeArrayView(S1));
            };

            for (int32 J = J0; J < J0 + QuadsPerTile; ++J)
            {
                for (int32 I = I0; I < I0 + QuadsPerTile; ++I)
                {
                    const auto A = GetVert(I, J);
                    const auto B = GetVert(I + 1, J);
                    const auto C = GetVert(I, J + 1);
                    const auto D = GetVert(I + 1, J + 1);
                    const FVertexInstanceID T0[] = { A, D, B };
                    const FVertexInstanceID T1[] = { A, C, D };
                    Desc.CreateTriangle(Group, MakeArrayView(T0));
                    Desc.CreateTriangle(Group, MakeArrayView(T1));
                    if (I == I0)
                        SealPlainsEdge(A, C, FVector3f(-120.f, J == J0 ? -120.f : 0.f, 0.f), FVector3f(-120.f, J + 1 == J0 + QuadsPerTile ? 120.f : 0.f, 0.f));
                    if (I + 1 == I0 + QuadsPerTile)
                        SealPlainsEdge(D, B, FVector3f(120.f, J + 1 == J0 + QuadsPerTile ? 120.f : 0.f, 0.f), FVector3f(120.f, J == J0 ? -120.f : 0.f, 0.f));
                    if (J == J0)
                        SealPlainsEdge(B, A, FVector3f(I + 1 == I0 + QuadsPerTile ? 120.f : 0.f, -120.f, 0.f), FVector3f(I == I0 ? -120.f : 0.f, -120.f, 0.f));
                    if (J + 1 == J0 + QuadsPerTile)
                        SealPlainsEdge(C, D, FVector3f(I == I0 ? -120.f : 0.f, 120.f, 0.f), FVector3f(I + 1 == I0 + QuadsPerTile ? 120.f : 0.f, 120.f, 0.f));
                }
            }

            const FString Name = FString::Printf(TEXT("SM_PlainsGround_%02d_%02d"), TX, TY);
            const FString Path = TEXT("/Game/ForestPathStudy/VillageRegion/Plains/Terrain/") + Name;
            UPackage* Pkg = CreatePackage(*Path);
            Pkg->FullyLoad();
            auto* Mesh = FindObject<UStaticMesh>(Pkg, *Name);
            if (!Mesh) Mesh = NewObject<UStaticMesh>(Pkg, *Name, RF_Public | RF_Standalone);
            Mesh->Modify();
            Mesh->GetStaticMaterials().Reset();
            Mesh->GetStaticMaterials().Emplace(Material, TEXT("Ground"));
            if (!Mesh->GetNumSourceModels()) Mesh->AddSourceModel();
            FStaticMeshSourceModel& Src = Mesh->GetSourceModel(0);
            Src.BuildSettings.bGenerateLightmapUVs = false;
            Src.BuildSettings.bRecomputeNormals = false;
            Src.BuildSettings.bRecomputeTangents = true;
            Src.BuildSettings.bUseFullPrecisionUVs = true;
            Mesh->CreateMeshDescription(0, MoveTemp(Desc));
            Mesh->CommitMeshDescription(0);
            Mesh->CreateBodySetup();
            Mesh->GetBodySetup()->CollisionTraceFlag = CTF_UseComplexAsSimple;
            Mesh->GetNaniteSettings().bEnabled = false;
            Mesh->Build(false);
            FStaticMeshCompilingManager::Get().FinishCompilation({ Mesh });
            FAssetRegistryModule::AssetCreated(Mesh);
            Pkg->MarkPackageDirty();
            FSavePackageArgs SaveArgs;
            SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
            if (!UPackage::SavePackage(Pkg, Mesh, *FPackageName::LongPackageNameToFilename(Path, FPackageName::GetAssetPackageExtension()), SaveArgs))
            {
                return false;
            }

            auto* Comp = FindObject<UStaticMeshComponent>(this, *Name);
            if (!Comp)
            {
                Comp = NewObject<UStaticMeshComponent>(this, *Name, RF_Transactional);
                AddInstanceComponent(Comp);
                Comp->SetupAttachment(GetRootComponent());
                Comp->SetMobility(EComponentMobility::Static);
                Comp->RegisterComponent();
            }
            Comp->SetRelativeLocation(FVector(double(TileOrigXM) * 100.0, double(TileOrigYM) * 100.0, 0.0));
            Comp->SetStaticMesh(Mesh);
            Comp->SetMaterial(0, Material);
            Comp->SetCollisionProfileName(TEXT("BlockAll"));
            Comp->ComponentTags.AddUnique(TEXT("HillsGround"));
            Comp->ComponentTags.AddUnique(TEXT("PlainsGround"));
        }
    }

    MarkPackageDirty();
    UE_LOG(LogTemp, Display, TEXT("INSTALL_PLAINS_TERRAIN OK: origin=(%d,%d) size=%dx%dm step=%dm tiles=%dx%d"),
        PlainsOriginM.X, PlainsOriginM.Y, PlainsSizeM.X, PlainsSizeM.Y, PlainsStepM, TilesX, TilesY);
    return true;
#else
    return false;
#endif
}

bool AForestVillageRegion::SamplePlainsPond(double X, double Y, FForestRiverLakeSample& Out) const
{
    Out = FForestRiverLakeSample();
    if (!HasPlainsPonds()) return false;
    const double XM = X * 0.01;
    const double YM = Y * 0.01;
    if (XM < double(PlainsOriginM.X) || XM > double(PlainsOriginM.X + PlainsSizeM.X) ||
        YM < double(PlainsOriginM.Y) || YM > double(PlainsOriginM.Y + PlainsSizeM.Y))
    {
        return false;
    }

    const double GX = FMath::Clamp((XM - double(PlainsOriginM.X)) / double(FMath::Max(1, PlainsStepM)), 0., double(PlainsGridW - 1));
    const double GY = FMath::Clamp((YM - double(PlainsOriginM.Y)) / double(FMath::Max(1, PlainsStepM)), 0., double(PlainsGridH - 1));
    const int32 I0 = FMath::Clamp(FMath::FloorToInt(GX), 0, PlainsGridW - 2);
    const int32 J0 = FMath::Clamp(FMath::FloorToInt(GY), 0, PlainsGridH - 2);
    const double U = GX - double(I0);
    const double V = GY - double(J0);

    const int32 Id00 = J0 * PlainsGridW + I0;
    const int32 Id10 = Id00 + 1;
    const int32 Id01 = Id00 + PlainsGridW;
    const int32 Id11 = Id01 + 1;

    const int32 Nearest = FMath::Clamp(FMath::RoundToInt(GY), 0, PlainsGridH - 1) * PlainsGridW
        + FMath::Clamp(FMath::RoundToInt(GX), 0, PlainsGridW - 1);
    const uint8 Fl = PlainsPondFlags.IsValidIndex(Nearest) ? PlainsPondFlags[Nearest] : 0;

    auto Bilerp = [U, V](double A, double B, double C, double D)
    {
        return (A * (1. - U) + B * U) * (1. - V) + (C * (1. - U) + D * U) * V;
    };

    const double Depth = Bilerp(PlainsPondDepthCm[Id00], PlainsPondDepthCm[Id10], PlainsPondDepthCm[Id01], PlainsPondDepthCm[Id11]);
    if (Depth <= 1.0 && (Fl & 8u) == 0) return false;
    // Choose a valid wet corner for WaterZ so flat pond level never dips near shoreline dry zeros
    double WaterZ = double(PlainsPondWaterZCm[Nearest]);
    if (PlainsPondDepthCm[Nearest] <= 0)
    {
        const int32 Ids[4] = { Id00, Id10, Id01, Id11 };
        for (int32 Id : Ids)
        {
            if (PlainsPondDepthCm[Id] > 0) { WaterZ = double(PlainsPondWaterZCm[Id]); break; }
        }
    }
    const double ExactDepth = WaterZ - GroundHeight(X, Y);
    if (ExactDepth <= 1.0) return false;

    Out.WaterZCm = WaterZ;
    Out.DepthCm = ExactDepth;
    Out.bWet = true;
    Out.bIsLake = true;
    Out.bDeepBarrier = false;
    Out.FlowDir = FVector2D(0.0, 0.0);
    Out.SpeedCmS = 2.0f;
    return true;
}

bool AForestVillageRegion::InstallPlainsPonds(const FString& Directory, UMaterialInterface* WaterMaterial)
{
#if WITH_EDITOR
    if (!HasPlains()) return false;
    TArray<uint8> Bytes;
    const FString FilePath = Directory / TEXT("plains-ponds.bin");
    if (!FFileHelper::LoadFileToArray(Bytes, *FilePath) || Bytes.Num() < int32(sizeof(FPlainsPondsFileHeader)))
    {
        UE_LOG(LogTemp, Error, TEXT("InstallPlainsPonds: failed reading %s"), *FilePath);
        return false;
    }

    FPlainsPondsFileHeader Hdr;
    FMemory::Memcpy(&Hdr, Bytes.GetData(), sizeof(Hdr));
    if (FMemory::Memcmp(Hdr.Magic, "FPP1", 4) != 0 || Hdr.Version != 1 ||
        Hdr.GridW != PlainsGridW || Hdr.GridH != PlainsGridH)
    {
        UE_LOG(LogTemp, Error, TEXT("InstallPlainsPonds: bad header in %s"), *FilePath);
        return false;
    }

    const int64 Cells = int64(Hdr.GridW) * int64(Hdr.GridH);
    const int64 ExpectedBytes = int64(sizeof(Hdr)) + Cells * 2 + Cells * 2 + Cells + int64(Hdr.NumAudio) * int64(sizeof(FVector3f));
    if (Bytes.Num() != ExpectedBytes)
    {
        UE_LOG(LogTemp, Error, TEXT("InstallPlainsPonds: size mismatch %d != %lld"), Bytes.Num(), ExpectedBytes);
        return false;
    }

    Modify();
    PlainsPondLabelXYCm = FVector2D(Hdr.LabelXCm, Hdr.LabelYCm);
    const uint8* Ptr = Bytes.GetData() + sizeof(Hdr);
    PlainsPondWaterZCm.SetNumUninitialized(int32(Cells));
    FMemory::Memcpy(PlainsPondWaterZCm.GetData(), Ptr, int32(Cells * 2));
    Ptr += Cells * 2;
    PlainsPondDepthCm.SetNumUninitialized(int32(Cells));
    FMemory::Memcpy(PlainsPondDepthCm.GetData(), Ptr, int32(Cells * 2));
    Ptr += Cells * 2;
    PlainsPondFlags.SetNumUninitialized(int32(Cells));
    FMemory::Memcpy(PlainsPondFlags.GetData(), Ptr, int32(Cells));
    Ptr += Cells;
    PlainsPondAudioPoints.SetNumUninitialized(int32(Hdr.NumAudio));
    if (Hdr.NumAudio > 0)
        FMemory::Memcpy(PlainsPondAudioPoints.GetData(), Ptr, int32(Hdr.NumAudio) * sizeof(FVector3f));

    // Bake crisp water surface mesh (SM_PlainsPondsWater) with 1-cell shoreline dilation so edges tuck cleanly under banks!
    const int32 W = PlainsGridW, H = PlainsGridH;
    TArray<uint8> WetDilated;
    WetDilated.Init(0, W * H);
    TArray<int16> DilatedWaterZ = PlainsPondWaterZCm;
    for (int32 J = 0; J < H; ++J)
    {
        for (int32 I = 0; I < W; ++I)
        {
            const int32 Id = J * W + I;
            if ((PlainsPondFlags[Id] & 8u) != 0 && PlainsPondDepthCm[Id] > 0)
            {
                const int16 WZ = PlainsPondWaterZCm[Id];
                for (int32 DJ = -1; DJ <= 1; ++DJ)
                    for (int32 DI = -1; DI <= 1; ++DI)
                    {
                        const int32 NI = I + DI, NJ = J + DJ;
                        if (NI >= 0 && NI < W && NJ >= 0 && NJ < H)
                        {
                            const int32 NId = NJ * W + NI;
                            WetDilated[NId] = 1;
                            if (PlainsPondDepthCm[NId] <= 0) DilatedWaterZ[NId] = WZ;
                        }
                    }
            }
        }
    }

    FMeshDescription WaterDesc;
    FStaticMeshAttributes WAttr(WaterDesc);
    WAttr.Register();
    auto WPos = WAttr.GetVertexPositions();
    auto WNorm = WAttr.GetVertexInstanceNormals();
    auto WUV = WAttr.GetVertexInstanceUVs();
    WUV.SetNumChannels(1);
    auto WCol = WAttr.GetVertexInstanceColors();
    const FPolygonGroupID WGroup = WaterDesc.CreatePolygonGroup();
    WAttr.GetPolygonGroupMaterialSlotNames()[WGroup] = TEXT("Main");

    TMap<int32, FVertexInstanceID> WaterVerts;
    auto GetWaterVert = [&](int32 I, int32 J)
    {
        const int32 Id = J * W + I;
        if (const auto* Old = WaterVerts.Find(Id)) return *Old;
        const FVertexID V = WaterDesc.CreateVertex();
        const float WXCm = float((PlainsOriginM.X + I * PlainsStepM) * 100);
        const float WYCm = float((PlainsOriginM.Y + J * PlainsStepM) * 100);
        const float WZCm = float(DilatedWaterZ[Id]);
        WPos[V] = FVector3f(WXCm, WYCm, WZCm);
        const FVertexInstanceID VI = WaterDesc.CreateVertexInstance(V);
        WNorm[VI] = FVector3f::UpVector;
        WUV.Set(VI, 0, FVector2f(float(PlainsOriginM.X + I * PlainsStepM) * 0.25f, float(PlainsOriginM.Y + J * PlainsStepM) * 0.25f));
        // Match M_RiverPilot vertex-color contract (calm mirror pond shimmer: Flow=(0,0), Speed~0.03, Depth/100)
        const float DepthN = FMath::Clamp(float(FMath::Max<int32>(0, PlainsPondDepthCm[Id])) / 100.f, 0.f, 1.f);
        WCol[VI] = FVector4f(0.5f, 0.5f, 0.035f, DepthN);
        WaterVerts.Add(Id, VI);
        return VI;
    };

    int32 WaterTris = 0;
    for (int32 J = 0; J < H - 1; ++J)
    {
        for (int32 I = 0; I < W - 1; ++I)
        {
            if (!WetDilated[J * W + I] && !WetDilated[J * W + I + 1] &&
                !WetDilated[(J + 1) * W + I] && !WetDilated[(J + 1) * W + I + 1]) continue;
            const auto A = GetWaterVert(I, J);
            const auto B = GetWaterVert(I + 1, J);
            const auto C = GetWaterVert(I, J + 1);
            const auto D = GetWaterVert(I + 1, J + 1);
            const FVertexInstanceID T0[] = { A, D, B };
            const FVertexInstanceID T1[] = { A, C, D };
            WaterDesc.CreateTriangle(WGroup, MakeArrayView(T0));
            WaterDesc.CreateTriangle(WGroup, MakeArrayView(T1));
            WaterTris += 2;
        }
    }

    UMaterialInterface* ResolvedMat = WaterMaterial
        ? WaterMaterial
        : LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Fluids/RiverPilot20260923/M_RiverPilot.M_RiverPilot"));
    const FString Path = TEXT("/Game/ForestPathStudy/VillageRegion/Plains/SM_PlainsPondsWater");
    UPackage* Pkg = CreatePackage(*Path);
    Pkg->FullyLoad();
    auto* Mesh = FindObject<UStaticMesh>(Pkg, TEXT("SM_PlainsPondsWater"));
    if (!Mesh) Mesh = NewObject<UStaticMesh>(Pkg, TEXT("SM_PlainsPondsWater"), RF_Public | RF_Standalone);
    Mesh->Modify();
    Mesh->GetStaticMaterials().Reset();
    if (ResolvedMat) Mesh->GetStaticMaterials().Emplace(ResolvedMat, TEXT("Main"));
    if (!Mesh->GetNumSourceModels()) Mesh->AddSourceModel();
    FStaticMeshSourceModel& Src = Mesh->GetSourceModel(0);
    Src.BuildSettings.bGenerateLightmapUVs = false;
    Src.BuildSettings.bRecomputeNormals = false;
    Src.BuildSettings.bRecomputeTangents = true;
    Src.BuildSettings.bUseFullPrecisionUVs = true;
    Mesh->CreateMeshDescription(0, MoveTemp(WaterDesc));
    Mesh->CommitMeshDescription(0);
    Mesh->CreateBodySetup();
    Mesh->GetNaniteSettings().bEnabled = false;
    Mesh->Build(false);
    FStaticMeshCompilingManager::Get().FinishCompilation({ Mesh });
    FAssetRegistryModule::AssetCreated(Mesh);
    Pkg->MarkPackageDirty();
    FSavePackageArgs SaveArgs;
    SaveArgs.TopLevelFlags = RF_Public | RF_Standalone;
    if (!UPackage::SavePackage(Pkg, Mesh, *FPackageName::LongPackageNameToFilename(Path, FPackageName::GetAssetPackageExtension()), SaveArgs))
    {
        return false;
    }

    auto* Comp = FindObject<UStaticMeshComponent>(this, TEXT("PlainsPondsWater"));
    if (!Comp)
    {
        Comp = NewObject<UStaticMeshComponent>(this, TEXT("PlainsPondsWater"), RF_Transactional);
        AddInstanceComponent(Comp);
        Comp->SetupAttachment(GetRootComponent());
        Comp->SetMobility(EComponentMobility::Static);
        Comp->RegisterComponent();
    }
    Comp->SetRelativeLocation(FVector::ZeroVector);
    Comp->SetStaticMesh(Mesh);
    if (ResolvedMat) Comp->SetMaterial(0, ResolvedMat);
    Comp->SetCollisionProfileName(TEXT("NoCollision"));
    Comp->SetGenerateOverlapEvents(false);
    Comp->SetCanEverAffectNavigation(false);
    Comp->SetCastShadow(false);
    Comp->bVisibleInRayTracing = false;
    Comp->ComponentTags.AddUnique(TEXT("PlainsPondsWater"));

    MarkPackageDirty();
    UE_LOG(LogTemp, Display, TEXT("INSTALL_PLAINS_PONDS OK: waterTris=%d audioPts=%d"), WaterTris, PlainsPondAudioPoints.Num());
    return true;
#else
    return false;
#endif
}
