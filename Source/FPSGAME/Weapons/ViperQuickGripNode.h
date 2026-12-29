#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/BoneReference.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"

// The Viper bash is a hand-led swing, unlike inspect/reload. Restore the relative
// grip *before* the two-way blends, including when the action has full weight.
// One idle evaluation per participating branch, not another evaluation per frame.
struct FViperQuickGripNode final : FAnimNode_Base
{
    FPoseLink Source;
    FPoseLink Reference;
    FBoneReference Gun,Left,Right;
    FTransform Seat=FTransform::Identity;
    bool bEnabled=false,bLeft=false,bSampled=false;

    FViperQuickGripNode()
    {
        Gun.BoneName=TEXT("WPN_root");
        Left.BoneName=TEXT("hand_l");
        Right.BoneName=TEXT("hand_r");
    }
    void Configure(bool Active,bool LeftHand,bool NewIdle)
    {
        if(!Active || !bEnabled || LeftHand!=bLeft || NewIdle)bSampled=false;
        bEnabled=Active;bLeft=LeftHand;
    }
    virtual void Initialize_AnyThread(const FAnimationInitializeContext& C) override
    {
        Source.Initialize(C);
        Reference.Initialize(C);
        bSampled=false;
    }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& C) override
    {
        Source.CacheBones(C);Reference.CacheBones(C);
        const auto& Bones=C.AnimInstanceProxy->GetRequiredBones();
        for(auto* Bone:{&Gun,&Left,&Right})
            if(Bones.GetReferenceSkeleton().FindBoneIndex(Bone->BoneName)!=INDEX_NONE)
                Bone->Initialize(Bones);
        bSampled=false;
    }
    virtual void Update_AnyThread(const FAnimationUpdateContext& C) override
    {
        Source.Update(C);
        if(bEnabled&&!bSampled)Reference.Update(C);
    }
    virtual void Evaluate_AnyThread(FPoseContext& Out) override
    {
        Source.Evaluate(Out);
        if(!bEnabled)return;
        const auto& Bones=Out.Pose.GetBoneContainer();
        const FBoneReference& Palm=bLeft?Left:Right;
        if(!Gun.IsValidToEvaluate(Bones)||!Palm.IsValidToEvaluate(Bones))return;
        const auto G=Gun.GetCompactPoseIndex(Bones);
        const auto H=Palm.GetCompactPoseIndex(Bones);
        const auto Parent=Bones.GetParentBoneIndex(G);
        const auto World=[&Bones](const FCompactPose& Pose,FCompactPoseBoneIndex Bone)
        {
            FTransform T=FTransform::Identity;
            for(;Bone.IsValid();Bone=Bones.GetParentBoneIndex(Bone))T*=Pose[Bone];
            return T;
        };
        if(!bSampled)
        {
            FPoseContext Rest(Out);Reference.Evaluate(Rest);
            const FTransform Hand=World(Rest.Pose,H);
            if(Hand.GetScale3D().GetAbsMin()<UE_SMALL_NUMBER)return;
            Seat=World(Rest.Pose,G).GetRelativeTransform(Hand);
            if(Seat.ContainsNaN())return;
            bSampled=true;
        }
        const FTransform Hand=World(Out.Pose,H);
        const FTransform Base=World(Out.Pose,Parent);
        if(Hand.GetScale3D().GetAbsMin()<UE_SMALL_NUMBER || Base.GetScale3D().GetAbsMin()<UE_SMALL_NUMBER)return;
        const FTransform Local=(Seat*Hand).GetRelativeTransform(Base);
        // Preserve authored visibility scale, the slide and every other mechanical
        // track. This does not move the hit probe or the supporting hand.
        Out.Pose[G].SetTranslation(Local.GetTranslation());
        Out.Pose[G].SetRotation(Local.GetRotation().GetNormalized());
    }
};
