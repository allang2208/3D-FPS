#pragma once

#include "CoreMinimal.h"

// The R5 take is packed at 60 Hz, sharing the two boundary samples.
// Each local viewmodel owns its playback state, including the lone left rig.
struct FPistolTacticalSprint
{
    static constexpr float Hz = 60.f;
    static constexpr float LoopStart = 46.f / Hz;
    static constexpr float ExitStart = 168.f / Hz;
    static constexpr float End = 216.f / Hz;
    static FString Asset(const FString& Definition, bool bLeft, bool bEmpty);

    enum class EPhase : uint8 { Rest, Lift, Running, Lower, Retract };
    EPhase Phase = EPhase::Rest;
    float Time = 0.f;
    float Weight = 0.f;
    float PreviousTime = 0.f;
    float PreviousWeight = 0.f;
    float Transition = 0.f;
    bool bMirrored = false;
    bool bCameraBaked = false;
    bool bOwnsChannel = false;
    // Per-viewmodel clock for a separately equipped knife, axe or book.
    // The arm transfer outlives the sprint input while the gun is lowering.
    bool bMixed = false;
    float MixedSeconds = 0.f, MixedTravel = 0.f, MixedVelocity = 0.f;
    float MixedRate = 1.f;
    float MixedWeight() const { return FMath::SmoothStep(0.f,1.f,MixedTravel); }
    void AdvanceMixed(float Delta,bool bUseTake,bool bRunning,bool bInterrupted);
    void Advance(float Delta, bool bEligible, bool bRunning, bool bInterrupted);
    FQuat Camera(float Gain) const;
};
