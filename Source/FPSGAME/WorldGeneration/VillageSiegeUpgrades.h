#pragma once

#include "CoreMinimal.h"

namespace VillageSiegeUpgrades
{
    enum class EFacility : uint8 { Trebuchet = 0, Ballista = 1, HotOil = 2, LightningSpire = 3, SmartTurret = 4, Fortification = 5, Searchlight = 6 };
    inline constexpr EFacility Trebuchet = EFacility::Trebuchet;
    inline constexpr EFacility Ballista = EFacility::Ballista;
    inline constexpr EFacility HotOil = EFacility::HotOil;
    inline constexpr EFacility LightningSpire = EFacility::LightningSpire;
    inline constexpr EFacility SmartTurret = EFacility::SmartTurret;
    inline constexpr EFacility Fortification = EFacility::Fortification;
    inline constexpr EFacility Searchlight = EFacility::Searchlight;
    inline constexpr int32 FacilityCount = 7;
    enum ESearchlightStat : uint8 { LightReach = 0, LightOutput = 1, LightTraverse = 2, LightArmor = 3, LightMark = 4 };
    constexpr int32 LightMarkMaxRank = 8;
    constexpr int32 LightMarkPercent(int32 Level) { return 4 + 2 * FMath::Clamp(Level,0,LightMarkMaxRank); }
    constexpr float LightHalfAngle = 30.f;
    constexpr float LightHealth = 600.f;
    enum EStat : uint8 { Damage = 0, Reload = 1, Special = 2, Reach = 3 };
    enum EOilStat : uint8 { OilDamage = 0, OilRadius = 1, OilDuration = 2, OilBurnStacks = 3, OilDrawCooldown = 4 };
    constexpr int32 OilDrawMaxRank=5;
    constexpr int32 OilDrawSeconds(int32 Level){return 20-2*FMath::Clamp(Level,0,OilDrawMaxRank);}
    enum ESpireStat : uint8 { SpireDamage = 0, SpireCooldown = 1, SpireElectrify = 2, SpireReach = 3 };
    enum ETurretStat : uint8
    {
        TurretDamage = 0,    // 火控增幅：0.85 -> 1.60 (+5%/级，15级)
        TurretFeed = 1,      // 伺服供弹：换弹 -3%/级 且 射速 +2%/级（15级）
        TurretOptics = 2,    // 光学锁敌：射程 42m -> 64.5m (+1.5m/级) 且 散布 -3%/级（15级）
        TurretWeakpoint = 3, // 弱点校准：锁头暴击率 10% / 20% / 30%（3级）
        TurretMagExpand = 4, // 弹链扩容：弹匣容量 +25% / +50% / +75%（3级）
        TurretPierce = 5     // 穿甲贯通：额外穿透 +1 / +2 / +3 目标（3级）
    };
    enum EFortificationStat : uint8
    {
        FortWallDurability = 0, // 城墙加固：耐久倍率 1.00x -> 2.50x (+10%/级，15级；石砌高墙 2600 -> 6500)
        FortGateDurability = 1, // 城门锻铁：耐久倍率 1.00x -> 2.50x (+10%/级，15级；升降铁闸 2000 -> 5000)
        FortArmor = 2,          // 厚石护甲：承伤减免 0% -> 30% (+10%/级，3级)
        FortRepairDiscount = 3  // 修缮工艺：修复耗魂减免 0% -> -45% (-15%/级，3级)
    };

    constexpr int32 StatsPerFacility = 4;
    // Keep CoreCount = 16 fixed (4*4 legacy 64-bit Low mask for Trebuchet/Ballista/HotOil/Spire).
    // Indices 16..31 live in FRanks.High. Both legacy words are full.
    constexpr int32 CoreCount = 16;
    constexpr int32 TrebuchetHotOilIdx = 16;
    constexpr int32 SmartTurretBaseIdx = 17;
    constexpr int32 SmartTurretStatCount = 6;
    constexpr int32 FortificationBaseIdx = SmartTurretBaseIdx + SmartTurretStatCount; // 23
    constexpr int32 FortificationStatCount = 4;
    constexpr int32 SearchlightBaseIdx = FortificationBaseIdx + FortificationStatCount; // 27..31, append only
    constexpr int32 SearchlightStatCount = 5;
    constexpr int32 OilDrawIdx = SearchlightBaseIdx + SearchlightStatCount;
    constexpr int32 Count = OilDrawIdx + 1;
    constexpr int32 MaxStatsPerFacility = 6;
    inline constexpr const TCHAR* TrebuchetHotOilBlueprintId = TEXT("siege_blueprint_insulated_oil_pack");
    constexpr int32 BitsPerStat = 4;
    constexpr uint64 StatMask = 0xFULL;
    static_assert(OilDrawIdx == CoreCount * 2 && Count == 33, "Preserve the two legacy rank words");

    struct FRanks
    {
        uint64 Low = 0;
        uint64 High = 0;
        uint8 OilDrawRank = 0;
        bool operator==(const FRanks& Other) const { return Low == Other.Low && High == Other.High && OilDrawRank == Other.OilDrawRank; }
        bool operator!=(const FRanks& Other) const { return !(*this == Other); }
    };

    constexpr int32 Index(EFacility Facility, int32 Stat)
    {
        if (Facility == HotOil && Stat == OilDrawCooldown) return OilDrawIdx;
        if (Facility == Searchlight) return SearchlightBaseIdx + Stat;
        if (Facility == Fortification) return FortificationBaseIdx + Stat;
        if (Facility == SmartTurret) return SmartTurretBaseIdx + Stat;
        if (Facility == Trebuchet && Stat == 4) return TrebuchetHotOilIdx;
        return static_cast<int32>(Facility) * StatsPerFacility + Stat;
    }
    constexpr int32 Index(bool Stone, EStat Stat) { return Index(Stone ? Trebuchet : Ballista, static_cast<int32>(Stat)); }
    constexpr int32 FacilityStatCount(EFacility F)
    {
        if (F == Searchlight) return SearchlightStatCount;
        if (F == SmartTurret) return SmartTurretStatCount;
        if (F == Trebuchet || F == HotOil) return 5;
        if (F == Fortification) return FortificationStatCount;
        return 4;
    }
    constexpr int32 FacilityStatIndex(EFacility F, int32 Slot) { return Index(F, Slot); }
    constexpr bool Valid(int32 Idx) { return Idx >= 0 && Idx < Count; }
    constexpr EFacility FacilityOf(int32 Idx)
    {
        if (Idx == OilDrawIdx) return HotOil;
        if (Idx >= SearchlightBaseIdx && Idx < OilDrawIdx) return Searchlight;
        if (Idx >= FortificationBaseIdx && Idx < SearchlightBaseIdx) return Fortification;
        if (Idx >= SmartTurretBaseIdx && Idx < FortificationBaseIdx) return SmartTurret;
        if (Idx == TrebuchetHotOilIdx) return Trebuchet;
        return static_cast<EFacility>(FMath::Clamp(Idx / StatsPerFacility, 0, 3));
    }
    constexpr int32 StatOf(int32 Idx)
    {
        if (Idx == OilDrawIdx) return OilDrawCooldown;
        if (Idx >= SearchlightBaseIdx && Idx < OilDrawIdx) return Idx - SearchlightBaseIdx;
        if (Idx >= FortificationBaseIdx && Idx < SearchlightBaseIdx) return Idx - FortificationBaseIdx;
        if (Idx >= SmartTurretBaseIdx && Idx < FortificationBaseIdx) return Idx - SmartTurretBaseIdx;
        if (Idx == TrebuchetHotOilIdx) return 4;
        return Idx % StatsPerFacility;
    }
    constexpr bool IsUniqueUpgrade(int32 Idx) { return Idx == TrebuchetHotOilIdx; }
    constexpr const TCHAR* RequiredBlueprint(int32 Idx) { return Idx == TrebuchetHotOilIdx ? TrebuchetHotOilBlueprintId : nullptr; }

    constexpr int32 MaxRank(int32 Idx)
    {
        if (!Valid(Idx)) return 0;
        if (Idx == TrebuchetHotOilIdx) return 1;
        if (Idx == OilDrawIdx) return OilDrawMaxRank;
        const EFacility F = FacilityOf(Idx);
        const int32 S = StatOf(Idx);
        if (F == Searchlight) return S == LightMark ? LightMarkMaxRank : (S == LightArmor ? 3 : 15);
        if (F == Fortification) return (S == FortWallDurability || S == FortGateDurability) ? 15 : 3;
        if (F == SmartTurret) return (S <= TurretOptics) ? 15 : 3;
        if (F == HotOil) return (S == OilDamage || S == OilRadius) ? 15 : 3;
        if (F == LightningSpire) return (S == SpireElectrify) ? 3 : 15;
        return (S == Damage || S == Reload || S == Reach) ? 15 : 3;
    }

    constexpr int32 FacilityMaxTotal(EFacility F)
    {
        int32 Sum = 0;
        const int32 N = FacilityStatCount(F);
        for (int32 S = 0; S < N; ++S) Sum += MaxRank(FacilityStatIndex(F, S));
        return Sum;
    }

    constexpr int32 Rank(uint64 Ranks, int32 Idx)
    {
        if (Idx < 0 || Idx >= CoreCount) return 0;
        const int32 Raw = static_cast<int32>((Ranks >> (BitsPerStat * Idx)) & StatMask);
        const int32 Cap = MaxRank(Idx);
        return Raw < Cap ? Raw : Cap;
    }

    constexpr int32 Rank(FRanks Ranks, int32 Idx)
    {
        if (!Valid(Idx)) return 0;
        if (Idx < CoreCount) return Rank(Ranks.Low, Idx);
        if (Idx == OilDrawIdx) return FMath::Min(int32(Ranks.OilDrawRank), OilDrawMaxRank);
        const int32 Local = Idx - CoreCount;
        const int32 Raw = static_cast<int32>((Ranks.High >> (BitsPerStat * Local)) & StatMask);
        const int32 Cap = MaxRank(Idx);
        return Raw < Cap ? Raw : Cap;
    }

    constexpr uint64 SetRank(uint64 Ranks, int32 Idx, int32 NewRank)
    {
        if (Idx < 0 || Idx >= CoreCount) return Ranks;
        const int32 Cap = MaxRank(Idx);
        const int32 Clamped = NewRank < 0 ? 0 : (NewRank > Cap ? Cap : NewRank);
        const int32 Shift = BitsPerStat * Idx;
        return (Ranks & ~(StatMask << Shift)) | (static_cast<uint64>(Clamped) << Shift);
    }

    constexpr FRanks SetRank(FRanks Ranks, int32 Idx, int32 NewRank)
    {
        if (!Valid(Idx)) return Ranks;
        if (Idx < CoreCount)
        {
            Ranks.Low = SetRank(Ranks.Low, Idx, NewRank);
            return Ranks;
        }
        const int32 Cap = MaxRank(Idx);
        const int32 Clamped = NewRank < 0 ? 0 : (NewRank > Cap ? Cap : NewRank);
        if (Idx == OilDrawIdx)
        {
            Ranks.OilDrawRank = uint8(Clamped);
            return Ranks;
        }
        const int32 Shift = BitsPerStat * (Idx - CoreCount);
        Ranks.High = (Ranks.High & ~(StatMask << Shift)) | (static_cast<uint64>(Clamped) << Shift);
        return Ranks;
    }

    constexpr FRanks MergeRanks(FRanks A, FRanks B)
    {
        FRanks Out{};
        for (int32 Idx = 0; Idx < Count; ++Idx)
        {
            const int32 R1 = Rank(A, Idx);
            const int32 R2 = Rank(B, Idx);
            Out = SetRank(Out, Idx, R1 > R2 ? R1 : R2);
        }
        return Out;
    }

    constexpr bool HasTrebuchetHotOil(FRanks Ranks) { return Rank(Ranks, TrebuchetHotOilIdx) > 0; }

    constexpr uint64 MigrateLegacyRanks(uint16 Legacy)
    {
        uint64 Out = 0;
        for (int32 Idx = 0; Idx < 8; ++Idx)
        {
            const int32 Old = (Legacy >> (2 * Idx)) & 3;
            Out = SetRank(Out, Idx, Old);
        }
        return Out;
    }

    struct FUpgradeQuote
    {
        int32 Souls=0;
        int32 Packs=0;
        const TCHAR* Blueprint=nullptr;

        int32 MissingPacks(int64 Available) const
        {
            return Available>=Packs ? 0 : Packs-int32(FMath::Max<int64>(0,Available));
        }
    };

    // n is the paid-for rank before the purchase. Use integer rounding so the
    // workshop and the authority quote exactly the same amount at every rank.
    constexpr FUpgradeQuote Quote(int32 Idx, int32 CurrentRank)
    {
        const int32 Cap = MaxRank(Idx);
        if (CurrentRank < 0 || CurrentRank >= Cap) return {};
        if (IsUniqueUpgrade(Idx)) return {3000,1,RequiredBlueprint(Idx)};
        const int32 Next=CurrentRank+1;
        // Only the 15-rank tracks scale material costs. The price is for the
        // destination rank, never a cumulative charge for previous milestones.
        const int32 Packs=Cap==15 ? (Next%5==0 ? Next/5 : 0)
            : (Next==Cap || (Cap==8 && Next==4) ? 1 : 0);
        const int32 Base=Cap==3 ? 200+200*CurrentRank : 100+50*CurrentRank;
        const int32 Bonus=Cap==15 ? 8000 : Cap==8 ? 4000 : Cap==5 ? 2000 : 1800;
        const int32 Span=Cap-1;
        const int32 Divisor=Span*Span*Span;
        const int32 CubicTens=(Bonus/10)*CurrentRank*CurrentRank*CurrentRank;
        return {Base+10*((CubicTens+Divisor/2)/Divisor), Packs, RequiredBlueprint(Idx)};
    }

    constexpr int32 Price(int32 Idx, int32 CurrentRank) { return Quote(Idx,CurrentRank).Souls; }

    constexpr double TurretDamageMultiplier(int32 CurrentRank) { return 0.85 + 0.05 * CurrentRank; }
    constexpr double TurretReloadScale(int32 CurrentRank) { return 1.0 - 0.03 * CurrentRank; }
    constexpr double TurretFireRateScale(int32 CurrentRank) { return 1.0 + 0.02 * CurrentRank; }
    constexpr double TurretRangeCm(int32 CurrentRank) { return 4200.0 + 150.0 * CurrentRank; }
    constexpr double TurretSpreadScale(int32 CurrentRank) { return 1.0 - 0.03 * CurrentRank; }
    constexpr double TurretWeakpointChance(int32 CurrentRank) { return 0.10 * CurrentRank; }
    constexpr double TurretMagExpandBonus(int32 CurrentRank) { return 0.25 * CurrentRank; }
    inline int32 TurretExpandedCapacity(int32 BaseCapacity, int32 CurrentRank)
    {
        if (BaseCapacity <= 0) return 0;
        if (CurrentRank <= 0) return BaseCapacity;
        return FMath::Max(BaseCapacity + 1, FMath::CeilToInt(static_cast<double>(BaseCapacity) * (1.0 + TurretMagExpandBonus(CurrentRank))));
    }
    constexpr int32 TurretBonusPierce(int32 CurrentRank) { return CurrentRank < 0 ? 0 : (CurrentRank > 3 ? 3 : CurrentRank); }

    constexpr double FortificationBaseHighWallHp = 2600.0;
    constexpr double FortificationBaseHighGateHp = 2000.0;
    constexpr int32 FortificationBaseWallRepairCost = 100;
    constexpr int32 FortificationBaseGateRepairCost = 150;

    constexpr double FortificationWallMultiplier(int32 CurrentRank) { return 1.0 + 0.10 * CurrentRank; }
    constexpr double FortificationGateMultiplier(int32 CurrentRank) { return 1.0 + 0.10 * CurrentRank; }
    constexpr double FortificationArmorReduction(int32 CurrentRank) { return 0.10 * CurrentRank; }
    constexpr double FortificationDamageTakenScale(int32 CurrentRank) { return 1.0 - 0.10 * CurrentRank; }
    constexpr double FortificationRepairDiscountRate(int32 CurrentRank) { return 0.15 * CurrentRank; }
    constexpr double FortificationRepairCostScale(int32 CurrentRank) { return 1.0 - 0.15 * CurrentRank; }
    inline int32 FortificationDiscountedRepairCost(int32 BaseCost, int32 CurrentRank)
    {
        if (BaseCost <= 0) return 0;
        return FMath::Max(1, FMath::RoundToInt(static_cast<double>(BaseCost) * FortificationRepairCostScale(CurrentRank)));
    }

    constexpr double Value(EFacility Facility, int32 Stat, int32 CurrentRank)
    {
        if (Facility == Searchlight)
        {
            switch (Stat)
            {
            case LightReach:    return 5000. + 100. * CurrentRank;
            case LightOutput:   return 1. + .05 * CurrentRank;
            case LightTraverse: return 90. + 6. * CurrentRank;
            case LightArmor:    return .1 * CurrentRank;
            case LightMark:     return LightMarkPercent(CurrentRank) / 100.;
            default: return 0.;
            }
        }
        if (Facility == Fortification)
        {
            switch (Stat)
            {
            case FortWallDurability: return FortificationBaseHighWallHp * FortificationWallMultiplier(CurrentRank);
            case FortGateDurability: return FortificationBaseHighGateHp * FortificationGateMultiplier(CurrentRank);
            case FortArmor:          return FortificationArmorReduction(CurrentRank);
            case FortRepairDiscount: return FortificationRepairDiscountRate(CurrentRank);
            default: return 0.;
            }
        }
        if (Facility == SmartTurret)
        {
            switch (Stat)
            {
            case TurretDamage:    return TurretDamageMultiplier(CurrentRank);
            case TurretFeed:      return TurretReloadScale(CurrentRank);
            case TurretOptics:    return TurretRangeCm(CurrentRank);
            case TurretWeakpoint: return TurretWeakpointChance(CurrentRank);
            case TurretMagExpand: return TurretMagExpandBonus(CurrentRank);
            case TurretPierce:    return static_cast<double>(TurretBonusPierce(CurrentRank));
            default: return 0.;
            }
        }
        if (Facility == HotOil)
        {
            switch (Stat)
            {
            case OilDamage:     return 10. * (1. + .10 * CurrentRank);
            case OilRadius:     return 275. + 15. * CurrentRank;
            case OilDuration:   return 10. + 2. * CurrentRank;
            case OilBurnStacks: return 1. + 1. * CurrentRank;
            case OilDrawCooldown: return OilDrawSeconds(CurrentRank);
            default: return 0.;
            }
        }
        if (Facility == LightningSpire)
        {
            switch (Stat)
            {
            case SpireDamage:    return 90. * (1. + .10 * CurrentRank);
            case SpireCooldown:  return 5.20 * (1. - .03 * CurrentRank);
            case SpireElectrify: return 1. + 1. * CurrentRank;
            case SpireReach:     return 5200. * (1. + .03 * CurrentRank);
            default: return 0.;
            }
        }
        const bool Stone = (Facility == Trebuchet);
        switch (Stat)
        {
        case Damage:  return (Stone ? 220. : 320.) * (1. + .10 * CurrentRank);
        case Reload:  return (Stone ? 12.00 : 2.60) * (1. - .03 * CurrentRank);
        case Special: return Stone ? 500. + 75. * CurrentRank : .15 * CurrentRank;
        case Reach:   return (Stone ? 8100. : 5600.) * (1. + .03 * CurrentRank);
        case 4:       return Stone && CurrentRank > 0 ? 1. : 0.;
        default: return 0.;
        }
    }

    constexpr double Value(bool Stone, EStat Stat, int32 CurrentRank)
    {
        return Value(Stone ? Trebuchet : Ballista, static_cast<int32>(Stat), CurrentRank);
    }

    inline double Installed(uint64 Ranks, EFacility Facility, int32 Stat)
    {
        return Value(Facility, Stat, Rank(Ranks, Index(Facility, Stat)));
    }

    inline double Installed(FRanks Ranks, EFacility Facility, int32 Stat)
    {
        return Value(Facility, Stat, Rank(Ranks, FacilityStatIndex(Facility, Stat)));
    }

    inline double Installed(uint64 Ranks, bool Stone, EStat Stat)
    {
        return Installed(Ranks, Stone ? Trebuchet : Ballista, static_cast<int32>(Stat));
    }
}
