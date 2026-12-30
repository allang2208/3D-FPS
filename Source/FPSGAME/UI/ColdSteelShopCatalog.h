#pragma once

#include "CoreMinimal.h"
#include "ColdSteelItemInstance.h"

enum class EColdSteelShopCategory : uint8
{
    Equipment = 0,
    Blueprint = 1,
    Material = 2,
    Consumable = 3,
    Other = 4,
    Count = 5
};

namespace ColdSteelShopCatalog
{
    inline constexpr int32 CategoryCount = static_cast<int32>(EColdSteelShopCategory::Count);

    /** Canonical display label for each top-level shop category card. */
    FPSGAME_API const TCHAR* CategoryLabel(EColdSteelShopCategory Category);

    /** Empty-grid hint shown when the selected category tab has no items in the current shop. */
    FPSGAME_API FString CategoryEmptyHint(EColdSteelShopCategory Category);

    /** Classifies any shop stock item into one of the five top-level shop tabs (never drops unknown items). */
    FPSGAME_API EColdSteelShopCategory CategoryOf(const FColdSteelItem& Item);

    /**
     * Universal Special Modification Blueprints (modification_tier == "special", compatible with >= 2 weapons).
     * Strictly excludes single-weapon exclusive plans and Legendary plans.
     */
    FPSGAME_API TConstArrayView<const TCHAR* const> BlacksmithSpecialModPlans();
    FPSGAME_API TConstArrayView<const TCHAR* const> CarpenterSpecialModPlans();
    FPSGAME_API TConstArrayView<const TCHAR* const> GunshopSpecialModPlans();
    FPSGAME_API TConstArrayView<const TCHAR* const> MagicShopSpecialModPlans();

    FPSGAME_API bool IsArtisanSpecialModPlan(bool bCarpenter, const FString& Definition);
}
