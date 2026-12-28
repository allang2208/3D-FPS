#pragma once

#include "M1911SplitBoltIds.h"

class AActor;
class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UFPSBallisticsComponent;
class UFPSWeaponFXComponent;
class UGunsmithSystem;
class USkeletalMesh;
class USkeletalMeshComponent;
class USoundBase;
class UWorld;
struct FColdSteelItem;
struct FColdSteelShotEffects;
struct FColdSteelSkillShot;
struct FGunsmithStats;
struct FHitResult;

namespace M1911SplitBolt
{
    inline constexpr const TCHAR* FactoryMeshPath =
        TEXT("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny.SK_N9_Manny");
    inline constexpr const TCHAR* MeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Manny.SK_N9_SplitBolt_Manny");
    inline constexpr const TCHAR* LeftMeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Left.SK_N9_SplitBolt_Left");
    inline constexpr const TCHAR* DualRightMeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_r.SK_Dual_N9_SplitBolt_r");
    inline constexpr const TCHAR* DualLeftMeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_l.SK_Dual_N9_SplitBolt_l");
    inline constexpr const TCHAR* DualMW19RightMeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_MW19_r.SK_Dual_N9_SplitBolt_MW19_r");
    inline constexpr const TCHAR* DualMW19LeftMeshPath =
        TEXT("/Game/Weapons/M1911/SplitBolt_20261227/SK_Dual_N9_SplitBolt_MW19_l.SK_Dual_N9_SplitBolt_MW19_l");

    // Option-B recessed .578-28 muzzle counterbore outer shroud face sits +2.95 cm forward of factory WPN_SOCKET_Muzzle
    // (seats all 5 M1911 suppressors max.y=+1.24 cm & brakes max.y=+0.64 cm flush at +18.49 cm with 0.00 mm clipping!).
    inline constexpr float OptionBMuzzleOffsetCM = 2.95f;

    // Active legendary proc parameters (server-authoritative):
    // 50% chance after hitting a valid target -> bonus curved homing bullet targeting the weakpoint
    // of the nearest hostile monster to the player's aim ray, inheriting all per-shot attack effects.
    inline constexpr float HomingProcChance = 0.50f;
    inline constexpr float HomingFlightSpeedCM = 5800.f;
    inline constexpr float HomingMinRangeCM = 7500.f;

    inline constexpr const TCHAR* GripSlotName = TEXT("M_N9_Walnut");
    inline constexpr const TCHAR* WitnessGlassSlotName = TEXT("M_SB2_WitnessGlass");

    inline const TCHAR* DualMeshPath(int32 Side)
    {
        return Side ? DualLeftMeshPath : DualRightMeshPath;
    }

    inline const TCHAR* DualMW19MeshPath(int32 Side)
    {
        return Side ? DualMW19LeftMeshPath : DualMW19RightMeshPath;
    }

    bool MatchesMesh(const USkeletalMesh* Mesh);
    bool Matches(const USkeletalMeshComponent* Host);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool IsInstalledParts(const FString& Definition, const TMap<FString, FString>& Parts);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);
    const TCHAR* ResolveBodyMeshPath(const FString& Body);
    void Apply(USkeletalMeshComponent* Host, const FString& Body);
    void ShowFactoryGrip(USkeletalMeshComponent* Host, bool bVisible);

    /** Returns true if Target is a live hostile monster or shooting-range practice target. */
    bool IsHomingTargetAlive(AActor* Target, AActor* Shooter);

    /** Resolves exact world-space weakpoint location matching ColdSteelSkills::IsCriticalHit rules. */
    FVector ResolveWeakpointWorldLocation(AActor* Target, const FVector& FromLocation);

    /** Acquires the live hostile monster (or practice target) closest to the player's aim ray/point. */
    AActor* AcquireNearestWeakpointTarget(UWorld* World, AActor* Shooter,
        const FVector& Eye, const FVector& AimDir, float MaxRangeCM,
        const FHitResult* AimHit, FVector& OutWeakpoint, float MinCosAngle = 0.25f);

    /** Launches an authoritative curved homing round from MuzzleOrigin toward the nearest weakpoint to AimDirection. */
    bool TryTriggerHomingRoundOnShot(AFPSGAMECharacter* Shooter, UFPSBallisticsComponent* TargetBallistics,
        const FColdSteelItem* ShotItem, const FVector& MuzzleOrigin, const FVector& EyeOrigin,
        const FVector& AimDirection, float ShotDamage, float RangeCM, float EffectiveRangeCM,
        UFPSWeaponFXComponent* FX, USoundBase* HeadshotSound, bool bConverged,
        uint32 FireSequence, int32 FiredRounds, int32 BonusPiercing,
        const FColdSteelSkillShot& BaseShot, const FColdSteelShotEffects& BaseEffects,
        bool bForceTrigger = false, const FVector* FallbackAimPoint = nullptr);

    /** Authoritative 50% on-hit proc called from ColdSteelSkills::ApplyHit across all firing modes & net roles. */
    bool TryTriggerHomingRoundOnHit(AFPSGAMECharacter* Shooter, UColdSteelStatusModel* Model,
        const FHitResult& Hit, const FColdSteelSkillShot& TriggerShot);
}
