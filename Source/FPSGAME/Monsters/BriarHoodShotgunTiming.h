#pragma once

#include "CoreMinimal.h"
#include "MonsterCombatTuning.h"

namespace BriarShotgunTiming
{
    // Authored 60 Hz clips in /Game/Monsters/BriarHoodShotgun/Animations/
    inline constexpr float Hz = 60.f;

    // Telegraph durations while holding AimIdle before pulling the trigger.
    inline constexpr float AimSingleSeconds = 0.30f;
    inline constexpr float AimSingleChaseSeconds = 0.24f;
    inline constexpr float AimDoubleSeconds = 0.44f;
    inline constexpr float AimMaxTurnWaitSeconds = 0.18f;

    // Exact shot release frame inside FireSingle (81f) & FireDouble (65f).
    inline constexpr int32 ShotReleaseFrame = 3;

    // Post-recoil locomotion cancel windows (recoil settles at f26=0.43s single / f36=0.60s double).
    // Exiting late idle follow-through lets the hunter immediately sprint/flank instead of freezing like a turret.
    inline constexpr float FireSingleMoveExitSeconds = 0.64f;
    inline constexpr float FireDoubleMoveExitSeconds = 0.78f;

    // ReloadEmpty (217f = 3.617s): 55 deg break-action open @ f26, shell 1 @ f86, shell 2 @ f120, close @ f158.
    // Runs on an independent upper-body overlay while legs keep walking/running; exits smoothly after latch settle.
    inline constexpr int32 ReloadOpenFrame = 24;
    inline constexpr int32 ReloadShell1Frame = 86;
    inline constexpr int32 ReloadShell2Frame = 120;
    inline constexpr int32 ReloadLatchFrame = 158;
    inline constexpr float ReloadMoveExitSeconds = 3.22f;
    inline constexpr float ReloadOverlayBlendIn = 0.16f;
    inline constexpr float ReloadOverlayBlendOut = 0.18f;

    // Re-authored 3P-native MeleeBash (74f = 1.233s): two-handed cross-bar shove impact @ f24 (0.400s).
    inline constexpr int32 BashImpactFrame = 24;

    // 6.0-meter exact knockback tuning for MeleeBash.
    inline constexpr float BashKnockbackDistanceCm = 600.f;
    inline constexpr float BashKnockbackLiftSpeed = 310.f;

    // Locomotion speeds (cm/s) reusing original garden-shears BriarHood Walk (100 ref) / Run (330 ref) stride cycles.
    inline constexpr float WalkSpeed = 140.f;
    inline constexpr float WalkAnimRefSpeed = 110.f;
    inline constexpr float ReloadStrafeSpeed = 275.f;
    inline constexpr float ReloadRunSpeed = 305.f;
    inline constexpr float LateralStrafeSpeed = 315.f;
    inline constexpr float FlankRunSpeed = 335.f;
    inline constexpr float RunSpeed = 385.f;
    inline constexpr float RunAnimRefSpeed = 330.f;
    inline constexpr float CombatAimOverlayBlendIn = 0.14f;
    inline constexpr float CombatAimOverlayBlendOut = 0.16f;

    // Close-quarters 725 shotgun engagement ranges (aligned with 3.5m–6.5m lethal buckshot window!).
    inline constexpr float BashBase = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::ToolMeleeRange); // 262.5 cm
    inline constexpr float BashStart = BashBase - 12.5f;   // 250 cm
    inline constexpr float BashReach = BashBase + 32.5f;   // 295 cm

    inline constexpr float SingleMinRange = 0.f;
    inline constexpr float SingleMaxRange = 940.f;         // Standard effective 725 firing distance (9.4 m)
    inline constexpr float ChaseSnapShotRange = 780.f;     // While chasing a fleeing target, close to <= 7.8 m before snapping a shot
    inline constexpr float ChaseStallShotRange = 1040.f;   // Opportunistic shot if fleeing target matches sprint speed
    inline constexpr float SuppressiveMaxRange = 1400.f;   // Fallback only when target is physically unreachable on elevated terrain
    inline constexpr float DoubleMinRange = 255.f;
    inline constexpr float DoubleMaxRange = 720.f;         // Devastating 24-pellet double blast inside close lethal zone
    inline constexpr float IdealMinRange = 300.f;          // Aggressive close-quarters floor (no more backing away at 5.4 m!)
    inline constexpr float IdealMaxRange = 740.f;          // Beyond 7.4 m, actively sprint forward to close distance
    inline constexpr float PreferredStopRange = 540.f;     // 5.4 m dead-center 725 kill zone
    inline constexpr float ReloadStopRange = 780.f;

    // Target retreat / kiting detection thresholds.
    inline constexpr float TargetFleeSpeedThreshold = 110.f;
    inline constexpr float TargetDistGrowthThreshold = 100.f;

    // Authentic 725 buckshot proximity falloff checkpoints (closer = tighter 12-pellet cluster + higher kinetic energy).
    inline constexpr float PointBlankRange = 350.f;       // <= 3.5 m: 1.25x close-range buckshot bonus
    inline constexpr float PointBlankDamageScale = 1.25f;
    inline constexpr float OptimalShortRange = 650.f;     // 6.5 m: 1.00x baseline
    inline constexpr float MediumFalloffRange = 1300.f;   // 13.0 m: 0.55x mid-range taper
    inline constexpr float FarFalloffRange = 2200.f;      // 22.0 m+: 0.20x long-range floor
    inline constexpr float MaxPelletTraceRange = 2600.f;
    inline constexpr float PelletVisualSpeed = 30000.f;   // 300 m/s -> 40.5 cm ue_725 CapsuleTracer pulse
}
