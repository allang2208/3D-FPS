#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "AshInventory.generated.h"

UCLASS()
class UAshInventory : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Ash")
    static FString Inspect(UObject* Object,USkeletalMesh* Reference);
    UFUNCTION(BlueprintCallable,Category="Ash")
    static int32 Refit(UStaticMesh* Mesh);
    UFUNCTION(BlueprintCallable,Category="Ash")
    static bool ExportPad(UStaticMesh* Mesh,const FString& Prefix);
};
