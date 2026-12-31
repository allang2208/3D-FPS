#pragma once
#include "CoreMinimal.h"

namespace SulfurMineQuest
{
    // Stable world slots 0..2 pickaxes, 3..5 hammers, 6 beam carrier.
    inline constexpr int32 PickaxeCount = 3;
    inline constexpr int32 HammerCount = 3;
    inline constexpr int32 LordCount = 1;
    inline constexpr int32 Total = PickaxeCount + HammerCount + LordCount;
    static_assert(Total == 7);
    inline constexpr uint8 Discovered = 1u << Total;
    inline constexpr uint8 AllKills = Discovered - 1;
    inline constexpr uint8 Complete = Discovered | AllKills;
    inline constexpr uint8 Pickaxes = (1u << PickaxeCount) - 1;
    inline constexpr uint8 Hammers = ((1u << HammerCount) - 1) << PickaxeCount;
    inline constexpr uint8 Lord = 1u << (PickaxeCount + HammerCount);
    inline constexpr double DiscoverRadius = 9200.;
    inline constexpr double RepairClearance = 3700.;
    inline const FName TaskId(TEXT("village.sulfur_mine.restore"));
    inline const FName GuardTag(TEXT("SulfurMineQuest.Guard"));
    inline bool Cleared(uint8 State) { return (State & AllKills) == AllKills; }
    inline int32 Count(uint8 State,uint8 Mask=AllKills)
    {
        int32 N=0;
        for (uint8 Bits=State & Mask; Bits; Bits&=Bits-1) ++N;
        return N;
    }
    inline FString Summary(uint8 State)
    {
        return FString::Printf(TEXT("十字镐 %d/%d · 短锤 %d/%d · 顶梁搬运工 %d/%d"),
            Count(State,Pickaxes),PickaxeCount,Count(State,Hammers),HammerCount,Count(State,Lord),LordCount);
    }
}
