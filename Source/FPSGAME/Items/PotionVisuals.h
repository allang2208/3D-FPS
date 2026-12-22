#pragma once

#include "CoreMinimal.h"

/** Shared bottle geometry for ground pickups and first-person potion use. */
struct FPotionTierVisual
{
    FString Tier;
    TArray<FString> Definitions;
    FString Shell, Liquid, Stopper, Closed;
    float HeightCm=18.f;
    float GripHeightCm=13.2f;
    // Reusable drinks share the motion pipeline but retain their own water surface.
    FString LiquidMaterial, HalfClosed;
    // Optional per-potion waist-band, wax seal, and metallic trim overrides (matched by slot name).
    FString LabelMaterial, WaxMaterial, TrimMaterial;
    float LiquidBottomCm=.35f, LiquidFullCm=18.4f;
};

namespace PotionVisuals
{
    const TArray<FPotionTierVisual>& Tiers();
    int32 FindTier(const FString& Definition);
    const FString& LiquidMaterial(bool bMana);
    void ApplyShellMaterials(class UStaticMeshComponent* Mesh, const FPotionTierVisual& Visual, bool bClearFirst = true);
}
