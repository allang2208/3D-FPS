#pragma once
#include "CoreMinimal.h"

// Source seconds on both native PKM takes, sampled at 60 Hz.
// The gameplay clock maps the existing duration and all speed modifiers to this domain.
namespace PKMReloadTiming
{
    inline constexpr float Duration = 582.f / 60.f;
    inline constexpr float BaseDuration = 9.40f;
    inline constexpr float FirstPull = 50.f / 60.f;
    inline constexpr float FirstReturn = 80.f / 60.f;
    inline constexpr float CoverOpen = 141.f / 60.f;
    inline constexpr float BeltLift = 204.f / 60.f;
    inline constexpr float BoxOut = 210.f / 60.f;
    inline constexpr float Drop = 219.f / 60.f;
    inline constexpr float OldHidden = 222.f / 60.f;
    inline constexpr float NewVisible = 270.f / 60.f;
    inline constexpr float Insert = 325.f / 60.f;
    inline constexpr float CycleBegin = 332.f / 60.f;
    inline constexpr float BeltSeat = 358.f / 60.f;
    inline constexpr float CoverClose = 414.f / 60.f;
    inline constexpr float LastPull = 450.f / 60.f;
    inline constexpr float Ready = 478.f / 60.f;
}
