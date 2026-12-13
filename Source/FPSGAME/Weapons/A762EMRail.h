#pragma once

#include "CoreMinimal.h"

class AActor;
class AFPSGAMECharacter;
class UColdSteelStatusModel;
class UGunsmithSystem;
class USceneComponent;
class USkeletalMeshComponent;
struct FColdSteelItem;

namespace A762EMRail
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_a762");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* Id = TEXT("a762_em_rail_system");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny.SK_A762_EMRail_Manny");

    inline constexpr float CritProcChance = 0.10f;
    inline constexpr float CritDamageScale = 0.50f;
    inline constexpr float KillDamageScale = 1.00f;

    /** Swaps SK_A762_Manny <-> SK_A762_EMRail_Manny while preserving hidden material slots and bone pose. */
    void Apply(USkeletalMeshComponent* Host, const FString& Body);
    bool InstalledOn(const USkeletalMeshComponent* Host);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);

    /** Returns the WPN_root barrel coil corridor anchor in centimetre world units (Length = 28 cm). */
    bool GetBarrelLightningAttachment(const USkeletalMeshComponent* Host, USceneComponent*& OutParent, FName& OutSocket, FTransform& OutLocalFrame, float& OutLength);

    /** Server-authoritative legendary proc: 10% on crit -> 50% player lightning; guaranteed on kill -> 100% player lightning. */
    void HandleBulletHit(AFPSGAMECharacter* Shooter, UColdSteelStatusModel* Model, AActor* Victim, const FVector& VictimLocation, bool bCritical, bool bKilled);
}
