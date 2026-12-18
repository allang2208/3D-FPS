#pragma once

#include "Animation/AnimInstanceProxy.h"
#include "Animation/BoneReference.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "HK416HeavyHydraulic.h"

// First-person overlay for one cosmetic body only. The source clips, alternate
// grips, forearm twist, wrist and four supporting fingers keep their authored pose.
struct FHK416HydraulicThumbNode : FAnimNode_Base
{
    FPoseLink Source;

    void Configure(const USkeletalMeshComponent& Mesh)
    {
        auto* Asset = Mesh.GetSkeletalMeshAsset();
        if (Asset && Cached.Get() == Asset) return;
        Cached = Asset;
        bActive = HK416HeavyHydraulic::MatchesMesh(Asset);
    }

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override
    {
        Source.Initialize(Context);
    }

    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override
    {
        Source.Update(Context);
    }

    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        const auto& Required = Context.AnimInstanceProxy->GetRequiredBones();
        Root.BoneName = TEXT("WPN_root");
        Thumb.BoneName = TEXT("thumb_01_l");
        Tip.BoneName = TEXT("thumb_03_l");
        bReady = Root.Initialize(Required) && Thumb.Initialize(Required) && Tip.Initialize(Required);
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if (!bActive || !bReady) return;
        auto& Pose = Output.Pose;
        const auto& Required = Pose.GetBoneContainer();
        if (!Root.IsValidToEvaluate(Required) || !Thumb.IsValidToEvaluate(Required)
            || !Tip.IsValidToEvaluate(Required)) return;
        const auto Component = [&Pose](FCompactPoseBoneIndex I)
        {
            FTransform T = Pose[I];
            for (auto P = Pose.GetParentBoneIndex(I); P.GetInt() != INDEX_NONE; P = Pose.GetParentBoneIndex(P))
                T = T * Pose[P];
            return T;
        };
        const auto ThumbIndex = Thumb.GetCompactPoseIndex(Required);
        const auto Parent = Pose.GetParentBoneIndex(ThumbIndex);
        if (Parent.GetInt() == INDEX_NONE) return;
        const FTransform Frame = Component(Root.GetCompactPoseIndex(Required));
        const FTransform Base = Component(Parent);
        FTransform& Local = Pose[ThumbIndex];
        // Fade out on release by pose, not by sequence name or a frame timer.
        // InverseTransformPosition removes the scale of the FBX source root.
        const FVector P = Frame.InverseTransformPosition(Base.TransformPosition(Local.GetLocation()));
        const FVector Q = Frame.InverseTransformPosition(Component(Tip.GetCompactPoseIndex(Required)).GetLocation());
        const float Error = float(FMath::Max(FVector::Dist(P,FVector(.0451,.16544,.02423)),
                                             FVector::Dist(Q,FVector(.0144,.21884,.06443))));
        const float Blend = 1.f - FMath::SmoothStep(.012f, .065f, Error);
        if (Blend <= UE_SMALL_NUMBER) return;
        const FVector Axis = Base.InverseTransformVectorNoScale(Frame.GetUnitAxis(EAxis::Z));
        const FQuat Correction(Axis, FMath::DegreesToRadians(-23.3f * Blend));
        Local.SetRotation((Correction * Local.GetRotation()).GetNormalized());
    }
private:
    FBoneReference Root, Thumb, Tip;
    TWeakObjectPtr<USkeletalMesh> Cached;
    bool bActive = false;
    bool bReady = false;
};
