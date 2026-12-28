#include "WeaponHandling.h"

namespace
{
void ApplyStabilityScore(FWeaponHandling& R,double Score)
{
    // Compose equipment, stances and temporary buffs in raw points. Apply the
    // transfer function once to that total, never to an already softened score.
    const double Target = FWeaponHandling::NonNegative(Score, R.Stability);
    const double Low = FMath::Min(25., R.BaseStability);
    const double High = FMath::Max(80., R.BaseStability);
    double Severity;
    if (Target < Low)
    {
        // Continue the inverse along its tangent to zero. A very heavy weapon
        // keeps its original shake even when its base score is below 25.
        Severity = 100./Low - 1. + (Low-Target)*100./(Low*Low);
    }
    else if (Target > High)
    {
        // Effective = 100 - gap^2/(gap + Target - High). Evaluate the
        // corresponding severity directly so large bonuses stay positive.
        const double Gap = 100. - High;
        Severity = Gap*Gap / (High*Gap + 100.*(Target-High));
    }
    else
    {
        Severity = 100./Target - 1.;
    }
    // Solve x*x + x = 2*Severity, where x is sqrt(shake amplitude).
    // This equivalent root avoids subtracting near-equal numbers at 100 points.
    const double Root = 4. * Severity / (FMath::Sqrt(1. + 8. * Severity) + 1.);
    R.ShakeIndex = FWeaponHandling::NonNegative(100.*Root*Root,R.ShakeIndex);
    R.ShakeScale = R.ShakeIndex/100.f;
    // Value and slope match at the old hard floor. Keep a positive step
    // for the camera integrator even with an explicitly zero shake channel.
    constexpr double Knee = FWeaponHandling::RecoveryKnee;
    R.RecoveryTimeScale = static_cast<float>(Root>=Knee ? Root :
        FWeaponHandling::MinimumRecoveryTimeScale + .5*Root*Root/Knee);
    R.Stability = static_cast<float>(Target);
}
}

FWeaponHandling FWeaponHandling::FromIndices(double Recoil, double Shake, double StabilityMultiplier)
{
    FWeaponHandling R;
    R.RecoilIndex = NonNegative(Recoil,100.f);
    R.ShakeIndex = NonNegative(Shake,100.f);
    R.RecoilScale = R.RecoilIndex / 100.f;
    R.ShakeScale = R.ShakeIndex / 100.f;
    // Retain the reference calibration (100 shake -> 50 points) and the
    // sqrt relation between amplitude and spring time. Keep the scoring curve
    // continuous down to zero shake; the physical time floor is applied below.
    R.BaseStability = 100. / (1. + .5 * R.ShakeScale + .5 * FMath::Sqrt(double(R.ShakeScale)));
    const double Multiplier = FMath::IsFinite(StabilityMultiplier) ? StabilityMultiplier : 1.;
    R.Stability = static_cast<float>(R.BaseStability);
    ApplyStabilityScore(R,R.BaseStability*Multiplier);
    return R;
}

void FWeaponHandling::MultiplyRecoil(double Multiplier)
{
    RecoilIndex=NonNegative(RecoilIndex*Multiplier,RecoilIndex);
    RecoilScale=RecoilIndex/100.f;
}

FWeaponHandling FWeaponHandling::WithStabilityMultiplier(double Multiplier) const
{
    FWeaponHandling R=*this;
    if(FMath::IsFinite(Multiplier) && Multiplier!=1.)ApplyStabilityScore(R,Stability*Multiplier);
    return R;
}

FWeaponHandling FWeaponHandling::WithStabilityPoints(float AddedPoints) const
{
    FWeaponHandling Result = *this;
    ApplyStabilityScore(Result, Stability + AddedPoints);
    return Result;
}

FVector2D FWeaponHandling::Pattern(int32 ShotIndex)
{
    static const FVector2D Points[] = {
        {.009f, 0.f}, {.012f, -.002f}, {.015f, .0025f},
        {.018f, -.0015f}, {.020f, .003f}, {.022f, -.002f},
        {.024f, .002f}, {.026f, -.001f}, {.028f, .0005f}
    };
    return Points[FMath::Clamp(ShotIndex, 0, PatternCount - 1)];
}

float FWeaponHandling::FirstShotDegrees() const
{ return FMath::RadiansToDegrees(Pattern(0).X) * ReferenceBallisticScale * RecoilScale; }
float FWeaponHandling::MaxVerticalDegrees() const
{ return FMath::RadiansToDegrees(Pattern(PatternCount - 1).X) * ReferenceBallisticScale * RecoilScale; }
float FWeaponHandling::ADSRecoveryMilliseconds() const
{ return ShakeScale>0.f ? 2000.f * FMath::Loge(10.f) / (CameraDamping + CameraADSDamping) * RecoveryTimeScale : 0.f; }

float FWeaponHandling::ADSHorizontalDegrees(int32 ShotIndex) const
{
    // Repeatable lateral recoil, not random projectile spread. Positive yaw is right.
    static constexpr float Degrees[]={.18f,.24f,-.30f,-.36f,.42f,.48f,-.54f,-.60f,.60f};
    return Degrees[FMath::Max(0,ShotIndex)%UE_ARRAY_COUNT(Degrees)]*RecoilScale*HorizontalRecoilScale;
}
float FWeaponHandling::MaxHorizontalDegrees() const
{
    float Result=0.f;
    for(int32 I=0;I<PatternCount;++I)Result=FMath::Max(Result,FMath::Abs(ADSHorizontalDegrees(I)));
    return Result;
}
