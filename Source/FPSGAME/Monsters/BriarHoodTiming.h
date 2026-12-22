#pragma once
#include "CoreMinimal.h"
#include "MonsterCombatTuning.h"

namespace BriarTiming
{
    // Zero-based R6 samples (AttackClip 64f / AttackFlurry 128f; AttackRush unchanged from R5).
    inline constexpr float Hz=60.f;
    inline constexpr int32 Clip=24;
    inline constexpr int32 Cuts[]={22,34,52,64,89};
    inline constexpr int32 Drive=32, Brake=86, Stop=105;
    inline constexpr float Travel=528.f;
    inline constexpr float Base=MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange);
    inline constexpr float Start=Base-10.f;
    inline constexpr float Reach=Base+30.f;
    inline constexpr float RushReach=200.f;
    // A swept stop keeps the authored recovery but skips the unused running distance.
    inline float RushSample(float Age,float StoppedAt)
    {
        if(StoppedAt<0.f||Age<StoppedAt)return Age;
        const float Skip=FMath::Max(0.f,Stop/Hz-StoppedAt-.16f);
        const float Blend=FMath::Clamp((Age-StoppedAt)/.16f,0.f,1.f);
        return Age+Skip*Blend*Blend*(3.f-2.f*Blend);
    }
    inline float Distance(float Frame)
    {
        // Analytic integral of the R5 launch and braking ramps (beats_r5.profile).
        const float X=FMath::Clamp(Frame-float(Drive),0.f,73.f);
        auto Integral=[](float T){return T*T*T*(1.f-.5f*T);};
        const float Phase=X<14.f?14.f*Integral(X/14.f):
            (X>54.f?56.5f-19.f*Integral((73.f-X)/19.f):X-7.f);
        return Travel*Phase/56.5f;
    }
}
