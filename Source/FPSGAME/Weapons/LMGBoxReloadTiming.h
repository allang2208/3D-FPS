#pragma once
#include "CoreMinimal.h"
#include "Containers/ArrayView.h"

// Non-linear C1-smooth strictly monotonic pace clock for the three belt/box-fed LMG ammo boxes:
//   - QJB-201 (ue_lmg201 + lmg201_cloth_box, 125-rd cloth pouch): 8.00 s tac / 8.80 s empty
//   - PKM     (ue_pkm_lowpoly, 100-rd 7.62x54R steel box):        9.40 s tac / 9.40 s empty
//   - M249    (ue_m249 factory 100-rd box; side mags untouched):  7.60 s tac / 9.60 s empty
//
// C1 cubic Hermite timing. PKM uses the approved monotone PCHIP tangents; the other tables use trapezoidal segments,
// mathematically guaranteeing zero velocity overshoot, zero reversal, and continuous gentle gun
// motion (min slope >= 0.098x) throughout the extended 1.26-1.65 s empty-handed offscreen box swap.
// Original source-time domains stay intact. The 1P pose, box/belt sections, dropped
// boxes, belt dynamics, camera, bipod stabilization, 1P/3P/turret audio, and Dedicated Server
// magazine authority all consume this single source of truth.
namespace LMGBoxReloadTiming
{
enum class EProfile : uint8
{
    None = 0,
    LMG201Cloth,
    LMG201ClothEmpty,
    PKM,
    PKMEmpty,
    M249Box,
    M249BoxEmpty,
};

struct FKnot
{
    float Runtime; // Base runtime seconds (1.0x player reload speed)
    float Source;  // Authored 60 Hz clip source seconds
    float Slope;   // C1 derivative dSource / dRuntime (> 0 everywhere)
};

inline EProfile Resolve(const FString& Definition, bool bLMG201ClothBox, bool bM249SideMagazine, bool bEmpty)
{
    if (Definition == TEXT("ue_lmg201"))
    {
        if (!bLMG201ClothBox) return EProfile::None;
        return bEmpty ? EProfile::LMG201ClothEmpty : EProfile::LMG201Cloth;
    }
    if (Definition == TEXT("ue_pkm_lowpoly"))
    {
        return bEmpty ? EProfile::PKMEmpty : EProfile::PKM;
    }
    if (Definition == TEXT("ue_m249"))
    {
        if (bM249SideMagazine) return EProfile::None;
        return bEmpty ? EProfile::M249BoxEmpty : EProfile::M249Box;
    }
    return EProfile::None;
}

inline TConstArrayView<FKnot> KnotsFor(EProfile Profile)
{
    // 1. LMG-201 125-rd cloth pouch tactical (6.233333 s clip -> 8.00 s; empty-box hidden [2.067..2.480] = 1.65 s)
    static constexpr FKnot LMG201ClothKnots[] = {
        { 0.0000f, 0.000000f, 0.9600f },
        { 2.1530f, 2.066880f, 0.9600f },
        { 2.2480f, 2.117135f, 0.0980f },
        { 3.4680f, 2.236695f, 0.0980f },
        { 3.6180f, 2.313045f, 0.9200f },
        { 3.8000f, 2.480485f, 0.9200f },
        { 3.9600f, 2.615685f, 0.7700f },
        { 4.6540f, 3.150065f, 0.7700f },
        { 4.8340f, 3.301265f, 0.9100f },
        { 5.8770f, 4.250395f, 0.9100f },
        { 6.0370f, 4.399995f, 0.9600f },
        { 6.8710f, 5.200635f, 0.9600f },
        { 8.0000f, 6.233333f, 0.8694f },
    };

    // 2. LMG-201 125-rd cloth pouch empty (7.100000 s clip -> 8.80 s; identical 0..5.20 s + crisp 1.00x bolt rack)
    static constexpr FKnot LMG201ClothEmptyKnots[] = {
        { 0.0000f, 0.000000f, 0.9600f },
        { 2.1530f, 2.066880f, 0.9600f },
        { 2.2480f, 2.117135f, 0.0980f },
        { 3.4680f, 2.236695f, 0.0980f },
        { 3.6180f, 2.313045f, 0.9200f },
        { 3.8000f, 2.480485f, 0.9200f },
        { 3.9600f, 2.615685f, 0.7700f },
        { 4.6540f, 3.150065f, 0.7700f },
        { 4.8340f, 3.301265f, 0.9100f },
        { 5.8770f, 4.250395f, 0.9100f },
        { 6.0370f, 4.399995f, 0.9600f },
        { 6.8710f, 5.200635f, 0.9600f },
        { 7.3760f, 5.695535f, 1.0000f },
        { 8.8000f, 7.100000f, 0.9726f },
    };

    // 3. PKM tactical, 8.45 source seconds in 9.40 s. Box off-screen from 4.22 to 5.11.
    static constexpr FKnot PKMKnots[] = {
        { 0.00000000f, 0.00000000f, 0.95736961f },
        { 0.49000000f, 0.48000000f, 1.00075540f },
        { 0.94000000f, 0.94000000f, 1.00816502f },
        { 1.00000000f, 1.00000000f, 0.86048780f },
        { 1.43000000f, 1.30000000f, 0.84937290f },
        { 1.76000000f, 1.65000000f, 0.98437500f },
        { 2.02000000f, 1.89000000f, 1.06075734f },
        { 2.20000000f, 2.11000000f, 1.12813974f },
        { 2.73000000f, 2.65000000f, 1.02900643f },
        { 3.24000000f, 3.18000000f, 1.08760403f },
        { 3.61000000f, 3.60000000f, 1.05979761f },
        { 3.88000000f, 3.87000000f, 0.98563734f },
        { 4.22000000f, 4.20000000f, 0.59742300f },
        { 5.11000000f, 4.55000000f, 0.54964758f },
        { 5.49000000f, 4.85000000f, 0.76939939f },
        { 5.89000000f, 5.15000000f, 0.90567011f },
        { 6.07500000f, 5.35000000f, 0.95784376f },
        { 6.42000000f, 5.64000000f, 0.82483402f },
        { 6.99000000f, 6.10000000f, 0.79669008f },
        { 7.18000000f, 6.25000000f, 0.87577640f },
        { 7.46000000f, 6.53000000f, 1.06923452f },
        { 7.61000000f, 6.70000000f, 0.78273055f },
        { 7.69000000f, 6.75000000f, 0.66099850f },
        { 8.03500000f, 7.00000000f, 0.84428189f },
        { 8.16000000f, 7.12000000f, 0.98431322f },
        { 8.61000000f, 7.58000000f, 1.02396947f },
        { 9.00000000f, 7.98000000f, 1.09493840f },
        { 9.40000000f, 8.45000000f, 1.25062480f },
    };

    // 4. PKM empty, 7.55 source seconds in 9.40 s. Box off-screen from 4.025 to 5.06.
    static constexpr FKnot PKMEmptyKnots[] = {
        { 0.00000000f, 0.00000000f, 0.92163674f },
        { 0.51000000f, 0.48000000f, 0.95983818f },
        { 0.98000000f, 0.94000000f, 0.99199783f },
        { 1.04000000f, 1.00000000f, 0.83452211f },
        { 1.50000000f, 1.30000000f, 0.73306183f },
        { 1.92000000f, 1.65000000f, 0.80119509f },
        { 2.23000000f, 1.89000000f, 0.94292449f },
        { 2.42000000f, 2.11000000f, 0.93280964f },
        { 3.24000000f, 2.70000000f, 0.73642518f },
        { 3.60000000f, 2.97000000f, 0.76264076f },
        { 4.02500000f, 3.30000000f, 0.49843687f },
        { 5.06000000f, 3.65000000f, 0.49371019f },
        { 5.46000000f, 3.95000000f, 0.75000000f },
        { 5.86000000f, 4.25000000f, 0.87096774f },
        { 6.06000000f, 4.45000000f, 0.91404011f },
        { 6.41000000f, 4.74000000f, 0.81191346f },
        { 6.99000000f, 5.20000000f, 0.79097812f },
        { 7.18000000f, 5.35000000f, 0.87577640f },
        { 7.46000000f, 5.63000000f, 1.06923452f },
        { 7.61000000f, 5.80000000f, 0.78273055f },
        { 7.69000000f, 5.85000000f, 0.66099850f },
        { 8.03500000f, 6.10000000f, 0.84428189f },
        { 8.16000000f, 6.22000000f, 0.98431322f },
        { 8.61000000f, 6.68000000f, 1.02396947f },
        { 9.00000000f, 7.08000000f, 1.09493840f },
        { 9.40000000f, 7.55000000f, 1.25062480f },
    };

    // 5. M249 100-rd factory box tactical (5.766667 s clip -> 7.60 s; empty-box hidden [1.560..1.720] = 1.26 s)
    static constexpr FKnot M249BoxKnots[] = {
        { 0.0000f, 0.000000f, 0.9400f },
        { 1.6600f, 1.560400f, 0.9400f },
        { 1.7400f, 1.602000f, 0.1000f },
        { 2.9200f, 1.720000f, 0.1000f },
        { 3.0700f, 1.786750f, 0.7900f },
        { 4.1840f, 2.666810f, 0.7900f },
        { 4.3440f, 2.803610f, 0.9200f },
        { 5.1740f, 3.567210f, 0.9200f },
        { 6.3020f, 4.616250f, 0.9400f },
        { 7.6000f, 5.766667f, 0.8326f },
    };

    // 6. M249 100-rd factory box empty (8.366667 s clip -> 9.60 s; empty-box hidden [4.027..4.220] = 1.26 s)
    static constexpr FKnot M249BoxEmptyKnots[] = {
        { 0.0000f, 0.000000f, 1.0000f },
        { 4.0270f, 4.027000f, 1.0000f },
        { 4.1220f, 4.079820f, 0.1120f },
        { 5.2270f, 4.203580f, 0.1120f },
        { 5.3870f, 4.282140f, 0.8700f },
        { 6.5190f, 5.266980f, 0.8700f },
        { 6.6790f, 5.416580f, 1.0000f },
        { 7.3620f, 6.099580f, 1.0000f },
        { 8.4680f, 7.216640f, 1.0200f },
        { 9.6000f, 8.366667f, 1.0118f },
    };

    switch (Profile)
    {
    case EProfile::LMG201Cloth:      return LMG201ClothKnots;
    case EProfile::LMG201ClothEmpty: return LMG201ClothEmptyKnots;
    case EProfile::PKM:              return PKMKnots;
    case EProfile::PKMEmpty:         return PKMEmptyKnots;
    case EProfile::M249Box:          return M249BoxKnots;
    case EProfile::M249BoxEmpty:     return M249BoxEmptyKnots;
    default:                         return {};
    }
}

inline float SourceLength(EProfile Profile)
{
    const auto Knots = KnotsFor(Profile);
    return Knots.IsEmpty() ? 0.f : Knots.Last().Source;
}

inline float TargetDuration(EProfile Profile)
{
    const auto Knots = KnotsFor(Profile);
    return Knots.IsEmpty() ? 0.f : Knots.Last().Runtime;
}

inline float EvaluateKnots(TConstArrayView<FKnot> Knots, float RuntimeSeconds)
{
    if (Knots.Num() < 2) return 0.f;
    const float MaxRuntime = Knots.Last().Runtime;
    const float Time = FMath::Clamp(RuntimeSeconds, 0.f, MaxRuntime);
    for (int32 I = 1; I < Knots.Num(); ++I)
    {
        const FKnot& A = Knots[I - 1];
        const FKnot& B = Knots[I];
        if (Time > B.Runtime && I + 1 < Knots.Num()) continue;
        const float Span = FMath::Max(1e-5f, B.Runtime - A.Runtime);
        const float U = FMath::Clamp((Time - A.Runtime) / Span, 0.f, 1.f);
        const float U2 = U * U;
        const float U3 = U2 * U;
        return (2.f * U3 - 3.f * U2 + 1.f) * A.Source
            + (U3 - 2.f * U2 + U) * Span * A.Slope
            + (-2.f * U3 + 3.f * U2) * B.Source
            + (U3 - U2) * Span * B.Slope;
    }
    return Knots.Last().Source;
}

inline float SourceSeconds(EProfile Profile, float RuntimePhase, float ClipLength = -1.f)
{
    const auto Knots = KnotsFor(Profile);
    const float Phase = FMath::Clamp(RuntimePhase, 0.f, 1.f);
    if (Knots.Num() < 2)
        return ClipLength > 0.f ? Phase * ClipLength : 0.f;
    const float DefaultEnd = Knots.Last().Source;
    const float RawSource = EvaluateKnots(Knots, Phase * Knots.Last().Runtime);
    if (ClipLength > 0.f && DefaultEnd > 1e-4f && !FMath::IsNearlyEqual(ClipLength, DefaultEnd, 1e-3f))
        return RawSource * (ClipLength / DefaultEnd);
    return RawSource;
}

inline float SourceToRuntimePhase(EProfile Profile, float SourceTime, float ClipLength = -1.f)
{
    const auto Knots = KnotsFor(Profile);
    if (Knots.Num() < 2) return 0.f;
    const float TargetEnd = (ClipLength > 0.f) ? ClipLength : Knots.Last().Source;
    if (SourceTime <= 0.f) return 0.f;
    if (SourceTime >= TargetEnd) return 1.f;
    float Low = 0.f, High = 1.f;
    for (int32 Iter = 0; Iter < 24; ++Iter)
    {
        const float Mid = 0.5f * (Low + High);
        if (SourceSeconds(Profile, Mid, ClipLength) < SourceTime) Low = Mid;
        else High = Mid;
    }
    return 0.5f * (Low + High);
}
}
