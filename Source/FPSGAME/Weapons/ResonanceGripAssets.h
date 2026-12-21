#pragma once
#include "CoreMinimal.h"

namespace ResonanceGripAssets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/ResonanceGrip_20261220");
    inline constexpr const TCHAR* MaterialPath = TEXT("/Game/Weapons/ResonanceGrip_20261220/Materials/M_HRX8M_ErgonomicGrip");

    inline constexpr const TCHAR* AllKeys[] = {
        TEXT("M4"),       TEXT("QBZ191"),   TEXT("HK416"),    TEXT("RSH12"),
        TEXT("ASH12"),    TEXT("ASH12_G1"), TEXT("ASH12_G2"),
        TEXT("M16_R3_0"), TEXT("M16_R3_1"), TEXT("M16_R3_2"),
        TEXT("Super90"),  TEXT("M870"),
        TEXT("AKM"),      TEXT("A762"),     TEXT("SVD"),      TEXT("M249"),
        TEXT("PKM"),      TEXT("LMG201"),   TEXT("Saiga12K"),
    };

    inline FString MeshPathByKey(const TCHAR* Key)
    {
        return FString::Printf(TEXT("/Game/Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_%s"), Key);
    }
}
