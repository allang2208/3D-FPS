#pragma once
#include "CoreMinimal.h"
#include "LanternHuskClothingAsset.h"
#include "DrownedNunClothingAsset.generated.h"

// A mesh build, reimport or cook may regenerate the render mapping after the original bind.
UCLASS()
class FPSGAME_API UDrownedNunClothingAsset : public ULanternHuskClothingAsset
{
    GENERATED_BODY()
public:
#if WITH_EDITOR
    virtual bool BindToSkeletalMesh(USkeletalMesh* Mesh,int32 LODIndex,int32 SectionIndex,int32 ClothLOD) override;
#endif
};
