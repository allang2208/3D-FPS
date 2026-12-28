#pragma once
#include "ColdSteelAmmoTypes.h"

namespace ColdSteelAmmo
{
// The pouch and crafting screen describe shared ammo. The wheel and gun
// tooltip describe the selected load in one specific weapon.
FString CountText(const FColdSteelAmmoType& Type, const FString& Weapon = FString());
FString EffectSummary(const FColdSteelAmmoType* Type, const FString& Weapon);
}
