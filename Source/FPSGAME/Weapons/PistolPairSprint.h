#pragma once
#include "PistolFamilyR3.h"

namespace PistolPairSprint
{
    inline constexpr const TCHAR* RootPath=TEXT("/Game/Weapons/PairSprintV5_20261218/");
    inline constexpr const TCHAR* ViperRight=TEXT("/Game/Weapons/PitViper2011/PairSprintV5_20261218/SK_Dual_PitViper2011_r");
    inline FString Clip(FName Id,int32 Side,bool bEmpty)
    {
        const TCHAR* Hand=Side==0?TEXT("r"):TEXT("l");
        return FString::Printf(TEXT("%s%s/%s/A_Dual_%s_%s_sprint%s"),
            RootPath,PistolFamilyR3::Key(Id),Hand,PistolFamilyR3::Stem(Id),Hand,bEmpty?TEXT("_empty"):TEXT(""));
    }
}
