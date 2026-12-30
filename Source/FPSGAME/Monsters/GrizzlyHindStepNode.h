#pragma once
#include "CoreMinimal.h"
#include "BoneControllers/AnimNode_SkeletalControlBase.h"

class AGrizzlyBearMonster;
class UQuadrupedTemplateAnimInstance;
class USkeletalMesh;

// Rear contact layer for the grizzly's variable-length melee advances.
// Prepare owns world-space plants. Evaluation only consumes component-space data.
struct FGrizzlyHindStepNode : FAnimNode_SkeletalControlBase
{
    FGrizzlyHindStepNode();
    void Prepare(const AGrizzlyBearMonster* Bear,const UQuadrupedTemplateAnimInstance* Anim,float Dt);
protected:
    virtual void InitializeBoneReferences(const FBoneContainer& Bones) override;
    virtual bool IsValidToEvaluate(const USkeleton*,const FBoneContainer& Bones) override;
    virtual void EvaluateSkeletalControl_AnyThread(FComponentSpacePoseContext& Output,TArray<FBoneTransform>& Out) override;
private:
    struct FPlant
    {
        FVector Pad=FVector::ZeroVector;
        FVector Normal=FVector::UpVector;
        FQuat Heading=FQuat::Identity;
    };
    struct FLeg
    {
        FBoneReference Chain[5]; // thigh, shin, hock, paw, toe
        FVector Stance=FVector::ZeroVector, Hock=FVector::ZeroVector;
        FQuat PawBind=FQuat::Identity, ToeBind=FQuat::Identity;
        float Side=1.f;
        FPlant Plant,Landing;
        FVector LastHome=FVector::ZeroVector,Velocity=FVector::ZeroVector;
        FVector GoalCS=FVector::ZeroVector;
        FQuat RollCS=FQuat::Identity,ToeCS=FQuat::Identity;
    };
    FLeg Legs[2];
    FBoneReference Pelvis,Spine;
    TWeakObjectPtr<USkeletalMesh> CachedMesh;
    FVector ForwardCS=FVector::ForwardVector,RightCS=FVector::RightVector;
    FVector PelvisDelta=FVector::ZeroVector;
    FTransform Frame=FTransform::Identity;
    FName LastAction;
    float LastKey=0.f,Phase=0.f,Duration=.2f,Stride=0.f,Load=0.f,Weight=0.f;
    int32 Swing=INDEX_NONE,NextFoot=0;
    bool bReady=false,bEngaged=false;
    void CacheReference(USkeletalMesh* Asset);
};
