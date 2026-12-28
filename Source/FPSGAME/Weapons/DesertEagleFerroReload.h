#pragma once

#include "DesertEagleFerro.h"
#include "PistolDualAimNode.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"

// Only guide the magazine while it is passing through the Ferro grip.
// Animation time is in the original 60 Hz clip, independent of the current play rate.
struct FFerroMagazinePose : FAnimNode_Base
{
    FPoseLink Source;
    FBoneReference Gun, Magazine, Spare;
    bool bActive = false, bDual = false, bEmpty = false, bExtended = false;
    float Frame = 0.f;

    FFerroMagazinePose()
    {
        Gun.BoneName = TEXT("WPN_root");
        Magazine.BoneName = TEXT("WPN_SOCKET_Magazine");
        Spare.BoneName = TEXT("DE_MagazineB");
    }
    void Configure(USkeletalMeshComponent* Host, const UAnimSequence* Clip, float Time, float Weight)
    {
        bActive = false;
        if (!Host || !Clip || Weight <= SMALL_NUMBER || !DesertEagleFerro::IsMesh(Host->GetSkeletalMeshAsset())) return;
        const FString Name = Clip->GetName();
        bEmpty = Name.EndsWith(TEXT("_reload_empty"));
        bActive = bEmpty || Name.EndsWith(TEXT("_reload"));
        bDual = Name.StartsWith(TEXT("A_Dual_DE50_"));
        const int32 MagSlot = Host->GetMaterialIndex(TEXT("M_DE50_Magazine"));
        bExtended = MagSlot != INDEX_NONE && !Host->IsMaterialSectionShown(MagSlot, 0);
        Frame = Time * 60.f;
    }
    // Local animation keys for the two-magazine handoff. Move the loose magazine
    // only, transferring the offset to the outgoing one as the hand rolls over.
    float HandoffOffset(bool bIncoming) const
    {
        if (bEmpty || bDual || Frame <= 33.f || Frame >= 78.f) return 0.f;
        if (!bExtended)
        {
            if (bIncoming) return 0.f;
            return .26f * FMath::SmoothStep(55.f,59.f,Frame) * (1.f - FMath::SmoothStep(60.f,64.f,Frame));
        }
        struct FKey { float At, Offset; };
        static constexpr FKey Keys[] = {
            {33,0},{37,.24f},{40,.12f},{42,.24f},{44,1.13f},{47,.31f},
            {50,.27f},{52,.36f},{54,.76f},{57,1.58f},{60,1.81f},{63,.63f},
            {67,.86f},{69,.80f},{70,.79f},{72,1.49f},{75,.16f},{78,0}
        };
        const float Transfer = FMath::SmoothStep(48.f,54.f,Frame);
        for (int32 K=1; K<UE_ARRAY_COUNT(Keys); ++K)
        {
            if (Frame > Keys[K].At) continue;
            const float T = FMath::SmoothStep(Keys[K-1].At, Keys[K].At, Frame);
            return (bIncoming ? Transfer - 1.f : Transfer) * FMath::Lerp(Keys[K-1].Offset, Keys[K].Offset, T);
        }
        return 0.f;
    }
    virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override { Source.Initialize(Context); }
    virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override { Source.Update(Context); }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override
    {
        Source.CacheBones(Context);
        const auto& Bones = Context.AnimInstanceProxy->GetRequiredBones();
        for (auto* Bone : {&Gun, &Magazine, &Spare})
            if (Bones.GetReferenceSkeleton().FindBoneIndex(Bone->BoneName) != INDEX_NONE) Bone->Initialize(Bones);
    }
    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if (!bActive) return;
        const auto& Bones = Output.Pose.GetBoneContainer();
        if (!Gun.IsValidToEvaluate(Bones)) return;
        const auto& Pose = Output.Pose;
        const FTransform Root = FPistolDualAimNode::ComponentPose(Pose, Gun.GetCompactPoseIndex(Bones));
        const auto Guide = [&](const FBoneReference& Bone, float Influence)
        {
            const float Handoff = HandoffOffset(Bone.BoneName == Spare.BoneName);
            if ((Influence <= SMALL_NUMBER && FMath::IsNearlyZero(Handoff)) || !Bone.IsValidToEvaluate(Bones)) return;
            const auto Index = Bone.GetCompactPoseIndex(Bones);
            const auto Parent = Pose.GetParentBoneIndex(Index);
            if (Parent.GetInt() == INDEX_NONE) return;
            FTransform Mag = FPistolDualAimNode::ComponentPose(Pose, Index);
            if (Mag.GetScale3D().GetMax() < Root.GetScale3D().GetMax() * .5) return;
            // Component-space centimetres account for the different armature scales.
            const FVector Seat(0., -4.525, -10.42);
            const FVector Delta = Root.GetRotation().UnrotateVector(Mag.GetLocation() - Root.GetLocation()) - Seat;
            const double Travel = bDual ? Delta.Size() : FMath::Max(0., -Delta.Z);
            const double Alpha = Influence * (1. - FMath::SmoothStep(13.8, 17., Travel));
            if (Alpha <= SMALL_NUMBER && FMath::IsNearlyZero(Handoff)) return;
            const FVector Aligned = Seat + FVector(0., -.22 * Travel, -Travel);
            const FVector Target = Root.GetLocation() + Root.GetRotation().RotateVector(Aligned);
            Mag.SetLocation(FMath::Lerp(Mag.GetLocation(), Target, Alpha) + Root.GetRotation().GetAxisX()*Handoff);
            Mag.SetRotation(FQuat::Slerp(Mag.GetRotation(), Root.GetRotation(), Alpha).GetNormalized());
            Output.Pose[Index] = Mag.GetRelativeTransform(FPistolDualAimNode::ComponentPose(Pose, Parent));
            Output.Pose[Index].NormalizeRotation();
        };
        if (bDual) Guide(Magazine, 1.f);
        else if (bEmpty)
            Guide(Magazine, 1.f - FMath::SmoothStep(16.f,20.f,Frame) + FMath::SmoothStep(48.f,55.f,Frame));
        else
        {
            // In a retained reload the second magazine is in the other hand first.
            Guide(Magazine, 1.f - FMath::SmoothStep(44.f,49.f,Frame));
            Guide(Spare, FMath::SmoothStep(50.f,59.f,Frame));
        }
    }
};
