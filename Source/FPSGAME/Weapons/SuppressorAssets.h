#pragma once
#include "CoreMinimal.h"

// Upgraded 4K PBR suppressors (Model R2 / Game R3):
//   - NT4-S         (`true` / `suppressor`)          replaces legacy suppressor
//   - KESTREL-9K    (`tactical_suppressor`)          replaces legacy tactical_suppressor
//   - VEX-30M Heavy (`vex_30m_heavy`)                NEW Legendary universal suppressor
// Legacy `multi_caliber_suppressor` remains untouched.
// Covers all 17 target weapons: Assault Rifles (7), LMGs (PKM/M249/LMG201), Pistols (3), Snipers/DMRs (3), Saiga-12K (1).
// Remaining Shotguns (Super90/M870) and Revolvers/Deagle retain legacy assets.
namespace SuppressorAssets
{
inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/Suppressors_20261220");
inline constexpr const TCHAR* VexHeavyId = TEXT("vex_30m_heavy");
inline constexpr float VexEmpoweredCritDamageBonus = 0.50f;

inline bool IsVexHeavy(const FString& Key)
{
    return Key == VexHeavyId;
}

inline bool IsUpgradedKey(const FString& Key)
{
    return Key == TEXT("true") || Key == TEXT("suppressor")
        || Key == TEXT("tactical_suppressor")
        || Key == VexHeavyId;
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

inline bool SupportsWeapon(const FString& Definition)
{
    return FamilyForWeapon(Definition) != nullptr;
}

inline const TCHAR* PrefixForKey(const FString& Key)
{
    if (Key == VexHeavyId) return TEXT("VEX30M");
    if (Key == TEXT("tactical_suppressor")) return TEXT("KESTREL9K");
    return TEXT("NT4S");
}

inline FString MeshPathForFamily(const TCHAR* Family, const FString& Key)
{
    if (!Family || !IsUpgradedKey(Key)) return {};
    return FString::Printf(TEXT("%s/Meshes/SM_%s_%s"), Root, PrefixForKey(Key), Family);
}

inline FString MeshPath(const FString& Definition, const FString& Key)
{
    return MeshPathForFamily(FamilyForWeapon(Definition), Key);
}

inline float TipLengthCM(const FString& Definition, const FString& Key)
{
    const bool bVex = (Key == VexHeavyId);
    const bool bTac = (Key == TEXT("tactical_suppressor"));
    if (Definition == TEXT("ue_ash12"))         return bVex ? 20.40f : (bTac ? 19.02f : 19.10f);
    if (Definition == TEXT("ue_m24"))           return bVex ? 21.00f : (bTac ? 19.551f : 19.53f);
    if (Definition == TEXT("ue_saiga12k"))      return bVex ? 20.00f : (bTac ? 18.62f : 18.60f);
    if (Definition == TEXT("ue_g18"))           return bVex ? 14.05f : (bTac ? 12.684f : 12.67f);
    if (Definition == TEXT("ue_m1911") || Definition == TEXT("ue_pit_viper2011"))
        return bVex ? 14.40f : (bTac ? 13.034f : 13.02f);
    if (Definition == TEXT("ue_desert_eagle"))
        return bVex ? 15.80f : (bTac ? 14.2974f : 14.5424f);
    if (Definition == TEXT("ue_pkm_lowpoly"))   return bVex ? 20.70f : (bTac ? 19.2924f : 19.272f);
    if (Definition == TEXT("ue_m249"))          return bVex ? 20.40f : (bTac ? 18.62f : 18.60f);
    if (Definition == TEXT("ue_lmg201"))        return bVex ? 20.15f : (bTac ? 18.72f : 18.70f);
    return bVex ? 20.00f : (bTac ? 18.62f : 18.60f);
}

inline const TCHAR* AllFamilies[] = {
    TEXT("Rifle"), TEXT("AKM"), TEXT("QBZ191"), TEXT("HK416"), TEXT("ASH12"),
    TEXT("M24"), TEXT("S12K"), TEXT("M1911"), TEXT("G18"), TEXT("PitViper2011"), TEXT("DesertEagle"),
    TEXT("PKM"), TEXT("M249"), TEXT("LMG201"),
};
}
