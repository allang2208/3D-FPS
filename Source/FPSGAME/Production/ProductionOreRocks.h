#pragma once
#include "CoreMinimal.h"

class UStaticMesh;

/** Shared ore shape/size contract for seeded hills and F6 test spawns. */
namespace ProductionOreRocks
{
    inline constexpr int32 ShapeCount=4;
    int32 Shape(uint32 Seed);
    /** Returns SM_LS_Rock_0{0..3}A_{Stone,Iron,Copper,Silver,Gold}. Empty Definition returns invalid path. */
    FSoftObjectPath Mesh(const FString& Definition,int32 Shape);
    /** All 20 authored rock & ore vein variants (Stone + Iron/Copper/Silver/Gold x 4 shapes). */
    const TArray<FSoftObjectPath>& AllMeshes();
    /** Subterranean host-rock MI override (zero surface soil blend) for Quarry Cavern large rooms. */
    FSoftObjectPath CavernHostMaterial();
    /** Identify an authored SM_LS_Rock_0{0..3}A_* mesh; sets OutMineral to "" (stone) or *_ore. */
    bool ParseMineralFromMesh(const UStaticMesh* Mesh,FString& OutMineral);
    // The river/lake palette contains non-minable scatter too. Never infer this from the
    // "rock" substring or editor-only tags. The mixed cobble mesh needs an instance size test.
    enum class EShoreRock : uint8 { None, Boulder, Shelf, Cobble };
    EShoreRock ShoreRock(const UStaticMesh* Mesh);
    inline constexpr double ShoreMinSpanCm=100.;
    inline constexpr double GraniteImportScale=1.25;
    bool CanMineShore(const UStaticMesh& Mesh,const FTransform& Pose);
    // World dimensions along the mesh axes (centimetres), excluding the buried root.
    FVector HarvestSize(const UStaticMesh& Mesh,const FTransform& Pose);
    int32 StoneYield(const FVector& Size);
    /** Display name for a rock/ore resource definition ("" or "stone" -> 石块). */
    FString DisplayNameForOre(const FString& OreDefinition);
    /** True for V2.4+ authored ore meshes whose pivot Z=0 is the groundline collar with an underground flared root skirt (Min.Z <= -10 cm). */
    bool HasEmbeddedRoot(const UStaticMesh& Mesh);
    FTransform Placement(const UStaticMesh& Mesh,uint32 Seed,const FVector& Ground,
        const FVector& Normal,bool River=false);
    /** Placement with explicit scale tier: bHeroPillar=true yields a 1.9–2.2 m landmark hero outcrop visible over shrubs/grass. */
    FTransform PlacementWithTier(const UStaticMesh& Mesh,uint32 Seed,const FVector& Ground,
        const FVector& Normal,bool River,bool bHeroPillar);
    /** Deterministic authored-size placement (used for Village Tavern forecourt one-time tutorial rubble stones). */
    FTransform PlacementWithExactSize(const UStaticMesh& Mesh,uint32 Seed,const FVector& Ground,
        const FVector& Normal,double TargetWidthCm,double TargetHeightCm);
    /** Fit nine bottom-footprint samples to valid ground; retain the candidate XY.
     * Sample returns false for roads, water, voids or a different support surface. */
    bool FitToSurface(const UStaticMesh& Mesh,FTransform& Placement,
        TFunctionRef<bool(const FVector&,double&)> Sample,double BurialCm,double MaxReliefCm);
}
