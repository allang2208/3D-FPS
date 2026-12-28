#pragma once
#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "LMG201WeaponAssets.h"
#include "PKMLowpolyWeaponAssets.h"
#include "M249WeaponAssets.h"
#include "M24WeaponAssets.h"
#include "M24Attachments.h"
#include "SVDWeaponAssets.h"
#include "SVCHWeaponAssets.h"

// Single source of truth for the unified QJB-201 4K PBR bipod deployed across all
// 6 machine guns (QJB-201, PKM, M249) and sniper/DMR rifles (M24, SVD, SVCh).
// All 6 platforms default to NO bipod ("false"); installing the bipod mounts the
// exact SM_LMG201_Bipod{Base,LegA,LegB} 4-LOD meshes with measured flush clamp seats.
namespace UnifiedBipod201Assets
{
inline constexpr const TCHAR* Base = TEXT("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodBase");
inline constexpr const TCHAR* LegA = TEXT("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegA");
inline constexpr const TCHAR* LegB = TEXT("/Game/Weapons/LMG201/Production20260927/SM_LMG201_BipodLegB");

inline constexpr const TCHAR* LMG201Id = TEXT("lmg201_bipod");
inline constexpr const TCHAR* PKMId    = TEXT("pkm_bipod");
inline constexpr const TCHAR* M249Id   = TEXT("m249_bipod");
inline constexpr const TCHAR* M24Id    = TEXT("m24_foldable_bipod");
inline constexpr const TCHAR* SVDId    = TEXT("svd_bipod");
inline constexpr const TCHAR* SVCHId   = TEXT("svch_bipod");

// Native QJB-201 bipod mesh coordinates in SM_LMG201_BipodBase local centimetres.
inline const FVector HingeCm(.08, 46.498, -1.398);
inline const FVector PivotsCm[] = { FVector(1.356, 46.498, -1.398), FVector(-1.196, 46.498, -1.398) };
inline const FVector FeetCm[]   = { FVector(9.28, .696, -16.008),   FVector(-9.338, .696, -16.008) };

// Unified QJB-201 standard deployment cadence & original legs-down open posture (all 6 LMG/Sniper platforms).
// Rest mesh is legs-down open V-stance (Pitch=0, Splay=0) in both carried and deployed states; legs never fold
// parallel to the muzzle, while preserving full 240 Hz dual-DOF damping, inertial swing & recoil micro-shudder.
inline constexpr float DeployDurationSeconds  = 0.48f;
inline constexpr float ReleaseDurationSeconds = 0.32f;
inline constexpr float FoldedPitchDegrees     = 0.0f;
inline constexpr float FoldedTuckDegrees      = 0.0f;
inline constexpr float FoldedPitchRadians     = 0.0f;
inline constexpr float FoldedTuckRadians      = 0.0f;

inline float Quintic(float X)
{
    const float T = FMath::Clamp(X, 0.f, 1.f);
    return T * T * T * (T * (T * 6.f - 15.f) + 10.f);
}

inline FQuat LegRotation(int32 Leg, float PitchRad, float SplayRad)
{
    const float Sign = (Leg == 0) ? 1.f : -1.f;
    // Apply inward tuck around +Y (RightVector) in rest legs-down frame, then pitch forward around +X (ForwardVector).
    return FQuat(FVector::ForwardVector, PitchRad) * FQuat(FVector::RightVector, Sign * SplayRad);
}

inline FQuat FoldedLegRotation(int32 Leg)
{
    return LegRotation(Leg, FoldedPitchRadians, FoldedTuckRadians);
}

inline float FootSpanCm()
{
    return float((PivotsCm[0] + FeetCm[0] - PivotsCm[1] - FeetCm[1]).Size());
}

inline bool IsSupportedDefinition(const FString& Definition)
{
    return Definition == LMG201WeaponAssets::Definition
        || Definition == PKMLowpolyWeaponAssets::Definition
        || Definition == M249WeaponAssets::Definition
        || Definition == M24WeaponAssets::Definition
        || Definition == SVDWeaponAssets::Definition
        || Definition == SVCHWeaponAssets::Definition;
}

inline bool MatchesRifle(const USkeletalMeshComponent* Rifle)
{
    return LMG201WeaponAssets::Matches(Rifle)
        || PKMLowpolyWeaponAssets::Matches(Rifle)
        || M249WeaponAssets::Matches(Rifle)
        || (Rifle && Rifle->GetSkeletalMeshAsset() && Rifle->GetSkeletalMeshAsset()->GetPathName().StartsWith(TEXT("/Game/Weapons/M24/")))
        || SVDWeaponAssets::Matches(Rifle)
        || SVCHWeaponAssets::Matches(Rifle);
}

inline bool IsBipodOptionId(const FString& Variant)
{
    return Variant == LMG201Id || Variant == PKMId || Variant == M249Id
        || Variant == M24Id || Variant == SVDId || Variant == SVCHId;
}

inline bool IsInstalled(const FString& Definition, const FString& Variant)
{
    if (Variant.IsEmpty() || Variant == TEXT("false") || Variant == TEXT("lmg201_no_bipod"))
        return false;
    if (Definition == LMG201WeaponAssets::Definition)     return Variant == LMG201Id;
    if (Definition == PKMLowpolyWeaponAssets::Definition) return Variant == PKMId;
    if (Definition == M249WeaponAssets::Definition)       return Variant == M249Id;
    if (Definition == M24WeaponAssets::Definition)        return Variant == M24Id;
    if (Definition == SVDWeaponAssets::Definition)        return Variant == SVDId;
    if (Definition == SVCHWeaponAssets::Definition)       return Variant == SVCHId;
    return false;
}

inline bool IsInstalledForMesh(const USkeletalMeshComponent* Rifle, const FString& Variant)
{
    if (!Rifle || Variant.IsEmpty() || Variant == TEXT("false") || Variant == TEXT("lmg201_no_bipod"))
        return false;
    if (LMG201WeaponAssets::Matches(Rifle))     return Variant == LMG201Id;
    if (PKMLowpolyWeaponAssets::Matches(Rifle)) return Variant == PKMId;
    if (M249WeaponAssets::Matches(Rifle))       return Variant == M249Id;
    if (Rifle->GetSkeletalMeshAsset() && Rifle->GetSkeletalMeshAsset()->GetPathName().StartsWith(TEXT("/Game/Weapons/M24/")))
        return Variant == M24Id;
    if (SVDWeaponAssets::Matches(Rifle))        return Variant == SVDId;
    if (SVCHWeaponAssets::Matches(Rifle))       return Variant == SVCHId;
    return false;
}

inline float HingeForwardCM(const USkeletalMeshComponent* Rifle, bool bM24AdvancedAction = false)
{
    if (LMG201WeaponAssets::Matches(Rifle))     return 46.5f;
    if (PKMLowpolyWeaponAssets::Matches(Rifle)) return 55.0f;
    if (M249WeaponAssets::Matches(Rifle))       return 42.1f;
    if (SVDWeaponAssets::Matches(Rifle))        return 48.5f;
    if (SVCHWeaponAssets::Matches(Rifle))       return 47.8f;
    if (Rifle && Rifle->GetSkeletalMeshAsset() && Rifle->GetSkeletalMeshAsset()->GetPathName().StartsWith(TEXT("/Game/Weapons/M24/")))
        return bM24AdvancedAction ? 53.5f : 45.0f;
    return 46.5f;
}

// Relative transform of UPKMBipodComponent (holding SM_LMG201_BipodBase) under WPN_root
// so that HingeCm in local cm maps dead-on to each weapon's verified flush underside mount
// and legs hang perpendicular to each weapon's true upright sight frame.
inline FTransform RelativeMount(const USkeletalMeshComponent* Rifle, bool bM24AdvancedAction = false)
{
    if (!Rifle) return FTransform(FQuat::Identity, FVector::ZeroVector, FVector(.01));

    // M24 uses -Y forward / +Z up in M24Attachments::Mount cm space.
    if (Rifle->GetSkeletalMeshAsset() && Rifle->GetSkeletalMeshAsset()->GetPathName().StartsWith(TEXT("/Game/Weapons/M24/")))
    {
        const FVector TargetHinge = bM24AdvancedAction ? FVector(0., -53.50, 4.14) : FVector(0., -45.00, 4.32);
        const FQuat Q180(FVector::UpVector, PI);
        const FTransform LocalInM24(Q180, TargetHinge - Q180.RotateVector(HingeCm), FVector::OneVector);
        return LocalInM24 * M24Attachments::Mount(Rifle);
    }

    // Standard Manny WPN_root rifles (+Y forward, +Z up, metre-scaled bone -> 0.01 scale).
    // M249 & SVCh meshes are canted by -5 deg around +Y relative to WPN_root (SightUp).
    FVector TargetHinge = HingeCm;
    bool bCounterCant5Deg = false;
    if (PKMLowpolyWeaponAssets::Matches(Rifle))
    {
        TargetHinge = FVector(0., 54.98, 1.16);
    }
    else if (M249WeaponAssets::Matches(Rifle))
    {
        TargetHinge = FVector(.18, 42.10, 2.25);
        bCounterCant5Deg = true;
    }
    else if (SVDWeaponAssets::Matches(Rifle))
    {
        TargetHinge = FVector(0., 48.45, -1.00);
    }
    else if (SVCHWeaponAssets::Matches(Rifle))
    {
        TargetHinge = FVector(-.30, 47.80, 1.19);
        bCounterCant5Deg = true;
    }

    const FQuat Rot = bCounterCant5Deg
        ? FQuat(FVector::RightVector, FMath::Atan2(-0.087155794, 0.996194694))
        : FQuat::Identity;
    return FTransform(Rot, Rot.RotateVector(TargetHinge - HingeCm) * .01, FVector(.01));
}
}
