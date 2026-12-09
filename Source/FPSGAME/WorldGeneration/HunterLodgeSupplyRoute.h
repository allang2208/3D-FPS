#pragma once

#include "CoreMinimal.h"
#include "Algo/BinarySearch.h"

/**
 * Canonical 90.49 m meandering woodland hunting-lodge access road extending NNE
 * from the Lumber Mill northeast trail junction (17210, 7665) up the contoured S-curve
 * ridge to the Hilltop Hunting Lodge & Courtyard compound origin (23650, 10150, 1970).
 *
 * Single source of truth shared by:
 *  - Tools/WorldGeneration/ForestVillage/prepare_hunter_lodge_terrain_r1.py (terrain, R48 road field & PCG)
 *  - Tools/WorldGeneration/HunterLodge/install_hunter_lodge_r1.py (sublevel, dual-state compound & trail lamps)
 *  - AForestVillageRegion (streaming, runtime grass exclusion, harvest keepout)
 *  - M-key World Map landmark & Stage 3 Hunting Camp quest integration
 */
namespace HunterLodgeSupplyRoute
{
    inline const FVector CompoundOriginCm(23650.0, 10150.0, 1970.0);
    inline const FVector2D TerraceCenterCm(23650.0, 10150.0);
    inline const FVector2D TerraceHalfExtentsCm(960.0, 1120.0);
    inline constexpr double TerraceCornerRadiusCm = 440.0;

    inline const FVector GateArchWorldCm(22955.0, 10300.0, 1970.0);
    inline const FVector CampfireWorldCm(23360.0, 10150.0, 1970.0);

    // 8 pre-cleared Stage-3 combat/patrol spawn anchors around courtyard & approach (world XY cm, Z fitted at runtime).
    inline const FVector2D Stage3CombatAnchorsCm[] = {
        { 22730.0, 10390.0 }, // 0: South approach road outside antler gate arch
        { 23190.0,  9930.0 }, // 1: SW forecourt inside gate
        { 23140.0, 10310.0 }, // 2: South-central arrival apron inside gate
        { 23320.0, 10530.0 }, // 3: SE open lane between campfire & supply canopy
        { 23470.0,  9770.0 }, // 4: West open lane between campfire & smokehouse
        { 23540.0, 10500.0 }, // 5: East open lane between campfire & tanning yard
        { 23475.0,  9985.0 }, // 6: Cabin porch approach west apron
        { 23475.0, 10335.0 }, // 7: Cabin porch approach east apron
    };

    // Exact 24 contour-following centerline knots (world XY cm, Lumber Mill NE junction -> Hunting Lodge Gate).
    // Synced 1:1 with F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/HunterLodge-R1/TerrainBuild/hunterlodge-r1-terrain-receipt.json
    inline const FVector2D TrailKnotsCm[] = {
        { 17210.0,  7665.0 },
        { 17594.8,  7585.2 },
        { 17963.3,  7447.6 },
        { 18351.4,  7410.9 },
        { 18736.7,  7489.2 },
        { 19121.7,  7570.1 },
        { 19505.6,  7656.2 },
        { 19874.8,  7789.5 },
        { 20176.8,  8036.5 },
        { 20372.7,  8376.4 },
        { 20509.1,  8745.3 },
        { 20633.8,  9118.4 },
        { 20759.8,  9491.1 },
        { 20873.2,  9867.8 },
        { 20960.2, 10251.4 },
        { 21027.8, 10638.9 },
        { 21150.0, 11011.4 },
        { 21419.1, 11289.9 },
        { 21797.2, 11371.7 },
        { 22124.1, 11170.7 },
        { 22366.9, 10861.2 },
        { 22630.7, 10569.6 },
        { 22929.2, 10315.4 },
        { 23290.0, 10160.0 },
    };

    inline bool IsInsideTerracePad2D(double X, double Y, double MarginCm = 0.0)
    {
        const double Qx = FMath::Abs(X - TerraceCenterCm.X) - (TerraceHalfExtentsCm.X - TerraceCornerRadiusCm);
        const double Qy = FMath::Abs(Y - TerraceCenterCm.Y) - (TerraceHalfExtentsCm.Y - TerraceCornerRadiusCm);
        const double Sdf = FMath::Sqrt(FMath::Square(FMath::Max(Qx, 0.0)) + FMath::Square(FMath::Max(Qy, 0.0)))
            + FMath::Min(FMath::Max(Qx, Qy), 0.0) - TerraceCornerRadiusCm;
        return Sdf <= MarginCm;
    }

    inline bool IsNearTrail2D(double X, double Y, double HalfWidthCm)
    {
        const double ClearSq = HalfWidthCm * HalfWidthCm;
        constexpr int32 NumKnots = UE_ARRAY_COUNT(TrailKnotsCm);
        for (int32 K = 0; K + 1 < NumKnots; ++K)
        {
            const FVector2D& A = TrailKnotsCm[K];
            const FVector2D& B = TrailKnotsCm[K + 1];
            const double Dx = B.X - A.X;
            const double Dy = B.Y - A.Y;
            const double L2 = Dx * Dx + Dy * Dy;
            const double T = (L2 > 1e-4) ? FMath::Clamp(((X - A.X) * Dx + (Y - A.Y) * Dy) / L2, 0.0, 1.0) : 0.0;
            const double Px = A.X + Dx * T;
            const double Py = A.Y + Dy * T;
            if ((X - Px) * (X - Px) + (Y - Py) * (Y - Py) <= ClearSq)
            {
                return true;
            }
        }
        return false;
    }

    inline void BuildWorldPolyline(TArray<FVector2D>& OutPoints, TArray<double>& OutCumulativeCm, double& OutTotalCm)
    {
        OutPoints.Reset(UE_ARRAY_COUNT(TrailKnotsCm));
        OutCumulativeCm.Reset(UE_ARRAY_COUNT(TrailKnotsCm));
        OutTotalCm = 0.0;

        for (const FVector2D& Pt : TrailKnotsCm)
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
