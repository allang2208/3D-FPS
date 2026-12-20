#pragma once
#include "ShadowVeilGeometry.h"
#include "ShadowSutureGeometry.h"

// Shared, unit-explicit contact math, independent of render or net frequency.
namespace ShadowContact
{
constexpr double BoundaryCm=1.e-4;
constexpr float ShotFrame=37.f/60.f;
constexpr float ShotDuration=96.f/60.f;
constexpr float ShotCooldown=2.4f;
constexpr float ShotDamage=20.f;
constexpr float ShotRadius=145.f;
constexpr float ShotReach=1650.f;
inline double Fraction(double Start,double Finish,double Sample)
{
    return Finish<=Start?1.:ShadowDial::Clamp01((Sample-Start)/(Finish-Start));
}
inline bool InEye(double DistanceSquaredCm,double HeightCm)
{
    return DistanceSquaredCm<=ShadowDial::Sq(ShadowDial::EyeRadius*100.+BoundaryCm)&&std::abs(HeightCm)<=56.;
}
inline bool InAnnulus(double RadiusCm,double HeightCm)
{
    return RadiusCm>=ShadowDial::Inner*100.-BoundaryCm&&RadiusCm<=ShadowDial::Outer*100.+BoundaryCm&&HeightCm>=-50.&&HeightCm<=70.;
}
inline bool CanPull(ShadowDial::Stitch Stage,bool Unobstructed,double Age)
{
    return Stage==ShadowDial::Stitch::Caught&&Unobstructed&&Age>=ShadowDial::PullTime;
}
inline bool Crossed(double From,double To,double& Alpha)
{
    if((From>0.&&To>0.)||(From<0.&&To<0.))return false;
    Alpha=std::abs(From-To)>.0001?ShadowDial::Clamp01(From/(From-To)):0.;
    return true;
}
inline float FireDamage(float Base,float Distance,float Radius)
{
    return Base*(1.f-.5f*float(ShadowDial::Clamp01(Distance/(Radius>0.f?Radius:1.f))));
}
inline bool TakeCue(unsigned int& Played,int Slot,double Now,double At)
{
    const unsigned int Bit=1u<<Slot;
    if((Played&Bit)||Now<At)return false;
    Played|=Bit;
    return true;
}
}
