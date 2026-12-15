#include "M16AstralOrrery.h"
#include "GunsmithSystem.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

bool M16AstralOrrery::MatchesMesh(const USkeletalMesh* Mesh)
{
    return Mesh && Mesh->GetPathName() == MeshPath;
}

bool M16AstralOrrery::InstalledOn(const USkeletalMeshComponent* Host)
{
    return Host && MatchesMesh(Host->GetSkeletalMeshAsset());
}

bool M16AstralOrrery::IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts)
{
    return Definition == Weapon && Parts.FindRef(Slot) == Id;
}

bool M16AstralOrrery::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}
