#pragma once

#include "CoreMinimal.h"

class USkeletalMeshComponent;

namespace ArtisanRefitAnchors
{
/**
 * Resolve exact WPN_root-local anchor coordinates (in unscaled cm along WPN_root axes)
 * for all 22 modifiable firearms and all 15 legendary/chassis body systems.
 *
 * Used whenever a slot displays factory skeletal geometry (or the weapon receiver/body itself)
 * so pins remain locked to physical parts regardless of suppressor/drum/optic bounds changes
 * or 3D orbit angle. Mounted aftermarket components (ESource::Component) still override these
 * automatically unless a slot specifically shares geometry with the receiver.
 */
bool ResolveFirearmAnchorCM(const FString& Definition, const FString& BodyId, const FString& SlotKey, FVector& OutCM);

/**
 * Resolve exact StandaloneMelee-local anchor coordinates (in cm) for bows (riser limb point
 * avoiding hollow C-curve AABB center, plus sight/stabilizer mount stations when unequipped).
 */
bool ResolveBowAnchorCM(const FString& Definition, const FString& SlotKey, FVector& OutCM);

/**
 * Resolve exact StandaloneMelee-local anchor coordinates (in cm) for staff slots when
 * factory/unequipped (crown collar, upper shaft rune, mana line conduit, tail finial).
 */
bool ResolveStaffAnchorCM(const FString& Definition, const FString& SlotKey, FVector& OutCM);

/**
 * Resolve exact StandaloneMelee-local anchor coordinates (in cm) for shield finish slots
 * (wood_material on the upper-left oak plank face).
 */
bool ResolveShieldAnchorCM(const FString& Definition, const FString& SlotKey, FVector& OutCM);

/**
 * Compute the unscaled cm reference frame aligned to WPN_root axes (independent of 1x vs 100x
 * FBX bone scale while still preserving any character/viewmodel component scale).
 */
FTransform FirearmRootFrameCM(const USkeletalMeshComponent& Skinned);

/**
 * Preserved non-crossing 4+4 side/row layout for M16A2's 8 slots across 0 and 180 degree views.
 */
bool M16CardPlacement(const FString& SlotKey, bool bFlipped, int32& OutSide, int32& OutRank);
}
