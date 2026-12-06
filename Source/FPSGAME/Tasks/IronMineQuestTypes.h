#pragma once

#include "CoreMinimal.h"
#include "IronMineQuestTypes.generated.h"

/**
 * Shared world progression state for the L_ForestPathVillage "Rebuild Redridge Iron Mine" quest line.
 * Mirrors QuarryQuestTypes 1:1 (Damaged vs Restored dual-state sublevel L_ForestIronMine + mid-way discovery).
 */
UENUM()
enum class EIronMineQuestStage : uint8
{
    Locked = 0,        // Waiting for Chapel Nun "修复城墙 (wall)" completion (or direct mid-way discovery at the mine!)
    TalkToNun = 1,     // Step 2: Speak with Chapel Nun to learn about the overrun Redridge Iron Mine
    ClearMonsters = 2, // Step 3: Clear 2 Witches, 4 Infected Dogs, and 1 Hand-Brain at the ruined Iron Mine
    ReportToNun = 3,   // Step 4: Return to Chapel Nun to report the Iron Mine cleared
    Completed = 4,     // Step 5: Redridge Iron Mine restored (shared across all players in the world)
};

USTRUCT()
struct FPSGAME_API FIronMineQuestState
{
    GENERATED_BODY()

    UPROPERTY() uint8 Stage = 0;
    UPROPERTY() uint8 DefeatedMask = 0; // Bits 0..1: Witches, 2..5: Infected Dogs, 6: Hand-Brain
    UPROPERTY() bool bRepaired = false;
    UPROPERTY() uint32 Generation = 0;  // Incremented on F6 village reset
    UPROPERTY() uint32 Revision = 0;

    EIronMineQuestStage GetStage() const
    {
        return Stage <= static_cast<uint8>(EIronMineQuestStage::Completed)
            ? static_cast<EIronMineQuestStage>(Stage)
            : EIronMineQuestStage::Locked;
    }

    bool operator==(const FIronMineQuestState& Other) const
    {
        return Stage == Other.Stage
            && DefeatedMask == Other.DefeatedMask
            && bRepaired == Other.bRepaired
            && Generation == Other.Generation
            && Revision == Other.Revision;
    }
    bool operator!=(const FIronMineQuestState& Other) const { return !(*this == Other); }
};

namespace IronMineQuest
{
    inline const FName TaskId(TEXT("village.ironmine.rebuild"));
    inline constexpr int32 WitchCount = 2;
    inline constexpr int32 DogCount = 4;
    inline constexpr int32 HandBrainCount = 1;
    inline constexpr int32 TotalMonsters = WitchCount + DogCount + HandBrainCount;
    inline constexpr uint8 AllMonstersMask = (1u << TotalMonsters) - 1u;

    // Exact L_ForestIronMine streaming transform (world-aligned Yaw=0 -> local +X=North, +Y=East, +Z=Up):
    // Location = (+3800, -3900, -180) cm -> World (+38.0 m, -39.0 m, -1.80 m).
    inline const FVector LevelOrigin(3800.0, -3900.0, -180.0);
    inline constexpr float LevelYawDeg = 0.0f;

    inline FVector LocalToWorld(const FVector& LocalPos)
    {
        return LevelOrigin + LocalPos;
    }

    inline float LocalYawToWorld(float LocalYawDeg)
    {
        return FRotator::NormalizeAxis(LocalYawDeg + LevelYawDeg);
    }

    // Courtyard center for M-key world map landmark & proximity checks.
    inline const FVector CompoundCenter(3800.0, -3900.0, -180.0);
    // Mid-way discovery perimeter around the ruined Iron Mine entrance & courtyard (55 m).
    inline constexpr float DiscoverRadiusCm = 5500.0f;

    inline bool IsWitchSlot(int32 Slot) { return Slot >= 0 && Slot < 2; }
    inline bool IsDogSlot(int32 Slot) { return Slot >= 2 && Slot < 6; }
    inline bool IsHandBrainSlot(int32 Slot) { return Slot == 6; }

    inline int32 CountBitsInRange(uint8 Mask, int32 BeginBit, int32 Count)
    {
        int32 Total = 0;
        for (int32 Bit = BeginBit; Bit < BeginBit + Count; ++Bit)
        {
            if (Mask & (1u << Bit)) ++Total;
        }
        return Total;
    }

    inline int32 WitchesDefeated(uint8 Mask) { return CountBitsInRange(Mask, 0, WitchCount); }
    inline int32 DogsDefeated(uint8 Mask) { return CountBitsInRange(Mask, 2, DogCount); }
    inline int32 HandBrainDefeated(uint8 Mask) { return CountBitsInRange(Mask, 6, HandBrainCount); }
    inline int32 TotalDefeated(uint8 Mask) { return CountBitsInRange(Mask, 0, TotalMonsters); }
    inline bool AreAllMonstersDefeated(uint8 Mask) { return (Mask & AllMonstersMask) == AllMonstersMask; }
}
