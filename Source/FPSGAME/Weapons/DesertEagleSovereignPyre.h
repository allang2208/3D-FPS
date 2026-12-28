#pragma once

#include "CoreMinimal.h"

class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace DesertEagleSovereignPyre
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_desert_eagle");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("de50_sovereign_pyre");

    inline constexpr const TCHAR* FactoryMeshPath =
        TEXT("/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny.SK_DE50_Manny");
    inline constexpr const TCHAR* MeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_DE50_SovereignPyre_Manny.SK_DE50_SovereignPyre_Manny");
    inline constexpr const TCHAR* DualRightMeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_r.SK_Dual_DE50_SovereignPyre_r");
    inline constexpr const TCHAR* DualLeftMeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_l.SK_Dual_DE50_SovereignPyre_l");

    inline constexpr const TCHAR* CoreSlotName = TEXT("M_DE50_Pyre_Core");
    inline constexpr const TCHAR* ParamPressure = TEXT("PyrePressure");
    inline constexpr const TCHAR* ParamArmed = TEXT("PyreArmed");
    inline constexpr const TCHAR* ParamAdsDim = TEXT("AdsDim");

    // ── Golden Bullet VFX & Audio Assets (all under DirectoriesToAlwaysCook) ──
    inline constexpr const TCHAR* CrosshairMeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Meshes/SM_DE50_GoldCrosshair.SM_DE50_GoldCrosshair");
    inline constexpr const TCHAR* PillarMeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Meshes/SM_DE50_GoldPillar.SM_DE50_GoldPillar");
    inline constexpr const TCHAR* ShockRingMeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Meshes/SM_DE50_GoldShockRing.SM_DE50_GoldShockRing");
    inline constexpr const TCHAR* CoreMeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Meshes/SM_DE50_GoldCore.SM_DE50_GoldCore");
    inline constexpr const TCHAR* SparkMeshPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Meshes/SM_DE50_GoldSpark.SM_DE50_GoldSpark");

    inline constexpr const TCHAR* CrosshairMatPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Materials/M_DE50_GoldCrosshair.M_DE50_GoldCrosshair");
    inline constexpr const TCHAR* PillarMatPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Materials/M_DE50_GoldPillar.M_DE50_GoldPillar");
    inline constexpr const TCHAR* ShockRingMatPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Materials/M_DE50_GoldShockRing.M_DE50_GoldShockRing");
    inline constexpr const TCHAR* CoreMatPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Materials/M_DE50_GoldCore.M_DE50_GoldCore");
    inline constexpr const TCHAR* SparkMatPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/VFX/Materials/M_DE50_GoldSpark.M_DE50_GoldSpark");

    inline constexpr const TCHAR* WakeMeshPath =
        TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/SM_HK416_HH_MoltenWake.SM_HK416_HH_MoltenWake");
    inline constexpr const TCHAR* WakeMatPath =
        TEXT("/Game/Weapons/HK416/HeavyHydraulic_20261214/Materials/M_HK416_HH_MoltenWake.M_HK416_HH_MoltenWake");

    inline constexpr const TCHAR* MotesNiagaraPath =
        TEXT("/Game/Skills/HolyLight/NS_HolyLightMotes.NS_HolyLightMotes");
    inline constexpr const TCHAR* BurstNiagaraPath =
        TEXT("/Game/Skills/SanctuaryDomain/NS_Sanctuary_PulseBurst.NS_Sanctuary_PulseBurst");

    inline constexpr const TCHAR* LaunchSound1PPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/SW_DE50_GoldenLaunch_1P.SW_DE50_GoldenLaunch_1P");
    inline constexpr const TCHAR* LaunchSound3PPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/SW_DE50_GoldenLaunch_3P.SW_DE50_GoldenLaunch_3P");
    inline const FSoftObjectPath& LaunchSound1PObjectPath()
    {
        static const FSoftObjectPath Path(LaunchSound1PPath);
        return Path;
    }

    inline constexpr const TCHAR* EmbedSound1PPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/SW_DE50_GoldenEmbed_1P.SW_DE50_GoldenEmbed_1P");
    inline constexpr const TCHAR* EmbedSound3PPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/SW_DE50_GoldenEmbed_3P.SW_DE50_GoldenEmbed_3P");
    inline constexpr const TCHAR* EmbedAttenPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/ATT_DE50_GoldenEmbed_3D.ATT_DE50_GoldenEmbed_3D");
    inline constexpr const TCHAR* EmbedSoundPath = EmbedSound1PPath;
    inline constexpr const TCHAR* TickSound3PPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/SW_DE50_GoldenTick_3P.SW_DE50_GoldenTick_3P");

    inline constexpr const TCHAR* DetonateSound2DPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/SW_DE50_GoldenDetonate_1P.SW_DE50_GoldenDetonate_1P");
    inline constexpr const TCHAR* DetonateSound3DPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/SW_DE50_GoldenDetonate_3P.SW_DE50_GoldenDetonate_3P");
    inline constexpr const TCHAR* DetonateAttenPath =
        TEXT("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio/ATT_DE50_GoldenDetonate_3D.ATT_DE50_GoldenDetonate_3D");
    inline constexpr const TCHAR* ImpactSoundPath =
        TEXT("/Game/Audio/PlayerHitFeedback20260914/S_Player_MonsterHit.S_Player_MonsterHit");
    inline constexpr const TCHAR* RefillMechSoundPath =
        TEXT("/Game/Weapons/DesertEagle/R12/Audio/S_DE50_ChargeRelease.S_DE50_ChargeRelease");

    // ── Gameplay Constants: 「金色子弹 Golden bullet」 ──
    // Passive 1: Bullet Damage +50% (authored as shot_damage_mult=1.5 in gunsmith.json)
    // Special: Last bullet in magazine embeds a Golden Bullet into the enemy for 6.0 s.
    //          Every other damage instance dealt to that enemy adds +10% damage multiplier.
    //          Settles & detonates for massive True Damage on expiry, target death, OR Desert Eagle reload completion.
    // Passive 2 (Weapon-Swap Combo): Upon Golden Bullet settlement/detonation, automatically refills that
    //          Desert Eagle directly to its max magazine capacity and skips/cancels reload animation,
    //          working seamlessly even while stowed in the inactive weapon set.
    inline constexpr float GoldenMarkDurationSeconds = 6.0f;
    inline constexpr float InterestBonusPerHit = 0.10f;        // +10% multiplier per damage event
    inline constexpr int32 MaxInterestHits = 500;              // Safety uint16 cap (+5000% max)
    inline constexpr float DetonationVFXDurationSec = 1.15f;
    inline constexpr float AutoRefillHudHintSeconds = 3.0f;
    inline constexpr int32 FloatingMoteCount = 36;
    inline constexpr int32 BurstSparkCount = 72;

    // HUD Status Tile IDs (registered in Content/ColdSteelData/status_effects.json)
    inline constexpr const TCHAR* StatusGoldenReady    = TEXT("de50SovereignGoldenReady");
    inline constexpr const TCHAR* StatusGoldenMark     = TEXT("de50SovereignGoldenMark");
    inline constexpr const TCHAR* StatusGoldenRefilled = TEXT("de50SovereignGoldenRefilled");

    inline const TCHAR* DualMeshPath(int32 Side)
    {
        return Side ? DualLeftMeshPath : DualRightMeshPath;
    }

    inline float InterestMultiplier(int32 InterestHits)
    {
        return 1.0f + float(FMath::Clamp(InterestHits, 0, MaxInterestHits)) * InterestBonusPerHit;
    }

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool Matches(const USkeletalMeshComponent* Host);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    const TCHAR* ResolveBodyMeshPath(const FString& Body);
    void Apply(USkeletalMeshComponent* Host, const FString& Body);
}
