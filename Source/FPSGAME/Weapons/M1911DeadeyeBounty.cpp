#include "M1911DeadeyeBounty.h"
#include "GunsmithSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"

bool M1911DeadeyeBounty::MatchesMesh(const USkeletalMesh* Mesh)
{
    if (!Mesh)
        return false;
    const FString Path = Mesh->GetPathName();
    return Path == FactoryMeshPath || Path == MeshPath
        || Path == LeftMeshPath || Path == DualRightMeshPath || Path == DualLeftMeshPath
        || Path == DualMW19RightMeshPath || Path == DualMW19LeftMeshPath;
}

bool M1911DeadeyeBounty::Matches(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool M1911DeadeyeBounty::InstalledOn(const USkeletalMeshComponent* Host)
{
    if (!Host || !Host->GetSkeletalMeshAsset())
        return false;
    const FString Path = Host->GetSkeletalMeshAsset()->GetPathName();
    return Path == MeshPath || Path == LeftMeshPath || Path == DualRightMeshPath || Path == DualLeftMeshPath
        || Path == DualMW19RightMeshPath || Path == DualMW19LeftMeshPath;
}

bool M1911DeadeyeBounty::IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == Weapon && Parts.FindRef(Slot) == Id;
}

bool M1911DeadeyeBounty::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

void M1911DeadeyeBounty::ShowFactoryGrip(USkeletalMeshComponent* Host, bool bVisible)
{
    if (!InstalledOn(Host))
        return;
    const auto* Asset = Host->GetSkeletalMeshAsset();
    const auto* Render = Asset ? Asset->GetResourceForRendering() : nullptr;
    if (!Render)
        return;
    const FName TargetSlot(GripSlotName);
    for (int32 L = 0; L < Render->LODRenderData.Num(); ++L)
    {
        const auto& Sections = Render->LODRenderData[L].RenderSections;
        for (int32 S = 0; S < Sections.Num(); ++S)
        {
            const int32 M = Sections[S].MaterialIndex;
            if (Asset->GetMaterials().IsValidIndex(M) && Asset->GetMaterials()[M].MaterialSlotName == TargetSlot)
                Host->ShowMaterialSection(M, S, bVisible, L);
        }
    }
}
