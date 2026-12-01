#pragma once
#include "CoreTypes.h"

// Shared melee guard & parry contract across two-handed swords, warhammers and one-handed blades (seconds/cm).
namespace RuneSwordGuardTuning
{
    inline constexpr uint8 ClovenAttackMeta=0x15; // heavy counter, distinct from uppercut 0x14
    inline constexpr float RaiseSeconds=.20f,LowerSeconds=.18f;
    // Tightened parry timing & sector (2026-11-27): 0.35 s base window, 90 deg parry half-angle,
    // 110 deg front-sector normal block (prevents backstab blocking), 0.18 s multi-hit parry chain grace,
    // and bounded 0.12 s server RTT compensation for remote clients.
    inline constexpr float ParrySeconds=.35f,ParryHalfAngleDegrees=90.f,BlockHalfAngleDegrees=110.f;
    inline constexpr float ParryChainGraceSeconds=.18f,MaxRttCompensationSeconds=.12f;
    inline constexpr float ParryHitstopSeconds=.038f;
    inline constexpr float DamageTakenRatio=.50f,BlockStamina=20.f,MoveMultiplier=.50f;
    inline constexpr float ParryStunSeconds=1.f,ParryKnockbackCM=100.f;
    inline constexpr float BreakStunSeconds=1.5f;
    // One-handed single-grip scaling (2026-11-27): defensive stats halved (25% block reduction,
    // 0.175 s parry window, 0.5 s parry stun, 50 cm knockback), stamina cost increased (1.5x = 30).
    // Dual-wield one-handed weapons match full two-handed values (1.0x).
    inline constexpr float SingleHandStatScale=.50f,SingleHandBlockStaminaMultiplier=1.50f;
    // First-person guard V24 clip (2026-11-22, Kubold FPP two-handed sword 1:49-1:52): a 0.46 s raise, then one
    // 2.05 s breath of the hold that loops. Presentation only: RaiseSeconds/LowerSeconds keep the gameplay,
    // network and third-person timing (lowering still takes LowerSeconds, attacks wait for it). A clip shorter
    // than raise + breath is an older raise-and-hold clip.
    inline constexpr float ViewHoldStartSeconds=.46f,ViewBreathSeconds=2.05f;
}
