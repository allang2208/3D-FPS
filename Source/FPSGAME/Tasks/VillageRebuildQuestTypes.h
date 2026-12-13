#pragma once

#include "CoreMinimal.h"
#include "VillageRebuildQuestTypes.generated.h"

/**
 * Authoritative progression stages for Main Quest Chapter 1 ("重建村庄"):
 *   - Part 1 (修复能源魔晶): Rescue ambushed Workshop Artisan Lawrence outside East Gate,
 *     defeat 1 Lantern Miner + 3 Pickaxe Miners, hold [E] First Aid, dialogue ("修女让我来协助你"),
 *     receive Golden High-Energy Crystal Block, return to Chapel Nun -> open Village Construction Panel,
 *     auto-unlock root tech node "修复水晶" & trigger Panel Tutorial!
 *   - Part 2 (重建铁匠铺和木工工坊): Talk to Nun to receive Woodcutting Axe (tool_axe), chop trees
 *     outside village for 20 wood, repair Blacksmith (10 wood) & Carpenter Workshop (10 wood),
 *     visit & talk to Blacksmith Fox ("铁匠·福克斯") and Carpenter Lawrence ("木匠·劳伦斯").
 *   - Part 3 (采集石材): Talk to Blacksmith Fox -> receive Pickaxe (tool_pickaxe), gather 20 stone
 *     along the East River stream bank -> return to Fox to inspect stones & be directed to Chapel Nun ->
 *     talk to Nun (urgent warning about night monsters) -> open Village Construction Panel ->
 *     consume 20 stone to repair Village Wall ("修复城墙").
 *   - Part 4 (恢复马厩): Talk to Chapel Nun -> learn vast plane needs horses, stable destroyed,
 *     Stablemaster Perkins missing -> fuzzy M-key wilderness search zone on East Plains -> find
 *     mounted Perkins wielding Highland Longbow with 3 loose horses fighting 1 Witch + 1 FleshHand ->
 *     defeat monsters -> forced dialogue (with temporary invulnerability) -> Perkins gifts a horse ->
 *     interactive Horse Tutorial -> return to Nun -> free Village Stable repair ("修复马厩") ->
 *     visit Perkins at East Gate Stable -> Quest 4 complete!
 *   - Part 5 (收复伐木场): Auto-accepted on Quest 4 finish; Step 1 talk to Chapel Nun to learn about
 *     occupied resource camps & need to rebuild Tavern (20 wood + 20 stone) to house camp workers ->
 *     rebuild Tavern -> talk to Nun for transplanted Lumber Mill briefing -> clear 2 Witches,
 *     4 Infected Dogs & 1 Hand-Brain at East Forest Road Lumber Mill -> return to Nun to restore
 *     Lumber Mill & learn about Wilderness Outpost Upgrades ("外围据点") -> auto-start Part 6!
 *   - Part 6 (探寻矿洞): Auto-accepted on Quest 5 finish; Step 1 talk to Chapel Nun to learn that the
 *     village's Golden Crystal is powered/upgraded by secondary Blue Crystals mined at White Cliffs Quarry
 *     Cavern, where miners and the expedition led by Knight Anna & Mage Pavel have gone missing ->
 *     reclaim Quarry (if not yet open) & complete 1 Mine Cavern run (defeat R12 Boss, ZERO spoilers in
 *     tracker/journal) -> return to Nun and report that the crystals seem to have developed autonomous
 *     consciousness driving miners and the expedition mad -> Chapter 1 Complete! Plus hidden dialogue if
 *     Broken Crystal Dagger (Anna) and/or Lost Spellbook (Pavel) special events were completed (also
 *     triggers on first Nun talk after returning from any subsequent Mine Cavern completion).
 */
UENUM()
enum class EVillageRebuildStage : uint8
{
    Locked = 0,                 // Tutorial still running or pre-existing veteran save.
    RescueLawrenceCombat = 1,   // Part 1: Defeat 1 Lantern Miner + 3 Pickaxe Miners outside East Gate.
    FirstAidLawrence = 2,       // Part 1: Hold [E] to administer First Aid to downed Artisan Lawrence.
    TalkLawrenceAfterRescue = 3,// Part 1: Forced dialogue with Lawrence ("修女让我来协助你") -> receive Crystal Block.
    ReportCrystalToNun = 4,     // Part 1: Return to Chapel Nun -> unlock "修复水晶" & open Village Panel + Tutorial.
    TalkNunForAxe = 5,          // Part 2: Auto-accepted -> Talk to Chapel Nun -> receive Woodcutting Axe (tool_axe).
    GatherWood = 6,             // Part 2: Chop trees outside village to collect 20 wood (10 per workshop).
    RebuildWorkshops = 7,       // Part 2: Repair Blacksmith (10 wood) & Carpenter Workshop (10 wood) in Village Panel.
    VisitArtisans = 8,          // Part 2: Talk to Blacksmith Fox & Carpenter Lawrence to learn shops/goods/workbenches.
    TalkFoxForPickaxe = 9,      // Part 3: Auto-accepted -> Talk to Blacksmith Fox -> receive Pickaxe & stone directive.
    GatherStone = 10,           // Part 3: Mine 20 stone along the East River stream bank.
    DeliverStoneToFox = 11,     // Part 3: Return to Blacksmith Fox with 20 stone -> directed back to Nun for low wall.
    TalkNunForWall = 12,        // Part 3: Talk to Chapel Nun -> urgent wall repair briefing & open Construction Panel.
    RepairWall = 13,            // Part 3: Consume 20 stone in Village Construction Panel to repair Village Wall.
    TalkNunForStable = 14,      // Part 4: Auto-accepted -> Talk to Chapel Nun -> learn stable destroyed & Perkins missing.
    SearchAndRescuePerkins = 15,// Part 4: Search East Plains zone, find mounted Perkins + 3 horses, slay Witch & FleshHand.
    TalkPerkinsWilderness = 16, // Part 4: Forced dialogue with Perkins (temp invulnerability) -> receive gift horse.
    HorseTutorial = 17,         // Part 4: Guided Horse Tutorial (stats/deploy, summon [X], mount [Hold E], stamina/retreat, dismount).
    TalkNunForStableRepair = 18,// Part 4: Return to Chapel Nun -> open Construction Panel focused on free "修复马厩".
    RepairStable = 19,          // Part 4: Free repair of Village Stable ("修复马厩") in Construction Panel.
    TalkPerkinsAtStable = 20,   // Part 4: Visit Stablemaster Perkins at restored East Gate Stable -> auto-start Part 5.
    TalkNunForLumberMill = 21,  // Part 5 Step 1: Auto-accepted -> Talk to Chapel Nun to learn about lost camps & Tavern prereq.
    RepairTavern = 22,          // Part 5: Rebuild Village Tavern ("重建酒馆", 20 wood + 20 stone) to house camp workers.
    TalkNunForLumberCampaign = 23, // Part 5: Talk to Chapel Nun after Tavern repair -> receive Lumber Mill clearance briefing.
    ClearLumberMillMonsters = 24,  // Part 5: Defeat 2 Witches, 4 Infected Dogs & 1 Hand-Brain at ruined Lumber Mill.
    ReportLumberMillToNun = 25, // Part 5: Report to Chapel Nun -> restore Lumber Mill, learn Outpost Upgrades -> auto-start Part 6!
    TalkNunForMine = 26,        // Part 6 Step 1 ("探寻矿洞"): Auto-accepted -> Talk to Chapel Nun to learn about White Cliffs Mine Cavern.
    ExploreMineCavern = 27,     // Part 6 Step 2: Reclaim Quarry (if needed) & complete 1 Mine Cavern run (defeat R12 Boss; no spoilers).
    ReportMineToNun = 28,       // Part 6 Step 3: Return to Chapel Nun to report autonomous crystal madness (+ optional Anna/Pavel hidden lines).
    Completed = 29              // Main Quest Chapter 1 (Parts 1-6) complete.
};

/** Compact replicated state owned by ATemperateHillsWorld (shared across host & all clients). */
USTRUCT()
struct FPSGAME_API FVillageRebuildQuestState
{
    GENERATED_BODY()

    static constexpr uint8 FlagCrystalBlockGranted = 1u << 0;
    static constexpr uint8 FlagCrystalTechUnlocked = 1u << 1;
    static constexpr uint8 FlagPanelTutorialSeen   = 1u << 2;
    static constexpr uint8 FlagAxeGranted          = 1u << 3;
    static constexpr uint8 FlagTalkedBlacksmith    = 1u << 4;
    static constexpr uint8 FlagTalkedCarpenter     = 1u << 5;
    static constexpr uint8 FlagPickaxeGranted      = 1u << 6;
    static constexpr uint8 FlagStoneDeliveredFox   = 1u << 7;

    // Extended Part 4+ flags (serialized separately for lossless save evolution)
    static constexpr uint16 ExtFlagPerkinsFound     = 1u << 0;
    static constexpr uint16 ExtFlagWitchDefeated    = 1u << 1;
    static constexpr uint16 ExtFlagFleshHandDefeated= 1u << 2;
    static constexpr uint16 ExtFlagGiftHorseGranted = 1u << 3;
    static constexpr uint16 ExtFlagHorseTutorialDone= 1u << 4;
    static constexpr uint16 ExtFlagTalkedPerkinsHome       = 1u << 5;
    static constexpr uint16 ExtFlagOutpostIntroDone        = 1u << 6;
    static constexpr uint16 ExtFlagMineBossCleared         = 1u << 7; // Defeated White Cliffs Mine Cavern R12 Boss
    static constexpr uint16 ExtFlagMineAnnaEventDone       = 1u << 8; // Completed Broken Crystal Dagger (Anna) ally event + R12 clear
    static constexpr uint16 ExtFlagMinePavelEventDone      = 1u << 9; // Completed Lost Spellbook (Pavel) ally event + R12 clear
    static constexpr uint16 ExtFlagMineAnnaReportedToNun   = 1u << 10;// Reported Anna's hidden final-stand fate to Chapel Nun
    static constexpr uint16 ExtFlagMinePavelReportedToNun  = 1u << 11;// Reported Pavel's hidden final-stand fate to Chapel Nun
    static constexpr uint16 ExtFlagMineHiddenPendingReturn = 1u << 12;// Pending hidden dialogue trigger on first Nun talk after returning to town

    UPROPERTY() uint8 Stage = 0;
    UPROPERTY() uint8 DefeatedMask = 0;
    UPROPERTY() uint8 Flags = 0;
    UPROPERTY() uint16 FlagsExt = 0;
    UPROPERTY() uint32 Generation = 0;
    UPROPERTY() uint32 Revision = 0;

    EVillageRebuildStage GetStage() const
    {
        return Stage <= static_cast<uint8>(EVillageRebuildStage::Completed)
            ? static_cast<EVillageRebuildStage>(Stage)
            : EVillageRebuildStage::Locked;
    }

    bool IsActive() const
    {
        const EVillageRebuildStage S = GetStage();
        return S >= EVillageRebuildStage::RescueLawrenceCombat && S <= EVillageRebuildStage::ReportMineToNun;
    }

    bool IsPart1() const
    {
        const EVillageRebuildStage S = GetStage();
        return S >= EVillageRebuildStage::RescueLawrenceCombat && S <= EVillageRebuildStage::ReportCrystalToNun;
    }

    bool IsPart2() const
    {
        const EVillageRebuildStage S = GetStage();
        return S >= EVillageRebuildStage::TalkNunForAxe && S <= EVillageRebuildStage::VisitArtisans;
    }

    bool IsPart3() const
    {
        const EVillageRebuildStage S = GetStage();
        return S >= EVillageRebuildStage::TalkFoxForPickaxe && S <= EVillageRebuildStage::RepairWall;
    }

    bool IsPart4() const
    {
        const EVillageRebuildStage S = GetStage();
        return S >= EVillageRebuildStage::TalkNunForStable && S <= EVillageRebuildStage::TalkPerkinsAtStable;
    }

    bool IsPart5() const
    {
        const EVillageRebuildStage S = GetStage();
        return S >= EVillageRebuildStage::TalkNunForLumberMill && S <= EVillageRebuildStage::ReportLumberMillToNun;
    }

    bool IsPart6() const
    {
        const EVillageRebuildStage S = GetStage();
        return S >= EVillageRebuildStage::TalkNunForMine && S <= EVillageRebuildStage::ReportMineToNun;
    }

    bool HasUnreportedMineHiddenTruth() const
    {
        const bool bAnnaUnreported = HasExtFlag(ExtFlagMineAnnaEventDone) && !HasExtFlag(ExtFlagMineAnnaReportedToNun);
        const bool bPavelUnreported = HasExtFlag(ExtFlagMinePavelEventDone) && !HasExtFlag(ExtFlagMinePavelReportedToNun);
        return bAnnaUnreported || bPavelUnreported;
    }

    bool ShouldTriggerStandaloneMineHiddenDialogue() const
    {
        const EVillageRebuildStage S = GetStage();
        return (S == EVillageRebuildStage::Completed || S == EVillageRebuildStage::Locked)
            && HasExtFlag(ExtFlagMineHiddenPendingReturn)
            && HasUnreportedMineHiddenTruth();
    }

    bool IsCompleted() const { return GetStage() == EVillageRebuildStage::Completed; }
    bool HasFlag(uint8 Bit) const { return (Flags & Bit) != 0u; }
    bool HasExtFlag(uint16 Bit) const { return (FlagsExt & Bit) != 0u; }

    int32 DefeatedAmbushCount() const
    {
        int32 C = 0;
        for (int32 i = 0; i < 4; ++i)
        {
            if ((DefeatedMask & (1u << i)) != 0u) ++C;
        }
        return C;
    }

    int32 DefeatedPerkinsMonstersCount() const
    {
        return (HasExtFlag(ExtFlagWitchDefeated) ? 1 : 0) + (HasExtFlag(ExtFlagFleshHandDefeated) ? 1 : 0);
    }

    bool operator==(const FVillageRebuildQuestState& Other) const
    {
        return Stage == Other.Stage && DefeatedMask == Other.DefeatedMask
            && Flags == Other.Flags && FlagsExt == Other.FlagsExt
            && Generation == Other.Generation && Revision == Other.Revision;
    }
    bool operator!=(const FVillageRebuildQuestState& Other) const { return !(*this == Other); }
};

namespace VillageRebuildQuest
{
    inline const FName TaskId(TEXT("main.chapter1.rebuild_village"));

    // Part 1 objectives
    inline const FName ObjDefeatAmbush(TEXT("ch1_defeat_east_gate_ambush"));
    inline const FName ObjAidLawrence(TEXT("ch1_first_aid_lawrence"));
    inline const FName ObjTalkLawrence(TEXT("ch1_talk_lawrence_crystal"));
    inline const FName ObjReportNunCrystal(TEXT("ch1_report_nun_unlock_crystal"));

    // Part 2 objectives
    inline const FName ObjGetAxeFromNun(TEXT("ch1_get_axe_from_nun"));
    inline const FName ObjGatherWood(TEXT("ch1_gather_20_wood"));
    inline const FName ObjRepairBlacksmith(TEXT("ch1_repair_blacksmith"));
    inline const FName ObjRepairCarpenter(TEXT("ch1_repair_carpenter"));
    inline const FName ObjTalkFox(TEXT("ch1_talk_blacksmith_fox"));
    inline const FName ObjTalkLawrenceShop(TEXT("ch1_talk_carpenter_lawrence"));

    // Part 3 objectives ("采集石材")
    inline const FName ObjTalkFoxPickaxe(TEXT("ch1_talk_fox_get_pickaxe"));
    inline const FName ObjGatherStone(TEXT("ch1_gather_20_stone"));
    inline const FName ObjDeliverStoneFox(TEXT("ch1_deliver_stone_to_fox"));
    inline const FName ObjTalkNunWall(TEXT("ch1_talk_nun_for_wall"));
    inline const FName ObjRepairWall(TEXT("ch1_repair_village_wall"));

    // Part 4 objectives ("恢复马厩")
    inline const FName ObjTalkNunStable(TEXT("ch1_talk_nun_for_stable"));
    inline const FName ObjSearchPerkins(TEXT("ch1_search_perkins_wilderness"));
    inline const FName ObjDefeatPerkinsMonsters(TEXT("ch1_defeat_perkins_monsters"));
    inline const FName ObjTalkPerkinsWilderness(TEXT("ch1_talk_perkins_wilderness"));
    inline const FName ObjHorseTutorial(TEXT("ch1_complete_horse_tutorial"));
    inline const FName ObjReportNunStable(TEXT("ch1_report_nun_repair_stable"));
    inline const FName ObjRepairStable(TEXT("ch1_repair_village_stable"));
    inline const FName ObjTalkPerkinsStable(TEXT("ch1_talk_perkins_at_stable"));

    // Part 5 objectives ("收复伐木场")
    inline const FName ObjTalkNunLumberStart(TEXT("ch1_talk_nun_for_lumber_start"));
    inline const FName ObjRepairTavern(TEXT("ch1_repair_village_tavern"));
    inline const FName ObjTalkNunLumberBriefing(TEXT("ch1_talk_nun_lumber_briefing"));
    inline const FName ObjClearLumberWitches(TEXT("ch1_clear_lumber_witches"));
    inline const FName ObjClearLumberDogs(TEXT("ch1_clear_lumber_dogs"));
    inline const FName ObjClearLumberHandBrain(TEXT("ch1_clear_lumber_handbrain"));
    inline const FName ObjReportNunLumberUpgrade(TEXT("ch1_report_nun_lumber_upgrade"));

    // Part 6 objectives ("探寻矿洞") — strictly zero boss/companion spoilers in tracker & journal!
    inline const FName ObjTalkNunMineStart(TEXT("ch1_talk_nun_for_mine_start"));
    inline const FName ObjReclaimQuarryForMine(TEXT("ch1_reclaim_quarry_for_mine"));
    inline const FName ObjClearMineCavern(TEXT("ch1_clear_mine_cavern_boss"));
    inline const FName ObjReportNunMine(TEXT("ch1_report_nun_mine_truth"));

    // Actor tags & constants
    inline const FName TagAmbushLawrence(TEXT("VillageRebuildQuest.AmbushLawrence"));
    inline const FName TagAmbushMiner(TEXT("VillageRebuildQuest.AmbushMiner"));
    inline const FName TagWildernessPerkins(TEXT("VillageRebuildQuest.WildernessPerkins"));
    inline const FName TagWildernessQuestHorse(TEXT("VillageRebuildQuest.WildernessHorse"));
    inline const FName TagWildernessMonster(TEXT("VillageRebuildQuest.WildernessMonster"));
    inline const FName TagRuinedStableDebris(TEXT("VillageRebuildQuest.RuinedStableDebris"));
    inline const FString CrystalBlockItemId(TEXT("golden_high_energy_crystal_block"));
    inline const FString AxeItemId(TEXT("tool_axe"));
    inline const FString PickaxeItemId(TEXT("tool_pickaxe"));
    inline const FString WoodItemId(TEXT("wood"));
    inline const FString StoneItemId(TEXT("stone"));

    constexpr int32 AmbushMonsterCount = 4; // 1 Lantern Miner + 3 Pickaxe Miners
    constexpr uint8 AllAmbushMask = 0x0F;
    constexpr int32 WoodCostPerWorkshop = 10;
    constexpr int32 TotalWoodTarget = 20;
    constexpr int32 StoneCostForWall = 20;
    constexpr int32 WoodCostForTavern = 20;
    constexpr int32 StoneCostForTavern = 20;

    // East Plains hilltop where mounted Stablemaster Perkins + 3 loose horses are attacked by 1 Witch + 1 FleshHand
    // (exact user-marked hilltop crown: X=-50.5m, Y=787.4m, Z=+22.39m, slope=0.3 deg, clear of ponds & trees)
    inline const FVector PerkinsEncounterOrigin(-5050.0, 78740.0, 2239.0);
    // Deliberately offset M-key map fuzzy search circle (~42.4m NE of real hilltop, 105m radius)
    inline const FVector2D StableSearchZoneCenter(-2600.0, 82200.0);
    constexpr double StableSearchZoneRadiusCm = 10500.0;
    constexpr float PerkinsDiscoverRadiusCm = 5200.0f;
    constexpr float ForcedDialogueInvulnSafetySeconds = 45.0f;

    // 3 surrounding loose horses around Perkins on the flat hilltop crown
    constexpr int32 LooseHorseCount = 3;
    inline const FVector2D LooseHorseOffsetsCm[LooseHorseCount] = {
        FVector2D(-560.0, -480.0), // South-West of Perkins
        FVector2D( 620.0, -340.0), // North-West of Perkins
        FVector2D(-260.0,  640.0), // South-East of Perkins
    };
    // 2 attacking monsters (0 = Witch, 1 = FleshHand) advancing from the south-east slope
    inline const FVector2D WitchSpawnOffsetCm(1180.0, 860.0);
    inline const FVector2D FleshHandSpawnOffsetCm(980.0, -760.0);

    // East Gate exterior ambush coordinates (local offset outside East Gate: +WallHalfSize().X + Outward, GateY(1) + Lateral)
    constexpr double LawrenceOutwardCm = 1280.0;
    constexpr double LawrenceLateralCm = 40.0;
    // Slot 0 = Lantern Miner, Slots 1..3 = Pickaxe Miners
    inline const FVector2D AmbushOffsetsCm[AmbushMonsterCount] = {
        FVector2D(1560.0,  75.0),  // 0: Lantern Miner flanking behind Lawrence
        FVector2D(1120.0, -220.0), // 1: Pickaxe Miner (south-west)
        FVector2D(1140.0,  260.0), // 2: Pickaxe Miner (north-west)
        FVector2D(1440.0, -240.0)  // 3: Pickaxe Miner (south-east)
    };
}

/**
 * Cross-map authoritative handoff from L_QuarryCavern_Subject (R12 Boss clear & Anna/Pavel special events)
 * back to L_ForestPathVillage's ATemperateHillsWorld / UTemperateHillsSave.
 */
namespace VillageRebuildMineBridge
{
    struct FPendingRunOutcome
    {
        bool bBossCleared = false;
        bool bAnnaEventDone = false;
        bool bPavelEventDone = false;
    };

    FPSGAME_API void RecordMineCavernClearAuthority(const class UWorld* World, bool bAnnaAllied, bool bPavelAllied);
    FPSGAME_API bool ConsumePendingMineCavernOutcome(FPendingRunOutcome& OutOutcome);
}
