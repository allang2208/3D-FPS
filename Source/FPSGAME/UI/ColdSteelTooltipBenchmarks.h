#pragma once

#include "CoreMinimal.h"
#include "ColdSteelInventoryTypes.h"
#include "ColdSteelItemTooltipData.h"

class UColdSteelStatusModel;
class UGunsmithSystem;

namespace ColdSteelTooltipBenchmarks
{
enum class EWeaponClass : uint8
{
    None,
    Rifle,
    Pistol,
    Shotgun,
    Sniper,
    MachineGun,
    TwoHandSword,
    TwoHandBlunt,
    OneHandMelee,
    Shield,
    Staff,
    Spellbook,
    Bow,
    Throwable
};

/** Classifies an item into one of the weapon/throwable benchmark subclasses (or None for others). */
EWeaponClass Classify(const FColdSteelItem& Item, const UGunsmithSystem* Gunsmith);

/** Returns the Chinese label for the benchmark ruler (e.g. 突击步枪 / 双手剑刀 / 盾牌). */
FString ClassLabel(EWeaponClass Class);

/**
 * Populates BenchmarkLabel, BenchmarkRefLabel, and dual-segment bar fields
 * (bHasBar, bBarLowerBetter, BarBase01, BarCurrent01, BarTick01, BarStyle, BarDeltaText, BarDeltaTone)
 * on Out.Summary for all 6 weapon categories (12 subclasses).
 */
void Apply(const FColdSteelItem& Item, const FColdSteelItem* ComparedItem, UColdSteelStatusModel* Model, UGunsmithSystem* Gunsmith, FColdSteelTooltipContent& Out);
}
