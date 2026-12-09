#pragma once

#include "CoreMinimal.h"

class AActor;
class APawn;

namespace MonsterSpellAim
{
    bool ClearSegment(const APawn* Caster, const APawn* Target, const FVector& Start, const FVector& End);

    // Sample at release. Use the direct aim if the intercept is out of range or behind cover.
    FVector LaunchAim(const APawn* Caster, const APawn* Target, const FVector& Origin,
        const FVector& TargetPoint, float Speed, float Range, float DownwardGravity = 0.f);

    // Predict target horizontal displacement after LeadSeconds, clamped to MaxLeadDistance
    // and swept against world static geometry so predicted points never clip through walls/pillars.
    FVector PredictTargetPosition(const APawn* Caster, const AActor* Target, float LeadSeconds,
        float MaxLeadDistance = 380.f, float LeadStrength = 0.85f);

    // Solve 2D intercept point for a melee/lunge/rush attack with WindupSeconds delay and DashSpeed travel speed,
    // using horizontal velocity only (immune to vertical jump spikes) and obstacle clamping.
    FVector InterceptPoint2D(const APawn* Caster, const AActor* Target, const FVector& Origin,
        float DashSpeed, float WindupSeconds, float MaxRange,
        float MaxLeadDistance = 440.f, float LeadStrength = 0.85f);
}
