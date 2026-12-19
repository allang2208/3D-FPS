#pragma once
#include "CoreMinimal.h"
#include "OffhandQuickClearance.h"
#include "OffhandQuickTransition.h"
#include "HatchetChopRhythm.h"

// Camera centimetres, authored seconds. Only for a right pistol and a reversed
// left blade. The staff and hatchet use separate motion and impact paths.
namespace PistolBladePresentation
{
    namespace Q = OffhandQuickTransition;
    namespace K = OffhandKukriPose;
    namespace S = OffhandKukriStrike;
    using FKey = OffhandQuickClearance::FKey;

    inline FTransform Carry(bool bNative)
    {
        // The N9, Viper and DE already bake the hip translation into their idle.
        if(!bNative)return K::HipFraming;
        return FTransform(FRotator(.85,-2.,-17.5).Quaternion(),FVector(-1.2,1.1,.3));
    }

    // Offset of the crossed wrist relative to the animator's original target.
    // There is no second independent ADS clock. The sights own the right wrist.
    inline FVector Support(float Aim,bool bShort)
    {
        return FMath::Lerp(bShort?FVector(-1.05,-.45,-.45):FVector(-.65,-.20,-.85),
                           bShort?FVector(.35,-.30,.35):FVector(.10,.05,.08),Aim);
    }

    // Sweep out to camera right with the muzzle pointing inward, dip under
    // the left forearm, then lead the return with the barrel. Angles are
    // pitch/yaw/roll *about the right wrist*, not about the camera origin.
    inline const FKey Gun[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.045f, FVector(-.9,3.1,-1.6), FVector(-4,-9,-9)},
        {.100f, FVector(-3.6,16,-5.5), FVector(-6,-35,-23)},
        {.142f, FVector(-5.1,24,-11),  FVector(-10,-46,-29)},
        {.195f, FVector(-6.0,25,-28),  FVector(-25,-34,-19)},
        {.273f, FVector(-6.4,23,-34),  FVector(-29,-24,-13)},
        {.342f, FVector(-6.0,19,-33),  FVector(-16,-21,-9)},
        {.388f, FVector(-5.5,16,-31),  FVector(1,-24,-8)},
        {.433f, FVector(-4.4,12,-24),  FVector(11,-20,-6)},
        {.478f, FVector(-2.2,6.5,-12), FVector(12,-13,-4)},
        {.541f, FVector(.55,-.35,.6),  FVector(1.5,-.6,1.4)},
        {.583f, FVector(.12,-.12,.18), FVector(-.35,.2,.4)},
        {S::Length,FVector::ZeroVector,FVector::ZeroVector}
    };
    // Normalised single-axe timing. The axe has a longer reach and its head
    // crosses centre on the pull-out too, so keep the pistol low past contact.
    inline const FKey AxeGun[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.055f, FVector(-2.0,4.4,-2.2), FVector(-4,-7,-8)},
        {.124f, FVector(-5.2,16,-9),    FVector(-9,-24,-17)},
        {.210f, FVector(-8.0,24,-21),   FVector(-19,-32,-21)},
        {.293f, FVector(-8.8,26,-27),   FVector(-26,-27,-18)},
        {.392f, FVector(-8.1,25,-29),   FVector(-23,-22,-13)},
        {.483f, FVector(-6.7,21,-25),   FVector(-10,-21,-9)},
        {.567f, FVector(-5.0,16,-21),   FVector(3,-18,-7)},
        {.682f, FVector(-2.8,9,-12),    FVector(8,-12,-4)},
        {.784f, FVector(-.8,2.2,-2.7),  FVector(3,-3,-1)},
        {.856f, FVector(.35,-.24,.46),  FVector(.5,.4,1.2)},
        {.939f, FVector(.1,-.08,.08),   FVector(-.15,0,.25)},
        {1.f,   FVector::ZeroVector,FVector::ZeroVector}
    };
    inline OffhandQuickClearance::FPose GunMotion(float T,bool bAxe=false)
    {
        if(bAxe)return OffhandQuickClearance::SampleKeys(AxeGun,T/HatchetChopRhythm::Swing.Length);
        return OffhandQuickClearance::SampleKeys(Gun,FMath::Clamp(T,0.f,S::Length));
    }
    inline FTransform AboutWrist(const FTransform& Base,const OffhandQuickClearance::FPose& M)
    {
        const FQuat Turn=FRotator(M.Angles.X,M.Angles.Y,M.Angles.Z).Quaternion();
        const FVector Pivot(22.8,9.45,-9.4);
        return FTransform((Turn*Base.GetRotation()).GetNormalized(),
            Pivot+Turn.RotateVector(Base.GetLocation()-Pivot)+M.Offset);
    }

    inline FTransform GunFrame(const FTransform& Base,float T,bool bAxe=false)
    {
        return AboutWrist(Base,GunMotion(T,bAxe));
    }

    // Sample in the coordinate frame in which the blade clip was authored.
    // Rotating the modern pistol's native hand with the old throw can displace
    // the knife by a whole hand width. Fit to each live grip only at both ends.
    inline void Blade(float T,const FVector& CarryWrist,bool bShort,FVector& Wrist,
                      FQuat& Rotation,FVector& Shoulder,FVector& Pole,float& Clavicle)
    {
        const float Contact=S::Contacts[0];
        // Let the elbow lead, then accelerate the fist in the last part of
        // the drive. Continuous derivative and unchanged time at each contact.
        const float U=FMath::Clamp((T-.105f)/(Contact-.105f),0.f,1.f);
        const float Load=16.f*U*U*(1.f-U)*(1.f-U);
        const float Time=T-(bShort?.008f:.013f)*Load;
        FTransform Ref;
        Q::SampleStrikePose(Time,Wrist,Rotation,Shoulder,Pole,Ref);
        Clavicle=Q::SampleStrikeClavicle(Time);
        static const FVector Rest(21.894,8.746,-10.291);
        static const FVector Native=K::HipFraming.InverseTransformPosition(Rest);
        Wrist+=Ref.TransformPosition(Native);
        const float Fit=1.f-Q::QuinticRange(0.f,.115f,T)+Q::QuinticRange(.432f,S::Length,T);
        Wrist+=(CarryWrist-Rest+Support(0.f,bShort))*Fit;
        // Short blades ride slightly higher on entry. Move the shoulder and
        // pole together to preserve the elbow bend and the palm's grip.
        const float Drive=Q::QuinticRange(.152f,Contact,T)*(1.f-Q::QuinticRange(.273f,.4f,T));
        const FVector Reach=bShort?FVector(1.4,.15,.55):FVector(.65,0,.20);
        Wrist+=Reach*Drive;
        Shoulder+=Reach*Drive+FVector(.8,-.7,.95)*Load;
        Pole+=Reach*Drive+FVector(1.1,-2.,2.6)*Load;
    }

    // Median of three background tracks in the supplied capture (3-6 s).
    // Location here encodes angular deltas. The second vector carries FOV
    // and a short camera translation. Finish with zero velocity and drift.
    inline const FKey View[]={
        {0.f,   FVector::ZeroVector,FVector::ZeroVector},
        {.033f, FVector(-.06,0,-.38),      FVector(0,-.06,0)},
        {.067f, FVector(-.13,.39,-1.32),   FVector(-.04,-.20,.07)},
        {.100f, FVector(-.03,.94,-2.52),   FVector(-1.35,-.55,.21)},
        {.133f, FVector(-.12,1.72,-3.23),  FVector(-1.52,-.78,.39)},
        {.167f, FVector(-.11,.88,-1.99),   FVector(-1.09,-.33,.42)},
        {.190f, FVector(-.39,-.43,.35),    FVector(.06,.35,.12)},
        {.217f, FVector(-.77,-1.05,1.68),  FVector(1.36,1.32,-.35)},
        {.250f, FVector(-.96,-.97,.8),     FVector(1.07,1.85,-.40)},
        {.283f, FVector(-.94,.21,-1.45),   FVector(-.26,1.30,-.16)},
        {.317f, FVector(-.76,.79,-1.1),    FVector(-1.12,.85,.15)},
        {.350f, FVector(-.73,1,-.1),       FVector(-1.31,.15,.35)},
        {.417f, FVector(-.72,.70,-.93),    FVector(-1,-.52,.23)},
        {.483f, FVector(-.56,.09,-.57),    FVector(-.1,-.24,0)},
        {.533f, FVector(-.39,-.27,-.05),   FVector(-.05,.12,-.09)},
        {.583f, FVector(-.12,-.17,.08),    FVector(0,.04,-.04)},
        {S::Length,FVector::ZeroVector,FVector::ZeroVector}
    };
    inline void Camera(float T,FVector& Position,FRotator& Rotation,float& Fov)
    {
        const auto M=OffhandQuickClearance::SampleKeys(View,FMath::Clamp(T,0.f,S::Length));
        Rotation=FRotator(M.Offset.X,M.Offset.Y,M.Offset.Z);
        Position=FVector(M.Angles.Y,M.Angles.Z,0.);
        Fov=float(M.Angles.X);
    }
}
