#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimSequenceBase.h"

/**
 * Authored one-handed kukri / tactical hatchet guard clip contract (SourceAssets/KukriGuard20261127).
 * Single-hand clips also drive lone offhand left blades via UKukriArmsMeshComponent::bMirrorRightToLeft.
 */
namespace KukriGuardMotion
{
    inline constexpr float HoldStartSeconds=.20f;
    inline constexpr float BreathSeconds=1.80f;
    inline constexpr float HitSeconds=.317f;
    inline constexpr float DualHitSeconds=.342f;
    inline constexpr float BreakSeconds=1.50f;

    inline const FName SingleGuard(TEXT("Guard"));
    inline const FName SingleGuardHit(TEXT("GuardHit"));
    inline const FName SingleGuardBreak(TEXT("GuardBreak"));
    inline const FName DualGuard(TEXT("DualGuard"));
    inline const FName DualGuardHit(TEXT("DualGuardHit"));
    inline const FName DualGuardBreak(TEXT("DualGuardBreak"));

    inline bool IsBreathingClip(const UAnimSequenceBase* Clip)
    {
        return Clip && Clip->GetPlayLength()>=HoldStartSeconds+BreathSeconds-.02f;
    }

    inline float HoldStart(const UAnimSequenceBase* Clip)
    {
        return Clip ? FMath::Min(Clip->GetPlayLength(),HoldStartSeconds) : HoldStartSeconds;
    }

    inline float AdvanceView(const UAnimSequenceBase* Clip,float Time,float Delta,float Speed)
    {
        const float Hold=HoldStart(Clip);
        if(!IsBreathingClip(Clip))return FMath::Min(Hold,Time+Delta*Speed);
        Time+=Time<Hold?Delta*Speed:Delta;
        const float Length=Clip->GetPlayLength();
        while(Time>=Length)Time-=BreathSeconds;
        return Time;
    }
}
