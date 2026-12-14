#pragma once

#include "CoreMinimal.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMesh;
struct FColdSteelItem;

namespace M4EnergyAccelerator
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_m4a1");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("m4a1_energy_accelerator_system");
    inline constexpr const TCHAR* StockId = TEXT("m4a1_energy_accel_stock");
    // Retired standalone rear grip ID retained only for UGunsmithSystem::Normalize() save migration -> stable_antislip_reargrip.
    inline constexpr const TCHAR* LegacyRearGripId = TEXT("m4a1_energy_accel_reargrip");
    inline constexpr const TCHAR* MagazineId = TEXT("m4a1_energy_accel_magazine");
    inline constexpr const TCHAR* ExtMagazineId = TEXT("m4a1_energy_accel_ext_magazine");

    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416.SK_M4_EnergyAccelerator_HK416");
    inline constexpr const TCHAR* StockMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_Stock.SM_M4_EnergyAccel_Stock");
    inline constexpr const TCHAR* MagazineMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_Magazine.SM_M4_EnergyAccel_Magazine");
    inline constexpr const TCHAR* ExtMagazineMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_ExtMagazine.SM_M4_EnergyAccel_ExtMagazine");
    inline constexpr const TCHAR* GripExtPhantomMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4Energy_GripExt_Phantom.SM_M4Energy_GripExt_Phantom");
    inline constexpr const TCHAR* GripExt416MeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4Energy_GripExt_416.SM_M4Energy_GripExt_416");
    inline constexpr const TCHAR* GripExtFactoryMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4Energy_GripExt_Factory.SM_M4Energy_GripExt_Factory");
    inline constexpr const TCHAR* BalancedRearGripMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4Energy_BalancedRearGrip.SM_M4Energy_BalancedRearGrip");
    inline constexpr const TCHAR* DischargeBurstMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/VFX/SM_M4Energy_DischargeBurst.SM_M4Energy_DischargeBurst");
    inline constexpr const TCHAR* DischargeBurstMatPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Materials/M_M4Energy_DischargeBurst.M_M4Energy_DischargeBurst");
    inline constexpr const TCHAR* RailTrailMeshPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/VFX/SM_M4Energy_RailTrail.SM_M4Energy_RailTrail");
    inline constexpr const TCHAR* RailTrailMatPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Materials/M_M4Energy_RailTrail.M_M4Energy_RailTrail");

    // V11 Dedicated 48kHz/24-bit 3-stage Semi-Auto Charge SFX (Start / Mid / End -> 1.50s) & Replaced Discharge Fire SFX
    inline constexpr const TCHAR* ChargeStartSoundPath     = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_Charge_Start.SW_M4Energy_Charge_Start");
    inline constexpr const TCHAR* ChargeMidSoundPath       = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_Charge_Mid.SW_M4Energy_Charge_Mid");
    inline constexpr const TCHAR* ChargeEndSoundPath       = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_Charge_End.SW_M4Energy_Charge_End");
    inline constexpr const TCHAR* ChargeStart3DSoundPath   = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_Charge_Start_3D.SW_M4Energy_Charge_Start_3D");
    inline constexpr const TCHAR* ChargeMid3DSoundPath     = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_Charge_Mid_3D.SW_M4Energy_Charge_Mid_3D");
    inline constexpr const TCHAR* ChargeEnd3DSoundPath     = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_Charge_End_3D.SW_M4Energy_Charge_End_3D");
    inline constexpr const TCHAR* DischargeFireSoundPath   = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_DischargeFire.SW_M4Energy_DischargeFire");
    inline constexpr const TCHAR* DischargeFire3DSoundPath = TEXT("/Game/Weapons/M4/EnergyAccelerator_20261213/Audio/SW_M4Energy_DischargeFire_3D.SW_M4Energy_DischargeFire_3D");
    inline constexpr float ChargeMidTriggerSec = 0.325f;
    inline constexpr float ChargeEndTriggerSec = 1.180f;

    // Gameplay combat tuning (authoritative on Server & Standalone):
    // - V key toggles Full-Auto <-> Semi-Auto 1.5s Hold-to-Charge Full-Mag Discharge.
    // - Full-Auto hit grants +1 "聚能" stack (infinite duration, max 80 = 2x 40rd ext mags, +1.5%/stack semi-auto discharge damage).
    // - Semi-Auto requires holding LMB for 1.5s to fire and consumes all remaining magazine rounds:
    //   damage = sum(consumed rounds) * 40% * (1 + 1.5% * stacks), with +50% extra critical damage bonus.
    // - Cleared on enemy hit, weapon switch, or owner death; if the Semi-Auto shot misses all enemies, 50% of stacks are retained.
    inline constexpr int32 MaxChargeStacks = 80;
    inline constexpr float DischargeBaseRatio = 0.40f;
    inline constexpr float SemiAutoCritDamageBonus = 0.50f;
    inline constexpr float ChargeDamageBonusPerStack = 0.015f;
    inline constexpr float SemiAutoMissRetentionRatio = 0.50f;
    inline constexpr float SemiAutoMissResolveSeconds = 0.45f;
    inline constexpr float SemiAutoChargeDuration = 1.50f;
    inline constexpr float SemiAutoServerChargeTolerance = 1.32f;
    inline constexpr float DischargeBurstDuration = 0.24f;
    inline constexpr float DischargeRecoilDuration = 0.50f;
    inline constexpr float RailTrailHoldSeconds = 2.00f;
    inline constexpr float RailTrailFadeSeconds = 0.50f;
    inline constexpr float RailTrailTotalDuration = 2.50f;
    inline constexpr const TCHAR* ChargeStatusType = TEXT("m4EnergyCharge");

    inline FString FormatChargeBonusPercent(int32 Stacks)
    {
        const int32 Clamped = FMath::Clamp(Stacks, 0, MaxChargeStacks);
        const float Pct = static_cast<float>(Clamped) * (ChargeDamageBonusPerStack * 100.f);
        const int32 Rounded = FMath::RoundToInt(Pct);
        if (FMath::IsNearlyEqual(Pct, static_cast<float>(Rounded), 0.01f))
            return FString::Printf(TEXT("%d"), Rounded);
        return FString::Printf(TEXT("%.1f"), Pct);
    }

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    bool IsEnergyMagazineId(const FString& MagId);
    bool IsEnergyMagazineMesh(const UStaticMesh* Mesh);
    const TCHAR* ResolveMagazineMeshPath(const FString& MagId);
    bool IsAutomaticMode(const FColdSteelItem& Item);
    float DischargeDamageScale(int32 ConsumedRounds, int32 ChargeStacks);
    FString FireModeHint(bool bAutomatic);
    enum class EForegripSeat : uint8
    {
        Angled,
        Vertical,
        Canted,
        Prism,
    };

    void FitForegrip(const USkeletalMeshComponent* Host, class UStaticMeshComponent* Grip, EForegripSeat Seat);
    const TCHAR* ResolveRearGripExtensionPath(const FString& Variant);
    void ConfigureRearGripExtension(class AActor* Owner, USkeletalMeshComponent* Host, class UStaticMeshComponent* RearGrip, const FString& Variant, bool bWeaponReady);
}
