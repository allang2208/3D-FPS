#pragma once

#include "ASH12Eclipse.h"
#include "HK416SilentHunter.h"
#include "M4EnergyAccelerator.h"
#include "TacticalDeviceVariants.h"

namespace IntegratedMuzzleRules
{
// The body owns the muzzle slot. Other slot restrictions stay with each body.
inline const TCHAR* LockReason(const FString& Definition,const TMap<FString,FString>& Parts)
{
    if(ASH12Eclipse::IsRose(Definition,Parts))return TEXT("蔷薇线采用一体式枪口，无法安装枪口改造件");
    if(M4EnergyAccelerator::IsInstalledParts(Definition,Parts))return TEXT("能量加速系统无法装备枪口改造件");
    if(HK416SilentHunter::IsInstalledParts(Definition,Parts))return TEXT("寂静猎手已集成消音器，无法另装枪口配件");
    return nullptr;
}

inline void RemoveBlockedMuzzle(const FString& Definition,TMap<FString,FString>& Parts)
{
    if(Parts.Contains(TEXT("muzzle")) && LockReason(Definition,Parts))Parts.Remove(TEXT("muzzle"));
}
}

// One policy for the equipment draft, catalog icons and installed parts.
namespace IntegratedSlotRules
{
inline const TCHAR* LockReason(const FString& Definition,const TMap<FString,FString>& Parts,const FString& Slot)
{
    if(Slot==TEXT("muzzle"))return IntegratedMuzzleRules::LockReason(Definition,Parts);
    return nullptr;
}

inline void RemoveBlocked(const FString& Definition,TMap<FString,FString>& Parts)
{
    IntegratedMuzzleRules::RemoveBlockedMuzzle(Definition,Parts);
}
}
