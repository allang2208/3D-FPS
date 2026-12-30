#pragma once
#include "CoreMinimal.h"

// The native round keeps its normal speed, collision, ammunition and range.
// One launch seed, not random per-frame steering. Pellets occupy jittered
// sectors of a shared fan so they cannot collapse onto a single tracer.
namespace G18PulseArc
{
    inline uint16 LaunchSeed(uint32 FireSequence,const FString& Instance)
    {
        return uint16(HashCombine(GetTypeHash(Instance),FireSequence));
    }

    inline FVector Offset(const FVector& Span,bool Left,uint16 Seed,int32 Pellet,int32 Count,
        const FVector& SurfaceNormal=FVector::ZeroVector)
    {
        const double Length=Span.Size();
        if(Length<5.)return FVector::ZeroVector;
        const FVector Forward=Span/Length;
        FVector Right=FVector::CrossProduct(FVector::UpVector,Forward).GetSafeNormal();
        if(Right.IsNearlyZero())Right=FVector::CrossProduct(FVector::RightVector,Forward).GetSafeNormal();
        FVector Up=FVector::CrossProduct(Forward,Right);
        Count=FMath::Max(1,Count);
        FRandomStream Volley(int32(Seed)+(Left?65536:0));
        FRandomStream Individual(int32(HashCombine(uint32(Volley.GetInitialSeed()),uint32(Pellet)+1u)));
        const double Jitter=Individual.FRandRange(-.24f,.24f);
        const double Sector=(double(Pellet)+.5+Jitter)/Count;
        double Angle=2.*UE_DOUBLE_PI*(Volley.FRand()+Sector);
        // On grazing contacts use the outward half-plane; projecting several
        // inward bends onto its edge would stack them on a wall or floor.
        if(!SurfaceNormal.IsNearlyZero() && FMath::Abs(Forward|SurfaceNormal)<.32)
        {
            Up=FVector::VectorPlaneProject(SurfaceNormal,Forward).GetSafeNormal();
            Right=FVector::CrossProduct(Up,Forward).GetSafeNormal();
            Angle=UE_DOUBLE_PI*(.035+.93*Sector);
        }
        const double Peak=FMath::Min(78.,Length*.063)*Individual.FRandRange(.68f,1.f);
        return (Right*FMath::Cos(Angle)+Up*FMath::Sin(Angle))*Peak;
    }

    inline FVector Direction(FVector ToPoint,FVector Bend,double Travel,double Chord,double Step,FVector Previous)
    {
        const double ToGo=ToPoint.Size();
        if(ToGo<Step*1.35 || ToGo<2.)return ToPoint.GetSafeNormal(UE_SMALL_NUMBER,Previous);
        const double Delta=Step/Chord;
        const double Tail=FMath::Max(0.,1.-Travel/Chord-Delta);
        const FVector Next=ToPoint*(Step/ToGo)+Bend*(4.*Delta*Tail);
        return Next.GetSafeNormal(UE_SMALL_NUMBER,Previous);
    }
}
