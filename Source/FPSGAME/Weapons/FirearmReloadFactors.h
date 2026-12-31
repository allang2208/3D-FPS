#pragma once

#include "CoreMinimal.h"

class UColdSteelStatusModel;

namespace ColdSteelWeaponStats
{
    // All fields below are signed speed increments: +20% is 0.20.
    // Add the neutral 1 only once, at the boundary that consumes a multiplier.
    struct FReloadSkillBonuses
    {
        double DexterousHands = 0.;
        double LightningHaste = 0.;
        double ShieldThrow = 0.;
        double Dungeon = 0.;
        double Sum() const { return DexterousHands + LightningHaste + ShieldThrow + Dungeon; }
    };

    struct FItemReloadBonuses
    {
        double Enchantment = 0.;
        double Craft = 0.;
        double Sum() const { return Enchantment + Craft; }
    };

    // The gunsmith has already applied attachment time coefficients to the
    // normal and empty base durations. Never convert those to speed increments.
    struct FFirearmReloadFactors
    {
        double Dexterity = 0.;
        FReloadSkillBonuses Skills;
        double EquipmentBonus = 0.;
        double SetBonus = 0.;
        double Shield = 0.;
        double Amethyst = 0.;
        FItemReloadBonuses Weapon;

        double Total() const
        {
            const double Bonus = Dexterity + Skills.Sum() + EquipmentBonus + SetBonus
                + Shield + Amethyst + Weapon.Sum();
            return FMath::Max(.05, 1. + Bonus);
        }
    };

    FReloadSkillBonuses ReloadSkillBonuses(const UColdSteelStatusModel& Model);
    // Attribute("dex") already includes equipment, skill bonuses and penalties.
    double DexterityReloadBonus(double EffectiveDexterity);
    FFirearmReloadFactors ActiveReloadFactors(const UColdSteelStatusModel* Model);
}
