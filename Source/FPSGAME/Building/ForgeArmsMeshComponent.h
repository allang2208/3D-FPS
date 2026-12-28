#pragma once
#include "CoreMinimal.h"
#include "../WorldGeneration/VillageOilArmsMeshComponent.h"
#include "ForgeArmsMeshComponent.generated.h"

class UFPSArmJointCorrectiveComponent;

/** Workstation-owned arms. Keep native component-space station poses and morph support. */
UCLASS()
class FPSGAME_API UForgeArmsMeshComponent : public UVillageOilArmsMeshComponent
{
    GENERATED_BODY()
public:
    void CommitStationPose(const TArray<FTransform>& StationPose,const TArray<int32>& ArmBones);
private:
    UPROPERTY(Transient) TObjectPtr<UFPSArmJointCorrectiveComponent> StationCorrectives;
};
