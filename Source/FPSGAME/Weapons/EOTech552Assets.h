#pragma once
#include "CoreMinimal.h"
#include "Engine/StaticMesh.h"

namespace EOTech552Assets
{
inline constexpr const TCHAR* Id = TEXT("eoth_holographic");
inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/EOTech552_20261223");

inline bool IsUpgradedMesh(const UStaticMesh* Mesh)
{
    return Mesh && Mesh->GetName().StartsWith(TEXT("SM_EOTH_"));
}

// Disallowed on the 4 rail-less handguns/revolver (+ Desert Eagle); RSH-12 retains its native top-rail compact tactical square sight.
inline bool IsUnsupportedPistolDefinition(const FString& D)
{
    return D == TEXT("ue_m1911") || D == TEXT("ue_m1911_nightjar") || D == TEXT("ue_g18")
        || D == TEXT("ue_pit_viper2011") || D == TEXT("ue_dan_wesson715") || D == TEXT("ue_desert_eagle");
}

inline bool SupportsWeapon(const FString& D)
{
    return !D.IsEmpty() && !IsUnsupportedPistolDefinition(D);
}

inline FString Family(const FString& D)
{
    if (D == TEXT("ue_hk416")) return TEXT("HK416");
    if (D == TEXT("ue_m16a2")) return TEXT("M16A2");
    if (D == TEXT("ue_ash12")) return TEXT("ASH12");
    if (D == TEXT("ue_rsh12")) return TEXT("RSH12");
    return TEXT("Picatinny");
}

inline FString MeshPath(const FString& D)
{
    return TEXT("/Game/Weapons/EOTech552_20261223/Meshes/SM_EOTH_") + Family(D);
}
}
