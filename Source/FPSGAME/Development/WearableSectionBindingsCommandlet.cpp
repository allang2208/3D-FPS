#include "WearableSectionBindingsCommandlet.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/FileManager.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshRenderData.h"

namespace WearableSectionBindings
{
static bool AppendMesh(const FString& Package, FString& Output)
{
    if (!Package.StartsWith(TEXT("/Game/")) || !FPackageName::IsValidLongPackageName(Package))
        return false;

    const FString ObjectPath = Package + TEXT(".") + FPackageName::GetShortName(Package);
    USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *ObjectPath);
    if (!Mesh || Mesh->GetPathName() != ObjectPath)
        return false;

    FAssetCompilingManager::Get().FinishAllCompilation();
    const FSkeletalMeshModel* Source = Mesh->GetImportedModel();
    const FSkeletalMeshRenderData* Render = Mesh->GetResourceForRendering();
    if (!Source || !Render || Render->LODRenderData.IsEmpty())
        return false;

    const auto& Materials = Mesh->GetMaterials();
    for (int32 LOD = 0; LOD < Render->LODRenderData.Num(); ++LOD)
    {
        const auto& Level = Render->LODRenderData[LOD];
        if (Level.RenderSections.IsEmpty() || !Source->LODModels.IsValidIndex(LOD))
            return false;

        const auto& Imported = Source->LODModels[LOD].Sections;
        const auto* Info = Mesh->GetLODInfo(LOD);
        for (int32 Index = 0; Index < Level.RenderSections.Num(); ++Index)
        {
            const auto& Section = Level.RenderSections[Index];
            const int32 AuthorSlot = Imported.IsValidIndex(Index) ? int32(Imported[Index].MaterialIndex) : INDEX_NONE;
            const bool bHasOverride = Info && Info->LODMaterialMap.IsValidIndex(Index);
            const int32 OverrideSlot = bHasOverride ? Info->LODMaterialMap[Index] : INDEX_NONE;
            // Follow the same valid-remap rule as the player body and resource preparation.
            const int32 RenderSlot = Section.MaterialIndex;
            const int32 Effective = Mesh->IsValidMaterialIndex(OverrideSlot) ? OverrideSlot : RenderSlot;
            const bool bBound = Materials.IsValidIndex(Effective);
            const FString Slot = bBound ? Materials[Effective].MaterialSlotName.ToString() : FString();
            const UMaterialInterface* Material = bBound ? Materials[Effective].MaterialInterface.Get() : nullptr;
            Output += FString::Printf(TEXT("%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%u\t%d\t%s\t%s\n"),
                *Package, LOD, Index, AuthorSlot, RenderSlot, int32(bHasOverride), OverrideSlot, Effective,
                uint32(Section.NumTriangles), int32(Section.bDisabled), *Slot, *GetPathNameSafe(Material));
        }
    }
    return true;
}
}
#endif

int32 UWearableSectionBindingsCommandlet::Main(const FString& Params)
{
#if WITH_EDITOR
    FString Directory;
    if (!FParse::Value(*Params, TEXT("WearData="), Directory))
        return 2;
    Directory = FPaths::ConvertRelativePathToFull(Directory);
    const FString Work = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Work"));
    if (!FPaths::CollapseRelativeDirectories(Directory) || !FPaths::IsUnderDirectory(Directory, Work))
        return 3;

    const FString Result = Directory / TEXT("sections.tsv");
    TArray<FString> Packages;
    if (IFileManager::Get().FileExists(*Result)
        || !FFileHelper::LoadFileToStringArray(Packages, *(Directory / TEXT("meshes.txt"))) || Packages.IsEmpty())
        return 4;

    FString Output = TEXT("package\tlod\tsection\timported\trender\thasOverride\toverride\teffective\ttriangles\tdisabled\tslot\tmaterial\n");
    int32 Count = 0;
    for (const FString& Package : Packages)
    {
        if (!WearableSectionBindings::AppendMesh(Package, Output))
        {
            UE_LOG(LogTemp, Error, TEXT("Cannot read wearable render data: %s"), *Package);
            return 5;
        }
        if (++Count % 6 == 0)
            CollectGarbage(RF_NoFlags);
    }
    UE_LOG(LogTemp, Display, TEXT("Read %d wearable skeletal meshes"), Count);
    return FFileHelper::SaveStringToFile(Output, *Result, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM,
        &IFileManager::Get(), FILEWRITE_NoReplaceExisting) ? 0 : 6;
#else
    return 1;
#endif
}
