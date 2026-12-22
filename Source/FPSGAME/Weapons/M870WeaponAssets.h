#pragma once
#include "CoreMinimal.h"
#include "M870MW19Assets.h"

namespace M870WeaponAssets
{
inline constexpr const TCHAR* Definition=TEXT("ue_m870");
inline constexpr const TCHAR* MeshPath=TEXT("/Game/Weapons/M870/Tactical20261015/SK_M870_V7.SK_M870_V7");
inline constexpr double MinimumAttackInterval=.30;
inline constexpr float FireDuration=M870MW19Assets::FireDuration;
inline constexpr float PumpPull=M870MW19Assets::PumpPull;
inline constexpr float PumpEject=M870MW19Assets::PumpEject;
inline constexpr float PumpPush=M870MW19Assets::PumpPush;
inline constexpr float PumpClosed=M870MW19Assets::PumpClosed;
inline constexpr float ReloadClosed=M870MW19Assets::ReloadClosed;
inline FString AnimationPath(const TCHAR* Role)
{
    return FString::Printf(TEXT("/Game/Weapons/M870/Tactical20261015/Animations/A_M870_%s.A_M870_%s"),Role,Role);
}
inline FString SoundPath(const TCHAR* Role)
{
    return FString::Printf(TEXT("/Game/Weapons/M870/Tactical20261015/Audio/S_M870_%s.S_M870_%s"),Role,Role);
}
}
