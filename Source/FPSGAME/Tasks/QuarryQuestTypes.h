#pragma once

#include "CoreMinimal.h"
#include "QuarryQuestTypes.generated.h"

/**
 * Shared world progression state for the L_ForestPathVillage "Rebuild Quarry" quest line.
 * Triggered automatically when the Chapel Nun's "修复城墙 (wall)" village plan completes.
 */
UENUM()
enum class EQuarryQuestStage : uint8
{
    Locked = 0,        // Waiting for Chapel Nun "修复城墙 (wall)" completion
    TalkToNun = 1,     // Step 2: Speak with Chapel Nun to learn about the overrun quarry camp
    ClearMonsters = 2, // Step 3: Clear 2 Witches, 4 Infected Dogs, and 1 Hand-Brain at the ruined quarry
    ReportToNun = 3,   // Step 4: Return to Chapel Nun to report the quarry cleared
    Completed = 4,     // Step 5: Quarry Camp restored (shared across all players in the world)
};

USTRUCT()
struct FPSGAME_API FQuarryQuestState
{
    GENERATED_BODY()

    UPROPERTY() uint8 Stage = 0;
    UPROPERTY() uint8 DefeatedMask = 0; // Bits 0..1: Witches, 2..5: Infected Dogs, 6: Hand-Brain
    UPROPERTY() bool bRepaired = false;
    UPROPERTY() uint32 Generation = 0;  // Incremented on F6 village reset to keep tracker/UI fresh
    UPROPERTY() uint32 Revision = 0;

    EQuarryQuestStage GetStage() const
    {
        return Stage <= static_cast<uint8>(EQuarryQuestStage::Completed)
            ? static_cast<EQuarryQuestStage>(Stage)
            : EQuarryQuestStage::Locked;
    }

    bool operator==(const FQuarryQuestState& Other) const
    {
        return Stage == Other.Stage
            && DefeatedMask == Other.DefeatedMask
            && bRepaired == Other.bRepaired
            && Generation == Other.Generation
            && Revision == Other.Revision;
    }
    bool operator!=(const FQuarryQuestState& Other) const { return !(*this == Other); }
};

namespace QuarryQuest
{
    inline const FName TaskId(TEXT("village.quarry.rebuild"));
    inline constexpr int32 WitchCount = 2;
    inline constexpr int32 DogCount = 4;
    inline constexpr int32 HandBrainCount = 1;
    inline constexpr int32 TotalMonsters = WitchCount + DogCount + HandBrainCount;
    inline constexpr uint8 AllMonstersMask = (1u << TotalMonsters) - 1u;

    // Exact L_ForestQuarry streaming transform from ForestVillageGrassCover.cpp:
    // Location = (-48400, 29000, 1358.3344383239746), Rotation = (Pitch=0, Yaw=+90, Roll=0).
    inline const FVector LevelOrigin(-48400.0, 29000.0, 1358.3344383239746);
    inline constexpr float LevelYawDeg = 90.0f;

    inline FVector LocalToWorld(const FVector& LocalPos)
    {
        // Yaw +90 deg maps local (+X, +Y, +Z) -> world (-Y, +X, +Z).
        return FVector(
            LevelOrigin.X - LocalPos.Y,
            LevelOrigin.Y + LocalPos.X,
            LevelOrigin.Z + LocalPos.Z);
    }

    inline float LocalYawToWorld(float LocalYawDeg)
    {
        return FRotator::NormalizeAxis(LocalYawDeg + LevelYawDeg);
    }

    // Courtyard center for M-key world map landmark & proximity checks: local (0, -1350, 0).
    inline const FVector CompoundCenter(-47050.0, 29000.0, 1358.3344383239746);
    // Mid-way discovery perimeter around the ruined quarry entrance & courtyard (55 m).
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
