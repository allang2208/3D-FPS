#pragma once
#include "PistolFamilyMelee.h"

namespace DesertEagleMelee
{
    inline constexpr int32 Count=PistolFamilyMelee::Count;
    inline FString ClipPath(int32 Take,bool bHit,bool bEmpty)
    {
        return PistolFamilyMelee::ClipPath(TEXT("ue_desert_eagle"),false,Take,bHit,bEmpty);
    }
}
