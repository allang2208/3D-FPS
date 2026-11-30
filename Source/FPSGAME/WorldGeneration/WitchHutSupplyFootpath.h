#pragma once

#include "CoreMinimal.h"
#include "Algo/BinarySearch.h"

/**
 * Canonical ~153 m meandering woodland dirt trail centerline connecting the occupied
 * Witch's Hut Research Outpost clearing (15280, -3780) via 6 natural hillside S-bends
 * around the east shoulder of the Lumber Mill (+4.8 m clear of East Fence) and straight
 * through the 5.6 m Grand Timber Gateway Arch (15400, 7420) into the Lumber Mill courtyard (15400, 7050).
 *
 * Single source of truth shared by:
 *  - Tools/WorldGeneration/VillageMagicShop/WitchHut/prepare_witch_hut_dirt_trail_r4.py (R48 dirt mask)
 *  - Tools/WorldGeneration/VillageMagicShop/WitchHut/install_witch_hut_outpost.py (R48 dirt road PCG & lamps)
 *  - UWitchHutOutpostSubsystem (Researcher 15:50 outbound & 06:00 return trail walk)
 *  - M-key World Map branch trail rendering & tooltip
 */
namespace WitchHutSupplyFootpath
{
    inline const FVector2D WitchHutOriginCm(15200.0, -4400.0);

    // Verified contour-following 6-bend woodland dirt trail knots (world XY cm, ordered WitchHut -> LumberMill Gate Courtyard).
    inline const FVector2D FootpathKnotsCm[] = {
        { 15280.0,  -3780.0 }, // WitchHut front clearing entrance mouth
        { 15322.5,  -3289.4 },
        { 15523.8,  -2832.3 },
        { 15745.3,  -2394.5 }, // Bend 1: gentle east curve around pine ridge
        { 15682.5,  -1932.0 },
        { 15524.0,  -1454.2 }, // Bend 2: tuck back west along hillside contour
        { 15614.3,   -993.6 },
        { 15930.1,   -570.3 },
        { 16317.5,   -188.0 },
        { 16553.3,    206.7 }, // Bend 3: diagonal east swing across shallow saddle
        { 16468.7,    666.5 },
        { 16321.9,   1149.7 }, // Bend 4: soft west glade meander
        { 16435.8,   1598.4 },
        { 16698.9,   2042.6 },
        { 16879.5,   2526.5 }, // Bend 5: curve east around pine knoll
        { 16826.9,   3010.8 },
        { 16537.5,   3445.2 },
        { 16381.0,   3854.9 }, // Diagonal descent down gentle bench
        { 16613.9,   4261.5 },
        { 17046.9,   4642.7 },
        { 17447.8,   5000.7 }, // Bend 6: skirt smoothly east of LumberMill East Fence (+4.8 m clear)
        { 17621.0,   5394.0 },
        { 17502.0,   5860.7 },
        { 17427.8,   6358.1 },
        { 17581.1,   6840.6 },
        { 17566.3,   7295.4 }, // Northeast shoulder clear of fence corner & boulders
        { 17210.6,   7666.5 },
        { 16738.1,   7849.3 },
        { 16251.0,   7879.6 }, // Gentle north meadow curve
        { 15765.8,   7822.0 },
        { 15420.0,   7640.0 }, // Directly outside LumberMill Grand Timber Gateway Arch (15400, 7420)
        { 15400.0,   7050.0 }, // Inside LumberMill main courtyard facing Timber Wagon bay
    };

    inline void BuildWorldPolyline(TArray<FVector2D>& OutPoints, TArray<double>& OutCumulativeCm, double& OutTotalCm)
    {
        OutPoints.Reset(UE_ARRAY_COUNT(FootpathKnotsCm));
        OutCumulativeCm.Reset(UE_ARRAY_COUNT(FootpathKnotsCm));
        OutTotalCm = 0.0;

        for (const FVector2D& Pt : FootpathKnotsCm)
        {
            if (!OutPoints.IsEmpty())
            {
                const double Seg = FVector2D::Distance(OutPoints.Last(), Pt);
                if (Seg < 1.0) continue;
                OutTotalCm += Seg;
            }
            OutPoints.Add(Pt);
            OutCumulativeCm.Add(OutTotalCm);
        }
    }

    inline bool SampleAtDistance(const TArray<FVector2D>& Points, const TArray<double>& CumulativeCm,
        double DistanceCm, FVector2D& OutPos, FVector2D& OutTangent)
    {
        const int32 Count = Points.Num();
        if (Count < 2 || CumulativeCm.Num() != Count) return false;
        const double Total = CumulativeCm.Last();
        const double Clamped = FMath::Clamp(DistanceCm, 0.0, Total);
        int32 Hi = Algo::LowerBound(CumulativeCm, Clamped);
        Hi = FMath::Clamp(Hi, 1, Count - 1);
        const int32 Lo = Hi - 1;
        const double Span = FMath::Max(1e-4, CumulativeCm[Hi] - CumulativeCm[Lo]);
        const double Alpha = FMath::Clamp((Clamped - CumulativeCm[Lo]) / Span, 0.0, 1.0);
        OutPos = FMath::Lerp(Points[Lo], Points[Hi], Alpha);
        OutTangent = (Points[Hi] - Points[Lo]).GetSafeNormal();
        return true;
    }
}
