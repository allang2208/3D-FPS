#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OverUnderBarrelAuthoring.generated.h"

class USkeletalMesh;

// Editor authoring bridge for the AP725 importer. Never modifies the shared skeleton.
UCLASS()
class UOverUnderBarrelAuthoring : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="FPSGAME|Authoring", meta=(DevelopmentOnly))
    static bool FitShortBarrel(USkeletalMesh* Mesh, float ShiftCm);
};
