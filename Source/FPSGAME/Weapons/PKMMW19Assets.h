// PKM MW19 R2 motion library with the two native R9 reloads and mastered R3 Foley.
#pragma once
#include "CoreMinimal.h"
#include "PKMLowpolyWeaponAssets.h"

namespace PKMMW19Assets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/PKM_MW19_R2");
    inline constexpr const TCHAR* ReloadRoot = TEXT("/Game/Weapons/PKM_MW19_R2/ReloadR3");
    inline constexpr const TCHAR* ReloadAnimationRoot = TEXT("/Game/Weapons/PKM_MW19_R2/ReloadR9");
    inline constexpr const TCHAR* InspectAnimationRoot = TEXT("/Game/Weapons/PKM_MW19_R2/InspectReturnR1");
    inline constexpr int32 FireVariantCount = 4;
    inline constexpr int32 SuppressedVariantCount = 4;

    inline bool SupportsDefinition(const FString& Definition)
    {
        return Definition == TEXT("ue_pkm_lowpoly");
    }

    inline FString AnimationPath(const TCHAR* ClipName)
    {
        const bool bReload = !FCString::Strcmp(ClipName, TEXT("reload")) || !FCString::Strcmp(ClipName, TEXT("reload_empty"));
        const TCHAR* Folder = bReload ? ReloadAnimationRoot : (!FCString::Strcmp(ClipName, TEXT("inspect")) ? InspectAnimationRoot : Root);
        return FString::Printf(TEXT("%s/Animations/A_PKM_MW19_%s.A_PKM_MW19_%s"), Folder, ClipName, ClipName);
    }

    inline FString GripRefPath(const TCHAR* GripFamily)
    {
        return FString::Printf(TEXT("%s/Grips/A_PKM_MW19_grip_%s.A_PKM_MW19_grip_%s"), Root, GripFamily, GripFamily);
    }

    inline FString SoundPath(const TCHAR* Key)
    {
        const bool bRack = !FCString::Strcmp(Key, TEXT("reload_fast_charge"))
            || !FCString::Strcmp(Key, TEXT("reload_fast_load_charge"))
            || !FCString::Strcmp(Key, TEXT("reload_empty_fast_charge"))
            || !FCString::Strcmp(Key, TEXT("reload_empty_fast_load_charge"));
        return FString::Printf(TEXT("%s/Audio/S_PKM_MW19_%s.S_PKM_MW19_%s"), bRack ? ReloadRoot : Root, Key, Key);
    }

    inline FString FireSoundPath(int32 Index)
    {
        return FString::Printf(TEXT("%s/Audio/S_PKM_MW19_Fire_%02d.S_PKM_MW19_Fire_%02d"), Root, Index, Index);
    }

    inline FString SuppressedSoundPath(int32 Index)
    {
        return FString::Printf(TEXT("%s/Audio/S_PKM_MW19_Suppressed_%02d.S_PKM_MW19_Suppressed_%02d"), Root, Index, Index);
    }

    inline constexpr float ReloadInsert = PKMReloadTiming::Insert;
    inline constexpr float ReloadCycleBegin = PKMReloadTiming::CycleBegin;
    inline constexpr float ReloadReady = PKMReloadTiming::Ready;
    inline constexpr float ReloadEmptyInsert = ReloadInsert;
    inline constexpr float ReloadEmptyCycleBegin = ReloadCycleBegin;
    inline constexpr float ReloadEmptyReady = ReloadReady;

    struct FCueEntry { float Seconds; const TCHAR* Key; float Gain; };

    inline TArray<FCueEntry> CueEntries(const FString& Role)
    {
        if (Role == TEXT("draw_first")) return {{0.000000f, TEXT("raise_first_lift"), 0.940f}, {0.733333f, TEXT("raise_first_handle"), 0.960f}, {1.100000f, TEXT("raise_first_charge"), 1.050f}, {1.100000f, TEXT("raise_first_rattle"), 0.850f}, {1.866667f, TEXT("raise_first_end"), 0.940f}};
        if (Role == TEXT("draw")) return {{0.000000f, TEXT("raise"), 0.940f}};
        if (Role == TEXT("holster")) return {{0.000000f, TEXT("drop"), 0.940f}};
        if (Role == TEXT("ads_in")) return {{0.000000f, TEXT("ads_up"), 0.900f}};
        if (Role == TEXT("ads_out")) return {{0.000000f, TEXT("ads_down"), 0.900f}};
        if (Role == TEXT("inspect")) return {{0.000000f, TEXT("inspect_01"), 0.940f}, {1.833333f, TEXT("inspect_02"), 0.940f}, {3.766667f, TEXT("inspect_03"), 0.940f}};
        if (Role == TEXT("bipod_in")) return {{0.040000f, TEXT("ads_down"), 0.720f}};
        if (Role == TEXT("bipod_out")) return {{0.040000f, TEXT("ads_up"), 0.720f}};
        if (Role == TEXT("melee_miss_01")) return {{0.000000f, TEXT("MW_Melee_Miss_Heavy"), 0.960f}};
        if (Role == TEXT("melee_hit_01")) return {{0.000000f, TEXT("MW_Melee_Flesh_Heavy"), 1.000f}};
        return {};
    }

    // Start each recording ahead of its contact by its own transient lead-in.
    template <typename TAddFn>
    inline void AppendReloadCues(bool bEmpty, TAddFn&& Add)
    {
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_raise") : TEXT("reload_fast_raise")), .035f, .920f);
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_charge") : TEXT("reload_fast_charge")), PKMReloadTiming::FirstPull - .076f, 1.050f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("CoverOpen")), PKMReloadTiming::CoverOpen - .018f, 1.f);
        if (!bEmpty)
            Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BeltLift")), PKMReloadTiming::BeltLift - .068f, 1.f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BoxOut")), PKMReloadTiming::BoxOut - .066f, 1.f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BoxInsert")), PKMReloadTiming::Insert - .045f, 1.f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BeltSeat")), PKMReloadTiming::BeltSeat - .028f, 1.f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("CoverClose")), PKMReloadTiming::CoverClose - .062f, 1.f);
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_load_charge") : TEXT("reload_fast_load_charge")),
            PKMReloadTiming::LastPull - .125f, 1.050f);
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_end") : TEXT("reload_fast_end")), 8.445f, .940f);
    }

    inline TArray<const TCHAR*> AllPreloadSoundKeys()
    {
        return {
            TEXT("MW_Melee_Flesh_Heavy"), TEXT("MW_Melee_Miss_Heavy"), TEXT("ads_down"), TEXT("ads_up"),
            TEXT("drop"), TEXT("inspect_01"), TEXT("inspect_02"), TEXT("inspect_03"),
            TEXT("raise"), TEXT("raise_first_charge"), TEXT("raise_first_end"), TEXT("raise_first_handle"),
            TEXT("raise_first_lift"), TEXT("raise_first_rattle"), TEXT("reload_empty_fast_charge"), TEXT("reload_empty_fast_end"),
            TEXT("reload_empty_fast_load_charge"), TEXT("reload_empty_fast_raise"), TEXT("reload_fast_charge"), TEXT("reload_fast_end"),
            TEXT("reload_fast_load_charge"), TEXT("reload_fast_raise"),
        };
    }

    inline TArray<const TCHAR*> AllClipNames()
    {
        return {
            TEXT("draw_first"), TEXT("idle"), TEXT("ads_in"), TEXT("aim_idle"), TEXT("fire_ads"),
            TEXT("ads_out"), TEXT("fire"), TEXT("reload"), TEXT("reload_empty"), TEXT("inspect"),
            TEXT("draw"), TEXT("holster"), TEXT("walk_loop"), TEXT("jog_loop"), TEXT("jog_out"), TEXT("sprint_in"), TEXT("sprint_loop"),
            TEXT("sprint_out"), TEXT("super_sprint_in"), TEXT("super_sprint_loop"), TEXT("super_sprint_out"), TEXT("bipod_in"), TEXT("bipod_out"), TEXT("melee_miss_01"),
            TEXT("melee_hit_01"),
        };
    }
}
