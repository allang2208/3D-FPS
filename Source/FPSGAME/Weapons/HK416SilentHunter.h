#pragma once

#include "CoreMinimal.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace HK416SilentHunter
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_hk416");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("hk416_silent_hunter_system");
    inline constexpr const TCHAR* FactoryMeshPath = TEXT("/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny.SK_HK416_SilentHunter_Manny");
    inline constexpr const TCHAR* LegendaryStockMeshPath = TEXT("/Game/Weapons/HK416/SilentHunter_20261214/SM_HK416_SH_LegendaryTacticalStock.SM_HK416_SH_LegendaryTacticalStock");
    inline constexpr const TCHAR* CloakMaterialPath = TEXT("/Game/Weapons/HK416/SilentHunter_20261214/Materials/M_HK416_SilentHunter_Cloak.M_HK416_SilentHunter_Cloak");
    inline constexpr const TCHAR* CloakEnterSoundPath = TEXT("/Game/Monsters/MantisM27/AudioV1/S_M27_CloakEnter.S_M27_CloakEnter");
    inline constexpr const TCHAR* CloakExitSoundPath = TEXT("/Game/Monsters/MantisM27/AudioV1/S_M27_CloakExit.S_M27_CloakExit");
    inline constexpr const TCHAR* ShadowBreakSoundPath = TEXT("/Game/Monsters/MantisM27/AudioV1/S_M27_ShadowBreak.S_M27_ShadowBreak");

    // Silent Hunter active G-key skill tuning ("猎手" / "现身")
    inline constexpr int32 MaxHunterCharges = 3;
    inline constexpr float HunterStealthDuration = 10.0f;
    inline constexpr float HunterMoveSpeedMultiplier = 1.20f;
    inline constexpr float EmergenceDuration = 5.0f;
    inline constexpr float EmergenceAttackMultiplier = 1.50f;
    inline constexpr float EmergenceCritDamageBonus = 0.25f;
    inline constexpr float HunterCooldownDuration = 5.0f;

    // Weapon orange pulse glow intensity per Hunter readiness state
    inline constexpr float GlowStateReady = 1.65f;      // Charges > 0 & CD ready: heightened orange pulse
    inline constexpr float GlowStateNeutral = 1.00f;    // Gunsmith / preview baseline
    inline constexpr float GlowStateCooldown = 0.24f;   // 0 charges or 5s CD active: visibly dimmed amber
    inline constexpr float GlowStateStealth = 0.00f;    // "猎手" cloak active: suppressed during stealth

    inline constexpr const TCHAR* SkillHunter = TEXT("silentHunter");
    inline constexpr const TCHAR* StatusHunterStealth = TEXT("silentHunterStealth");
    inline constexpr const TCHAR* StatusHunterEmergence = TEXT("silentHunterEmergence");

    inline bool BlocksSlot(const FString& SlotKey)
    {
        return SlotKey == TEXT("muzzle") || SlotKey == TEXT("tactical") || SlotKey == TEXT("tactical_secondary");
    }

    // Integrated tapered stealth suppressor tip sits at orthogonal rifle Y=+520.00 mm vs factory
    // WPN_SOCKET_Muzzle at Y=+374.74 mm (+14.526 cm forward along the bore axis).
    inline constexpr float MuzzleForwardOffsetCM = 14.526f;

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool Matches(const USkeletalMeshComponent* Host);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    const TCHAR* ResolveBodyMeshPath(const FString& Body);

    /** Swap HK416 between Factory and Silent Hunter skeletal mesh while preserving ONLY 1P arm
     *  overrides and per-LOD hidden attachment sections by MaterialSlotName (zero weapon MID leakage). */
    void Apply(USkeletalMeshComponent* Host, const FString& Body);
}
