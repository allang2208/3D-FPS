#pragma once

#include "ASH12Eclipse.h"
#include "HK416SilentHunter.h"
#include "M4EnergyAccelerator.h"

namespace IntegratedMuzzleRules
{
// The body owns the muzzle slot. Other slot restrictions stay with each body.
inline const TCHAR* LockReason(const FString& Definition,const TMap<FString,FString>& Parts)
{
    if(ASH12Eclipse::IsRose(Definition,Parts))return TEXT("蔷薇线采用一体式枪口，无法安装枪口改造件");
    if(M4EnergyAccelerator::IsInstalledParts(Definition,Parts))return TEXT("能量加速系统无法装备枪口改造件");
    if(HK416SilentHunter::IsInstalledParts(Definition,Parts))return TEXT("寂静猎手消音一体化系统无法装备枪口或护木侧挂件");
    return nullptr;
}

inline void RemoveBlockedMuzzle(const FString& Definition,TMap<FString,FString>& Parts)
{
    if(Parts.Contains(TEXT("muzzle")) && LockReason(Definition,Parts))Parts.Remove(TEXT("muzzle"));
}
}
