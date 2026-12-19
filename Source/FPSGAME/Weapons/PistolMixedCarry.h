#pragma once
#include "CoreMinimal.h"

namespace PistolMixedCarry
{
    inline constexpr const TCHAR* ViperLeft=TEXT("/Game/Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l");

    // Camera centimetres. Keep the pre-existing crossed blade stance but
    // move it below the sightline, with less roll for the current pistol rigs.
    inline FTransform BladeHip()
    {
        return FTransform(FQuat(FVector::ForwardVector,FMath::DegreesToRadians(10.)),FVector(2.,-1.8,3.1));
    }
    inline FVector PrimarySprint(float Sprint,float Aim,bool bBlade,bool bBook,bool bShield)
    {
        const float T=FMath::Clamp(Sprint,0.f,1.f)*(1.f-Aim);
        const float Out=bBlade?3.4f:bBook?7.2f:bShield?5.3f:5.f;
        return FVector(0.,Out,1.1)*T;
    }
    enum class EPrimary : uint8 { None, Kukri, Dagger, Hatchet, Staff, Torch };

    // Camera cm, degrees. The offhand always moves as a single grip assembly.
    struct FClearance
    {
        FVector Idle,Run,Withdraw;
        FRotator Turn;
    };
    inline FClearance ForPrimary(EPrimary Type)
    {
        switch(Type)
        {
        case EPrimary::Hatchet:
            return {FVector(1.,-5.8,-1.25),FVector(.4,-3.6,-.4),FVector(-8.,-22.,-38.),FRotator(-20.,0.,18.)};
        case EPrimary::Kukri:
            return {FVector(.9,-4.6,-1.1),FVector(.5,-3.,-.45),FVector(-7.,-18.,-33.),FRotator(-20.,-3.,15.)};
        case EPrimary::Dagger:
            return {FVector(.7,-3.2,-.85),FVector(.4,-2.6,-.35),FVector(-5.5,-13.,-25.),FRotator(-16.,-3.,11.)};
        case EPrimary::Staff:
            return {FVector(.5,-1.2,-.5),FVector(.5,-2.,-.3),FVector(-2.,-5.,-4.),FRotator(-4.,-2.,2.)};
        case EPrimary::Torch:
            return {FVector(.6,-2.2,-.8),FVector(.4,-2.8,-.55),FVector(-2.8,-6.5,-5.5),FRotator(-5.,-3.,3.)};
        default:
            return {FVector::ZeroVector,FVector::ZeroVector,FVector::ZeroVector,FRotator::ZeroRotator};
        }
    }

    // The character's original springs retain the primary impulses. This
    // companion only accumulates left-hand shots, never shared aim or FOV.
    struct FLeftCamera
    {
        FVector JitterPosition=FVector::ZeroVector,JitterPositionVelocity=FVector::ZeroVector;
        FVector JitterRotation=FVector::ZeroVector,JitterRotationVelocity=FVector::ZeroVector;
        float Pitch=0.f,PitchVelocity=0.f,Yaw=0.f,YawVelocity=0.f,Trauma=0.f;
        float RecoveryRate=1.f;
    };
    inline float Release(float Weight)
    {
        return 1.f-FMath::SmoothStep(0.f,1.f,Weight);
    }
}
