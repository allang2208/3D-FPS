#pragma once

#include "CoreMinimal.h"

struct FASH12SupportArm;
struct FResonanceSupport;
class UCameraComponent;
class UFPSModularOutfitComponent;
class USkeletalMesh;
class USkeletalMeshComponent;

/** Camera-space support for thick first-person sleeves; hands remain authored. */
struct FFPSOutfitArmClearance
{
    void Apply(USkeletalMeshComponent& Mesh, TArray<FTransform>& Pose, bool bLeftOverridden);

private:
    struct FArm
    {
        int32 Upper = INDEX_NONE, Lower = INDEX_NONE, Hand = INDEX_NONE;
        TArray<int32> UpperBones, LowerBones;
    };
    FArm Arms[2];
    TSharedPtr<FASH12SupportArm> Oden;
    TSharedPtr<FResonanceSupport> Resonance;
    TWeakObjectPtr<USkeletalMesh> CachedMesh;
    TWeakObjectPtr<UCameraComponent> Camera;
    TWeakObjectPtr<UFPSModularOutfitComponent> Outfit;
    void Cache(USkeletalMeshComponent& Mesh);
};
