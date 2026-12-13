#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;
class UStaticMeshComponent;

namespace AKMRedRidge
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_akm");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("iron_sturgeon_red_ridge");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.SM_AKM_RedRidge_Exterior");
    inline constexpr const TCHAR* FoldedMeshPath = TEXT("/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_OpticClear.SM_AKM_RedRidge_OpticClear");
    inline constexpr const TCHAR* RailHolographicPath = TEXT("/Game/Weapons/Super90/Optics20261007/Meshes/SM_Super90_holographic");
    inline constexpr const TCHAR* RailPSO1Path = TEXT("/Game/Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1.SM_AKM_RedRidge_PSO1");
    inline constexpr const TCHAR* FactoryStockPath = TEXT("/Game/Weapons/AKMIronSturgeon/R15/SM_AKM_RedRidge_FactoryWoodStock.SM_AKM_RedRidge_FactoryWoodStock");

    // Dedicated plate-free AKM aftermarket stock variants for Fire Lance (Red Ridge R23):
    // strips only the standalone factory-receiver square adapter plate so stocks plug cleanly
    // into the inline carbon collar without affecting factory AKM or Black Falcon.
    inline const TCHAR* PlateFreeStockPath(const FString& Variant)
    {
        if (Variant == TEXT("skeleton"))
            return TEXT("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_SkeletonStock.SM_AKM_RR_SkeletonStock");
        if (Variant == TEXT("core_stock"))
            return TEXT("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_CoreStock.SM_AKM_RR_CoreStock");
        if (Variant == TEXT("qr_performance"))
            return TEXT("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_PerformanceStock.SM_AKM_RR_PerformanceStock");
        if (Variant == TEXT("tactical_telescopic"))
            return TEXT("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_TacticalTelescopicStock.SM_AKM_RR_TacticalTelescopicStock");
        if (Variant == TEXT("legendary_adjustable_tactical_stock"))
            return TEXT("/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_LegendaryTacticalStock.SM_AKM_RR_LegendaryTacticalStock");
        return nullptr;
    }

    void Apply(USkeletalMeshComponent* Host, const FString& Body);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    UStaticMeshComponent* RailExterior(const USkeletalMeshComponent* Host);
    // Returns the two visible artwork landmarks in WPN_root space when the irons are raised.
    bool RaisedIronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front);
    void SetIronSightPose(UStaticMeshComponent* Exterior, bool bFolded);
    FTransform OpticMount(const UStaticMeshComponent* Exterior, const FString& Variant);
    void FitForegrip(const USkeletalMeshComponent* Host, UStaticMeshComponent* Grip);
    bool VisualMuzzleSeat(const USkeletalMeshComponent* Host, FVector& OutWorldPosition);
}
