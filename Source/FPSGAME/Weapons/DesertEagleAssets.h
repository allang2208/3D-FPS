#pragma once
#include "CoreMinimal.h"
#include "PistolFamilyR3.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "HolographicOpticAssets.h"
#include "PanoramicRedDotAssets.h"
#include "MuzzleBrakeAssets.h"
#include "SuppressorAssets.h"

namespace DesertEagleAssets
{
    inline constexpr auto Definition = TEXT("ue_desert_eagle");
    inline constexpr auto MeshPath = TEXT("/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny.SK_DE50_Manny");
    inline constexpr float SlideRelease = 219.f / 180.f;

    inline bool Matches(const USkeletalMeshComponent* Mesh)
    {
        const auto* Asset = Mesh ? Mesh->GetSkeletalMeshAsset() : nullptr;
        if (!Asset) return false;
        const FString Path = Asset->GetPathName();
        return Path.Contains(TEXT("/Weapons/DesertEagle/"))
            || Path.Contains(TEXT("/DualAkimboMW19_20261220/DesertEagle/"))
            || Path.Contains(TEXT("/PistolFamily/R3/DesertEagle/"));
    }

    inline FString AttachmentPath(const FString& Part)
    {
        if (Part == TEXT("holographic"))
            return HolographicOpticAssets::MeshPath(Definition);
        if (Part == TEXT("panoramic_red_dot"))
            return PanoramicRedDotAssets::MeshPathByKey(TEXT("DesertEagle"));
        if (MuzzleBrakeAssets::IsUpgradedKey(Part))
            return MuzzleBrakeAssets::MeshPathForFamily(TEXT("DesertEagle"), Part);
        if (SuppressorAssets::IsUpgradedKey(Part))
            return SuppressorAssets::MeshPathForFamily(TEXT("DesertEagle"), Part);
        return TEXT("/Game/Weapons/DesertEagle/Gunsmith20261227/Meshes/SM_DesertEagle_") + Part;
    }

    inline FString AnimationPath(FString Kind)
    {
        Kind.RemoveFromStart(TEXT("A_AKM_"));
        if (Kind == TEXT("inspect") || Kind == TEXT("inspect_empty"))
            return FString::Printf(TEXT("/Game/Weapons/DesertEagle/R13/Single/Animations/A_DE50_%s.A_DE50_%s"), *Kind, *Kind);
        // Sight alignment is driven by the front and rear sight bones in the camera pass.
        if (Kind == TEXT("aim")) Kind = TEXT("idle");
        if (Kind == TEXT("aim_empty")) Kind = TEXT("idle_empty");
        if (Kind.StartsWith(TEXT("aim_fire"))) Kind.RemoveFromStart(TEXT("aim_"));
        if (Kind == TEXT("equip")) Kind = TEXT("equip_charge");
        if (Kind == TEXT("equip_empty")) Kind = TEXT("equip_charge_empty");
        return FString::Printf(TEXT("/Game/Weapons/DesertEagle/R12/Single/Animations/A_DE50_%s.A_DE50_%s"), *Kind, *Kind);
    }

    inline FString SoundPath(FString Cue)
    {
        Cue.RemoveFromStart(TEXT("S_AKM_"));
        if (Cue == TEXT("DryClick") || Cue == TEXT("CriticalHit"))
            return FString::Printf(TEXT("/Game/Weapons/AKM/Audio/S_AKM_%s.S_AKM_%s"), *Cue, *Cue);
        return FString::Printf(TEXT("/Game/Weapons/DesertEagle/R12/Audio/S_DE50_%s.S_DE50_%s"), *Cue, *Cue);
    }

    inline FString DualRoot(int32 Side)
    {
        return PistolFamilyR3::DualRoot(Definition,Side);
    }
    inline FString DualStem(int32 Side) { return Side ? TEXT("Dual_DE50_l") : TEXT("Dual_DE50_r"); }
    inline FString DualAnimationPath(int32 Side, FString Kind)
    {
        Kind.ReplaceInline(TEXT("_fitted"), TEXT(""));
        Kind.ReplaceInline(TEXT("_long"), TEXT(""));
        const FString Name = TEXT("A_") + DualStem(Side) + TEXT("_") + Kind;
        return DualRoot(Side) + TEXT("/Animations/") + Name + TEXT(".") + Name;
    }
}
