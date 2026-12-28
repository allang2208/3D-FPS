#pragma once
#include "CoreMinimal.h"

namespace SniperSuppressorAssets
{
inline constexpr const TCHAR* Part=TEXT("sniper_heavy_suppressor");
inline constexpr const TCHAR* Zhiming=TEXT("sniper_zhiming");
inline constexpr const TCHAR* ZhimingMesh=TEXT("/Game/Weapons/SniperZhiming_20261223/Meshes/SM_ZM762S");
inline constexpr const TCHAR* MeshPath=TEXT("/Game/Weapons/SniperHeavySuppressor_20261227/Meshes/SM_SniperHeavySuppressor");
inline constexpr float TipCM=31.7f;
inline constexpr float ZhimingTipCM=26.0f;
inline bool Supports(const FString& Definition)
{
    return Definition==TEXT("ue_svd")||Definition==TEXT("ue_svch");
}
inline bool SupportsZhiming(const FString& Definition)
{
    return Definition==TEXT("ue_m24")||Supports(Definition);
}
}
