#include "A762Amethyst.h"
#include "A762AmethystComponent.h"
#include "A762EMRail.h"
#include "A762WeaponAssets.h"
#include "GunsmithSystem.h"
#include "../FPSGAMECharacter.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

bool A762Amethyst::InstalledOn(const USkeletalMeshComponent* Host)
{
    return Host && Host->GetSkeletalMeshAsset() && Host->GetSkeletalMeshAsset()->GetPathName() == MeshPath;
}

bool A762Amethyst::InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith)
{
    return Item.Definition == Weapon && Gunsmith && Gunsmith->Installed(Item).FindRef(Slot) == Id;
}

const TCHAR* A762Amethyst::ResolveBodyMeshPath(const FString& Body)
{
    if (Body == Id)
        return MeshPath;
    if (Body == A762EMRail::Id)
        return A762EMRail::MeshPath;
    return A762WeaponAssets::MeshPath;
}

void A762Amethyst::HandleBulletKill(AFPSGAMECharacter* Shooter, UColdSteelStatusModel* Model, AActor* Victim)
{
    if (!Shooter || !Shooter->HasAuthority() || !Model || !Victim || Victim == Shooter)
        return;
    if (Victim->ActorHasTag(TEXT("Friendly")) || Victim->ActorHasTag(TEXT("Companion")))
        return;
    if (auto* Comp = Shooter->FindComponentByClass<UA762AmethystComponent>())
    {
        Comp->NotifyKill();
    }
}
