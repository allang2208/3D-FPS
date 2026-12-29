#pragma once

#include "CoreMinimal.h"

// Owner motion only. Wrist animation, the lower body's pose and the clothing
// solver's authored contact constraints stay in their original spaces.
struct FFPSViewClothJump
{
    static constexpr float Step=1.f/120.f;
    static constexpr double NormalShare=.35;
    static constexpr double JumpShare=.15;
    static constexpr double OnsetSpeed=150.;

    double FilteredZ=0.0;
    double PeakZ=0.0;

    static float Weight(double Speed)
    {
        return float(FMath::SmoothStep(OnsetSpeed,500.0,FMath::Abs(Speed)));
    }

    float AdvancePeak(double SpeedZ,float Delta)
    {
        PeakZ=FMath::Max(FMath::Abs(SpeedZ),PeakZ*FMath::Exp(-5.0*Delta));
        return Weight(PeakZ);
    }
    float Advance(double SpeedZ,float Delta)
    {
        FilteredZ=FMath::Lerp(FilteredZ,SpeedZ,1.0-FMath::Exp(-50.0*Delta));
        return AdvancePeak(SpeedZ,Delta);
    }
};
