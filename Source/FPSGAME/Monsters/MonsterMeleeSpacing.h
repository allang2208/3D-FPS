#pragma once

// Gameplay centimetres. These are movement constraints, not extra hit reach.
namespace MonsterMeleeSpacing
{
    // Approach distance is measured from the forward body surface to the
    // player's capsule. A shorter authored stop always takes precedence.
    inline constexpr float ApproachGap = 100.f;
    inline constexpr float HumanoidLungeGap = 34.f;
    inline constexpr float CanineFront = 80.f;
    inline constexpr float ForestBiteGap = 66.f;
    inline constexpr float PounceGap = 54.f;
    inline constexpr float PassSideGap = 70.f;
    inline constexpr float AirSkin = 14.f;
    inline constexpr float BystanderSkin = 16.f;
    inline constexpr float EyeProbe = 18.f;
}
