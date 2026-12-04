#pragma once

#include "CoreMinimal.h"
#include "ScientistRescueQuestTypes.generated.h"

/**
 * Authoritative progression stages for the shared "Rescue the Scientist" (拯救科学家) quest line
 * in L_ForestPathVillage.
 *
 * Unlock & Trigger:
 *  - Normal path: Mage Rescue quest completed AND Village Magic Supplies Shop repaired -> speak with
 *    the Grand Mage (AVillageElfMage) in the repaired Magic Shop to start at Stage 1 (ExploreObservatory).
 *  - Mid-way discovery path: Approaching the Mountain-Top Observatory perimeter (or slaying any
 *    Observatory monster) while still Stage 0 (Locked) skips Stage 1 and automatically activates the
 *    quest at Stage 2 (ClearOuterMonsters) or Stage 3 (RescueOnTelescopeFloor), immediately focusing
 *    the top-left HUD tracker.
 *
 * Stages:
 *  1. ExploreObservatory    : Detailed Mountain Observatory pin shown on M-key map; advance on arrival.
 *  2. ClearOuterMonsters    : Defeat 1 HandBrain + 2 FleshHands guarding the Observatory plaza.
 *  3. RescueOnTelescopeFloor: 3F door stays closed & quest-locked until ALL 4 Observatory monsters
 *                             (1 HandBrain + 2 FleshHands + 2F Witch) are cleared, then unlocks &
 *                             auto-opens so the player can rescue the Scientist on the 3F dome deck.
 *  4. Completed             : Scientist relocates to 2F Study + 2 Assistants spawn permanently; 3F door stays unlocked.
 */
UENUM()
enum class EScientistRescueQuestStage : uint8
{
    Locked = 0,                 // Not yet accepted from the Grand Mage (eligible once MageRescue complete + MagicShop repaired).
    ExploreObservatory = 1,     // Step 1: Detailed M-key marker on Mountain Observatory -> arrive at summit.
    ClearOuterMonsters = 2,     // Step 2: Slay 1 HandBrain + 2 FleshHands at Mountain Observatory.
    RescueOnTelescopeFloor = 3, // Step 3: Slay 2F Witch to open locked 3F door -> rescue Scientist on 3F telescope floor.
    Completed = 4,              // Quest finished -> Scientist stays permanently at the Observatory.
};

/** Compact replicated state owned by ATemperateHillsWorld (shared across host & all clients). */
USTRUCT()
struct FPSGAME_API FScientistRescueQuestState
{
    GENERATED_BODY()

    UPROPERTY() uint8 Stage = 0;
    /** Bit 0 = HandBrain, Bit 1 = FleshHand #0, Bit 2 = FleshHand #1, Bit 3 = 2F Witch. */
    UPROPERTY() uint8 DefeatedMask = 0;
    UPROPERTY() bool bScientistRescued = false;
    UPROPERTY() uint32 Generation = 0;
    UPROPERTY() uint32 Revision = 0;

    EScientistRescueQuestStage GetStage() const
    {
        return Stage <= static_cast<uint8>(EScientistRescueQuestStage::Completed)
            ? static_cast<EScientistRescueQuestStage>(Stage)
            : EScientistRescueQuestStage::Locked;
    }

    bool IsCompleted() const
    {
        return GetStage() == EScientistRescueQuestStage::Completed;
    }

    bool IsActive() const
    {
        const EScientistRescueQuestStage S = GetStage();
        return S != EScientistRescueQuestStage::Locked && S != EScientistRescueQuestStage::Completed;
    }

    bool IsWitchDefeated() const
    {
        return (DefeatedMask & (1u << 3)) != 0;
    }

    bool AreOuterMonstersCleared() const
    {
        return (DefeatedMask & 0x07u) == 0x07u;
    }

    bool AreAllMonstersCleared() const
    {
        return (DefeatedMask & 0x0Fu) == 0x0Fu;
    }

    bool operator==(const FScientistRescueQuestState& Other) const
    {
        return Stage == Other.Stage
            && DefeatedMask == Other.DefeatedMask
            && bScientistRescued == Other.bScientistRescued
            && Generation == Other.Generation
            && Revision == Other.Revision;
    }
    bool operator!=(const FScientistRescueQuestState& Other) const { return !(*this == Other); }
};

namespace ScientistRescueQuest
{
    inline const FName TaskId(TEXT("village.observatory.rescue_scientist"));

    // Mountain-Top Observatory compound origin in L_ForestPathVillage (cm).
    inline const FVector ObservatoryOrigin(-17200.0, 38600.0, 6528.0);
    // Main drum center relative to ObservatoryOrigin: MX=-320, MY=+340; floors FL1=+85, FL2=+495, FL3=+955.
    inline const FVector MainBaseOrigin(-17520.0, 38940.0, 6528.0);

    // Arrival & mid-way discovery perimeter around Observatory summit approach (cm).
    inline constexpr float ArrivalRadiusCm = 4000.0f;
    inline constexpr float ArrivalMinZCm = 5800.0f;

    // Step 2 outer monster bit positions & counts (1 HandBrain + 2 FleshHands) + 2F Witch (Bit 3).
    inline constexpr uint8 BitHandBrain = 1u << 0;
    inline constexpr uint8 BitFleshHand0 = 1u << 1;
    inline constexpr uint8 BitFleshHand1 = 1u << 2;
    inline constexpr uint8 OuterMonstersMask = BitHandBrain | BitFleshHand0 | BitFleshHand1;
    inline constexpr uint8 BitWitch2F = 1u << 3;
    inline constexpr uint8 AllMonstersMask = OuterMonstersMask | BitWitch2F;

    inline constexpr int32 HandBrainCount = 1;
    inline constexpr int32 FleshHandCount = 2;
    inline constexpr int32 OuterTotalCount = HandBrainCount + FleshHandCount;

    inline int32 HandBrainsDefeated(uint8 Mask)
    {
        return (Mask & BitHandBrain) ? 1 : 0;
    }

    inline int32 FleshHandsDefeated(uint8 Mask)
    {
        return ((Mask & BitFleshHand0) ? 1 : 0) + ((Mask & BitFleshHand1) ? 1 : 0);
    }

    inline int32 OuterMonstersDefeated(uint8 Mask)
    {
        return HandBrainsDefeated(Mask) + FleshHandsDefeated(Mask);
    }

    inline bool AreOuterMonstersCleared(uint8 Mask)
    {
        return (Mask & OuterMonstersMask) == OuterMonstersMask;
    }

    inline bool IsWitchDefeated(uint8 Mask)
    {
        return (Mask & BitWitch2F) != 0;
    }

    inline bool AreAllMonstersCleared(uint8 Mask)
    {
        return (Mask & AllMonstersMask) == AllMonstersMask;
    }

    // Spacious grounded world spawn points (all verified obstacle-free inside Observatory compound):
    // Plaza HandBrain on North compass rose; 2 FleshHands flanking NE & NW plaza; 2F Witch in center of 2F Study;
    // Before rescue: Scientist trapped inside 3F Glass-Dome Telescope Chamber behind the locked 3F door.
    // After rescue: Scientist stays permanently in the 2F Astronomer's Study (day & night, no village commute)
    // conducting random research motions and passively providing daily souls at 18:00.
    inline const FVector HandBrainSpawnWorld(-16580.0, 38560.0, 6528.0);
    inline const FVector FleshHand0SpawnWorld(-16180.0, 39120.0, 6528.0);
    inline const FVector FleshHand1SpawnWorld(-16340.0, 37960.0, 6528.0);
    inline const FVector Witch2FSpawnWorld(-17620.0, 38900.0, 7023.0);
    inline const FVector Scientist3FSpawnWorld(-17460.0, 39255.0, 7483.0);
    inline constexpr float Scientist3FSpawnYaw = -35.0f;
    inline const FVector Scientist2FStudyWorld(-17535.0, 38865.0, 7023.0);
    inline constexpr float Scientist2FStudyYaw = 40.0f;

    // Post-rescue Observatory Research Assistants (spawn permanently once Scientist is rescued):
    // - Male Assistant (男 B · 天文观象师): 3F Glass-Dome Telescope Chamber east deck (2.66m clear of telescope pier).
    // - Female Assistant (女 C · 观星见习生): 2F Astronomer's Study NW bookcase/globe arc (3.42m clear of Chief Scientist).
    inline const FVector AssistantMale3FWorld(-17255.0, 38920.0, 7483.0);
    inline constexpr float AssistantMale3FYaw = 172.0f;
    inline const FVector AssistantFemale2FWorld(-17655.0, 39185.0, 7023.0);
    inline constexpr float AssistantFemale2FYaw = -75.0f;

    // Daily passive soul income granted to all connected players once Scientist is rescued.
    inline constexpr int32 DailyPassiveSoulAmount = 200;
    inline constexpr float DailyPassiveSoulHour = 18.0f;
}
