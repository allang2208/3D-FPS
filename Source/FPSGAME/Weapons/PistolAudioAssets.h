#pragma once
#include "CoreMinimal.h"

namespace PistolAudioAssets
{
    // User-selected shared suppressor one-shot for Pit Viper 2011, Desert Eagle and RSH-12.
    inline constexpr const TCHAR* Suppressed = TEXT("/Game/Weapons/PistolSharedAudio20261002/S_Pistol_Suppressed");
    // Dedicated MW19 M1911 suppressed fire one-shot (48kHz/24-bit Stereo 1P + Mono 3D spatial 3P).
    inline constexpr const TCHAR* M1911Suppressed = TEXT("/Game/Weapons/M1911/Integrated20260913/Audio/SW_M1911_SupFire");
    inline constexpr const TCHAR* M1911SuppressedWorld = TEXT("/Game/Weapons/M1911/Integrated20260913/Audio/SW_M1911_SupFire_World");

    inline bool IsM1911(const FString& Definition) { return Definition == TEXT("ue_m1911"); }
    inline bool IsM1911(FName Definition) { return Definition == FName(TEXT("ue_m1911")); }
    inline const TCHAR* SuppressedFor(const FString& Definition) { return IsM1911(Definition) ? M1911Suppressed : Suppressed; }
    inline const TCHAR* SuppressedFor(FName Definition) { return IsM1911(Definition) ? M1911Suppressed : Suppressed; }
}
