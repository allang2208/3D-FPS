#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

namespace ColdSteelScrollEconomy
{
    inline bool IsScroll(const FString& Definition)
    {
        return Definition.StartsWith(TEXT("enchant_scroll_"));
    }

    // Old item snapshots are used by inventory sorting. The shop always
    // quotes from the host catalog independently of these cached values.
    inline bool RefreshCatalogFields(FJsonObject& Item, const FJsonObject& Catalog)
    {
        bool bChanged = false;
        for (const TCHAR* Key : {TEXT("price"), TEXT("sell_souls")})
        {
            double Expected = 0., Stored = 0.;
            if (Catalog.TryGetNumberField(Key, Expected) &&
                (!Item.TryGetNumberField(Key, Stored) || Stored != Expected))
            {
                Item.SetNumberField(Key, Expected);
                bChanged = true;
            }
        }
        for (const TCHAR* Key : {TEXT("name"), TEXT("desc")})
        {
            FString Expected, Stored;
            if (Catalog.TryGetStringField(Key, Expected) &&
                (!Item.TryGetStringField(Key, Stored) || Stored != Expected))
            {
                Item.SetStringField(Key, Expected);
                bChanged = true;
            }
        }
        return bChanged;
    }
}
