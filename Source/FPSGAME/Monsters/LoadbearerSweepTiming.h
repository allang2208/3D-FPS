#pragma once

#include "CoreMinimal.h"

// Elapsed seconds, 60 Hz source frame and tangent in source frames per second.
// The first sweep loses its momentum before the return cut takes the weight.
namespace LoadbearerSweepTiming
{
    struct FKey
    {
        double Time;
        double Frame;
        double Tangent;
    };

    inline constexpr double FirstStop=0.075;
    inline constexpr double ReturnStop=0.050;
    inline constexpr double ChopStop=0.075;
    // Near cleave: seat the reverse grip, lift, compress at the top, whip through
    // the strike and absorb the impact. The original 18-frame aim lead stays 300 ms.
    inline constexpr FKey ChopStrike[]={
        {0.000,   0, 60},
        {0.155,  10, 66},
        {0.602,  40, 70},
        {0.755,  53, 85},
        {0.870,  63, 83},
        {0.920,  67, 65},
        {1.028,  72, 27},
        {1.078,  74, 52},
        {1.149,  79, 93},
        {1.220,  85, 81},
        {1.258,  88, 78},
        {1.303,  91, 34},
        {1.420,  96, 57},
        {3.020, 192, 60}
    };
    inline constexpr auto ChopPlant=ChopStrike[11];
    // Load into the hip at 37. Snap through 40-52, then sustain the
    // follow-through after contact instead of bleeding speed at mid-swing.
    inline constexpr FKey Slash[]={
        {0.000,   0, 65},
        {0.139,  13, 99},
        {0.293,  31, 88},
        {0.379,  37, 40},
        {0.421,  40,115},
        {0.470,  47,181},
        {0.498,  52,172},
        {0.544,  59,142},
        {0.579,  64,147},
        {0.636,  73,174},
        {0.656,  76,121},
        {0.789,  85,  0},
        {0.909,  85,  0},
        {1.109,  95, 74},
        {1.469, 124, 73},
        {1.969, 156, 60}
    };
    // Compress the lift, settle overhead, then accelerate into the planted foot.
    // Source frame 93 is also frame zero of the unchanged pullback.
    inline constexpr FKey ReachStrike[]={
        {0.000,   0, 60},
        {0.155,  10, 66},
        {0.602,  40, 70},
        {0.756,  53, 84},
        {0.903,  64, 67},
        {0.970,  69, 62},
        {1.077,  74, 28},
        {1.129,  76, 60},
        {1.198,  81, 92},
        {1.270,  87, 80},
        {1.307,  90, 87},
        {1.332,  92, 71},
        {1.350,  93,  0}
    };
    inline constexpr auto ReachPlant=ReachStrike[UE_ARRAY_COUNT(ReachStrike)-1];
    inline constexpr double ReachHold=.15;
    inline constexpr double ReachDecision=ReachPlant.Time+ReachHold;
    inline constexpr double ReachPlantClipTime=ReachPlant.Frame/60.;
    // The first six frames of V10 duplicate the outgoing travel already played by V6.
    inline constexpr FKey Backswing[]={
        {0.000,  6,  0},
        {0.060,  8, 53},
        {0.158, 16,118},
        {0.230, 25,143},
        {0.317, 35, 89},
        {0.485, 46, 54},
        {0.820, 65, 57},
        {1.340, 96, 60}
    };
    inline constexpr auto SlashSettle=Slash[UE_ARRAY_COUNT(Slash)-5];
    inline constexpr auto SlashRelease=Slash[UE_ARRAY_COUNT(Slash)-4];
    static_assert(SlashSettle.Frame==SlashRelease.Frame && SlashRelease.Time>SlashSettle.Time);
    inline constexpr double ChainTime=SlashRelease.Time;

    // V38 left-hand clips already slow down at the reversal of the blade.
    // Advance through those poses continuously and spread the acceleration
    // over the following arc. Keep the original damage and handoff markers.
    inline constexpr FKey LeftSlashDrive[]={
        {0.000,   0,   78},
        {0.125,  13,  106},
        {0.232,  23,   89},
        {0.300,  30,  108},
        {0.330,  33.6,135},
        {0.353,  37,  155},
        {0.392,  42,  107},
        {0.445,  47,   92},
        {0.498,  52,  110},
        {0.559,  60,  148},
        {0.610,  68,  169},
        {0.656,  76,  140},
        SlashSettle
    };
    // Rejoin the common cleave clock at source frame 87. The downward
    // arc from there to the ground and the pullback decision stay shared.
    inline constexpr FKey LeftReachDrive[]={
        {0.000,   0, 70},
        {0.150,  10, 65},
        {0.567,  40, 77},
        {0.718,  52, 70},
        {0.831,  59, 57},
        {0.908,  64, 70},
        {0.970,  69, 91},
        {1.000,  72, 95},
        {1.031,  74, 47},
        {1.100,  77, 44},
        {1.180,  81, 58},
        ReachStrike[9]
    };
    inline constexpr auto LeftReachJoin=LeftReachDrive[UE_ARRAY_COUNT(LeftReachDrive)-1];
    static_assert(LeftReachJoin.Frame==87);
    // Only accepted hits incur this delay. SmoothStep has peak slope 1.5,
    // so the swing keeps at least half its speed, even at maximum drag.
    inline constexpr double LeftSlashDelay=.026;
    inline constexpr double LeftSlashDrag=.078;
    static_assert(LeftSlashDrag>1.5*LeftSlashDelay);

    template <SIZE_T N>
    inline double ClipTime(const FKey (&Keys)[N],double Elapsed)
    {
        if(Elapsed<=0.) return Keys[0].Frame/60.;
        for(SIZE_T I=1; I<N; ++I)
        {
            const FKey& B=Keys[I];
            if(Elapsed>B.Time) continue;
            const FKey& A=Keys[I-1];
            const double Span=B.Time-A.Time;
            const double T=(Elapsed-A.Time)/Span;
            const double Frame=FMath::CubicInterp(A.Frame,A.Tangent*Span,B.Frame,B.Tangent*Span,T);
            return Frame/60.;
        }
        // Let a clip with a slightly longer compressed end time still finish.
        const FKey& End=Keys[N-1];
        return End.Frame/60.+(Elapsed-End.Time);
    }
}
