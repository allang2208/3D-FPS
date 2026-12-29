#pragma once
#include "CoreMinimal.h"
class USkeletalMeshComponent;
class UStaticMeshComponent;

namespace HolographicOpticAssets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/Holographic_20261223/SteppedR5");

    // Labels also distinguish meshes across an in-place chassis swap.
    inline constexpr const TCHAR* AllKeys[] = {
        TEXT("Picatinny_R5"), TEXT("Picatinny_R5_Ridge"), TEXT("Picatinny_R5_M4"),
        TEXT("Picatinny_R5_Energy"), TEXT("Picatinny_R5_QBZ"), TEXT("Picatinny_R5_A762"),
        TEXT("Picatinny_R5_M249"), TEXT("Picatinny_R5_PKM"), TEXT("Picatinny_R5_LMG"),
        TEXT("Picatinny_R5_M24"), TEXT("Picatinny_R5_S90"), TEXT("Picatinny_R5_Short"),
        TEXT("AKM_R5"), TEXT("HK416_R5"), TEXT("M16A2_R5"), TEXT("M16A2_R5_Dawn"), TEXT("M16A2_R5_Astral"),
        TEXT("ASH12_R5"), TEXT("ASH12_R5_Rose"),
        TEXT("M1911_R5"), TEXT("G18_R5"), TEXT("PitViper2011_R5"), TEXT("DesertEagle_R5"), TEXT("DanWesson715_R5")
    };

    inline FString MeshPathByKey(const TCHAR* Key)
    {
        return FString::Printf(TEXT("%s/SM_HX10_%s"),Root,Key);
    }

    const TCHAR* KeyForDefinition(const FString& Definition, bool bAKMRedRidge=false, bool bCustomRail=false, bool bDawn=false);
    FString MeshPath(const FString& Definition, bool bAKMRedRidge=false, const FString& Body=FString());
    void Seat(UStaticMeshComponent* Optic, const FString& Definition, bool bAKMRedRidge, const USkeletalMeshComponent* Host=nullptr);
}
