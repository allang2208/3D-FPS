#pragma once
#include "CoreMinimal.h"

class UStaticMesh;

/** Shared ore shape/size contract for seeded hills and F6 test spawns. */
namespace ProductionOreRocks
{
    inline constexpr int32 ShapeCount=4;
    int32 Shape(uint32 Seed);
    FSoftObjectPath Mesh(const FString& Definition,int32 Shape);
    const TArray<FSoftObjectPath>& AllMeshes();
    /** Subterranean host-rock MI override (zero surface soil blend) for Quarry Cavern large rooms. */
    FSoftObjectPath CavernHostMaterial();
    /** Identify an authored SM_LS_Rock_0{0..3}A_* mesh; sets OutMineral to "" (stone) or *_ore. */
    bool ParseMineralFromMesh(const UStaticMesh* Mesh,FString& OutMineral);
    /** Display name for a rock/ore resource definition ("" or "stone" -> 石块). */
    FString DisplayNameForOre(const FString& OreDefinition);
    /** True for V2.4+ authored ore meshes whose pivot Z=0 is the groundline collar with an underground flared root skirt (Min.Z <= -10 cm). */
    bool HasEmbeddedRoot(const UStaticMesh& Mesh);
    FTransform Placement(const UStaticMesh& Mesh,uint32 Seed,const FVector& Ground,
        const FVector& Normal,bool River=false);
    /** Fit nine bottom-footprint samples to valid ground; retain the candidate XY.
     * Sample returns false for roads, water, voids or a different support surface. */
    bool FitToSurface(const UStaticMesh& Mesh,FTransform& Placement,
        TFunctionRef<bool(const FVector&,double&)> Sample,double BurialCm,double MaxReliefCm);
}
