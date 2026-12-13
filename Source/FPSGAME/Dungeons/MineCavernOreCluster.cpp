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
    // 2026-12-13: Random cavern dungeon spawns ONLY harvestable Magic Crystal veins (magic_crystal_ore).
    // All non-crystal cavern ore templates (copper/silver/gold) were removed; overworld ForestHarvestOre is unaffected.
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
    if (!CrystalNodes || CrystalNodes->IsEmpty()) return;

    const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer);
    const EComponentMobility::Type Mobility = EComponentMobility::Movable;

    // Harvestable Magic Crystal Veins (SM_CAV_OreSpiderCrystal_* at reachable floor/wall Z <= 300 cm)
    // Replaces decorative HISM instances 1:1 with exact catalog transforms & authentic glowing blue crystal shaders.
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
