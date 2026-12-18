#pragma once

#include "CoreMinimal.h"
#include "RifleReloadRecovery.h"

// Presentation only: return to the calibrated hip frame inside the authored
// recovery, then hand the pose to the current grip's continuously playing idle.
// All times are source seconds; the owner supplies ReloadSourceTime for drums
// and stat-scaled reloads. No additional action duration or recovery timer.
namespace RifleReloadHandoff
{
    inline bool Supports(const FString& Definition, bool bDrum = false)
    {
        return Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_hk416")
            || Definition == TEXT("ue_qbz191") || Definition == TEXT("ue_m16a2")
            || Definition == TEXT("ue_akm") || Definition == TEXT("ue_a762")
            || Definition == TEXT("ue_ash12") || Definition == TEXT("ue_svd")
            || Definition == TEXT("ue_svch")
            || (Definition == TEXT("ue_saiga12k") && bDrum);
    }

    struct FWindow
    {
        float SourceEnd;
        float FramingStart;
        float PoseStart;

        float FramingWeight(float SourceTime) const
        {
            return RifleReloadRecovery::RemainingWeight(SourceTime, SourceEnd,
                FMath::Max(KINDA_SMALL_NUMBER, SourceEnd - FramingStart));
        }

        float PoseWeight(float SourceTime) const
        {
            return RifleReloadRecovery::RemainingWeight(SourceTime, SourceEnd,
                FMath::Max(KINDA_SMALL_NUMBER, SourceEnd - PoseStart));
        }
    };

    // Called only for Supports() rifles. Keep full authored hand motion until
    // the terminal pose handoff; blending the whole return from the last contact
    // would cut across the magazine/receiver instead of following the release arc.
    inline FWindow ForWeapon(const FString& Definition, bool bEmpty, bool bDrum, float SourceEnd)
    {
        float FramingStart;
        float PoseWindow = .12f;
        if (Definition == TEXT("ue_m4a1") || Definition == TEXT("ue_hk416") || Definition == TEXT("ue_qbz191"))
        {
            // MW19 R8 clips start and end directly at exact camera-space idle.
            FramingStart = FMath::Max(0.f, SourceEnd - .14f);
            PoseWindow = .10f;
        }
        else if (Definition == TEXT("ue_m16a2"))
        {
            // Retain the accepted normal 108..126 / empty 143..162 tails.
            FramingStart = (bEmpty ? 143.f : 108.f) / 60.f;
        }
        else if (Definition == TEXT("ue_akm") || Definition == TEXT("ue_a762") || Definition == TEXT("ue_saiga12k"))
        {
            // The drum's normal hand release ends at 278/120; standard-mag
            // release ends earlier. Empty waits beyond bolt closure at 350/120.
            FramingStart = (bEmpty ? 362.f : 278.f) / 120.f;
            PoseWindow = .18f;
        }
        else if (Definition == TEXT("ue_ash12"))
        {
            // Right hand leaves the seated magazine at 1.91; the empty
            // handle closes at 2.65. Keep the source's final .12 s pose handoff.
            FramingStart = bEmpty ? 2.65f : 1.91f;
        }
        else if (Definition == TEXT("ue_svd") || Definition == TEXT("ue_svch"))
        {
            // These rifles share the same source regrip. Recover the component
            // anchor before FinishWeaponAction clears it, including SVCH.
            FramingStart = SourceEnd - RifleReloadRecovery::ReturnSeconds(false, bEmpty);
            PoseWindow = .10f;
        }
        else
        {
            // M4 / HK416 V10 (CoD cadence): normal release at 98/60. Standard empty whip-slap fires at 116/60 (1.933s);
            // hold action framing through palm slap + 32ms BCG clack + start of elastic follow-through (116..127/60, 0.183s),
            // then glide smoothly into hip idle over 0.583s (35 frames @ 60fps) in sync with shoulder-pocket camera settle.
            FramingStart = bEmpty ? (bDrum ? 116.f / 60.f + .21f : 127.f / 60.f) : 98.f / 60.f;
        }
        FramingStart = FMath::Clamp(FramingStart, 0.f, SourceEnd);
        return {SourceEnd, FramingStart, FMath::Max(FramingStart, SourceEnd - PoseWindow)};
    }
}
