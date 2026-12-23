#pragma once
#include "CoreMinimal.h"

namespace DNBalance
{
    // Both gameplay and presentation consume R10 action time. The inlet still meets the lip.
    constexpr float RiseRate=1.22f;
    constexpr float RiseStretch=1.4f;
    constexpr float Inlet=108.f;
    constexpr float VotiveReach=1000.f;
    constexpr float VotiveTrace=1160.f;
    inline double SpringX(double X){return X<=Inlet?X:Inlet+(X-Inlet)*RiseStretch;}
    constexpr float WardLife=5.f;
    constexpr float WardCooldown=10.f;
    constexpr float WardBreakShatterSec=.26f;
    constexpr float BurstRange=1100.f;
    constexpr float BurstLead=.13f;
    constexpr float BurstTravel=1.05f;
    constexpr float BurstFade=.28f;
    constexpr int32 BurstSectors=48;
    inline float WaveProgress(float Age){return FMath::Clamp((Age-BurstLead)/BurstTravel,0.f,1.f);}
    constexpr float PressureRange=300.f;
    constexpr double PressureWindow=1.6;
    constexpr float WardRadius=116.f;
    constexpr float WardHeight=136.f;
    inline FVector WardAxes(){return FVector(WardRadius,WardRadius,WardHeight);}
}
