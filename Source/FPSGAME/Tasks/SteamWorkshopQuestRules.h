#pragma once
#include "CoreMinimal.h"

namespace SteamWorkshopQuest
{
    // Stable world-save slots: 0..2 pickaxe, 3..5 hammer, 6 lamp, 7 demolition, 8 foreman.
    inline constexpr int32 PickaxeCount = 3;
    inline constexpr int32 HammerCount = 3;
    inline constexpr int32 LanternCount = 1;
    inline constexpr int32 DemolisherCount = 1;
    inline constexpr int32 ForemanCount = 1;
    inline constexpr int32 Total = PickaxeCount + HammerCount + LanternCount + DemolisherCount + ForemanCount;
    static_assert(Total == 9);
    inline constexpr uint16 AllKills = (1u << Total) - 1u;
    inline constexpr uint16 Discovered = 1u << Total;
    inline constexpr uint16 Complete = AllKills | Discovered;
    inline constexpr uint16 Pickaxes = 0x007;
    inline constexpr uint16 Hammers = 0x038;
    inline constexpr uint16 Lantern = 0x040;
    inline constexpr uint16 Demolisher = 0x080;
    inline constexpr uint16 Foreman = 0x100;
    inline const FName TaskId(TEXT("village.steam_workshop.restore"));
    inline const FName GuardTag(TEXT("SteamWorkshopQuest.Guard"));
    inline const FName AddTag(TEXT("SteamWorkshopQuest.Reinforcement"));
    inline const FVector Yard(8300., -17400., -20.);
    inline constexpr float DiscoverRadius = 9400.f;
    inline constexpr float RepairClearance = 2200.f;
    inline constexpr float IronDeparture = 15.25f;

    inline bool Cleared(uint16 State) { return (State & AllKills) == AllKills; }
    inline int32 Count(uint16 State, uint16 Mask=AllKills)
    {
        int32 N=0;
        for(uint16 Bits=State&Mask; Bits; Bits&=Bits-1) ++N;
        return N;
    }
    inline FString Summary(uint16 State)
    {
        return FString::Printf(TEXT("十字镐 %d/3 · 短锤 %d/3 · 提灯 %d/1 · 爆破 %d/1 · 工头 %d/1"),
            Count(State,Pickaxes),Count(State,Hammers),Count(State,Lantern),Count(State,Demolisher),Count(State,Foreman));
    }
}
