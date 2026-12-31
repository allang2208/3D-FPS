#pragma once

#include "CoreMinimal.h"

// Slots are persistent identities in both pre-wildlife and current saves.
// Bits 0..5 retain the former two flanks and four approach positions.
// Bit 6 retains the courtyard position. Never renumber or clear a saved kill.
namespace OutpostWildlifeRoster
{
    inline constexpr int32 WolfCount = 6;
    inline constexpr int32 BearCount = 1;
    inline constexpr int32 TotalMonsters = WolfCount + BearCount;
    inline constexpr uint8 WolfMask = (1u << WolfCount) - 1u;
    inline constexpr uint8 AllDefeatedMask = (1u << TotalMonsters) - 1u;
    inline constexpr uint8 BearMask = AllDefeatedMask & ~WolfMask;
    inline constexpr uint8 AllMonstersMask = AllDefeatedMask;
    static_assert(AllDefeatedMask == 0x7f);
    inline int32 CountBits(uint8 Mask)
    {
        int32 Count = 0;
        while (Mask) { Mask &= Mask - 1; ++Count; }
        return Count;
    }
    inline int32 WolvesDefeated(uint8 Mask) { return CountBits(Mask & WolfMask); }
    inline int32 BearsDefeated(uint8 Mask) { return CountBits(Mask & BearMask); }
    inline int32 TotalDefeated(uint8 Mask) { return CountBits(Mask & AllDefeatedMask); }
    inline bool AreAllMonstersDefeated(uint8 Mask) { return (Mask & AllDefeatedMask) == AllDefeatedMask; }
    inline bool IsBearSlot(int32 Slot) { return Slot >= WolfCount && Slot < TotalMonsters; }
}
