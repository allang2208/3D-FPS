#pragma once

#include "CoreMinimal.h"

// The SD-01 assembly is authored in the BL-01 contact frame. Its own mesh
// contains the housing, jaw, stops, and any required weapon-side support.
namespace SecondaryShield
{
    inline constexpr const TCHAR* Id=TEXT("secondary_shield");
    inline const FName DeviceTag(TEXT("Weapon.SD01"));
    inline constexpr const TCHAR* Prefix=TEXT("/Game/Weapons/TacticalDevices20260913/SD01_R2/Meshes/SM_SD01_");
    inline constexpr const TCHAR* Arc=TEXT("/Game/Weapons/TacticalDevices20260913/SD01_R2/Materials/M_SD01_Arc.M_SD01_Arc");

    inline bool Supports(const FString& Weapon)
    {
        return Weapon==TEXT("ue_725") || Weapon==TEXT("ue_m4a1") || Weapon==TEXT("ue_hk416") || Weapon==TEXT("ue_akm")
            || Weapon==TEXT("ue_ash12") || Weapon==TEXT("ue_qbz191") || Weapon==TEXT("ue_a762")
            || Weapon==TEXT("ue_m16a2") || Weapon==TEXT("ue_lmg201") || Weapon==TEXT("ue_pkm_lowpoly") || Weapon==TEXT("ue_m249")
            || Weapon==TEXT("ue_m24") || Weapon==TEXT("ue_svd") || Weapon==TEXT("ue_svch")
            || Weapon==TEXT("ue_m870") || Weapon==TEXT("ue_super90") || Weapon==TEXT("ue_saiga12k");
    }

    inline FString Direct(const TCHAR* Family,int32 Body,bool bSecond)
    {
        // QJB's opposite rail uses the same local mesh and a distinct station frame.
        const int32 Side=bSecond && FCString::Strcmp(Family,TEXT("LMG201"))!=0 ? 2 : 1;
        return FString::Printf(TEXT("%s%s_%d_%d"),Prefix,Family,Body,Side);
    }

    inline FString Fitted(const FString& Family,bool bSecond)
    {
        if(Family==TEXT("Saiga12K"))return Direct(TEXT("S12K"),0,bSecond);
        if(Family==TEXT("Super90"))return FString(Prefix)+TEXT("Super90");
        if(Family==TEXT("M24"))return FString(Prefix)+TEXT("M24_advanced_action_1");
        if(Family==TEXT("M870"))return FString(Prefix)+TEXT("M870_1");
        if(Family==TEXT("PKM")||Family==TEXT("SVCH")||Family==TEXT("SVD"))
            return FString(Prefix)+Family+(bSecond?TEXT("_2"):TEXT("_1"));
        return {};
    }
}
