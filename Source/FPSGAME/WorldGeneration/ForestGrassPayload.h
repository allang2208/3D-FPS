#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ForestGrassPayload.generated.h"

class UPCGGraph;

/** Byte-exact consecutive tiles of the authored grass lattice, stored outside the map. */
UCLASS()
class FPSGAME_API UForestGrassPayload : public UDataAsset
{
    GENERATED_BODY()
public:
    UPROPERTY() TArray<uint8> Mask;
};

USTRUCT()
struct FForestGrassPages
{
    GENERATED_BODY()

    static constexpr int32 TilesPerPage=128;
    UPROPERTY() TSoftObjectPtr<UPCGGraph> Graph;
    UPROPERTY() TArray<TSoftObjectPtr<UForestGrassPayload>> Pages;
};
