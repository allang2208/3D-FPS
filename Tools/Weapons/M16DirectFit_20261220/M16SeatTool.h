#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "M16SeatTool.generated.h"

UCLASS()
class UM16SeatTool : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Armory")
    static int32 FitFrame(USkeletalMesh* Mesh, UMaterialInterface* Rail);
};
