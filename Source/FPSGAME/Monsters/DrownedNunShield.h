#pragma once
#include "CoreMinimal.h"
#include "CollisionQueryParams.h"

struct FColdSteelSkillShot;

// Only actual firearm segments enter here. No shared visibility collider: aim, spells,
// arrows, AI perception, melee sweeps and movement still see the normal character.
namespace DNWard
{
    bool Trace(UWorld* World,AActor* Source,FHitResult& Hit,const FVector& Start,const FVector& End,
        ECollisionChannel Channel,const FCollisionQueryParams& Query);
    bool Stop(const FHitResult& Hit,AActor* Shooter,float Damage,const FVector& Direction,
        const FColdSteelSkillShot& Shot,bool Cosmetic=false);
    void Landed(const FHitResult& Hit,AActor* Shooter,float Applied,const FColdSteelSkillShot& Shot,double Stamp=-1.);
    bool ClipReport(FHitResult& Hit,AActor* Shooter,double Stamp);
    inline const FName SurfaceName(TEXT("DNWaterWard"));
}
