#pragma once

#include "CoreMinimal.h"

// Local presentation only. Each rig owns its action fade. The character owns
// the shared vertical velocity, liftoff detection and paired-pistol spring.
struct FPistolAirCarry
{
    float HandWeight=0.f;
    void AdvanceX13(float Delta,bool Falling,bool UpwardLaunch,bool Grounded,float Impact);
    FTransform X13Transform(float Weight,bool Mirror,const FVector& MeshScale) const;

private:
    enum class EPhase : uint8 { Rest, Launch, Falling, Land };
    EPhase Phase=EPhase::Rest;
    float Age=0.f;
    float BlendAge=0.f;
    float LandingGain=1.f;
    FVector Displacement=FVector::ZeroVector;
    FVector RotationVector=FVector::ZeroVector;
    FVector EntryDisplacement=FVector::ZeroVector;
    FVector EntryRotation=FVector::ZeroVector;
};
