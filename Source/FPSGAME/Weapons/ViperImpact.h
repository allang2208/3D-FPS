#pragma once

#include "CoreMinimal.h"

class UWorld;
struct FHitResult;

enum class EFPSImpactSurface : uint8 { Metal, Wood, Stone, Dirt, Glass, Flesh, Water, Unknown };

/** Visual contact captured while the victim and its collision material still exist.
 *  This never holds an actor, applies poison or authorizes a gameplay hit. */
struct FViperImpact
{
    EFPSImpactSurface Surface=EFPSImpactSurface::Unknown;
    bool bMonster=false;

    static FViperImpact Capture(UWorld* World,const FHitResult& Hit);
    bool CanSplash() const
    {
        return bMonster || Surface==EFPSImpactSurface::Metal || Surface==EFPSImpactSurface::Stone
            || Surface==EFPSImpactSurface::Glass || Surface==EFPSImpactSurface::Wood;
    }
    static bool Play(UWorld* World,const FVector& Point,const FVector& Normal,const FVector& Travel,bool bBody);
};
