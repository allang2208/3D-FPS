#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "ASH12EclipseAssetTools.generated.h"

class USkeletalMesh;

/** Editor authoring bridge for the R3 art source. Saves only through the project Python import step. */
UCLASS()
class FPSGAME_API UASH12EclipseAssetTools : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="FPSGAME|Authoring")
    static bool PopulateEclipseMesh(USkeletalMesh* Mesh);
};
