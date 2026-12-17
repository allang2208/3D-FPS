#pragma once
#include "CoreMinimal.h"

// Visual beats sampled on the same source clock as the hand animation.
// This layer has no integrator and never writes controller or gameplay state.
namespace RoseLinePresentation
{
    struct FSample
    {
        FVector ModelShift=FVector::ZeroVector;
        FRotator ModelTurn=FRotator::ZeroRotator;
        FVector EyeShift=FVector::ZeroVector;
        FRotator EyeTurn=FRotator::ZeroRotator;
        float FOV=0.f;
    };

    inline bool Evaluate(float Seconds,float ADS,FSample& Out)
    {
        const float F=Seconds*60.f;
        if(F<=131.f || F>=173.f || ADS>=1.f)return false;
        const float Strength=1.f-FMath::SmoothStep(0.f,1.f,ADS);
        auto Beat=[F,Strength](float Begin,float Apex,float End)
        {
            return Strength*FMath::SmoothStep(Begin,Apex,F)*(1.f-FMath::SmoothStep(Apex,End,F));
        };
        const float Set=Beat(131.f,138.5f,144.5f);
        const float Take=Beat(137.5f,140.f,143.5f);
        const float Drive=Beat(140.f,150.f,157.5f);
        const float Stop=Beat(149.25f,152.f,155.75f);
        const float Return=Beat(155.f,159.5f,163.5f);
        const float Settle=Beat(160.f,164.f,173.f);
        const float Weight=Drive+.38f*Take+1.05f*Stop-.94f*Return+.28f*Settle;
        const float Snap=.38f*Take+Stop-.83f*Return+.21f*Settle;
        Out.ModelShift=FVector(.40f*Set-.92f*Weight,.29f*Set-.41f*Weight,.22f*Set-.56f*Weight);
        Out.ModelTurn=FRotator(.48f*Set-.86f*Weight,-.42f*Set+.74f*Weight,1.05f*Set-1.56f*Weight-.29f*Snap);
        // Camera uses the character's existing motion and shake gains.
        Out.EyeShift=FVector(-.64f*Snap,.22f*Snap,-.34f*Snap);
        Out.EyeTurn=FRotator(.32f*Set-.61f*Drive-1.74f*Snap,.58f*Snap,-.34f*Set+.71f*Drive+1.21f*Snap);
        Out.FOV=-.72f*Drive-.91f*Snap;
        return true;
    }

    inline void ApplyModel(const FSample& Pose,FVector& Location,FQuat& Rotation)
    {
        const FQuat Q=Pose.ModelTurn.Quaternion();
        const FVector Pivot(29.,0.,-10.);
        Location=Pivot+Q.RotateVector(Location-Pivot)+Pose.ModelShift;
        Rotation=(Q*Rotation).GetNormalized();
    }
}
