#pragma once
#include "CoreMinimal.h"

class UMeshComponent;
class UStaticMeshComponent;
class UGunsmithSystem;
struct FColdSteelItem;

namespace SmartMarkerLauncher
{
    inline constexpr const TCHAR* Id=TEXT("smart_marker_launcher");
    inline constexpr const TCHAR* Slot=TEXT("tactical");
    inline constexpr const TCHAR* Mesh=TEXT("/Game/Weapons/G18/Pulse18_20261229/MarkerLauncher/SM_P18_MarkerLauncher");
    inline bool Supports(const FString& Definition)
    {
        return Definition==TEXT("ue_g18") || Definition==TEXT("ue_m1911") || Definition==TEXT("ue_pit_viper2011")
            || Definition==TEXT("ue_desert_eagle") || Definition==TEXT("ue_dan_wesson715") || Definition==TEXT("ue_rsh12");
    }
    inline bool Selected(const FString& Definition,const TMap<FString,FString>& Parts)
    {
        const auto* Choice=Parts.Find(Slot);
        return Choice && *Choice==Id && Supports(Definition);
    }
    bool Installed(const FColdSteelItem& Item,const UGunsmithSystem* Catalog);
    UStaticMeshComponent* On(const UMeshComponent* Host);
}
