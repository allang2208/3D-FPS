#pragma once
#include "CoreMinimal.h"

// Dual pistol quick melee motion contracts:
// 1. Legacy VideoRefV3 (0.80 s) kept intact for fallback / DualPistolQuickCombatRegression.
// 2. Native MW19 1:1 (79f @ 60Hz = 39/30 = 1.300 s, Dual1911_MW19_V9_R2.blend):
//    f0..f12 explosive coil (0.200 s), f12..f16 blistering whip (contact dead-on at f16 = 8/39 = 0.267 s),
//    f16..f32 heavy follow-through (0.533 s), f32..f78 weighted recovery to idle.
namespace DualPistolQuickCombatMotion
{
    constexpr float Duration = .80f;
    constexpr float ReleaseFraction = .04f / Duration;
    constexpr float CockFraction = .10f / Duration;
    constexpr float ContactFraction = .18f / Duration;
    constexpr float FollowFraction = .32f / Duration;
    constexpr float IdleHandoffStart = .70f / Duration;

    constexpr float MW19Duration = 39.f / 30.f;
    constexpr float MW19ReleaseFraction = 2.f / 39.f;
    constexpr float MW19CockFraction = 6.f / 39.f;
    constexpr float MW19ContactFraction = 8.f / 39.f;
    constexpr float MW19FollowFraction = 16.f / 39.f;
    constexpr float MW19IdleHandoffStart = 34.f / 39.f;
    constexpr float MW19CameraScale = .70f;

    inline bool IsMW19Clip(float ClipLength)
    {
        return FMath::IsNearlyEqual(ClipLength, MW19Duration, .02f);
    }

    inline float IdleHandoffFor(float ClipLength)
    {
        return IsMW19Clip(ClipLength) ? MW19IdleHandoffStart : IdleHandoffStart;
    }

    // BeginAction increments the existing serial only for an accepted action.
    // No additional state is needed and rejected inputs cannot switch hands.
    inline int32 StrikingHand(uint32 Serial) { return (Serial & 1u) ? 0 : 1; }

    // Native MW19 c_akimbo_m1911 tag_camera curves (40 samples @ 30Hz = 1.300 s) in UE FRotator(Pitch, Yaw, Roll) deg.
    inline void SampleMW19Camera(float Age, float ClipLength, bool bLeftStrike, FVector& OutLocation, FRotator& OutRotation)
    {
        struct FCamKey { float P, Y, R; };
        static constexpr FCamKey RightKeys[40] = {
            {+0.000f, -0.000f, +0.000f}, {-0.459f, -0.030f, -2.070f}, {-1.173f, +0.587f, -2.299f}, {-1.980f, +2.024f, -2.438f},
            {-2.720f, +3.735f, -2.511f}, {-3.259f, +5.168f, -2.542f}, {-3.469f, +5.767f, -2.547f}, {+0.118f, -7.288f, +3.746f},
            {+0.710f, -2.431f, +1.060f}, {+0.968f, +2.372f, -1.594f}, {-0.903f, -3.027f, +0.952f}, {+0.482f, +0.847f, -0.496f},
            {-0.496f, -1.236f, +0.351f}, {+0.379f, +0.523f, -0.407f}, {+0.026f, +0.285f, -0.094f}, {-0.325f, +0.045f, +0.216f},
            {-0.087f, +0.129f, +0.005f}, {+0.150f, +0.213f, -0.206f}, {+0.112f, +0.157f, -0.137f}, {+0.073f, +0.101f, -0.069f},
            {+0.034f, +0.045f, +0.000f}, {+0.166f, -0.068f, -0.220f}, {+0.296f, -0.183f, -0.439f}, {+0.244f, -0.141f, -0.355f},
            {+0.191f, -0.099f, -0.271f}, {+0.138f, -0.057f, -0.185f}, {+0.085f, -0.016f, -0.100f}, {+0.032f, +0.025f, -0.016f},
            {-0.020f, +0.067f, +0.069f}, {-0.073f, +0.108f, +0.154f}, {-0.045f, +0.070f, +0.378f}, {-0.143f, +0.053f, -0.168f},
            {-0.119f, +0.035f, +0.136f}, {-0.099f, +0.029f, +0.113f}, {-0.079f, +0.023f, +0.091f}, {-0.059f, +0.017f, +0.068f},
            {-0.039f, +0.012f, +0.045f}, {-0.019f, +0.005f, +0.023f}, {+0.000f, -0.000f, +0.000f}, {+0.000f, -0.000f, +0.000f},
        };
        static constexpr FCamKey LeftKeys[40] = {
            {+0.000f, -0.000f, +0.000f}, {-1.256f, -6.234f, +1.542f}, {-3.089f, -6.063f, +3.073f}, {-3.773f, -7.043f, +2.877f},
            {-4.030f, -8.534f, +2.531f}, {-4.133f, -9.368f, +2.143f}, {-2.120f, -1.875f, +1.742f}, {+0.548f, +7.562f, +2.914f},
            {+2.139f, +1.471f, -0.559f}, {-0.814f, +5.035f, +3.207f}, {+1.071f, +0.310f, +0.584f}, {+0.111f, +1.580f, +2.785f},
            {+0.906f, +0.525f, +1.391f}, {+0.498f, +1.083f, +2.080f}, {+0.760f, +0.919f, +1.553f}, {+0.696f, +0.852f, +1.627f},
            {+0.631f, +0.786f, +1.702f}, {+0.551f, +0.801f, +1.542f}, {+0.470f, +0.817f, +1.381f}, {+0.389f, +0.833f, +1.221f},
            {+0.289f, +0.673f, +0.983f}, {+0.188f, +0.513f, +0.744f}, {+0.086f, +0.354f, +0.506f}, {-0.015f, +0.196f, +0.267f},
            {-0.119f, +0.038f, +0.027f}, {-0.162f, -0.035f, -0.069f}, {-0.206f, -0.108f, -0.168f}, {-0.162f, -0.090f, -0.146f},
            {-0.118f, -0.070f, -0.124f}, {-0.073f, -0.052f, -0.101f}, {-0.045f, -0.024f, -0.258f}, {-0.143f, -0.000f, +0.143f},
            {-0.119f, +0.010f, -0.091f}, {-0.102f, +0.009f, -0.078f}, {-0.084f, +0.007f, -0.065f}, {-0.067f, +0.006f, -0.051f},
            {-0.051f, +0.004f, -0.038f}, {-0.034f, +0.003f, -0.025f}, {-0.016f, +0.001f, -0.012f}, {+0.000f, -0.000f, +0.000f},
        };
        const float U = FMath::Clamp(Age / FMath::Max(ClipLength, .001f), 0.f, 1.f);
        const float F = U * 39.f;
        const int32 I0 = FMath::Clamp(FMath::FloorToInt(F), 0, 38);
        const int32 I1 = I0 + 1;
        const float Alpha = F - float(I0);
        const FCamKey* Keys = bLeftStrike ? LeftKeys : RightKeys;
        OutRotation = FRotator(
            FMath::Lerp(Keys[I0].P, Keys[I1].P, Alpha),
            FMath::Lerp(Keys[I0].Y, Keys[I1].Y, Alpha),
            FMath::Lerp(Keys[I0].R, Keys[I1].R, Alpha)) * MW19CameraScale;

        // Subtle physical torso lunge synced to the f6->f8 MW19 whip
        const float Sign = bLeftStrike ? -1.f : 1.f;
        if (U < MW19CockFraction)
        {
            const float K = FMath::SmoothStep(0.f, 1.f, U / MW19CockFraction);
            OutLocation = FVector(-.75f, .55f * Sign, -.20f) * K;
        }
        else if (U < MW19ContactFraction)
        {
            const float K = FMath::SmoothStep(0.f, 1.f, (U - MW19CockFraction) / (MW19ContactFraction - MW19CockFraction));
            OutLocation = FMath::Lerp(FVector(-.75f, .55f * Sign, -.20f), FVector(2.20f, -.85f * Sign, -.45f), K);
        }
        else if (U < MW19FollowFraction)
        {
            const float K = FMath::SmoothStep(0.f, 1.f, (U - MW19ContactFraction) / (MW19FollowFraction - MW19ContactFraction));
            OutLocation = FMath::Lerp(FVector(2.20f, -.85f * Sign, -.45f), FVector(.35f, .25f * Sign, -.15f), K);
        }
        else
        {
            const float W = 1.f - FMath::SmoothStep(0.f, 1.f, (U - MW19FollowFraction) / (MW19IdleHandoffStart - MW19FollowFraction));
            OutLocation = FVector(.35f, .25f * Sign, -.15f) * W;
        }
    }
}
