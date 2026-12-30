#pragma once
#include "CoreMinimal.h"
#include "MonsterCombatTuning.h"
#include "GrizzlyTravel.h"

// Gameplay centimetres. The raw R6 clips/physics assets remain at their authoring scale.
namespace GrizzlyTuning
{
    inline constexpr float Size=2.f;
    inline constexpr float BodyRadius=124.f, HalfHeight=150.f;
    inline constexpr float NavRadius=125.f, NavHeight=300.f; // existing SpiralPillarM14 profile
    inline constexpr float RunSpeed=515.f*Size, ReturnSpeed=225.f*Size;
    inline constexpr float ForeOffset=185.f, ForeRadius=175.f;
    inline constexpr float Guard=ForeOffset+ForeRadius;
    // Keep the bear's own approach wide. A player stepping in can actually
    // reach the idle muzzle, still outside the furthest strike pose (287 cm).
    inline constexpr float BodyOffset=150.f, SnoutRadius=155.f;
    inline constexpr float BodyFront=BodyOffset+SnoutRadius;
    inline constexpr float PlayerRadius=42.f;
    inline constexpr float BrakePad=44.f;
    inline constexpr float ReadMargin=64.f;
    inline constexpr float StandOff=Guard+PlayerRadius+BrakePad;
    inline constexpr float Entry=MonsterCombatTuning::AttackDistance(MonsterCombatTuning::UnarmedMeleeRange)*Size;
    inline constexpr float HitPadding=40.f;
    inline constexpr float ClawRate=1.12f;
    inline constexpr float PounceRate=3.f, Takeoff=112.f, ImpactKey=140.f;
    inline constexpr float PounceMin=430.f*Size, PounceMax=740.f*Size*2.5f;
    inline constexpr float PawForward=87.f*Size;
    inline constexpr float LeapStep=8.f; // 4.8 m/s at 60 Hz; 14.4 m/s at 180 authored keys/s
    inline constexpr float Flight=GrizzlyTravel::Pounce[140]-GrizzlyTravel::Pounce[112];
    inline constexpr float RunUp=GrizzlyTravel::Pounce[112];
    inline constexpr float TravelMax=GrizzlyTravel::Pounce[206];
    template<int N>
    inline float Sample(const float (&Track)[N],float Frame)
    {
        const float K=FMath::Clamp(Frame,0.f,float(N-1));
        const int32 I=FMath::Min(FMath::FloorToInt(K),N-2);
        return FMath::Lerp(Track[I],Track[I+1],K-I);
    }

    // Extra ground distance is covered by the run gait. Once the paws
    // leave the ground, stretch time and displacement together, keeping
    // the 14.4 m/s take-off speed and the original landing and recovery.
    inline constexpr float AirMax=2.5f;
    inline constexpr float RushSpeed=1620.f;
    inline constexpr float Handoff=1440.f;
    inline constexpr float Recovery=TravelMax-GrizzlyTravel::Pounce[140];
    inline constexpr float FirstRunKey=27.f;
    inline constexpr float ReserveRun=145.f;
    inline constexpr float MaxRun=(Takeoff-31.f)*LeapStep;
    inline float AirScale(float Room)
    {
        return FMath::Clamp((Room-ReserveRun-Recovery)/Flight,1.f,AirMax);
    }
    inline float RunAdjustment(float Room,float Scale)
    {
        return FMath::Clamp(Room-Recovery-Flight*Scale,ReserveRun,MaxRun)-RunUp;
    }
    inline float PounceAt(float Frame,float Extra,float Scale)
    {
        const float Raw=Sample(GrizzlyTravel::Pounce,Frame);
        if(Frame>=Takeoff)
            return Raw+Extra+FMath::Clamp(Raw-RunUp,0.f,Flight)*(Scale-1.f);
        if(Extra<=0.f)return Raw*(1.f+Extra/RunUp);
        const float K=FMath::Max(0.f,Frame-FirstRunKey);
        const float Ramp=K<8.f?K*K/16.f:K-4.f;
        return Raw+Extra*FMath::Max(0.f,Ramp*LeapStep-Raw)/(MaxRun-RunUp);
    }
    inline float ClipTime(float Time,float Scale)
    {
        const float Over=FMath::Clamp(Time-Takeoff/60.f,0.f,(ImpactKey-Takeoff)*Scale/60.f);
        return Time-Over*(1.f-1.f/Scale);
    }
    inline float ImpactSeconds(float Scale)
    {
        return (Takeoff+(ImpactKey-Takeoff)*Scale)/(60.f*PounceRate);
    }
    inline float PursuitSpeed(float Key,bool Combo)
    {
        // Velocity in cm/s. Accelerate into the weight shift, then plant
        // before contact. No chasing during recovery or between beats.
        auto Window=[Key](float From,float To)
        {
            return FMath::SmoothStep(From,From+5.f,Key)*(1.f-FMath::SmoothStep(To-4.f,To,Key));
        };
        if(!Combo)return 565.f*Window(6.f,47.f);
        return 570.f*Window(4.f,36.f)+600.f*Window(46.f,82.f)+570.f*Window(95.f,150.f);
    }
}
