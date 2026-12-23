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
        int32 Clavicle = INDEX_NONE, Upper = INDEX_NONE, UpperTwist1 = INDEX_NONE, UpperTwist2 = INDEX_NONE, Lower = INDEX_NONE, Hand = INDEX_NONE;
        TArray<int32> UpperBones, LowerBones;
    };
    FArm Arms[2];
    TSharedPtr<FASH12SupportArm> Oden;
    TSharedPtr<FResonanceSupport> Resonance;
    FQuat PKMCamRetreat = FQuat::Identity;
    double PKMLastTime = -1.;
    TWeakObjectPtr<USkeletalMesh> CachedMesh;
    TWeakObjectPtr<UCameraComponent> Camera;
    TWeakObjectPtr<UFPSModularOutfitComponent> Outfit;
    void Cache(USkeletalMeshComponent& Mesh);
    void ResetPKM() { PKMCamRetreat = FQuat::Identity; PKMLastTime = -1.; }
};
