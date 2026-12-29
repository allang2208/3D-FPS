#pragma once

#include "CoreMinimal.h"

namespace PoisonStackMath
{
    // No gameplay cap. Keep the replicated int32 counters from wrapping negative.
    inline int32 Add(int32 Current, int32 Incoming)
    {
        return static_cast<int32>(FMath::Min<int64>(int64(Current) + Incoming, MAX_int32));
    }

    // The two sources can together exceed int32 even when their half fits.
    inline int32 Inherited(int32 Ammo, int32 Affix)
    {
        return static_cast<int32>((int64(Ammo) + Affix + 1) / 2);
    }
}
