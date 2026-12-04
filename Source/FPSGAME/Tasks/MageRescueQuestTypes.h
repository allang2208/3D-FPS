#pragma once

#include "CoreMinimal.h"
#include "MageRescueQuestTypes.generated.h"

/**
 * Authoritative progression stages for the shared "Rescue the Mage" quest line
 * in L_ForestPathVillage. Triggered automatically once a player learns Holy Light from the Chapel Nun.
 * Completing this quest unlocks "Repair Magic Supplies Shop" in the Village Construction Tree.
 */
UENUM()
enum class EMageRescueQuestStage : uint8
{
    Locked = 0,          // Holy Light not yet learned; Witch Hut & captives await on the hillside.
    TalkToNun = 1,       // Step 1 triggered on learning Holy Light -> Step 2 active: get missing-mage intel from Nun.
    SearchAndRescue = 2, // Step 3 active: fuzzy search circle shown on M-key map -> find Witch Hut, slay Witch & free captives.
    ReportToNun = 3,     // Step 4 active: Witch slain & Mage+Apprentice rescued -> report back to Chapel Nun.
    Completed = 4,       // Quest finished -> permanently unlocks "Repair Magic Supplies Shop" for the world.
};

/** Compact replicated state owned by ATemperateHillsWorld (shared across host & all clients). */
USTRUCT()
struct FPSGAME_API FMageRescueQuestState
{
    GENERATED_BODY()

    UPROPERTY() uint8 Stage = 0;
    UPROPERTY() bool bWitchDefeated = false;
    UPROPERTY() bool bCaptivesRescued = false;
    UPROPERTY() uint32 Generation = 0;
    UPROPERTY() uint32 Revision = 0;

    EMageRescueQuestStage GetStage() const
    {
        return Stage <= static_cast<uint8>(EMageRescueQuestStage::Completed)
            ? static_cast<EMageRescueQuestStage>(Stage)
            : EMageRescueQuestStage::Locked;
    }

    bool IsCompleted() const
    {
        return GetStage() == EMageRescueQuestStage::Completed;
    }

    bool operator==(const FMageRescueQuestState& Other) const
    {
        return Stage == Other.Stage
            && bWitchDefeated == Other.bWitchDefeated
            && bCaptivesRescued == Other.bCaptivesRescued
            && Generation == Other.Generation
            && Revision == Other.Revision;
    }
    bool operator!=(const FMageRescueQuestState& Other) const { return !(*this == Other); }
};

namespace MageRescueQuest
{
    inline const FName TaskId(TEXT("village.magic_shop.rescue_mage"));

    // Actual hilltop Witch's Hut clearing west of Lumber Mill (15400, 6200) cm: 106 m away, Z = +18.57 m.
    inline const FVector WitchHutOrigin(15200.0, -4400.0, 1857.0);
    // Mid-way discovery perimeter around the hilltop Witch's Hut clearing (42 m; strictly separated from Lumber Mill's 48 m zone).
    inline constexpr float DiscoverRadiusCm = 4200.0f;

    // Deliberately offset M-key map search circle (~43.8 m NE of real hut, 105 m radius) so players search the hills!
    inline const FVector2D SearchZoneCenter(17200.0, -500.0);
    inline constexpr double SearchZoneRadiusCm = 10500.0;

    inline constexpr int32 GuardDogCount = 2;
}
