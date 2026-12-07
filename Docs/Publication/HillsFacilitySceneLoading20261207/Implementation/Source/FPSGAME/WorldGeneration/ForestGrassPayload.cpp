#include "ForestGrassPayload.h"
#include "ForestVillageRegion.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "PCGGraph.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "HAL/FileManager.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#endif

bool AForestVillageRegion::HasGrassRecipe(bool bPlains) const
{
    return bPlains ? (PlainsGrassGraph || !PlainsGrassPages.Graph.IsNull()) :
        (NearGrassGraph || !NearGrassPages.Graph.IsNull());
}

bool AForestVillageRegion::PrepareFullEntryGrass(bool& bFailed)
{
    bFailed=false;
    if(NearGrassPages.Graph.IsNull() && PlainsGrassPages.Graph.IsNull())return true;
    if(!FullEntryGrassLoad)
    {
        TArray<FSoftObjectPath> Paths;
        for(const FForestGrassPages* Layer:{&NearGrassPages,&PlainsGrassPages})
        {
            if(Layer->Graph.IsNull())continue;
            Paths.AddUnique(Layer->Graph.ToSoftObjectPath());
            for(const auto& Page:Layer->Pages)Paths.Add(Page.ToSoftObjectPath());
        }
        FullEntryGrassLoad=UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths),FStreamableDelegate());
    }
    if(!FullEntryGrassLoad || FullEntryGrassLoad->WasCanceled() || FullEntryGrassLoad->HasError())
    {bFailed=true;return false;}
    return FullEntryGrassLoad->HasLoadCompleted();
}

bool AForestVillageRegion::GrassPageAwaitingRetry(bool bPlains,int32 Tile) const
{
    const auto& Retries=bPlains?PlainsPageRetries:NearPageRetries;
    const double* RetryAt=Retries.Find(Tile/FForestGrassPages::TilesPerPage);
    return RetryAt && FPlatformTime::Seconds()<*RetryAt;
}

UPCGGraph* AForestVillageRegion::LoadGrassCellRecipe(bool bPlains,int32 Tile,bool bImmediate)
{
    if(UPCGGraph* Inline=bPlains?PlainsGrassGraph.Get():NearGrassGraph.Get())return Inline;
    const auto& Archive=bPlains?PlainsGrassPages:NearGrassPages;
    const int32 Page=Tile/FForestGrassPages::TilesPerPage;
    if(Tile<0 || !Archive.Pages.IsValidIndex(Page) || Archive.Pages[Page].IsNull() || Archive.Graph.IsNull())return nullptr;
    auto& Retries=bPlains?PlainsPageRetries:NearPageRetries;
    if(!bImmediate && GrassPageAwaitingRetry(bPlains,Tile))return nullptr;
    auto& Loads=bPlains?PlainsPageLoads:NearPageLoads;
    if(!Loads.Contains(Page))
    {
        // Retain pages supporting live PCG cells. Old pages are eligible for collection
        // after camera travel; split-screen cameras share the same active cell maps.
        if(Loads.Num()>=8)
        {
            TSet<int32> Live;
            if(bPlains)
                for(const auto& Pair:PlainsGrassCells)
                    Live.Add((Pair.Key.Y*PlainsGrassTiles.X+Pair.Key.X)/FForestGrassPages::TilesPerPage);
            else
                for(const auto& Pair:GrassCells)
                    Live.Add((Pair.Key.Y*64+Pair.Key.X)/FForestGrassPages::TilesPerPage);
            for(auto It=Loads.CreateIterator();It;++It)
                if(!Live.Contains(It.Key()))
                {
                    if(It.Value() && !It.Value()->HasLoadCompleted())It.Value()->CancelHandle();
                    It.RemoveCurrent();
                }
        }
        TArray<FSoftObjectPath> Targets{Archive.Graph.ToSoftObjectPath(),Archive.Pages[Page].ToSoftObjectPath()};
        Loads.Add(Page,UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Targets),FStreamableDelegate()));
    }
    const auto Handle=Loads.FindChecked(Page);
#if WITH_EDITOR
    // Only explicit editor baking uses the synchronous path. Gameplay and viewport
    // ticking return until their original camera-cell request is ready.
    if(bImmediate && Handle && !Handle->WasCanceled() && !Handle->HasLoadCompleted())Handle->WaitUntilComplete();
#endif
    if(Handle && !Handle->WasCanceled() && !Handle->HasLoadCompleted())return nullptr;
    if(!Handle || Handle->WasCanceled() || !Archive.Graph.IsValid() || !Archive.Pages[Page].IsValid())
    {
        UE_LOG(LogTemp,Warning,TEXT("HILLS_GRASS page unavailable: %s"),*Archive.Pages[Page].ToString());
        Loads.Remove(Page);Retries.Add(Page,FPlatformTime::Seconds()+15.);
        return nullptr;
    }
    Retries.Remove(Page);
    return Archive.Graph.Get();
}

TConstArrayView<uint8> AForestVillageRegion::GrassCellMask(bool bPlains,int32 Tile,int32 TileCount,int32 TileBytes) const
{
    if(Tile<0 || Tile>=TileCount)return {};
    const auto& Inline=bPlains?PlainsGrassMask:NearGrassMask;
    if(Inline.Num()==int64(TileCount)*TileBytes)return MakeArrayView(Inline.GetData()+Tile*TileBytes,TileBytes);
    const auto& Archive=bPlains?PlainsGrassPages:NearGrassPages;
    const int32 Page=Tile/FForestGrassPages::TilesPerPage;
    const auto* Payload=Archive.Pages.IsValidIndex(Page)?Archive.Pages[Page].Get():nullptr;
    const int32 NumTiles=FMath::Min(FForestGrassPages::TilesPerPage,TileCount-Page*FForestGrassPages::TilesPerPage);
    if(!Payload || Payload->Mask.Num()!=NumTiles*TileBytes)return {};
    return MakeArrayView(Payload->Mask.GetData()+(Tile%FForestGrassPages::TilesPerPage)*TileBytes,TileBytes);
}

void AForestVillageRegion::ReleaseGrassPages(bool bPlains)
{
    auto& Loads=bPlains?PlainsPageLoads:NearPageLoads;
    for(auto& Pair:Loads)
        if(Pair.Value && !Pair.Value->HasLoadCompleted())Pair.Value->CancelHandle();
    Loads.Reset();
    (bPlains?PlainsPageRetries:NearPageRetries).Reset();
}

#if WITH_EDITOR
namespace
{
bool SaveMaskPages(const FString& Root,const TCHAR* Prefix,const TArray<uint8>& Mask,int32 TileCount,
    int32 TileBytes,UPCGGraph* Graph,FForestGrassPages& Archive,FString& Error)
{
    if(Mask.IsEmpty() && !Archive.Graph.IsNull() && Archive.Pages.Num()==FMath::DivideAndRoundUp(TileCount,FForestGrassPages::TilesPerPage))return true;
    if(!Graph || TileCount<=0 || Mask.Num()!=int64(TileCount)*TileBytes)
    {
        Error=FString::Printf(TEXT("%s grass mask or graph unavailable"),Prefix);return false;
    }
    Archive.Graph=Graph;Archive.Pages.Reset();
    for(int32 First=0;First<TileCount;First+=FForestGrassPages::TilesPerPage)
    {
        const FString Name=FString::Printf(TEXT("%s_%03d"),Prefix,First/FForestGrassPages::TilesPerPage);
        const FString PkgName=Root/TEXT("Grass")/Name;
        const int32 Size=FMath::Min(FForestGrassPages::TilesPerPage,TileCount-First)*TileBytes;
        const uint8* Data=Mask.GetData()+First*TileBytes;
        UForestGrassPayload* Payload=nullptr;
        if(FPackageName::DoesPackageExist(PkgName))
        {
            Payload=LoadObject<UForestGrassPayload>(nullptr,*(PkgName+TEXT(".")+Name));
            if(!Payload || Payload->Mask.Num()!=Size || FMemory::Memcmp(Payload->Mask.GetData(),Data,Size))
            {Error=TEXT("Different existing grass payload: ")+PkgName;return false;}
        }
        else
        {
            UPackage* Package=CreatePackage(*PkgName);
            Payload=NewObject<UForestGrassPayload>(Package,*Name,RF_Public|RF_Standalone);
            Payload->Mask.Append(Data,Size);
            FAssetRegistryModule::AssetCreated(Payload);
            Package->MarkPackageDirty();
            FSavePackageArgs Save;Save.TopLevelFlags=RF_Public|RF_Standalone;
            const FString Filename=FPackageName::LongPackageNameToFilename(PkgName,FPackageName::GetAssetPackageExtension());
            IFileManager::Get().MakeDirectory(*FPaths::GetPath(Filename),true);
            if(!UPackage::SavePackage(Package,Payload,*Filename,Save))
            {Error=TEXT("Could not save grass payload: ")+PkgName;return false;}
        }
        Archive.Pages.Add(TSoftObjectPtr<UForestGrassPayload>(Payload));
    }
    return true;
}
}

bool AForestVillageRegion::ExternalizeEntryGrass(const FString& PackageRoot,FString& Error,int64& OutRawBytes)
{
    OutRawBytes=0;
    FForestGrassPages Near=NearGrassPages,Plains=PlainsGrassPages;
    if(!SaveMaskPages(PackageRoot,TEXT("Near"),NearGrassMask,64*64,40*46,NearGrassGraph,Near,Error) ||
        !SaveMaskPages(PackageRoot,TEXT("Plains"),PlainsGrassMask,PlainsGrassTiles.X*PlainsGrassTiles.Y,
            42*46,PlainsGrassGraph,Plains,Error))return false;
    OutRawBytes=int64(NearGrassMask.Num())+PlainsGrassMask.Num();
    if(!OutRawBytes)return true;
    Modify();
    NearGrassPages=MoveTemp(Near);PlainsGrassPages=MoveTemp(Plains);
    NearGrassGraph=nullptr;NearGrassMask.Empty();
    PlainsGrassGraph=nullptr;PlainsGrassMask.Empty();
    MarkPackageDirty();
    return true;
}
#endif
