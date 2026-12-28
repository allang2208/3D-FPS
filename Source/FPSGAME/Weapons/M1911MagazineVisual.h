#pragma once
#include "CoreMinimal.h"

class AActor;
class USkeletalMeshComponent;
class UStaticMeshComponent;

namespace M1911MagazineVisual
{
    inline constexpr const TCHAR* PolymerStandardId = TEXT("m1911_polymer_mag");
    inline constexpr const TCHAR* PolymerExtendedId = TEXT("m1911_polymer_ext_mag");
    inline constexpr const TCHAR* PolymerStandardMesh =
        TEXT("/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Standard.SM_M1911_Polymer_Standard");
    inline constexpr const TCHAR* PolymerExtendedMesh =
        TEXT("/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Long.SM_M1911_Polymer_Long");
    inline constexpr const TCHAR* MagCounterSlotName = TEXT("M_N9_MagCounter");

    inline bool IsPolymerOption(const FString& Id)
    {
        return Id == PolymerStandardId || Id == PolymerExtendedId;
    }

    inline bool IsM1911CustomOption(const FString& Id)
    {
        return Id == TEXT("ext_mag") || IsPolymerOption(Id);
    }

    inline const TCHAR* PolymerMeshPath(bool bExtended)
    {
        return bExtended ? PolymerExtendedMesh : PolymerStandardMesh;
    }

    void ShowFactoryMagazine(USkeletalMeshComponent* Host, bool bVisible);
    void ClearReserve(USkeletalMeshComponent* Host);
    void UpdateLiveRounds(USkeletalMeshComponent* Host, UStaticMeshComponent* MagPart, int32 Rounds);
    UStaticMeshComponent* Configure(AActor* Owner, USkeletalMeshComponent* Host,
        UStaticMeshComponent* Existing, bool bEnabled, const FString& Option=TEXT("ext_mag"));
}
