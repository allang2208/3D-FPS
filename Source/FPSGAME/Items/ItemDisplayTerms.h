#pragma once

#include "CoreMinimal.h"

// These rows are also read by Tools/DesignDatabase/build_game_database_xlsx.py.
// Keep the stable keys and the ascending order. Equipment enhancement and
// crafting quality have their own scales.
namespace ColdSteelItemTerms
{
    struct FRarity
    {
        const TCHAR* Key;
        const TCHAR* Label;
        const TCHAR* ColorName;
        const TCHAR* ColorHex;
    };

#define FPS_RARITY_ROW(Key, Label, Color, Hex) { TEXT(Key), TEXT(Label), TEXT(Color), TEXT(Hex) }
    inline constexpr FRarity Rarities[] = {
        FPS_RARITY_ROW("common", "普通", "灰", "B9C2D5"),
        FPS_RARITY_ROW("uncommon", "精良", "绿", "8BC8AC"),
        FPS_RARITY_ROW("rare", "稀有", "蓝", "85B4E8"),
        FPS_RARITY_ROW("epic", "史诗", "紫", "B695DE"),
        FPS_RARITY_ROW("mythic", "神话", "金", "E3B278"),
        FPS_RARITY_ROW("legendary", "传说", "红", "FF3030"),
    };
#undef FPS_RARITY_ROW

    inline constexpr int32 RarityCount = UE_ARRAY_COUNT(Rarities);

    inline const FRarity* FindRarity(const FString& Key)
    {
        for (const FRarity& Row : Rarities)
            if (Key.Equals(Row.Key, ESearchCase::CaseSensitive)) return &Row;
        return nullptr;
    }

    struct FEnchantTarget { const TCHAR* Key; const TCHAR* Label; };
#define FPS_ENCHANT_TARGET(Key, Label) { TEXT(Key), TEXT(Label) }
    inline constexpr FEnchantTarget EnchantTargets[] = {
        FPS_ENCHANT_TARGET("weapon", "任意武器"),
        FPS_ENCHANT_TARGET("weaponOrEquipment", "武器（含盾牌）或装备"),
        FPS_ENCHANT_TARGET("firearm", "枪械"),
        FPS_ENCHANT_TARGET("boots", "鞋子"),
        FPS_ENCHANT_TARGET("firearmOrBow", "枪械或弓"),
        FPS_ENCHANT_TARGET("staffOrSpellbook", "法杖或魔法书"),
        FPS_ENCHANT_TARGET("machineGun", "轻机枪"),
        FPS_ENCHANT_TARGET("sniper", "狙击步枪"),
        FPS_ENCHANT_TARGET("pistol", "手枪"),
        FPS_ENCHANT_TARGET("revolver", "左轮手枪"),
        FPS_ENCHANT_TARGET("sword", "剑类武器"),
        FPS_ENCHANT_TARGET("melee", "近战武器"),
        FPS_ENCHANT_TARGET("meleeOrBow", "近战武器或弓"),
        FPS_ENCHANT_TARGET("oneHandedBlade", "单手刀或剑"),
    };
#undef FPS_ENCHANT_TARGET

    inline const TCHAR* EnchantTargetLabel(const FString& Key)
    {
        for (const FEnchantTarget& Row : EnchantTargets)
            if (Key.Equals(Row.Key, ESearchCase::CaseSensitive)) return Row.Label;
        return nullptr;
    }
}
