#include "DesertEagleSovereignPyre.h"
#include "DesertEagleFerro.h"
#include "DesertEagleAssets.h"
#include "GunsmithSystem.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "Rendering/SkeletalMeshRenderData.h"

bool DesertEagleSovereignPyre::MatchesMesh(const USkeletalMesh* Mesh)
{
    if (!Mesh)
        return false;
    const FString Path = Mesh->GetPathName();
    return DesertEagleFerro::IsMesh(Mesh) || Path == FactoryMeshPath || Path == MeshPath
        || Path == DualRightMeshPath || Path == DualLeftMeshPath;
}

bool DesertEagleSovereignPyre::Matches(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool DesertEagleSovereignPyre::InstalledOn(const USkeletalMeshComponent* Host)
{
    if (!Host || !Host->GetSkeletalMeshAsset())
        return false;
    const FString Path = Host->GetSkeletalMeshAsset()->GetPathName();
    return Path == MeshPath || Path == DualRightMeshPath || Path == DualLeftMeshPath;
}

bool DesertEagleSovereignPyre::IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == Weapon && Parts.FindRef(Slot) == Id;
}

bool DesertEagleSovereignPyre::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

const TCHAR* DesertEagleSovereignPyre::ResolveBodyMeshPath(const FString& Body)
{
    if (Body == DesertEagleFerro::Id) return DesertEagleFerro::MeshPath;
    return Body == Id ? MeshPath : FactoryMeshPath;
}

void DesertEagleSovereignPyre::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    if (!Host || !DesertEagleAssets::Matches(Host))
        return;

    const USkeletalMesh* Current = Host->GetSkeletalMeshAsset();
    if (!Current)
        return;

    // Only swap single-wield rigs here; dual-wield loads its matching L/R mesh directly in PistolDualEquipment.
    const FString CurrentPath = Current->GetPathName();
    if (CurrentPath != FactoryMeshPath && CurrentPath != MeshPath && CurrentPath != DesertEagleFerro::MeshPath)
        return;

    const TCHAR* TargetPath = ResolveBodyMeshPath(Body);
    if (CurrentPath == TargetPath)
        return;

    USkeletalMesh* Next = LoadObject<USkeletalMesh>(nullptr, TargetPath);
    if (!Next || Next->GetSkeleton() != Current->GetSkeleton())
        return;

    // Preserve ONLY 1P outfit arm overrides; clear weapon MIDs so zero materials leak across swaps.
    TMap<FName, UMaterialInterface*> PreservedArmOverrides;
    const TArray<FSkeletalMaterial>& CurrentMaterials = Current->GetMaterials();
    for (int32 M = 0; M < CurrentMaterials.Num(); ++M)
    {
        if (WeaponPresentationMaterials::IsArmSection(CurrentMaterials[M])
            && Host->OverrideMaterials.IsValidIndex(M) && Host->OverrideMaterials[M] != nullptr)
        {
            PreservedArmOverrides.Add(CurrentMaterials[M].MaterialSlotName, Host->OverrideMaterials[M]);
        }
    }

    // Preserve hidden factory magazine sections per LOD by MaterialSlotName (e.g. M_DE50_Magazine when ext_mag mounted).
    TArray<TSet<FName>> HiddenSlotsByLOD;
    if (const FSkeletalMeshRenderData* CurrentRender = Current->GetResourceForRendering())
    {
        HiddenSlotsByLOD.SetNum(CurrentRender->LODRenderData.Num());
        for (int32 L = 0; L < CurrentRender->LODRenderData.Num(); ++L)
        {
            const auto& Sections = CurrentRender->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (CurrentMaterials.IsValidIndex(MatIdx) && !Host->IsMaterialSectionShown(MatIdx, L))
                {
                    if (Host->bOnlyOwnerSee && WeaponPresentationMaterials::IsArmSection(CurrentMaterials[MatIdx]))
                        continue;
                    HiddenSlotsByLOD[L].Add(CurrentMaterials[MatIdx].MaterialSlotName);
                }
            }
        }
    }

    DesertEagleFerro::ResetSeats(Host);
    Host->EmptyOverrideMaterials();
    Host->SetSkinnedAssetAndUpdate(Next, false);

    for (int32 L = 0; L < Next->GetLODNum(); ++L)
        Host->ShowAllMaterialSections(L);

    const TArray<FSkeletalMaterial>& NextMaterials = Next->GetMaterials();
    for (int32 M = 0; M < NextMaterials.Num(); ++M)
    {
        if (UMaterialInterface* const* SavedArm = PreservedArmOverrides.Find(NextMaterials[M].MaterialSlotName))
            Host->SetMaterial(M, *SavedArm);
    }

    if (const FSkeletalMeshRenderData* NextRender = Next->GetResourceForRendering())
    {
        for (int32 L = 0; L < NextRender->LODRenderData.Num(); ++L)
        {
            const int32 SrcLOD = FMath::Min(L, HiddenSlotsByLOD.Num() - 1);
            if (SrcLOD < 0)
                continue;
            const auto& Sections = NextRender->LODRenderData[L].RenderSections;
            for (int32 S = 0; S < Sections.Num(); ++S)
            {
                const int32 MatIdx = Sections[S].MaterialIndex;
                if (NextMaterials.IsValidIndex(MatIdx) && HiddenSlotsByLOD[SrcLOD].Contains(NextMaterials[MatIdx].MaterialSlotName))
                    Host->ShowMaterialSection(MatIdx, S, false, L);
            }
        }
    }

    if (Host->bOnlyOwnerSee)
    {
        if (AActor* Owner = Host->GetOwner())
        {
            if (auto* Outfit = Owner->FindComponentByClass<UFPSModularOutfitComponent>())
                Outfit->RefreshSources(true);
        }
    }
}
