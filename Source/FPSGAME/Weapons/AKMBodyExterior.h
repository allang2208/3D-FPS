#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;
class USkinnedAsset;

namespace AKMBlackFalcon
{
    inline constexpr const TCHAR* Id = TEXT("black_falcon_chassis");
    extern const TCHAR* const MeshPath;
    inline constexpr const TCHAR* FactoryMeshPath = TEXT("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative.SK_AKM_MannyNative");
    inline constexpr const TCHAR* RaisedMeshPath = TEXT("/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons.SK_AKM_BlackFalcon_FactoryIrons");
    inline constexpr const TCHAR* FrontSightSocket = TEXT("BF_VisualIronFront");
    inline constexpr const TCHAR* RearSightSocket = TEXT("BF_VisualIronRear");
    inline constexpr const TCHAR* StockPath = TEXT("/Game/Weapons/TacticalTelescopicStock20260914/AKM/SM_TacticalTelescopicStock.SM_TacticalTelescopicStock");
    inline constexpr const TCHAR* RearGripPath = TEXT("/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip.SM_AKM_StableAntiSlipRearGrip");

    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool SetFactorySightPose(USkeletalMeshComponent* Host, bool bRaised);
    bool RaisedIronPoints(const USkinnedAsset* Asset, FVector& Rear, FVector& Front);
    inline bool IsFactoryOption(const FString& Option)
    {
        return Option.IsEmpty() || Option == TEXT("false") || Option == TEXT("none");
    }
    // Black Falcon chassis unlocks dual tactical stations (forward lower + right side rail);
    // Factory AKM (CNC barrel clamp right rail) and Fire Lance V4 (forward lower rail) each have 1 tactical mount.
    inline bool TacticalUnlocked(const TMap<FString, FString>& Parts)
    {
        return Parts.FindRef(TEXT("body")) == Id;
    }
    inline bool SingleTactical(const FString& Definition, const TMap<FString, FString>& Parts)
    {
        return Definition == TEXT("ue_akm") && Parts.FindRef(TEXT("body")) != Id;
    }
    // R5 rail tooth faces in the WPN_root art frame (cm): lower rail faces -Z,
    // right rail (-X, selector side) faces -X. Devices and lowered grips seat here.
    inline constexpr double LowerRailFaceZ = .76;
    inline constexpr double RightRailFaceX = .08 - 3.17;
    inline constexpr double RightRailCenterZ = 4.10;
    // Flat picatinny faces take the M4 DualFit clamps (flat bearing pads).
    inline constexpr const TCHAR* TacticalMeshFamily = TEXT("M4");
    // Rail-mounted foregrips (AKM wooden-handguard adapter stripped and seated onto LowerRailFaceZ)
    // and dedicated left-arm UWeaponGripProfile layers (approved factory AKM animations untouched).
    inline FString GripMeshPath(const TCHAR* Key)
    {
        return FString::Printf(TEXT("/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_%s"), Key);
    }
    inline FString GripProfilePath(FName Family)
    {
        FString Suffix = Family.ToString();
        Suffix.RemoveFromStart(TEXT("bf_"));
        return FString::Printf(TEXT("/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_%s"), *Suffix);
    }
    inline bool IsRailGripKey(const TCHAR* Key)
    {
        return FCString::Strcmp(Key, TEXT("vertical")) == 0
            || FCString::Strcmp(Key, TEXT("tactical_vertical")) == 0
            || FCString::Strcmp(Key, TEXT("canted")) == 0
            || FCString::Strcmp(Key, TEXT("prism")) == 0;
    }
}

namespace AKMBodyExterior
{
    void Apply(USkeletalMeshComponent* Host, const FString& Body);
    bool RaisedIronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front);
}
