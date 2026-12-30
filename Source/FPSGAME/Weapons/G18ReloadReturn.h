#pragma once
#include "CoreMinimal.h"
#include "G18WeaponAssets.h"

namespace G18ReloadReturn
{
    // Use the clip's own contact clock for standard, extended, drum and dry
    // takes. Preserve seat and slide events even with reload-speed modifiers.
    inline float Weight(float Time,float Length,bool Empty)
    {
        const auto Stages=G18WeaponAssets::Contacts(Empty,Length).Stages;
        const float LastContact=FMath::Min(Length,FMath::Max(Stages.Insert,Stages.Ready));
        const float Tail=Length>2.8f?.40f:Length>2.35f?.35f:.30f;
        const float Start=FMath::Max(LastContact+.016f,Length-Tail);
        const float End=Length-FMath::Min(.028f,FMath::Max(0.f,Length-Start)*.12f);
        const float S=FMath::Clamp((Time-Start)/FMath::Max(.001f,End-Start),0.f,1.f);
        return 1.f-S*S*S*(10.f+S*(-15.f+6.f*S));
    }
}
