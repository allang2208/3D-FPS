#pragma once

#include "CoreMinimal.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace HK416HeavyHydraulic
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_hk416");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("hk416_heavy_hydraulic_system");
    inline constexpr const TCHAR* FactoryMeshPath = TEXT("/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny.SK_HK416_HeavyHydraulic_Manny");
    inline constexpr const TCHAR* BeamMeshPath = TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/SM_HK416_HH_MoltenWake.SM_HK416_HH_MoltenWake");
    inline constexpr const TCHAR* BeamMatPath = TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/Materials/M_HK416_HH_MoltenWake.M_HK416_HH_MoltenWake");
    // Reuses V3 direct concentric HK416 Legendary Tactical Stock for seamless transition
    inline constexpr const TCHAR* LegendaryStockMeshPath = TEXT("/Game/Weapons/HK416/SilentHunter_20261214/SM_HK416_SH_LegendaryTacticalStock.SM_HK416_SH_LegendaryTacticalStock");
    // V5 long-barrel geometry (+8.5 cm extended handguard/barrel; factory 2-chamber tank brake ends +10.73 cm past native muzzle)
    inline constexpr float BarrelExtensionCM = 8.5f;
    inline constexpr float MuzzleForwardOffsetCM = 10.73f;

    // Existing AlwaysCook melee hit sound (played on enemy hits during Heavy Piercing Mode)
    inline constexpr const TCHAR* MeleeHitSoundPath = TEXT("/Game/Audio/PlayerHitFeedback20260914/S_Player_MonsterHit.S_Player_MonsterHit");
    inline constexpr const TCHAR* HeavyModeCueSoundPath = TEXT("/Game/Weapons/AzureRunesword20260913/Sword_Hit.Sword_Hit");

    // Core Passive: "液压稳压" (Hydraulic Stabilization)
    inline constexpr int32 ShotsPerStack = 5;
    inline constexpr int32 MaxStabilizeStacks = 6;
    inline constexpr float StabilizeDecaySeconds = 5.0f;           // Loses 1 stack per 5s after stopping fire (frozen during Heavy Pierce)
    inline constexpr float RecoilReductionPerStack = 0.05f;        // -5% recoil per stack (max -30%)
    inline constexpr float ArmorPenPerStack = 0.05f;               // +5% armor penetration per stack (max +30%)

    // Active G-Key Skill: "重穿模式" (Heavy Piercing Mode)
    inline constexpr float HeavyPierceDuration = 15.0f;            // 15s active duration
    inline constexpr float HeavyPierceCooldown = 15.0f;            // 15s cooldown after mode ends
    inline constexpr float HeavyPierceFireInterval = 0.20f;        // Hard-locked 300 RPM (60 / 300 = 0.20s)
    // Both channels start from the same ordinary, range-adjusted hit. Do not
    // scale toughness by the HP multiplier, crit, armor or remaining health.
    inline constexpr float HeavyPierceDamageMultiplier = 4.f;
    inline constexpr float HeavyPierceToughnessMultiplier = 3.f; // Previous 6 x 0.50 control budget.
    inline constexpr int32 HeavyPiercePenetrationTargets = 5;      // Pierces 5 targets
    inline constexpr bool HasFullPressure(int32 Stacks) { return Stacks >= MaxStabilizeStacks; }
    inline constexpr float HeavyPierceBrokenCritDamageBonus = 0.50f;// +50% crit damage vs toughness-broken targets
    inline constexpr float BeamHoldSeconds = .75f;
    inline constexpr const TCHAR* SteamSystemPath = TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/VFX/NS_HH_WhiteSteam.NS_HH_WhiteSteam");
    inline constexpr float BeamReleaseSeconds = .42f;
    inline constexpr float BeamTrailTotalDuration = BeamHoldSeconds + BeamReleaseSeconds;

    inline constexpr const TCHAR* SkillHeavyPierce = TEXT("hk416HeavyPierce");
    inline constexpr const TCHAR* StatusStabilize = TEXT("hk416HydraulicStabilize");
    inline constexpr const TCHAR* StatusHeavyPierce = TEXT("hk416HeavyPierce");

    /** Twin chrome hydraulic dampers occupy left/right handguard flanks; muzzle slot remains OPEN! */
    inline bool BlocksSlot(const FString& SlotKey)
    {
        return SlotKey == TEXT("tactical") || SlotKey == TEXT("tactical_secondary");
    }

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool Matches(const USkeletalMeshComponent* Host);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
}
