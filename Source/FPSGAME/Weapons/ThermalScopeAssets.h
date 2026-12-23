#pragma once
#include "CoreMinimal.h"
#include "Engine/StaticMesh.h"

namespace ThermalScopeAssets
{
inline constexpr const TCHAR* Id=TEXT("thermal_scope");
inline constexpr const TCHAR* Root=TEXT("/Game/Weapons/ThermalScope_20261223");
inline constexpr const TCHAR* Material=TEXT("/Game/Weapons/SharedPhysicalOptics20261030/M_PhysicalThermalScene.M_PhysicalThermalScene");
inline constexpr const TCHAR* SelectorMesh=TEXT("/Game/Weapons/ThermalScope_20261223/Meshes/SM_TX800R_Selector");

inline bool IsUpgradedMesh(const UStaticMesh* Mesh)
{
    return Mesh && Mesh->GetName().StartsWith(TEXT("SM_TX800R_"));
}

// Heavy tactical LWIR sight: long guns only (disallowed on all pistols and revolvers).
inline bool IsPistolDefinition(const FString& D)
{
    return D==TEXT("ue_m1911") || D==TEXT("ue_g18") || D==TEXT("ue_pit_viper2011")
        || D==TEXT("ue_dan_wesson715") || D==TEXT("ue_rsh12") || D==TEXT("ue_desert_eagle");
}
inline bool SupportsWeapon(const FString& D)
{
    return !D.IsEmpty() && !IsPistolDefinition(D);
}

inline FString Family(const FString& D)
{
    if(D==TEXT("ue_hk416"))return TEXT("HK416");
    if(D==TEXT("ue_m16a2"))return TEXT("M16");
    if(D==TEXT("ue_ash12"))return TEXT("ASH12");
    return TEXT("Picatinny");
}
inline FString MeshPath(const FString& D)
{
    return TEXT("/Game/Weapons/ThermalScope_20261223/Meshes/SM_TX800R_")+Family(D);
}
inline FString SelectorPath(const FString& D)
{
    return FString(SelectorMesh);
}
}
