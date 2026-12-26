#pragma once

#include "PriestessGuardLord.h"
#include "MonsterCombatTuning.h"

namespace PriestessGuardTuning
{
    using Motion = EPriestessMotion;

    // R9 was authored at these speeds. Modify travel and stride cadence, not attack clocks.
    constexpr float WalkReference = 103.33f;
    constexpr float RunReference = 540.79f;
    constexpr float MovementScale = 1.25f * 1.25f;
    constexpr float SpinTravelScale = 1.25f;
    constexpr float WalkSpeed = WalkReference * MovementScale;
    constexpr float RunSpeed = RunReference * MovementScale;
    constexpr float BackSpeed = 136.f * MovementScale;

    // The ordinary attacks use the miner convention once, in center-to-center cm.
    // A fully extended halberd has 10 cm more unscaled reach than the long-tool baseline.
    constexpr float LongBase = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange);
    constexpr float ExtendedBase = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange + 10.f);
    constexpr float StartInset = 10.f;
    constexpr float ContactGrace = 30.f;
    constexpr float MeleeReach = ExtendedBase - StartInset;
    constexpr float SweepReach = LongBase - StartInset;
    constexpr float Stop = ExtendedBase - 40.f;
    static_assert(Stop < SweepReach && SweepReach <= MeleeReach);

    // Only the velocity away from the guard counts. A lateral dodge, a jump
    // or the guard's own acceleration cannot create extra forward travel.
    inline float RecedingSpeed(const AActor* Target,const FVector& Origin)
    {
        if (!IsValid(Target)) return 0.f;
        const FVector Axis=(Target->GetActorLocation()-Origin).GetSafeNormal2D();
        return FMath::Clamp(float(Target->GetVelocity() | Axis),0.f,600.f);
    }
    constexpr float PressThreshold = 80.f;
    constexpr float MaxStep = 180.f;
    constexpr float SpinPlant = 16.f;

    inline float SpinEntry(float Range,float Outward)
    {
        // Carry a running entry into the first pivot. Both revolutions then
        // consume precisely 1.25x the original forward curve.
        // Reserve a step of travel for a retreating pawn between planting and
        // the first front pass. Keep the same 154 cm entry cap and body sweeps.
        constexpr float PlantGap = 152.f;
        return FMath::Clamp(Range+Outward*SpinPlant/60.f-PlantGap,0.f,
            FMath::Clamp((Outward-PressThreshold)*.60f,0.f,154.f));
    }

    inline float BladeGap(Motion M,float Radius)
    {
        return (M==Motion::Sweep ? 131.f : M==Motion::Chop ? 163.f : 167.f)+FMath::Max(18.f,Radius);
    }

    constexpr bool IsRegular(Motion M)
    {
        return M == Motion::Thrust || M == Motion::Sweep || M == Motion::Chop;
    }

    constexpr float ContactLimit(Motion M)
    {
        return (M == Motion::Sweep ? LongBase : ExtendedBase) + ContactGrace;
    }

    // A running entry uses the full plant time up to the first front contact.
    inline float StepPhase(Motion M,float Frame,float Distance)
    {
        const float Drive=FMath::SmoothStep(105.f,155.f,Distance);
        if (M == Motion::Thrust) return FMath::Clamp((Frame-1.f)/(17.f+3.f*Drive),0.f,1.f);
        if (M == Motion::Sweep) return FMath::Clamp((Frame-1.f)/(20.f+7.f*Drive),0.f,1.f);
        if (M == Motion::Chop) return FMath::Clamp((Frame-6.f)/(27.f+Drive),0.f,1.f);
        if (M == Motion::Whirlwind) return FMath::Clamp(Frame/SpinPlant,0.f,1.f);
        return 0.f;
    }

    inline float StepFraction(float Phase)
    {
        return FMath::SmoothStep(0.f,1.f,Phase);
    }

    // Right foot catches up, then the left foot plants as in the R9 strike.
    // Subtract capsule travel to keep the supporting foot grounded.
    inline FVector FootOffset(Motion M, float Seconds, float Distance, bool Left)
    {
        const float U = StepPhase(M, Seconds * 60.f,Distance);
        if (Distance<=0.f || U<=0.f || U>=1.f) return FVector::ZeroVector;
        const float Leg = FMath::Clamp((U-(Left?.37f:0.f))/.63f,0.f,1.f);
        const float Lift = FMath::Min(10.f,Distance*.12f) * FMath::Square(4.f*Leg*(1.f-Leg));
        return FVector(0,FMath::Min(Distance,115.f)*(StepFraction(Leg)-StepFraction(U)),Lift);
    }

    inline float PushDistance(Motion M)
    {
        switch (M)
        {
            case Motion::Thrust: return 70.f;
            case Motion::Sweep: return 75.f;
            case Motion::Chop: return 90.f;
            case Motion::ChargeThrust: return 115.f;
            case Motion::Whirlwind: return 85.f;
            default: return 0.f;
        }
    }
}
