#include "FPSOutfitRobeAnimInstance.h"
#include "FPSOwnerHemJump.h"
#include "Animation/AnimInstanceProxy.h"
#include "AnimNodes/AnimNode_CopyPoseFromMesh.h"
#include "Components/SkeletalMeshComponent.h"

namespace FPSRobeAnimation
{
struct FProxy : FAnimInstanceProxy
{
    FAnimNode_CopyPoseFromMesh Copy;
    TUniquePtr<FFPSOwnerHemJump> OwnerHem;
    explicit FProxy(UAnimInstance* Instance):FAnimInstanceProxy(Instance)
    {Copy.bUseAttachedParent=false;Copy.bUseMeshPose=false;}
    virtual void PreUpdate(UAnimInstance* Instance,float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(Instance,DeltaSeconds);
        auto* Part=Instance->GetSkelMeshComponent();
        auto* Parent=Part?Cast<USkeletalMeshComponent>(Part->GetAttachParent()):nullptr;
        // The owner-only body is an anchor. Its leader already contains the
        // final world pose, including the existing IK and pelvis adjustment.
        Copy.SourceMeshComponent=Parent&&Parent->LeaderPoseComponent.IsValid()
            ?Cast<USkeletalMeshComponent>(Parent->LeaderPoseComponent.Get()):Parent;
        // Game-thread pre-update precedes this component's cloth tick. Never
        // install a filter on the world body, a mirror copy or a remote pawn.
        if(Parent&&Part->bOnlyOwnerSee&&Parent->ComponentHasTag(TEXT("FirstPersonLowerBody")))
        {
            if(!OwnerHem)OwnerHem=MakeUnique<FFPSOwnerHemJump>();
            OwnerHem->Update(*Part,DeltaSeconds);
        }
    }
    virtual FAnimNode_Base* GetCustomRootNode() override {return &Copy;}
    virtual void GetCustomNodes(TArray<FAnimNode_Base*>& Nodes) override {Nodes.Add(&Copy);}
};
}
FAnimInstanceProxy* UFPSOutfitRobeAnimInstance::CreateAnimInstanceProxy(){return new FPSRobeAnimation::FProxy(this);}
void UFPSOutfitRobeAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy){delete Proxy;}
