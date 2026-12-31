#pragma once

#include "../UI/ColdSteelItemInstance.h"
#include "../UI/ColdSteelItemReadCache.h"

class UColdSteelStatusModel;

namespace ColdSteelBasicScrolls
{
    // Footwear uses the existing per-equipped-item movement stat. Weapon
    // effects must be resolved on the fired item or the active pair only.
    inline constexpr const TCHAR* MoveKey = TEXT("moveSpeedPercent");
    inline constexpr const TCHAR* RangeKey = TEXT("effectiveRangeBonus");
    inline constexpr const TCHAR* CooldownKey = TEXT("equippedSpellCooldownPercent");

    inline double Effect(const FColdSteelItem& Item, const TCHAR* Key)
    {
        const auto Data = ColdSteelItemData::Read(Item.Data);
        const TSharedPtr<FJsonObject>* Effects = nullptr;
        double Value = 0.;
        if (Data && Data->TryGetObjectField(TEXT("_enchantEffects"), Effects) && *Effects &&
            (*Effects)->TryGetNumberField(Key, Value) && FMath::IsFinite(Value))
            return Value;
        return 0.;
    }

    inline double RangeMultiplier(const FColdSteelItem& Item)
    {
        return 1. + FMath::Clamp(Effect(Item, RangeKey), 0., .35);
    }

    double ActiveSpellCooldownBonus(const UColdSteelStatusModel& Model);
}
