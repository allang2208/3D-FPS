#pragma once
#include "CoreMinimal.h"
#include "BonePose.h"
#include "Math/RotationMatrix.h"

/** R15 left hand. Only transforms copied by PreUpdate cross into the anim worker. */
struct FAfternoonHandSupport
{
    FTransform FlapInPelvis=FTransform::Identity;
    bool bBound=false;
    int32 TideFrame=INDEX_NONE;

    void Apply(FCompactPose& Pose,float BreathingTime,float GreetingTime) const
    {
        if (!bBound || TideFrame>=122) return;
        const FBoneContainer& Bones=Pose.GetBoneContainer();
        auto Bone=[&Bones](FName Name)
        {
            const int32 MeshIndex=Bones.GetPoseBoneIndexForBoneName(Name);
            return MeshIndex==INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) :
                Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));
        };
        const auto Hip=Bone(TEXT("pelvis")),Upper=Bone(TEXT("upperarm_l")),
                   Lower=Bone(TEXT("lowerarm_l")),Hand=Bone(TEXT("hand_l"));
        if (Hip==INDEX_NONE || Upper==INDEX_NONE || Lower==INDEX_NONE || Hand==INDEX_NONE ||
            Pose.GetParentBoneIndex(Lower)!=Upper || Pose.GetParentBoneIndex(Hand)!=Lower) return;

        auto Component=[&Pose](FCompactPoseBoneIndex I)
        {
            FTransform T=Pose[I];
            for (I=Pose.GetParentBoneIndex(I);I!=INDEX_NONE;I=Pose.GetParentBoneIndex(I))
                T*=Pose[I];
            return T;
        };
        const FTransform Bag=FlapInPelvis*Component(Hip);
        const FTransform Shoulder=Component(Upper);
        const FQuat Parent=(Shoulder.GetRotation()*Pose[Upper].GetRotation().Inverse()).GetNormalized();
        const FVector Root=Shoulder.GetLocation();
        const double A=Pose[Lower].GetTranslation().Size(),B=Pose[Hand].GetTranslation().Size();
        if (FMath::Min(A,B)<1.) return;

        // The thumb unloads first. Lift off the leather before blending back to
        // Star's outward sweep. Use its source frame, including on late joins.
        const double F=double(TideFrame);
        const double Release=FMath::SmoothStep(84.,122.,F);
        const double Lift=FMath::SmoothStep(79.,102.,F);
        const double Breathe=FMath::Sin(double(BreathingTime)*2.*UE_DOUBLE_PI/4.8-.32);
        const double Sway=FMath::Sin(double(BreathingTime)*2.*UE_DOUBLE_PI/7.5+.11);
        const double Brace=TideFrame>=0 ?
            FMath::SmoothStep(8.,44.,F)*(1.-FMath::SmoothStep(73.,95.,F)) :
            FMath::SmoothStep(.16,1.02,double(GreetingTime))*(1.-FMath::SmoothStep(1.95,2.94,double(GreetingTime)));

        // Fit in the leather frame, in cm. The diary rises to 10.65 cm and
        // the pencil to 12.42 cm. Seat the pads on the rounded outer flap.
        const FVector Heel(5.68+.19*Sway-.23*Brace,
                           6.0+.035*Breathe+4.1*Lift,
                           15.45+.16*Breathe-.24*Brace+2.35*Lift);
        const FVector Wrist=Bag.TransformPosition(Heel);
        const FVector Reach=Wrist-Root;
        const double Distance=Reach.Size();
        if (Distance<1.) return;
        const FVector Aim=Reach/Distance;
        const double Length=FMath::Clamp(Distance,FMath::Abs(A-B)+.5,A+B-.75);
        const double Along=(A*A+Length*Length-B*B)/(2.*Length);
        const double Radius=FMath::Sqrt(FMath::Max(0.,A*A-Along*Along));
        const FVector Back=Bag.TransformVectorNoScale(FVector(1.,-.115+.042*Sway+.078*Brace+.26*Lift,0.));
        const FVector Pole=FVector::VectorPlaneProject(Back,Aim).GetSafeNormal();
        if (Pole.IsNearlyZero()) return;
        const FVector Arm=Aim*Along+Pole*Radius;
        const FVector Fore=Aim*Length-Arm;

        // Native Kaitlin +X runs down both arm segments. Keep the elbow a
        // hinge, then distribute pronation to the two sleeve twist helpers.
        const FQuat UpperCS=FRotationMatrix::MakeFromXY(Arm,Fore).ToQuat();
        const FQuat Hinge=FRotationMatrix::MakeFromXY(Fore,-Arm).ToQuat();
        const FQuat PalmInBag=FRotationMatrix::MakeFromXY(FVector(-.69,.145,-.709137),FVector::RightVector).ToQuat()
            *FQuat(FVector::ForwardVector,FMath::DegreesToRadians(-9.+.42*Sway+2.7*Lift));
        const FQuat Palm=Bag.GetRotation()*PalmInBag;
        auto Roll=[](const FQuat& Q)
        {
            return FMath::UnwindRadians(2.*FMath::Atan2(Q.X,Q.W));
        };
        const double Twist=Roll(Hinge.Inverse()*Palm*Bones.GetRefPoseTransform(Hand).GetRotation().Inverse());
        const double Shared=.87*Twist;
        const FQuat LowerCS=Hinge*FQuat(FVector::ForwardVector,Shared);
        const FQuat UpperLocal=Parent.Inverse()*UpperCS;
        const double ShoulderRoll=Roll(Bones.GetRefPoseTransform(Upper).GetRotation().Inverse()*UpperLocal);
        auto Set=[&Pose](FCompactPoseBoneIndex Id,const FQuat& Local,double ReturnToClip)
        {
            Pose[Id].SetRotation(FQuat::Slerp(Local,Pose[Id].GetRotation(),ReturnToClip).GetNormalized());
        };
        Set(Upper,UpperLocal,Release);
        Set(Lower,UpperCS.Inverse()*LowerCS,Release);
        Set(Hand,LowerCS.Inverse()*Palm,Release);

        auto Sleeve=[&](FName Name,double Angle)
        {
            const auto Id=Bone(Name);
            if (Id!=INDEX_NONE) Set(Id,FQuat(FVector::ForwardVector,Angle)*Bones.GetRefPoseTransform(Id).GetRotation(),Release);
        };
        Sleeve(TEXT("upperarm_twist_01_l"),-.64*ShoulderRoll);
        Sleeve(TEXT("upperarm_twist_02_l"),-.18*ShoulderRoll);
        Sleeve(TEXT("upperarm_correctiveRoot_l"),-.77*ShoulderRoll);
        Sleeve(TEXT("lowerarm_twist_02_l"),.42*Twist-Shared);
        Sleeve(TEXT("lowerarm_twist_01_l"),.83*Twist-Shared);
        Sleeve(TEXT("lowerarm_correctiveRoot_l"),.09*Twist-Shared);

        // Preserve the brass hand's actual rest curl. Individual MCP offsets
        // place middle and ring pads on the flap and clear the raised latch.
        struct FDigit { FName Base,Proximal,Middle,Tip; double Open,Delay; };
        static const FDigit Digits[]={
            {NAME_None,TEXT("thumb_01_l"),TEXT("thumb_02_l"),TEXT("thumb_03_l"),7.,0.},
            {TEXT("index_metacarpal_l"),TEXT("index_01_l"),TEXT("index_02_l"),TEXT("index_03_l"),2.15,2.},
            {TEXT("middle_metacarpal_l"),TEXT("middle_01_l"),TEXT("middle_02_l"),TEXT("middle_03_l"),-1.2,3.},
            {TEXT("ring_metacarpal_l"),TEXT("ring_01_l"),TEXT("ring_02_l"),TEXT("ring_03_l"),1.85,4.5},
            {TEXT("pinky_metacarpal_l"),TEXT("pinky_01_l"),TEXT("pinky_02_l"),TEXT("pinky_03_l"),10.35,6.}
        };
        for (const auto& D:Digits)
        {
            const double Free=FMath::SmoothStep(83.+D.Delay,114.+D.Delay,F);
            const double Soften=.21*FMath::Sin(BreathingTime*1.31-D.Delay*.16)-.18*Brace;
            auto Finger=[&](FName Name,double Open)
            {
                const auto Id=Bone(Name);
                if (Id==INDEX_NONE) return;
                const FQuat Ref=Bones.GetRefPoseTransform(Id).GetRotation();
                Set(Id,Ref*FQuat(FVector::UpVector,FMath::DegreesToRadians(Open)),Free);
            };
            if (D.Base!=NAME_None) Finger(D.Base,0.);
            Finger(D.Proximal,D.Open+Soften+2.6*Lift);
            Finger(D.Middle,.5*Soften+1.25*Lift);
            Finger(D.Tip,.25*Soften);
        }
    }
};
