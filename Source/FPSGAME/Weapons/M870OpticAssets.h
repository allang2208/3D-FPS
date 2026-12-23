#pragma once
#include "CoreMinimal.h"
#include "ThermalScopeAssets.h"
#include "EOTech552Assets.h"
#include "LPVO1to6XAssets.h"

class USkeletalMeshComponent;
namespace M870OpticAssets
{
inline bool Supports(const FString& Variant)
{
    return Variant==TEXT("holographic") || Variant==TEXT("eoth_holographic") ||
        Variant==TEXT("panoramic_red_dot") || Variant==TEXT("prism_scope_2x") ||
        Variant==TEXT("lpvo_1_6x") || Variant==TEXT("thermal_scope");
}
inline FString MeshPath(const FString& Variant)
{
    if(Variant==TEXT("thermal_scope"))return ThermalScopeAssets::MeshPath(TEXT("ue_m870"));
    if(Variant==TEXT("thermal_selector"))return ThermalScopeAssets::SelectorPath(TEXT("ue_m870"));
    if(Variant==TEXT("eoth_holographic"))return EOTech552Assets::MeshPath(TEXT("ue_m870"));
    if(Variant==TEXT("lpvo_1_6x"))return LPVO1to6XAssets::MeshPath(TEXT("ue_m870"));
    if(Variant==TEXT("lpvo_ring"))return LPVO1to6XAssets::RingPath();
    return TEXT("/Game/Weapons/M870/Optics20261016/Meshes/SM_M870_")+Variant;
}
inline FString SeatPath(const FString& Variant)
{ return TEXT("/Game/Weapons/M870/Optics20261016/Meshes/SM_M870_OpticSeat_")+Variant; }
FTransform RailMount(const USkeletalMeshComponent* Host);
FTransform OpticMount(const USkeletalMeshComponent* Host,const FString& Variant);
}
