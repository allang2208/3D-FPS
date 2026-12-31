#pragma once

#include "CoreMinimal.h"

// The design database reads these rows. Each boss chest selects a tier
// in ColdSteelItemTerms order, then draws one scroll from that tier.
namespace MineCavernVaultLoot
{
    struct FRewards
    {
        int64 Stones;
        int64 Dust;
        int32 ScrollPercent[6]; // common, uncommon, rare, epic, mythic, legendary

        constexpr bool HasValidWeights() const
        {
            int32 Total = 0;
            for (const int32 Weight : ScrollPercent)
            {
                if (Weight < 0 || Weight > 100) return false;
                Total += Weight;
            }
            return Total == 100;
        }
    };

    inline constexpr FRewards Standard  = {  5, 200, { 50, 30, 20,  0, 0, 0 } };
    inline constexpr FRewards Construct = { 10, 400, { 20, 30, 40, 10, 0, 0 } };
    inline constexpr float BonusPlanChance = 0.5f;
    static_assert(Standard.HasValidWeights() && Construct.HasValidWeights());
}

namespace HedgeMazeVaultLoot
{
    using MineCavernVaultLoot::FRewards;
    inline constexpr FRewards Loadbearer = {  6, 300, { 20, 30, 40, 10,  0, 0 } };
    inline constexpr FRewards Rootseer   = {  5, 200, { 10, 25, 40, 20,  5, 0 } };
    inline constexpr FRewards HighPriest = { 10, 500, {  0, 10, 35, 35, 15, 5 } };
    inline constexpr int64 EbonyCoreCount = 2;
    inline constexpr int64 GoldIngotCount = 5;
    inline constexpr float A762PlanChance = 0.5f;
    static_assert(Loadbearer.HasValidWeights() && Rootseer.HasValidWeights() && HighPriest.HasValidWeights());
}
