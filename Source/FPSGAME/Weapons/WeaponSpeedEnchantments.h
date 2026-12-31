#pragma once

#include "../UI/ColdSteelEnhancementSystem.h"

namespace ColdSteelSpeedEnchants
{
    // Store additive fractions on this weapon only. In particular, do not
    // use "reloadSpeed", which is summed across equipped items and both hands.
    inline constexpr const TCHAR* AttackKey = TEXT("meleeAttackSpeedBonus");
    inline constexpr const TCHAR* ReloadKey = TEXT("firearmReloadSpeedBonus");

    inline double Factor(const FColdSteelItem& Item, const UColdSteelEnhancementSystem* Rules, const TCHAR* Key)
    {
        const double Bonus = Rules ? Rules->Effect(Item, Key) : 0.;
        return FMath::IsFinite(Bonus) && Bonus >= 0. && Bonus <= .18 ? 1. + Bonus : 1.;
    }
}
