#include "ForestVillageRegion.h"
#include "PCGDataAsset.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Data/PCGBasePointData.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"
#include "Metadata/PCGMetadata.h"
#include "Misc/PackageName.h"
#include "PCGComponent.h"
#include "UObject/SavePackage.h"
#include "UObject/UnrealType.h"
#endif

UPCGDataAsset* AForestVillageRegion::LoadArchivedThemeOutput(FName ThemeComponent) const
{
#if WITH_EDITOR
    if(const auto* Ref=ArchivedThemeOutputs.Find(ThemeComponent))return Ref->LoadSynchronous();
#endif
    return nullptr;
}

#if WITH_EDITOR
bool AForestVillageRegion::ArchiveEntryPCGOutputs(const FString& PackageRoot,bool bInitialMigration,FString& Error,int64& PointCount)
{
    static const FName Names[]={TEXT("SurroundingForestPCG"),TEXT("RoadLandscapePCG"),
        TEXT("RiverLakeLandscapePCG"),TEXT("PlainsLandscapePCG")};
    auto* Property=FindFProperty<FStructProperty>(UPCGComponent::StaticClass(),TEXT("GeneratedGraphOutput"));
    if(!Property || Property->Struct!=FPCGDataCollection::StaticStruct())
    {Error=TEXT("Unsupported PCG output property");return false;}
    TMap<UPCGComponent*,UPCGDataAsset*> Prepared;
    PointCount=0;
    for(FName ComponentName:Names)
    {
        UPCGComponent* Component=FindObjectFast<UPCGComponent>(this,ComponentName);
        if(!Component || !Component->GetGraph() || Component->IsGenerating() ||
            Component->GenerationTrigger!=EPCGComponentGenerationTrigger::GenerateOnDemand)
        {Error=TEXT("Expected a baked, on-demand theme: ")+ComponentName.ToString();return false;}
        const auto& Output=Component->GetGeneratedGraphOutput();
        if(Output.TaggedData.IsEmpty())
        {
            if(!bInitialMigration || ArchivedThemeOutputs.Contains(ComponentName))continue;
            Error=TEXT("Missing baked theme output: ")+ComponentName.ToString();return false;
        }
        const FString Name=TEXT("DA_")+ComponentName.ToString()+TEXT("_Output");
        const FString Path=PackageRoot/TEXT("PCG")/Name;
        if(FPackageName::DoesPackageExist(Path))
        {Error=TEXT("Refusing to overwrite an archive: ")+Path;return false;}
        UPackage* Package=CreatePackage(*Path);
        auto* Archive=NewObject<UPCGDataAsset>(Package,*Name,RF_Public|RF_Standalone|RF_Transactional);
        Archive->Name=ComponentName.ToString();
        Archive->Data=Output;
        int64 ThemePoints=0;
        TMap<const UPCGData*,UPCGData*> Copies;
        for(auto& Tagged:Archive->Data.TaggedData)
        {
            const UPCGData* Original=Tagged.Data.Get();
            const auto* Points=Cast<UPCGBasePointData>(Original);
            if(!Points){Error=TEXT("Unsupported theme output in ")+Name;return false;}
            auto*& Copy=Copies.FindOrAdd(Original);
            if(!Copy)
            {
                Copy=DuplicateObject<UPCGData>(Original,Archive);
                const auto* NewPoints=Cast<UPCGBasePointData>(Copy);
                if(!NewPoints || NewPoints->GetNumPoints()!=Points->GetNumPoints())
                {Error=TEXT("Could not preserve PCG points in ")+Name;return false;}
                const UPCGMetadata* OriginalMetadata=Points->ConstMetadata();
                const UPCGMetadata* Metadata=NewPoints->ConstMetadata();
                if(OriginalMetadata && (!Metadata || Metadata==OriginalMetadata ||
                    !Metadata->IsIn(Archive) || Metadata->GetItemCountForChild()!=OriginalMetadata->GetItemCountForChild()))
                {Error=TEXT("PCG metadata is not independently archived in ")+Name;return false;}
                for(const UPCGMetadata* Parent=Metadata;Parent;Parent=Parent->GetParent())
                    if(Parent->GetOutermost()==GetOutermost())
                    {Error=TEXT("PCG archive still depends on map-owned metadata: ")+Name;return false;}
                Copy->ClearFlags(RF_Transient|RF_Standalone);
                ThemePoints+=Points->GetNumPoints();
            }
            Tagged.Data=Copy;
        }
        Package->MarkPackageDirty();
        FAssetRegistryModule::AssetCreated(Archive);
        FSavePackageArgs Save;
        Save.TopLevelFlags=RF_Public|RF_Standalone;
        const FString Filename=FPackageName::LongPackageNameToFilename(Path,FPackageName::GetAssetPackageExtension());
        IFileManager::Get().MakeDirectory(*FPaths::GetPath(Filename),true);
        if(!UPackage::SavePackage(Package,Archive,*Filename,Save))
        {Error=TEXT("Could not save independent PCG archive ")+Path;return false;}
        PointCount+=ThemePoints;
        Prepared.Add(Component,Archive);
        UE_LOG(LogTemp,Display,TEXT("HILLS_ENTRY_ARCHIVE theme=%s unique_outputs=%d points=%lld"),*ComponentName.ToString(),Copies.Num(),ThemePoints);
    }
    // Only the debug/output collection is detached. The graph, generated flag,
    // managed resources, instance identities and actual collision all stay in the map.
    for(const auto& Item:Prepared)
    {
        ArchivedThemeOutputs.Add(Item.Key->GetFName(),TSoftObjectPtr<UPCGDataAsset>(Item.Value));
        Property->ContainerPtrToValuePtr<FPCGDataCollection>(Item.Key)->Reset();
    }
    if(!Prepared.IsEmpty())MarkPackageDirty();
    return true;
}

bool AForestVillageRegion::ArchiveRebakedPCGOutputs()
{
    if(ArchivedThemeOutputs.IsEmpty())return true;
    const FString Root=TEXT("/Game/ForestEntryPayloads/Rebakes/R")+FGuid::NewGuid().ToString(EGuidFormats::Digits);
    FString Error;int64 Count=0;
    if(ArchiveEntryPCGOutputs(Root,false,Error,Count))return true;
    UE_LOG(LogTemp,Error,TEXT("HILLS_ENTRY_ARCHIVE %s"),*Error);
    return false;
}
#endif
