#pragma once
#include "CoreMinimal.h"

// Owned by the server. Reliable requests share the pawn's ordered channel.
// A later cast invalidates the previous one even if its client response is still in flight.
struct FFishingCastAuthority
{
    uint32 Serial = 0;
    double Opened = -1000.;
    double EarliestStrike = 0.;
    double Struck = -1.;
    FVector Water = FVector::ZeroVector;
    uint8 Species = 0;
    float Length = 0.f;
    float Weight = 0.f;
    bool bOpen = false;

    void Begin(uint32 Id, double Now, const FVector& Point, float Wait)
    {
        Serial = Id;
        Opened = Now;
        Water = Point;
        Struck = -1.;
        // One immediate lure twitch, then at most 1.25s saved per 1.15s cooldown.
        // Omit flight time to allow for network jitter and server frame scheduling.
        EarliestStrike = Now + (Wait - 1.25f) / (1.f + 1.25f / 1.15f);
        bOpen = true;
    }

    bool Strike(uint32 Id, double Now)
    {
        if (!bOpen || Id != Serial || Struck >= 0. || Now < EarliestStrike || Now > Opened + 120.) return false;
        Struck = Now;
        return true;
    }

    bool Consume(uint32 Id, double Now)
    {
        if (!bOpen || Id != Serial) return false;
        bOpen = false;
        return Struck >= 0. && Now >= Struck + .35 && Now <= Opened + 300.;
    }
};
