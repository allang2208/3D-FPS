#pragma once

#include "CoreMinimal.h"

// These identities persist in the shared hills save. Do not reorder live slots.
// 0..2 path, 3..5 forecourt, 6 shore. The top bit records discovery.
namespace FishingCabinQuest
{
    inline const FName TaskId(TEXT("village.fishing_cabin.restore"));
    inline constexpr int32 LanternCount = 3;
    inline constexpr int32 CandleCount = 3;
    inline constexpr int32 LordCount = 1;
    inline constexpr int32 Total = LanternCount + CandleCount + LordCount;
    static_assert(Total == 7 && LordCount == 1);
    inline constexpr uint8 Discovered = 0x80;
    inline constexpr uint8 AllKills = (1u << Total) - 1u;
    inline constexpr uint8 Complete = Discovered | AllKills;
    inline constexpr uint8 Lanterns = (1u << LanternCount) - 1u;
    inline constexpr uint8 Candles = ((1u << CandleCount) - 1u) << LanternCount;
    inline constexpr uint8 Nun = 1u << (Total - 1);
    inline const FVector Cabin(-29750., 50570., -615.);
    inline constexpr float DiscoverRadius = 9000.f;
    inline constexpr double RepairClearance = 2300.;
    inline int32 Count(uint8 State, uint8 Mask = AllKills)
    {
        uint8 Bits = State & Mask;
        int32 N = 0;
        while (Bits) { Bits &= Bits - 1; ++N; }
        return N;
    }
    inline bool Cleared(uint8 State) { return (State & AllKills) == AllKills; }
    inline FString Summary(uint8 State)
    {
        return FString::Printf(TEXT("提灯畸偶 %d/%d · 持烛魔偶 %d/%d · 溺亡修女 %d/%d"),
            Count(State,Lanterns), LanternCount, Count(State,Candles), CandleCount, Count(State,Nun), LordCount);
    }
}
