#pragma once

#include "CoreMinimal.h"

/**
 * World-shared upgrade definitions, pure-soul pricing, wagon speed curves, and daily cargo manifests
 * for the restored Lumber Mill, White Cliffs Quarry, occupied Witch's Hut Research Outpost, and
 * Mountain Observatory in L_ForestPathVillage.
 *
 * Bit layout (uint64 OutpostUpgradeRanks, 4 bits per track, 16 tracks = 64 bits):
 *   Lumber Mill (Outpost 0):
 *     0: LumberScale        (0..5)  Daily wood 50 -> 75/100/130/165/200 + worker tempo 1.00..1.18x
 *     1: LumberCores        (0..3)  Daily woodcraft cores (plain/iron/redgrain/ancient/ebony/spirit) + strips/resin
 *     2: LumberPrefab       (0..2)  Daily voxel_block_wood (+15 / +35)
 *     3: LumberConvoy       (0..2)  Wagon speed 340 -> 410/445 cm/s + Lv2 next-morning 70% raid rescue
 *   White Cliffs Quarry (Outpost 1):
 *     4: QuarryScale        (0..5)  Daily stone 50 -> 75/100/130/165/200 + worker tempo 1.00..1.18x
 *     5: QuarryVeins        (0..4)  Daily smelting ores (iron/copper/silver/gold), coal/sulfur/obsidian, enhancement stones & Lv4 rare gem
 *     6: QuarryMasonry      (0..2)  Daily stone/slate/castle/marble voxel building blocks
 *     7: QuarryConvoy       (0..2)  Wagon speed 340 -> 425/460 cm/s + Lv2 next-morning 70% raid rescue
 *   Witch's Hut Research Outpost (Outpost 2):
 *     8: ResearchHarvest    (0..5)  Daily alchemy herbs/base fluid (2 -> 3/5/7/9/10 each) + researcher work tempo 1.00..1.18x
 *     9: ResearchBrewing    (0..3)  Daily health/mana potions (medium -> high -> special) + compound stabilizer
 *    10: ResearchArcana     (0..3)  Daily magic_dust + silverleaf_essence + active_catalyst
 *    11: ResearchScrolls    (0..2)  Lv1 extra magic_dust + 30% double-yield crit; Lv2 daily random enchantment scroll
 *   Mountain Observatory (Outpost 3):
 *    12: ObservatorySouls   (0..5)  Daily 18:00 passive souls 200 -> 260/330/410/500/620
 *    13: ObservatoryForecast(0..3)  HUD event timeline horizon: Lv0 live/30m -> Lv1 24h -> Lv2 3d multi-event -> Lv3 5d + raid countdown
 *    14: ObservatoryArcana  (0..3)  Daily 18:00 arcane/research warehouse delivery (magic_dust, enhancement_stone, catalyst, star gems)
 *    15: ObservatoryChime   (0..2)  Lv1 30% 1.5x soul crit + storm-day +100 souls; Lv2 45% 2x soul crit + daily random enchantment scroll
 */
namespace VillageOutpostUpgrades
{
    enum class EOutpost : uint8
    {
        LumberMill = 0,
        Quarry = 1,
        WitchHut = 2,
        Observatory = 3
    };

    inline FString DeliveryReceiptKey(EOutpost Outpost, const FGuid& WorldId, uint32 Generation, int32 Day, bool bRescue)
    {
        const TCHAR* Prefix = Outpost == EOutpost::Quarry ? TEXT("Quarry") :
            (Outpost == EOutpost::WitchHut ? TEXT("WitchHut") :
            (Outpost == EOutpost::Observatory ? TEXT("Observatory") : TEXT("LumberMill")));
        return FString::Printf(TEXT("%s_%s_%u_Day%d%s"), Prefix, *WorldId.ToString(EGuidFormats::Digits),
            Generation, Day, bRescue ? TEXT("_Rescue70") : TEXT(""));
    }

    enum class ETrack : uint8
    {
        LumberScale = 0,
        LumberCores = 1,
        LumberPrefab = 2,
        LumberConvoy = 3,
        QuarryScale = 4,
        QuarryVeins = 5,
        QuarryMasonry = 6,
        QuarryConvoy = 7,
        ResearchHarvest = 8,
        ResearchBrewing = 9,
        ResearchArcana = 10,
        ResearchScrolls = 11,
        ObservatorySouls = 12,
        ObservatoryForecast = 13,
        ObservatoryArcana = 14,
        ObservatoryChime = 15
    };

    constexpr int32 OutpostCount = 4;
    constexpr int32 TrackCount = 16;
    constexpr int32 TracksPerOutpost = 4;
    constexpr int32 BitsPerTrack = 4;
    constexpr uint64 TrackMask = 0xFULL;

    constexpr bool ValidTrack(int32 Idx) { return Idx >= 0 && Idx < TrackCount; }
    constexpr bool IsLumberTrack(int32 Idx) { return Idx >= 0 && Idx < TracksPerOutpost; }
    constexpr bool IsQuarryTrack(int32 Idx) { return Idx >= TracksPerOutpost && Idx < TracksPerOutpost * 2; }
    constexpr bool IsWitchHutTrack(int32 Idx) { return Idx >= TracksPerOutpost * 2 && Idx < TracksPerOutpost * 3; }
    constexpr bool IsObservatoryTrack(int32 Idx) { return Idx >= TracksPerOutpost * 3 && Idx < TrackCount; }
    constexpr int32 OutpostBaseTrack(EOutpost Outpost) { return static_cast<int32>(Outpost) * TracksPerOutpost; }
    constexpr EOutpost OutpostOfTrack(int32 Idx)
    {
        if (IsObservatoryTrack(Idx)) return EOutpost::Observatory;
        if (IsWitchHutTrack(Idx)) return EOutpost::WitchHut;
        if (IsQuarryTrack(Idx)) return EOutpost::Quarry;
        return EOutpost::LumberMill;
    }

    constexpr int32 MaxRank(int32 Idx)
    {
        switch (Idx)
        {
        case 0: return 5; // LumberScale
        case 1: return 3; // LumberCores
        case 2: return 2; // LumberPrefab
        case 3: return 2; // LumberConvoy
        case 4: return 5; // QuarryScale
        case 5: return 4; // QuarryVeins
        case 6: return 2; // QuarryMasonry
        case 7: return 2; // QuarryConvoy
        case 8: return 5; // ResearchHarvest
        case 9: return 3; // ResearchBrewing
        case 10: return 3; // ResearchArcana
        case 11: return 2; // ResearchScrolls
        case 12: return 5; // ObservatorySouls
        case 13: return 3; // ObservatoryForecast
        case 14: return 3; // ObservatoryArcana
        case 15: return 2; // ObservatoryChime
        default: return 0;
        }
    }

    constexpr int32 OutpostMaxTotalRank(EOutpost Outpost)
    {
        const int32 Base = OutpostBaseTrack(Outpost);
        return MaxRank(Base) + MaxRank(Base + 1) + MaxRank(Base + 2) + MaxRank(Base + 3);
    }

    constexpr int32 Rank(uint64 Ranks, int32 Idx)
    {
        if (!ValidTrack(Idx)) return 0;
        const int32 Raw = static_cast<int32>((Ranks >> (BitsPerTrack * Idx)) & TrackMask);
        const int32 Cap = MaxRank(Idx);
        return Raw < Cap ? Raw : Cap;
    }

    constexpr uint64 SetRank(uint64 Ranks, int32 Idx, int32 NewRank)
    {
        if (!ValidTrack(Idx)) return Ranks;
        const int32 Cap = MaxRank(Idx);
        const int32 Clamped = NewRank < 0 ? 0 : (NewRank > Cap ? Cap : NewRank);
        const int32 Shift = BitsPerTrack * Idx;
        return (Ranks & ~(TrackMask << Shift)) | (static_cast<uint64>(Clamped) << Shift);
    }

    constexpr uint64 MergeRanks(uint64 A, uint64 B)
    {
        uint64 Out = 0;
        for (int32 I = 0; I < TrackCount; ++I)
        {
            const int32 RA = Rank(A, I);
            const int32 RB = Rank(B, I);
            Out = SetRank(Out, I, RA > RB ? RA : RB);
        }
        return Out;
    }

    constexpr int32 OutpostTotalRank(uint64 Ranks, EOutpost Outpost)
    {
        const int32 Base = OutpostBaseTrack(Outpost);
        return Rank(Ranks, Base) + Rank(Ranks, Base + 1) + Rank(Ranks, Base + 2) + Rank(Ranks, Base + 3);
    }

    constexpr int32 Price(int32 Idx, int32 CurrentRank)
    {
        if (!ValidTrack(Idx)) return 0;
        const int32 Cap = MaxRank(Idx);
        if (CurrentRank < 0 || CurrentRank >= Cap) return 0;
        switch (Idx)
        {
        case 0: // LumberScale (Lv 0->5)
        case 4: // QuarryScale (Lv 0->5)
        case 8: // ResearchHarvest (Lv 0->5)
        {
            constexpr int32 ScalePrices[5] = { 300, 520, 820, 1200, 1680 };
            return ScalePrices[CurrentRank];
        }
        case 1: // LumberCores (Lv 0->3)
        case 9: // ResearchBrewing (Lv 0->3)
        {
            constexpr int32 CorePrices[3] = { 420, 880, 1560 };
            return CorePrices[CurrentRank];
        }
        case 2: // LumberPrefab (Lv 0->2)
        {
            constexpr int32 PrefabPrices[2] = { 360, 760 };
            return PrefabPrices[CurrentRank];
        }
        case 3: // LumberConvoy (Lv 0->2)
        {
            constexpr int32 ConvoyPrices[2] = { 480, 1080 };
            return ConvoyPrices[CurrentRank];
        }
        case 5: // QuarryVeins (Lv 0->4)
        {
            constexpr int32 VeinPrices[4] = { 450, 920, 1520, 2280 };
            return VeinPrices[CurrentRank];
        }
        case 6: // QuarryMasonry (Lv 0->2)
        {
            constexpr int32 MasonryPrices[2] = { 380, 820 };
            return MasonryPrices[CurrentRank];
        }
        case 7: // QuarryConvoy (Lv 0->2)
        {
            constexpr int32 QConvoyPrices[2] = { 520, 1160 };
            return QConvoyPrices[CurrentRank];
        }
        case 10: // ResearchArcana (Lv 0->3)
        {
            constexpr int32 ArcanaPrices[3] = { 450, 920, 1580 };
            return ArcanaPrices[CurrentRank];
        }
        case 11: // ResearchScrolls (Lv 0->2)
        {
            constexpr int32 ScrollPrices[2] = { 680, 1480 };
            return ScrollPrices[CurrentRank];
        }
        case 12: // ObservatorySouls (Lv 0->5)
        {
            constexpr int32 ObsSoulPrices[5] = { 320, 560, 880, 1280, 1780 };
            return ObsSoulPrices[CurrentRank];
        }
        case 13: // ObservatoryForecast (Lv 0->3)
        {
            constexpr int32 ObsForecastPrices[3] = { 420, 880, 1520 };
            return ObsForecastPrices[CurrentRank];
        }
        case 14: // ObservatoryArcana (Lv 0->3)
        {
            constexpr int32 ObsArcanaPrices[3] = { 480, 980, 1680 };
            return ObsArcanaPrices[CurrentRank];
        }
        case 15: // ObservatoryChime (Lv 0->2)
        {
            constexpr int32 ObsChimePrices[2] = { 680, 1480 };
            return ObsChimePrices[CurrentRank];
        }
        default: return 0;
        }
    }

    constexpr int32 DailyObservatorySoulsFromRank(int32 SoulRank)
    {
        constexpr int32 Table[6] = { 200, 260, 330, 410, 500, 620 };
        const int32 Clamped = SoulRank < 0 ? 0 : (SoulRank > 5 ? 5 : SoulRank);
        return Table[Clamped];
    }

    constexpr int32 DailyObservatoryBaseSouls(uint64 Ranks)
    {
        return DailyObservatorySoulsFromRank(Rank(Ranks, static_cast<int32>(ETrack::ObservatorySouls)));
    }

    constexpr int32 ObservatoryForecastRank(uint64 Ranks)
    {
        return Rank(Ranks, static_cast<int32>(ETrack::ObservatoryForecast));
    }

    /** Forecast horizon in game hours for L_ForestPathVillage (Lv0=0.5h imminent only, Lv1=24h, Lv2=72h, Lv3=120h). */
    constexpr float ObservatoryForecastHorizonHours(int32 ForecastRank)
    {
        if (ForecastRank >= 3) return 120.f;
        if (ForecastRank == 2) return 72.f;
        if (ForecastRank == 1) return 24.f;
        return 0.5f;
    }

    constexpr bool ObservatoryShowsMultiEvents(int32 ForecastRank) { return ForecastRank >= 2; }
    constexpr bool ObservatoryShowsRaidCountdown(int32 ForecastRank) { return ForecastRank >= 3; }

    constexpr int32 ObservatorySoulCritChancePct(int32 ChimeRank)
    {
        return ChimeRank >= 2 ? 45 : (ChimeRank == 1 ? 30 : 0);
    }

    constexpr int32 ObservatorySoulCritMultiplierPct(int32 ChimeRank)
    {
        return ChimeRank >= 2 ? 200 : (ChimeRank == 1 ? 150 : 100);
    }

    constexpr int32 ObservatoryStormDayBonusSouls(int32 ChimeRank)
    {
        return ChimeRank >= 1 ? 100 : 0;
    }

    struct FObservatorySoulRoll
    {
        int32 BaseSouls = 200;
        int32 StormBonus = 0;
        int32 TotalSouls = 200;
        bool bCrit = false;
        int32 CritMultPct = 100;
    };

    constexpr int32 DailyBaseQuotaFromScaleRank(int32 ScaleRank)
    {
        constexpr int32 Table[6] = { 50, 75, 100, 130, 165, 200 };
        const int32 Clamped = ScaleRank < 0 ? 0 : (ScaleRank > 5 ? 5 : ScaleRank);
        return Table[Clamped];
    }

    constexpr int32 DailyHerbQuotaFromHarvestRank(int32 HarvestRank)
    {
        constexpr int32 Table[6] = { 2, 3, 5, 7, 9, 10 };
        const int32 Clamped = HarvestRank < 0 ? 0 : (HarvestRank > 5 ? 5 : HarvestRank);
        return Table[Clamped];
    }

    constexpr int32 DailyWoodQuota(uint64 Ranks)
    {
        return DailyBaseQuotaFromScaleRank(Rank(Ranks, static_cast<int32>(ETrack::LumberScale)));
    }

    constexpr int32 DailyStoneQuota(uint64 Ranks)
    {
        return DailyBaseQuotaFromScaleRank(Rank(Ranks, static_cast<int32>(ETrack::QuarryScale)));
    }

    constexpr int32 DailyHerbEachQuota(uint64 Ranks)
    {
        return DailyHerbQuotaFromHarvestRank(Rank(Ranks, static_cast<int32>(ETrack::ResearchHarvest)));
    }

    constexpr float WorkerActionRateScale(uint64 Ranks, EOutpost Outpost)
    {
        constexpr float Table[6] = { 1.00f, 1.04f, 1.08f, 1.12f, 1.15f, 1.18f };
        const int32 R = Rank(Ranks, OutpostBaseTrack(Outpost));
        return Table[R < 0 ? 0 : (R > 5 ? 5 : R)];
    }

    // Both wagons share identical baseline speeds (340 loaded / 385 empty cm/s); convoy upgrades scale cleanly.
    constexpr float LumberLoadedSpeedCmPerSec(uint64 Ranks)
    {
        constexpr float Table[3] = { 340.f, 410.f, 445.f };
        return Table[Rank(Ranks, static_cast<int32>(ETrack::LumberConvoy))];
    }

    constexpr float LumberEmptySpeedCmPerSec(uint64 Ranks)
    {
        constexpr float Table[3] = { 385.f, 455.f, 490.f };
        return Table[Rank(Ranks, static_cast<int32>(ETrack::LumberConvoy))];
    }

    constexpr float QuarryLoadedSpeedCmPerSec(uint64 Ranks)
    {
        constexpr float Table[3] = { 340.f, 425.f, 460.f };
        return Table[Rank(Ranks, static_cast<int32>(ETrack::QuarryConvoy))];
    }

    constexpr float QuarryEmptySpeedCmPerSec(uint64 Ranks)
    {
        constexpr float Table[3] = { 385.f, 470.f, 505.f };
        return Table[Rank(Ranks, static_cast<int32>(ETrack::QuarryConvoy))];
    }

    constexpr bool HasEmergencyConvoy(uint64 Ranks, EOutpost Outpost)
    {
        const int32 Idx = (Outpost == EOutpost::Quarry) ? static_cast<int32>(ETrack::QuarryConvoy) : static_cast<int32>(ETrack::LumberConvoy);
        return Rank(Ranks, Idx) >= 2;
    }

    constexpr int32 EmergencyRescuePercent = 70;
    constexpr float EmergencyRescueDeadlineHour = 12.0f;

    struct FBonusCargoItem
    {
        const TCHAR* Definition = TEXT("");
        const TCHAR* DisplayName = TEXT("");
        int32 Count = 0;
    };

    inline uint32 DeterministicDayRoll(const FGuid& WorldId, uint32 Generation, int32 DeliveryDay, uint32 Salt)
    {
        uint32 H = WorldId.A ^ (WorldId.B * 0x9e3779b1u) ^ (WorldId.C * 0x85ebca77u) ^ (WorldId.D * 0xc2b2ae3du);
        H ^= Generation * 0x27d4eb2fu;
        H ^= static_cast<uint32>(DeliveryDay + 17) * 0x165667b1u;
        H ^= Salt * 0x94d049bbu;
        H ^= H >> 16;
        H *= 0x7feb352du;
        H ^= H >> 15;
        H *= 0x846ca68bu;
        H ^= H >> 16;
        return H % 100u;
    }

    inline int32 ScaledCount(int32 Base, int32 ScalePct)
    {
        if (Base <= 0 || ScalePct <= 0) return 0;
        if (ScalePct >= 100) return Base;
        return FMath::Max(1, (Base * ScalePct + 50) / 100);
    }

    inline FObservatorySoulRoll ComputeDailyObservatorySouls(
        uint64 Ranks, const FGuid& WorldId, uint32 Generation, int32 DeliveryDay, bool bStormDay)
    {
        FObservatorySoulRoll Out;
        Out.BaseSouls = DailyObservatoryBaseSouls(Ranks);
        const int32 ChimeRank = Rank(Ranks, static_cast<int32>(ETrack::ObservatoryChime));
        const int32 CritChance = ObservatorySoulCritChancePct(ChimeRank);
        Out.bCrit = (CritChance > 0) && (DeterministicDayRoll(WorldId, Generation, DeliveryDay, 127u) < static_cast<uint32>(CritChance));
        Out.CritMultPct = Out.bCrit ? ObservatorySoulCritMultiplierPct(ChimeRank) : 100;
        Out.StormBonus = bStormDay ? ObservatoryStormDayBonusSouls(ChimeRank) : 0;
        Out.TotalSouls = (Out.BaseSouls * Out.CritMultPct + 50) / 100 + Out.StormBonus;
        return Out;
    }

    inline void AddRandomEnchantmentScroll(
        const FGuid& WorldId, uint32 Generation, int32 DeliveryDay, uint32 Salt,
        int32 ScalePct, TArray<FBonusCargoItem>& OutItems)
    {
        struct FScrollDef { const TCHAR* Id; const TCHAR* Label; };
        static constexpr FScrollDef Scrolls[] = {
            { TEXT("enchant_scroll_convergence"), TEXT("附魔卷轴：汇聚") },
            { TEXT("enchant_scroll_heavy"), TEXT("附魔卷轴：沉重") },
            { TEXT("enchant_scroll_sharp"), TEXT("附魔卷轴：锋利的") },
            { TEXT("enchant_scroll_calm"), TEXT("附魔卷轴：冷静的") },
            { TEXT("enchant_scroll_boundless_strength"), TEXT("附魔卷轴：力大无穷") },
            { TEXT("enchant_scroll_blood_wolf"), TEXT("附魔卷轴：血狼") },
            { TEXT("enchant_scroll_frost_hawk"), TEXT("附魔卷轴：霜鸦") },
            { TEXT("enchant_scroll_azure_dragon"), TEXT("附魔卷轴：苍龙") },
            { TEXT("enchant_scroll_dealer"), TEXT("附魔卷轴：庄家") },
            { TEXT("enchant_scroll_big_blind"), TEXT("附魔卷轴：大盲注") },
            { TEXT("enchant_scroll_berserk"), TEXT("附魔卷轴：狂暴的") },
            { TEXT("enchant_scroll_cowboy"), TEXT("附魔卷轴：牛仔") },
            { TEXT("enchant_scroll_rift_slash"), TEXT("附魔卷轴：裂空") },
            { TEXT("enchant_scroll_electrified"), TEXT("附魔卷轴：感电的") },
            { TEXT("enchant_scroll_shatter_bullet"), TEXT("附魔卷轴：碎裂子弹") },
            { TEXT("enchant_scroll_skeleton"), TEXT("附魔卷轴：骷髅射手") },
            { TEXT("enchant_scroll_tarantula"), TEXT("附魔卷轴：狼蛛") },
            { TEXT("enchant_scroll_turbocharger"), TEXT("附魔卷轴：涡轮增压") },
        };
        const int32 FinalCnt = ScaledCount(1, ScalePct);
        if (FinalCnt <= 0) return;
        const uint32 Pick = DeterministicDayRoll(WorldId, Generation, DeliveryDay, Salt) % UE_ARRAY_COUNT(Scrolls);
        OutItems.Add({ Scrolls[Pick].Id, Scrolls[Pick].Label, FinalCnt });
    }

    inline void BuildDailyBonusCargo(
        EOutpost Outpost, uint64 Ranks, const FGuid& WorldId, uint32 Generation, int32 DeliveryDay,
        int32 ScalePct, TArray<FBonusCargoItem>& OutItems)
    {
        OutItems.Reset();
        auto Add = [&](const TCHAR* Def, const TCHAR* Label, int32 Cnt)
        {
            const int32 FinalCnt = ScaledCount(Cnt, ScalePct);
            if (FinalCnt > 0) OutItems.Add({ Def, Label, FinalCnt });
        };

        if (Outpost == EOutpost::LumberMill)
        {
            const int32 CoreRank = Rank(Ranks, static_cast<int32>(ETrack::LumberCores));
            if (CoreRank == 1)
            {
                Add(TEXT("wood_core_plain"), TEXT("原木芯"), 3);
                if (DeterministicDayRoll(WorldId, Generation, DeliveryDay, 11u) < 40u)
                {
                    Add(TEXT("wood_core_iron"), TEXT("铁木芯"), 1);
                }
            }
            else if (CoreRank == 2)
            {
                Add(TEXT("wood_core_iron"), TEXT("铁木芯"), 2);
                Add(TEXT("wood_core_redgrain"), TEXT("赤纹木芯"), 1);
                Add(TEXT("search_laminated_strip"), TEXT("层压木条"), 2);
            }
            else if (CoreRank >= 3)
            {
                Add(TEXT("wood_core_ancient"), TEXT("古树木芯"), 1);
                Add(TEXT("wood_core_ebony"), TEXT("乌檀木芯"), 1);
                Add(TEXT("search_resin_adhesive"), TEXT("树脂胶包"), 2);
                if (DeterministicDayRoll(WorldId, Generation, DeliveryDay, 19u) < 35u)
                {
                    Add(TEXT("wood_core_spirit"), TEXT("灵纹木芯"), 1);
                }
            }

            const int32 PrefabRank = Rank(Ranks, static_cast<int32>(ETrack::LumberPrefab));
            if (PrefabRank == 1)
            {
                Add(TEXT("voxel_block_wood"), TEXT("木材体素块"), 15);
            }
            else if (PrefabRank >= 2)
            {
                Add(TEXT("voxel_block_wood"), TEXT("木材体素块"), 35);
            }
            return;
        }

        if (Outpost == EOutpost::Quarry)
        {
            // White Cliffs Quarry bonus cargo
            const int32 VeinRank = Rank(Ranks, static_cast<int32>(ETrack::QuarryVeins));
            if (VeinRank == 1)
            {
                Add(TEXT("iron_ore"), TEXT("铁矿"), 6);
                Add(TEXT("copper_ore"), TEXT("铜矿"), 4);
                Add(TEXT("coalOre"), TEXT("煤矿"), 2);
            }
            else if (VeinRank == 2)
            {
                Add(TEXT("iron_ore"), TEXT("铁矿"), 10);
                Add(TEXT("silver_ore"), TEXT("银矿"), 3);
                Add(TEXT("sulfurOre"), TEXT("硫磺矿"), 2);
                Add(TEXT("enhancement_stone"), TEXT("强化石"), 1);
            }
            else if (VeinRank == 3)
            {
                Add(TEXT("iron_ore"), TEXT("铁矿"), 12);
                Add(TEXT("silver_ore"), TEXT("银矿"), 4);
                Add(TEXT("gold_ore"), TEXT("金矿"), 3);
                Add(TEXT("obsidian"), TEXT("黑曜石"), 1);
                Add(TEXT("enhancement_stone"), TEXT("强化石"), 2);
            }
            else if (VeinRank >= 4)
            {
                Add(TEXT("iron_ore"), TEXT("铁矿"), 14);
                Add(TEXT("gold_ore"), TEXT("金矿"), 4);
                Add(TEXT("obsidian"), TEXT("黑曜石"), 2);
                Add(TEXT("enhancement_stone"), TEXT("强化石"), 3);
                const uint32 Roll = DeterministicDayRoll(WorldId, Generation, DeliveryDay, 37u);
                if (Roll < 45u) Add(TEXT("mithrilOre"), TEXT("铂金"), 1);
                else if (Roll < 80u) Add(TEXT("starSapphire"), TEXT("星光蓝宝石"), 1);
                else Add(TEXT("diamond"), TEXT("金刚石"), 1);
            }

            const int32 MasonryRank = Rank(Ranks, static_cast<int32>(ETrack::QuarryMasonry));
            if (MasonryRank == 1)
            {
                Add(TEXT("voxel_block_stone"), TEXT("石块体素块"), 12);
                Add(TEXT("voxel_block_roof_slate"), TEXT("石板瓦体素块"), 6);
            }
            else if (MasonryRank >= 2)
            {
                Add(TEXT("voxel_block_castle"), TEXT("城墙石体素块"), 18);
                Add(TEXT("voxel_block_marble"), TEXT("大理石体素块"), 6);
            }
            return;
        }

        if (Outpost == EOutpost::Observatory)
        {
            const int32 ArcanaRank = Rank(Ranks, static_cast<int32>(ETrack::ObservatoryArcana));
            if (ArcanaRank == 1)
            {
                Add(TEXT("magic_dust"), TEXT("魔法粉尘"), 4);
                Add(TEXT("enhancement_stone"), TEXT("强化石"), 1);
            }
            else if (ArcanaRank == 2)
            {
                Add(TEXT("magic_dust"), TEXT("魔法粉尘"), 8);
                Add(TEXT("enhancement_stone"), TEXT("强化石"), 2);
                Add(TEXT("alchemy_active_catalyst"), TEXT("活性催化晶"), 2);
            }
            else if (ArcanaRank >= 3)
            {
                Add(TEXT("magic_dust"), TEXT("魔法粉尘"), 12);
                Add(TEXT("enhancement_stone"), TEXT("强化石"), 3);
                Add(TEXT("alchemy_active_catalyst"), TEXT("活性催化晶"), 3);
                const uint32 RareRoll = DeterministicDayRoll(WorldId, Generation, DeliveryDay, 131u);
                if (RareRoll < 35u) Add(TEXT("starSapphire"), TEXT("星光蓝宝石"), 1);
                else if (RareRoll < 60u) Add(TEXT("diamond"), TEXT("金刚石"), 1);
                else if (RareRoll < 80u) Add(TEXT("mithrilOre"), TEXT("铂金"), 1);
                else Add(TEXT("craft_gold_astrolabe"), TEXT("黄金星象仪"), 1);
            }
            if (Rank(Ranks, static_cast<int32>(ETrack::ObservatoryChime)) >= 2)
            {
                AddRandomEnchantmentScroll(WorldId, Generation, DeliveryDay, 139u, ScalePct, OutItems);
            }
            return;
        }

        // Witch's Hut Research Outpost daily herb, potion, magic dust & scroll cargo (100% verified items.json IDs!)
        const int32 ScrollRank = Rank(Ranks, static_cast<int32>(ETrack::ResearchScrolls));
        const bool bDoubleCrit = (ScrollRank >= 1) && (DeterministicDayRoll(WorldId, Generation, DeliveryDay, 73u) < 30u);
        const int32 CritMult = bDoubleCrit ? 2 : 1;

        const int32 HerbEach = DailyHerbEachQuota(Ranks) * CritMult;
        Add(TEXT("alchemy_redvein_extract"), TEXT("赤脉根萃取物"), HerbEach);
        Add(TEXT("alchemy_bluemarrow_crystals"), TEXT("蓝髓菌结晶"), HerbEach);
        Add(TEXT("alchemy_pure_base_fluid"), TEXT("高纯调配基液"), HerbEach);

        const int32 BrewRank = Rank(Ranks, static_cast<int32>(ETrack::ResearchBrewing));
        if (BrewRank == 1)
        {
            Add(TEXT("hp_potion_medium"), TEXT("中级生命药水"), 2 * CritMult);
            Add(TEXT("mp_potion_medium"), TEXT("中级魔法药水"), 2 * CritMult);
            Add(TEXT("alchemy_compound_stabilizer"), TEXT("复合稳定剂"), 2 * CritMult);
        }
        else if (BrewRank == 2)
        {
            Add(TEXT("hp_potion_high"), TEXT("高级生命药水"), 2 * CritMult);
            Add(TEXT("mp_potion_high"), TEXT("高级魔法药水"), 2 * CritMult);
            Add(TEXT("alchemy_compound_stabilizer"), TEXT("复合稳定剂"), 3 * CritMult);
        }
        else if (BrewRank >= 3)
        {
            Add(TEXT("hp_potion_special"), TEXT("特级生命药水"), 1 * CritMult);
            Add(TEXT("mp_potion_special"), TEXT("特级魔法药水"), 1 * CritMult);
            Add(TEXT("hp_potion_high"), TEXT("高级生命药水"), 2 * CritMult);
            Add(TEXT("mp_potion_high"), TEXT("高级魔法药水"), 2 * CritMult);
        }

        const int32 ArcanaRank = Rank(Ranks, static_cast<int32>(ETrack::ResearchArcana));
        int32 MagicDustCnt = 0;
        if (ArcanaRank == 1)
        {
            MagicDustCnt += 3;
            Add(TEXT("alchemy_silverleaf_essence"), TEXT("银叶花精华"), 2);
        }
        else if (ArcanaRank == 2)
        {
            MagicDustCnt += 6;
            Add(TEXT("alchemy_silverleaf_essence"), TEXT("银叶花精华"), 3);
            Add(TEXT("alchemy_active_catalyst"), TEXT("活性催化晶"), 2);
        }
        else if (ArcanaRank >= 3)
        {
            MagicDustCnt += 10;
            Add(TEXT("alchemy_silverleaf_essence"), TEXT("银叶花精华"), 5);
            Add(TEXT("alchemy_active_catalyst"), TEXT("活性催化晶"), 4);
        }

        if (ScrollRank == 1) MagicDustCnt += 4;
        else if (ScrollRank >= 2) MagicDustCnt += 6;
        if (MagicDustCnt > 0)
        {
            Add(TEXT("magic_dust"), TEXT("魔法粉尘"), MagicDustCnt);
        }

        if (ScrollRank >= 2)
        {
            AddRandomEnchantmentScroll(WorldId, Generation, DeliveryDay, 109u, ScalePct, OutItems);
        }
    }

    inline const TCHAR* TrackTitle(int32 Idx)
    {
        switch (Idx)
        {
        case 0: return TEXT("伐木规模");
        case 1: return TEXT("良材选芯");
        case 2: return TEXT("锯木预制");
        case 3: return TEXT("重装运木车队");
        case 4: return TEXT("开采规模");
        case 5: return TEXT("深层矿脉勘探");
        case 6: return TEXT("石匠精切");
        case 7: return TEXT("重型运石车队");
        case 8: return TEXT("草药采集规模");
        case 9: return TEXT("炼金蒸馏工坊");
        case 10: return TEXT("魔导触媒提纯");
        case 11: return TEXT("奥术抄录研习");
        case 12: return TEXT("星轨灵魂共鸣");
        case 13: return TEXT("天象事件预测");
        case 14: return TEXT("星象仪精炼副产");
        case 15: return TEXT("钟塔星律增幅");
        default: return TEXT("未知项目");
        }
    }

    inline const TCHAR* TrackCategory(int32 Idx)
    {
        if (IsObservatoryTrack(Idx))
        {
            switch (Idx % 4)
            {
            case 0: return TEXT("灵魂产出");
            case 1: return TEXT("事件预报");
            case 2: return TEXT("奥术副产");
            default: return TEXT("星象暴击");
            }
        }
        if (IsWitchHutTrack(Idx))
        {
            switch (Idx % 4)
            {
            case 0: return TEXT("基础采集");
            case 1: return TEXT("药水炼制");
            case 2: return TEXT("奥术精粹");
            default: return TEXT("卷轴研习");
            }
        }
        switch (Idx % 4)
        {
        case 0: return TEXT("基础产能");
        case 1: return TEXT("高阶副产");
        case 2: return TEXT("建材直供");
        default: return TEXT("物流抗阻");
        }
    }

    inline const TCHAR* TrackGlyph(int32 Idx)
    {
        switch (Idx)
        {
        case 0: return TEXT("木");
        case 1: return TEXT("芯");
        case 2: return TEXT("板");
        case 3: return TEXT("车");
        case 4: return TEXT("石");
        case 5: return TEXT("矿");
        case 6: return TEXT("砖");
        case 7: return TEXT("运");
        case 8: return TEXT("草");
        case 9: return TEXT("药");
        case 10: return TEXT("尘");
        case 11: return TEXT("卷");
        case 12: return TEXT("魂");
        case 13: return TEXT("象");
        case 14: return TEXT("晶");
        case 15: return TEXT("钟");
        default: return TEXT("据");
        }
    }

    inline const TCHAR* OutpostPlateFile(EOutpost Outpost)
    {
        if (Outpost == EOutpost::Observatory) return TEXT("ObservatoryCamp.jpg");
        if (Outpost == EOutpost::WitchHut) return TEXT("WitchHutOutpost.jpg");
        return (Outpost == EOutpost::Quarry) ? TEXT("QuarryCamp.jpg") : TEXT("LumberMill.jpg");
    }

    inline const TCHAR* TrackIconFile(int32 Idx)
    {
        switch (Idx)
        {
        case 0: return TEXT("lumber_scale.png");
        case 1: return TEXT("lumber_cores.png");
        case 2: return TEXT("lumber_prefab.png");
        case 3: return TEXT("lumber_convoy.png");
        case 4: return TEXT("quarry_scale.png");
        case 5: return TEXT("quarry_veins.png");
        case 6: return TEXT("quarry_masonry.png");
        case 7: return TEXT("quarry_convoy.png");
        case 8: return TEXT("witchhut_harvest.png");
        case 9: return TEXT("witchhut_brewing.png");
        case 10: return TEXT("witchhut_arcana.png");
        case 11: return TEXT("witchhut_scrolls.png");
        case 12: return TEXT("observatory_souls.png");
        case 13: return TEXT("observatory_forecast.png");
        case 14: return TEXT("observatory_arcana.png");
        case 15: return TEXT("observatory_chime.png");
        default: return TEXT("lumber_scale.png");
        }
    }

    inline FString OutpostEtaText(EOutpost Outpost, int32 ConvoyRank)
    {
        const bool bQuarry = (Outpost == EOutpost::Quarry);
        const uint64 DummyRanks = SetRank(0, bQuarry ? 7 : 3, ConvoyRank);
        const float Speed = bQuarry
            ? QuarryLoadedSpeedCmPerSec(DummyRanks)
            : LumberLoadedSpeedCmPerSec(DummyRanks);
        const float RouteMeters = bQuarry ? 700.8f : 372.8f;
        const float GameHours = (RouteMeters / (Speed * 0.01f)) / 90.0f;
        const int32 TravelMins = FMath::RoundToInt(GameHours * 60.0f) + 3;
        const int32 StartMins = bQuarry ? (16 * 60) : (17 * 60);
        const int32 ArrMins = StartMins + TravelMins;
        return FString::Printf(TEXT("%02d:%02d"), (ArrMins / 60) % 24, ArrMins % 60);
    }

    inline const TCHAR* TrackShortDesc(int32 Idx)
    {
        switch (Idx)
        {
        case 0: return TEXT("提升每日木材配额与工人作业节拍。");
        case 1: return TEXT("每日随车附带高阶木芯与木工辅料。");
        case 2: return TEXT("每日直供预制木材体素块入仓。");
        case 3: return TEXT("提升运木车速；满级解锁夜袭次日 70% 补发。");
        case 4: return TEXT("提升每日石块配额与工人采掘节拍。");
        case 5: return TEXT("每日随车附带金属矿石、强化石与稀有矿晶。");
        case 6: return TEXT("每日直供石材、瓦片、城墙石与大理石体素块。");
        case 7: return TEXT("提升运石车速；满级解锁夜袭次日 70% 补发。");
        case 8: return TEXT("扩大林间采药规模，提升赤脉根、蓝髓菌、调配基液日产与作业节拍。");
        case 9: return TEXT("改造户外药釜与蒸馏器具，每日随车交付各阶生命/魔法药水与稳定剂。");
        case 10: return TEXT("精炼林间魔力微尘，每日随车交付魔法粉尘、银叶花精华与活性催化晶。");
        case 11: return TEXT("解锁草药/炼金 30% 双倍暴击；满级每日额外抄录 1 张随机附魔卷轴。");
        case 12: return TEXT("校准天文台星轨聚灵仪，大幅提升科学家每日 18:00 被动凝练的灵魂产量。");
        case 13: return TEXT("接入右上角事件栏：逐阶解锁 24 小时、3 日多事件与 5 日全周期天气预报及夜袭倒计时预警。");
        case 14: return TEXT("每日 18:00 科研结算时，同步将精炼魔法粉尘、强化石、活性催化晶与稀有星晶直入个人主仓库。");
        case 15: return TEXT("钟塔与星盘共鸣：解锁每日灵魂星象暴击与暴风雨日额外奖励；满级每日再赠 1 张随机附魔卷轴。");
        default: return TEXT("");
        }
    }

    // Compact value shown on the Siege-style "Current -> Next" row.
    inline FString TrackValueShort(int32 Idx, int32 RankValue)
    {
        switch (Idx)
        {
        case 0:
            return FString::Printf(TEXT("木材×%d · %.2f×"),
                DailyBaseQuotaFromScaleRank(RankValue),
                WorkerActionRateScale(SetRank(0, 0, RankValue), EOutpost::LumberMill));
        case 1:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("原木芯×3 · 40%铁木芯");
            if (RankValue == 2) return TEXT("铁×2 · 赤纹×1 · 木条×2");
            return TEXT("古树/乌檀芯 · 树脂×2 · 35%灵纹");
        case 2:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("木体素×15/日");
            return TEXT("木体素×35/日");
        case 3:
        {
            const float Spd = LumberLoadedSpeedCmPerSec(SetRank(0, 3, RankValue));
            const FString Eta = OutpostEtaText(EOutpost::LumberMill, RankValue);
            return RankValue >= 2
                ? FString::Printf(TEXT("%.0f cm/s · %s · 补70%%"), Spd, *Eta)
                : FString::Printf(TEXT("%.0f cm/s · 抵 %s"), Spd, *Eta);
        }
        case 4:
            return FString::Printf(TEXT("石块×%d · %.2f×"),
                DailyBaseQuotaFromScaleRank(RankValue),
                WorkerActionRateScale(SetRank(0, 4, RankValue), EOutpost::Quarry));
        case 5:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("铁×6 · 铜×4 · 煤×2");
            if (RankValue == 2) return TEXT("铁×10 · 银×3 · 硫×2 · 强×1");
            if (RankValue == 3) return TEXT("铁×12 · 银×4 · 金×3 · 黑曜 · 强×2");
            return TEXT("铁×14 · 金×4 · 黑曜×2 · 强×3 · 稀有晶");
        case 6:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("石×12 · 石板瓦×6");
            return TEXT("城墙石×18 · 大理石×6");
        case 7:
        {
            const float Spd = QuarryLoadedSpeedCmPerSec(SetRank(0, 7, RankValue));
            const FString Eta = OutpostEtaText(EOutpost::Quarry, RankValue);
            return RankValue >= 2
                ? FString::Printf(TEXT("%.0f cm/s · %s · 补70%%"), Spd, *Eta)
                : FString::Printf(TEXT("%.0f cm/s · 抵 %s"), Spd, *Eta);
        }
        case 8:
            return FString::Printf(TEXT("三类药材各×%d · %.2f×"),
                DailyHerbQuotaFromHarvestRank(RankValue),
                WorkerActionRateScale(SetRank(0, 8, RankValue), EOutpost::WitchHut));
        case 9:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("中级红蓝×2 · 稳定剂×2");
            if (RankValue == 2) return TEXT("高级红蓝×2 · 稳定剂×3");
            return TEXT("特级红蓝×1 · 高级红蓝×2");
        case 10:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("粉尘×3 · 银叶花×2");
            if (RankValue == 2) return TEXT("粉尘×6 · 银叶×3 · 催化×2");
            return TEXT("粉尘×10 · 银叶×5 · 催化×4");
        case 11:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("粉尘+4 · 30% 双倍暴击");
            return TEXT("粉尘+6 · 30%暴击 · 附魔卷轴×1");
        case 12:
            return FString::Printf(TEXT("灵魂 +%d/日"), DailyObservatorySoulsFromRank(RankValue));
        case 13:
            if (RankValue <= 0) return TEXT("近况监测（30分内）");
            if (RankValue == 1) return TEXT("24小时精准天气预报");
            if (RankValue == 2) return TEXT("3日多事件 · 暴风雨预警");
            return TEXT("5日全天象 · 夜袭倒计时");
        case 14:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("粉尘×4 · 强化石×1");
            if (RankValue == 2) return TEXT("粉尘×8 · 强化石×2 · 催化×2");
            return TEXT("粉尘×12 · 强化×3 · 稀有星晶");
        case 15:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("30% 1.5×暴击 · 雷暴+100魂");
            return TEXT("45% 2×暴击 · 雷暴+100 · 卷轴×1");
        default:
            return TEXT("");
        }
    }

    inline FString TrackTierEffect(int32 Idx, int32 RankValue)
    {
        switch (Idx)
        {
        case 0:
            return FString::Printf(TEXT("木材×%d/日 · 节拍 %.2f×"),
                DailyBaseQuotaFromScaleRank(RankValue),
                WorkerActionRateScale(SetRank(0, 0, RankValue), EOutpost::LumberMill));
        case 1:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("原木芯×3 · 40% 铁木芯×1");
            if (RankValue == 2) return TEXT("铁木芯×2 · 赤纹木芯×1 · 层压木条×2");
            return TEXT("古树/乌檀芯×1 · 树脂胶包×2 · 35% 灵纹芯");
        case 2:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("木材体素块×15/日");
            return TEXT("木材体素块×35/日");
        case 3:
            if (RankValue <= 0) return TEXT("340 cm/s · 17:00 发车");
            if (RankValue == 1) return TEXT("410 cm/s (+20%) · 预计 18:03 抵城");
            return TEXT("445 cm/s (+31%) · 午前清怪补发 70%");
        case 4:
            return FString::Printf(TEXT("石块×%d/日 · 节拍 %.2f×"),
                DailyBaseQuotaFromScaleRank(RankValue),
                WorkerActionRateScale(SetRank(0, 4, RankValue), EOutpost::Quarry));
        case 5:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("铁矿×6 · 铜矿×4 · 煤矿×2");
            if (RankValue == 2) return TEXT("铁×10 · 银×3 · 硫磺×2 · 强化石×1");
            if (RankValue == 3) return TEXT("铁×12 · 银×4 · 金×3 · 黑曜石×1 · 强化石×2");
            return TEXT("铁×14 · 金×4 · 黑曜石×2 · 强化石×3 · 稀有晶×1");
        case 6:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("石块体素×12 · 石板瓦体素×6");
            return TEXT("城墙石体素×18 · 大理石体素×6");
        case 7:
            if (RankValue <= 0) return TEXT("340 cm/s · 16:00 发车");
            if (RankValue == 1) return TEXT("425 cm/s (+25%) · 预计 17:53 抵城");
            return TEXT("460 cm/s (+35%) · 午前清怪补发 70%");
        case 8:
            return FString::Printf(TEXT("赤脉/蓝髓/基液各×%d/日 · 节拍 %.2f×"),
                DailyHerbQuotaFromHarvestRank(RankValue),
                WorkerActionRateScale(SetRank(0, 8, RankValue), EOutpost::WitchHut));
        case 9:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("中级生命/魔法药水各×2 · 稳定剂×2");
            if (RankValue == 2) return TEXT("高级生命/魔法药水各×2 · 稳定剂×3");
            return TEXT("特级生命/魔法药水各×1 · 高级各×2");
        case 10:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("魔法粉尘×3 · 银叶花精华×2");
            if (RankValue == 2) return TEXT("魔法粉尘×6 · 银叶×3 · 活性催化晶×2");
            return TEXT("魔法粉尘×10 · 银叶×5 · 活性催化晶×4");
        case 11:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("魔法粉尘+4/日 · 草药/炼金 30% 双倍");
            return TEXT("魔法粉尘+6/日 · 30% 双倍 · 随机附魔卷轴×1");
        case 12:
            return FString::Printf(TEXT("每日 18:00 被动产出 +%d 灵魂"), DailyObservatorySoulsFromRank(RankValue));
        case 13:
            if (RankValue <= 0) return TEXT("仅监测进行中或 30 分钟内即将降雨");
            if (RankValue == 1) return TEXT("事件栏解锁未来 24 小时精准天气预报（含分钟倒计时与分阶段）");
            if (RankValue == 2) return TEXT("扩展至未来 3 日多事件时间轴 + 暴风雨红标提前预警");
            return TEXT("扩展至未来 5 日全天象日程 + 村庄夜袭倒计时/波次联动");
        case 14:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("魔法粉尘×4 · 强化石×1（18:00 直入个人仓库）");
            if (RankValue == 2) return TEXT("魔法粉尘×8 · 强化石×2 · 活性催化晶×2");
            return TEXT("魔法粉尘×12 · 强化石×3 · 催化晶×3 · 稀有星晶/黄金星象仪×1");
        case 15:
            if (RankValue <= 0) return TEXT("未解锁");
            if (RankValue == 1) return TEXT("每日灵魂 30% 触发 1.5× 星象暴击 · 暴风雨日额外 +100 灵魂");
            return TEXT("每日灵魂 45% 触发 2× 星象暴击 · 雷暴+100 · 随机附魔卷轴×1");
        default:
            return TEXT("");
        }
    }

    inline FString TrackCompactDelta(int32 Idx, int32 CurrentRank)
    {
        const int32 Cap = MaxRank(Idx);
        if (CurrentRank >= Cap) return TEXT("满级生效");
        const int32 Next = CurrentRank + 1;
        switch (Idx)
        {
        case 0:
            return FString::Printf(TEXT("+%d 木/日"), DailyBaseQuotaFromScaleRank(Next) - DailyBaseQuotaFromScaleRank(CurrentRank));
        case 1:
            return Next == 1 ? TEXT("首阶解锁") : (Next == 2 ? TEXT("高阶木芯") : TEXT("顶阶木芯"));
        case 2:
            return Next == 1 ? TEXT("+15/日") : TEXT("+20/日");
        case 3:
            return Next == 1 ? TEXT("+20% 提速") : TEXT("+31% · 补发70%");
        case 4:
            return FString::Printf(TEXT("+%d 石/日"), DailyBaseQuotaFromScaleRank(Next) - DailyBaseQuotaFromScaleRank(CurrentRank));
        case 5:
            return Next == 1 ? TEXT("首阶解锁") : (Next == 2 ? TEXT("+银/强化石") : (Next == 3 ? TEXT("+金/黑曜石") : TEXT("+稀有矿晶")));
        case 6:
            return Next == 1 ? TEXT("+18 体素/日") : TEXT("高阶城防石");
        case 7:
            return Next == 1 ? TEXT("+25% 提速") : TEXT("+35% · 补发70%");
        case 8:
            return FString::Printf(TEXT("各+%d 药材/日"), DailyHerbQuotaFromHarvestRank(Next) - DailyHerbQuotaFromHarvestRank(CurrentRank));
        case 9:
            return Next == 1 ? TEXT("中级药水") : (Next == 2 ? TEXT("高级药水") : TEXT("特级药水"));
        case 10:
            return Next == 1 ? TEXT("+粉尘/银叶") : (Next == 2 ? TEXT("+催化晶") : TEXT("顶阶精粹"));
        case 11:
            return Next == 1 ? TEXT("30% 双倍") : TEXT("+随机附魔卷轴");
        case 12:
            return FString::Printf(TEXT("+%d 灵魂/日"), DailyObservatorySoulsFromRank(Next) - DailyObservatorySoulsFromRank(CurrentRank));
        case 13:
            return Next == 1 ? TEXT("解锁24h预报") : (Next == 2 ? TEXT("3日多事件") : TEXT("5日+夜袭联动"));
        case 14:
            return Next == 1 ? TEXT("+粉尘/强化石") : (Next == 2 ? TEXT("+活性催化晶") : TEXT("+稀有星晶"));
        case 15:
            return Next == 1 ? TEXT("30%暴击+雷暴奖") : TEXT("45%双倍+附魔卷");
        default:
            return TEXT("");
        }
    }

    inline FString OutpostDailyManifestSummary(EOutpost Outpost, uint64 Ranks)
    {
        TArray<FString> Parts;
        if (Outpost == EOutpost::LumberMill)
        {
            Parts.Add(FString::Printf(TEXT("木材×%d"), DailyWoodQuota(Ranks)));
            const int32 C = Rank(Ranks, 1);
            if (C == 1) Parts.Add(TEXT("原木芯×3(40%铁木芯)"));
            else if (C == 2) Parts.Add(TEXT("铁/赤纹木芯+木条"));
            else if (C >= 3) Parts.Add(TEXT("古树/乌檀芯+树脂(35%灵纹)"));
            const int32 P = Rank(Ranks, 2);
            if (P == 1) Parts.Add(TEXT("木体素×15"));
            else if (P >= 2) Parts.Add(TEXT("木体素×35"));
        }
        else if (Outpost == EOutpost::Quarry)
        {
            Parts.Add(FString::Printf(TEXT("石块×%d"), DailyStoneQuota(Ranks)));
            const int32 V = Rank(Ranks, 5);
            if (V == 1) Parts.Add(TEXT("铁/铜/煤矿"));
            else if (V == 2) Parts.Add(TEXT("铁/银/硫磺+强化石×1"));
            else if (V == 3) Parts.Add(TEXT("铁/银/金/黑曜石+强化石×2"));
            else if (V >= 4) Parts.Add(TEXT("金/黑曜石+强化石×3+稀有晶"));
            const int32 M = Rank(Ranks, 6);
            if (M == 1) Parts.Add(TEXT("石/瓦体素×18"));
            else if (M >= 2) Parts.Add(TEXT("城墙/大理石体素×24"));
        }
        else if (Outpost == EOutpost::Observatory)
        {
            Parts.Add(FString::Printf(TEXT("灵魂+%d"), DailyObservatoryBaseSouls(Ranks)));
            const int32 F = ObservatoryForecastRank(Ranks);
            if (F == 1) Parts.Add(TEXT("事件栏24h预报"));
            else if (F == 2) Parts.Add(TEXT("事件栏3日多事件"));
            else if (F >= 3) Parts.Add(TEXT("5日天象+夜袭联动"));
            const int32 A = Rank(Ranks, static_cast<int32>(ETrack::ObservatoryArcana));
            if (A == 1) Parts.Add(TEXT("粉尘×4+强化×1"));
            else if (A == 2) Parts.Add(TEXT("粉尘×8+强化×2+催化×2"));
            else if (A >= 3) Parts.Add(TEXT("粉尘×12+强化×3+稀有星晶"));
            const int32 C = Rank(Ranks, static_cast<int32>(ETrack::ObservatoryChime));
            if (C == 1) Parts.Add(TEXT("30%×1.5暴击+雷暴奖"));
            else if (C >= 2) Parts.Add(TEXT("45%×2暴击+随机附魔卷"));
        }
        else
        {
            Parts.Add(FString::Printf(TEXT("赤脉/蓝髓/基液各×%d"), DailyHerbEachQuota(Ranks)));
            const int32 B = Rank(Ranks, 9);
            if (B == 1) Parts.Add(TEXT("中级红蓝×2"));
            else if (B == 2) Parts.Add(TEXT("高级红蓝×2"));
            else if (B >= 3) Parts.Add(TEXT("特级+高级红蓝"));
            const int32 A = Rank(Ranks, 10);
            const int32 S = Rank(Ranks, 11);
            const int32 Dust = (A == 1 ? 3 : A == 2 ? 6 : A >= 3 ? 10 : 0) + (S == 1 ? 4 : S >= 2 ? 6 : 0);
            if (Dust > 0) Parts.Add(FString::Printf(TEXT("魔法粉尘×%d"), Dust));
            if (A >= 2) Parts.Add(TEXT("银叶+催化晶"));
            else if (A == 1) Parts.Add(TEXT("银叶×2"));
            if (S >= 2) Parts.Add(TEXT("随机附魔卷轴×1"));
            else if (S == 1) Parts.Add(TEXT("30%双倍"));
        }
        return FString::Join(Parts, TEXT(" · "));
    }
}
