#pragma once
#include "CoreMinimal.h"

namespace HunterLodgeQuest
{
    // Save identities are local to this site. The mill has its own seven bits.
    inline constexpr int32 InfectedCount = 3;
    inline constexpr int32 MutantCount = 1;
    inline constexpr int32 Total = InfectedCount + MutantCount;
    static_assert(Total==4);
    inline constexpr uint8 Discovered = 1u << Total;
    inline constexpr uint8 AllKills = Discovered-1;
    inline constexpr uint8 InfectedMask = (1u << InfectedCount)-1;
    inline constexpr uint8 MutantMask = AllKills & ~InfectedMask;
    inline constexpr uint8 Complete = AllKills | Discovered;
    inline constexpr double DiscoverRadius = 5700.;
    inline const FName TaskId(TEXT("village.hunter_lodge.restore"));
    inline const FName GuardTag(TEXT("HunterLodgeQuest.Guard"));
    inline bool Cleared(uint8 Value) { return (Value & AllKills)==AllKills; }
    inline int32 Count(uint8 Value,uint8 Mask=AllKills)
    {
        int32 N=0;
        for (uint8 Bits=Value & Mask; Bits; Bits&=Bits-1) ++N;
        return N;
    }
    inline FString Summary(uint8 Value)
    {
        return FString::Printf(TEXT("感染者 %d/%d · 突变体-3 %d/%d"),
            Count(Value,InfectedMask),InfectedCount,Count(Value,MutantMask),MutantCount);
    }
}
