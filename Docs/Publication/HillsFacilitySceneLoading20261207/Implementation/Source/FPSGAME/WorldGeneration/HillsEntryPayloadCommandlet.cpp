#include "HillsEntryPayloadCommandlet.h"

#if WITH_EDITOR
#include "ForestVillageRegion.h"
#include "AssetCompilingManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/World.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/SavePackage.h"
#endif

UHillsEntryPayloadCommandlet::UHillsEntryPayloadCommandlet()
{
    UseCommandletResultAsExitCode=true;
}

int32 UHillsEntryPayloadCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    FString Batch,Revision;
    if(!FParse::Value(*Params,TEXT("Batch="),Batch) || !FParse::Value(*Params,TEXT("Revision="),Revision) ||
        Revision.Len()!=13 || Revision[0]!='V')return 1;
    for(int32 I=1;I<Revision.Len();++I)if(!FChar::IsHexDigit(Revision[I]))return 1;
    const FString Map=TEXT("/Game/GameMaps/L_ForestPathVillage");
    const FString Filename=FPaths::ConvertRelativePathToFull(FPackageName::LongPackageNameToFilename(Map,FPackageName::GetMapPackageExtension()));
    const FString Expected=FPaths::ConvertRelativePathToFull(Batch/TEXT("Host/Content/GameMaps/L_ForestPathVillage.umap"));
    if(!FPaths::IsSamePath(Filename,Expected))
    {UE_LOG(LogTemp,Error,TEXT("HILLS_ENTRY_ARCHIVE expected private file %s, resolved %s"),*Expected,*Filename);return 1;}
    const int64 Before=IFileManager::Get().FileSize(*Filename);
    UPackage* Package=LoadPackage(nullptr,*Map,LOAD_None);
    UWorld* World=Package?UWorld::FindWorldInPackage(Package):nullptr;
    if(!World || !World->PersistentLevel || Before<=0)return 2;
    Package->FullyLoad();
    AForestVillageRegion* Region=nullptr;
    int64 Instances=0;int32 MeshComponents=0,Actors=0;
    for(AActor* Actor:World->PersistentLevel->Actors)
    {
        if(!IsValid(Actor))continue;
        ++Actors;
        if(auto* Candidate=Cast<AForestVillageRegion>(Actor))
        {
            if(Region)return 2;
            Region=Candidate;
        }
        for(const auto* Mesh:TInlineComponentArray<UInstancedStaticMeshComponent*>(Actor))
        {++MeshComponents;Instances+=Mesh->GetInstanceCount();}
    }
    if(!Region || Instances<=0)return 2;
    const FString Root=TEXT("/Game/ForestEntryPayloads/")+Revision;
    FString Error;int64 ArchivedPoints=0,GrassBytes=0;
    const bool Archived=Region->ArchiveEntryPCGOutputs(Root,true,Error,ArchivedPoints) &&
        Region->ExternalizeEntryGrass(Root,Error,GrassBytes);
    FAssetCompilingManager::Get().FinishAllCompilation();
    if(!Archived){UE_LOG(LogTemp,Error,TEXT("HILLS_ENTRY_ARCHIVE %s"),*Error);return 3;}
    Package->MarkPackageDirty();
    FSavePackageArgs Args;Args.TopLevelFlags=RF_Standalone;
    if(!UPackage::SavePackage(Package,World,*Filename,Args))return 4;
    const int64 After=IFileManager::Get().FileSize(*Filename);
    if(After<=0 || After>=Before || ArchivedPoints<=0 || GrassBytes<=0)
    {UE_LOG(LogTemp,Error,TEXT("HILLS_ENTRY_ARCHIVE staging did not remove the expected payloads"));return 5;}
    auto Report=MakeShared<FJsonObject>();
    Report->SetStringField(TEXT("status"),TEXT("authored"));
    Report->SetStringField(TEXT("package"),Map);Report->SetStringField(TEXT("payload_root"),Root);
    Report->SetNumberField(TEXT("before_bytes"),Before);Report->SetNumberField(TEXT("after_bytes"),After);
    Report->SetNumberField(TEXT("archived_points"),ArchivedPoints);Report->SetNumberField(TEXT("grass_bytes"),GrassBytes);
    Report->SetNumberField(TEXT("actors"),Actors);Report->SetNumberField(TEXT("instanced_mesh_components"),MeshComponents);
    Report->SetNumberField(TEXT("instances"),Instances);
    FString Json;FJsonSerializer::Serialize(Report,TJsonWriterFactory<>::Create(&Json));
    if(!FFileHelper::SaveStringToFile(Json,*(Batch/TEXT("map-authored.json")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))return 6;
    UE_LOG(LogTemp,Display,TEXT("HILLS_ENTRY_ARCHIVE saved map %lld -> %lld bytes; points=%lld grass=%lld"),
        Before,After,ArchivedPoints,GrassBytes);
    return 0;
#else
    return 1;
#endif
}
