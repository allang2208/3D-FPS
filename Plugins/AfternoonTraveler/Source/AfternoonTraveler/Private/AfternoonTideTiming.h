#pragma once

// Shared native timeline for an initial connection, relevancy re-entry and replay.
// Each take is keyed by the server's start time, never by a client request.
namespace AfternoonTideTiming
{
    constexpr int End=168;
    constexpr double Rate=60.;
    constexpr int Sample(double Seconds,double Start,int Previous)
    {
        if (Seconds<Start) return Previous;
        const double Frames=(Seconds-Start)*Rate;
        const int Next=Frames>=End ? End : static_cast<int>(Frames+1.e-7);
        return Next>Previous?Next:Previous;
    }

    // Split runs when the largest frame would add more than 6% padding
    // to the smallest. The topology stays fixed inside each run.
    constexpr void Plan(const int* Counts,int* Capacity)
    {
        for(int First=0;First<=End;)
        {
            int Min=Counts[First],Max=Min,After=First+1;
            while(After<=End)
            {
                const int N=Counts[After];
                const int Lo=N<Min?N:Min,Hi=N>Max?N:Max;
                if(Hi*100>Lo*106) break;
                Min=Lo; Max=Hi; ++After;
            }
            while(First<After) Capacity[First++]=Max;
        }
    }
}
