#pragma once

#include "Animation/AnimNodeBase.h"
#include "LoadbearerLord.h"

// Local to the Loadbearer's unbound walk transitions. The imported root
// has a bone-space basis; only component space has +Z along the floor normal.
namespace LoadbearerStride
{
    inline FTransform ComponentPelvis(const FCompactPose& Pose,FCompactPoseBoneIndex Pelvis)
    {
        FTransform Result=Pose[Pelvis];
        const auto& Bones=Pose.GetBoneContainer();
        for(auto Ancestor=Bones.GetParentBoneIndex(Pelvis);Ancestor.GetInt()!=INDEX_NONE;
            Ancestor=Bones.GetParentBoneIndex(Ancestor))
            Result*=Pose[Ancestor];
        return Result;
    }

    struct FLeg
    {
        FCompactPoseBoneIndex Hip{INDEX_NONE},Knee{INDEX_NONE},Ankle{INDEX_NONE},Toe{INDEX_NONE};
        FTransform Start=FTransform::Identity,Finish=FTransform::Identity;

        FTransform Foot(const FCompactPose& Pose,const FTransform& Pelvis) const
        {
            return Pose[Ankle]*Pose[Knee]*Pose[Hip]*Pelvis;
        }

        void PlaceFoot(FCompactPose& Pose,const FTransform& Pelvis,float Weight,bool bPlant,float Progress) const
        {
            FTransform Upper=Pose[Hip]*Pelvis;
            FTransform Lower=Pose[Knee]*Upper;
            const FVector H=Upper.GetTranslation(),K=Lower.GetTranslation();
            const FVector A=(Pose[Ankle]*Lower).GetTranslation();
            // Use the actual blended FK arc for the swing. Only constrain
            // a planted ankle to its old/new support point. Release all IK
            // before the transition ends, even when the last frame is skipped.
            const double Thigh=(K-H).Size(),Calf=(A-K).Size();
            if(Thigh<.001 || Calf<.001)return;
            const double Units=(Thigh+Calf)/142.;
            const double Alpha=FMath::Clamp(double(Weight),0.,1.);
            const double EaseOff=1.-FMath::SmoothStep(.88,1.,double(Progress));
            const double Arc=4.*Alpha*(1.-Alpha);
            const FVector From=Start.GetTranslation(),To=Finish.GetTranslation();
            const FVector Chord=From+(To-From)*Alpha;
            FVector Destination=Chord+(A-Chord)*(.75*Arc);
            if(bPlant)
            {
                const double Distance=FVector::Dist2D(From,To)/Units;
                const double Clearance=FMath::SmoothStep(5.,54.,Distance)*12.*Units;
                const double Lift=FMath::Max(0.,Clearance-.6*FMath::Max(0.,From.Z-To.Z));
                Destination.Z=FMath::Max(Chord.Z,FMath::Min(From.Z,24.*Units))+Arc*Arc*Lift;
            }
            else Destination.Z=Chord.Z;
            const FVector Goal=A+(Destination-A)*EaseOff-H;
            if(Goal.IsNearlyZero())return;
            const FQuat FootRotation=FQuat::Slerp(Start.GetRotation(),Finish.GetRotation(),Alpha);
            const FQuat TargetRotation=FQuat::Slerp((Pose[Ankle]*Lower).GetRotation(),FootRotation,EaseOff);
            const double Reach=FMath::Clamp(Goal.Size(),FMath::Abs(Thigh-Calf)+.05*Units,Thigh+Calf-.05*Units);
            const FVector Direction=Goal.GetSafeNormal();
            const FVector Pole=FVector::VectorPlaneProject(K-H,Direction).GetSafeNormal();
            if(Pole.IsNearlyZero())return;
            const double Along=(Reach*Reach+Thigh*Thigh-Calf*Calf)/(2.*Reach);
            const FVector Joint=H+Direction*Along+Pole*FMath::Sqrt(FMath::Max(0.,Thigh*Thigh-Along*Along));
            const FVector End=H+Direction*Reach;
            Upper.SetRotation((FQuat::FindBetweenNormals((K-H)/Thigh,(Joint-H).GetSafeNormal())*Upper.GetRotation()).GetNormalized());
            Lower.SetRotation((FQuat::FindBetweenNormals((A-K)/Calf,(End-Joint).GetSafeNormal())*Lower.GetRotation()).GetNormalized());
            // Keep authored joint offsets and scale. Only solve rotations.
            Pose[Hip].SetRotation((Pelvis.GetRotation().Inverse()*Upper.GetRotation()).GetNormalized());
            Pose[Knee].SetRotation((Upper.GetRotation().Inverse()*Lower.GetRotation()).GetNormalized());
            Pose[Ankle].SetRotation((Lower.GetRotation().Inverse()*TargetRotation).GetNormalized());
        }
    };

    inline void Blend(FCompactPose& Out,const FCompactPose& Source,float UpperAlpha,
                      const ALoadbearerLord::FLoadbearerStepTransition& State)
    {
        const auto& Bones=Out.GetBoneContainer();
        const auto& Ref=Bones.GetReferenceSkeleton();
        auto Index=[&](FName Name)
        {
            const int32 MeshIndex=Ref.FindBoneIndex(Name);
            return MeshIndex==INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) :
                Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));
        };
        const auto P=Index(TEXT("pelvis"));
        FLeg L{Index(TEXT("thigh_l")),Index(TEXT("calf_l")),Index(TEXT("foot_l")),Index(TEXT("ball_l"))};
        FLeg R{Index(TEXT("thigh_r")),Index(TEXT("calf_r")),Index(TEXT("foot_r")),Index(TEXT("ball_r"))};
        const bool bLegs=P.GetInt()>=0 && L.Hip.GetInt()>=0 && R.Hip.GetInt()>=0 &&
            L.Knee.GetInt()>=0 && R.Knee.GetInt()>=0 && L.Ankle.GetInt()>=0 && R.Ankle.GetInt()>=0;
        if(bLegs)
        {
            const FTransform SourceHip=ComponentPelvis(Source,P),DestHip=ComponentPelvis(Out,P);
            L.Start=L.Foot(Source,SourceHip);L.Finish=L.Foot(Out,DestHip);
            R.Start=R.Foot(Source,SourceHip);R.Finish=R.Foot(Out,DestHip);
        }
        const float U=State.Progress;
        const float Center=FMath::SmoothStep(0.f,1.f,U);
        const bool bLeftFirst=State.bLeftFirst;
        const float Early=State.bPlant ? FMath::SmoothStep(0.f,.63f,U) : Center;
        const float Late=State.bPlant ? FMath::SmoothStep(.37f,1.f,U) : Center;
        const float Left=bLeftFirst ? Early : Late,Right=bLeftFirst ? Late : Early;
        for(const FCompactPoseBoneIndex Bone:Out.ForEachBoneIndex())
        {
            float Alpha=UpperAlpha;
            if(bLegs)
            {
                if(Bone==P)Alpha=Center;
                else if(Bone==L.Hip || Bone==L.Knee || Bone==L.Ankle || Bone==L.Toe)Alpha=Left;
                else if(Bone==R.Hip || Bone==R.Knee || Bone==R.Ankle || Bone==R.Toe)Alpha=Right;
            }
            const FTransform Destination=Out[Bone];
            const FTransform& Origin=Source[Bone];
            Out[Bone]=FTransform(FQuat::Slerp(Origin.GetRotation(),Destination.GetRotation(),Alpha),
                FMath::Lerp(Origin.GetTranslation(),Destination.GetTranslation(),double(Alpha)),
                FMath::Lerp(Origin.GetScale3D(),Destination.GetScale3D(),double(Alpha)));
        }
        if(bLegs && U<1.f)
        {
            const FTransform BlendedHip=ComponentPelvis(Out,P);
            L.PlaceFoot(Out,BlendedHip,Left,State.bPlant,U);
            R.PlaceFoot(Out,BlendedHip,Right,State.bPlant,U);
        }
    }
}
