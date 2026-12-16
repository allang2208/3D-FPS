#pragma once

#include "CoreMinimal.h"
#include "ClothingAsset.h"
#include "LanternHuskClothingAsset.generated.h"

/**
 * Dedicated LanternHusk cloth asset matching UWitchRebuiltClothingAsset's bounded prism solver,
 * upgraded with a Zero-Fallback Interior Barycentric Lock for dynamic hem vertices so no hem vertex
 * can EVER fall back to rigid skeletal skinning (0xffff) and shoot a detached needle spike during
 * fast 340 cm/s Chase sprints or wide combat lunges.
 */
UCLASS()
class FPSGAME_API ULanternHuskClothingAsset : public UClothingAssetCommon
{
	GENERATED_BODY()

public:
#if WITH_EDITOR
	virtual TArray<TPair<FText, FText>> GetStats() const override;
	void InitializeSimulationFrom(UClothingAssetCommon* Extracted);
	virtual bool BindToSkeletalMesh(USkeletalMesh* InSkelMesh, int32 InMeshLodIndex, int32 InSectionIndex, int32 InAssetLodIndex) override;
#endif
};
