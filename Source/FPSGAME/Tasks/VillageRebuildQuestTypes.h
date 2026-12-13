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
 *     visit & talk to Blacksmith Fox ("铁匠·福克斯") and Carpenter Lawrence ("木匠·劳伦斯") -> Chapter 1 Complete!
 */
UENUM()
enum class EVillageRebuildStage : uint8
{
    Locked = 0,                 // Tutorial still running or pre-existing veteran save.
    RescueLawrenceCombat = 1,   // Part 1: Defeat 1 Lantern Miner + 3 Pickaxe Miners outside East Gate.
    FirstAidLawrence = 2,       // Part 1: Hold [E] to administer First Aid to downed Artisan Lawrence.
    TalkLawrenceAfterRescue = 3,// Part 1: Forced dialogue with Lawrence ("修女让我来协助你") -> receive Crystal Block.
    ReportCrystalToNun = 4,     // Part 1: Return to Chapel Nun -> unlock "修复水晶" & open Village Panel + Tutorial.
    TalkNunForAxe = 5,          // Part 2: Talk to Chapel Nun -> receive Woodcutting Axe (tool_axe) & wood goal.
    GatherWood = 6,             // Part 2: Chop trees outside village to collect 20 wood (10 per workshop).
    RebuildWorkshops = 7,       // Part 2: Repair Blacksmith (10 wood) & Carpenter Workshop (10 wood) in Village Panel.
    VisitArtisans = 8,          // Part 2: Talk to Blacksmith Fox & Carpenter Lawrence to learn shops/goods/workbenches.
    Completed = 9               // Main Quest Chapter 1 complete.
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

    UPROPERTY() uint8 Stage = 0;
    UPROPERTY() uint8 DefeatedMask = 0;
    UPROPERTY() uint8 Flags = 0;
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
        return S >= EVillageRebuildStage::RescueLawrenceCombat && S <= EVillageRebuildStage::VisitArtisans;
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

    bool IsCompleted() const { return GetStage() == EVillageRebuildStage::Completed; }
    bool HasFlag(uint8 Bit) const { return (Flags & Bit) != 0u; }

    int32 DefeatedAmbushCount() const
    {
        int32 C = 0;
        for (int32 i = 0; i < 4; ++i)
        {
            if ((DefeatedMask & (1u << i)) != 0u) ++C;
        }
        return C;
    }

    bool operator==(const FVillageRebuildQuestState& Other) const
    {
        return Stage == Other.Stage && DefeatedMask == Other.DefeatedMask
            && Flags == Other.Flags && Generation == Other.Generation && Revision == Other.Revision;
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

    // Actor tags & constants
    inline const FName TagAmbushLawrence(TEXT("VillageRebuildQuest.AmbushLawrence"));
    inline const FName TagAmbushMiner(TEXT("VillageRebuildQuest.AmbushMiner"));
    inline const FString CrystalBlockItemId(TEXT("golden_high_energy_crystal_block"));
    inline const FString AxeItemId(TEXT("tool_axe"));
    inline const FString WoodItemId(TEXT("wood"));

    constexpr int32 AmbushMonsterCount = 4; // 1 Lantern Miner + 3 Pickaxe Miners
    constexpr uint8 AllAmbushMask = 0x0F;
    constexpr int32 WoodCostPerWorkshop = 10;
    constexpr int32 TotalWoodTarget = 20;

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
