#pragma once

#include "CoreMinimal.h"

class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
struct FColdSteelItem;
struct FColdSteelSkillShot;

namespace M4FrostArcane
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_m4a1");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("m4a1_frost_arcane_system");
    inline constexpr const TCHAR* FactoryMeshPath = TEXT("/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416.SK_M4_FoldingSights_HK416");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416.SK_M4_FrostArcane_HK416");
    inline constexpr const TCHAR* VentMistMaterialPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_VentMist.M_M4Frost_VentMist");
    inline constexpr const TCHAR* MistCardMeshPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/SM_M4Frost_MistCard.SM_M4Frost_MistCard");
    inline constexpr const TCHAR* CryoMist6WayAPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/Textures/T_M4Frost_CryoMist_6WayA.T_M4Frost_CryoMist_6WayA");
    inline constexpr const TCHAR* CryoMist6WayBPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/Textures/T_M4Frost_CryoMist_6WayB.T_M4Frost_CryoMist_6WayB");
    inline constexpr const TCHAR* CryoSmokeMaterialPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_CryoSmokeV15.M_M4Frost_CryoSmokeV15");
    inline constexpr const TCHAR* CryoSmokeStreamNiagaraPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/NS_M4Frost_CryoSmokeStream.NS_M4Frost_CryoSmokeStream");
    inline constexpr const TCHAR* IceShardMeshPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/SM_M4Frost_IceShard.SM_M4Frost_IceShard");
    inline constexpr const TCHAR* IceShardMaterialPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_IceShard.M_M4Frost_IceShard");
    inline constexpr const TCHAR* IceShardTrailMeshPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/SM_M4Frost_IceShardTrail.SM_M4Frost_IceShardTrail");
    inline constexpr const TCHAR* IceShardTrailMaterialPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_IceShardTrail.M_M4Frost_IceShardTrail");
    inline constexpr const TCHAR* ImpactBurstMaterialPath = TEXT("/Game/Weapons/M4/FrostArcane_20261213/VFX/M_M4Frost_ImpactBurst.M_M4Frost_ImpactBurst");

    // Active legendary proc parameters (server-authoritative):
    // 10% chance per shot -> launches sculpted pale-blue fluorescent ice shard dealing 300% physical damage + 5 stacks of Chill.
    inline constexpr float IceShardProcChance = 0.10f;
    inline constexpr float IceShardPhysicalDamageMultiplier = 3.0f;
    inline constexpr int32 IceShardChillStacks = 5;
    inline constexpr float IceShardChillSeconds = 5.0f;
    inline constexpr float IceShardSpeedCM = 5600.f;
    inline constexpr float IceShardRangeCM = 12000.f;

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool Matches(const USkeletalMeshComponent* Host);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    const TCHAR* ResolveBodyMeshPath(const FString& Body);

    /** Swap M4A1 between Factory and Frost Arcane skeletal mesh while preserving 1P arm overrides
     *  and per-LOD hidden attachment sections by MaterialSlotName (zero weapon MID leakage). */
    void Apply(USkeletalMeshComponent* Host, const FString& Body);

    /** Authoritative 10% on-shot proc for Standalone / Listen Server Host (and delegated from Dedicated Server launch). */
    bool TryTriggerIceShardOnShot(AFPSGAMECharacter* Shooter, const FColdSteelItem* ShotItem,
        const FVector& MuzzleOrigin, const FVector& ShotDirection,
        const FColdSteelSkillShot& BaseShot, const UColdSteelStatusModel* ExplicitProfile = nullptr,
        bool bForceTrigger = false);

    /** Authoritative 10% on-shot proc invoked inside ServerRememberGenericLaunch for Dedicated/Listen remote clients. */
    bool TryTriggerIceShardFromServerLaunch(AFPSGAMECharacter* Shooter,
        UColdSteelStatusModel* ShadowProfile, const FColdSteelItem& ShotItem);
}
