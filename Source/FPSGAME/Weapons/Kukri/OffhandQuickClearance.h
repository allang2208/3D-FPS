#pragma once
#include "CoreMinimal.h"

// Main-hand clearance only. Blade poses, contact times and damage keep their
// existing source clocks. Camera axes: +X forward, +Y right, +Z up, centimetres.
namespace OffhandQuickClearance
{
    struct FKey {float T;FVector Offset,Angles;}; // Angles: pitch, yaw, roll, degrees.
    struct FPose {FVector Offset=FVector::ZeroVector,Angles=FVector::ZeroVector;};

    // Leave the crossed axe first, follow the descending arm, then keep height
    // while the left fist crosses home. Lower the gun last, inside the action.
    inline const FKey Chop[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.045f, FVector(-.5,4.5,1.4),FVector(.7,1.5,-1.5)},
        {.13f,  FVector(-2.2,17,5.5),FVector(3,7,-7)},
        {.26f,  FVector(-3.6,22,8),FVector(4.5,10,-10)},
        {.39f,  FVector(-3.8,19,9),FVector(3.8,9,-8)},
        {.58f,  FVector(-3,14,9.5),FVector(2.8,6.5,-5.5)},
        {.77f,  FVector(-1.9,10,9),FVector(1.8,4,-3.5)},
        {.89f,  FVector(-.8,5,5),FVector(.7,1.8,-1.5)},
        {1.f,   FVector::ZeroVector,FVector::ZeroVector}
    };
    inline const FKey Thrust[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.10f,  FVector(-1.2,7,3),FVector(1.5,3,-3)},
        {.22f,  FVector(-3.8,18,7),FVector(3.5,9,-10)},
        {.38f,  FVector(-4.8,21,8.5),FVector(4,12,-13)},
        {.49f,  FVector(-4.5,20,8),FVector(3.2,11,-11)},
        {.65f,  FVector(-3,14,8.5),FVector(2.3,7,-6)},
        {.82f,  FVector(-1.1,5,4),FVector(.8,2.5,-2)},
        {1.f,   FVector::ZeroVector,FVector::ZeroVector}
    };
    // R12 Lightning-fast straight-elbow buckler punch + 211 ms apex hold (0.46 s):
    // early right-flank clearance before 44 ms coil (T=0.096), held rock-solid across 84 ms impact & 211 ms hold (T=0.183..0.64),
    // crisp C1 return to zero during 165 ms recovery (T=0.64..1.0).
    inline const FKey ShieldBash[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.04f,  FVector(-2.8,17.0,-3.6),FVector(-3.8,13.5,16.5)},
        {.10f,  FVector(-6.5,26.8,-7.8),FVector(-7.0,21.8,27.8)},
        {.19f,  FVector(-7.2,28.5,-8.6),FVector(-7.8,23.0,29.0)},
        {.64f,  FVector(-6.8,27.2,-8.0),FVector(-7.0,21.5,27.0)},
        {.82f,  FVector(-3.5,14.8,-4.2),FVector(-3.8,11.8,14.5)},
        {.93f,  FVector(-.8,3.8,-1.0),FVector(-.9,3.0,3.5)},
        {1.f,   FVector::ZeroVector,FVector::ZeroVector}
    };
    // Shield Slam V2 (0.54 s R12-grade fast outward left-arm sweep):
    // rapid early right-downward main-hand clearance before 72 ms cross-chest coil (T=0.133),
    // stays clear across 74 ms explosive sweep & 212 ms commanding hold (T=0.133..0.663), crisp C1 return.
    inline const FKey ShieldSlam[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.04f,  FVector(-4.5,22.0,-5.6),FVector(-5.5,17.2,21.0)},
        {.11f,  FVector(-8.6,31.8,-10.2),FVector(-9.5,25.6,32.6)},
        {.27f,  FVector(-8.0,30.0,-9.6),FVector(-8.8,24.2,30.8)},
        {.66f,  FVector(-6.2,23.5,-7.2),FVector(-6.5,18.5,23.5)},
        {.84f,  FVector(-2.4,10.5,-3.0),FVector(-2.6,8.4,10.2)},
        {.94f,  FVector(-.5,2.4,-.7),FVector(-.6,2.0,2.4)},
        {1.f,   FVector::ZeroVector,FVector::ZeroVector}
    };
    // Shield Charge V4 (0.90 s prepared guard-brace + linearly accelerating bull-rush):
    // smoothly tucks right-hand weapon out during 0.00-0.145 s prep raise (T=0.161), holds rock-solid across
    // coiled brace lock & linearly accelerating rush (T=0.161..0.689), smooth C1 unwind after brake (T=0.833..1.0).
    inline const FKey ShieldCharge[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.080f, FVector(-4.6,21.0,-5.4),FVector(-5.4,16.5,20.5)},
        {.161f, FVector(-8.6,31.0,-9.6),FVector(-9.5,24.8,31.2)},
        {.222f, FVector(-9.2,32.5,-10.2),FVector(-10.2,26.2,33.0)},
        {.689f, FVector(-9.0,32.0,-10.0),FVector(-10.0,26.0,32.5)},
        {.833f, FVector(-6.6,24.8,-7.6),FVector(-7.2,19.8,24.8)},
        {.925f, FVector(-2.4,10.4,-3.0),FVector(-2.6,8.2,10.2)},
        {1.f,   FVector::ZeroVector,FVector::ZeroVector}
    };

    inline double Tangent(double Before,double Value,double After,double H0,double H1)
    {
        const double A=(Value-Before)/H0,B=(After-Value)/H1;
        if(A*B<=0.)return 0.;
        const double W0=2.*H1+H0,W1=H1+2.*H0;
        return (W0+W1)/(W0/A+W1/B);
    }

    template<int32 N> inline FPose SampleKeys(const FKey (&Keys)[N],float Time)
    {
        const float T=FMath::Clamp(Time,0.f,1.f);
        int32 I=0;while(I<N-2&&T>Keys[I+1].T)++I;
        const double Span=Keys[I+1].T-Keys[I].T;
        const float U=float((T-Keys[I].T)/Span);
        const auto Curve=[&](bool Rotation)
        {
            const auto Value=[&](int32 K){return Rotation?Keys[K].Angles:Keys[K].Offset;};
            FVector Result;
            for(int32 Axis=0;Axis<3;++Axis)
            {
                const double A=Value(I)[Axis],B=Value(I+1)[Axis];
                const double DA=I==0?0.:Tangent(Value(I-1)[Axis],A,B,Keys[I].T-Keys[I-1].T,Span);
                const double DB=I+1==N-1?0.:Tangent(A,B,Value(I+2)[Axis],Span,Keys[I+2].T-Keys[I+1].T);
                Result[Axis]=FMath::CubicInterp(A,DA*Span,B,DB*Span,U);
            }
            return Result;
        };
        // Shared tangents through knots: no stop/restart at every key and no
        // overshooting the authored clearance. End velocity is exactly zero.
        return {Curve(false),Curve(true)};
    }

    inline FPose Sample(float Progress,bool Hatchet)
    {return Hatchet?SampleKeys(Chop,Progress):SampleKeys(Thrust,Progress);}

    inline FTransform PistolFrame(const FTransform& Carry,float Progress,bool Hatchet)
    {
        const auto Pose=Sample(Progress,Hatchet);
        const FQuat Turn=FRotator(Pose.Angles.X,Pose.Angles.Y,Pose.Angles.Z).Quaternion();
        // The accepted donor palm, not the camera origin, is the cant pivot.
        const FVector Pivot(21.894,8.746,-10.291);
        return FTransform((Turn*Carry.GetRotation()).GetNormalized(),
            Pivot+Turn.RotateVector(Carry.GetLocation()-Pivot)+Pose.Offset);
    }

    inline FPose Staff(float Progress,bool Hatchet)
    {
        auto Pose=Sample(Progress,Hatchet);
        Pose.Offset*=FVector(1.15,.85,-.80);
        Pose.Angles*=FVector(.35,.30,1.5);
        return Pose;
    }

    inline FPose SampleShieldBash(float Progress,float Scale=1.f)
    {
        auto Pose=SampleKeys(ShieldBash,Progress);
        Pose.Offset*=Scale;
        Pose.Angles*=Scale;
        return Pose;
    }

    inline FPose SampleShieldSlam(float Progress,float Scale=1.f)
    {
        auto Pose=SampleKeys(ShieldSlam,Progress);
        Pose.Offset*=Scale;
        Pose.Angles*=Scale;
        return Pose;
    }

    inline FPose SampleShieldCharge(float Progress,float Scale=1.f)
    {
        auto Pose=SampleKeys(ShieldCharge,Progress);
        Pose.Offset*=Scale;
        Pose.Angles*=Scale;
        return Pose;
    }

    // Shield Guard main-hand clearance: smoothly tucks right-hand Kukri/Hatchet/Staff/Torch/Fist out to the
    // right flank (~8.3 cm 3D clearance outside the 52.5 cm buckler rim in GuardHold & ~11.5 cm in GuardHit)
    // while keeping the weapon poised in the lower-right frame for crisp counter-readiness.
    inline const FPose ShieldGuardPose{ FVector(-5.5, 20.0, -5.2), FVector(-4.8, 17.5, 21.0) };

    inline FPose SampleShieldGuard(float Weight)
    {
        const float W = FMath::Clamp(Weight, 0.f, 1.f);
        return { ShieldGuardPose.Offset * W, ShieldGuardPose.Angles * W };
    }

    inline FPose ScalePose(const FPose& Base,const FVector& OffsetScale,const FVector& AngleScale)
    {
        return {Base.Offset*OffsetScale,Base.Angles*AngleScale};
    }

    inline FTransform PivotTransform(const FPose& Pose,const FVector& Pivot)
    {
        const FQuat Turn=FRotator(Pose.Angles.X,Pose.Angles.Y,Pose.Angles.Z).Quaternion();
        return FTransform(Turn,Pivot-Turn.RotateVector(Pivot)+Pose.Offset);
    }

    inline FPose ShieldBashKukri(const FPose& Base)     {return Base;}
    inline FPose ShieldBashStaff(const FPose& Base)     {return ScalePose(Base,FVector(.85,.85,.72),FVector(.50,.50,1.00));}
    inline FPose ShieldBashPistol(const FPose& Base)    {return ScalePose(Base,FVector(.85,1.05,.45),FVector(.55,.85,.85));}
    inline FPose ShieldBashSpellbook(const FPose& Base) {return ScalePose(Base,FVector(.85,.90,.75),FVector(.55,.75,.85));}
    inline FPose ShieldBashUnarmed(const FPose& Base)   {return ScalePose(Base,FVector(.75,.75,.65),FVector(.50,.65,.70));}

    inline const FVector ShieldBashKukriPivot(28.0,20.0,-20.0);
    inline const FVector ShieldBashPistolPivot(21.894,8.746,-10.291);
    inline const FVector ShieldBashSpellbookPivot(34.0,17.0,-18.0);
    inline const FVector ShieldBashUnarmedPivot(28.0,17.0,-17.0);
}
