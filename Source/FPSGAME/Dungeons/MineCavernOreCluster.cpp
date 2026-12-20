#include "MineCavernOreCluster.h"
#include "../Production/ProductionHarvestSubsystem.h"
#include "../Production/ProductionOreRocks.h"
#include "../Production/ProductionResource.h"
#include "../Production/ProductionTreeHealth.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Net/UnrealNetwork.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    // 2026-12-20: White Cliffs Quarry Cavern spawns:
    //   1) Blue Crystal rooms (M18/M20/M22/M24/M26/T1/T5): harvestable magic_crystal_ore veins.
    //   2) Three main cavern halls (R10/R11/R12, 15 QA-verified dry rock alcoves): ONLY iron_ore,
    //      copper_ore, and very low probability silver_ore (strictly NO platinum_ore and NO gold_ore).
    struct FCavernMetalOreAnchor
    {
        FVector LocalPos;
        const TCHAR* ZoneLabel;
    };

    const TArrayView<const FCavernMetalOreAnchor> GetMetalOreAnchorsForRoom(FName RoomCode)
    {
        static const FCavernMetalOreAnchor R10Anchors[] = {
            { FVector(1460.0,   980.0,  -40.0), TEXT("R10_NE_ExcavationAlcove") },
            { FVector(2660.0,  1080.0,  -36.0), TEXT("R10_SE_ExcavationFace") },
            { FVector(1100.0, -1060.0,  -42.0), TEXT("R10_NW_RockCorner") },
            { FVector(2900.0, -1060.0,  -47.0), TEXT("R10_SW_OuterWallCove") },
        };
        static const FCavernMetalOreAnchor R11Anchors[] = {
            { FVector(1600.0,  -690.0, -377.0), TEXT("R11_NW_UnderTerraceCove") },
            { FVector(1600.0,   570.0, -366.0), TEXT("R11_NE_UnderTerraceCove") },
            { FVector(4540.0, -1250.0, -374.0), TEXT("R11_SW_PerimeterAlcove") },
            { FVector(4400.0,  1550.0, -388.0), TEXT("R11_SE_OuterWallAlcove") },
            { FVector(4680.0, -1810.0, -385.0), TEXT("R11_DeepSW_HiddenSeam") },
        };
        static const FCavernMetalOreAnchor R12Anchors[] = {
            { FVector(2100.0, -1080.0,  -62.0), TEXT("R12_NW_OuterCurbPocket") },
            { FVector(2100.0,  1160.0,  -60.0), TEXT("R12_NE_OuterCurbPocket") },
            { FVector(3060.0, -1720.0,  -62.0), TEXT("R12_W_OuterMoatEdge") },
            { FVector(3380.0,  1800.0,  -65.0), TEXT("R12_E_OuterMoatEdge") },
            { FVector(4500.0, -1400.0,  -60.0), TEXT("R12_SW_PerimeterAlcove") },
            { FVector(5780.0,  -760.0,  -62.0), TEXT("R12_DeepSW_CrusherSeam") },
        };
        if (RoomCode == FName(TEXT("R10"))) return MakeArrayView(R10Anchors);
        if (RoomCode == FName(TEXT("R11"))) return MakeArrayView(R11Anchors);
        if (RoomCode == FName(TEXT("R12"))) return MakeArrayView(R12Anchors);
        return {};
    }

    /**
     * Deterministic per-node mineral roll for White Cliffs Quarry Cavern metal veins.
     * Strictly iron_ore / copper_ore / very low probability silver_ore — NEVER platinum_ore or gold_ore.
     *   - R10 (4 spots): Iron 55%, Copper 43%, Silver 2%
     *   - R11 (5 spots): Iron 45%, Copper 50%, Silver 5%
     *   - R12 (6 spots): Iron 38%, Copper 54%, Silver 8%
     * Full-run expectation across 15 veins: ~6.7 Iron, ~7.5 Copper, ~0.8 Silver (~5.4%), 0 Platinum, 0 Gold.
     */
    FString RollCavernMetalOre(FName RoomCode, uint32 NodeSeed)
    {
        FRandomStream Rng(int32(NodeSeed ^ 0x4F524554u));
        const int32 Roll = Rng.RandRange(0, 999);
        int32 IronMax = 550;
        int32 CopperMax = 980;
        if (RoomCode == FName(TEXT("R11")))
        {
            IronMax = 450;
            CopperMax = 950;
        }
        else if (RoomCode == FName(TEXT("R12")))
        {
            IronMax = 380;
            CopperMax = 920;
        }
        if (Roll < IronMax) return TEXT("iron_ore");
        if (Roll < CopperMax) return TEXT("copper_ore");
        return TEXT("silver_ore");
    }

    FVector DampCavernSlopeNormal(const FVector& RawNormal, double FollowWeight, double MaxTiltDeg)
    {
        const FVector Up = RawNormal.GetSafeNormal();
        if (Up.Z <= 0.05) return FVector::UpVector;
        FVector Blended = FMath::Lerp(FVector::UpVector, Up, FollowWeight).GetSafeNormal();
        const double CosMax = FMath::Cos(FMath::DegreesToRadians(MaxTiltDeg));
        if (Blended.Z < CosMax)
        {
            FVector Horiz(Blended.X, Blended.Y, 0.0);
            if (Horiz.Normalize())
            {
                const double SinMax = FMath::Sin(FMath::DegreesToRadians(MaxTiltDeg));
                Blended = FVector(Horiz.X * SinMax, Horiz.Y * SinMax, CosMax).GetSafeNormal();
            }
            else
            {
                Blended = FVector::UpVector;
            }
        }
        return Blended;
    }

    bool IsIgnorableCavernFloorHit(const UPrimitiveComponent* Comp)
    {
        if (!Comp) return true;
        const FString Name = Comp->GetName();
        if (Name.Contains(TEXT("Water")) || Name.Contains(TEXT("Clearwater")) || Name.Contains(TEXT("Puddle")))
        {
            return true;
        }
        if (const auto* SMC = Cast<UStaticMeshComponent>(Comp))
        {
            if (const UStaticMesh* M = SMC->GetStaticMesh())
            {
                const FString MName = M->GetName();
                if (MName.Contains(TEXT("Water")) || MName.Contains(TEXT("Clearwater")))
                {
                    return true;
                }
            }
        }
        return false;
    }

    struct FCavernCrystalCatalogNode
    {
        FString MeshPath;
        TArray<FString> MatOverrides;
        FTransform LocalTransform;
        bool bCastShadow = true;
    };

    /** Cached one-time parse of reachable SM_CAV_OreSpiderCrystal_* nodes per room from mine_cavern_catalog.json. */
    const TMap<FName, TArray<FCavernCrystalCatalogNode>>& GetCachedCrystalNodesByRoom()
    {
        static bool bLoaded = false;
        static TMap<FName, TArray<FCavernCrystalCatalogNode>> Map;
        if (bLoaded) return Map;
        bLoaded = true;

        FString JsonText;
        const FString Path = FPaths::ProjectContentDir() / TEXT("ColdSteelData/mine_cavern_catalog.json");
        if (!FFileHelper::LoadFileToString(JsonText, *Path)) return Map;

        TSharedPtr<FJsonObject> Root;
        if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JsonText), Root) || !Root.IsValid()) return Map;

        auto ParseRoomObj = [](const TSharedPtr<FJsonObject>& RoomObj)
        {
            if (!RoomObj.IsValid()) return;
            FString CodeStr;
            if (!RoomObj->TryGetStringField(TEXT("code"), CodeStr) || CodeStr.IsEmpty()) return;
            const TArray<TSharedPtr<FJsonValue>>* HisArr = nullptr;
            if (!RoomObj->TryGetArrayField(TEXT("his_instances"), HisArr) || !HisArr) return;

            TArray<FCavernCrystalCatalogNode> RoomNodes;
            for (const TSharedPtr<FJsonValue>& Val : *HisArr)
            {
                const TSharedPtr<FJsonObject>* GObj = nullptr;
                if (!Val.IsValid() || !Val->TryGetObject(GObj) || !GObj || !GObj->IsValid()) continue;
                FString MeshPath;
                if (!(*GObj)->TryGetStringField(TEXT("mesh"), MeshPath)) continue;
                if (!AMineCavernOreCluster::IsHarvestableCrystalMeshPath(MeshPath)) continue;

                bool bCastShadow = true;
                (*GObj)->TryGetBoolField(TEXT("cast_shadow"), bCastShadow);
                TArray<FString> MatOv;
                const TArray<TSharedPtr<FJsonValue>>* OvArr = nullptr;
                if ((*GObj)->TryGetArrayField(TEXT("mat_overrides"), OvArr) && OvArr)
                {
                    for (const TSharedPtr<FJsonValue>& MV : *OvArr)
                    {
                        FString MS;
                        if (MV.IsValid() && MV->TryGetString(MS)) MatOv.Add(MoveTemp(MS));
                    }
                }

                const TArray<TSharedPtr<FJsonValue>>* InstArr = nullptr;
                if (!(*GObj)->TryGetArrayField(TEXT("instances"), InstArr) || !InstArr) continue;
                for (const TSharedPtr<FJsonValue>& IV : *InstArr)
                {
                    const TSharedPtr<FJsonObject>* IObj = nullptr;
                    if (!IV.IsValid() || !IV->TryGetObject(IObj) || !IObj || !IObj->IsValid()) continue;
                    auto ReadVec3 = [](const TSharedPtr<FJsonObject>& O, const TCHAR* Key, const FVector& Def) -> FVector
                    {
                        const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
                        if (O->TryGetArrayField(Key, Arr) && Arr && Arr->Num() >= 3)
                        {
                            return FVector((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber(), (*Arr)[2]->AsNumber());
                        }
                        return Def;
                    };
                    const FVector Loc = ReadVec3(*IObj, TEXT("loc"), FVector::ZeroVector);
                    // Only reachable floor / low-wall crystal outcrops become harvestable; high ceiling crystals remain decorative HISM.
                    if (Loc.Z > AMineCavernOreCluster::MaxHarvestableCrystalLocalZ) continue;
                    const FVector RotPyr = ReadVec3(*IObj, TEXT("rot_pyr"), FVector::ZeroVector);
                    const FVector Scale = ReadVec3(*IObj, TEXT("scale"), FVector::OneVector);

                    FCavernCrystalCatalogNode Node;
                    Node.MeshPath = MeshPath;
                    Node.MatOverrides = MatOv;
                    Node.LocalTransform = FTransform(FRotator(RotPyr.X, RotPyr.Y, RotPyr.Z), Loc, Scale);
                    Node.bCastShadow = bCastShadow;
                    RoomNodes.Add(MoveTemp(Node));
                }
            }
            if (!RoomNodes.IsEmpty())
            {
                Map.Add(FName(*CodeStr), MoveTemp(RoomNodes));
            }
        };

        for (const TCHAR* ArrKey : { TEXT("small_rooms"), TEXT("fixed_theme2_pool") })
        {
            const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
            if (Root->TryGetArrayField(ArrKey, Arr) && Arr)
            {
                for (const TSharedPtr<FJsonValue>& V : *Arr)
                {
                    const TSharedPtr<FJsonObject>* O = nullptr;
                    if (V.IsValid() && V->TryGetObject(O) && O) ParseRoomObj(*O);
                }
            }
        }
        for (const TCHAR* SingleKey : { TEXT("fixed_theme1"), TEXT("boss_room"), TEXT("convergence_room") })
        {
            const TSharedPtr<FJsonObject>* O = nullptr;
            if (Root->TryGetObjectField(SingleKey, O) && O) ParseRoomObj(*O);
        }
        return Map;
    }
}

bool AMineCavernOreCluster::IsHarvestableCrystalMeshPath(const FString& MeshPath)
{
    return MeshPath.Contains(TEXT("SM_CAV_OreSpiderCrystal_"));
}

bool AMineCavernOreCluster::RoomHasHarvestableCrystals(FName InRoomCode)
{
    if (InRoomCode.IsNone()) return false;
    const TArray<FCavernCrystalCatalogNode>* Found = GetCachedCrystalNodesByRoom().Find(InRoomCode);
    return Found != nullptr && !Found->IsEmpty();
}

bool AMineCavernOreCluster::RoomHasMetalOres(FName InRoomCode)
{
    return !InRoomCode.IsNone() && !GetMetalOreAnchorsForRoom(InRoomCode).IsEmpty();
}

bool AMineCavernOreCluster::RoomHasAnyOres(FName InRoomCode)
{
    return RoomHasHarvestableCrystals(InRoomCode) || RoomHasMetalOres(InRoomCode);
}

AMineCavernOreCluster::AMineCavernOreCluster()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = true;
    bAlwaysRelevant = true;
    SetNetUpdateFrequency(4.0f);

    USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    Root->SetMobility(EComponentMobility::Movable);
    SetRootComponent(Root);
}

void AMineCavernOreCluster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AMineCavernOreCluster, RoomCode);
    DOREPLIFETIME(AMineCavernOreCluster, ClusterSeed);
    DOREPLIFETIME(AMineCavernOreCluster, DepletedMask);
}

void AMineCavernOreCluster::BeginPlay()
{
    Super::BeginPlay();
    if (!bBuilt && !RoomCode.IsNone())
    {
        BuildNodes();
    }
    if (UWorld* World = GetWorld())
    {
        if (auto* Harvest = World->GetSubsystem<UProductionHarvestSubsystem>())
        {
            Harvest->Prepare(false);
        }
    }
}

void AMineCavernOreCluster::ConfigureRoom(FName InRoomCode, int32 InSeed, bool bEditorPreview)
{
    RoomCode = InRoomCode;
    ClusterSeed = InSeed;
    DepletedMask = 0;
    bEditorPreviewMode = bEditorPreview;
    BuildNodes();
    if (HasAuthority())
    {
        ForceNetUpdate();
    }
}

void AMineCavernOreCluster::OnRep_RoomConfig()
{
    if (!bBuilt && !RoomCode.IsNone())
    {
        BuildNodes();
    }
}

void AMineCavernOreCluster::RebuildFloorSnapIfNeeded()
{
    if (!bFloorSnapped && !RoomCode.IsNone())
    {
        BuildNodes();
    }
}

void AMineCavernOreCluster::OnRep_DepletedMask()
{
    ApplyDepletedVisibility();
}

void AMineCavernOreCluster::BuildNodes()
{
    for (TObjectPtr<UStaticMeshComponent>& Comp : NodeMeshes)
    {
        if (IsValid(Comp)) Comp->DestroyComponent();
    }
    NodeMeshes.Reset();
    Nodes.Reset();
    bBuilt = true;
    bFloorSnapped = true;

    const TArray<FCavernCrystalCatalogNode>* CrystalNodes = GetCachedCrystalNodesByRoom().Find(RoomCode);
    const TArrayView<const FCavernMetalOreAnchor> MetalAnchors = GetMetalOreAnchorsForRoom(RoomCode);
    if ((!CrystalNodes || CrystalNodes->IsEmpty()) && MetalAnchors.IsEmpty()) return;

    const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer);
    const EComponentMobility::Type Mobility = EComponentMobility::Movable;

    // 1) Harvestable Magic Crystal Veins (SM_CAV_OreSpiderCrystal_* at reachable floor/wall Z <= 300 cm)
    // Replaces decorative HISM instances 1:1 with exact catalog transforms & authentic glowing blue crystal shaders.
    if (CrystalNodes)
    for (int32 ci = 0; ci < CrystalNodes->Num() && Nodes.Num() < 64; ++ci)
    {
        const FCavernCrystalCatalogNode& CN = (*CrystalNodes)[ci];
        const FSoftObjectPath MeshPath(CN.MeshPath);
        UStaticMesh* SM = Cast<UStaticMesh>(MeshPath.TryLoad());
        if (!SM) continue;

        const uint32 NodeSeed = HashCombine(uint32(ClusterSeed ^ 0x43525956u), uint32(ci * 2654435761u + GetTypeHash(RoomCode)));
        UStaticMeshComponent* SMC = NewObject<UStaticMeshComponent>(this,
            *FString::Printf(TEXT("CavernCrystal_%s_%02d"), *RoomCode.ToString(), ci));
        AddInstanceComponent(SMC);
        SMC->SetupAttachment(GetRootComponent());
        SMC->SetStaticMesh(SM);
        SMC->SetRelativeTransform(CN.LocalTransform);
        SMC->SetMobility(Mobility);
        if (!bIsDedicatedServer)
        {
            for (int32 mi = 0; mi < CN.MatOverrides.Num(); ++mi)
            {
                if (!CN.MatOverrides[mi].IsEmpty())
                {
                    if (UMaterialInterface* Mat = Cast<UMaterialInterface>(FSoftObjectPath(CN.MatOverrides[mi]).TryLoad()))
                    {
                        SMC->SetMaterial(mi, Mat);
                    }
                }
            }
        }
        SMC->SetCollisionProfileName(TEXT("BlockAll"));
        SMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        SMC->SetCanEverAffectNavigation(false);
        SMC->SetCastShadow(CN.bCastShadow);
        // Disable DistanceField & RayTracing card registration on destructible 13k-tri crystals to prevent
        // Lumen GDF/TLAS rebuild frame hitches when a vein breaks and hides.
        SMC->bAffectDistanceFieldLighting = false;
        SMC->SetVisibleInRayTracing(false);
        SMC->bReceivesDecals = false;
        SMC->ComponentTags.Add(TEXT("CavernHarvestOre"));
        SMC->ComponentTags.Add(TEXT("CavernHarvestCrystal"));
        SMC->RegisterComponent();

        FRuntimeNode Node;
        Node.Index = Nodes.Num();
        Node.OreDefinition = TEXT("magic_crystal_ore");
        Node.MeshPath = MeshPath;
        Node.LocalPos = CN.LocalTransform.GetLocation();
        Node.LocalYawDeg = CN.LocalTransform.GetRotation().Rotator().Yaw;
        Node.Scale = float(CN.LocalTransform.GetScale3D().GetMax());
        Node.Seed = NodeSeed;
        Node.ZoneLabel = FString::Printf(TEXT("%s_MagicCrystal_%02d"), *RoomCode.ToString(), ci);
        Node.HealthRatio = 1.f;
        Node.bIsCrystalVein = true;

        NodeMeshes.Add(SMC);
        Nodes.Add(MoveTemp(Node));
    }

    // 2) Harvestable Metal Ore Veins (R10 / R11 / R12): Iron, Copper, and very low probability Silver ONLY.
    // Strictly NO Platinum and NO Gold. Uses upgraded 2K PBR Nanite SM_LS_Rock_0{0..3}A_{Iron,Copper,Silver}
    // with their native baked single-slot materials and -45 cm underground root skirt grounded via 9-point trace.
    if (!MetalAnchors.IsEmpty())
    {
        UWorld* World = GetWorld();
        const FTransform ActorTf = GetActorTransform();
        bool bAllMetalSnapped = true;
        FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(MineCavernMetalOreFloorSnap), true, this);

        for (int32 mi = 0; mi < MetalAnchors.Num() && Nodes.Num() < 64; ++mi)
        {
            const FCavernMetalOreAnchor& Anchor = MetalAnchors[mi];
            const uint32 NodeSeed = HashCombine(uint32(ClusterSeed ^ 0x4D45544Cu), uint32((mi + 1) * 2654435761u + GetTypeHash(RoomCode)));
            const FString OreDef = RollCavernMetalOre(RoomCode, NodeSeed);
            const int32 Shape = ProductionOreRocks::Shape(NodeSeed);
            const FSoftObjectPath MeshPath = ProductionOreRocks::Mesh(OreDef, Shape);
            UStaticMesh* SM = Cast<UStaticMesh>(MeshPath.TryLoad());
            if (!SM) continue;

            FRandomStream StyleRng(int32(NodeSeed ^ 0x9E3779B9u));
            const FBox Box = SM->GetBoundingBox();
            const bool bRooted = ProductionOreRocks::HasEmbeddedRoot(*SM);
            const FVector RawSize = Box.GetSize();
            const double GroundSpan = FMath::Max(1.0, FMath::Max(RawSize.X, RawSize.Y) * (bRooted ? 0.88 : 1.0));
            const double ExposedH = bRooted ? FMath::Max(1.0, Box.Max.Z) : FMath::Max(1.0, RawSize.Z);
            const double TargetWidth = StyleRng.FRandRange(142.f, 172.f);
            const double TargetHeight = StyleRng.FRandRange(112.f, 140.f);
            const double ScaleXY = TargetWidth / GroundSpan;
            const double ScaleZ = FMath::Clamp(TargetHeight / ExposedH, ScaleXY * 0.90, ScaleXY * 1.32);
            const FVector Scale3D(
                ScaleXY * StyleRng.FRandRange(0.94f, 1.06f),
                ScaleXY * StyleRng.FRandRange(0.94f, 1.06f),
                ScaleZ);
            const float YawDeg = StyleRng.FRandRange(0.f, 360.f);

            FVector WorldPos = ActorTf.TransformPosition(Anchor.LocalPos);
            FVector FloorNormal = FVector::UpVector;
            float ReliefCm = 0.f;
            float BuriedRootCm = bRooted ? float(FMath::Abs(Box.Min.Z) * Scale3D.Z) : 12.f;

            bool bCenterSnapped = false;
            if (World)
            {
                auto TraceDryFloor = [&](const FVector& ProbeXY, FHitResult& OutHit) -> bool
                {
                    TArray<FHitResult> Hits;
                    const FVector Start = ProbeXY + FVector(0.0, 0.0, 220.0);
                    const FVector End = ProbeXY - FVector(0.0, 0.0, 240.0);
                    if (!World->LineTraceMultiByChannel(Hits, Start, End, ECC_Visibility, TraceParams))
                    {
                        return false;
                    }
                    for (const FHitResult& H : Hits)
                    {
                        if (!H.bBlockingHit || IsIgnorableCavernFloorHit(H.GetComponent())) continue;
                        if (H.ImpactNormal.Z < 0.55f) continue;
                        OutHit = H;
                        return true;
                    }
                    return false;
                };

                FHitResult CenterHit;
                if (TraceDryFloor(WorldPos, CenterHit))
                {
                    bCenterSnapped = true;
                    const double CenterZ = CenterHit.ImpactPoint.Z;
                    double MinRingZ = CenterZ;
                    double MaxRingZ = CenterZ;
                    FVector NormalSum = CenterHit.ImpactNormal;
                    int32 NormalCount = 1;

                    constexpr double RingRadiusCm = 52.0;
                    for (int32 k = 0; k < 8; ++k)
                    {
                        const double Ang = (static_cast<double>(k) / 8.0) * UE_TWO_PI;
                        const FVector RingProbe = CenterHit.ImpactPoint + FVector(FMath::Cos(Ang) * RingRadiusCm, FMath::Sin(Ang) * RingRadiusCm, 0.0);
                        FHitResult RingHit;
                        if (TraceDryFloor(RingProbe, RingHit) && FMath::Abs(RingHit.ImpactPoint.Z - CenterZ) <= 65.0)
                        {
                            MinRingZ = FMath::Min(MinRingZ, RingHit.ImpactPoint.Z);
                            MaxRingZ = FMath::Max(MaxRingZ, RingHit.ImpactPoint.Z);
                            NormalSum += RingHit.ImpactNormal;
                            ++NormalCount;
                        }
                    }

                    FloorNormal = DampCavernSlopeNormal(NormalSum / double(NormalCount), 0.25, 8.0);
                    ReliefCm = float(MaxRingZ - MinRingZ);
                    // Seat Z=0 groundline collar 10 cm below the conservative low edge so the -45 cm underground root never floats on slopes.
                    const double GroundZ = FMath::Min(CenterZ, MinRingZ + 14.0);
                    const double ExtraBurial = bRooted ? 10.0 : FMath::Clamp(RawSize.Z * Scale3D.Z * 0.18, 10.0, 22.0);
                    WorldPos = FVector(CenterHit.ImpactPoint.X, CenterHit.ImpactPoint.Y, GroundZ - ExtraBurial);
                    if (bRooted)
                    {
                        BuriedRootCm = float(FMath::Abs(Box.Min.Z) * Scale3D.Z + ExtraBurial);
                    }
                }
            }
            if (!bCenterSnapped)
            {
                bAllMetalSnapped = false;
            }

            const FQuat WorldRot = FQuat(FloorNormal, FMath::DegreesToRadians(YawDeg)) * FQuat::FindBetweenNormals(FVector::UpVector, FloorNormal);
            const FVector LocalPos = ActorTf.InverseTransformPosition(WorldPos);
            const FQuat LocalRot = ActorTf.InverseTransformRotation(WorldRot);

            UStaticMeshComponent* SMC = NewObject<UStaticMeshComponent>(this,
                *FString::Printf(TEXT("CavernMetalOre_%s_%02d"), *RoomCode.ToString(), mi));
            AddInstanceComponent(SMC);
            SMC->SetupAttachment(GetRootComponent());
            SMC->SetStaticMesh(SM);
            SMC->SetRelativeTransform(FTransform(LocalRot, LocalPos, Scale3D));
            SMC->SetMobility(Mobility);
            SMC->SetCollisionProfileName(TEXT("BlockAll"));
            SMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
            SMC->SetCanEverAffectNavigation(false);
            SMC->SetCastShadow(true);
            // Disable DistanceField & RayTracing card registration on destructible cavern veins so breaking
            // and hiding a vein never triggers a Lumen GDF/TLAS rebuild frame hitch.
            SMC->bAffectDistanceFieldLighting = false;
            SMC->SetVisibleInRayTracing(false);
            SMC->bReceivesDecals = false;
            SMC->ComponentTags.Add(TEXT("CavernHarvestOre"));
            SMC->RegisterComponent();

            FRuntimeNode Node;
            Node.Index = Nodes.Num();
            Node.OreDefinition = OreDef;
            Node.MeshPath = MeshPath;
            Node.LocalPos = LocalPos;
            Node.LocalYawDeg = YawDeg;
            Node.Scale = float(Scale3D.GetMax());
            Node.Seed = NodeSeed;
            Node.ZoneLabel = Anchor.ZoneLabel;
            Node.HealthRatio = 1.f;
            Node.FootprintReliefCm = ReliefCm;
            Node.BuriedRootCm = BuriedRootCm;
            Node.bIsCrystalVein = false;

            NodeMeshes.Add(SMC);
            Nodes.Add(MoveTemp(Node));
        }

        bFloorSnapped = bAllMetalSnapped;
    }

    ApplyDepletedVisibility();
}

void AMineCavernOreCluster::ApplyDepletedVisibility()
{
    for (int32 I = 0; I < NodeMeshes.Num(); ++I)
    {
        UStaticMeshComponent* SMC = NodeMeshes[I];
        if (!IsValid(SMC)) continue;
        const bool bDepleted = IsNodeDepleted(I);
        const bool bWantVisible = !bDepleted;
        if (SMC->IsVisible() != bWantVisible)
        {
            SMC->SetVisibility(bWantVisible, false);
        }
        const ECollisionEnabled::Type WantCollision = bDepleted ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics;
        if (SMC->GetCollisionEnabled() != WantCollision)
        {
            SMC->SetCollisionEnabled(WantCollision);
        }
        if (bDepleted && Nodes.IsValidIndex(I))
        {
            Nodes[I].HealthRatio = 0.f;
        }
    }
}

bool AMineCavernOreCluster::IsNodeDepleted(int32 NodeIndex) const
{
    return NodeIndex >= 0 && NodeIndex < 64 && ((DepletedMask & (1ull << uint64(NodeIndex))) != 0ull);
}

float AMineCavernOreCluster::GetNodeHealthRatio(int32 NodeIndex) const
{
    if (!Nodes.IsValidIndex(NodeIndex) || IsNodeDepleted(NodeIndex)) return 0.f;
    return FMath::Clamp(Nodes[NodeIndex].HealthRatio, 0.f, 1.f);
}

void AMineCavernOreCluster::SetNodeHealthRatio(int32 NodeIndex, float NewRatio)
{
    if (Nodes.IsValidIndex(NodeIndex))
    {
        Nodes[NodeIndex].HealthRatio = FMath::Clamp(NewRatio, 0.f, 1.f);
    }
}

bool AMineCavernOreCluster::ResolveNodeHit(const UPrimitiveComponent* HitComponent, FProductionResource& OutResource, FString& OutReason) const
{
    const auto* SMC = Cast<UStaticMeshComponent>(HitComponent);
    if (!SMC) return false;
    const int32 Index = NodeMeshes.IndexOfByKey(const_cast<UStaticMeshComponent*>(SMC));
    if (Index == INDEX_NONE || !Nodes.IsValidIndex(Index)) return false;
    if (IsNodeDepleted(Index))
    {
        OutReason = Nodes[Index].bIsCrystalVein ? TEXT("此处魔晶矿已经采尽") : TEXT("此处矿脉已经采尽");
        return false;
    }

    const FRuntimeNode& Node = Nodes[Index];
    OutResource = {};
    OutResource.CavernCluster = const_cast<AMineCavernOreCluster*>(this);
    OutResource.CavernNodeIndex = Index;
    OutResource.Layer = 1;
    OutResource.Seed = Node.Seed;
    OutResource.Mesh = Node.MeshPath;
    OutResource.Transform = SMC->GetComponentTransform();
    OutResource.Id = FString::Printf(TEXT("cavern:%d:%s:%d"), ClusterSeed, *RoomCode.ToString(), Index);
    OutResource.Name = ProductionOreRocks::DisplayNameForOre(Node.OreDefinition);
    OutResource.RequiredTool = TEXT("pickaxe");
    if (Node.bIsCrystalVein)
    {
        // Magic crystal outcrops drop pure magic_crystal_ore (2x2 footprint, max stack 10) without stone filler.
        OutResource.Rewards.Add(Node.OreDefinition, 2);
    }
    else
    {
        OutResource.Rewards.Add(TEXT("stone"), 1);
        OutResource.Rewards.Add(Node.OreDefinition, 3); // Deep cavern veins yield slightly richer ore (3 vs surface 2)
    }
    OutResource.MaxHealth = ProductionTreeHealth::RockMaxHealthForOre(Node.OreDefinition);
    return true;
}

void AMineCavernOreCluster::NotifyNodeStruck(int32 NodeIndex, const FVector& ImpactPoint)
{
    if (!Nodes.IsValidIndex(NodeIndex) || !Nodes[NodeIndex].bIsCrystalVein) return;
    const uint32 HitSeed = Nodes[NodeIndex].Seed ^ uint32(GetWorld() ? FMath::RoundToInt(GetWorld()->GetTimeSeconds() * 1000.0) : 1337);
    if (HasAuthority())
    {
        MulticastCrystalStruck(ImpactPoint, HitSeed);
    }
    else if (GetNetMode() == NM_Standalone)
    {
        if (auto* Harvest = GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())
        {
            Harvest->Prepare(false);
            Harvest->BurstCrystal(ImpactPoint, HitSeed, /*bMinorChip=*/true);
        }
    }
}

void AMineCavernOreCluster::MulticastCrystalStruck_Implementation(FVector_NetQuantize ImpactPoint, uint32 ImpactSeed)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (auto* Harvest = GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())
    {
        Harvest->Prepare(false);
        Harvest->BurstCrystal(ImpactPoint, ImpactSeed, /*bMinorChip=*/true);
    }
}

void AMineCavernOreCluster::DepleteNode(int32 NodeIndex, const FVector& ImpactPoint, uint32 ImpactSeed)
{
    if (NodeIndex < 0 || NodeIndex >= 64 || !Nodes.IsValidIndex(NodeIndex)) return;
    const bool bIsCrystal = Nodes[NodeIndex].bIsCrystalVein;
    DepletedMask |= (1ull << uint64(NodeIndex));
    Nodes[NodeIndex].HealthRatio = 0.f;
    ApplyDepletedVisibility();
    if (HasAuthority())
    {
        ForceNetUpdate();
        MulticastNodeBroken(NodeIndex, ImpactPoint, ImpactSeed, bIsCrystal);
    }
    else if (GetNetMode() == NM_Standalone)
    {
        if (auto* Harvest = GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())
        {
            Harvest->Prepare(false);
            if (bIsCrystal) Harvest->BurstCrystal(ImpactPoint, ImpactSeed, /*bMinorChip=*/false);
            else Harvest->Burst(false, ImpactPoint, ImpactSeed);
        }
    }
}

void AMineCavernOreCluster::MulticastNodeBroken_Implementation(int32 NodeIndex, FVector_NetQuantize ImpactPoint, uint32 ImpactSeed, bool bIsCrystal)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (NodeIndex >= 0 && NodeIndex < 64)
    {
        DepletedMask |= (1ull << uint64(NodeIndex));
        ApplyDepletedVisibility();
    }
    if (auto* Harvest = GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())
    {
        Harvest->Prepare(false);
        if (bIsCrystal) Harvest->BurstCrystal(ImpactPoint, ImpactSeed, /*bMinorChip=*/false);
        else Harvest->Burst(false, ImpactPoint, ImpactSeed);
    }
}

FString AMineCavernOreCluster::GetPlacementManifestJson() const
{
    TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
    Root->SetStringField(TEXT("room_code"), RoomCode.ToString());
    Root->SetNumberField(TEXT("seed"), ClusterSeed);
    TArray<TSharedPtr<FJsonValue>> Arr;
    for (int32 I = 0; I < Nodes.Num(); ++I)
    {
        const FRuntimeNode& N = Nodes[I];
        const FVector WPos = NodeMeshes.IsValidIndex(I) && IsValid(NodeMeshes[I])
            ? NodeMeshes[I]->GetComponentLocation() : GetActorTransform().TransformPosition(N.LocalPos);
        TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
        Obj->SetNumberField(TEXT("index"), I);
        Obj->SetStringField(TEXT("ore"), N.OreDefinition);
        Obj->SetStringField(TEXT("zone"), N.ZoneLabel);
        Obj->SetStringField(TEXT("mesh"), N.MeshPath.GetAssetName());
        Obj->SetNumberField(TEXT("scale"), N.Scale);
        Obj->SetNumberField(TEXT("footprint_relief_cm"), N.FootprintReliefCm);
        Obj->SetNumberField(TEXT("buried_root_cm"), N.BuriedRootCm);
        TArray<TSharedPtr<FJsonValue>> LPos = {
            MakeShared<FJsonValueNumber>(N.LocalPos.X),
            MakeShared<FJsonValueNumber>(N.LocalPos.Y),
            MakeShared<FJsonValueNumber>(N.LocalPos.Z)
        };
        TArray<TSharedPtr<FJsonValue>> WPosArr = {
            MakeShared<FJsonValueNumber>(WPos.X),
            MakeShared<FJsonValueNumber>(WPos.Y),
            MakeShared<FJsonValueNumber>(WPos.Z)
        };
        Obj->SetArrayField(TEXT("local_pos"), LPos);
        Obj->SetArrayField(TEXT("world_pos"), WPosArr);
        Arr.Add(MakeShared<FJsonValueObject>(Obj));
    }
    Root->SetArrayField(TEXT("nodes"), Arr);
    FString Out;
    TSharedRef<TJsonWriter<>> W = TJsonWriterFactory<>::Create(&Out);
    FJsonSerializer::Serialize(Root, W);
    return Out;
}
