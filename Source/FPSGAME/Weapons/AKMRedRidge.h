#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;
class UStaticMeshComponent;

namespace AKMRedRidge
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_akm");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("iron_sturgeon_red_ridge");
    inline constexpr const TCHAR* TrimmedBaseMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/R25/SK_AKM_FireLance_Base.SK_AKM_FireLance_Base");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.SM_AKM_RedRidge_Exterior");
    inline constexpr const TCHAR* FoldedMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear.SM_AKM_RedRidge_OpticClear");
    inline constexpr const TCHAR* RotorMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/R25/SM_AKM_FireLance_Rotor.SM_AKM_FireLance_Rotor");
    inline constexpr const TCHAR* RotorSocketName = TEXT("RR_VisualCoreRotor");
    inline const FName RotorTag(TEXT("AKM.RedRidge.Rotor"));
    inline constexpr const TCHAR* RailHolographicPath = TEXT("/Game/Weapons/Super90/Optics20261007/Meshes/SM_Super90_holographic");
    inline constexpr const TCHAR* RailPSO1Path = TEXT("/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1.SM_AKM_RedRidge_PSO1");
    inline constexpr const TCHAR* FactoryStockPath = TEXT("/Game/Weapons/AKMIronSturgeon/R15/SM_AKM_RedRidge_FactoryWoodStock.SM_AKM_RedRidge_FactoryWoodStock");

    // R25 Vamplate Conical Thermal Lance terminates cleanly at the native AKM steel receiver
    // rear trunnion (zero elevated collar), so standard AKM aftermarket stocks and the native
    // factory wood stock mount directly without legacy R23 plate-free overrides.
    inline const TCHAR* PlateFreeStockPath(const FString& Variant)
    {
        (void)Variant;
        return nullptr;
    }

    void Apply(USkeletalMeshComponent* Host, const FString& Body);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsExteriorMeshPath(const FString& Path);
    UStaticMeshComponent* RailExterior(const USkeletalMeshComponent* Host);
    UStaticMeshComponent* FindRotor(const UStaticMeshComponent* Exterior);
    UStaticMeshComponent* EnsureRotorAttached(UStaticMeshComponent* Exterior, bool bFirstPerson = true);
    // Returns the two visible artwork landmarks in WPN_root space when the irons are raised.
    bool RaisedIronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front);
    void SetIronSightPose(UStaticMeshComponent* Exterior, bool bFolded);
    FTransform OpticMount(const UStaticMeshComponent* Exterior, const FString& Variant);
    void FitForegrip(const USkeletalMeshComponent* Host, UStaticMeshComponent* Grip);
    bool VisualMuzzleSeat(const USkeletalMeshComponent* Host, FVector& OutWorldPosition);
}
