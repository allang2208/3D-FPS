#pragma once

#include "CoreMinimal.h"

class FJsonObject;
struct FHedgeNurseryGrid;
class UHierarchicalInstancedStaticMeshComponent;

namespace HedgeMazeLeafLitter
{
using FPool = UHierarchicalInstancedStaticMeshComponent;
using FPools = TMap<FName, TObjectPtr<FPool>>;
using FMakePool = TFunctionRef<FPool*(const FString&, float)>;

// Consumes finished geometry in world space and writes only the decorative HISM pools.
void Scatter(const FJsonObject& Recipe, const FHedgeNurseryGrid& Nursery, int32 Seed, FVector Origin, double Grid,
    const FPools& Pools, const TArray<TPair<FIntPoint, int32>>& Paving, const TSet<FIntPoint>& Mud,
    const TArray<FVector2D>& Portals, const TOptional<FVector>& Fountain, FMakePool MakePool);
}
