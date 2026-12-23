#pragma once
#include "CoreMinimal.h"

/** Single source of truth for isolated Frontier Compound Bow Apex Bocek R6 assets (/Game/Weapons/FrontierBow_Apex_20261222/). */
namespace FrontierBowApexAssets
{
    inline constexpr const TCHAR* PackageRoot = TEXT("/Game/Weapons/FrontierBow_Apex_20261222");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny.SK_FrontierBow_Apex_Manny");
    inline constexpr const TCHAR* IronSightPath = TEXT("/Game/Weapons/FrontierBow_Apex_20261222/Sight/SM_Frontier_ApexIronSight.SM_Frontier_ApexIronSight");
    inline constexpr const TCHAR* DarkIronSightPath = TEXT("/Game/Weapons/BowFactorySights_20261223/Dark/SM_DarkBow_HunterIronSight.SM_DarkBow_HunterIronSight");
    inline constexpr const TCHAR* WoodSteelIronSightPath = TEXT("/Game/Weapons/BowFactorySights_20261223/WoodSteel/SM_WoodSteel_HighlandIronSight.SM_WoodSteel_HighlandIronSight");
    inline constexpr const TCHAR* AnimationPrefix = TEXT("/Game/Weapons/FrontierBow_Apex_20261222/Animations/A_FrontierApex_");

    inline const TCHAR* FactoryIronSightPathFor(const FString& Def)
    {
        if (Def == TEXT("bow_dark")) return DarkIronSightPath;
        if (Def == TEXT("bow_woodsteel")) return WoodSteelIronSightPath;
        return IronSightPath;
    }
    inline constexpr const TCHAR* AudioPrefix = TEXT("/Game/Weapons/FrontierBow_Apex_20261222/Audio/S_FrontierApex_");

    inline constexpr float EquipFirstSeconds = 1.5333f;
    inline constexpr float EquipSeconds = 1.0000f;
    inline constexpr float InspectSeconds = 11.0000f;
    inline constexpr float LetDownSeconds = 0.5000f;
    inline constexpr float EquipFirstArrowAppearSec = 0.6800f;
    inline constexpr float EquipFirstArrowSeatSec = 1.1200f;
    // V11d Grounded Elbow-Fulcrum Diagonal Quick-Melee Slash (38 keys @ 60 Hz, true 1.0x authored tempo)
    inline constexpr float QuickCombatLength = 0.6167f;
    inline constexpr float QuickCombatRelease = 0.0833f;
    inline constexpr float QuickCombatCock = 0.1333f;
    inline constexpr float QuickCombatContact = 0.2000f;
    inline constexpr float QuickCombatFollow = 0.3500f;
    inline constexpr float QuickCombatArrowReappearSec = 0.3400f;
    inline constexpr float QuickCombatAudioStartSec = 0.1050f;
    // S_FrontierApex_Draw active pull + cam lock-in ends ~0.76s (0.85-1.15s quiet tail); 0.86s keeps factory/swift pitch natural.
    inline constexpr float DrawAudioRefSeconds = 0.8600f;
    inline constexpr float DrawAudioMinPitch = 0.8200f;
    inline constexpr float DrawAudioMaxPitch = 1.4500f;
    /** Camera-space location of AimSightPointCM=(-1.325,-6.486,16.179)*0.96 in AdsHold[0] (Frontier default). */
    inline FVector AdsHoldSightBaseCM() { return FVector(58.504f, -6.132f, 2.415f); }

    /** Exact camera-space bow_grip transform at AdsHold[0] per bow for data-driven dynamic 1x/bare-bow ADS. */
    inline FTransform AdsHoldGripTransformFor(const FString& Def)
    {
        const FQuat Rot(0.0, -0.000048, -0.010069, 0.999949);
        if (Def == TEXT("bow_dark"))
            return FTransform(Rot, FVector(61.0313, 0.0445, -6.1169));
        if (Def == TEXT("bow_woodsteel"))
            return FTransform(Rot, FVector(56.7389, 0.0403, -13.1169));
        return FTransform(Rot, FVector(59.9022, 0.0673, -13.1170));
    }

    inline FVector AdsHoldAnchorBaseCM(const FString& Def, const FVector& LocalAnchorCM, float BowScale)
    {
        return AdsHoldGripTransformFor(Def).TransformPosition(LocalAnchorCM * BowScale);
    }

    inline bool SupportsDefinition(const FString& Def)
    {
        return Def == TEXT("bow_frontier_compound")
            || Def == TEXT("bow_dark")
            || Def == TEXT("bow_woodsteel");
    }

    inline const TCHAR* AnimationPrefixFor(const FString& Def)
    {
        if (Def == TEXT("bow_dark"))
            return TEXT("/Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_");
        if (Def == TEXT("bow_woodsteel"))
            return TEXT("/Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_");
        return AnimationPrefix;
    }

    inline FString AnimationPath(const TCHAR* Role)
    {
        return FString::Printf(TEXT("%s%s.A_FrontierApex_%s"), AnimationPrefix, Role, Role);
    }

    inline FString AnimationPathFor(const FString& Def, const TCHAR* Role)
    {
        if (Def == TEXT("bow_dark"))
            return FString::Printf(TEXT("/Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_%s.A_DarkApex_%s"), Role, Role);
        if (Def == TEXT("bow_woodsteel"))
            return FString::Printf(TEXT("/Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_%s.A_WoodSteelApex_%s"), Role, Role);
        return AnimationPath(Role);
    }

    inline FString SoundPath(const TCHAR* Key)
    {
        return FString::Printf(TEXT("%s%s.S_FrontierApex_%s"), AudioPrefix, Key, Key);
    }

    inline TArrayView<const TCHAR* const> AllClipRoles()
    {
        static const TCHAR* const Roles[] = {
            TEXT("Idle"), TEXT("LoadedIdle"), TEXT("Ready"), TEXT("Equip"), TEXT("EquipFirst"), TEXT("Draw"), TEXT("Hold"), TEXT("LetDown"), TEXT("Release"), TEXT("Nock"), TEXT("QuickNock"), TEXT("ChainNock"), TEXT("AdsIdle"), TEXT("AdsIdleEmpty"), TEXT("AdsDraw"), TEXT("AdsHold"), TEXT("AdsLetDown"), TEXT("AdsRelease"), TEXT("AdsNock"), TEXT("AdsQuickNock"), TEXT("AdsChainNock"), TEXT("Walk"), TEXT("LoadedWalk"), TEXT("Run"), TEXT("LoadedRun"), TEXT("QuickCombat"), TEXT("Inspect")
        };
        return Roles;
    }

    inline TArrayView<const TCHAR* const> AllSoundKeys()
    {
        static const TCHAR* const Keys[] = {
            TEXT("Draw"), TEXT("Release"), TEXT("Nock"), TEXT("TakeArrow"), TEXT("EquipFirst"), TEXT("Equip"), TEXT("Inspect"), TEXT("Melee")
        };
        return Keys;
    }
}
