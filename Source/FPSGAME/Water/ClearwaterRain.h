#pragma once
#include "CoreMinimal.h"

class UMaterialInterface;
class UStaticMeshComponent;
class UWorld;

namespace ClearwaterRain
{
    bool Active(const UWorld* World);
    UMaterialInterface* Select(const UWorld* World, UMaterialInterface* Original);
    void Apply(UStaticMeshComponent* Component, int32 Slot=0);
    bool HasPatch(FName Material);
}
