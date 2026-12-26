#pragma once

#include "CoreMinimal.h"
#include "GunsmithModificationTier.h"

/**
 * Workbench operating mode for the weapon refit panel.
 * - DebugQuick: J-key debug shortcut (all modifiable weapons, 0 soul cost, no unlock gate).
 * - Gunsmith / Bowyer / Blacksmith: Village artisan NPC refit benches (category-filtered,
 *   per-weapon instance unlock stored in Item.Data["gunsmith_unlocked"], pure-soul pricing).
 */
enum class EGunsmithWorkbenchMode : uint8
{
    DebugQuick = 0,
    Gunsmith,
    Bowyer,
    Blacksmith,
    Mage
};

struct FGunsmithWorkOrderLine
{
    FString SlotKey;
    FString SlotLabel;
    FString OptionId;
    FString OptionName;
    EGunsmithModificationTier Tier = EGunsmithModificationTier::Common;
    bool bIsUnlock = false;
    bool bIsFactory = false;
    int64 SoulCost = 0;
};

struct FGunsmithWorkOrder
{
    TArray<FGunsmithWorkOrderLine> Lines;
    int32 UnlockCount = 0;
    int32 SwitchCount = 0;
    int64 TotalSouls = 0;
    int64 BalanceSouls = 0;
    bool bAffordable = true;
};

namespace ColdSteelRefitPricing
{
    // Pure soul pricing (2026-12-25 user decision: Common 500/100, Special 1000/200, Legendary 2000/500).
    inline int64 UnlockSouls(EGunsmithModificationTier Tier)
    {
        switch (Tier)
        {
        case EGunsmithModificationTier::Legendary: return 2000;
        case EGunsmithModificationTier::Special:   return 1000;
        default:                                   return 500;
        }
    }

    inline int64 SwitchSouls(EGunsmithModificationTier Tier, bool bFactory)
    {
        if (bFactory) return 100;
        switch (Tier)
        {
        case EGunsmithModificationTier::Legendary: return 500;
        case EGunsmithModificationTier::Special:   return 200;
        default:                                   return 100;
        }
    }

    inline const TCHAR* ModeTitle(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("枪匠改造台");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("木工改造台");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("铁匠改造台");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("法杖改造台");
        default:                                 return TEXT("调试快速改造台");
        }
    }

    inline const TCHAR* ModeSubtitle(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("村庄枪店 · 枪械专属配件改装与精密调校");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("木工工坊 · 弓臂调校、弦线绷制与制弓精改");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("铁匠铺 · 近战兵刃锻造、盾牌改装与采集工具调校");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("魔法用品商店 · 杖头晶石、杖冠共鸣、符文杖身与导魔回路调校");
        default:                                 return TEXT("全品类自由切换 · 零灵魂消耗 · J 键调试快速通道");
        }
    }

    inline const TCHAR* ModeBadge(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("枪械专精");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("弓类专精");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("兵刃·盾牌·工具");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("法杖专精");
        default:                                 return TEXT("DEBUG · J 键免消耗");
        }
    }

    inline const TCHAR* ModeWeaponListTitle(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("待改枪械");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("待改弓械");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("待改兵刃 / 盾牌 / 工具");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("待改法杖");
        default:                                 return TEXT("可改武器");
        }
    }

    inline const TCHAR* ModeEmptyMessage(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("装备栏与随身背包中暂无可改造的枪械\n可先向枪匠购买枪械或从仓库取出后再来改造");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("装备栏与随身背包中暂无可改造的弓类武器\n可先向木匠购买长弓或从仓库取出后再来改造");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("装备栏与随身背包中暂无可改造的近战武器、盾牌或采集工具\n可先向铁匠购买兵刃／盾牌／工具或从仓库取出后再来改造");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("装备栏与随身背包中暂无可改造的法杖\n可先向精灵学徒购买学徒长杖或从仓库取出后再来改造");
        default:                                 return TEXT("装备栏与随身背包中暂无可改造的武器");
        }
    }

    inline const TCHAR* ModeConfirmVerb(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("确认改造");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("确认制弓");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("确认锻改");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("确认魔改");
        default:                                 return TEXT("应用并保存");
        }
    }

    inline const TCHAR* ModeWorkOrderTitle(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("枪匠工单");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("木工工单");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("铁匠工单");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("魔导工单");
        default:                                 return TEXT("调试变更");
        }
    }

    inline const TCHAR* ModeEmblemPath(EGunsmithWorkbenchMode Mode)
    {
        switch (Mode)
        {
        case EGunsmithWorkbenchMode::Gunsmith:   return TEXT("ColdSteelUI/ArtisanRefit/emblem-gunsmith.png");
        case EGunsmithWorkbenchMode::Bowyer:     return TEXT("ColdSteelUI/ArtisanRefit/emblem-bowyer.png");
        case EGunsmithWorkbenchMode::Blacksmith: return TEXT("ColdSteelUI/ArtisanRefit/emblem-blacksmith.png");
        case EGunsmithWorkbenchMode::Mage:       return TEXT("ColdSteelUI/ArtisanRefit/emblem-mage.png");
        default:                                 return TEXT("ColdSteelUI/ArtisanRefit/emblem-debug.png");
        }
    }
}
