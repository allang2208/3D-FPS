#include "HK416SilentHunter.h"
#include "HK416HeavyHydraulic.h"
#include "GunsmithSystem.h"
#include "WeaponPresentationMaterials.h"
#include "../Characters/FPSModularOutfitComponent.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "Rendering/SkeletalMeshRenderData.h"

bool HK416SilentHunter::MatchesMesh(const USkeletalMesh* Mesh)
{
    if (!Mesh)
        return false;
    const FString Path = Mesh->GetPathName();
    return Path == FactoryMeshPath || Path == MeshPath || Path == HK416HeavyHydraulic::MeshPath;
}

bool HK416SilentHunter::Matches(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool HK416SilentHunter::InstalledOn(const USkeletalMeshComponent* Host)
{
    return Host && Host->GetSkeletalMeshAsset() && Host->GetSkeletalMeshAsset()->GetPathName() == MeshPath;
}

bool HK416SilentHunter::IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == Weapon && Parts.FindRef(Slot) == Id;
}

bool HK416SilentHunter::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

const TCHAR* HK416SilentHunter::ResolveBodyMeshPath(const FString& Body)
{
    if (Body == Id)
        return MeshPath;
    if (Body == HK416HeavyHydraulic::Id)
        return HK416HeavyHydraulic::MeshPath;
    return FactoryMeshPath;
}

void HK416SilentHunter::Apply(USkeletalMeshComponent* Host, const FString& Body)
{
    if (!Host || !Matches(Host))
        return;

    const USkeletalMesh* Current = Host->GetSkeletalMeshAsset();
    if (!Current)
        return;

    const TCHAR* TargetPath = ResolveBodyMeshPath(Body);
    if (Current->GetPathName() == TargetPath)
        return;

    USkeletalMesh* Next = LoadObject<USkeletalMesh>(nullptr, TargetPath);
    if (!Next || Next->GetSkeleton() != Current->GetSkeleton())
        return;

    // Preserve ONLY 1P outfit arm overrides; clear all weapon MIDs so zero materials leak across swaps.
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

    // Preserve hidden factory attachment sections per LOD by MaterialSlotName across differing slot layouts.
    // On 1P owner viewmodels, let UFPSModularOutfitComponent own arm-section visibility.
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
        if (AActor* Owner = Host->GetOwner())
            if (auto* Outfit = Owner->FindComponentByClass<UFPSModularOutfitComponent>())
                Outfit->RefreshSources(true);
}
