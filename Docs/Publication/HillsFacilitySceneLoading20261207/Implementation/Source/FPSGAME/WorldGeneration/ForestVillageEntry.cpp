#include "ForestVillageMap.h"
#include "ForestOreHarvest.h"
#include "TemperateHillsWorld.h"
#include "TemperateHillsStreamingPrivate.h"
#include "HillsEntryTrace.h"
#include "HillsUnifiedEntry.h"
#include "HillsBackgroundStreaming.h"
#include "TemperateHillsChapel.h"
#include "TemperateVillageGround.h"
#include "ForestVillageRegion.h"
#include "VillageWallRootDressing.h"
#include "VillageDistantGlow.h"
#include "VillageHouseDoors.h"
#include "VillageWarehouseActor.h"
#include "VillageMechanicalWorkshop.h"
#include "HillsWindmill.h"
#include "HillsTailorWorkshop.h"
#include "HillsTavernCookingStation.h"
#include "QuarryQuestSubsystem.h"
#include "IronMineQuestSubsystem.h"
#include "LumberMillQuestSubsystem.h"
#include "WitchHutOutpostSubsystem.h"
#include "HillsTavernInterior.h"
#include "HillsNightRaidSubsystem.h"
#include "HillsNightReplicationGate.h"
#include "HighVillageDefense.h"
#include "RiverPilotFXSubsystem.h"
#include "../Building/ColdSteelDoor.h"
#include "../Production/ProductionOreRocks.h"
#include "../Production/ProductionHarvestSubsystem.h"
#include "../UI/TransitLoadingSubsystem.h"
#include "../UI/ColdSteelStatusModel.h"
#include "GameFramework/PlayerController.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/NetConnection.h"
#include "Engine/StreamableManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Components/SceneComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "NiagaraSystem.h"
#include "VT/RuntimeVirtualTexture.h"
#include "Materials/MaterialInterface.h"

namespace
{
TAutoConsoleVariable<int32> CVarForestProgressiveEntry(
    TEXT("fps.Hills.ProgressiveEntry"),1,
    TEXT("Use progressive quick entry on the authored forest map. Sampled on entry."));
TAutoConsoleVariable<int32> CVarQuietOutpostShrine(
    TEXT("fps.Hills.QuietOutpostShrine"),1,
    TEXT("Prepare the selected chapel shrine independently for peaceful secured outpost returns. Sampled on entry."));

TAutoConsoleVariable<int32> CVarForestPaceEntryWork(
    TEXT("fps.Hills.PaceEntryWork"),1,
    TEXT("Time-slice village binding and optional hills entry work. Sampled on quick entry."));

FStreamableDelegate TraceLoadCallback(ATemperateHillsWorld* World,FName Event,FString Detail=FString())
{
    if(!HillsEntryTrace::Enabled(World))return {};
    const FGuid Travel=HillsEntryTrace::Id(World);
    return FStreamableDelegate::CreateWeakLambda(World,[World,Travel,Event,Detail=MoveTemp(Detail)]()
    {HillsEntryTrace::MarkFor(World,Travel,Event,Detail);});
}
}

bool ATemperateHillsWorld::UsesForestEntryPacing(UWorld* World)
{
    if(!ForestVillageMap::Is(World))return false;
    for(TActorIterator<ATemperateHillsWorld> It(World);It;++It)
        if(It->Streaming)return It->Streaming->ForestPacing.Enabled;
    // A placed pawn can begin before the hills actor samples the entry mode.
    const auto* GI=World->GetGameInstance();
    const auto* Transit=GI?GI->GetSubsystem<UTransitLoadingSubsystem>():nullptr;
    return Transit && !Transit->IsCompletePreloadSelected() && CVarForestProgressiveEntry.GetValueOnGameThread()!=0 &&
        CVarForestPaceEntryWork.GetValueOnGameThread()!=0;
}

void ATemperateHillsWorld::InitializeVillageDistantGlow()
{
    if(GetNetMode()!=NM_DedicatedServer && VillageSite.bPlaced && !VillageDistantGlow)
    {
        VillageDistantGlow=NewObject<UVillageDistantGlowComponent>(this,TEXT("VillageDistantGlow"));
        AddInstanceComponent(VillageDistantGlow);
        VillageDistantGlow->SetupAttachment(RootComponent);
        VillageDistantGlow->RegisterComponent();
        VillageDistantGlow->InitializeForSite(VillageSite,[this](double X,double Y){ return Height(X,Y); });
    }
}

bool ATemperateHillsWorld::CanBuildForestWallDetails() const
{
    return !Streaming || !Streaming->ProgressiveForestEntry || Streaming->ForestWallAssetsReady;
}

bool ATemperateHillsWorld::CanBuildForestPlanting() const
{
    if(Streaming && Streaming->ForestPacing.Enabled)
        return Streaming->ForestPacing.SceneryDone[static_cast<int32>(FTemperateHillsStreamingState::EForestScenery::Planting)];
    return !Streaming || !Streaming->ProgressiveForestEntry ||
        Streaming->ForestScenery==FTemperateHillsStreamingState::EForestScenery::Finished;
}

bool ATemperateHillsWorld::IsVillageBindingInProgress() const
{
    using EBind=FTemperateHillsStreamingState::FForestEntryPacing::EBind;
    return Streaming && Streaming->ForestPacing.Binding!=EBind::Idle && Streaming->ForestPacing.Binding!=EBind::Finish;
}

void ATemperateHillsWorld::BeginForestVillage()
{
    HillsEntryTrace::StartWorld(this);
    Streaming=MakeShared<FTemperateHillsStreamingState>();
    auto& S=*Streaming;
    if(HillsEntryTrace::Enabled(this))
    {
        HillsEntryTrace::State(this,TEXT("GroundBuilt"),S.ForestGroundBuilt);
        HillsEntryTrace::State(this,TEXT("StructuresAssembled"),S.ForestStructuresAssembled);
        HillsEntryTrace::State(this,TEXT("VillageBuildingsBound"),S.ForestBuildingsBound);
        HillsEntryTrace::State(this,TEXT("VillageSurfaceReady"),bSurfaceReady);
    }
    HillsStreaming::AcquireStreamingBudget();
    bTerrainDestructionEnabled=false;
    const auto* Loading=GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();
    S.ProgressiveForestEntry=CVarForestProgressiveEntry.GetValueOnGameThread()!=0 && Loading && !Loading->IsCompletePreloadSelected();
    S.UnifiedForestEntry=S.ProgressiveForestEntry && HillsUnifiedEntry::IsEnabled(this);
    S.ForestPacing.Enabled=S.ProgressiveForestEntry && CVarForestPaceEntryWork.GetValueOnGameThread()!=0;
    S.RemoteForestDestination=IsQuarryForestArrival() ||
        ForestArrivalOption==TEXT("VisitLumberMill") || ForestArrivalOption==TEXT("VisitWitchHut") ||
        ForestArrivalOption==TEXT("VisitIronMine");
    if(HillsEntryTrace::Enabled(this))HillsEntryTrace::Mark(this,TEXT("ForestArrivalResolved"),ForestArrivalOption.ToString());
    using EScenery=FTemperateHillsStreamingState::EForestScenery;
    TArray<FSoftObjectPath> Paths{Assets->GroundMaterial.ToSoftObjectPath()};
    TArray<FSoftObjectPath> Structures;
    auto& Water=S.ForestSceneryPaths[static_cast<int32>(EScenery::Water)];
    auto& Village=S.ForestSceneryPaths[static_cast<int32>(EScenery::Village)];
    auto& Plants=S.ForestSceneryPaths[static_cast<int32>(EScenery::Planting)];
    Water.Append({ForestPondMaterial.ToSoftObjectPath(),ForestRiverLakeMaterial.ToSoftObjectPath(),ForestRiverLakeSplash.ToSoftObjectPath()});
    if(GetNetMode()!=NM_DedicatedServer)
    {
        Paths.Add(ForestVillageRoadMaterial.ToSoftObjectPath());
        if(!Assets->ValleyFogClass.IsNull()) Water.Add(Assets->ValleyFogClass.ToSoftObjectPath());
        if(!Assets->ValleyFogMaterial.IsNull()) Water.Add(Assets->ValleyFogMaterial.ToSoftObjectPath());
    }
    // Preserve the original list and insertion order. Attribute each newly introduced
    // path to the producer that added it, including paths pulled into the full batch.
    int32 PriorStructureCount=0;
    const bool TraceEntry=HillsEntryTrace::Enabled(this);
    const auto TraceNewStructures=[&](FName Consumer)
    {
        const int32 Added=Structures.Num()-PriorStructureCount;
        if(TraceEntry && Added>0)
        {
            TArray<FSoftObjectPath> NewPaths(Structures.GetData()+PriorStructureCount,Added);
            HillsEntryTrace::Paths(this,Consumer,NewPaths);
        }
        PriorStructureCount=Structures.Num();
    };
    TOptional<int32> SelectedShrine;
    if(S.UnifiedForestEntry && HasAuthority() && WorldId.IsValid())SelectedShrine=Seed;
    TemperateHillsChapel::AddMeshPaths(Structures,this,SelectedShrine);
    TraceNewStructures(TEXT("Structures.Chapel"));
    VillageHouseDoors::AddMeshPaths(Structures);
    TraceNewStructures(TEXT("Structures.HouseDoors"));
    FHillsTavernInterior::AddBlockingMeshPaths(Structures);
    TraceNewStructures(TEXT("Structures.TavernCollision"));
    TemperateVillageGround::AddMeshPaths(Structures);
    TraceNewStructures(TEXT("Structures.VillageGround"));
    // Preload 100m village core sync-loaded meshes asynchronously during Ring-0 settlement I/O
    // so Warehouse/Workshop/Windmill/TailorBench never block the GameThread on disk loads.
    AVillageWarehouseActor::AddAssetPaths(Structures);
    AVillageMechanicalWorkshop::AddAssetPaths(Structures);
    AHillsWindmill::AddAssetPaths(Structures);
    AHillsTailorWorkshop::AddAssetPaths(Structures);
    AHillsTavernCookingStation::AddAssetPaths(Structures);
    TraceNewStructures(TEXT("Structures.VillageFacilities"));
    UVillageWallRootDressing::AddAssetPaths(S.ForestSceneryPaths[static_cast<int32>(EScenery::WallDetails)]);
    UVillageDistantGlowComponent::AddAssetPaths(Village,Structures);
    TraceNewStructures(TEXT("Structures.Lighting"));
    const auto AddPalette=[](TArray<FSoftObjectPath>& Out,const auto& Palette)
    {
        for(const auto& Ref:Palette)
            if(!Ref.IsNull()) Out.AddUnique(Ref.ToSoftObjectPath());
    };
    const int32 SettlementCount=Structures.Num();
    AddPalette(Structures,Assets->Trees);
    Structures.Add(Assets->TrunkCollisionMesh.ToSoftObjectPath());
    TraceNewStructures(TEXT("Structures.TreesAndTrunks"));
    if(!S.UnifiedForestEntry || !ForestOreHarvest::CollectEntryMeshPaths(*this,Structures))
        for(const FSoftObjectPath& OreMesh:ProductionOreRocks::AllMeshes())Structures.AddUnique(OreMesh);
    TraceNewStructures(TEXT("Structures.OreRocks"));
    AddPalette(Plants,Assets->ForestSaplings);
    AddPalette(Plants,Assets->ForestShrubs);
    AddPalette(Plants,Assets->Shrubs);
    AddPalette(Plants,Assets->Grass);
    AddPalette(Plants,Assets->GrassAccents);
    AddPalette(Plants,Assets->MeadowFlowers);
    if(!Assets->VillageColorCache.IsNull()) Paths.Add(Assets->VillageColorCache.ToSoftObjectPath());
    if(!Assets->VillageHeightCache.IsNull()) Paths.Add(Assets->VillageHeightCache.ToSoftObjectPath());
    if(TraceEntry)
    {
        HillsEntryTrace::Paths(this,TEXT("Ground"),Paths);
        HillsEntryTrace::Paths(this,TEXT("Water"),Water);
        HillsEntryTrace::Paths(this,TEXT("VillageDressing"),Village);
        HillsEntryTrace::Paths(this,TEXT("WallDetails"),S.ForestSceneryPaths[static_cast<int32>(EScenery::WallDetails)]);
        HillsEntryTrace::Paths(this,TEXT("Planting"),Plants);
    }
    if(!S.ProgressiveForestEntry)
    {
        Paths.Append(MoveTemp(Structures));
        for(auto& Batch:S.ForestSceneryPaths)Paths.Append(MoveTemp(Batch));
    }
    UE_LOG(LogTemp,Display,TEXT("FOREST_ENTRY core_request progressive=%d ground_or_combined=%d structures=%d"),S.ProgressiveForestEntry,Paths.Num(),Structures.Num());
    const auto Priority=S.ProgressiveForestEntry && GetNetMode()==NM_Standalone
        ? FStreamableManager::AsyncLoadHighPriority : FStreamableManager::DefaultAsyncLoadPriority;
    auto& Manager=UAssetManager::GetStreamableManager();
    const FName CoreStart=S.ProgressiveForestEntry?TEXT("GroundRequestBegin"):TEXT("CombinedRequestBegin");
    const FName CoreCallback=S.ProgressiveForestEntry?TEXT("GroundRequestCallback"):TEXT("CombinedRequestCallback");
    HillsEntryTrace::Mark(this,CoreStart);
    S.Handles.Add(Manager.RequestAsyncLoad(Paths,TraceLoadCallback(this,CoreCallback),Priority));
    RequestLocalForestEntrance();
    // Slot 1 holds building blockers and interactions. Ground can be built
    // as soon as slot 0 arrives, while this and the hidden level are still loading.
    if(S.ProgressiveForestEntry)
    {
        // The saved day/night and invasion are resolved separately. Prefetch the two
        // selected assets now; RestoreSession alone authorizes creation before assembly.
        TSharedPtr<FStreamableHandle> ShrineRequest;
        if(HasAuthority() && S.RemoteForestDestination && WorldId.IsValid() &&
            CVarQuietOutpostShrine.GetValueOnGameThread()!=0 && IsSecuredForestDestination())
        {
            const auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
            if(Raid && Raid->IsEnabled())
            {
                TemperateHillsChapel::AddSelectedShrinePaths(Seed,S.ForestShrinePaths);
                if(!S.ForestShrinePaths.IsEmpty())
                {
                    HillsEntryTrace::Paths(this,TEXT("QuietOutpost.SelectedShrine"),S.ForestShrinePaths);
                    HillsEntryTrace::Mark(this,TEXT("QuietShrineRequestBegin"));
                    ShrineRequest=Manager.RequestAsyncLoad(S.ForestShrinePaths,
                        TraceLoadCallback(this,TEXT("QuietShrineRequestCallback")),Priority);
                    if(!ShrineRequest)S.ForestShrinePaths.Reset();
                }
            }
        }
        const auto OutpostRequest=RequestIndependentOutpostEntry();
        // A safe pad and usable target cannot admit a player while the raid request is still
        // queued behind unrelated settlement assets. Its validation and per-peer gates stay active.
        if(S.OutpostEntry!=FTemperateHillsStreamingState::EOutpostEntry::None ||
            S.ForestLocalEntrance!=FTemperateHillsStreamingState::ELocalEntrance::None)
            if(auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>())Raid->PrioritizeArrivalAssets();
        if(S.UnifiedForestEntry)
        {
            // Every admitted area has its own blockers. The rest of the forest needs
            // the harvesting palette at world activation, not to open the local door.
            TSet<FSoftObjectPath> Scheduled;
            for(const auto& Path:Paths)Scheduled.Add(Path);
            for(int32 I=0;I<Structures.Num();++I)
            {
                const auto& Path=Structures[I];
                if(!Path.IsValid() || Scheduled.Contains(Path))continue;
                Scheduled.Add(Path);
                (I<SettlementCount?S.ForestSettlementPaths:S.ForestHarvestPaths).Add(Path);
            }
        }
        else
        {
            HillsEntryTrace::Mark(this,TEXT("StructuresRequestBegin"));
            S.Handles.Add(Manager.RequestAsyncLoad(Structures,TraceLoadCallback(this,TEXT("StructuresRequestCallback"))));
        }
        // Keep slot 1 as the settlement gate. EndStreaming owns the extra request too.
        if(ShrineRequest)S.Handles.Add(MoveTemp(ShrineRequest));
        if(OutpostRequest)S.Handles.Add(OutpostRequest);
    }
}

void ATemperateHillsWorld::BindForestWaterPresentation()
{
    auto& S=*Streaming;
    if(!ForestWaterPlan || !S.ForestRegion.IsValid() || GetNetMode()==NM_DedicatedServer)return;
    if(auto* FX=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>())
    {
        if(!ForestWaterPlan->Pools.IsEmpty())
        {
            FX->BindForestWater(this,ForestWaterPlan,ForestPondMaterial.Get());
            for(TActorIterator<AForestVillagePoolSurface> It(GetWorld());It;++It)
                It->UseWaterMaterial(FX->GetForestWaterMaterial());
        }
        if(S.ForestRegion->HasRiverLake() || S.ForestRegion->HasPlainsPonds())
        {
            FX->BindForestRiverLake(this,S.ForestRegion.Get(),ForestRiverLakeMaterial.Get(),ForestRiverLakeSplash.Get());
            S.ForestRegion->ApplyRiverLakeWaterMaterial(FX->GetRiverMaterial());
        }
    }
}

void ATemperateHillsWorld::ApplyForestPartRendering(UInstancedStaticMeshComponent& Part)
{
    const UStaticMesh* Mesh=Part.GetStaticMesh();
    if(!Mesh)return;
    const FString MeshName=Mesh->GetName();
    const bool Canopy=MeshName.StartsWith(TEXT("SM_EuropeanHornbeam_Forest_"));
    const bool Hazel=MeshName.StartsWith(TEXT("SM_CommonHazel_Forest_"));
    if(Canopy || Hazel)
    {
        const int32 WpoCap=Canopy?3500:2200;
        if(Part.WorldPositionOffsetDisableDistance==0 || Part.WorldPositionOffsetDisableDistance>WpoCap)
            Part.SetWorldPositionOffsetDisableDistance(WpoCap);
        Part.SetEvaluateWorldPositionOffsetInRayTracing(false);
        Part.ShadowCacheInvalidationBehavior=EShadowCacheInvalidationBehavior::Rigid;
        if(Hazel)
        {
            Part.SetVisibleInRayTracing(false);
            const int32 HazelCap = Part.Bounds.Origin.Y > 68000. ? 28000 : 16000;
            if(Part.InstanceEndCullDistance==0 || Part.InstanceEndCullDistance>HazelCap)
                Part.SetCullDistances(HazelCap*3/4,HazelCap);
        }
    }
    else if(!Part.CastShadow)
    {
        Part.SetEvaluateWorldPositionOffsetInRayTracing(false);
        Part.SetVisibleInRayTracing(false);
    }
}

void ATemperateHillsWorld::AdvanceForestScenery()
{
    using EScenery=FTemperateHillsStreamingState::EForestScenery;
    auto& S=*Streaming;
    if(!S.ProgressiveForestEntry)return;
    if(!S.ForestRenderParts.IsEmpty())
    {
        const double Deadline=FPlatformTime::Seconds()+.0006;
        do
        {
            if(auto* Part=S.ForestRenderParts.Pop(EAllowShrinking::No).Get())ApplyForestPartRendering(*Part);
        }while(!S.ForestRenderParts.IsEmpty() && FPlatformTime::Seconds()<Deadline);
    }
    if(S.ForestScenery==EScenery::Finished)return;
    auto& Paths=S.ForestSceneryPaths[static_cast<int32>(S.ForestScenery)];
    if(!Paths.IsEmpty())
    {
        const TCHAR* const StageNames[]={TEXT("Water"),TEXT("VillageDressing"),TEXT("WallDetails"),TEXT("Planting")};
        static_assert(UE_ARRAY_COUNT(StageNames)==int32(EScenery::Finished));
        const TCHAR* Stage=StageNames[int32(S.ForestScenery)];
        FStreamableDelegate Callback;
        if(HillsEntryTrace::Enabled(this))
        {
            HillsEntryTrace::Mark(this,TEXT("SceneryRequestBegin"),Stage);
            Callback=TraceLoadCallback(this,TEXT("SceneryRequestCallback"),Stage);
        }
        S.ForestSceneryRequest=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,MoveTemp(Callback));
        Paths.Reset();
        if(S.ForestSceneryRequest)
        {
            S.Handles.Add(S.ForestSceneryRequest); // EndStreaming owns cancellation and residency.
            return;
        }
        UE_LOG(LogTemp,Warning,TEXT("FOREST_ENTRY optional scenery request unavailable stage=%d"),int32(S.ForestScenery));
    }
    if(S.ForestSceneryRequest && !S.ForestSceneryRequest->HasLoadCompleted())return;
    S.ForestSceneryRequest.Reset();
    switch(S.ForestScenery)
    {
    case EScenery::Water:
        BindForestWaterPresentation();
        S.ForestScenery=EScenery::Village;
        break;
    case EScenery::Village:
        InitializeVillageDistantGlow();
        S.ForestScenery=EScenery::WallDetails;
        break;
    case EScenery::WallDetails:
        S.ForestWallAssetsReady=true;
        RefreshVillageWallRoots();
        S.ForestScenery=EScenery::Planting;
        break;
    case EScenery::Planting:
        S.ForestScenery=EScenery::Finished;
        break;
    default: break;
    }
}

const TCHAR* ATemperateHillsWorld::StepPacedForestScenery()
{
    using EScenery=FTemperateHillsStreamingState::EForestScenery;
    auto& S=*Streaming;
    auto& P=S.ForestPacing;
    if(S.ForestScenery==EScenery::Finished)return nullptr;
    const auto* PC=GetGameInstance()->GetFirstLocalPlayerController();
    const FVector Position=S.UnifiedForestEntry?HillsUnifiedEntry::ViewAhead(*this):
        (PC && PC->GetPawn()?PC->GetPawn()->GetActorLocation():GetStartLocation());
    const bool InVillage=VillageSite.Near(Position.X,Position.Y,4000.);
    const EScenery Order[]={
        InVillage?EScenery::Village:EScenery::Water,
        InVillage?EScenery::Water:EScenery::Planting,
        InVillage?EScenery::WallDetails:EScenery::Village,
        InVillage?EScenery::Planting:EScenery::WallDetails
    };
    int32 InFlight=0;
    for(const auto& Load:P.SceneryLoads)
        if(Load && !Load->HasLoadCompleted() && !Load->WasCanceled())++InFlight;
    auto* Budget=S.UnifiedForestEntry?GetWorld()->GetSubsystem<UHillsBackgroundStreaming>():nullptr;
    for(const EScenery Stage:Order)
    {
        const int32 Index=static_cast<int32>(Stage);
        if(P.SceneryDone[Index])continue;
        auto& Paths=S.ForestSceneryPaths[Index];
        auto& Load=P.SceneryLoads[Index];
        static const TCHAR* const Names[]={TEXT("Water"),TEXT("VillageDressing"),TEXT("WallDetails"),TEXT("Planting")};
        static_assert(UE_ARRAY_COUNT(Names)==static_cast<int32>(EScenery::Finished));
        if(!Paths.IsEmpty())
        {
            if(InFlight>=2 || (Load && !Load->HasLoadCompleted() && !Load->WasCanceled()))continue;
            if(HillsEntryTrace::Enabled(this))HillsEntryTrace::Mark(this,TEXT("SceneryRequestBegin"),Names[Index]);
            auto& Cursor=P.SceneryPathCursor[Index];
            const int32 Count=Budget?FMath::Min(Budget->BatchSize(EHillsLoadLane::Scenery,true),Paths.Num()-Cursor):Paths.Num()-Cursor;
            TArray<FSoftObjectPath> Batch(Paths.GetData()+Cursor,Count);
            auto OnReady=TraceLoadCallback(this,TEXT("SceneryRequestCallback"),Names[Index]);
            Load=Budget?Budget->Enqueue(EHillsLoadLane::Scenery,MoveTemp(Batch),true,
                FStreamableManager::DefaultAsyncLoadPriority,MoveTemp(OnReady)):
                UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Batch),MoveTemp(OnReady));
            Cursor+=Count;
            if(Cursor==Paths.Num()){Paths.Reset();Cursor=0;}
            if(Load)S.Handles.Add(Load);
            else UE_LOG(LogTemp,Warning,TEXT("FOREST_ENTRY optional scenery request unavailable stage=%s"),Names[Index]);
            return TEXT("RequestScenery");
        }
        if(Load && !Load->HasLoadCompleted() && !Load->WasCanceled())continue;
        // Existing water simulation/height queries are separate. Village consumers need
        // their real building actors; an early outpost may only prefetch those two layers.
        if((Stage==EScenery::Village || Stage==EScenery::WallDetails) && !S.ForestBuildingsBound)continue;
        switch(Stage)
        {
        case EScenery::Water: BindForestWaterPresentation();break;
        case EScenery::Village: InitializeVillageDistantGlow();break;
        case EScenery::WallDetails: S.ForestWallAssetsReady=true;RefreshVillageWallRoots();break;
        case EScenery::Planting: break;
        default: break;
        }
        P.SceneryDone[Index]=true;
        if(HillsEntryTrace::Enabled(this))HillsEntryTrace::Mark(this,TEXT("SceneryLayerApplied"),Names[Index]);
        Load.Reset(); // S.Handles retains residency through the original world lifetime.
        int32 Next=0;
        while(Next<static_cast<int32>(EScenery::Finished) && P.SceneryDone[Next])++Next;
        S.ForestScenery=static_cast<EScenery>(Next);
        return Names[Index];
    }
    return nullptr;
}

bool ATemperateHillsWorld::IsSecuredForestDestination() const
{
    if(IsQuarryForestArrival())return IsQuarryRepaired();
    if(ForestArrivalOption==TEXT("VisitLumberMill"))return IsLumberMillRepaired();
    if(ForestArrivalOption==TEXT("VisitIronMine"))return IsIronMineRepaired();
    return ForestArrivalOption==TEXT("VisitWitchHut") && IsWitchHutOccupied();
}

bool ATemperateHillsWorld::HasSecuredForestEntryGround() const
{
    if(!Streaming || !Streaming->RemoteForestDestination || !Streaming->ProgressiveForestEntry ||
        !Streaming->ForestGroundBuilt || !WorldId.IsValid())return false;
    const auto* Loading=GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();
    if(!Loading || Loading->IsCompletePreloadSelected() || !IsSecuredForestDestination())return false;
    const FVector Start=GetStartLocation();
    return !VillageSite.Near(Start.X,Start.Y,4000.) && Streaming->ForestRegion.IsValid() &&
        Streaming->ForestRegion->IsQuarryEntryVisible(Start,IsQuarryForestArrival());
}

bool ATemperateHillsWorld::HasRemoteForestGround() const
{
    return Streaming && Streaming->ForestStructuresAssembled && HasSecuredForestEntryGround();
}

bool ATemperateHillsWorld::PrepareQuietRemoteRaidRestore()
{
    if(!HasAuthority())return false;
    if(LocalForestRouteActive())
    {
        // RestoreSession already checked the saved clock and unresolved invasion. Never
        // admit a village entrance while a hostile session is still restoring.
        if(!Streaming->ForestEntranceGeometry || !Streaming->ForestGroundBuilt || !ChapelSite.bPlaced)return false;
        return EnsureChapelShrine();
    }
    if(!HasSecuredForestEntryGround())return false;
    if(Streaming->ForestStructuresAssembled)return true; // Preserve ordinary shrine lookup after assembly.
    if(Streaming->Failed || Streaming->Stopping || !ChapelSite.bPlaced || Streaming->ForestShrinePaths.IsEmpty())return false;
    if(IsValid(ChapelShrine))return true;
    for(const FSoftObjectPath& Path:Streaming->ForestShrinePaths)
    {
        const auto* Mesh=Cast<UStaticMesh>(Path.ResolveObject());
        if(!Mesh || Mesh->IsCompiling())return false;
    }
    if(!EnsureChapelShrine())return false;
    if(HillsEntryTrace::Enabled(this))
        HillsEntryTrace::Mark(this,TEXT("QuietRemoteShrineCreated"),GetNameSafe(ChapelShrine.Get()));
    return true;
}

void ATemperateHillsWorld::UpdateRemoteForestAdmission()
{
    if(!Streaming->RemoteForestDestination || !HasAuthority() || !Streaming->ProgressiveForestEntry ||
        (bReady && GetNetMode()==NM_Standalone))return;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now<Streaming->NextRemoteAdmissionCheck)return;
    Streaming->NextRemoteAdmissionCheck=Now+.25;
    const auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
    const bool Ground=HasOutpostAdmissionGround();
    HillsEntryTrace::State(this,TEXT("RemoteGroundEligible"),Ground);
    bool Open=Ground;
    if(Ground && Raid && Raid->IsEnabled())
    {
        const bool Restored=Raid->IsSessionReady();
        HillsEntryTrace::State(this,TEXT("RemoteRaidSessionRestored"),Restored);
        Open=Restored && ((Streaming->UnifiedForestEntry && HillsUnifiedEntry::IsEnabled(this))
            ? Raid->HasSafeLocalEntryState() : Raid->IsQuietForRemoteArrival());
    }
    HillsEntryTrace::State(this,TEXT("RemoteAdmission"),Open);
    const auto Policy=Open?EForestRemoteAdmission::SecuredOutpost:EForestRemoteAdmission::WaitForVillage;
    if(Policy!=RemoteForestAdmission){RemoteForestAdmission=Policy;ForceNetUpdate();}
}

bool ATemperateHillsWorld::IsForestHarvestIOPending() const
{
    return Streaming && Streaming->UnifiedForestEntry && !Streaming->ForestHarvestIOReady;
}

bool ATemperateHillsWorld::HasCompletedForestHarvestTraversal() const
{
    if(!Streaming || !Streaming->UnifiedForestEntry)return bReady && bSurfaceReady;
    if(!bSurfaceReady || !bReady || !Streaming->ForestHarvestIOReady)return false;
    if(Streaming->ForestHarvestGuardFinished)return true;
    const auto* Harvest=GetWorld()->GetSubsystem<UProductionHarvestSubsystem>();
    if(!Harvest || !Harvest->ForestOreTraversalReady(*this))return false;
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
        if(const auto* PC=It->Get())
            if(const APawn* Pawn=PC->GetPawn())
                if(ForestHarvestPassageBlocker(Pawn->GetActorLocation(),Pawn->GetActorLocation(),true))return false;
    return true;
}

bool ATemperateHillsWorld::CanPrepareBoundedForestLanding()
{
    auto& S=*Streaming;
    if(!S.UnifiedForestEntry || !HillsUnifiedEntry::IsEnabled(this) || S.Failed || S.Stopping || !WorldId.IsValid())return false;
    const bool NearVillage=(S.ForestBuildingsBound && !S.RemoteForestDestination) ||
        (LocalForestRouteActive() && S.ForestEntranceChecked &&
        (S.ForestEntryInteraction.IsValid() ||
         (S.ForestLocalEntrance==FTemperateHillsStreamingState::ELocalEntrance::EastGate && !IsVillageWallRepaired())));
    const bool Outpost=S.OutpostEntry!=FTemperateHillsStreamingState::EOutpostEntry::None && HasOutpostAdmissionGround();
    if(!NearVillage && !Outpost)
    {
        S.ForestLandingBlocker=S.ForestLocalEntrance!=FTemperateHillsStreamingState::ELocalEntrance::None
            ?TEXT("正在等候入口门、通道碰撞与交互"):TEXT("正在等候当前落点的据点状态与交互");
        return false;
    }
    const double Now=FPlatformTime::Seconds();
    if(Now<S.ForestLandingProbeAt)return S.ForestLandingHarvestClear;
    S.ForestLandingProbeAt=Now+.2;
    const FVector Start=GetStartLocation();
    bool NeedsTrees=false;
    S.ForestLandingBlocker=ForestHarvestPassageBlocker(Start,Start,true,&NeedsTrees);
    if(S.ForestLandingBlocker)
    {
        if(NeedsTrees && !S.ForestLocalTreeLoad && Assets)
        {
            TArray<FSoftObjectPath> Need;
            for(const auto& Tree:Assets->Trees)if(!Tree.IsNull() && !Tree.IsValid())Need.AddUnique(Tree.ToSoftObjectPath());
            for(const auto& Tree:Assets->ForestSaplings)if(!Tree.IsNull() && !Tree.IsValid())Need.AddUnique(Tree.ToSoftObjectPath());
            if(!Assets->TrunkCollisionMesh.IsNull() && !Assets->TrunkCollisionMesh.IsValid())
                Need.AddUnique(Assets->TrunkCollisionMesh.ToSoftObjectPath());
            if(!Need.IsEmpty())
            {
                S.ForestLocalTreeLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Need),
                    FStreamableDelegate(),FStreamableManager::AsyncLoadHighPriority);
                if(S.ForestLocalTreeLoad)
                {
                    S.Handles.Add(S.ForestLocalTreeLoad);
                    if(auto* Budget=GetWorld()->GetSubsystem<UHillsBackgroundStreaming>())Budget->ObserveEntryRequest(S.ForestLocalTreeLoad);
                }
            }
        }
        if(NeedsTrees)
            if(auto* Harvest=GetWorld()->GetSubsystem<UProductionHarvestSubsystem>())Harvest->PrepareLocalForestTrees(*this,Start);
    }
    S.ForestLandingHarvestClear=S.ForestLandingBlocker==nullptr;
    return S.ForestLandingHarvestClear;
}

void ATemperateHillsWorld::MaintainForestHarvestPassages()
{
    auto& S=*Streaming;
    if(!S.UnifiedForestEntry || !S.ForestGroundBuilt || (!S.ForestEntryReported && !bReady) || S.Failed || S.Stopping)return;
    if(!S.ForestHarvestGuardFinished && HasCompletedForestHarvestTraversal())S.ForestHarvestGuardFinished=true;
    if(S.ForestHarvestGuardFinished && GetNetMode()!=NM_ListenServer)
    {S.ForestHarvestSafePositions.Reset();return;}
    for(auto It=S.ForestHarvestSafePositions.CreateIterator();It;++It)
        if(!It.Key().IsValid() || !It.Key()->GetPawn())It.RemoveCurrent();
    for(auto It=GetWorld()->GetPlayerControllerIterator();It;++It)
    {
        auto* PC=It->Get();
        if(!PC || (!HasAuthority() && !PC->IsLocalController()))continue;
        auto* Pawn=Cast<ACharacter>(PC->GetPawn());
        if(!Pawn)continue;
        const bool Remote=HasAuthority() && !PC->IsLocalController() && ForestRaidHostAssets!=EForestRaidAssetState::Disabled;
        if(Remote && !S.ForestHarvestConfirmedPeers.Contains(PC) && AHillsNightReplicationGate::HasVillageHarvestReceipt(*this,*PC))
            S.ForestHarvestConfirmedPeers.Add(PC);
        const bool PeerUnknown=Remote && !S.ForestHarvestConfirmedPeers.Contains(PC);
        if(S.ForestHarvestGuardFinished && !PeerUnknown){S.ForestHarvestSafePositions.Remove(PC);continue;}
        const FVector Here=Pawn->GetActorLocation();
        FVector* Prior=S.ForestHarvestSafePositions.Find(PC);
        if(!Prior)
        {
            const FVector Origin=GetStartLocation();
            // Late joins may spawn at a teammate. Validate that actual point before retaining it.
            Prior=&S.ForestHarvestSafePositions.Add(PC,ForestHarvestPassageBlocker(Here,Here,!PeerUnknown)?Origin:Here);
        }
        if(FVector::DistSquared2D(*Prior,Here)<FMath::Square(50.))continue;
        const FVector From=FVector::DistSquared2D(*Prior,Here)>FMath::Square(12000.)?Here:*Prior;
        if(!ForestHarvestPassageBlocker(From,Here,!PeerUnknown))
        {
            if(auto* Move=Pawn->GetCharacterMovement();Move->IsMovingOnGround() || Move->IsSwimming())*Prior=Here;
        }
        else
        {
            Pawn->GetCharacterMovement()->StopMovementImmediately();
            if(!Pawn->TeleportTo(*Prior,Pawn->GetActorRotation(),false,false))
                Pawn->TeleportTo(GetStartLocation(),GetStartRotation(),false,false);
        }
    }
}

bool ATemperateHillsWorld::NeedsRemoteBoundary(const APlayerController& Player) const
{
    if(!bSurfaceReady || !Streaming->ForestBuildingsBound)return true;
    if(HasAuthority() && !Player.IsLocalController())
    {
        const auto* Instance=Streaming->VillageLevel.Get();
        const auto* Level=Instance?Instance->GetLoadedLevel():nullptr;
        const auto* Connection=Player.GetNetConnection();
        const bool Initialized=Connection && Level && Connection->ClientHasInitializedLevel(Level);
        HillsEntryTrace::State(this,TEXT("ConnectionVillageInitialized"),Initialized,&Player);
        if(!Initialized || !HasOutpostLevelForPlayer(Player))return true;
    }
    if(Streaming->UnifiedForestEntry && GetNetMode()!=NM_Standalone &&
        !(HasAuthority() && Player.IsLocalController()) && ForestRaidHostAssets!=EForestRaidAssetState::Disabled &&
        HillsUnifiedEntry::IsEnabled(this))
    {
        const auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
        if(Raid && Raid->IsEnabled())return !AHillsNightReplicationGate::HasVillageTraversalReceipt(*this,Player);
    }
    return false;
}

void ATemperateHillsWorld::KeepRemotePlayersOnReadyGround()
{
    for(auto It=Streaming->RemoteSafePositions.CreateIterator();It;++It)
    {
        auto* PC=It.Key().Get();
        if(!PC || !NeedsRemoteBoundary(*PC)){It.RemoveCurrent();continue;}
        auto* Player=Cast<ACharacter>(PC->GetPawn());
        if(!Player)continue;
        const FVector Start=GetStartLocation(),Pos=Player->GetActorLocation();
        const double DistanceSq=FVector::DistSquared2D(Pos,Start);
        auto* Movement=Player->GetCharacterMovement();
        const bool VillageEntrance=Streaming->ForestLocalEntrance!=FTemperateHillsStreamingState::ELocalEntrance::None;
        const bool Stable=VillageEntrance?IsOnLocalEntryGround(Pos,true,PC):DistanceSq<=FMath::Square(3500.);
        const bool Within=VillageEntrance?IsOnLocalEntryGround(Pos,false,PC):DistanceSq<=FMath::Square(4000.);
        if(Stable && (Movement->IsMovingOnGround() || Movement->IsSwimming()))
            It.Value()=Pos;
        else if(!Within)
        {
            Movement->StopMovementImmediately();
            if(!Player->TeleportTo(It.Value(),Player->GetActorRotation(),false,false))
                Player->TeleportTo(Start,GetStartRotation(),false,false);
        }
    }
}

bool ATemperateHillsWorld::HasPreparedForestLanding(const APlayerController& Player,const FVector& AuthorityStart,FName Arrival)
{
    if(!Streaming || Streaming->Failed || Streaming->Stopping || !WorldId.IsValid() || ForestArrivalOption!=Arrival ||
        !Streaming->ForestGroundBuilt || !Streaming->ForestRegion.IsValid() ||
        !Streaming->ForestRegion->IsQuarryEntryVisible(AuthorityStart,IsQuarryForestArrival()))return false;
    if(Arrival==TEXT("VisitIronMine") && !Streaming->ForestRegion->GetVisibleIronMineLevel())return false;
    if(Arrival==TEXT("VisitLumberMill") && !Streaming->ForestRegion->LumberMillLevel.IsNull() &&
        !Streaming->ForestRegion->GetVisibleLumberMillLevel())return false;
    if(Arrival==TEXT("VisitWitchHut") && !Streaming->ForestRegion->WitchHutLevel.IsNull() &&
        !Streaming->ForestRegion->GetVisibleWitchHutLevel())return false;
    FCollisionResponseParams Responses;
    Responses.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
    FHitResult Floor;
    if(!GetWorld()->LineTraceSingleByChannel(Floor,AuthorityStart,AuthorityStart-FVector(0,0,220),ECC_Pawn,
        FCollisionQueryParams(SCENE_QUERY_STAT(ForestInitialLanding),false),Responses) ||
        Floor.ImpactNormal.Z<.70 || !HillsUnifiedEntry::IsFirstViewReady(Floor.GetComponent()))return false;
    if(Streaming->UnifiedForestEntry && !Streaming->ForestHarvestIOReady &&
        ForestHarvestPassageBlocker(AuthorityStart,AuthorityStart,true))return false;
    return ForestInteractionReadyAt(AuthorityStart,&Player);
}

bool ATemperateHillsWorld::ForestInteractionReadyAt(const FVector& Position,const APlayerController* Observer)
{
    auto& S=*Streaming;
    const bool Early=!bSurfaceReady;
    if(Early && HasLocalForestAdmission())
        return IsOnLocalEntryGround(Position,false,Observer);
    if(Early && !(RemoteForestAdmission==EForestRemoteAdmission::SecuredOutpost && HasOutpostAdmissionGround()))return false;
    if(!Early && !S.ForestBuildingsBound)return false;
    if(ForestArrivalOption==TEXT("TutorialStart"))return !Early && S.ForestBuildingsBound;
    // A late join may be positioned at an existing player rather than the initial spawn.
    if(FVector::DistSquared2D(Position,GetStartLocation())>FMath::Square(4000.))return !Early;
    FName Tag=NAME_None;
    if(ForestArrivalOption==TEXT("QuarryCavernReturn"))Tag=TEXT("QuarryCavern.Entrance");
    else if(ForestArrivalOption==TEXT("VisitQuarry"))Tag=TEXT("QuarryCamp.R1");
    else if(ForestArrivalOption==TEXT("VisitLumberMill"))Tag=TEXT("LumberMill.R49");
    else if(ForestArrivalOption==TEXT("VisitWitchHut"))Tag=TEXT("WitchHut.R1");
    else if(ForestArrivalOption==TEXT("VisitIronMine"))Tag=TEXT("IronMine.R1");
    const bool VillageGate=Tag.IsNone() && (ForestArrivalOption==TEXT("VisitVillage"));
    if(VillageGate && !IsVillageWallRepaired())return true; // This save has an open gap instead of a gate.
    if(!S.ForestEntryInteraction.IsValid())
    {
        if(!Tag.IsNone())
        {
            for(TActorIterator<AActor> It(GetWorld());It;++It)
                if(It->ActorHasTag(Tag)){S.ForestEntryInteraction=*It;break;}
        }
        else if(VillageGate)
        {
            const FVector2D EastGate=VillageSite.World(VillageSite.WallHalfSize().X,VillageSite.GateY(1));
            for(TActorIterator<AVillageDefenseSection> It(GetWorld());It;++It)
                if(It->GetOwner()==this && (It->IsA<AVillageDefenseGate>() || It->IsA<AHighVillageGate>()) &&
                    FVector2D::DistSquared(FVector2D(It->GetActorLocation()),EastGate)<FMath::Square(150.))
                {S.ForestEntryInteraction=*It;break;}
        }
        else if(HasAuthority())S.ForestEntryInteraction=ChapelDoor.Get();
        else
        {
            // The chapel leaf is spawned on authority and replicated independently of level visibility.
            const FVector2D DoorXY=ChapelSite.World(-725.*FTemperateChapelSite::AssemblyScale,0.);
            for(TActorIterator<AColdSteelDoor> It(GetWorld());It;++It)
                if(It->GetOwner()==this && FVector2D::DistSquared(FVector2D(It->GetActorLocation()),DoorXY)<FMath::Square(150.))
                {S.ForestEntryInteraction=*It;break;}
        }
    }
    const AActor* Anchor=S.ForestEntryInteraction.Get();
    const bool Registered=Anchor && Anchor->HasActorBegunPlay() && Anchor->GetRootComponent() && Anchor->GetRootComponent()->IsRegistered();
    HillsEntryTrace::State(this,TEXT("InteractionAnchorRegistered"),Registered,Observer);
    if(!Registered)return false;
    if(!Early)return true;
    if(S.OutpostEntry!=FTemperateHillsStreamingState::EOutpostEntry::None)
        return S.OutpostInteractionPrepared && Anchor==S.PreparedOutpostAnchor.Get();
    if(Tag==TEXT("LumberMill.R49"))
    {
        const auto* Quest=GetWorld()->GetSubsystem<ULumberMillQuestSubsystem>();
        return Quest && Quest->IsRestoredEntry(Anchor);
    }
    if(Tag==TEXT("WitchHut.R1"))
    {
        auto* Hut=GetWorld()->GetSubsystem<UWitchHutOutpostSubsystem>();
        return Hut && Hut->PrepareOccupiedEntry(*this,Anchor);
    }
    if(Tag==TEXT("IronMine.R1"))
    {
        const auto* IronMine=GetWorld()->GetSubsystem<UIronMineQuestSubsystem>();
        return IronMine && IronMine->IsRestoredEntry(Anchor);
    }
    const auto* Quarry=GetWorld()->GetSubsystem<UQuarryQuestSubsystem>();
    return Quarry && Quarry->IsRestoredEntry(Anchor);
}

bool ATemperateHillsWorld::CanStreamForestGrass() const
{
    if(!Streaming || !Streaming->ProgressiveForestEntry)return true;
    const auto* Transit=GetGameInstance()->GetSubsystem<UTransitLoadingSubsystem>();
    return Streaming->ForestEntryReported && (!Transit || !Transit->IsHoldingGameplayInput() || Transit->IsCompletePreloadSelected());
}

void ATemperateHillsWorld::NoteForestAdmissionBlocker(const TCHAR* Gate,const TCHAR* Reason,UTransitLoadingSubsystem* Loading)
{
    if(!Streaming || !Streaming->UnifiedForestEntry || Streaming->ForestEntryReported || !Loading ||
        !Loading->IsHoldingGameplayInput() || Loading->IsCompletePreloadSelected())return;
    auto& S=*Streaming;
    const FName Key(Gate);
    const double Now=FPlatformTime::Seconds();
    const bool Changed=S.LastForestBlocker!=Key || S.LastForestAdmissionReason!=Reason;
    S.LastForestBlocker=Key;S.LastForestAdmissionReason=Reason;S.ForestBlockerObservedAt=Now;
    if((Changed && Now>=S.ForestBlockerLogAt-4.) || Now>=S.ForestBlockerLogAt)
    {
        const auto* PC=GetGameInstance()->GetFirstLocalPlayerController();
        S.ForestBlockerLogAt=Now+5.;
        UE_LOG(LogTemp,Display,TEXT("FOREST_ENTRY admission_wait gate=%s detail=%s route=%s pawn=%s regional=%d buildings=%d harvest_io=%d"),
            Gate,Reason,*ForestArrivalOption.ToString(),*GetNameSafe(PC?PC->GetPawn().Get():nullptr),
            int32(RemoteForestAdmission),S.ForestBuildingsBound,S.ForestHarvestIOReady);
    }
    if(Now>=S.ForestBlockerUIAt)
    {
        S.ForestBlockerUIAt=Now+.25;
        Loading->UpdatePreparation(FText::FromString(Reason),S.ForestBuildingsBound?.93f:.7f);
    }
}

bool ATemperateHillsWorld::ForestRaidEntryReady(UTransitLoadingSubsystem* Loading)
{
    auto* Raid=GetWorld()->GetSubsystem<UHillsNightRaidSubsystem>();
    const bool Scoped=Streaming->UnifiedForestEntry && HillsUnifiedEntry::IsEnabled(this);
    if(HasAuthority())
    {
        EForestRaidAssetState Status=EForestRaidAssetState::Preparing;
        if(!Raid || !Raid->IsEnabled())Status=EForestRaidAssetState::Disabled;
        else if(Raid->HasAssetPreparationFailed())Status=EForestRaidAssetState::Failed;
        else if(Raid->AreAssetsReady() && (!Scoped || Raid->CanAdmitRestoredEncounter() || Raid->HasSafeLocalEntryState()))
            Status=EForestRaidAssetState::Ready;
        else if(Scoped && (Raid->HasSafeLocalEntryState() || Raid->CanAdmitRestoredEncounter()))
            Status=EForestRaidAssetState::EntranceReady;
        if(Status!=ForestRaidHostAssets)
        {
            ForestRaidHostAssets=Status;
            ForceNetUpdate();
        }
    }

    const bool HostReady=ForestRaidHostAssets==EForestRaidAssetState::Ready ||
        (Scoped && ForestRaidHostAssets==EForestRaidAssetState::EntranceReady);
    HillsEntryTrace::State(this,TEXT("RaidHostPrepared"),HostReady || ForestRaidHostAssets==EForestRaidAssetState::Disabled);
    if(ForestRaidHostAssets==EForestRaidAssetState::Disabled)return true;
    if(Scoped && Streaming->ForestEntryReported && Loading && !GetWorld()->bIsTearingDown &&
        (ForestRaidHostAssets==EForestRaidAssetState::Failed || (Raid && Raid->HasAssetPreparationFailed())))
    {
        // A failed background roster must expose the existing retry/return controls
        // even when this player has already been handed the peaceful landing.
        Streaming->ForestEntryReported=false;
        Streaming->ForestPawnWaitStart=-1.;
        Loading->BeginHillsPreparation();
    }
    if(Raid && Raid->HasAssetPreparationFailed() && ForestRaidHostAssets!=EForestRaidAssetState::Preparing)
    {
        if(Loading && !Loading->HasPendingSceneRetry())Loading->FailPreparation(
            NSLOCTEXT("ForestRaid","LocalLoadFailed","本机夜袭资源未能载入，请重试或返回主场景。"),
            FSimpleDelegate::CreateUObject(Raid,&UHillsNightRaidSubsystem::RetryAssetPreparation));
        return false;
    }
    if(!HostReady)
    {
        const FText Message=ForestRaidHostAssets==EForestRaidAssetState::Failed
            ? NSLOCTEXT("ForestRaid","HostFailed","房主的夜袭资源未能载入，可等待房主重试或返回主场景。")
            : NSLOCTEXT("ForestRaid","HostPreparing","正在准备村庄夜袭资源…");
        if(Loading)Loading->UpdatePreparation(Message,.96f);
        if(Scoped && ForestRaidHostAssets!=EForestRaidAssetState::Failed)
            NoteForestAdmissionBlocker(TEXT("raid_authority"),HasAuthority() && Raid?Raid->ForestEntryWaitReason():TEXT("正在等候房主确认战况恢复"),Loading);
        return false;
    }
    const bool LocalAssets=Raid && (Scoped?(Raid->AreEntryAssetsReady() ||
        (HasAuthority() && Raid->CanAdmitRestoredEncounter())):Raid->AreAssetsReady());
    HillsEntryTrace::State(this,TEXT("RaidLocalAssetsReady"),LocalAssets);
    if(LocalAssets)
    {
        const bool Admitted=HasAuthority() || (Scoped
            ? AHillsNightReplicationGate::HasPlayableReceipt(*this,GetGameInstance()->GetFirstLocalPlayerController())
            : Raid->HasClientAdmission());
        HillsEntryTrace::State(this,TEXT("RaidLocalAdmission"),Admitted);
        if(Admitted)return true;
    }
    if(Loading)Loading->UpdatePreparation(
        NSLOCTEXT("ForestRaid","ConnectionPreparing","正在准备本机夜袭资源并确认联机同步…"),.96f);
    if(Scoped)NoteForestAdmissionBlocker(LocalAssets?TEXT("raid_peer_receipt"):TEXT("raid_local_assets"),
        LocalAssets?TEXT("正在等候本连接的落点与威胁可见回执"):TEXT("正在准备本机必要的战斗资源"),Loading);
    return false;
}

void ATemperateHillsWorld::FinishForestPlayerEntry(UTransitLoadingSubsystem* Loading)
{
    auto& S=*Streaming;
    if(S.ForestEntryReported || !Loading)return;
    if(!S.ProgressiveForestEntry || Loading->IsCompletePreloadSelected())
    {
        S.ForestEntryReported=true;
        HillsEntryTrace::Mark(this,TEXT("ForestScenePrepared"),TEXT("whole_scene"));
        Loading->CompletePreparation();
        return;
    }
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now<S.NextForestPawnCheck)return;
    S.NextForestPawnCheck=Now+.1;
    if(S.ForestPawnWaitStart<0.)S.ForestPawnWaitStart=Now;
    auto* PC=GetGameInstance()->GetFirstLocalPlayerController();
    auto* Player=PC?Cast<ACharacter>(PC->GetPawn()):nullptr;
    auto* Movement=Player?Player->GetCharacterMovement():nullptr;
    const bool Controlled=Player && PC->PlayerInput && Player->GetWorld()==GetWorld() && Player->GetController()==PC && Player->HasActorBegunPlay();
    const bool CanMove=Controlled && Movement && Movement->MovementMode!=MOVE_None && Movement->IsActive() && Movement->IsComponentTickEnabled();
    HillsEntryTrace::State(this,TEXT("LocalPawnControlled"),Controlled,PC);
    HillsEntryTrace::State(this,TEXT("LocalMovementEnabled"),CanMove,PC);
    bool Walkable=false;
    if(CanMove && S.ForestRegion.IsValid() && S.ForestRegion->IsQuarryEntryVisible(Player->GetActorLocation(),IsQuarryForestArrival()))
    {
        FFindFloorResult Floor;
        Movement->FindFloor(Player->GetActorLocation(),Floor,false);
        Walkable=Floor.IsWalkableFloor() || Movement->IsSwimming();
    }
    HillsEntryTrace::State(this,TEXT("LocalWalkableOrSwimming"),Walkable,PC);
    // Some entry hooks restore an outpost or start a resident load. Only call them
    // once the original walkability predicate passes, exactly once per check.
    const bool CanInteract=Walkable && ForestInteractionReadyAt(Player->GetActorLocation(),PC);
    if(CanInteract && S.UnifiedForestEntry && !S.ForestHarvestIOReady)
        if(const TCHAR* Missing=ForestHarvestPassageBlocker(Player->GetActorLocation(),Player->GetActorLocation(),true))
        {
            NoteForestAdmissionBlocker(TEXT("pawn_harvest"),Missing,Loading);
            return;
        }
    if(!CanInteract)
    {
        if(!Controlled)NoteForestAdmissionBlocker(TEXT("pawn_possession"),TEXT("正在等候本机角色和输入接管"),Loading);
        else if(!CanMove)NoteForestAdmissionBlocker(TEXT("pawn_movement"),TEXT("正在等候角色移动组件"),Loading);
        else if(!Walkable)NoteForestAdmissionBlocker(TEXT("pawn_walkable"),TEXT("正在等候角色脚下可走地面或水面"),Loading);
        else NoteForestAdmissionBlocker(TEXT("pawn_interaction"),TEXT("正在等候实际落点的交互对象"),Loading);
    }
    if(Walkable)HillsEntryTrace::State(this,TEXT("LocalInteractionReady"),CanInteract,PC);
    if(CanInteract)
    {
        S.ForestEntryReported=true;
        if(!bSurfaceReady)
        {
            S.RemoteSafePositions.FindOrAdd(PC)=Player->GetActorLocation();
            if(auto* Model=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>())
                {
                    if(HasLocalForestAdmission())Model->PostNotice(TEXT("入口已就绪"),TEXT("可在入口通道移动并交互，村庄就绪后开放通行。"));
                    else Model->PostNotice(TEXT("据点已就绪"),TEXT("可在落点周围 40 米内移动和交互。村庄加载完毕后自动开放通行。"));
                }
            UE_LOG(LogTemp,Display,TEXT("FOREST_ENTRY remote_playable elapsed=%.3fs"),FPlatformTime::Seconds()-StartSeconds);
        }
        UE_LOG(LogTemp,Display,TEXT("FOREST_ENTRY playable pawn=%s elapsed=%.3fs"),*GetNameSafe(Player),FPlatformTime::Seconds()-StartSeconds);
        HillsEntryTrace::Mark(this,TEXT("ForestScenePrepared"),bSurfaceReady?TEXT("village"):(HasLocalForestAdmission()?TEXT("village_entrance"):TEXT("secured_outpost")));
        Loading->CompletePreparation();
    }
    else if(bSurfaceReady && Now-S.ForestPawnWaitStart>90.)
    {
        S.Failed=true;
        HillsEntryTrace::Mark(this,TEXT("ForestFailed"),TEXT("pawn_ground_or_interaction_timeout"));
        UE_LOG(LogTemp,Warning,TEXT("FOREST_ENTRY timeout pawn=%s walkable=%d interaction=%s"),
            *GetNameSafe(Player),Walkable,*GetNameSafe(S.ForestEntryInteraction.Get()));
        Loading->FailPreparation(FText::FromString(TEXT("丘陵角色、落点碰撞或附近交互未就绪，请返回后重试。")));
    }
}
