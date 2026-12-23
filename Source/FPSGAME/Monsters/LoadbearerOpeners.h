#pragma once

#include "LoadbearerLord.h"

// Candidate weights are relative logits. Evaluate constraints before adding
// a candidate, then draw only when the authority commits the opener.
struct FLoadbearerOpeners
{
    using Pose=ELoadbearerPose;
    struct FEntry {Pose Action; double Weight;};
    TArray<FEntry,TInlineAllocator<7>> Choices;
    FVector Foot=FVector::ZeroVector;
    FVector Launch=FVector::ZeroVector;
    double Total=0.;
    bool bLeapBlocked=false;

    void Offer(Pose Action,double Score,Pose Last)
    {
        // Keep consecutive identical attacks possible, but less likely.
        const double Weight=FMath::Exp(Score-(Action==Last ? .67 : 0.));
        Choices.Add(FEntry{Action,Weight});
        Total+=Weight;
    }

    Pose Pick(double Unit) const
    {
        if(Choices.IsEmpty())return Pose::Idle;
        double Remaining=FMath::Clamp(Unit,0.,1.)*Total;
        for(const FEntry& Entry:Choices)
        {
            Remaining-=Entry.Weight;
            if(Remaining<0.)return Entry.Action;
        }
        return Choices.Last().Action;
    }
};
