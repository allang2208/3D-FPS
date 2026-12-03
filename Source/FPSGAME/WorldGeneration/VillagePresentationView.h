#pragma once

#include "CoreMinimal.h"

class UWorld;

namespace VillagePresentationView
{
    // Distance scaled by front-cone FOV and narrow physical-scope magnification (for geometry/appearance LOD).
    double Distance(UWorld& World, const FVector& Center, double Radius = 0., bool* HasView = nullptr);
    // Physical distance guarded against ADS/scope magnification blow-up (for VSM shadows, HWRT BLAS, light flicker).
    double BudgetDistance(UWorld& World, const FVector& Center, double Radius = 0., bool* HasView = nullptr);
    bool ClosestEye(UWorld& World,const FVector& Center,double Radius,FVector& Eye,double& FovScale);
    struct FCanopyView
    {
        TArray<FVector4d, TInlineAllocator<2>> EyesAndScales;
        TArray<FVector, TInlineAllocator<2>> Forwards;
        bool bScoped = false;
        bool Update(UWorld& World, bool& bDiscontinuity);
    };
}
