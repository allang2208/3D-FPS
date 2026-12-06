#pragma once

#include "CoreMinimal.h"
#include "Algo/BinarySearch.h"
#include "TemperateVillageSite.h"

/**
 * Canonical road centerline connecting the restored White Cliffs Quarry Camp wagon bay
 * (local (140, -1960) -> world (-46440, 29140)) through the quarry camp gate (-45820, 29000),
 * along quarry-road.csv -> gate-road.csv -> Village East Gate (8900, 32700), and down the main
 * village street to Dedicated Camp Wagon Bay 2 (-445, 1622) — parked parallel 3.60 m east of
 * the Lumber Mill Timber Wagon Bay 1 (-805, 1660) with a 1.94 m center walkway.
 *
 * Single source of truth shared by:
 *  - M-key world map Quarry golden/blocked-red supply route & flowing light VFX
 *  - Daily 17:00 Quarry Stone Wagon transport route in L_ForestPathVillage
 */
namespace QuarrySupplyRoute
{
    // Sampled directly from LumberMill-R49/Terrain/{quarry-road.csv, gate-road.csv} (world XY cm, 627.8 m).
    inline const FVector2D ExteriorKnotsCm[] = {
        {-46440.0, 29140.0},
        {-46140.0, 29060.0},
        {-45820.0, 29000.0},
        {-45140.2, 29000.0},
        {-44465.2, 29000.0},
        {-43790.2, 29000.0},
        {-43115.2, 29000.0},
        {-42440.2, 29000.0},
        {-41765.2, 29000.0},
        {-41090.2, 29000.0},
        {-40415.2, 29000.0},
        {-39740.2, 29105.9},
        {-39110.2, 29369.2},
        {-38435.2, 29473.6},
        {-37760.2, 29319.1},
        {-37130.2, 29058.7},
        {-36500.2, 28784.5},
        {-35825.2, 28655.4},
        {-35150.2, 28807.1},
        {-34565.2, 29133.2},
        {-34025.2, 29562.8},
        {-33485.2, 30002.5},
        {-32900.2, 30362.7},
        {-32270.2, 30533.2},
        {-31595.2, 30474.2},
        {-30965.2, 30266.1},
        {-30335.2, 29986.0},
        {-29750.2, 29640.3},
        {-29210.2, 29243.9},
        {-28715.2, 28810.5},
        {-28220.2, 28348.6},
        {-27725.2, 27902.0},
        {-27185.2, 27475.0},
        {-26555.2, 27211.8},
        {-25880.2, 27226.4},
        {-25250.2, 27428.7},
        {-24620.2, 27661.6},
        {-23945.2, 27765.7},
        {-23270.2, 27699.6},
        {-22640.2, 27503.8},
        {-22010.2, 27258.6},
        {-21380.2, 26965.9},
        {-20795.2, 26640.3},
        {-20210.2, 26277.4},
        {-19625.2, 25916.2},
        {-18950.2, 25900.0},
        {-18275.2, 25900.0},
        {-17600.2, 25945.9},
        {-17060.2, 26363.3},
        {-16520.2, 26776.1},
        {-15890.2, 27053.8},
        {-15215.2, 27128.5},
        {-14540.2, 27283.1},
        {-13865.2, 27412.4},
        {-13190.2, 27409.4},
        {-12560.2, 27239.0},
        {-11975.2, 26944.6},
        {-11390.2, 26609.5},
        {-10805.2, 26315.9},
        {-10175.2, 26079.7},
        {-9500.2, 26061.7},
        {-8825.2, 26100.6},
        {-8144.6, 26103.3},
        {-7630.4, 26493.0},
        {-7349.6, 27131.6},
        {-7051.5, 27717.2},
        {-6673.5, 28248.5},
        {-6084.4, 28599.7},
        {-5461.8, 28825.8},
        {-4826.4, 29076.4},
        {-4194.9, 29354.1},
        {-3732.1, 29842.6},
        {-3176.1, 30270.8},
        {-2887.8, 30869.5},
        {-2530.7, 31413.8},
        {-2020.0, 31845.4},
        {-1362.2, 32037.5},
        {-718.2, 31906.4},
        {-39.0, 31779.7},
        {558.1, 31486.6},
        {1190.5, 31223.4},
        {1840.5, 31143.5},
        {2490.5, 31253.0},
        {3140.5, 31417.5},
        {3790.5, 31568.0},
        {4440.5, 31664.4},
        {5090.5, 31658.0},
        {5740.5, 31504.4},
        {6390.5, 31292.2},
        {7059.6, 31307.0},
        {7606.5, 31636.4},
        {8222.8, 31353.0},
        {8814.0, 31216.8},
        {8899.9, 31876.3},
        {8900.0, 32526.3},
        {8900.0, 32700.0},
    };

    // Village-local street knots (cm) from East Gate into Dedicated 3-Wagon Forecourt Bay 2 (Center Bay,
    // WagonRoot=(-650, 1642), HorseEnd=(-612.4, 2000), Yaw=84 deg). Centered cleanly between LumberMill Bay 1
    // (+106.5cm chassis / +88.1cm hub walkway) and IronMine Bay 3 (+102.2cm chassis / +83.8cm hub walkway),
    // with +101.5cm static clearance from FeedCrib_W and +53.3cm articulated sweep clearance vs Bay 3.
    inline const FVector2D VillageStreetLocalCm[] = {
        {5550.0, 500.0},
        {4600.0, 500.0},
        {4500.0, 500.0},
        {4200.0, 620.0},
        {3900.0, 820.0},
        {2800.0, 800.0},
        {1500.0, 800.0},
        {400.0, 750.0},
        {-300.0, 550.0},
        {-1075.0, 200.0},
        {-1205.0, 615.0},
        {-1245.0, 940.0},
        {-1045.0, 1055.0},
        {-865.0, 1140.0},
        {-745.0, 1235.0},
        {-692.0, 1335.0},
        {-673.0, 1423.2},
        {-650.0, 1642.0},
        {-612.4, 2000.0},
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
