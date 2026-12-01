#pragma once
#include "CoreTypes.h"

struct FColdSteelItem;
class UColdSteelStatusModel;

namespace ColdSteelInventory
{
    inline bool IsLoadoutSlot(int32 Slot) { return Slot==6 || Slot==8 || Slot==9 || Slot==11; }

    struct FQuickWeaponTarget
    {
        int32 Slot=INDEX_NONE;
        bool bPreferPairing=false;
    };

    int32 QuickEquipSlot(const UColdSteelStatusModel& Model,const FColdSteelItem& Item);

    // Resolve the hand in the selected loadout without searching the other loadout for a comparison.
    FQuickWeaponTarget ActiveWeaponTarget(const UColdSteelStatusModel& Model,const FColdSteelItem& Item);
}
