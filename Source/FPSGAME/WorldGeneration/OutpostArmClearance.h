#pragma once
#include "CoreMinimal.h"
#include "BonePose.h"

namespace OutpostArmClearance
{
// Only for the short, unladen transition. Swing the chain about the upper arm,
// keeping every bone length and both fully authored end poses unchanged.
inline void Apply(FCompactPose& Pose,float Alpha)
{
    const FBoneContainer& Bones=Pose.GetBoneContainer();
    static const FName Hands[]={TEXT("hand_l"),TEXT("hand_r")};
    const double Weight=4.*Alpha*(1.-Alpha);
    for(int32 Side=0;Side<2;++Side)
    {
        const int32 Bone=Bones.GetPoseBoneIndexForBoneName(Hands[Side]);
        if(Bone==INDEX_NONE) continue;
        const auto Wrist=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Bone));
        if(Wrist==INDEX_NONE) continue;
        const auto Elbow=Bones.GetParentBoneIndex(Wrist);
        if(Elbow==INDEX_NONE) continue;
        const auto Upper=Bones.GetParentBoneIndex(Elbow);
        if(Upper==INDEX_NONE) continue;
        FTransform Parent=FTransform::Identity;
        for(auto I=Bones.GetParentBoneIndex(Upper);I!=INDEX_NONE;I=Bones.GetParentBoneIndex(I))
            Parent=Parent*Pose[I];
        const FVector Arm=(Pose[Wrist]*Pose[Elbow]*Pose[Upper]).GetLocation()-Pose[Upper].GetLocation();
        const FVector Offset=Parent.InverseTransformVectorNoScale(FVector(Side==0?13.:-13.,3.,0.)*Weight);
        const FQuat Swing=FQuat::FindBetweenVectors(Arm,Arm+Offset);
        Pose[Upper].SetRotation((Swing*Pose[Upper].GetRotation()).GetNormalized());
    }
}
}
