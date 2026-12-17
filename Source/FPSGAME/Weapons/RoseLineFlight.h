#pragma once
#include "CoreMinimal.h"

namespace RoseLineFlight
{
    inline constexpr float RangeCM=1000.f;

    // Pace one hop by its initial aim distance. Keep enough speed for
    // a nearby moving target. The original bullet uses its normal weapon stats.
    inline float Speed(float DistanceCM)
    {
        const float D=FMath::Clamp(DistanceCM,0.f,RangeCM);
        return FMath::Max(1100.f,D/(.12f+.22f*(D/RangeCM)));
    }
}
