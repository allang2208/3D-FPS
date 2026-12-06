#pragma once

#include "CoreMinimal.h"
#include "Algo/BinarySearch.h"
#include "TemperateVillageSite.h"

/**
 * Canonical haul road centerline connecting the restored Redridge Iron Mine flat Gate Forecourt bay
 * (local (-210, +1440) -> world (+3590, -2460), relZ=0.0 cm) through the Iron Mine Gate Arch (+3550, -2100),
 * along the natural meandering 238.4 m valley haul road -> existing western forest branch (-7120, 17070) ->
 * quarry road fork (-10719, 24938) -> gate road -> Village East Gate (8900, 32700), and down the main village
 * street into Dedicated Iron Mine Wagon Bay 3 (-145, 1590), parked parallel 3.00 m east of Quarry Bay 2 (-445, 1622)
 * with 1.34 m pedestrian aisle to Bay 2 and ~1.30 m clearance west of MagicShop R8 Balcony.
 *
 * Total travel distance ~662 m -> 14:30 departure at 360/435/470 cm/s arrives ~16:35 / 16:14 / 16:06 (strictly <17:00!).
 *
 * Single source of truth shared by:
 *  - M-key world map Redridge Iron Mine Silk Stream supply route & live Iron Ore Wagon medallion
 *  - Daily 14:30 Iron Ore Wagon transport route in L_ForestPathVillage
 *  - Runtime near-grass & ore-vein road clearance checks
 */
namespace IronMineSupplyRoute
{
    // New 238.4 m organic meandering valley haul road segment only (used for grass/ore exclusion checks).
    inline const FVector2D ValleyHaulKnotsCm[] = {
        { 3550.0, -2100.0},
        { 3479.4, -1152.9},
        { 3266.4,  -227.4},
        { 2796.4,   602.8},
        { 2105.3,  1251.7},
        { 1301.8,  1765.2},
        {  497.1,  2264.8},
        { -303.4,  2785.6},
        {-1060.5,  3372.7},
        {-1601.7,  4140.1},
        {-1859.0,  5068.3},
        {-1888.9,  6020.4},
        {-1816.1,  6967.7},
        {-1787.5,  7920.1},
        {-1935.5,  8860.0},
        {-2341.3,  9725.0},
        {-2994.8, 10409.6},
        {-3788.7, 10945.3},
        {-4605.6, 11422.0},
        {-5428.9, 11911.5},
        {-6189.3, 12498.6},
        {-6679.9, 13291.6},
        {-6865.2, 14240.7},
        {-6881.0, 15195.5},
        {-6937.1, 16135.2},
        {-7120.0, 17070.0},
    };

    // Complete exterior wagon route from flat Redridge Iron Mine Gate Forecourt bay to Village East Gate (~578.5 m).
    inline const FVector2D ExteriorKnotsCm[] = {
        { 3590.0, -2460.0}, // Flat Gate Forecourt loading bay (local (-210, 1440), relZ=0.0 cm, +82.9..98.5 cm clear!)
        { 3550.0, -2100.0}, // Iron Mine Gate Arch center (local (-250, 1800))
        { 3479.4, -1152.9}, // Organic meandering valley haul road (238.4 m, R_min=19.1 m, max_grade=9.8%)
        { 3266.4,  -227.4},
        { 2796.4,   602.8},
        { 2105.3,  1251.7},
        { 1301.8,  1765.2},
        {  497.1,  2264.8},
        { -303.4,  2785.6},
        {-1060.5,  3372.7},
        {-1601.7,  4140.1},
        {-1859.0,  5068.3},
        {-1888.9,  6020.4},
        {-1816.1,  6967.7},
        {-1787.5,  7920.1},
        {-1935.5,  8860.0},
        {-2341.3,  9725.0},
        {-2994.8, 10409.6},
        {-3788.7, 10945.3},
        {-4605.6, 11422.0},
        {-5428.9, 11911.5},
        {-6189.3, 12498.6},
        {-6679.9, 13291.6},
        {-6865.2, 14240.7},
        {-6881.0, 15195.5},
        {-6937.1, 16135.2},
        {-7120.0, 17070.0}, // Join existing painted west forest branch
        {-7353.0, 17944.0},
        {-7952.0, 18975.0},
        {-9010.0, 19894.0},
        {-9587.0, 20962.0},
        {-10098.0, 21930.0},
        {-10385.0, 22956.0},
        {-10549.0, 23975.0},
        {-10719.0, 24938.0}, // Quarry road western fork
        {-10175.2, 26079.7}, // Merging smoothly onto Quarry / Gate Road
        { -9500.2, 26061.7},
        { -8825.2, 26100.6},
        { -8144.6, 26103.3},
        { -7630.4, 26493.0},
        { -7349.6, 27131.6},
        { -7051.5, 27717.2},
        { -6673.5, 28248.5},
        { -6084.4, 28599.7},
        { -5461.8, 28825.8},
        { -4826.4, 29076.4},
        { -4194.9, 29354.1},
        { -3732.1, 29842.6},
        { -3176.1, 30270.8},
        { -2887.8, 30869.5},
        { -2530.7, 31413.8},
        { -2020.0, 31845.4},
        { -1362.2, 32037.5},
        {  -718.2, 31906.4},
        {   -39.0, 31779.7},
        {   558.1, 31486.6},
        {  1190.5, 31223.4},
        {  1840.5, 31143.5},
        {  2490.5, 31253.0},
        {  3140.5, 31417.5},
        {  3790.5, 31568.0},
        {  4440.5, 31664.4},
        {  5090.5, 31658.0},
        {  5740.5, 31504.4},
        {  6390.5, 31292.2},
        {  7059.6, 31307.0},
        {  7606.5, 31636.4},
        {  8222.8, 31353.0},
        {  8814.0, 31216.8},
        {  8899.9, 31876.3},
        {  8900.0, 32526.3},
        {  8900.0, 32700.0}, // Village East Gate
    };

    // Village-local street knots (cm) from East Gate via hall_road into Dedicated 3-Wagon Forecourt Bay 3
    // (East Bay, WagonRoot=(-385, 1605), HorseEnd=(-347.4, 1963), Yaw=84 deg). Clears East Split-Rail Fence
    // & posts by +115cm+, NE_Yard_Barrow by +59.5cm, Forecourt_LampSE sweep by +43.8cm, and Quarry Bay 2
    // by +102.2cm chassis (+83.8cm hub-to-hub) with zero static or dynamic clipping.
    inline const FVector2D VillageStreetLocalCm[] = {
        { 5550.0,  500.0},
        { 4600.0,  500.0},
        { 4500.0,  500.0},
        { 4200.0,  620.0},
        { 3900.0,  820.0},
        { 2800.0,  800.0},
        { 1500.0,  800.0},
        {  400.0,  750.0},
        { -300.0,  550.0},
        {-1075.0,  200.0},
        {-1205.0,  615.0},
        {-1245.0,  940.0},
        { -985.0, 1030.0},
        { -735.0, 1095.0},
        { -565.0, 1175.0},
        { -485.0, 1265.0},
        { -435.0, 1335.0},
        { -408.0, 1386.2},
        { -385.0, 1605.0},
        { -347.4, 1963.0},
    };

    inline void BuildWorldPolyline(const FTemperateVillageSite& Village, TArray<FVector2D>& OutPoints,
        TArray<double>& OutCumulativeCm, double& OutTotalCm)
    {
        OutPoints.Reset(UE_ARRAY_COUNT(ExteriorKnotsCm) + UE_ARRAY_COUNT(VillageStreetLocalCm));
        OutCumulativeCm.Reset(UE_ARRAY_COUNT(ExteriorKnotsCm) + UE_ARRAY_COUNT(VillageStreetLocalCm));
        OutTotalCm = 0.0;

        auto AppendPoint = [&](const FVector2D& Pt)
        {
            if (!OutPoints.IsEmpty())
            {
                const double Seg = FVector2D::Distance(OutPoints.Last(), Pt);
                if (Seg < 1.0) return;
                OutTotalCm += Seg;
            }
            OutPoints.Add(Pt);
            OutCumulativeCm.Add(OutTotalCm);
        };

        for (const FVector2D& Pt : ExteriorKnotsCm)
        {
            AppendPoint(Pt);
        }
        if (Village.bPlaced)
        {
            for (const FVector2D& Local : VillageStreetLocalCm)
            {
                AppendPoint(Village.World(Local.X, Local.Y));
            }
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
