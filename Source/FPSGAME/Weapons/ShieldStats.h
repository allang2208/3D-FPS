#pragma once

#include "CoreMinimal.h"
#include "../UI/ColdSteelInventoryTypes.h"

class UColdSteelStatusModel;

/**
 * Evaluated defense and guard/parry statistics for an offhand shield item.
 *
 * Enhancement formula (shared by physical and magic defense):
 *   Def(L) = floor(Base + PerEnhance * L + Curve * L * max(0, L - 1) / 2)
 * where L is clamped to [0, MaxEnhanceLevel].
 * When Curve == 0 this reduces identically to the legacy linear armor formula.
 */
struct FShieldStats
{
    double PhysicalDefense = 0.;
    double MagicDefense = 0.;
    double BasePhysicalDefense = 0.;
    double PhysicalPerEnhance = 0.;
    double PhysicalEnhanceCurve = 0.;
    double BaseMagicDefense = 0.;
    double MagicPerEnhance = 0.;
    double MagicEnhanceCurve = 0.;
    double GuardStaminaMultiplier = 1.;
    double ParryWindowMultiplier = 1.;
    int32 EnhanceLevel = 0;
    int32 MaxEnhanceLevel = 15;

    /** Signed stamina delta ratio, e.g. -0.40 for -40% guard stamina cost. */
    double GuardStaminaDeltaRatio() const { return GuardStaminaMultiplier - 1.; }
    /** Signed parry window delta ratio, e.g. +0.30 for +30% parry window duration. */
    double ParryWindowDeltaRatio() const { return ParryWindowMultiplier - 1.; }
};

namespace ColdSteelShield
{
    inline constexpr const TCHAR* WoodenBucklerId = TEXT("ue_wooden_buckler");
    inline constexpr int32 DefaultMaxEnhanceLevel = 15;
    inline constexpr double MinGuardStaminaMultiplier = 0.10;
    inline constexpr double MaxGuardStaminaMultiplier = 2.00;
    inline constexpr double MinParryWindowMultiplier = 0.50;
    inline constexpr double MaxParryWindowMultiplier = 3.00;

    /** Shared pure enhancement curve evaluation used by shields and armors alike. */
    inline double EvaluateDefenseCurve(double Base, double PerEnhance, double Curve, double Level)
    {
        if (Base <= 0. && PerEnhance <= 0. && Curve <= 0.) return 0.;
        const double ClampedLevel = FMath::Max(0., Level);
        const double Quadratic = Curve * ClampedLevel * FMath::Max(0., ClampedLevel - 1.) * 0.5;
        return FMath::FloorToDouble(Base + PerEnhance * ClampedLevel + Quadratic);
    }

    FPSGAME_API double PhysicalDefense(const FColdSteelItem& Item, int32 MaxLevel);
    FPSGAME_API double MagicDefense(const FColdSteelItem& Item, int32 MaxLevel);
    FPSGAME_API FShieldStats Evaluate(const FColdSteelItem& Item, const UColdSteelStatusModel* Profile = nullptr);

    /**
     * Active offhand shield guard modifiers for the player's current weapon set.
     * Returns 1.0 when no active shield is equipped (or when suppressed by a 2H tool).
     */
    FPSGAME_API double ActiveGuardStaminaMultiplier(const UColdSteelStatusModel* Profile);
    FPSGAME_API double ActiveParryWindowMultiplier(const UColdSteelStatusModel* Profile);

    /** Returns the paired active offhand shield for a main-hand one-handed weapon (or nullptr). */
    FPSGAME_API const FColdSteelItem* PairedOffhandShield(const FColdSteelItem* Main, const UColdSteelStatusModel* Profile);

    /** Human-readable enhancement formula expressions (Chinese tooltip / Codex / workbench). */
    FPSGAME_API FString FormatPhysicalFormula(const FShieldStats& Stats);
    FPSGAME_API FString FormatMagicFormula(const FShieldStats& Stats);
}
