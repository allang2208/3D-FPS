#pragma once

#include "CoreMinimal.h"

class AForestVillageRegion;
class UInstancedStaticMeshComponent;

// Baked instance order is usable only with the matching live XY rules,
// component pose and complete ordered instance buffer. Unknown data uses the original predicate.
class FForestEntryReplacementIndex
{
public:
    explicit FForestEntryReplacementIndex(const AForestVillageRegion& Region);
    bool Find(const UInstancedStaticMeshComponent& Part,bool Tree,TArray<int32>& Out);

private:
    bool TreeRulesMatch=false;
    bool RockRulesMatch=false;
};
