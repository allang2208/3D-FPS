#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "VillageWallRootDressing.generated.h"

class ATemperateHillsWorld;
class UDecalComponent;
class UInstancedStaticMeshComponent;
class UStaticMesh;

/**
 * Chapel-inspired wall-root grounding for all village buildings (except OldChapel, which owns SM_ChapelFoundation):
 *   1. Stepped two-course cut-stone foundation plinths (SM_VillagePlinthBay / Corner, M_ChapelFooting SoilLine)
 *      deeply buried (-58 cm) and cleanly interrupted at every doorway and open arcade bay.
 *   2. Organic Chapel-earth wall-foot ground-wear decals (M_DefenseGroundWear) adapting to ruined/repaired states.
 *   3. Sheltered corner spalled stone chips, embedded pebbles, and restrained grass/herb tufts strictly clearing
 *      every doorway, flagstone walk, road, and workspace.
 */
UCLASS()
class FPSGAME_API UVillageWallRootDressing : public USceneComponent
{
    GENERATED_BODY()
public:
    UVillageWallRootDressing();

    static void AddAssetPaths(TArray<FSoftObjectPath>& Paths);

    void InitializeForWorld(ATemperateHillsWorld& InWorld);
    void Refresh();
    void ClearAll();

protected:
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    TWeakObjectPtr<ATemperateHillsWorld> HillsWorld;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UInstancedStaticMeshComponent>> InstancedGroups;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UDecalComponent>> WearDecals;

    uint32 LastStateHash = 0;
    bool bHasBuilt = false;
};
