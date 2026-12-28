#pragma once
#include "CoreMinimal.h"

// Upgraded 4K PBR M7-3B (brake) & KRS-42 (titanium_brake) muzzle brakes (Model R2 / Game R3 + LMG R1/R2).
// Covers all 17 active target weapons: Assault Rifles (7), LMGs (PKM/M249/LMG201), Pistols (3), Snipers/DMRs (3), Saiga-12K (1).
// Remaining Shotguns (Super90/M870) retain their legacy assets until rebuilt.
namespace MuzzleBrakeAssets
{
inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/MuzzleBrakes_20261220");

inline bool IsUpgradedKey(const FString& Key)
{
    return Key == TEXT("brake") || Key == TEXT("titanium_brake");
}

inline const TCHAR* FamilyForWeapon(const FString& Definition)
{
    if (Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_m16a2") || Definition == TEXT("ue_a762")
        || Definition == TEXT("ue_svd") || Definition == TEXT("ue_svch"))
        return TEXT("Rifle");
    if (Definition == TEXT("ue_akm"))           return TEXT("AKM");
    if (Definition == TEXT("ue_qbz191"))        return TEXT("QBZ191");
    if (Definition == TEXT("ue_hk416"))         return TEXT("HK416");
    if (Definition == TEXT("ue_ash12"))         return TEXT("ASH12");
    if (Definition == TEXT("ue_m24"))           return TEXT("M24");
    if (Definition == TEXT("ue_saiga12k"))      return TEXT("S12K");
    if (Definition == TEXT("ue_m1911"))         return TEXT("M1911");
    if (Definition == TEXT("ue_g18"))           return TEXT("G18");
    if (Definition == TEXT("ue_pit_viper2011")) return TEXT("PitViper2011");
    if (Definition == TEXT("ue_desert_eagle"))  return TEXT("DesertEagle");
    if (Definition == TEXT("ue_pkm_lowpoly"))   return TEXT("PKM");
    if (Definition == TEXT("ue_m249"))          return TEXT("M249");
    if (Definition == TEXT("ue_lmg201"))        return TEXT("LMG201");
    return nullptr;
}

inline FString MeshPathForFamily(const TCHAR* Family, const FString& Key)
{
    if (!Family || !IsUpgradedKey(Key)) return {};
    const TCHAR* Prefix = Key == TEXT("titanium_brake") ? TEXT("KRS42") : TEXT("M73B");
    return FString::Printf(TEXT("%s/Meshes/SM_%s_%s"), Root, Prefix, Family);
}

inline FString MeshPath(const FString& Definition, const FString& Key)
{
    return MeshPathForFamily(FamilyForWeapon(Definition), Key);
}

inline float TipLengthCM(const FString& Definition, const FString& Key)
{
    const bool bComp = Key == TEXT("titanium_brake");
    if (Definition == TEXT("ue_ash12"))         return bComp ? 7.45f : 7.80f;
    if (Definition == TEXT("ue_m24") || Definition == TEXT("ue_saiga12k"))
        return bComp ? 7.25f : 6.80f;
    if (Definition == TEXT("ue_g18"))           return bComp ? 4.3065f : 4.009f;
    if (Definition == TEXT("ue_m1911") || Definition == TEXT("ue_pit_viper2011"))
        return bComp ? 3.6975f : 3.40f;
    if (Definition == TEXT("ue_desert_eagle"))
        return bComp ? 4.32305f : 4.04f;
    if (Definition == TEXT("ue_pkm_lowpoly"))   return bComp ? 7.55f : 7.10f;
    if (Definition == TEXT("ue_lmg201"))        return bComp ? 7.35f : 6.90f;
    return bComp ? 7.25f : 6.80f;
}

inline const TCHAR* AllFamilies[] = {
    TEXT("Rifle"), TEXT("AKM"), TEXT("QBZ191"), TEXT("HK416"), TEXT("ASH12"),
    TEXT("M24"), TEXT("S12K"), TEXT("M1911"), TEXT("G18"), TEXT("PitViper2011"), TEXT("DesertEagle"),
    TEXT("PKM"), TEXT("M249"), TEXT("LMG201"),
};
}
