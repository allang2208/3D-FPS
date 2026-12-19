#pragma once
#include "CoreMinimal.h"
#include "PistolFamilyR3.h"

namespace NightjarAssets
{
    inline constexpr auto Definition = TEXT("ue_m1911");
    inline constexpr auto MeshPath = TEXT("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny.SK_N9_Manny");
    inline constexpr auto WorldMagazine = TEXT("/Game/Weapons/NightjarN9/R5/Assembly/SM_N9_WorldMag");
    inline constexpr float SlideRelease = 130.f / 60.f;
    inline FString AnimationPath(FString Kind)
    {
        Kind.RemoveFromStart(TEXT("A_AKM_"));
        if (Kind == TEXT("equip")) Kind = TEXT("equip_charge");
        if (Kind == TEXT("equip_empty")) Kind = TEXT("equip_charge_empty");
        return FString::Printf(TEXT("/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_%s.A_N9_%s"), *Kind, *Kind);
    }
    inline FString SoundPath(FString Key)
    {
        Key.RemoveFromStart(TEXT("S_AKM_"));
        if (Key == TEXT("DryClick") || Key == TEXT("CriticalHit"))
            return FString::Printf(TEXT("/Game/Weapons/AKM/Audio/S_AKM_%s.S_AKM_%s"), *Key, *Key);
        return FString::Printf(TEXT("/Game/Weapons/NightjarN9/R5/Audio/S_N9_%s.S_N9_%s"), *Key, *Key);
    }
    inline FString DualRoot(int32 Side)
    {
        return PistolFamilyR3::DualRoot(Definition,Side);
    }
    inline FString DualStem(int32 Side) { return Side ? TEXT("Dual_N9_l") : TEXT("Dual_N9_r"); }
    inline FString DualAnimationPath(int32 Side,FString Kind)
    {
        return PistolFamilyR3::DualClip(Definition,Side,Kind);
    }
    // R5 SoundEvents, in seconds on the source clip. Contacts are cancelled by StopMechanicalAudio.
    inline TArray<float> CueTimes(const FString& Role)
    {
        if (Role == TEXT("Equip")) return {0.000000f, 0.433333f};
        if (Role == TEXT("EquipEmpty")) return {0.000000f};
        if (Role == TEXT("Inspect")) return {0.100000f, 0.233333f, 0.600000f, 2.000000f, 2.666667f, 3.333333f, 4.066667f, 4.166667f, 4.833333f, 4.966666f, 5.600000f, 6.000000f, 6.033334f, 6.866667f, 7.100000f, 7.266667f, 7.566667f, 7.766667f, 8.233333f, 8.500000f};
        if (Role == TEXT("InspectEmpty")) return {0.033333f, 0.533333f, 1.433333f, 2.333333f, 3.100000f, 3.800000f, 3.900000f, 5.033333f, 5.800000f, 6.133334f, 6.700000f, 7.800000f, 8.533334f, 9.166667f, 9.433333f, 10.166667f, 10.366667f, 10.533333f, 10.566667f};
        if (Role == TEXT("Reload")) return {0.066667f, 0.366667f, 0.400000f, 0.700000f, 0.966667f, 1.333333f, 1.433333f, 1.566667f, 1.800000f};
        if (Role == TEXT("Empty")) return {0.033333f, 0.400000f, 0.866667f, 1.233333f, 1.466667f, 1.500000f, 1.966667f, 2.066667f, 2.233333f};
        return {};
    }
}
