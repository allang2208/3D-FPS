#pragma once

#include "CoreMinimal.h"

// Reward lists are also built without a GameInstance. Keep their IDs and
// labels together. The enhancement catalog owns costs, restrictions and stats.
namespace EnchantmentScrolls
{
    struct FReward { const TCHAR* Id; const TCHAR* Label; };
    inline constexpr FReward Sharp[] = {
        { TEXT("enchant_scroll_sharp"),   TEXT("附魔卷轴：锋利的（Ⅰ）") },
        { TEXT("enchant_scroll_sharp_2"), TEXT("附魔卷轴：锋利的（Ⅱ）") },
        { TEXT("enchant_scroll_sharp_3"), TEXT("附魔卷轴：锋利的（Ⅲ）") },
        { TEXT("enchant_scroll_sharp_4"), TEXT("附魔卷轴：锋利的（Ⅳ）") },
        { TEXT("enchant_scroll_sharp_5"), TEXT("附魔卷轴：锋利的（Ⅴ）") },
        { TEXT("enchant_scroll_sharp_6"), TEXT("附魔卷轴：锋利的（Ⅵ）") },
    };
    inline constexpr FReward WellMaintained[] = {
        { TEXT("enchant_scroll_well_maintained"), TEXT("附魔卷轴：保养精良的（Ⅰ）") },
        { TEXT("enchant_scroll_well_maintained_2"), TEXT("附魔卷轴：保养精良的（Ⅱ）") },
        { TEXT("enchant_scroll_well_maintained_3"), TEXT("附魔卷轴：保养精良的（Ⅲ）") },
        { TEXT("enchant_scroll_well_maintained_4"), TEXT("附魔卷轴：保养精良的（Ⅳ）") },
        { TEXT("enchant_scroll_well_maintained_5"), TEXT("附魔卷轴：保养精良的（Ⅴ）") },
        { TEXT("enchant_scroll_well_maintained_6"), TEXT("附魔卷轴：保养精良的（Ⅵ）") },
    };
    inline constexpr FReward Lightweight[] = {
        { TEXT("enchant_scroll_lightweight"), TEXT("附魔卷轴：轻便的（Ⅰ）") },
        { TEXT("enchant_scroll_lightweight_2"), TEXT("附魔卷轴：轻便的（Ⅱ）") },
        { TEXT("enchant_scroll_lightweight_3"), TEXT("附魔卷轴：轻便的（Ⅲ）") },
        { TEXT("enchant_scroll_lightweight_4"), TEXT("附魔卷轴：轻便的（Ⅳ）") },
        { TEXT("enchant_scroll_lightweight_5"), TEXT("附魔卷轴：轻便的（Ⅴ）") },
        { TEXT("enchant_scroll_lightweight_6"), TEXT("附魔卷轴：轻便的（Ⅵ）") },
    };
    inline constexpr FReward Nimble[] = {
        { TEXT("enchant_scroll_nimble"), TEXT("附魔卷轴：灵活的（Ⅰ）") },
        { TEXT("enchant_scroll_nimble_2"), TEXT("附魔卷轴：灵活的（Ⅱ）") },
        { TEXT("enchant_scroll_nimble_3"), TEXT("附魔卷轴：灵活的（Ⅲ）") },
        { TEXT("enchant_scroll_nimble_4"), TEXT("附魔卷轴：灵活的（Ⅳ）") },
        { TEXT("enchant_scroll_nimble_5"), TEXT("附魔卷轴：灵活的（Ⅴ）") },
        { TEXT("enchant_scroll_nimble_6"), TEXT("附魔卷轴：灵活的（Ⅵ）") },
    };
    inline constexpr FReward Swift[] = {
        { TEXT("enchant_scroll_swift"), TEXT("附魔卷轴：极速的（Ⅰ）") },
        { TEXT("enchant_scroll_swift_2"), TEXT("附魔卷轴：极速的（Ⅱ）") },
        { TEXT("enchant_scroll_swift_3"), TEXT("附魔卷轴：极速的（Ⅲ）") },
        { TEXT("enchant_scroll_swift_4"), TEXT("附魔卷轴：极速的（Ⅳ）") },
        { TEXT("enchant_scroll_swift_5"), TEXT("附魔卷轴：极速的（Ⅴ）") },
        { TEXT("enchant_scroll_swift_6"), TEXT("附魔卷轴：极速的（Ⅵ）") },
    };
    inline constexpr FReward Farsighted[] = {
        { TEXT("enchant_scroll_farsighted"), TEXT("附魔卷轴：具有远见的（Ⅰ）") },
        { TEXT("enchant_scroll_farsighted_2"), TEXT("附魔卷轴：具有远见的（Ⅱ）") },
        { TEXT("enchant_scroll_farsighted_3"), TEXT("附魔卷轴：具有远见的（Ⅲ）") },
        { TEXT("enchant_scroll_farsighted_4"), TEXT("附魔卷轴：具有远见的（Ⅳ）") },
        { TEXT("enchant_scroll_farsighted_5"), TEXT("附魔卷轴：具有远见的（Ⅴ）") },
        { TEXT("enchant_scroll_farsighted_6"), TEXT("附魔卷轴：具有远见的（Ⅵ）") },
    };
    inline constexpr FReward ManaRich[] = {
        { TEXT("enchant_scroll_mana_rich"), TEXT("附魔卷轴：魔力充沛的（Ⅰ）") },
        { TEXT("enchant_scroll_mana_rich_2"), TEXT("附魔卷轴：魔力充沛的（Ⅱ）") },
        { TEXT("enchant_scroll_mana_rich_3"), TEXT("附魔卷轴：魔力充沛的（Ⅲ）") },
        { TEXT("enchant_scroll_mana_rich_4"), TEXT("附魔卷轴：魔力充沛的（Ⅳ）") },
        { TEXT("enchant_scroll_mana_rich_5"), TEXT("附魔卷轴：魔力充沛的（Ⅴ）") },
        { TEXT("enchant_scroll_mana_rich_6"), TEXT("附魔卷轴：魔力充沛的（Ⅵ）") },
    };
}
