#pragma once

#include "CoreMinimal.h"
#include "AKMBodyExterior.h"
#include "ASH12Eclipse.h"
#include "M16AstralOrrery.h"
#include "M4EnergyAccelerator.h"
#include "M4FrostArcane.h"
#include "Components/SkeletalMeshComponent.h"

/** High-craft 4-LOD CNC modular iron sights for legendary rifle body conversions (2026-12-25).
 *  All mount origins & coaxial ADS points are authored in WPN_root bone-local metres (100 cm root scale),
 *  matching QBZ-191, A762, and LMG-201 folding-sight conventions. */
namespace LegendaryIronSights
{
    struct FSpec
    {
        const TCHAR* RearMeshPath = nullptr;
        const TCHAR* FrontMeshPath = nullptr;
        FVector Hinges[2] = { FVector::ZeroVector, FVector::ZeroVector };
        float FoldAngles[2] = { 90.f, -90.f };
        bool bHideOnOptic = true;
        bool bOverrideADS = false;
        FVector ADSRear = FVector::ZeroVector;
        FVector ADSFront = FVector::ZeroVector;
    };

    inline const FSpec M4FrostSpec = {
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_M4Frost_RearSight.SM_M4Frost_RearSight"),
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_M4Frost_FrontSight.SM_M4Frost_FrontSight"),
        { FVector(0.0f, 0.03532f, 0.1092f), FVector(0.0f, 0.34878f, 0.1088f) },
        { 90.f, -90.f },
        false, // Physically folds outward into Frost Arcane's built-in CNC pockets on optic install
        false,
        FVector::ZeroVector,
        FVector::ZeroVector,
    };

    inline const FSpec M4EnergySpec = {
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_M4Energy_RearSight.SM_M4Energy_RearSight"),
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_M4Energy_FrontSight.SM_M4Energy_FrontSight"),
        { FVector(0.0f, 0.03532f, 0.1123f), FVector(0.0f, 0.3250f, 0.1128f) },
        { 90.f, -90.f },
        true, // Rail-clamped CNC sights detach/hide cleanly when an optic is mounted
        false,
        FVector::ZeroVector,
        FVector::ZeroVector,
    };

    inline const FSpec AKMAegisSpec = {
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_AKMAegis_RearSight.SM_AKMAegis_RearSight"),
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_AKMAegis_FrontSight.SM_AKMAegis_FrontSight"),
        { FVector(0.0008f, -0.0380f, 0.0976f), FVector(0.0008f, 0.4450f, 0.0977f) },
        { 90.f, -90.f },
        true,
        true,
        FVector(0.0008f, -0.0380f, 0.1205f),
        FVector(0.0008f,  0.4450f, 0.1205f),
    };

    inline const FSpec ASH12EclipseSpec = {
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_ASH12Eclipse_RearSight.SM_ASH12Eclipse_RearSight"),
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_ASH12Eclipse_FrontSight.SM_ASH12Eclipse_FrontSight"),
        { FVector(0.0028f, -0.1000f, 0.1641f), FVector(0.0028f, 0.0420f, 0.15027f) },
        { 90.f, -90.f },
        true,
        true,
        FVector(0.0028f, -0.1000f, 0.1775f),
        FVector(0.0028f,  0.0420f, 0.1775f),
    };

    inline const FSpec ASH12RoseLineSpec = {
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_ASH12RoseLine_RearSight.SM_ASH12RoseLine_RearSight"),
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_ASH12RoseLine_FrontSight.SM_ASH12RoseLine_FrontSight"),
        { FVector(0.0028f, -0.1045f, 0.1660f), FVector(0.0028f, 0.0420f, 0.1572f) },
        { 90.f, -90.f },
        true,
        true,
        FVector(0.0028f, -0.1045f, 0.1795f),
        FVector(0.0028f,  0.0420f, 0.1795f),
    };

    inline const FSpec M16AstralSpec = {
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_M16Astral_RearSight.SM_M16Astral_RearSight"),
        TEXT("/Game/Weapons/LegendaryIronSights_20261225/Meshes/SM_M16Astral_FrontSight.SM_M16Astral_FrontSight"),
        { FVector(0.0f, 0.0250f, 0.17678f), FVector(0.0f, 0.2140f, 0.17678f) },
        { 90.f, -90.f },
        true,
        true,
        FVector(0.0f, 0.0250f, 0.1968f),
        FVector(0.0f, 0.2140f, 0.1968f),
    };

    inline const FSpec* FindForHost(const USkeletalMeshComponent* Host)
    {
        if (!Host)
            return nullptr;
        if (M4FrostArcane::InstalledOn(Host))
            return &M4FrostSpec;
        if (M4EnergyAccelerator::InstalledOn(Host))
            return &M4EnergySpec;
        if (AKMBlackFalcon::InstalledOn(Host))
            return &AKMAegisSpec;
        if (ASH12Eclipse::InstalledOn(Host))
            return &ASH12EclipseSpec;
        if (ASH12Eclipse::RoseOn(Host))
            return &ASH12RoseLineSpec;
        if (M16AstralOrrery::InstalledOn(Host))
            return &M16AstralSpec;
        return nullptr;
    }

    inline const FSpec* FindForBodyId(const FString& Definition, const FString& BodyId)
    {
        if (Definition == M4FrostArcane::Weapon)
        {
            if (BodyId == M4FrostArcane::Id)
                return &M4FrostSpec;
            if (BodyId == M4EnergyAccelerator::Id)
                return &M4EnergySpec;
        }
        else if (Definition == TEXT("ue_akm") && BodyId == AKMBlackFalcon::Id)
            return &AKMAegisSpec;
        else if (Definition == ASH12Eclipse::Weapon)
        {
            if (BodyId == ASH12Eclipse::Id)
                return &ASH12EclipseSpec;
            if (BodyId == ASH12Eclipse::RoseId)
                return &ASH12RoseLineSpec;
        }
        else if (Definition == M16AstralOrrery::Weapon && BodyId == M16AstralOrrery::Id)
            return &M16AstralSpec;
        return nullptr;
    }

    inline bool ResolveADSPoints(const USkeletalMeshComponent* Host, FVector& OutRear, FVector& OutFront)
    {
        const FSpec* Spec = FindForHost(Host);
        if (!Spec || !Spec->bOverrideADS)
            return false;
        OutRear = Spec->ADSRear;
        OutFront = Spec->ADSFront;
        return true;
    }
}
