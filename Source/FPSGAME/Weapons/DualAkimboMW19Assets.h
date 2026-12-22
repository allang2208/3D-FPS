#pragma once
#include "CoreMinimal.h"
#include "WeaponReloadStages.h"

// Unified MW2019 Akimbo animation, mesh, reload clock, and mechanical Foley descriptor
// for all 6 dual-wield pistols:
//   - 4 Semi-Autos (M1911, PitViper2011, DesertEagle, G18) -> /Game/Weapons/DualAkimboMW19_20261220
//   - 2 Revolvers  (DW715, RSh-12)                         -> /Game/Weapons/DualRevolversMW19_20261220
//     (reusing existing clean V9 bare-arm SK_Dual_DW715_{r,l} / SK_Dual_RSH12_{r,l} meshes
//      on SK_DW715_Manny_Skeleton so Hero_Grip/FactoryGrip/WetMaterials/modular_outfits stay 100% intact).
// Lone two-handed rigs and staff/blade mixed-carry remain on their existing dedicated rigs.
namespace DualAkimboMW19Assets
{
    inline constexpr const TCHAR* Root = TEXT("/Game/Weapons/DualAkimboMW19_20261220");
    inline constexpr const TCHAR* AudioRoot = TEXT("/Game/Weapons/DualAkimboMW19_20261220/Audio");
    inline constexpr const TCHAR* RevolverRoot = TEXT("/Game/Weapons/DualRevolversMW19_20261220");
    inline constexpr const TCHAR* RevolverAudioRoot = TEXT("/Game/Weapons/DualRevolversMW19_20261220/Audio");

    inline bool IsSemiAuto(FName Id)
    {
        return Id == TEXT("ue_m1911")
            || Id == TEXT("ue_pit_viper2011")
            || Id == TEXT("ue_desert_eagle")
            || Id == TEXT("ue_g18");
    }

    inline bool IsRevolver(FName Id)
    {
        return Id == TEXT("ue_dan_wesson715")
            || Id == TEXT("ue_rsh12");
    }

    inline bool Supports(FName Id)
    {
        return IsSemiAuto(Id) || IsRevolver(Id);
    }

    inline const TCHAR* FolderKey(FName Id)
    {
        if (Id == TEXT("ue_pit_viper2011")) return TEXT("PitViper2011");
        if (Id == TEXT("ue_desert_eagle"))  return TEXT("DesertEagle");
        if (Id == TEXT("ue_g18"))           return TEXT("G18");
        if (Id == TEXT("ue_dan_wesson715")) return TEXT("DW715");
        if (Id == TEXT("ue_rsh12"))         return TEXT("RSH12");
        return TEXT("M1911");
    }

    inline const TCHAR* Stem(FName Id)
    {
        if (Id == TEXT("ue_pit_viper2011")) return TEXT("Dual_PitViper2011");
        if (Id == TEXT("ue_desert_eagle"))  return TEXT("Dual_DE50");
        if (Id == TEXT("ue_g18"))           return TEXT("Dual_G18");
        if (Id == TEXT("ue_dan_wesson715")) return TEXT("Dual_DW715");
        if (Id == TEXT("ue_rsh12"))         return TEXT("Dual_RSH12");
        return TEXT("Dual_N9");
    }

    inline FString SideDir(FName Id, int32 Side)
    {
        const TCHAR* Base = IsRevolver(Id) ? RevolverRoot : Root;
        return FString::Printf(TEXT("%s/%s/%s"), Base, FolderKey(Id), Side ? TEXT("l") : TEXT("r"));
    }

    inline FString MeshPath(FName Id, int32 Side)
    {
        const TCHAR* H = Side ? TEXT("l") : TEXT("r");
        if (Id == TEXT("ue_dan_wesson715"))
            return FString::Printf(TEXT("/Game/Weapons/PistolDualWield20260914/DW715/%s/SK_Dual_DW715_%s.SK_Dual_DW715_%s"), H, H, H);
        if (Id == TEXT("ue_rsh12"))
            return FString::Printf(TEXT("/Game/Weapons/RSH12/Native71520261003/%s/SK_Dual_RSH12_%s.SK_Dual_RSH12_%s"), H, H, H);
        return FString::Printf(TEXT("%s/SK_%s_%s.SK_%s_%s"), *SideDir(Id, Side), Stem(Id), H, Stem(Id), H);
    }

    inline FString AnimationPath(FName Id, int32 Side, const FString& Role)
    {
        const TCHAR* H = Side ? TEXT("l") : TEXT("r");
        return FString::Printf(TEXT("%s/Animations/A_%s_%s_%s.A_%s_%s_%s"),
            *SideDir(Id, Side), Stem(Id), H, *Role, Stem(Id), H, *Role);
    }

    // Native 60 Hz MW19 Semi-Auto Akimbo reload clocks (exact frame-locked contacts, no legacy throw warp).
    inline constexpr float ReloadSourceLen = 166.f / 60.f;       // 2.7667 s
    inline constexpr float ReloadEmptySourceLen = 198.f / 60.f;  // 3.3000 s

    inline float ReloadSourceLength(bool bEmpty)
    {
        return bEmpty ? ReloadEmptySourceLen : ReloadSourceLen;
    }

    inline FWeaponReloadStages ReloadStages(int32 Side, bool bEmpty)
    {
        if (!bEmpty)
        {
            const float Seat = 112.f / 60.f;
            return { Seat, Seat, Seat };
        }
        const float Seat = (Side == 0 ? 112.f : 118.f) / 60.f;
        const float CycleBegin = (Side == 0 ? 138.f : 142.f) / 60.f;
        const float Ready = (Side == 0 ? 152.f : 156.f) / 60.f;
        return { Seat, CycleBegin, Ready };
    }

    // Physical magazine drop spawn frame: right before WPN_SOCKET_Magazine hides (f21 R / f31 L).
    inline float MagDropReleaseSource(int32 Side)
    {
        return (Side == 0 ? 20.f : 30.f) / 60.f;
    }

    // Native 60 Hz MW19 Dual Revolver reload clocks — single source of truth for BOTH Client & Dedicated Server!
    // Speedloader (speed_0): 219f @ 60 Hz = 218/60 = 3.6333 s.
    // Plan A Single-Round (single_{Start}_{Count}): 109f Opening + Count*36f Lowered Seat + 73f Recovery = (181 + Count*36)/60 s.
    inline constexpr float RevolverSpeedSourceLen = 218.f / 60.f;
    inline constexpr float RevolverSpeedSeatSource = 128.f / 60.f;

    inline float RevolverSingleSourceLen(int32 Count)
    {
        return (181.f + float(FMath::Max(1, Count)) * 36.f) / 60.f;
    }

    inline float RevolverReloadSourceLength(bool bSpeedloader, int32 Count)
    {
        return bSpeedloader ? RevolverSpeedSourceLen : RevolverSingleSourceLen(Count);
    }

    inline float RevolverEjectSource(int32 Side)
    {
        return (Side == 0 ? 64.f : 72.f) / 60.f;
    }

    inline float RevolverReleaseSource(int32 Side)
    {
        return (Side == 0 ? 66.f : 74.f) / 60.f;
    }

    inline float RevolverSingleSeatSource(int32 Side, int32 RoundIndex)
    {
        return (109.f + float(RoundIndex) * 36.f + (Side == 0 ? 18.f : 22.f)) / 60.f;
    }

    inline FWeaponReloadStages RevolverReloadStages(int32 Side, bool bSpeedloader, int32 Count)
    {
        if (bSpeedloader)
        {
            const float CycleBegin = 146.f / 60.f;
            const float Ready = (Side == 0 ? 182.f : 190.f) / 60.f;
            return { RevolverSpeedSeatSource, CycleBegin, Ready };
        }
        const int32 C = FMath::Max(1, Count);
        const float Insert = RevolverSingleSeatSource(Side, 0);
        const float CycleBegin = (109.f + float(C) * 36.f) / 60.f;
        const float Ready = (109.f + float(C) * 36.f + (Side == 0 ? 36.f : 44.f)) / 60.f;
        return { Insert, CycleBegin, Ready };
    }

    // Newly imported 48 kHz mono MW19 Semi-Auto Akimbo mechanical & cloth Foley keys.
    inline constexpr const TCHAR* AudioKeys[] = {
        TEXT("MW19_Raise"),
        TEXT("MW19_FirstRaiseLift"),
        TEXT("MW19_FirstRaiseSlidePull"),
        TEXT("MW19_FirstRaiseSlideRelease"),
        TEXT("MW19_FirstRaiseChamberEnd"),
        TEXT("MW19_ReloadLiftR"),
        TEXT("MW19_ReloadLiftL"),
        TEXT("MW19_MagOutR"),
        TEXT("MW19_MagOutL"),
        TEXT("MW19_MagInR"),
        TEXT("MW19_MagSeatR"),
        TEXT("MW19_MagInL"),
        TEXT("MW19_Chamber"),
        TEXT("MW19_ReloadEnd"),
        TEXT("MW19_ReloadEmptyEnd"),
        TEXT("MW19_Holster"),
        TEXT("MW19_Inspect01"),
        TEXT("MW19_Inspect02"),
        TEXT("MW19_Inspect03"),
        TEXT("MW19_Inspect04"),
    };

    inline FString AudioPath(const TCHAR* Key)
    {
        FString Suffix(Key);
        Suffix.RemoveFromStart(TEXT("MW19_"));
        return FString::Printf(TEXT("%s/S_MW19Akimbo_%s.S_MW19Akimbo_%s"), AudioRoot, *Suffix, *Suffix);
    }

    // Newly imported 48 kHz mono MW19 .357 Dual Revolver mechanical & cloth Foley keys.
    inline constexpr const TCHAR* RevolverAudioKeys[] = {
        TEXT("MW19Rev_Raise"),
        TEXT("MW19Rev_Holster"),
        TEXT("MW19Rev_FirstRaiseStart"),
        TEXT("MW19Rev_FirstRaiseOpen"),
        TEXT("MW19Rev_FirstRaiseClose"),
        TEXT("MW19Rev_FirstRaiseEnd"),
        TEXT("MW19Rev_ReloadStart"),
        TEXT("MW19Rev_ReloadOpenR"),
        TEXT("MW19Rev_ReloadOpenL"),
        TEXT("MW19Rev_ReloadShake"),
        TEXT("MW19Rev_EjectorR"),
        TEXT("MW19Rev_EjectorL"),
        TEXT("MW19Rev_ShellEject01"),
        TEXT("MW19Rev_ShellEject02"),
        TEXT("MW19Rev_Speedloader"),
        TEXT("MW19Rev_ReloadRaise"),
        TEXT("MW19Rev_CylinderClose"),
        TEXT("MW19Rev_ReloadEnd"),
        TEXT("MW19Rev_Inspect01"),
        TEXT("MW19Rev_Inspect02"),
        TEXT("MW19Rev_Inspect03"),
        TEXT("MW19Rev_Inspect04"),
    };

    inline FString RevolverAudioPath(const TCHAR* Key)
    {
        FString Suffix(Key);
        Suffix.RemoveFromStart(TEXT("MW19Rev_"));
        return FString::Printf(TEXT("%s/S_MW19Revolver_%s.S_MW19Revolver_%s"), RevolverAudioRoot, *Suffix, *Suffix);
    }

    struct FCueEvent
    {
        const TCHAR* Key;
        float Time;
        float Gain;
    };
    using FCueList = TArray<FCueEvent, TInlineAllocator<10>>;

    // Exact source-second cue choreography for MW19 Semi-Auto Akimbo Reload (per hand & per gun acoustic identity).
    inline FCueList ReloadCues(FName Id, int32 Side, bool bEmpty)
    {
        const bool bLeft = (Side == 1);
        const bool bSteel1911 = (Id == TEXT("ue_m1911") || Id == TEXT("ue_pit_viper2011"));
        const bool bDE = (Id == TEXT("ue_desert_eagle"));
        FCueList Out;
        if (!bEmpty)
        {
            Out.Add({ bLeft ? TEXT("MW19_ReloadLiftL") : TEXT("MW19_ReloadLiftR"), bLeft ? 0.133f : 0.000f, bSteel1911 ? 0.90f : 0.55f });
            if (bSteel1911)
            {
                Out.Add({ bLeft ? TEXT("MW19_MagOutL") : TEXT("MW19_MagOutR"), bLeft ? 0.333f : 0.200f, 0.95f });
                Out.Add({ TEXT("MW19_MagInR"), bLeft ? 1.733f : 1.633f, 0.90f });
                Out.Add({ bLeft ? TEXT("MW19_MagInL") : TEXT("MW19_MagSeatR"), 1.800f, 0.95f });
                Out.Add({ TEXT("MW19_ReloadEnd"), 2.067f, 0.80f });
            }
            else if (bDE)
            {
                Out.Add({ TEXT("MagOut"), bLeft ? 0.333f : 0.200f, 1.00f });
                Out.Add({ TEXT("MagInsert"), bLeft ? 1.733f : 1.633f, 0.95f });
                Out.Add({ TEXT("MagSeat"), 1.800f, 1.00f });
                Out.Add({ TEXT("MW19_ReloadEnd"), 2.067f, 0.55f });
            }
            else // ue_g18: reuse X13 polymer/drum bank loaded into MagOut/MagInsert/MagSeat
            {
                Out.Add({ TEXT("MagOut"), bLeft ? 0.333f : 0.200f, 0.95f });
                Out.Add({ TEXT("MagInsert"), bLeft ? 1.733f : 1.633f, 0.90f });
                Out.Add({ TEXT("MagSeat"), 1.800f, 0.95f });
                Out.Add({ TEXT("MW19_ReloadEnd"), 2.067f, 0.50f });
            }
        }
        else
        {
            Out.Add({ bLeft ? TEXT("MW19_ReloadLiftL") : TEXT("MW19_ReloadLiftR"), bLeft ? 0.167f : 0.000f, bSteel1911 ? 0.90f : 0.55f });
            if (bSteel1911)
            {
                Out.Add({ bLeft ? TEXT("MW19_MagOutL") : TEXT("MW19_MagOutR"), bLeft ? 0.400f : 0.233f, 0.95f });
                Out.Add({ bLeft ? TEXT("MW19_MagInL") : TEXT("MW19_MagInR"), bLeft ? 1.800f : 1.733f, 0.95f });
                Out.Add({ TEXT("MW19_ReloadEmptyEnd"), bLeft ? 2.033f : 2.000f, 0.80f });
                Out.Add({ TEXT("MW19_Chamber"), bLeft ? 2.533f : 2.433f, 1.00f });
            }
            else if (bDE)
            {
                Out.Add({ TEXT("MagOut"), bLeft ? 0.400f : 0.233f, 1.00f });
                Out.Add({ TEXT("MagInsert"), bLeft ? 1.800f : 1.733f, 0.95f });
                Out.Add({ TEXT("MagSeat"), bLeft ? 1.933f : 1.867f, 1.00f });
                Out.Add({ TEXT("MW19_ReloadEmptyEnd"), bLeft ? 2.033f : 2.000f, 0.50f });
                Out.Add({ TEXT("BoltRelease"), bLeft ? 2.533f : 2.433f, 1.05f });
            }
            else // ue_g18
            {
                Out.Add({ TEXT("MagOut"), bLeft ? 0.400f : 0.233f, 0.95f });
                Out.Add({ TEXT("MagInsert"), bLeft ? 1.800f : 1.733f, 0.90f });
                Out.Add({ TEXT("MagSeat"), bLeft ? 1.933f : 1.867f, 0.95f });
                Out.Add({ TEXT("MW19_ReloadEmptyEnd"), bLeft ? 2.033f : 2.000f, 0.50f });
                Out.Add({ TEXT("BoltRelease"), bLeft ? 2.533f : 2.433f, 1.00f });
            }
        }
        return Out;
    }

    // Exact source-second cue choreography for MW19 Dual Revolver Reload (Speedloader & Plan A Single-Round).
    // Note: Per-round Plan A tactile clicks (DW715Seat) fire inside AdvanceReload's per-round loop!
    inline FCueList RevolverReloadCues(int32 Side, bool bSpeedloader, int32 Count)
    {
        const bool bLeft = (Side == 1);
        FCueList Out;
        Out.Add({ TEXT("MW19Rev_ReloadStart"), bLeft ? 6.f / 60.f : 0.f, bLeft ? 0.72f : 0.88f });
        Out.Add({ bLeft ? TEXT("MW19Rev_ReloadOpenL") : TEXT("MW19Rev_ReloadOpenR"), (bLeft ? 29.f : 22.f) / 60.f, 0.96f });
        Out.Add({ TEXT("MW19Rev_ReloadShake"), (bLeft ? 52.f : 44.f) / 60.f, 0.85f });
        Out.Add({ bLeft ? TEXT("MW19Rev_EjectorL") : TEXT("MW19Rev_EjectorR"), (bLeft ? 72.f : 64.f) / 60.f, 0.95f });
        Out.Add({ bLeft ? TEXT("MW19Rev_ShellEject02") : TEXT("MW19Rev_ShellEject01"), (bLeft ? 76.f : 68.f) / 60.f, 0.92f });
        if (bSpeedloader)
        {
            Out.Add({ TEXT("MW19Rev_Speedloader"), 123.f / 60.f, 0.98f });
            Out.Add({ TEXT("MW19Rev_ReloadRaise"), (bLeft ? 155.f : 148.f) / 60.f, 0.86f });
            Out.Add({ TEXT("MW19Rev_CylinderClose"), (bLeft ? 189.f : 181.f) / 60.f, 1.02f });
            Out.Add({ TEXT("MW19Rev_ReloadEnd"), (bLeft ? 202.f : 196.f) / 60.f, 0.82f });
        }
        else
        {
            const float CloseStart = 109.f + float(FMath::Max(1, Count)) * 36.f;
            Out.Add({ TEXT("MW19Rev_ReloadRaise"), (CloseStart + (bLeft ? 9.f : 2.f)) / 60.f, 0.86f });
            Out.Add({ TEXT("MW19Rev_CylinderClose"), (CloseStart + (bLeft ? 43.f : 35.f)) / 60.f, 1.02f });
            Out.Add({ TEXT("MW19Rev_ReloadEnd"), (CloseStart + (bLeft ? 56.f : 50.f)) / 60.f, 0.82f });
        }
        return Out;
    }

    inline FCueList InspectCues()
    {
        return {
            { TEXT("MW19_Inspect01"), 0.000f, 0.85f },
            { TEXT("MW19_Inspect02"), 1.200f, 0.88f },
            { TEXT("MW19_Inspect03"), 2.033f, 0.88f },
            { TEXT("MW19_Inspect04"), 3.733f, 0.85f },
        };
    }

    inline FCueList RevolverInspectCues()
    {
        return {
            { TEXT("MW19Rev_Inspect01"), 0.000f, 0.86f },
            { TEXT("MW19Rev_Inspect02"), 1.450f, 0.90f },
            { TEXT("MW19Rev_Inspect03"), 2.900f, 0.90f },
            { TEXT("MW19Rev_Inspect04"), 4.400f, 0.86f },
        };
    }

    // Exact source-second cue choreography for MW19 Semi-Auto Akimbo First Equip (draw_first, 1.833 s dual-crossing slide rack).
    inline FCueList FirstEquipCues(FName Id, int32 Side, bool bEmpty)
    {
        const bool bLeft = (Side == 1);
        const bool bSteel1911 = (Id == TEXT("ue_m1911") || Id == TEXT("ue_pit_viper2011"));
        const bool bDE = (Id == TEXT("ue_desert_eagle"));
        FCueList Out;
        if (!bLeft)
            Out.Add({ TEXT("MW19_FirstRaiseLift"), 0.033f, 0.88f });
        if (!bEmpty)
        {
            const float PullAt = bLeft ? 0.717f : 0.700f;
            const float RelAt  = bLeft ? 0.833f : 0.817f;
            const float SideScale = bLeft ? 0.62f : 1.00f;
            if (bSteel1911)
            {
                Out.Add({ TEXT("MW19_FirstRaiseSlidePull"),    PullAt, 0.92f * SideScale });
                Out.Add({ TEXT("MW19_FirstRaiseSlideRelease"), RelAt,  0.95f * SideScale });
            }
            else if (bDE)
            {
                Out.Add({ TEXT("ChargePull"),                  PullAt, 0.82f * SideScale });
                Out.Add({ TEXT("MW19_FirstRaiseSlidePull"),    PullAt, 0.45f * SideScale });
                Out.Add({ TEXT("BoltRelease"),                 RelAt,  0.95f * SideScale });
                Out.Add({ TEXT("MW19_FirstRaiseSlideRelease"), RelAt,  0.48f * SideScale });
            }
            else // ue_g18
            {
                Out.Add({ TEXT("MW19_FirstRaiseSlidePull"),    PullAt, 0.75f * SideScale });
                Out.Add({ TEXT("ChargePull"),                  PullAt, 0.50f * SideScale });
                Out.Add({ TEXT("BoltRelease"),                 RelAt,  0.85f * SideScale });
                Out.Add({ TEXT("MW19_FirstRaiseSlideRelease"), RelAt,  0.55f * SideScale });
            }
        }
        if (!bLeft)
            Out.Add({ TEXT("MW19_FirstRaiseChamberEnd"), 1.133f, 0.82f });
        return Out;
    }

    // Exact source-second cue choreography for MW19 Dual Revolver First Equip (73f = 1.200s open-cylinder flick-close).
    inline FCueList RevolverFirstEquipCues(int32 Side, bool bOtherIsAlsoRevolver)
    {
        const bool bLeft = (Side == 1);
        const float SideScale = (bLeft && bOtherIsAlsoRevolver) ? 0.65f : 1.00f;
        FCueList Out;
        if (!bLeft || !bOtherIsAlsoRevolver)
            Out.Add({ TEXT("MW19Rev_FirstRaiseStart"), 0.000f, 0.88f });
        Out.Add({ TEXT("MW19Rev_FirstRaiseOpen"),  (bLeft && bOtherIsAlsoRevolver) ? 15.f / 60.f : 13.f / 60.f, 0.95f * SideScale });
        Out.Add({ TEXT("MW19Rev_FirstRaiseClose"), (bLeft && bOtherIsAlsoRevolver) ? 42.f / 60.f : 40.f / 60.f, 1.00f * SideScale });
        if (!bLeft || !bOtherIsAlsoRevolver)
            Out.Add({ TEXT("MW19Rev_FirstRaiseEnd"), 54.f / 60.f, 0.82f });
        return Out;
    }
}
