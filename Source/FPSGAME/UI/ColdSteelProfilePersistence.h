#pragma once

#include "ColdSteelInventoryTypes.h"

class UColdSteelProfileSave;

// Shared by profile loading, multiplayer admission and checked transactions; definitions have one owner.
namespace ColdSteelProfilePersistence
{
    bool RemoveRetiredItems(FColdSteelProfile& Profile);
    UColdSteelProfileSave* ReadCheckedProfile(const FString& Slot);
    bool MigrateMultiUseConsumableStacks(
        FColdSteelProfile& Profile,
        const TMap<FString, FString>& Definitions,
        int32* OutSplitCount = nullptr,
        int32* OutOverflowToWarehouse = nullptr,
        int32 MaxExtraPerItem = 200);
}
