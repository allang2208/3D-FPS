#pragma once
#include "CoreMinimal.h"
#include "ThermalScopeAssets.h"
#include "EOTech552Assets.h"
#include "LPVO1to6XAssets.h"

namespace M249OpticAssets
{
inline bool Supports(const FString& Key)
{
    return Key==TEXT("holographic")||Key==TEXT("eoth_holographic")||Key==TEXT("panoramic_red_dot")
        ||Key==TEXT("prism_scope_2x")||Key==TEXT("lpvo_1_6x")||Key==TEXT("kv_scope_4x")||Key==TEXT("thermal_scope");
}
inline FString MeshPath(const FString& Key)
{
    if(Key==TEXT("thermal_scope"))return ThermalScopeAssets::MeshPath(TEXT("ue_m249"));
    if(Key==TEXT("thermal_selector"))return ThermalScopeAssets::SelectorPath(TEXT("ue_m249"));
    if(Key==TEXT("eoth_holographic"))return EOTech552Assets::MeshPath(TEXT("ue_m249"));
    if(Key==TEXT("lpvo_1_6x"))return LPVO1to6XAssets::MeshPath(TEXT("ue_m249"));
    if(Key==TEXT("lpvo_ring"))return LPVO1to6XAssets::RingPath();
    return TEXT("/Game/Weapons/M249/CommonOptics20261108/SM_M249_")+Key;
}
inline FString MovingPart(const FString& Key)
{return Key==TEXT("lpvo_1_6x")?TEXT("lpvo_ring"):Key==TEXT("thermal_scope")?TEXT("thermal_selector"):FString();}
inline bool NeedsRail(const FString& Key)
{return Key==TEXT("kv_scope_4x");}
inline constexpr const TCHAR* Rail=TEXT("/Game/Weapons/M249/CommonOptics20261108/SM_M249_CommonRail");
}
