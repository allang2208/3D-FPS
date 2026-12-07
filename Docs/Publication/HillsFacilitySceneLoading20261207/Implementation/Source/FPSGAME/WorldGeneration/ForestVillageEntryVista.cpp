#include "ForestVillageEntryVista.h"
#include "HillsUnifiedEntry.h"
#include "TemperateHillsWorld.h"
#include "Async/Async.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/Level.h"
#include "Engine/LevelStreaming.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMemory.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace ForestVillageEntryVista
{
namespace
{
enum class ESite : uint8 { Tavern, Smith, Carpenter, Windmill, Bakery, Gunshop };
enum class EVariant : uint8 { Both, Ruined, Repaired };
struct FShell
{
    FSoftObjectPath Mesh;
    TArray<FSoftObjectPath> Materials;
    FTransform Pose;
    ESite Site{};
    EVariant Variant{};
    int32 KiB=0;
    TWeakObjectPtr<UStaticMeshComponent> Visible;
};

bool ReadVariant(const FString& Label,const TSet<FString>& Tags,ESite& Site,EVariant& Variant)
{
    Variant=EVariant::Ruined;
    if(Label==TEXT("Village_Blacksmith_Ruined") && Tags.Contains(TEXT("VillageShop.Ruined")))Site=ESite::Smith;
    else if(Label==TEXT("Village_Carpenter_Ruined") && Tags.Contains(TEXT("VillageCarpenter.Ruined")))Site=ESite::Carpenter;
    else if(Label==TEXT("Village_Carpenter_Common")){Site=ESite::Carpenter;Variant=EVariant::Both;}
    else if(Label==TEXT("Village_05_Windmill") && Tags.Contains(TEXT("VillageWindmill.Ruin")))Site=ESite::Windmill;
    else if(Label==TEXT("Village_06_Bakery") && Tags.Contains(TEXT("VillageBakery.Ruin")))Site=ESite::Bakery;
    else if(Label==TEXT("Village_09_Gunshop") && Tags.Contains(TEXT("VillageGunshop.Ruin")))Site=ESite::Gunshop;
    else if(Label==TEXT("Village_02_Tavern"))
    {
        Site=ESite::Tavern;
        if(Tags.Contains(TEXT("VillageTavern.Common")))Variant=EVariant::Both;
        else if(Tags.Contains(TEXT("VillageTavern.Repaired")))Variant=EVariant::Repaired;
        else if(!Tags.Contains(TEXT("VillageTavern.Ruined")))return false;
    }
    else return false;
    return true;
}

TArray<FShell> ReadManifest()
{
    const FString Root=FPaths::ProjectContentDir()/TEXT("WorldGeneration/TemperateHills");
    FString Text;
    TSharedPtr<FJsonObject> Data;
    if(!FFileHelper::LoadFileToString(Text,*(Root/TEXT("FixedLayout/village-entry-vista.json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Data) || !Data)return {};
#if WITH_EDITOR
    // During authoring the map can move or restyle a shop independently of this recipe.
    const FString Map=Root/TEXT("AbandonedVillage/L_AbandonedVillage.umap");
    if(IFileManager::Get().FileSize(*Map)!=Data->GetIntegerField(TEXT("map_size")) ||
        IFileManager::Get().GetTimeStamp(*Map).ToUnixTimestamp()!=Data->GetIntegerField(TEXT("map_mtime")))return {};
#endif
    TArray<FShell> Shells;
    for(const auto& Value:Data->GetArrayField(TEXT("groups")))
    {
        const auto Row=Value->AsObject();
        if(!Row)continue;
        const auto& P=Row->GetArrayField(TEXT("pose"));
        if(P.Num()!=10)continue;
        TSet<FString> Tags;
        for(const auto& Tag:Row->GetArrayField(TEXT("tags")))Tags.Add(Tag->AsString());
        FShell Shell;
        if(!ReadVariant(Row->GetStringField(TEXT("label")),Tags,Shell.Site,Shell.Variant))continue;
        const auto At=[&P](int32 I){return P[I]->AsNumber();};
        Shell.Pose=FTransform(FQuat(At(3),At(4),At(5),At(6)),FVector(At(0),At(1),At(2)),FVector(At(7),At(8),At(9)));
        Shell.Mesh=FSoftObjectPath(Row->GetStringField(TEXT("proxy")));
        Shell.KiB=Row->GetIntegerField(TEXT("kib"));
        for(const auto& Material:Row->GetArrayField(TEXT("materials")))Shell.Materials.Emplace(Material->AsString());
        if(!Shell.Pose.ContainsNaN() && Shell.Mesh.IsValid() && Shell.KiB>0)Shells.Add(MoveTemp(Shell));
    }
    return Shells;
}

bool ShowVariant(const ATemperateHillsWorld& Hills,const FShell& Shell)
{
    if(Shell.Variant==EVariant::Both)return true;
    bool Repaired=false;
    switch(Shell.Site)
    {
    case ESite::Tavern:Repaired=Hills.IsTavernRepaired();break;
    case ESite::Carpenter:Repaired=Hills.IsVillageCarpenterRepaired();break;
    case ESite::Smith:Repaired=Hills.IsVillageBlacksmithRepaired();break;
    case ESite::Windmill:Repaired=Hills.IsWindmillRepaired();break;
    case ESite::Bakery:Repaired=Hills.IsBakeryRepaired();break;
    case ESite::Gunshop:Repaired=Hills.IsGunshopRepaired();break;
    }
    return (Shell.Variant==EVariant::Repaired)==Repaired;
}
}

struct FState
{
    TWeakObjectPtr<ATemperateHillsWorld> Owner;
    TWeakObjectPtr<ULevelStreaming> Level;
    TFuture<TArray<FShell>> Recipe;
    TArray<FShell> Shells;
    TSharedPtr<FStreamableHandle> Load;
    FDelegateHandle LevelAdded;
    bool Finished=false,MayRequest=true;
    double NextPump=0.;

    void Close()
    {
        Finished=true;
        if(LevelAdded.IsValid())
        {
            FWorldDelegates::LevelAddedToWorld.Remove(LevelAdded);LevelAdded.Reset();
        }
        if(Load)
        {
            if(!Load->HasLoadCompleted())Load->CancelHandle();
            Load.Reset();
        }
        for(auto& Shell:Shells)
            if(auto* Part=Shell.Visible.Get())Part->DestroyComponent();
        Shells.Reset();
    }
    ~FState(){Close();}

    void LevelArrived(ULevel* Shown,UWorld* World)
    {
        if(!Shown || !Owner.IsValid() || Owner->GetWorld()!=World)return;
        if((Level.IsValid() && Level->GetLoadedLevel()==Shown) ||
            Shown->GetOutermost()->GetName().EndsWith(TEXT("HillsAbandonedVillage")))Close();
    }
};

void Release(TSharedPtr<FState>& State)
{
    if(State)State->Close();
    State.Reset();
}

void Pump(ATemperateHillsWorld& Hills,TSharedPtr<FState>& State,ULevelStreaming* Village)
{
    if(State && State->Finished)return;
    if(!HillsUnifiedEntry::IsEnabled(&Hills) || !Hills.WorldId.IsValid() ||
        Hills.GetNetMode()==NM_DedicatedServer || GUsingNullRHI || !FApp::CanEverRender() || (Village && Village->IsLevelVisible()))
    {
        if(State)State->Close();
        return;
    }
    if(!State)
    {
        State=MakeShared<FState>();State->Owner=&Hills;
        State->LevelAdded=FWorldDelegates::LevelAddedToWorld.AddSP(State.ToSharedRef(),&FState::LevelArrived);
        State->Recipe=Async(EAsyncExecution::ThreadPool,[](){return ReadManifest();});
    }
    State->Level=Village;
    const double Now=FPlatformTime::Seconds();
    if(Now<State->NextPump)return;
    State->NextPump=Now+.20;
    if(State->Recipe.IsValid())
    {
        if(!State->Recipe.IsReady())return;
        State->Shells=State->Recipe.Get();State->Recipe=TFuture<TArray<FShell>>();
        if(State->Shells.IsEmpty()){State->Close();return;}
    }
    const auto& Site=Hills.GetVillageSite();
    const FTransform Placement(FVector(Site.Axis,0.).Rotation(),Site.Ground);
    const FVector Eye=HillsUnifiedEntry::ViewAhead(Hills);
    FShell* Candidate=nullptr;
    double Best=MAX_dbl;
    for(auto& Shell:State->Shells)
    {
        // The authority owns the repair snapshot. A client can start streaming
        // before all repair properties arrive; show only invariant groups there.
        if((!Hills.HasAuthority() && Shell.Variant!=EVariant::Both) || !ShowVariant(Hills,Shell))
        {
            if(auto* Old=Shell.Visible.Get())Old->DestroyComponent();
            Shell.Visible.Reset();
            continue;
        }
        if(Shell.Visible.IsValid())continue;
        const auto Pose=Shell.Pose*Placement;
        const double D2=FVector::DistSquared2D(Eye,Pose.GetTranslation());
        // These authored exteriors contain no interiors, moving doors or windows.
        // The renderer also enforces this minimum if the camera subsequently moves.
        if(D2<FMath::Square(2200.))continue;
        if(auto* Mesh=Cast<UStaticMesh>(Shell.Mesh.ResolveObject()))
        {
            if(Mesh->IsCompiling() || !Mesh->GetRenderData())continue;
            auto* Part=NewObject<UStaticMeshComponent>(&Hills,NAME_None,RF_Transient);
            Part->SetMobility(EComponentMobility::Movable);Part->SetupAttachment(Hills.GetRootComponent());
            Part->SetRelativeTransform(Pose.GetRelativeTransform(Hills.GetRootComponent()->GetComponentTransform()));
            Part->SetGenerateOverlapEvents(false);Part->SetCanEverAffectNavigation(false);
            Part->SetCastShadow(false);Part->SetAffectDistanceFieldLighting(false);Part->bAffectDynamicIndirectLighting=false;
            Part->bVisibleInReflectionCaptures=false;Part->bVisibleInRealTimeSkyCaptures=false;Part->SetVisibleInRayTracing(false);
            Part->MinDrawDistance=2200.f;Part->SetStaticMesh(Mesh);
            Part->SetCollisionProfileName(TEXT("NoCollision"));
            Hills.AddInstanceComponent(Part);Part->RegisterComponent();
            Shell.Visible=Part;
            return; // At most one registration per pump.
        }
        // Borrow resident finishes. A distant preview must not pull another building's
        // materials and texture dependencies ahead of collision and the encounter.
        if(State->MayRequest && Shell.KiB<=4500 && D2<Best &&
            !Shell.Materials.ContainsByPredicate([](const FSoftObjectPath& P){return !P.ResolveObject();}))
        {Candidate=&Shell;Best=D2;}
    }
    if(Candidate && FPlatformMemory::GetStats().AvailablePhysical>=2ull*1024*1024*1024)
    {
        State->MayRequest=false;
        State->Load=UAssetManager::GetStreamableManager().RequestAsyncLoad(Candidate->Mesh,FStreamableDelegate(),
            FStreamableManager::DefaultAsyncLoadPriority-1);
    }
}
}
