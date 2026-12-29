#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;
class USkeletalMesh;
class UGunsmithSystem;
struct FColdSteelItem;

// Each hand keeps its native rig. The gameplay branch uses the installed receiver, never the visible mesh.
namespace PitViperVenomBite
{
    inline constexpr const TCHAR* Weapon = TEXT("ue_pit_viper2011");
    inline constexpr const TCHAR* Id = TEXT("pit_viper_venom_bite");
    inline constexpr const TCHAR* Slot = TEXT("body");
    inline constexpr const TCHAR* CloudFX = TEXT("/Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas.NS_M10LocalPoisonGas");
    inline constexpr const TCHAR* GripSlot = TEXT("M_VB05_FactoryGrip");
    inline constexpr const TCHAR* MeshPath = TEXT("/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_single.SK_VB05_single");
    inline constexpr const TCHAR* VectorId = TEXT("pit_viper_vector_calibration");
    inline constexpr const TCHAR* VectorMeshPath = TEXT("/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_single.SK_DEB01_single");
    inline constexpr const TCHAR* VectorGripSlot = TEXT("M_DEB01_FactoryGrip");
    inline constexpr float VectorCrownShift=4.1031f;
    inline bool Extended(const FString& Body){return Body==Id || Body==VectorId;}
    bool IsVector(const USkeletalMesh* Mesh);
    bool LongOn(const USkeletalMeshComponent* Host);
    bool MatchesBody(const USkeletalMesh* Mesh,const FString& Body);
    float MuzzleShift(const USkeletalMeshComponent* Host,bool bSI=false);
    FString Receiver(const FColdSteelItem& Item,const UGunsmithSystem* Catalog);
    // All distances here are component-space art offsets. The Viper skeleton remains untouched.
    inline constexpr float CrownShift = 4.08558f;
    inline constexpr float FrontHousingShift = 2.5148f;

    const TCHAR* Single(const FString& Body);
    const TCHAR* Hand(int32 Side, bool bMW19, bool bLone, bool bPairSprint, bool bMixed,const FString& Body);
    bool InstalledOnItem(const FColdSteelItem& Item, const UGunsmithSystem* Catalog);
    bool IsMesh(const USkeletalMesh* Mesh);
    bool IronPoints(const USkeletalMeshComponent* Host, FVector& Rear, FVector& Front);
    bool On(const USkeletalMeshComponent* Host);
    bool Apply(USkeletalMeshComponent* Host, const FString& Body);
    bool SwapRig(USkeletalMeshComponent* Host, const TCHAR* Target);
    void ShowGrip(USkeletalMeshComponent* Host, bool bShow);
}
