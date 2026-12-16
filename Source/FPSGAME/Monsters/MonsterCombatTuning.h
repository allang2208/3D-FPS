#pragma once

namespace MonsterCombatTuning
{
    // Apply once to the existing per-monster/instance distance bases, including
    // saved Blueprint values. HandBrain keeps its original unscaled ranges.
    inline constexpr float AttackDistanceScale = 1.5f;
    inline constexpr float DeathAnimationFraction = .6f;

    // Unified Monster Combat Reach Standard (base values before AttackDistanceScale=1.5x):
    //   - UnarmedMeleeRange (145 -> 217.5 cm, ~1.3m gap): unarmed / short-claw humanoids
    //   - ToolMeleeRange    (175 -> 262.5 cm, ~1.8m gap): one-handed heavy tools (rock hammer, baton)
    //   - LongMeleeRange    (190 -> 285.0 cm, ~2.0m gap): long-hafted weapons (92 cm mining pickaxe)
    //   - MediumLobMin/Max  (320 .. 1600 cm):             medium-range parabolic throwers (kerosene lantern)
    inline constexpr float UnarmedMeleeRange = 145.f;
    inline constexpr float ToolMeleeRange    = 175.f;
    inline constexpr float LongMeleeRange    = 190.f;
    inline constexpr float MediumLobMinRange = 320.f;
    inline constexpr float MediumLobMaxRange = 1600.f;

    inline constexpr float AttackDistance(float BaseDistanceCM)
    {
        return BaseDistanceCM * AttackDistanceScale;
    }
}
