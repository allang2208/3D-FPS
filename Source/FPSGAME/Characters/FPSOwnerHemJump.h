#pragma once

#include "FPSViewClothJump.h"

class UClothingAssetCommon;
class UChaosClothingInteractor;
class USkeletalMesh;
class USkeletalMeshComponent;

/** Per owner-only clothing component, before Chaos consumes the new pose. */
struct FFPSOwnerHemJump
{
    static bool Enabled();
    void Update(USkeletalMeshComponent& Part,float Delta);
private:
    struct FPanel
    {
        TWeakObjectPtr<UClothingAssetCommon> Asset;
        TWeakObjectPtr<UChaosClothingInteractor> LastInteractor;
        FVector LastScale=FVector::ZeroVector;
    };
    TWeakObjectPtr<USkeletalMesh> BoundMesh;
    TArray<FPanel,TInlineAllocator<2>> Panels;
    FFPSViewClothJump Jump;
    FVector PreviousLocation=FVector::ZeroVector;
    uint64 LastFrame=0;
    float Remaining=0.f,PriorWeight=0.f,Weight=0.f;
    bool bHaveLocation=false;

    void Bind(USkeletalMesh* Mesh);
    void Apply(USkeletalMeshComponent& Part,float Response);
};
