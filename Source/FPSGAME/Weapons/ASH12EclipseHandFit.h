#pragma once

#include "Animation/AnimInstanceProxy.h"
#include "Animation/BoneReference.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "ASH12Eclipse.h"

// Last local pose layer before mirroring. Only the Eclipse body gets these
// corrections. All location keys, forearms and the authored prop track survive.
struct FEclipseHandFitNode : FAnimNode_Base
{
    FPoseLink Source;
    enum EJoint : uint8 {
        Root, Slider, Support, LeftThumb, LeftTip, Wrist, Index, IndexMid, IndexEnd,
        Middle, MiddleMid, MiddleEnd, Thumb, ThumbMid, ThumbEnd, Ring, RingMid, RingEnd, Count
    };
    FBoneReference Bones[Count];
    TWeakObjectPtr<USkeletalMesh> Cached;
    FTransform ArtToRoot=FTransform::Identity;
    FVector SliderRest=FVector::ZeroVector;
    bool bActive=false;

    void Configure(const USkeletalMeshComponent& Mesh)
    {
        const auto* Asset=Mesh.GetSkeletalMeshAsset();
        if(Asset && Cached.Get()==Asset)return;
        Cached=Mesh.GetSkeletalMeshAsset();
        bActive=ASH12Eclipse::InstalledOn(&Mesh);
        if(!bActive || !Asset)return;
        const auto& Ref=Asset->GetRefSkeleton();
        auto Bind=[&](const TCHAR* Key)
        {
            FTransform T=FTransform::Identity;
            int32 I=Ref.FindBoneIndex(FName(Key));
            if(I==INDEX_NONE)bActive=false;
            for(;I!=INDEX_NONE;I=Ref.GetParentIndex(I))T*=Ref.GetRefBonePose()[I];
            return T;
        };
        const FTransform Rear=Bind(TEXT("WPN_RearSight"));
        const FVector Axis=Bind(TEXT("WPN_FrontSight")).GetLocation()-Rear.GetLocation();
        if(Axis.IsNearlyZero()){bActive=false;return;}
        const FTransform Frame(FRotationMatrix::MakeFromXZ(Axis,Rear.GetRotation().GetAxisZ()).ToQuat(),Rear.GetLocation());
        ArtToRoot=Frame.GetRelativeTransform(Bind(TEXT("WPN_root")));
        SliderRest=Frame.InverseTransformPosition(Bind(TEXT("WPN_ChargingHandle")).GetLocation());
    }
    virtual void Initialize_AnyThread(const FAnimationInitializeContext& C)override{Source.Initialize(C);}
    virtual void Update_AnyThread(const FAnimationUpdateContext& C)override{Source.Update(C);}
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& C)override
    {
        Source.CacheBones(C);
        static const TCHAR* Keys[]={
            TEXT("WPN_root"),TEXT("WPN_ChargingHandle"),TEXT("hand_l"),TEXT("thumb_01_l"),TEXT("thumb_03_l"),
            TEXT("hand_r"),TEXT("index_01_r"),TEXT("index_02_r"),TEXT("index_03_r"),
            TEXT("middle_01_r"),TEXT("middle_02_r"),TEXT("middle_03_r"),
            TEXT("thumb_01_r"),TEXT("thumb_02_r"),TEXT("thumb_03_r"),
            TEXT("ring_01_r"),TEXT("ring_02_r"),TEXT("ring_03_r")};
        static_assert(UE_ARRAY_COUNT(Keys)==Count);
        const auto& Required=C.AnimInstanceProxy->GetRequiredBones();
        for(int32 J=0;J<Count;++J)
        {
            Bones[J].BoneName=FName(Keys[J]);
            Bones[J].Initialize(Required);
        }
    }
    virtual void Evaluate_AnyThread(FPoseContext& Output)override
    {
        Source.Evaluate(Output);
        if(!bActive)return;
        auto& Pose=Output.Pose;
        const auto& Required=Pose.GetBoneContainer();
        auto Valid=[&](EJoint J){return Bones[J].IsValidToEvaluate(Required);};
        if(!Valid(Root))return;
        auto IndexOf=[&](EJoint J){return Bones[J].GetCompactPoseIndex(Required);};
        auto Space=[&](FCompactPoseBoneIndex I)
        {
            FTransform T=Pose[I];
            for(auto P=Pose.GetParentBoneIndex(I);P.IsValid();P=Pose.GetParentBoneIndex(P))T*=Pose[P];
            return T;
        };
        const FTransform Frame=ArtToRoot*Space(IndexOf(Root));
        auto Point=[&](EJoint J){return Frame.InverseTransformPosition(Space(IndexOf(J)).GetLocation());};
        auto Aim=[&](EJoint A,EJoint B,FVector Goal,double Alpha,double MaxDeg)
        {
            if(Alpha<.001 || !Valid(A) || !Valid(B))return;
            const auto I=IndexOf(A);
            const auto Parent=Pose.GetParentBoneIndex(I);
            if(!Parent.IsValid())return;
            const FVector Pivot=Point(A);
            const FVector From=Frame.TransformVectorNoScale(Point(B)-Pivot).GetSafeNormal();
            const FVector To=Frame.TransformVectorNoScale(Goal-Pivot).GetSafeNormal();
            if(From.IsNearlyZero() || To.IsNearlyZero())return;
            const FQuat Delta=FQuat::FindBetweenNormals(From,To);
            const double Radians=Delta.GetAngle();
            if(Radians<UE_SMALL_NUMBER)return;
            const FQuat Blend=FQuat::Slerp(FQuat::Identity,Delta,Alpha*FMath::Min(1.,FMath::DegreesToRadians(MaxDeg)/Radians));
            const FQuat Base=Space(Parent).GetRotation();
            Pose[I].SetRotation((Base.Inverse()*Blend*Base*Pose[I].GetRotation()).GetNormalized());
        };
        // Pose windows exclude alternate grip profiles, open hands and relinquished contact.
        if(Valid(Support) && Valid(LeftThumb) && Valid(LeftTip))
        {
            const double D=FMath::Max(FVector::Dist(Point(Support),FVector(25.805,-4.349,-15.554)),
                FVector::Dist(Point(LeftTip),FVector(33.217,-1.195,-8.676)));
            const double W=1.-FMath::SmoothStep(.42,2.25,D);
            Aim(LeftThumb,LeftTip,FVector(33.96,-3.38,-8.68),W,22.);
        }
        if(!Valid(Slider) || !Valid(Wrist) || !Valid(Index))return;
        const FVector Offset=Point(Slider)-SliderRest;
        const double Error=FMath::Max(FVector::Dist(Point(Wrist)-Offset,FVector(17.92,8.16,-10.21)),
            FVector::Dist(Point(Index)-Offset,FVector(20.16,1.01,-3.97)));
        const double W=1.-FMath::SmoothStep(.45,4.15,Error);
        if(W<=.001)return;
        const FVector Contact=Offset+FVector(22.08,2.72,-3.95);
        Aim(Wrist,Index,Contact+FVector(-1.92,.86,1.66),W,20.);
        Aim(Index,IndexMid,Contact+FVector(.98,1.,-.74),W,45.);
        Aim(IndexMid,IndexEnd,Contact+FVector(.75,1.23,-3.1),W,44.);
        Aim(Middle,MiddleMid,Contact+FVector(2.03,1.13,-.94),W,42.);
        Aim(MiddleMid,MiddleEnd,Contact+FVector(1.78,1.35,-3.35),W,40.);
        Aim(Ring,RingMid,Contact+FVector(3.47,2.54,-1.49),W,27.);
        Aim(RingMid,RingEnd,Contact+FVector(3.1,2.37,-3.62),W,27.);
        Aim(Thumb,ThumbMid,Contact+FVector(-1.92,1.64,-2.04),W,52.);
        Aim(ThumbMid,ThumbEnd,Contact+FVector(-.75,.96,.19),W,48.);
    }
};
