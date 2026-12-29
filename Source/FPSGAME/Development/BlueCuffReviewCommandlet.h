#pragma once
#include "Commandlets/Commandlet.h"
#include "Components/SkeletalMeshComponent.h"
#include "BlueCuffReviewCommandlet.generated.h"

/** Transient A/B scene, shared pose and camera for both sleeves. */
UCLASS()
class UBlueCuffReviewCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};

/** Isolated synchronous writer for the commandlet's non-ticking preview world. */
UCLASS(Transient, NotBlueprintable)
class UViewClothTimingMesh : public USkeletalMeshComponent
{
    GENERATED_BODY()
public:
#if WITH_EDITOR
    void WriteTimingPose();
#endif
};
