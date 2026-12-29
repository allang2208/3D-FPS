#pragma once

#include "CoreMinimal.h"

// Distances are in cm. Keep the authored leash for wandering and noise
// investigation. Only a confirmed fight can use the larger pursuit radius.
struct FMonsterPursuitLimits
{
    static float CombatRadius(float Base)
    {
        return Base + FMath::Min(Base * .5f, 1800.f);
    }

    static float RetentionRadius(float Aggro, float NativeLoseSight)
    {
        return FMath::Max(NativeLoseSight, Aggro + FMath::Min(Aggro * .5f, 1200.f));
    }

    explicit FMonsterPursuitLimits(float Base, bool FixedBoundary)
        : Radius(FixedBoundary ? Base : CombatRadius(Base))
        , OuterRadius(FixedBoundary ? Base : Radius + 600.f)
        , ReentryRadius(FMath::Max(0.f, OuterRadius - 300.f))
    {}

    // A target that steps back inside can be approached from outside. Separate
    // the target's re-entry line from the hunter's turn-around line so a
    // stationary player cannot cause repeated direction changes at the edge.
    bool CanReenter(const FVector& Home, const FVector& Target) const
    {
        return FVector::DistSquared2D(Home, Target) <= FMath::Square(ReentryRadius);
    }

    float Radius;
    float OuterRadius;
    float ReentryRadius;
};
