#pragma once

#include "CoreMinimal.h"

/**
 * Resolves Spellbook-style sepia pen-and-watercolor culinary etchings and antique parchment
 * authored in /Game/Building/CookingManual20261208/Textures/.
 */
namespace CookingManualArtwork
{
inline FSoftObjectPath Texture(const FString& AssetName)
{
    return FSoftObjectPath(FString::Printf(
        TEXT("/Game/Building/CookingManual20261208/Textures/%s.%s"),
        *AssetName, *AssetName));
}

inline FSoftObjectPath Paper()
{
    return Texture(TEXT("T_CookingManual_Paper"));
}

inline FSoftObjectPath Crest()
{
    return Texture(TEXT("T_CookIllust_crest"));
}

inline FSoftObjectPath ForItemOrKey(const FString& Key)
{
    if (Key.IsEmpty()) return {};
    static const TMap<FString, FString> Map = {
        {TEXT("dish_tomato_scrambled_eggs"), TEXT("T_CookIllust_dish_tomato_scrambled_eggs")},
        {TEXT("dish_tomato_stir_fry_pork"),  TEXT("T_CookIllust_dish_tomato_stir_fry_pork")},
        {TEXT("dish_hunter_pot_stew"),       TEXT("T_CookIllust_dish_hunter_pot_stew")},
        {TEXT("dish_vegetable_meat_soup"),   TEXT("T_CookIllust_dish_hunter_pot_stew")},
        {TEXT("dish_crystal_dumplings"),     TEXT("T_CookIllust_dish_crystal_dumplings")},
        {TEXT("flour"),                      TEXT("T_CookIllust_flour")},
        {TEXT("tomato"),                     TEXT("T_CookIllust_tomato")},
        {TEXT("egg"),                        TEXT("T_CookIllust_egg")},
        {TEXT("seasoning_oil"),              TEXT("T_CookIllust_seasoning_oil")},
        {TEXT("seasoning_salt"),             TEXT("T_CookIllust_seasoning_salt")},
        {TEXT("raw_meat_chunk"),             TEXT("T_CookIllust_raw_meat_chunk")},
        {TEXT("raw_large_steak"),            TEXT("T_CookIllust_raw_meat_chunk")},
        {TEXT("potato"),                     TEXT("T_CookIllust_potato")},
        {TEXT("carrot"),                     TEXT("T_CookIllust_carrot")},
        {TEXT("method_simmer_stew"),         TEXT("T_CookIllust_method_simmer_stew")},
        {TEXT("wok"),                        TEXT("T_CookIllust_wok")},
        {TEXT("cleaver"),                    TEXT("T_CookIllust_cleaver")},
        {TEXT("hearth"),                     TEXT("T_CookIllust_hearth")},
        {TEXT("platter"),                    TEXT("T_CookIllust_platter")},
        {TEXT("crest"),                      TEXT("T_CookIllust_crest")},
    };
    if (const FString* Asset = Map.Find(Key))
    {
        return Texture(*Asset);
    }
    return {};
}

inline void Gather(TArray<FSoftObjectPath>& Out)
{
    static const TCHAR* All[] = {
        TEXT("T_CookingManual_Paper"),
        TEXT("T_CookIllust_crest"),
        TEXT("T_CookIllust_dish_tomato_scrambled_eggs"),
        TEXT("T_CookIllust_dish_tomato_stir_fry_pork"),
        TEXT("T_CookIllust_dish_hunter_pot_stew"),
        TEXT("T_CookIllust_dish_crystal_dumplings"),
        TEXT("T_CookIllust_flour"),
        TEXT("T_CookIllust_tomato"),
        TEXT("T_CookIllust_egg"),
        TEXT("T_CookIllust_seasoning_oil"),
        TEXT("T_CookIllust_seasoning_salt"),
        TEXT("T_CookIllust_raw_meat_chunk"),
        TEXT("T_CookIllust_potato"),
        TEXT("T_CookIllust_carrot"),
        TEXT("T_CookIllust_method_simmer_stew"),
        TEXT("T_CookIllust_wok"),
        TEXT("T_CookIllust_cleaver"),
        TEXT("T_CookIllust_hearth"),
        TEXT("T_CookIllust_platter"),
    };
    for (const TCHAR* Name : All)
    {
        Out.AddUnique(Texture(Name));
    }
}
} // namespace CookingManualArtwork
