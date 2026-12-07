#pragma once

#include "CoreMinimal.h"
#include "../GunsmithSystem.h"

class UStaticMeshComponent;

/**
 * Shared modular assembly contract for offhand shields (1P, 3P, thrown projectile,
 * Blacksmith workbench 3D preview, dropped world pickups, and equipment icons).
 *
 * Modules are defined per shield in Content/ColdSteelData/<module_catalog>
 * (e.g., wooden-buckler-modules.json):
 *   - root_slot: wood_body (carrier mesh carrying M_WoodenBuckler_Wood for wood_material swaps)
 *   - child module_slots: boss (盾芯), rim (盾牌包边), grip_strap (绑带护手, with optional thrown_mesh)
 *   - material_slot: wood_material (木面材质, applies surface_materials to material_target_slot)
 */
namespace ColdSteelModularShield
{
    struct FModuleGeometry
    {
        FString Slot;
        FString Mesh;
        TArray<FString> Materials;
        FTransform RelativeTransform = FTransform::Identity;
        bool bRoot = false;
    };

    FPSGAME_API void ResetCatalogCache();
    FPSGAME_API bool Supports(const FColdSteelItem& Item);
    FPSGAME_API bool SupportsDefinition(const FString& Definition);

    FPSGAME_API FString Key(const FColdSteelItem& Item, const FGunsmithParts* Draft = nullptr, bool bThrownVariant = false);
    FPSGAME_API void GatherVisualResources(const FColdSteelItem& Item, TArray<FSoftObjectPath>& Out, const FGunsmithParts* Draft = nullptr, bool bThrownVariant = false);
    FPSGAME_API TArray<FModuleGeometry> DescribeGeometry(const FColdSteelItem& Item, const FGunsmithParts* Draft = nullptr, bool bThrownVariant = false);

    FPSGAME_API bool Apply(UStaticMeshComponent* Root, const FColdSteelItem& Item, const FGunsmithParts* Draft = nullptr, bool bThrownVariant = false);
    FPSGAME_API void Clear(UStaticMeshComponent* Root);
    FPSGAME_API TArray<UStaticMeshComponent*> Components(UStaticMeshComponent* Root);
    FPSGAME_API FBox LocalBounds(UStaticMeshComponent* Root);
    FPSGAME_API FString Appearance(const FColdSteelItem& Item, const FString& Slot, const FString& OptionId);
}
