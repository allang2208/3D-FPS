#include "HK416HeavyHydraulic.h"
#include "GunsmithSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

bool HK416HeavyHydraulic::MatchesMesh(const USkeletalMesh* Mesh)
{
    if (!Mesh)
        return false;
    const FString Path = Mesh->GetPathName();
    return Path == MeshPath;
}

bool HK416HeavyHydraulic::Matches(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool HK416HeavyHydraulic::InstalledOn(const USkeletalMeshComponent* Host)
{
    return Host && Host->GetSkeletalMeshAsset() && Host->GetSkeletalMeshAsset()->GetPathName() == MeshPath;
}

bool HK416HeavyHydraulic::IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == Weapon && Parts.FindRef(Slot) == Id;
}

bool HK416HeavyHydraulic::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}
