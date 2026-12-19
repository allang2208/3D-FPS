#pragma once
#include "CoreMinimal.h"

namespace G18X13Audio
{
    struct FWave { const TCHAR* Key; const TCHAR* Path; };
    struct FContact
    {
        const FWave* Wave;
        float At, Lead, Gain;
        bool bMagazine;
    };
    #include "G18X13Bank.inl"

    inline TConstArrayView<FContact> Events(bool bInspect, bool bEmpty, const FString& Clip)
    {
        const bool bDrum = Clip.EndsWith(TEXT("_drum"));
        const bool bExtended = Clip.EndsWith(TEXT("_xmaglrg"));
        if (bInspect)
        {
            if (bDrum) return bEmpty ? MakeArrayView(InspectEmptyDrum) : MakeArrayView(InspectDrum);
            if (bExtended) return bEmpty ? MakeArrayView(InspectEmptyXmaglrg) : MakeArrayView(InspectXmaglrg);
            return bEmpty ? MakeArrayView(InspectEmpty) : MakeArrayView(Inspect);
        }
        if (bDrum) return bEmpty ? MakeArrayView(ReloadEmptyDrum) : MakeArrayView(ReloadDrum);
        if (bExtended) return bEmpty ? MakeArrayView(ReloadEmptyXmaglrg) : MakeArrayView(ReloadXmaglrg);
        return bEmpty ? MakeArrayView(ReloadEmpty) : MakeArrayView(Reload);
    }

    // Only the sound clock moves. Keep game transactions on the original stage times.
    // Map the contact to real seconds before subtracting the unpitched WAV attack.
    template<class ToSeconds, class Add>
    inline void Schedule(TConstArrayView<FContact> EventsToPlay, bool bSeatedInspect, ToSeconds ToReal, Add Emit)
    {
        struct FTimed { float Seconds; const FContact* Contact; };
        TArray<FTimed,TInlineAllocator<16>> Sorted;
        for (const FContact& Contact : EventsToPlay)
        {
            if (bSeatedInspect && Contact.bMagazine) continue;
            Sorted.Add(FTimed{FMath::Max(0.f,ToReal(Contact.At)-Contact.Lead), &Contact});
        }
        Sorted.StableSort([](const FTimed& A,const FTimed& B){ return A.Seconds < B.Seconds; });
        for (const auto& Event : Sorted) Emit(Event.Seconds,*Event.Contact);
    }

    template<class Map, class Times, class Waves, class Gains>
    inline void ScheduleSingle(bool bInspect, bool bEmpty, const FString& Clip, float Rate, bool bSourceClock,
        const Map& Cache, Times& At, Waves& Sounds, Gains& Volumes)
    {
        Rate=FMath::Max(.001f,Rate);
        Schedule(Events(bInspect,bEmpty,Clip), false, [Rate](float T){return T/Rate;},
            [&](float T,const FContact& C)
            {
                At.Add(bSourceClock ? T*Rate : T);
                Sounds.Add(Cache.FindRef(FName(C.Wave->Path)));
                Volumes.Add(C.Gain);
            });
    }

    inline const FWave& Pick(TConstArrayView<const FWave*> Choices)
    {
        return *Choices[FMath::RandHelper(Choices.Num())];
    }
}
