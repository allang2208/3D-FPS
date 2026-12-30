#include "ColdSteelShopCatalog.h"
#include "ColdSteelItemRules.h"
#include "../Items/ModificationPlans.h"
#include "../Items/EquipmentPlans.h"
#include "../Items/AlchemyPlans.h"

namespace ColdSteelShopCatalog
{
namespace
{
    // 铁匠·福克斯：12 张近战武器通用特殊改造设计图（均 >= 2 把近战武器可用，不含传说级）
    constexpr const TCHAR* kBlacksmithSpecialModPlans[] = {
        // 刃材（通用刀剑，9 把）
        TEXT("mod_plan_shared_blade_material_damascus_steel"),
        TEXT("mod_plan_shared_blade_material_meteoric_iron"),
        // 刀身（唐刀 / 斩马刀，2 把）
        TEXT("mod_plan_shared_blade_1_tengyun_dragon"),
        TEXT("mod_plan_shared_blade_1_yanling_edge"),
        // 刀剑符文（唐刀 / 玄螭镇岳，2 把）
        TEXT("mod_plan_shared_blade_2_auspicious_cloud_rune"),
        TEXT("mod_plan_shared_blade_2_mountain_rune"),
        // 单手刀斧柄尾（晶牙匕首 / 尼泊尔弯刀 / 碳钢战斧，3 把）
        TEXT("mod_plan_shared_pommel_knife_pommel_chenheng"),
        TEXT("mod_plan_shared_pommel_knife_pommel_yangu"),
        // 战锤锤头与锤座（符文战锤 / 锻钢战锤 / 雷神之锤，3 把）
        TEXT("mod_plan_shared_hammer_heads_pointed_hammer"),
        TEXT("mod_plan_shared_head_mount_ancient_breaking_seal_seat"),
        TEXT("mod_plan_shared_head_mount_conical_seat"),
        TEXT("mod_plan_shared_head_mount_storm_drive_seat"),
    };

    // 木匠·劳伦斯：2 张通用弓类特殊改造设计图（猎手长弓 / 高地长弓 / 边境复合弓，3 把）
    constexpr const TCHAR* kCarpenterSpecialModPlans[] = {
        TEXT("mod_plan_shared_string_highland_cadence"),
        TEXT("mod_plan_shared_string_highland_mountain_echo"),
    };

    // 村庄枪店（枪匠）：16 张枪械通用特殊改造设计图（2～18 把枪械可用，不含传说级）
    constexpr const TCHAR* kGunshopSpecialModPlans[] = {
        // 枪口（8 张）
        TEXT("mod_plan_shared_muzzle_multi_caliber_suppressor"),
        TEXT("mod_plan_shared_muzzle_titanium_brake"),
        TEXT("mod_plan_shared_muzzle_shotgun_choke"),
        TEXT("mod_plan_shared_muzzle_shotgun_birdcage_flash_hider"),
        TEXT("mod_plan_shared_muzzle_shotgun_duckbill"),
        TEXT("mod_plan_shared_muzzle_shotgun_suppressor"),
        TEXT("mod_plan_shared_muzzle_sniper_zhiming"),
        TEXT("mod_plan_shared_muzzle_sniper_heavy_suppressor"),
        // 瞄具（1 张）
        TEXT("mod_plan_shared_optic_kv_scope_4x"),
        // 下挂前握把（2 张）
        TEXT("mod_plan_shared_underbarrel_tactical_vertical_foregrip"),
        TEXT("mod_plan_shared_underbarrel_lmg_stability_foregrip"),
        // 枪托（2 张）
        TEXT("mod_plan_shared_stock_qr_performance"),
        TEXT("mod_plan_shared_stock_sniper_skeleton_stock"),
        // 弹匣（2 张）
        TEXT("mod_plan_shared_magazine_qbz191_obsidian_magazine"),
        TEXT("mod_plan_shared_magazine_polymer_extended_magazine"),
        // 战术挂件（1 张）
        TEXT("mod_plan_shared_tactical_secondary_shield"),
    };

    // 魔法用品商店：2 张魔导武器通用特殊改造设计图（魔晶双手剑 / 苍蓝星辉·双手符文剑，2 把；当前游戏仅 1 把法杖故无 >=2 把法杖通用改造）
    constexpr const TCHAR* kMagicShopSpecialModPlans[] = {
        TEXT("mod_plan_shared_pommel_pommel_mana_orb"),
        TEXT("mod_plan_shared_pommel_ballast_rune"),
    };

    bool IsEquipSlot(const FString& Slot)
    {
        return Slot == TEXT("weapon") || Slot == TEXT("offhand")
            || Slot == TEXT("helmet") || Slot == TEXT("armor")
            || Slot == TEXT("gloves") || Slot == TEXT("pants")
            || Slot == TEXT("boots") || Slot == TEXT("belt")
            || Slot == TEXT("backpack");
    }
}

const TCHAR* CategoryLabel(EColdSteelShopCategory Category)
{
    switch (Category)
    {
    case EColdSteelShopCategory::Equipment:  return TEXT("装备");
    case EColdSteelShopCategory::Blueprint:  return TEXT("设计图");
    case EColdSteelShopCategory::Material:   return TEXT("制造材料");
    case EColdSteelShopCategory::Consumable: return TEXT("消耗品");
    case EColdSteelShopCategory::Other:
    default:                                 return TEXT("其他");
    }
}

FString CategoryEmptyHint(EColdSteelShopCategory Category)
{
    return FString::Printf(TEXT("「%s」栏目暂无商品"), CategoryLabel(Category));
}

EColdSteelShopCategory CategoryOf(const FColdSteelItem& Item)
{
    const FString& Def = Item.Definition;
    const FString Category = ColdSteelInventory::Text(Item, TEXT("category"));

    // 1. 设计图（改造设计图 / 装备制作图 / 药品设计图）
    if (ModificationPlans::IsPlan(Def) || EquipmentPlans::IsPlan(Def) || AlchemyPlans::IsPlan(Def)
        || Category == TEXT("blueprint") || Category == TEXT("plan") || Category == TEXT("recipe"))
    {
        return EColdSteelShopCategory::Blueprint;
    }

    // 2. 装备（武器 / 生产工具 / 防具饰品 / 魔法书 / 马具）
    if (Category == TEXT("weapon") || Category == TEXT("weapon_melee")
        || Category == TEXT("weapon_bow") || Category == TEXT("weapon_shield")
        || Category == TEXT("equipment") || Category == TEXT("magic_book")
        || Category == TEXT("horse_equipment")
        || ColdSteelInventory::IsBow(Item) || ColdSteelInventory::IsStaff(Item)
        || ColdSteelInventory::IsShield(Item) || ColdSteelInventory::IsEquippedProductionTool(Item))
    {
        return EColdSteelShopCategory::Equipment;
    }
    const FString Slot = ColdSteelInventory::Text(Item, TEXT("slot"));
    const FString EquipSlot = ColdSteelInventory::Text(Item, TEXT("equipSlot"));
    if (IsEquipSlot(Slot) || IsEquipSlot(EquipSlot))
    {
        return EColdSteelShopCategory::Equipment;
    }

    // 3. 制造材料（原材料 / 炼药材 / 裁缝面料 / 厨房调料 / 强化材料）
    if (Category == TEXT("material") || Category == TEXT("enhancement"))
    {
        return EColdSteelShopCategory::Material;
    }

    // 4. 消耗品（药水 / 餐食 / 饮品）
    if (Category == TEXT("consumable"))
    {
        return EColdSteelShopCategory::Consumable;
    }

    // 5. 其他（典籍手记及未归入前四类的商品兜底）
    return EColdSteelShopCategory::Other;
}

TConstArrayView<const TCHAR* const> BlacksmithSpecialModPlans()
{
    return MakeArrayView(kBlacksmithSpecialModPlans);
}

TConstArrayView<const TCHAR* const> CarpenterSpecialModPlans()
{
    return MakeArrayView(kCarpenterSpecialModPlans);
}

TConstArrayView<const TCHAR* const> GunshopSpecialModPlans()
{
    return MakeArrayView(kGunshopSpecialModPlans);
}

TConstArrayView<const TCHAR* const> MagicShopSpecialModPlans()
{
    return MakeArrayView(kMagicShopSpecialModPlans);
}

bool IsArtisanSpecialModPlan(bool bCarpenter, const FString& Definition)
{
    if (!ModificationPlans::IsPlan(Definition))
    {
        return false;
    }
    const auto List = bCarpenter ? CarpenterSpecialModPlans() : BlacksmithSpecialModPlans();
    for (const TCHAR* Candidate : List)
    {
        if (Definition == Candidate)
        {
            return true;
        }
    }
    return false;
}
}
