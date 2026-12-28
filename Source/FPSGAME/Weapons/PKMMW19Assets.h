// Base library: PKM MW19 R2. Reload assets and cue positions: ReloadGame_R3_20261228.
#pragma once
#include "CoreMinimal.h"
#include "PKMLowpolyWeaponAssets.h"

namespace PKMMW19Assets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/PKM_MW19_R2");
    inline constexpr const TCHAR* ReloadRoot = TEXT("/Game/Weapons/PKM_MW19_R2/ReloadR3");
    inline constexpr int32 FireVariantCount = 4;
    inline constexpr int32 SuppressedVariantCount = 4;

    inline bool SupportsDefinition(const FString& Definition)
    {
        return Definition == TEXT("ue_pkm_lowpoly");
    }

    inline FString AnimationPath(const TCHAR* ClipName)
    {
        const bool bReload = !FCString::Strcmp(ClipName, TEXT("reload")) || !FCString::Strcmp(ClipName, TEXT("reload_empty"));
        return FString::Printf(TEXT("%s/Animations/A_PKM_MW19_%s.A_PKM_MW19_%s"), bReload ? ReloadRoot : Root, ClipName, ClipName);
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

    // R3 carries the recoil/weight transfer on VM_Root. LMGBoxReloadTiming
    // maps 9.40 s to the existing mechanical landmarks (source seconds @ 60 Hz):
    //   [0.000 .. 1.000s] MW19 start charging-handle pull+push (-13.5 cm stroke)
    //   [1.000 .. 1.300s] C2 quintic crossfade into existing A_PKM_reload / A_PKM_reload_empty
    //   [1.300 .. 6.750s tac / 5.850s emp] original contact-local cover/belt/box swap (shifted +1.000s)
    //   [6.750 .. 8.450s tac / 5.850 .. 7.550s emp] C2 crossfade + MW19 end charging-handle pull+push (-11.8 cm) -> idle[0]
    inline constexpr float ReloadPreShift = 1.000000f;
    inline constexpr float ReloadInsert = 5.350000f;
    inline constexpr float ReloadCycleBegin = 6.07815851f;
    inline constexpr float ReloadReady = 7.583333f;
    inline constexpr float ReloadEmptyInsert = 4.450000f;
    inline constexpr float ReloadEmptyCycleBegin = 5.17832923f;
    inline constexpr float ReloadEmptyReady = 6.683333f;
    inline constexpr float ReloadEndChargeCue = 7.00000000f;
    inline constexpr float ReloadEndSettleCue = 7.98331960f;
    inline constexpr float ReloadEmptyEndChargeCue = 6.10860267f;
    inline constexpr float ReloadEmptyEndSettleCue = 6.94999196f;

    // Shift an original legacy PKM reload timestamp into the hybrid reload source clock.
    inline float HybridReloadEventTime(float OriginalSeconds, bool Empty)
    {
        return ReloadPreShift + PKMLowpolyWeaponAssets::ReloadEventTime(OriginalSeconds, Empty);
    }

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

    // Source-clock cue starts from the approved Foley mix, including each
    // transient lead-in. Local, remote and turret playback share these offsets.
    template <typename TAddFn>
    inline void AppendHybridReloadCues(bool bEmpty, TAddFn&& Add)
    {
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_raise") : TEXT("reload_fast_raise")),
            bEmpty ? 0.06599846f : 0.03333539f, 0.920f);
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_charge") : TEXT("reload_fast_charge")),
            bEmpty ? 0.40534637f : 0.40467875f, 1.050f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("CoverOpen")), bEmpty ? 1.63630270f : 1.63303145f, 1.000f);
        if (!bEmpty)
            Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BeltLift")), 2.58295795f, 1.000f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BoxOut")), bEmpty ? 2.65385901f : 3.53001290f, 1.000f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BoxInsert")), bEmpty ? 4.40811827f : 5.30507982f, 1.000f);
        // Start a resumed cycle at the sound lead-in, so it cannot skip the belt contact.
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("BeltSeat")), bEmpty ? ReloadEmptyCycleBegin : ReloadCycleBegin, 1.000f);
        Add(PKMLowpolyWeaponAssets::ReloadSoundPath(TEXT("CoverClose")), bEmpty ? 5.77205980f : 6.67205980f, 1.000f);
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_load_charge") : TEXT("reload_fast_load_charge")),
            bEmpty ? ReloadEmptyEndChargeCue : ReloadEndChargeCue, 1.050f);
        Add(SoundPath(bEmpty ? TEXT("reload_empty_fast_end") : TEXT("reload_fast_end")),
            bEmpty ? ReloadEmptyEndSettleCue : ReloadEndSettleCue, 0.940f);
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
