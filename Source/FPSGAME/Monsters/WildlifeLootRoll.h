#pragma once
#include "WildlifeAnimal.h"

namespace WildlifeLootRoll
{
    // Select once, before any deferred save, for both natural and manually
    // placed animals. Never reroll on a failed inventory commit.
    inline const FWildlifeLootRow* WeightedOne(const FWildlifeSpecies& Species)
    {
        int32 Total=0;
        for(const auto& Row:Species.Loot)Total+=Row.Weight;
        if(Total<=0)return nullptr;
        int32 Roll=FMath::RandRange(1,Total);
        for(const auto& Row:Species.Loot)
        {
            Roll-=Row.Weight;
            if(Roll<=0)return &Row;
        }
        return nullptr;
    }
}
