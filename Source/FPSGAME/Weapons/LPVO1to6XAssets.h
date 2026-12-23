#pragma once
#include "CoreMinimal.h"
#include "Engine/StaticMesh.h"

namespace LPVO1to6XAssets
{
inline constexpr const TCHAR* Id = TEXT("lpvo_1_6x");
inline constexpr const TCHAR* RingId = TEXT("lpvo_ring");
inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/LPVO1to6X_20261223");
inline constexpr const TCHAR* RingMesh = TEXT("/Game/Weapons/LPVO1to6X_20261223/Meshes/SM_VX16_ZoomRing");

inline bool IsUpgradedMesh(const UStaticMesh* Mesh)
{
    return Mesh && Mesh->GetName().StartsWith(TEXT("SM_VX16_"));
}

// Long guns only (16 long guns); disallowed on all pistols & revolvers including RSH-12 (user spec 2026-12-23).
inline bool IsPistolDefinition(const FString& D)
{
    return D == TEXT("ue_m1911") || D == TEXT("ue_m1911_nightjar") || D == TEXT("ue_g18")
        || D == TEXT("ue_pit_viper2011") || D == TEXT("ue_dan_wesson715")
        || D == TEXT("ue_rsh12") || D == TEXT("ue_desert_eagle");
}

inline bool SupportsWeapon(const FString& D)
{
    return !D.IsEmpty() && !IsPistolDefinition(D);
}

inline FString Family(const FString& D)
{
    if (D == TEXT("ue_hk416")) return TEXT("HK416");
    if (D == TEXT("ue_m16a2")) return TEXT("M16A2");
    if (D == TEXT("ue_ash12")) return TEXT("ASH12");
    return TEXT("Picatinny");
}

inline FString MeshPath(const FString& D)
{
    return TEXT("/Game/Weapons/LPVO1to6X_20261223/Meshes/SM_VX16_") + Family(D);
}

inline FString RingPath()
{
    return FString(RingMesh);
}
}
