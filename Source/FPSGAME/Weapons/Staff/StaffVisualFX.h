#pragma once

#include "CoreMinimal.h"

struct FColdSteelItem;
class UPrimitiveComponent;
class UStaticMeshComponent;

/** Restrained GPU-driven micro-VFX, crown resonance state, and cast-charge linkage for the Apprentice Staff.
 *  - Dedicated-server safe (zero allocations on NM_DedicatedServer).
 *  - Zero Niagara compilation hitch (single-draw-call UInstancedStaticMeshComponent + CustomPrimitiveData).
 *  - Leaves G-key illumination (StaffIllumination / StaffIlluminationProfile) completely untouched.
 */
namespace ColdSteelStaffVisualFX
{
    extern const FName HolderTag;

    struct FVisualState
    {
        int32 ElementId = 0; // 0=WhiteQuartz, 1=Ice, 2=Fire/Magma, 3=Light/Jade, 4=Electric/Storm
        int32 CrownElementId = -1; // -1=None, 1=Spike/Ice, 2=Heat/Fire, 3=Wreath/Light, 4=Current/Electric
        FLinearColor Tint = FLinearColor(0.76f, 0.88f, 1.00f, 1.0f);
        FLinearColor CrownTint = FLinearColor(0.76f, 0.88f, 1.00f, 1.0f);
        bool bHasCrown = false;
        bool bCrownActive = false;
    };

    void Gather(TArray<FSoftObjectPath>& Paths);
    FVisualState ResolveState(const FColdSteelItem& Item);
    FVisualState ResolveFromComponents(const TArray<UStaticMeshComponent*>& Pieces);

    /** Apply CustomPrimitiveData to Root + StaffPart children, and attach subtle GPU micro-VFX ISMs. */
    void Apply(UStaticMeshComponent* Root, const FColdSteelItem& Item, float ChargeLevel = 0.f, bool bAttachParticles = true);

    /** Apply to 3P / remote replicated staff assembly from its static mesh components. */
    void ApplyWorld(UStaticMeshComponent* Root, const TArray<UStaticMeshComponent*>& Pieces);

    /** Update live cast-charge intensity (CPD[3]) on Root, StaffPart children, and StaffVFX ISMs. */
    void UpdateCharge(UStaticMeshComponent* Root, float ChargeLevel);

    /** Mirror Root visibility/owner flags onto attached StaffVFX components. */
    void MatchVisibility(UPrimitiveComponent* Root);

    /** Destroy attached StaffVFX children on Root. */
    void Clear(UPrimitiveComponent* Root);

    /** Return attached StaffVFX primitive components (for workbench SceneCapture ShowOnlyComponents). */
    TArray<UPrimitiveComponent*> VFXComponents(UPrimitiveComponent* Root);
}
