#pragma once

#include "CoreMinimal.h"

class AActor;
class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UGunsmithSystem;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace A762Amethyst
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_a762");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("a762_amethyst_energy_system");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny.SK_A762_Amethyst_Manny");
    inline constexpr const TCHAR* MuzzleFlashMeshPath = TEXT("/Game/Weapons/A762/V2_20261209/Amethyst/VFX/SM_A762Amethyst_MuzzleFlash.SM_A762Amethyst_MuzzleFlash");
    inline constexpr const TCHAR* MuzzleFlashMaterialPath = TEXT("/Game/Weapons/A762/V2_20261209/Amethyst/VFX/M_A762Amethyst_MuzzleFlash.M_A762Amethyst_MuzzleFlash");
    inline constexpr const TCHAR* VentMistMaterialPath = TEXT("/Game/Weapons/A762/V2_20261209/Amethyst/VFX/M_A762Amethyst_VentMist.M_A762Amethyst_VentMist");
    inline constexpr const TCHAR* ReloadChimeSoundPath = TEXT("/Game/Weapons/A762/V2_20261209/Amethyst/Audio/S_A762Amethyst_ReloadChime.S_A762Amethyst_ReloadChime");
    inline constexpr const TCHAR* StatusTileType = TEXT("amethystFocus");

    inline constexpr int32 MaxStacks = 20;
    inline constexpr float StackDurationSeconds = 600.f;
    inline constexpr float ZeroStackManaDrainPerSecond = 0.01f;    // -1% MaxMP/s at 0 stacks
    inline constexpr float PhysicalDamagePerStack = 0.02f;         // +2%/stack (max +40%)
    inline constexpr float FireRatePerStack = 0.005f;              // +0.5%/stack (max +10%)
    inline constexpr int32 CritMilestoneStacks = 5;
    inline constexpr float CritMilestonePercent = 10.f;            // +10% crit rate
    inline constexpr int32 HandlingMilestoneStacks = 10;
    inline constexpr float StabilityMilestoneBonus = 0.25f;        // +25% stability
    inline constexpr float RecoilMilestoneMultiplier = 0.90f;      // -10% recoil
    inline constexpr int32 ReloadMilestoneStacks = 15;
    inline constexpr float ReloadSpeedMilestoneMultiplier = 1.50f; // +50% reload speed
    inline constexpr int32 MoveMilestoneStacks = 20;
    inline constexpr float MoveSpeedMilestoneMultiplier = 1.05f;   // +5% move speed

    inline bool SingleTactical(const FString& Definition,const TMap<FString,FString>& Parts)
    {
        return Definition==Weapon && Parts.FindRef(Slot)==Id;
    }
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    const TCHAR* ResolveBodyMeshPath(const FString& Body);

    /** Server-authoritative kill handler: grants +1 stack (max 20) & refreshes 600s duration. */
    void HandleBulletKill(AFPSGAMECharacter* Shooter, UColdSteelStatusModel* Model, AActor* Victim);
}
