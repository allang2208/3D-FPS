#pragma once

#include "CoreMinimal.h"

namespace PlayerExperienceFormula
{
    inline constexpr int32 MaxPlayerLevel = 10000;
    inline constexpr double EldenRingScale = 1.5;

    /**
     * Exact Elden Ring rune cost to level up from CurrentLevel (L >= 1) to L + 1:
     *   x = max(0, (L + 81 - 92) * 0.02)
     *   EldenRingCost(L) = floor((x + 0.1) * (L + 81)^2 + 1)
     * Verified checkpoints:
     *   L1=673, L2=689, L11=847, L12=1038, L13=1238, L14=1445, L15=1659, L20=2857, L50=15102, L100=61591.
     */
    inline int64 EldenRingCost(int32 CurrentLevel)
    {
        const int64 L = FMath::Clamp<int64>(CurrentLevel, 1, MaxPlayerLevel);
        const double X = FMath::Max(0.0, double(L + 81 - 92) * 0.02);
        const double Base = double(L + 81);
        return FMath::Max<int64>(1, FMath::FloorToInt64((X + 0.1) * Base * Base + 1.0));
    }

    /**
     * FPSGAME player level-up experience threshold (2026-12-13):
     * 150% of Elden Ring's exact per-level rune cost, rounded to nearest integer via (ER * 3 + 1) / 2.
     *   L1=1010, L2=1034, L6=1136, L8=1190, L10=1244, L11=1271, L12=1557, L15=2489, L20=4286, L50=22653, L100=92387.
     */
    inline int64 ExperienceForNextLevel(int32 CurrentLevel)
    {
        const int64 ER = EldenRingCost(CurrentLevel);
        return FMath::Max<int64>(1, (ER * 3ll + 1ll) / 2ll);
    }
}
