#pragma once
#include "CoreMinimal.h"

// Non-linear C1-smooth monotonic pace clock shared by M870 MW19 & Super90 MW22 R6 speedloaders
// (preserving the original 60 Hz authored animations on disk untouched).
//
// Shared 60 Hz source landmarks (identical on loader_normal & loader_empty for both shotguns):
//   f=0..14  : Snap-cant & pouch reach
//   f=14..43 : Draw & align speedloader tube onto receiver loading funnel (f=37..43 throat seek -> dock)
//   f=43..48 : Dock seat & palm-brace preload
//   f=48..63 : Push 7 shells down carrier tube into magazine (atomic commit at f=63)
//   f=63..66 : 3f hard-steel bottom-out hit-stop clunk
//   f=66..74 : Coaxial unseat & wrist-flick physical drop handover (SM_M870_Speedloader_Dropped)
//   f=74..End: Return to forend / pump rack (M870) / bolt slap (Super90)
//
// Pacing profile (exact total duration preserved; identity 1.00x for Pace >= f=66):
//   - Align phase (src 14..43, 29f=483ms) expands to 39.5f=658ms (avg 0.73x, trough 0.54x at throat align)
//   - Brace phase (src 43..48,  5f= 83ms) ramps smoothly 0.80x -> 1.55x across 4.0f=67ms
//   - Push  phase (src 48..63, 15f=250ms) accelerates explosively to 7.5f=125ms (avg 2.00x, peak 2.23x)
//   - Post-clunk  (src >= 66) runs at exact 1.00x so drop handover & pump/bolt cycle keep 1:1 physics.
// Shared across 1P pose, speedloader props, baked/contact camera, 1P/3P audio, and Dedicated Server authority.
namespace Super90LoaderPushTiming
{
inline constexpr float ExtraDuration = 0.f;
inline constexpr float WarpEndFrame  = 66.f;

inline float PaceToSourceTime(float PaceTime)
{
    if (PaceTime <= 0.f) return 0.f;
    const float Frame = PaceTime * 60.f;
    if (Frame >= WarpEndFrame) return PaceTime;
    struct FKnot { float Pace; float Source; float Slope; };
    static constexpr FKnot Knots[] = {
        {  0.0f,  0.0f, 1.12f },
        { 12.5f, 14.0f, 1.02f },
        { 25.0f, 25.0f, 0.75f },
        { 42.5f, 36.5f, 0.54f },
        { 52.0f, 43.0f, 0.80f },
        { 56.0f, 48.0f, 1.55f },
        { 60.5f, 57.2f, 2.18f },
        { 63.5f, 63.0f, 1.22f },
        { 66.0f, 66.0f, 1.00f },
    };
    for (int32 I = 1; I < UE_ARRAY_COUNT(Knots); ++I)
    {
        const FKnot& A = Knots[I - 1];
        const FKnot& B = Knots[I];
        if (Frame > B.Pace) continue;
        const float Span = B.Pace - A.Pace;
        const float T = (Frame - A.Pace) / Span;
        const float T2 = T * T, T3 = T2 * T;
        return ((2.f * T3 - 3.f * T2 + 1.f) * A.Source
            + (T3 - 2.f * T2 + T) * Span * A.Slope
            + (-2.f * T3 + 3.f * T2) * B.Source
            + (T3 - T2) * Span * B.Slope) / 60.f;
    }
    return PaceTime;
}

inline float SourceToPaceTime(float SourceTime)
{
    if (SourceTime <= 0.f) return 0.f;
    const float WarpEndSeconds = WarpEndFrame / 60.f;
    if (SourceTime >= WarpEndSeconds) return SourceTime;
    float Low = 0.f, High = WarpEndSeconds;
    for (int32 Iter = 0; Iter < 22; ++Iter)
    {
        const float Mid = 0.5f * (Low + High);
        if (PaceToSourceTime(Mid) < SourceTime) Low = Mid;
        else High = Mid;
    }
    return 0.5f * (Low + High);
}

inline float SourceTime(float PaceTime)
{
    return PaceToSourceTime(PaceTime);
}
}
