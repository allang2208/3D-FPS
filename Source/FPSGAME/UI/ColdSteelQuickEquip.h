#pragma once
#include "CoreTypes.h"

struct FColdSteelItem;
class UColdSteelStatusModel;

namespace ColdSteelInventory
{
    struct FQuickWeaponTarget
    {
        int32 Slot=INDEX_NONE;
        bool bPreferPairing=false;
    };

    // Resolve the hand in the selected loadout without searching the other loadout for a comparison.
    FQuickWeaponTarget ActiveWeaponTarget(const UColdSteelStatusModel& Model,const FColdSteelItem& Item);
}
