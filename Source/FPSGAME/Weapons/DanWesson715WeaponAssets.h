#pragma once
#include "CoreMinimal.h"

namespace DanWesson715WeaponAssets
{
    inline constexpr const TCHAR* Definition = TEXT("ue_dan_wesson715");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny.SK_DW715_Manny");
    inline constexpr const TCHAR* WetMaterialsPath = TEXT("/Game/Weapons/DanWesson715/AccessoryPolymer20260914/DA_DW715_WetMaterials.DA_DW715_WetMaterials");
    inline constexpr float HammerSeconds = .080f;
    inline constexpr const TCHAR* BasiliskClips[] = {
        TEXT("draw_first"), TEXT("draw"), TEXT("holster"), TEXT("charge_hip"), TEXT("charge_ads"),
        TEXT("melee_miss_01"), TEXT("melee_hit_01"), TEXT("melee_miss_02"), TEXT("melee_hit_02"), TEXT("melee_miss_03"), TEXT("melee_hit_03")};
    inline constexpr const TCHAR* BasiliskSounds[] = {
        TEXT("FirstRaise"), TEXT("FirstClose"), TEXT("Draw"), TEXT("Holster"), TEXT("Hammer"), TEXT("SingleSeat")};
    inline constexpr const TCHAR* BasiliskFullRoot = TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/");
    inline constexpr const TCHAR* BasiliskFullClips[] = {
        TEXT("idle"), TEXT("aim_idle"), TEXT("ads_in"), TEXT("ads_out"), TEXT("fire"), TEXT("fire_ads"),
        TEXT("inspect"), TEXT("inspect_empty"), TEXT("walk_loop"), TEXT("jog_loop"), TEXT("jog_out"),
        TEXT("jump"), TEXT("freefall_loop"), TEXT("jump_land"),
        TEXT("sprint_in"), TEXT("sprint_loop"), TEXT("sprint_out"),
        TEXT("super_sprint_in"), TEXT("super_sprint_loop"), TEXT("super_sprint_out")};
    inline constexpr const TCHAR* BasiliskFullSounds[] = {
        TEXT("AdsUp"), TEXT("AdsDown"), TEXT("Inspect"), TEXT("InspectEmpty")};
    inline FString BasiliskAnimation(const TCHAR* Name)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskR2/Animations/A_DW715_%s.A_DW715_%s"),Name,Name);
    }
    inline FString BasiliskFullAnimation(const TCHAR* Name)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_%s.A_DW715_%s"),Name,Name);
    }
    inline FString BasiliskSound(const TCHAR* Name)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskR2/Audio/S_DW715_%s.S_DW715_%s"),Name,Name);
    }
    inline FString BasiliskFullSound(const TCHAR* Name)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_%s.S_DW715_%s"),Name,Name);
    }
    inline constexpr float ViewmodelBoundsScale = 5.f;
    inline FString AttachmentPath(const FString& Part)
    {
        if (Part == TEXT("dw715_handgun_scope_2x"))
            return TEXT("/Game/Weapons/DanWesson715/CompactScope20260927/Meshes/SM_dw715_handgun_scope_2x");
        const bool bOwnPolymer = Part == TEXT("laser") || Part == TEXT("flashlight") || Part == TEXT("holographic");
        const FString Root = bOwnPolymer
            ? TEXT("/Game/Weapons/DanWesson715/AccessoryPolymer20260914/Attachments/")
            : TEXT("/Game/Weapons/DanWesson715/Chrome20260914/Attachments/");
        if (Part == TEXT("laser") || Part == TEXT("flashlight"))
            return Root + Part + TEXT("/SM_TacticalDevice");
        return Root + TEXT("Meshes/SM_DW715_") + Part;
    }
    // The authored contact table uses 3.60 s; installed speedloaders always use
    // the 3.85 s empty-action clip, with contacts mapped by their duration ratio.
    inline constexpr float NormalReload = 3.6f;
    inline constexpr float EmptyReload = 3.85f;
    inline constexpr float Open = .48f;
    inline constexpr float Eject = 1.03f;
    inline constexpr float RoundsVisible = 1.44f;
    inline constexpr float Insert = 2.20f;
    inline constexpr float Seat = 2.42f;
    inline constexpr float Close = 3.05f;
    struct FSpeedloaderSoundCue
    {
        const TCHAR* Name;
        float Contact;
        float LeadSeconds;
        bool bEmptyOnly;
    };
    // Edited from the user's 715-reloading.mp3. Contact is animation source
    // time; LeadSeconds is unpitched audio pre-roll from the cut to its impact.
    // Source cuts and inferred phase identities: RecordedAudio20260914/manifest.json.
    inline constexpr FSpeedloaderSoundCue SpeedloaderSoundCues[] =
    {
        {TEXT("Open"), Open, .1075f, false},
        {TEXT("Eject"), Eject, .2575f, true},
        {TEXT("Retrieve"), RoundsVisible, .0675f, false},
        {TEXT("Insert"), Insert, .4225f, false},
        {TEXT("Release"), Seat, .0425f, false},
        {TEXT("Withdraw"), 2.68f, .2025f, false},
        {TEXT("Close"), Close, .0675f, false},
    };
    inline FString SpeedloaderSoundPath(const TCHAR* Cue)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/RecordedAudio20260914/S_DW715_Loader_%s.S_DW715_Loader_%s"), Cue, Cue);
    }
    inline constexpr const TCHAR* ReloadDeviceSlot = TEXT("reload_device");
    inline constexpr const TCHAR* Speedloader = TEXT("dw715_speedloader");
    inline constexpr float EmptyCaseClear = 1.28f;
    inline constexpr float SingleBegin = .60f;
    inline constexpr float SingleEmptyBegin = 1.50f;
    inline constexpr float SingleStep = 1.10f;
    inline constexpr float SingleVisible = .10f;
    inline constexpr float SingleSeat = .64f;
    inline constexpr float SingleCloseTail = .70f;
    // Single-round cylinder closure contact, measured from the end of the loading
    // loop. Also the reload's Ready stage in WeaponReloadStages.cpp. NOT verified
    // against the authored clip; kept at its original value.
    inline constexpr float SingleCloseContact = .37f;
    inline constexpr float SingleLoopBegin(bool bEmpty) { return bEmpty ? SingleEmptyBegin : SingleBegin; }
    inline constexpr float SingleDuration(int32 Count, bool bEmpty = false) { return SingleLoopBegin(bEmpty) + SingleStep * Count + SingleCloseTail; }
    inline constexpr float SingleSeatTime(int32 Index, bool bEmpty) { return SingleLoopBegin(bEmpty) + SingleStep * Index + SingleSeat; }
    inline FString SingleAnimationPath(int32 StartLive, int32 Count)
    {
        if (StartLive == 0)
            return FString::Printf(TEXT("/Game/Weapons/DanWesson715/PalmClearance20260915/Animations/A_DW715_single_0_%d.A_DW715_single_0_%d"), Count, Count);
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/LeftRecovery20260914/Animations/A_DW715_single_%d_%d.A_DW715_single_%d_%d"), StartLive, Count, StartLive, Count);
    }
    inline FString SpeedAnimationPath()
    {
        // Legacy PalmClearance speedloader (preserved for dual-wield / 3P / rollback).
        return TEXT("/Game/Weapons/DanWesson715/PalmClearance20260915/Animations/A_DW715_speed_0.A_DW715_speed_0");
    }
    // V5 COD-style single-wield speedloader reload (A_DW715_speed_cod, 180 Hz, 3.6667 s).
    // Shared by single-wield DW715 & RSh-12 (all 5 grip profiles via FRevolverBasiliskFit::ETake::SpeedCOD).
    inline constexpr float SpeedCODDuration = 11.f / 3.f;
    inline constexpr float SpeedCODOpen = .30f;
    inline constexpr float SpeedCODEject = .7667f;
    inline constexpr float SpeedCODCaseClear = .96f;
    inline constexpr float SpeedCODRoundsVisible = 1.36f;
    inline constexpr float SpeedCODInsert = 1.8333f;
    inline constexpr float SpeedCODSeat = 2.1667f;
    inline constexpr float SpeedCODWithdraw = 2.5667f;
    inline constexpr float SpeedCODCycleBegin = 2.55f;
    inline constexpr float SpeedCODCloseBegin = 2.66f;
    inline constexpr float SpeedCODClose = 2.8667f;
    struct FSpeedCODSoundCue
    {
        const TCHAR* Name;
        float Contact;
    };
    inline constexpr FSpeedCODSoundCue SpeedCODSoundCues[] =
    {
        {TEXT("Raise"), 0.f},
        {TEXT("Open"), SpeedCODOpen},
        {TEXT("Eject"), SpeedCODEject},
        {TEXT("LoadAlign"), SpeedCODInsert},
        {TEXT("LoadSeat"), SpeedCODSeat},
        {TEXT("Withdraw"), SpeedCODWithdraw},
        {TEXT("Close"), SpeedCODClose},
    };
    inline FString SpeedCODAnimationPath()
    {
        return TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_speed_cod.A_DW715_speed_cod");
    }
    inline FString SpeedCODSoundPath(const TCHAR* Cue)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SpeedCOD_%s.S_DW715_SpeedCOD_%s"), Cue, Cue);
    }
    // V2 COD-Hybrid fluid single-round reload (A_DW715_single_cod_{StartLive}_{Count}, 60 Hz, 21 combos).
    // Shared single-source-of-truth clock across client, dedicated server, 1P/3P, camera tug, audio, and shell drops!
    inline constexpr float SingleCODOpen(bool bEmpty) { return bEmpty ? .30f : .20f; }
    inline constexpr float SingleCODEject(bool bEmpty) { return bEmpty ? .77f : .62f; }
    inline constexpr float SingleCODCaseRelease(bool bEmpty) { return bEmpty ? .80f : .68f; }
    inline constexpr float SingleCODLoopBegin(bool bEmpty) { return bEmpty ? .94f : .78f; }
    inline constexpr float SingleCODRoundDuration(int32 Count, int32 Index)
    {
        constexpr float Table[6][6] = {
            {.72f, 0.f,  0.f,  0.f,  0.f,  0.f},
            {.74f, .69f, 0.f,  0.f,  0.f,  0.f},
            {.74f, .66f, .70f, 0.f,  0.f,  0.f},
            {.75f, .67f, .65f, .71f, 0.f,  0.f},
            {.76f, .67f, .64f, .67f, .71f, 0.f},
            {.76f, .67f, .64f, .66f, .69f, .72f},
        };
        const int32 C = Count < 1 ? 1 : (Count > 6 ? 6 : Count);
        const int32 I = Index < 0 ? 0 : (Index >= C ? C - 1 : Index);
        return Table[C - 1][I];
    }
    inline constexpr float SingleCODRoundStart(int32 Count, int32 Index, bool bEmpty)
    {
        float T = SingleCODLoopBegin(bEmpty);
        const int32 C = Count < 1 ? 1 : (Count > 6 ? 6 : Count);
        const int32 Limit = Index < 0 ? 0 : (Index > C ? C : Index);
        for (int32 K = 0; K < Limit; ++K) T += SingleCODRoundDuration(C, K);
        return T;
    }
    inline constexpr float SingleCODLoopEnd(int32 Count, bool bEmpty)
    {
        return SingleCODRoundStart(Count, Count < 1 ? 1 : (Count > 6 ? 6 : Count), bEmpty);
    }
    inline constexpr float SingleCODVisibleTime(int32 Count, int32 Index, bool bEmpty)
    {
        const float D = SingleCODRoundDuration(Count, Index);
        return SingleCODRoundStart(Count, Index, bEmpty) + .31f * D + .025f;
    }
    inline constexpr float SingleCODSeatTime(int32 Count, int32 Index, bool bEmpty)
    {
        const float D = SingleCODRoundDuration(Count, Index);
        return SingleCODRoundStart(Count, Index, bEmpty) + .85f * D;
    }
    inline constexpr float SingleCODRatchetTime(int32 Count, int32 Index, bool bEmpty)
    {
        const float D = SingleCODRoundDuration(Count, Index);
        return SingleCODRoundStart(Count, Index, bEmpty) + .91f * D + .02f;
    }
    inline constexpr float SingleCODCloseBegin(int32 Count, bool bEmpty) { return SingleCODLoopEnd(Count, bEmpty) + .04f; }
    inline constexpr float SingleCODCycleBegin(int32 Count, bool bEmpty) { return SingleCODLoopEnd(Count, bEmpty) - .02f; }
    inline constexpr float SingleCODCloseLock(int32 Count, bool bEmpty) { return SingleCODCloseBegin(Count, bEmpty) + .21f; }
    inline constexpr float SingleCODDuration(int32 Count, bool bEmpty) { return SingleCODCloseBegin(Count, bEmpty) + .84f; }
    inline constexpr const TCHAR* SingleCODSounds[] = {
        TEXT("RaisePartial"), TEXT("OpenPartial"), TEXT("EjectPartial"),
        TEXT("BulletIn_01"), TEXT("BulletIn_02"), TEXT("BulletIn_03"), TEXT("BulletIn_04"),
        TEXT("Ratchet_01"), TEXT("Ratchet_02"), TEXT("CloseEnd")};
    inline FString SingleCODAnimationPath(int32 StartLive, int32 Count)
    {
        const int32 S = FMath::Clamp(StartLive, 0, 5);
        const int32 C = FMath::Clamp(Count, 1, 6 - S);
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_single_cod_%d_%d.A_DW715_single_cod_%d_%d"), S, C, S, C);
    }
    inline FString SingleCODSoundPath(const TCHAR* Cue)
    {
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SingleCOD_%s.S_DW715_SingleCOD_%s"), Cue, Cue);
    }
    inline FString AnimationPath(const TCHAR* Clip)
    {
        if (FCString::Strcmp(Clip, TEXT("reload")) == 0) return SpeedAnimationPath();
        if (FCString::Strcmp(Clip, TEXT("reload_empty")) == 0) return SpeedAnimationPath();
        return FString::Printf(TEXT("/Game/Weapons/DanWesson715/Upgrade20260914/Animations/A_DW715_%s.A_DW715_%s"), Clip, Clip);
    }
    // 快速进战（握把砸击）作者源单发动作：WPN_root 驱动右手，0.60s，接触 0.30s。
    // 与 FPSQuickCombatComponent 的接触/冷却时钟同源；制作记录见 SourceAssets/DanWesson715QuickCombat20260918。
    inline constexpr const TCHAR* QuickCombatAnimationPath =
        TEXT("/Game/Weapons/DanWesson715/QuickCombat20260918/Animations/A_DW715_quickcombat.A_DW715_quickcombat");
    inline FString SoundPath(const FString& Cue)
    {
        if (Cue == TEXT("Fire"))
            return TEXT("/Game/Weapons/DanWesson715/RecordedAudio20260914/S_DW715_Fire_Recorded.S_DW715_Fire_Recorded");
        return TEXT("/Game/Weapons/DanWesson715/Integrated20260913/Audio/S_DW715_") + Cue;
    }
}
