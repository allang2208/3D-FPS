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
#include "Net/UnrealNetwork.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    struct FCavernOreNodeTemplate
    {
        const TCHAR* OreDef;
        const TCHAR* ZoneLabel;
        FVector LocalPos;   // Pre-verified via UE5 3D physics probe on L_QuarryCavern_Subject (dry floor, >=108 cm obs clearance, strictly off lanes!)
        float BaseYawDeg;   // Faces inward toward room interior so 3D mineral seams greet exploring players
        float TargetWidthCm;
    };

    // R10 (360 m2 — 矿工一区 · 轨道转盘采掘厅): 2 off-lane perimeter alcoves (2 Copper; Iron is strictly exclusive to Redridge Iron Mine!)
    // Strictly clear of Entry->Turntable->Exit spine, West Mezzanine stairs, East flank loop, carts & blacksmith nook.
    const FCavernOreNodeTemplate R10Templates[] = {
        { TEXT("copper_ore"), TEXT("R10_SE_ExcavationFace"),   FVector(2660.0, 1080.0, -25.0), -135.f, 158.f },
        { TEXT("copper_ore"), TEXT("R10_SW_OuterWallCove"),    FVector(2900.0,-1060.0, -27.6),  130.f, 148.f },
    };

    // R11 (540 m2 — 矿工二区 · 龙门绞车决战大厅): 4 off-lane perimeter alcoves (1 Copper + 2 Silver + 1 Gold; Iron removed — Redridge Iron Mine only!)
    // Strictly clear of Grand Stairs, Ø22 m Hoist Gantry arena, East Switchback Ramp, West Sump Water & East Hopper.
    const FCavernOreNodeTemplate R11Templates[] = {
        { TEXT("copper_ore"), TEXT("R11_NE_UnderTerraceCove"), FVector(1600.0,  570.0,-352.1),  -35.f, 152.f },
        { TEXT("silver_ore"), TEXT("R11_SW_PerimeterAlcove"),  FVector(4540.0,-1250.0,-359.3),  145.f, 162.f },
        { TEXT("silver_ore"), TEXT("R11_SE_OuterWallAlcove"),  FVector(4400.0, 1550.0,-373.7), -145.f, 160.f },
        { TEXT("gold_ore"),   TEXT("R11_DeepSW_HiddenSeam"),   FVector(4680.0,-1810.0,-366.2),  128.f, 166.f },
    };

    // R12 (1180 m2 — 阶段首领战 · 断脉矿炉领主殿): 6 outer dry curb alcoves (3 Silver + 3 Gold)
    // Strictly outside Ø26 m Boss Combat Ring, 4-Pillar kiting ring, North spine, Boss Dais, SE Reward Gate & East/West Moat Water (Z=-97)!
    const FCavernOreNodeTemplate R12Templates[] = {
        { TEXT("silver_ore"), TEXT("R12_NW_OuterCurbPocket"),  FVector(2100.0,-1080.0, -47.0),   42.f, 162.f },
        { TEXT("silver_ore"), TEXT("R12_NE_OuterCurbPocket"),  FVector(2100.0, 1160.0, -49.0),  -42.f, 162.f },
        { TEXT("gold_ore"),   TEXT("R12_W_OuterMoatEdge"),     FVector(3060.0,-1720.0, -50.7),   82.f, 168.f },
        { TEXT("gold_ore"),   TEXT("R12_E_OuterMoatEdge"),     FVector(3380.0, 1800.0, -53.8),  -92.f, 168.f },
        { TEXT("silver_ore"), TEXT("R12_SW_PerimeterAlcove"),  FVector(4500.0,-1400.0, -46.4),  125.f, 164.f },
        { TEXT("gold_ore"),   TEXT("R12_DeepSW_CrusherSeam"),  FVector(5780.0, -760.0, -47.4),  160.f, 170.f },
    };

    // T1..T5 Theme Rooms (fixed_theme2_pool expansion — 4 off-lane perimeter alcoves each: 1 Copper + 2 Silver + 1 Gold, matching R11!)
    const FCavernOreNodeTemplate T1Templates[] = {
        { TEXT("copper_ore"), TEXT("T1_NW_BasaltBank"),        FVector( 980.0, -760.0, -32.0),   45.f, 152.f },
        { TEXT("silver_ore"), TEXT("T1_SW_CrystalRim"),        FVector(3420.0, -740.0, -32.0),  135.f, 160.f },
        { TEXT("silver_ore"), TEXT("T1_NE_BasaltBank"),        FVector( 980.0,  760.0, -32.0),  -45.f, 158.f },
        { TEXT("gold_ore"),   TEXT("T1_SE_DeepCrystalAlcove"), FVector(3420.0,  740.0, -32.0), -135.f, 164.f },
    };
    const FCavernOreNodeTemplate T2Templates[] = {
        { TEXT("copper_ore"), TEXT("T2_NW_MossyBank"),         FVector(1040.0, -980.0,  -8.0),   55.f, 152.f },
        { TEXT("silver_ore"), TEXT("T2_SW_CalciteShelf"),      FVector(3460.0, -960.0, -10.0),  125.f, 158.f },
        { TEXT("silver_ore"), TEXT("T2_NE_DryRim"),            FVector(1060.0, 1020.0,  -6.0),  -55.f, 158.f },
        { TEXT("gold_ore"),   TEXT("T2_SE_DeepKarstNook"),     FVector(3480.0,  980.0, -10.0), -125.f, 164.f },
    };
    const FCavernOreNodeTemplate T3Templates[] = {
        { TEXT("copper_ore"), TEXT("T3_NE_ShaftAlcove"),       FVector(1140.0,  940.0, -14.0),  -50.f, 154.f },
        { TEXT("silver_ore"), TEXT("T3_SE_ShaftAlcove"),       FVector(3060.0,  940.0, -14.0), -130.f, 160.f },
        { TEXT("silver_ore"), TEXT("T3_SW_PitEdge"),           FVector(3060.0, -940.0, -14.0),  130.f, 160.f },
        { TEXT("gold_ore"),   TEXT("T3_E_OuterCribbing"),      FVector(2100.0, 1260.0, -12.0),  -90.f, 166.f },
    };
    const FCavernOreNodeTemplate T4Templates[] = {
        { TEXT("copper_ore"), TEXT("T4_NE_ArcadePocket"),      FVector(1020.0, 1180.0,   0.0),  -75.f, 152.f },
        { TEXT("silver_ore"), TEXT("T4_MidE_ArcadePocket"),    FVector(2250.0, 1220.0,   0.0),  -90.f, 160.f },
        { TEXT("silver_ore"), TEXT("T4_SE_ArcadePocket"),      FVector(3480.0, 1180.0,   0.0), -110.f, 160.f },
        { TEXT("gold_ore"),   TEXT("T4_FarSE_VaultCorner"),    FVector(3820.0,  820.0,   0.0), -145.f, 164.f },
    };
    const FCavernOreNodeTemplate T5Templates[] = {
        { TEXT("copper_ore"), TEXT("T5_NW_CampFlank"),         FVector( 980.0,-1060.0,   6.0),   55.f, 152.f },
        { TEXT("silver_ore"), TEXT("T5_SW_CampFlank"),         FVector(3360.0,-1080.0,   6.0),  125.f, 160.f },
        { TEXT("silver_ore"), TEXT("T5_NE_CampFlank"),         FVector( 980.0, 1060.0,   6.0),  -55.f, 158.f },
        { TEXT("gold_ore"),   TEXT("T5_S_DeepCampAlcove"),     FVector(2200.0,-1280.0,   8.0),   90.f, 164.f },
    };

    TConstArrayView<FCavernOreNodeTemplate> TemplatesForRoom(FName Code)
    {
        if (Code == TEXT("R10")) return R10Templates;
        if (Code == TEXT("R11")) return R11Templates;
        if (Code == TEXT("R12")) return R12Templates;
        if (Code == TEXT("T1"))  return T1Templates;
        if (Code == TEXT("T2"))  return T2Templates;
        if (Code == TEXT("T3"))  return T3Templates;
        if (Code == TEXT("T4"))  return T4Templates;
        if (Code == TEXT("T5"))  return T5Templates;
        return {};
    }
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
    bFloorSnapped = false;

    const TConstArrayView<FCavernOreNodeTemplate> Templates = TemplatesForRoom(RoomCode);
    if (Templates.IsEmpty()) return;

    UWorld* World = GetWorld();
    const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer);
    UMaterialInterface* CavernHostMat = bIsDedicatedServer
        ? nullptr
        : Cast<UMaterialInterface>(ProductionOreRocks::CavernHostMaterial().TryLoad());
    const EComponentMobility::Type Mobility = EComponentMobility::Movable;
    const FTransform RoomWorldTf = GetActorTransform();
    int32 AnySnappedNodes = 0;

    for (int32 I = 0; I < Templates.Num(); ++I)
    {
        const FCavernOreNodeTemplate& T = Templates[I];
        const uint32 NodeSeed = HashCombine(uint32(ClusterSeed ^ 0x51F2A319u), uint32(I * 2654435761u + GetTypeHash(RoomCode)));
        FRandomStream Rng(static_cast<int32>(NodeSeed));
        const int32 Shape = ProductionOreRocks::Shape(NodeSeed);
        const FSoftObjectPath MeshPath = ProductionOreRocks::Mesh(T.OreDef, Shape);
        UStaticMesh* SM = Cast<UStaticMesh>(MeshPath.TryLoad());
        if (!SM) continue;

        const FBox Box = SM->GetBoundingBox();
        const bool bRooted = ProductionOreRocks::HasEmbeddedRoot(*SM);
        const FVector Size = Box.GetSize();
        const FVector BoxCenter = Box.GetCenter();
        const FVector BoxExtent = Box.GetExtent();
        // Size against visible groundline collar width & above-ground crown height (V2.4 flared root extends -36 cm underground!)
        const double GroundlineHoriz = FMath::Max(1.0, FMath::Max(Size.X, Size.Y) * (bRooted ? 0.88 : 1.0));
        const double ExposedHeight = bRooted ? FMath::Max(1.0, Box.Max.Z) : FMath::Max(1.0, Size.Z);
        const double Width = T.TargetWidthCm * Rng.FRandRange(0.95f, 1.08f);
        const double UniformScale = FMath::Min(Width / GroundlineHoriz, 112.0 / ExposedHeight);
        const FVector Scale3D(
            UniformScale * Rng.FRandRange(0.95f, 1.06f),
            UniformScale * Rng.FRandRange(0.95f, 1.06f),
            UniformScale * Rng.FRandRange(0.92f, 1.04f));

        const float YawDeg = T.BaseYawDeg + Rng.FRandRange(-24.f, 24.f);
        const FQuat BaseYawQ = RoomWorldTf.GetRotation() * FRotator(0.f, YawDeg, 0.f).Quaternion();

        // 9-point perimeter footprint physics grounding on live cavern floor:
        // Eliminates single-ray high-hump cantilevers & stiff single-triangle tilt!
        FVector WorldPos = RoomWorldTf.TransformPosition(T.LocalPos);
        struct FFootprintSample
        {
            FVector ScaledLocal;
            double FloorZ;
        };
        TArray<FFootprintSample> Samples;
        Samples.Reserve(9);
        FVector SumNormal = FVector::ZeroVector;
        double CenterZ = WorldPos.Z;
        double MinFloorZ = DBL_MAX;
        double MaxFloorZ = -DBL_MAX;

        if (World)
        {
            FCollisionQueryParams Params(SCENE_QUERY_STAT(CavernOreFootprintSnap), true, this);
            const double ProbeLocalZ = bRooted ? 0.0 : Box.Min.Z;
            const double FootprintFrac = bRooted ? 0.72 : 0.82;

            // 1) Center reference trace first
            {
                FHitResult CenterHit;
                if (World->LineTraceSingleByChannel(
                    CenterHit,
                    WorldPos + FVector(0.0, 0.0, 140.0),
                    WorldPos - FVector(0.0, 0.0, 160.0),
                    ECC_Visibility,
                    Params) && CenterHit.ImpactNormal.Z >= 0.65f
                    && FMath::Abs(CenterHit.ImpactPoint.Z - WorldPos.Z) <= 55.0)
                {
                    CenterZ = CenterHit.ImpactPoint.Z;
                    SumNormal += CenterHit.ImpactNormal.GetSafeNormal();
                    MinFloorZ = FMath::Min(MinFloorZ, CenterZ);
                    MaxFloorZ = FMath::Max(MaxFloorZ, CenterZ);
                    Samples.Add({ FVector(BoxCenter.X * Scale3D.X, BoxCenter.Y * Scale3D.Y, ProbeLocalZ * Scale3D.Z), CenterZ });
                }
            }

            // 2) 8 perimeter groundline probes around rock collar
            for (int32 iy = -1; iy <= 1; ++iy)
            {
                for (int32 ix = -1; ix <= 1; ++ix)
                {
                    if (ix == 0 && iy == 0) continue;
                    const FVector ScaledLocal(
                        (BoxCenter.X + ix * BoxExtent.X * FootprintFrac) * Scale3D.X,
                        (BoxCenter.Y + iy * BoxExtent.Y * FootprintFrac) * Scale3D.Y,
                        ProbeLocalZ * Scale3D.Z);
                    const FVector ProbeW = WorldPos + BaseYawQ.RotateVector(FVector(ScaledLocal.X, ScaledLocal.Y, 0.0));
                    FHitResult Hit;
                    if (World->LineTraceSingleByChannel(
                        Hit,
                        FVector(ProbeW.X, ProbeW.Y, CenterZ + 120.0),
                        FVector(ProbeW.X, ProbeW.Y, CenterZ - 140.0),
                        ECC_Visibility,
                        Params) && Hit.ImpactNormal.Z >= 0.65f
                        && FMath::Abs(Hit.ImpactPoint.Z - CenterZ) <= 36.0)
                    {
                        const double FZ = Hit.ImpactPoint.Z;
                        SumNormal += Hit.ImpactNormal.GetSafeNormal();
                        MinFloorZ = FMath::Min(MinFloorZ, FZ);
                        MaxFloorZ = FMath::Max(MaxFloorZ, FZ);
                        Samples.Add({ ScaledLocal, FZ });
                    }
                }
            }
        }

        // Damped macro-plane normal (25% follow, clamped <= 7.5 deg) so outcrops emerge naturally upright!
        FVector DampedUp = FVector::UpVector;
        if (!SumNormal.IsNearlyZero())
        {
            const FVector MacroUp = SumNormal.GetSafeNormal();
            DampedUp = FMath::Lerp(FVector::UpVector, MacroUp, 0.25).GetSafeNormal();
            const double CosMax = FMath::Cos(FMath::DegreesToRadians(7.5));
            if (DampedUp.Z < CosMax)
            {
                FVector Horiz(DampedUp.X, DampedUp.Y, 0.0);
                if (Horiz.Normalize())
                {
                    const double SinMax = FMath::Sin(FMath::DegreesToRadians(7.5));
                    DampedUp = FVector(Horiz.X * SinMax, Horiz.Y * SinMax, CosMax).GetSafeNormal();
                }
                else
                {
                    DampedUp = FVector::UpVector;
                }
            }
        }

        const FQuat WorldRot = FQuat::FindBetweenNormals(FVector::UpVector, DampedUp) * BaseYawQ;

        // Seat rock groundline collar cleanly below the LOWEST perimeter floor contact!
        double LowSupportZ = CenterZ;
        if (!Samples.IsEmpty())
        {
            ++AnySnappedNodes;
            LowSupportZ = DBL_MAX;
            for (const FFootprintSample& S : Samples)
            {
                const FVector RotOff = WorldRot.RotateVector(S.ScaledLocal);
                LowSupportZ = FMath::Min(LowSupportZ, S.FloorZ - RotOff.Z);
            }
        }

        double BuriedRootCm = 0.0;
        if (bRooted)
        {
            // Pivot Z=0 groundline sits 10 cm below lowest perimeter floor -> solid flared bedrock root goes ~35-44 cm underground!
            constexpr double ExtraCollarBurialCm = 10.0;
            WorldPos.Z = LowSupportZ - ExtraCollarBurialCm;
            BuriedRootCm = ExtraCollarBurialCm + FMath::Abs(Box.Min.Z * Scale3D.Z);
        }
        else
        {
            const double BurialCm = FMath::Clamp(Size.Z * Scale3D.Z * 0.20, 12.0, 22.0);
            WorldPos.Z = LowSupportZ - (Box.Min.Z * Scale3D.Z + BurialCm);
            BuriedRootCm = BurialCm;
        }

        const float FootprintReliefCm = (Samples.Num() >= 2 && MaxFloorZ >= MinFloorZ) ? float(MaxFloorZ - MinFloorZ) : 0.f;
        const FTransform WorldTf(WorldRot, WorldPos, Scale3D);
        const FTransform RelTf = WorldTf.GetRelativeTransform(RoomWorldTf);

        UStaticMeshComponent* SMC = NewObject<UStaticMeshComponent>(this,
            *FString::Printf(TEXT("CavernOre_%s_%02d"), *RoomCode.ToString(), I));
        AddInstanceComponent(SMC);
        SMC->SetupAttachment(GetRootComponent());
        SMC->SetStaticMesh(SM);
        SMC->SetRelativeTransform(RelTf);
        SMC->SetMobility(Mobility);
        if (CavernHostMat)
        {
            SMC->SetMaterial(0, CavernHostMat);
        }
        SMC->SetCollisionProfileName(TEXT("BlockAll"));
        SMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        SMC->SetCastShadow(true);
        SMC->bReceivesDecals = false;
        SMC->ComponentTags.Add(TEXT("CavernHarvestOre"));
        SMC->RegisterComponent();

        FRuntimeNode Node;
        Node.Index = Nodes.Num();
        Node.OreDefinition = T.OreDef;
        Node.MeshPath = MeshPath;
        Node.LocalPos = RelTf.GetLocation();
        Node.LocalYawDeg = YawDeg;
        Node.Scale = float(UniformScale);
        Node.Seed = NodeSeed;
        Node.ZoneLabel = T.ZoneLabel;
        Node.HealthRatio = 1.f;
        Node.FootprintReliefCm = FootprintReliefCm;
        Node.BuriedRootCm = float(BuriedRootCm);

        NodeMeshes.Add(SMC);
        Nodes.Add(MoveTemp(Node));
    }

    bFloorSnapped = (AnySnappedNodes > 0);
    ApplyDepletedVisibility();
}

void AMineCavernOreCluster::ApplyDepletedVisibility()
{
    for (int32 I = 0; I < NodeMeshes.Num(); ++I)
    {
        UStaticMeshComponent* SMC = NodeMeshes[I];
        if (!IsValid(SMC)) continue;
        const bool bDepleted = IsNodeDepleted(I);
        SMC->SetVisibility(!bDepleted, true);
        SMC->SetCollisionEnabled(bDepleted ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
        if (bDepleted && Nodes.IsValidIndex(I))
        {
            Nodes[I].HealthRatio = 0.f;
        }
    }
}

bool AMineCavernOreCluster::IsNodeDepleted(int32 NodeIndex) const
{
    return NodeIndex >= 0 && NodeIndex < 32 && ((DepletedMask & (1u << uint32(NodeIndex))) != 0u);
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
        OutReason = TEXT("此处矿脉已经采尽");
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
    OutResource.Rewards.Add(TEXT("stone"), 1);
    OutResource.Rewards.Add(Node.OreDefinition, 3); // Deep cavern veins yield slightly richer ore (3 vs surface 2)
    OutResource.MaxHealth = ProductionTreeHealth::RockMaxHealthForOre(Node.OreDefinition);
    return true;
}

void AMineCavernOreCluster::DepleteNode(int32 NodeIndex, const FVector& ImpactPoint, uint32 ImpactSeed)
{
    if (NodeIndex < 0 || NodeIndex >= 32 || !Nodes.IsValidIndex(NodeIndex)) return;
    DepletedMask |= (1u << uint32(NodeIndex));
    Nodes[NodeIndex].HealthRatio = 0.f;
    ApplyDepletedVisibility();
    if (HasAuthority())
    {
        ForceNetUpdate();
        MulticastNodeBroken(NodeIndex, ImpactPoint, ImpactSeed);
    }
    else if (GetNetMode() == NM_Standalone)
    {
        if (auto* Harvest = GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())
        {
            Harvest->Prepare(false);
            Harvest->Burst(false, ImpactPoint, ImpactSeed);
        }
    }
}

void AMineCavernOreCluster::MulticastNodeBroken_Implementation(int32 NodeIndex, FVector_NetQuantize ImpactPoint, uint32 ImpactSeed)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (NodeIndex >= 0 && NodeIndex < 32)
    {
        DepletedMask |= (1u << uint32(NodeIndex));
        ApplyDepletedVisibility();
    }
    if (auto* Harvest = GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())
    {
        Harvest->Prepare(false);
        Harvest->Burst(false, ImpactPoint, ImpactSeed);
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
