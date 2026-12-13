#include "WeaponTracerStyle.h"
#include "AKMRedRidge.h"
#include "A762EMRail.h"
#include "A762Amethyst.h"

EWeaponTracerStyle WeaponTracerStyle::FromParts(const FString& Definition,const TMap<FString,FString>& Parts)
{
    if(Definition==AKMRedRidge::Weapon && Parts.FindRef(AKMRedRidge::Slot)==AKMRedRidge::Id)
        return EWeaponTracerStyle::RedRidge;
    if(Definition==A762Amethyst::Weapon && Parts.FindRef(A762Amethyst::Slot)==A762Amethyst::Id)
        return EWeaponTracerStyle::Amethyst;
    if(Definition==A762EMRail::Weapon && Parts.FindRef(A762EMRail::Slot)==A762EMRail::Id)
        return EWeaponTracerStyle::EMRail;
    return EWeaponTracerStyle::Standard;
}

EWeaponTracerStyle WeaponTracerStyle::FromMesh(FName Definition,const USkeletalMeshComponent* Mesh)
{
    if(!Mesh)return EWeaponTracerStyle::Standard;
    if(Definition==A762Amethyst::Weapon && A762Amethyst::InstalledOn(Mesh))return EWeaponTracerStyle::Amethyst;
    if(Definition==A762EMRail::Weapon && A762EMRail::InstalledOn(Mesh))return EWeaponTracerStyle::EMRail;
    if(Definition==AKMRedRidge::Weapon && AKMRedRidge::InstalledOn(Mesh))return EWeaponTracerStyle::RedRidge;
    return EWeaponTracerStyle::Standard;
}
