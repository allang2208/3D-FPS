#pragma once
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/BoneReference.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "ASH12Eclipse.h"

// ROSELINE only. The action node already evaluates the weapon and all grip profiles.
// Keep its slider track authoritative, then solve the authored right arm against that pose.
struct FRoseLineHandFitNode final : FAnimNode_Base
{
    FPoseLink Source;
    enum EJoint : uint8 { Root, Slider, Upper, Lower, Wrist, Clavicle, DistalTwist, ProximalTwist, Index, IndexMid, Middle, Thumb, ThumbMid, Ring, Little, MiddleMid, RingMid, LittleMid, IndexEnd, MiddleEnd, ThumbEnd, RingEnd, LittleEnd, IndexMeta, MiddleMeta, RingMeta, LittleMeta, Count };
    FBoneReference Bones[Count];
    TWeakObjectPtr<USkeletalMesh> CachedBody;
    TWeakObjectPtr<UAnimSequence> CachedAction;
    FTransform ArtToRoot = FTransform::Identity;
    FVector SliderRest = FVector::ZeroVector;
    bool bRose = false;
    bool bEmptyAction = false;
    double Frame = 0.;
    double Alpha = 0.;
    bool bOnEmptyTrack = false;

    void Configure(const USkeletalMeshComponent& Component,UAnimSequence* Clip,float Time,float ActionWeight)
    {
        Alpha=0.;
        bOnEmptyTrack=false;
        USkeletalMesh* Mesh=Component.GetSkeletalMeshAsset();
        if(!Mesh)return;
        if(CachedBody.Get()!=Mesh)
        {
            CachedBody=Mesh;
            bRose=ASH12Eclipse::RoseOn(&Component);
            if(bRose)
            {
                const auto& Ref=Mesh->GetRefSkeleton();
                auto Bind=[&](const TCHAR* Key)
                {
                    FTransform Result=FTransform::Identity;
                    int32 Bone=Ref.FindBoneIndex(Key);
                    if(Bone==INDEX_NONE)bRose=false;
                    for(;Bone!=INDEX_NONE;Bone=Ref.GetParentIndex(Bone))
                        Result*=Ref.GetRefBonePose()[Bone];
                    return Result;
                };
                const FTransform Rear=Bind(TEXT("WPN_RearSight"));
                const FVector Axis=Bind(TEXT("WPN_FrontSight")).GetLocation()-Rear.GetLocation();
                if(Axis.IsNearlyZero()){bRose=false;return;}
                const FTransform Art(FRotationMatrix::MakeFromXZ(Axis,Rear.GetRotation().GetAxisZ()).ToQuat(),Rear.GetLocation());
                ArtToRoot=Art.GetRelativeTransform(Bind(TEXT("WPN_root")));
                SliderRest=Art.InverseTransformPosition(Bind(TEXT("WPN_ChargingHandle")).GetLocation());
            }
        }
        if(!bRose || !Clip || ActionWeight<=UE_SMALL_NUMBER)return;
        if(CachedAction.Get()!=Clip)
        {
            CachedAction=Clip;
            bEmptyAction=Clip->GetName().EndsWith(TEXT("_reload_empty"));
        }
        if(!bEmptyAction)return;
        bOnEmptyTrack=true;
        // Authoring time at 60 fps. Gameplay already maps reload-speed modifiers into Time.
        Frame=double(Time)*60.;
        if(Frame>114. && Frame<190.)
            Alpha=double(ActionWeight)*Window(114.,119.,183.,190.);
    }

    double Window(double Start,double In,double Out,double End) const
    {
        return FMath::SmoothStep(Start,In,Frame)*(1.-FMath::SmoothStep(Out,End,Frame));
    }
    virtual void Initialize_AnyThread(const FAnimationInitializeContext& C) override { Source.Initialize(C); }
    virtual void Update_AnyThread(const FAnimationUpdateContext& C) override { Source.Update(C); }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& C) override
    {
        Source.CacheBones(C);
        static const TCHAR* Names[]={TEXT("WPN_root"),TEXT("WPN_ChargingHandle"),TEXT("upperarm_r"),TEXT("lowerarm_r"),TEXT("hand_r"),
            TEXT("clavicle_r"),TEXT("lowerarm_twist_01_r"),TEXT("lowerarm_twist_02_r"),
            TEXT("index_01_r"),TEXT("index_02_r"),TEXT("middle_01_r"),TEXT("thumb_01_r"),TEXT("thumb_02_r"),TEXT("ring_01_r"),TEXT("pinky_01_r"),
            TEXT("middle_02_r"),TEXT("ring_02_r"),TEXT("pinky_02_r"),TEXT("index_03_r"),TEXT("middle_03_r"),TEXT("thumb_03_r"),TEXT("ring_03_r"),TEXT("pinky_03_r"),
            TEXT("index_metacarpal_r"),TEXT("middle_metacarpal_r"),TEXT("ring_metacarpal_r"),TEXT("pinky_metacarpal_r")};
        static_assert(UE_ARRAY_COUNT(Names)==Count);
        const auto& Required=C.AnimInstanceProxy->GetRequiredBones();
        for(int32 I=0;I<Count;++I)
        {
            Bones[I].BoneName=FName(Names[I]);
            Bones[I].Initialize(Required);
        }
    }

    struct FReach
    {
        double At;
        FVector ShoulderDirection;
        FVector Hand;
        FVector Elbow;
        FQuat Palm;
        double UpperRoll,LowerRoll;
    };

    // Non-uniform Hermite tangents preserve velocity through the swing and release.
    static FReach Sample(double T)
    {
        static const FReach Keys[]={
#include "ASH12RoseLineReach.inl"
        };
        constexpr int32 Last=UE_ARRAY_COUNT(Keys)-1;
        int32 L=0,R=Last;
        while(R-L>1)
        {
            const int32 Mid=(L+R)/2;
            if(Keys[Mid].At>T)R=Mid;else L=Mid;
        }
        const FReach& A=Keys[L];
        const FReach& B=Keys[R];
        const FReach& Prev=Keys[FMath::Max(0,L-1)];
        const FReach& Next=Keys[FMath::Min(Last,R+1)];
        const double Dt=B.At-A.At;
        const double U=FMath::Clamp((T-A.At)/Dt,0.,1.);
        auto Arc=[&](FVector FReach::*P)
        {
            const FVector In=(B.*P-Prev.*P)*(Dt/(B.At-Prev.At));
            const FVector Out=(Next.*P-A.*P)*(Dt/(Next.At-A.At));
            return FMath::CubicInterp(A.*P,In,B.*P,Out,U);
        };
        return {T,Arc(&FReach::ShoulderDirection),Arc(&FReach::Hand),Arc(&FReach::Elbow),
            FQuat::Slerp(A.Palm,B.Palm,U).GetNormalized(),FMath::Lerp(A.UpperRoll,B.UpperRoll,U),FMath::Lerp(A.LowerRoll,B.LowerRoll,U)};
    }

    // Sample in clip time, including the moving hand contact in the middle. The hold is also
    // applied to matching ready poses, so the pose handoff cannot undo the final grip.
    struct FGripKey
    {
        double Time;
        FVector Offset,Turn;
        FVector Digits[19];
    };

    static FQuat Rotate(const FVector& V)
    {
        const double Angle=V.Size();
        return Angle<UE_SMALL_NUMBER ? FQuat::Identity : FQuat(V/Angle,FMath::DegreesToRadians(Angle));
    }

    void AdjustGrip(FCompactPose& Pose) const
    {
        const auto& Required=Pose.GetBoneContainer();
        for(int32 I=Root;I<=Wrist;++I)if(!Bones[I].IsValidToEvaluate(Required))return;
        auto Id=[&](EJoint J){return Bones[J].GetCompactPoseIndex(Required);};
        auto Space=[&](FCompactPoseBoneIndex I)
        {
            FTransform M=Pose[I];
            for(auto P=Pose.GetParentBoneIndex(I);P.IsValid();P=Pose.GetParentBoneIndex(P))M*=Pose[P];
            return M;
        };
        const FTransform Art=ArtToRoot*Space(Id(Root));
        const FQuat Axes=Art.GetRotation();
        auto Point=[&](EJoint J){return Art.InverseTransformPosition(Space(Id(J)).GetLocation());};
        const FVector W=Point(Wrist);
        double Weight=1.;
        if(!bOnEmptyTrack)
        {
            // Only blend into a genuine primary grip. Inspect, stow and other free-hand
            // gestures remain authored. No state or timers persist across weapon swaps.
            if(!Bones[Middle].IsValidToEvaluate(Required))return;
            const double Distance=FMath::Max((W-FVector(.56,3.99,-20.47)).Size(),
                (Point(Middle)-FVector(10.02,4.14,-21.54)).Size());
            Weight=1.-FMath::SmoothStep(.32,2.2,Distance);
            if(Weight<.0001)return;
        }
        static const FGripKey Keys[]={
#include "ASH12RoseLineReturn.inl"
        };
        constexpr int32 First=0,Last=UE_ARRAY_COUNT(Keys)-1;
        static_assert(Last==194);
        const double T=bOnEmptyTrack?FMath::Clamp(Frame,0.,double(Last)):double(Last);
        const int32 L=FMath::Min(FMath::FloorToInt(T),Last-1);
        const auto& A=Keys[L];const auto& B=Keys[L+1];
        const auto& Prev=Keys[FMath::Max(First,L-1)];const auto& Next=Keys[FMath::Min(Last,L+2)];
        const double U=FMath::Clamp(T-A.Time,0.,1.);
        auto Eval=[&](const FVector& P,const FVector& Q,const FVector& R,const FVector& S)
        {
            if(U<=.00001)return Q*Weight;
            if(U>=.99999)return R*Weight;
            return FMath::CubicInterp(Q,(R-P)*.5,R,(S-Q)*.5,U)*Weight;
        };
        const FVector Goal=W+Eval(Prev.Offset,A.Offset,B.Offset,Next.Offset);
        const FQuat HandTurn=Rotate(Eval(Prev.Turn,A.Turn,B.Turn,Next.Turn));
        const FVector Joint=Point(Upper), E=Point(Lower);
        const FVector Ray=(Goal-Joint).GetSafeNormal();
        const double Len1=(E-Joint).Size(),Len2=(W-E).Size();
        FVector Pole=E-Joint;
        Pole-=Ray*FVector::DotProduct(Ray,Pole);
        if(!Pole.Normalize() || Ray.IsNearlyZero() || FMath::Min(Len1,Len2)<.01)return;
        const double Reach=FMath::Clamp((Goal-Joint).Size(),FMath::Abs(Len1-Len2)+.002,Len1+Len2-.002);
        const double Along=(Len1*Len1-Len2*Len2+Reach*Reach)/(2.*Reach);
        const FVector Bend=Joint+Ray*Along+Pole*FMath::Sqrt(FMath::Max(0.,Len1*Len1-Along*Along));
        const FQuat OldWrist=Space(Id(Wrist)).GetRotation();
        const FQuat OldLocal=Pose[Id(Wrist)].GetRotation();
        auto TurnWorld=[&](EJoint J,const FQuat& Target)
        {
            const auto I=Id(J);const auto Parent=Pose.GetParentBoneIndex(I);
            if(Parent.IsValid())Pose[I].SetRotation((Space(Parent).GetRotation().Inverse()*Target).GetNormalized());
        };
        auto Aim=[&](EJoint J,FVector From,FVector To)
        {
            const FQuat D=FQuat::FindBetweenNormals(Axes.RotateVector(From.GetSafeNormal()),Axes.RotateVector(To.GetSafeNormal()));
            TurnWorld(J,D*Space(Id(J)).GetRotation());
        };
        Aim(Upper,E-Joint,Bend-Joint);
        Aim(Lower,Point(Wrist)-Point(Lower),Joint+Ray*Reach-Bend);
        TurnWorld(Wrist,Axes*HandTurn*Axes.Inverse()*OldWrist);
        const FQuat Rel=Pose[Id(Wrist)].GetRotation()*OldLocal.Inverse();
        const double Roll=FMath::UnwindRadians(2.*FMath::Atan2(Rel.X,Rel.W));
        for(EJoint Helper:{DistalTwist,ProximalTwist})
            if(Bones[Helper].IsValidToEvaluate(Required))
            {
                auto& Bone=Pose[Id(Helper)];
                Bone.SetRotation((FQuat(FVector::ForwardVector,Roll*(Helper==DistalTwist?.98:.49))*Bone.GetRotation()).GetNormalized());
            }
        static constexpr EJoint Order[]={IndexMeta,MiddleMeta,RingMeta,LittleMeta,Index,IndexMid,IndexEnd,Middle,MiddleMid,MiddleEnd,
            Thumb,ThumbMid,ThumbEnd,Ring,RingMid,RingEnd,Little,LittleMid,LittleEnd};
        for(int32 K=0;K<19;++K)
        {
            if(!Bones[Order[K]].IsValidToEvaluate(Required))continue;
            auto& Bone=Pose[Id(Order[K])];
            Bone.SetRotation((Bone.GetRotation()*Rotate(Eval(Prev.Digits[K],A.Digits[K],B.Digits[K],Next.Digits[K]))).GetNormalized());
        }
    }

    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if(!bRose)return;
        EvaluateReach(Output.Pose);
        AdjustGrip(Output.Pose);
    }
    void EvaluateReach(FCompactPose& Pose) const
    {
        if(Alpha<.0001)return;
        const auto& Required=Pose.GetBoneContainer();
        for(int32 I=Root;I<=Clavicle;++I)if(!Bones[I].IsValidToEvaluate(Required))return;
        auto Id=[&](EJoint J){return Bones[J].GetCompactPoseIndex(Required);};
        auto Space=[&](FCompactPoseBoneIndex I)
        {
            FTransform M=Pose[I];
            for(auto P=Pose.GetParentBoneIndex(I);P.IsValid();P=Pose.GetParentBoneIndex(P))M*=Pose[P];
            return M;
        };
        const FTransform Art=ArtToRoot*Space(Id(Root));
        const FQuat Axes=Art.GetRotation();
        auto Point=[&](EJoint J){return Art.InverseTransformPosition(Space(Id(J)).GetLocation());};
        const FReach Key=Sample(Frame);
        const FVector ShoulderBase=Point(Clavicle),OldShoulder=Point(Upper);
        const FVector OldElbow=Point(Lower),OldWrist=Point(Wrist);
        const FVector ReachAxis=Key.ShoulderDirection.GetSafeNormal();
        const FVector FromClavicle=OldShoulder-ShoulderBase;
        const FVector Shoulder=ShoulderBase+ReachAxis*FromClavicle.Size();
        // Follow the animated section itself during contact. Blend out before its return.
        const FVector Anchor=Point(Slider)-SliderRest+FVector(18.444,14.334,-9.345);
        const FVector Goal=FMath::Lerp(Key.Hand,Anchor,Window(139.5,140.5,153.5,154.));
        const FVector Direction=(Goal-Shoulder).GetSafeNormal();
        const double L=(OldElbow-OldShoulder).Size(),R=(OldWrist-OldElbow).Size();
        FVector Pole=Key.Elbow-Shoulder;
        Pole-=Direction*FVector::DotProduct(Direction,Pole);
        if(ReachAxis.IsNearlyZero()||Direction.IsNearlyZero()||!Pole.Normalize()||FMath::Min(L,R)<.01)return;
        const double Span=FMath::Clamp((Goal-Shoulder).Size(),FMath::Abs(L-R)+.002,L+R-.002);
        const double Along=(L*L-R*R+Span*Span)/(2.*Span);
        const FVector Elbow=Shoulder+Direction*Along+Pole*FMath::Sqrt(FMath::Max(0.,L*L-Along*Along));
        const FVector WristPoint=Shoulder+Direction*Span;
        const FVector N=FVector::CrossProduct(Elbow-Shoulder,WristPoint-Elbow).GetSafeNormal();
        if(N.IsNearlyZero())return;

        // Manny right arm joints point down local -X. Construct both segments from one
        // bend plane, instead of transporting the old elbow flip into the new wrist.
        auto Joint=[&](FVector X,double Degrees)
        {
            return (Axes*FRotationMatrix::MakeFromXZ(X,N).ToQuat()*FQuat(FVector::ForwardVector,FMath::DegreesToRadians(Degrees))).GetNormalized();
        };
        const FQuat UpperQ=Joint(Shoulder-Elbow,Key.UpperRoll);
        const FQuat ForeQ=Joint(Elbow-WristPoint,Key.LowerRoll);
        const FQuat PalmQ=(Axes*Key.Palm).GetNormalized();
        const FQuat Swing=FQuat::FindBetweenNormals(Art.TransformVectorNoScale(FromClavicle.GetSafeNormal()),Art.TransformVectorNoScale(ReachAxis));
        const FQuat CollarQ=Swing*Space(Id(Clavicle)).GetRotation();
        const auto CollarParent=Pose.GetParentBoneIndex(Id(Clavicle));
        if(!CollarParent.IsValid())return;
        auto Local=[&](EJoint J,const FQuat& Target)
        {
            if(!Bones[J].IsValidToEvaluate(Required))return;
            auto& Bone=Pose[Id(J)];
            Bone.SetRotation(FQuat::Slerp(Bone.GetRotation(),Target.GetNormalized(),Alpha).GetNormalized());
        };
        Local(Clavicle,Space(CollarParent).GetRotation().Inverse()*CollarQ);
        Local(Upper,CollarQ.Inverse()*UpperQ);
        Local(Lower,UpperQ.Inverse()*ForeQ);
        const FQuat WristLocal=ForeQ.Inverse()*PalmQ;
        Local(Wrist,WristLocal);
        // Preserve the skin's radius by sharing the residual axial roll along the two
        // forearm helpers. These are local to lowerarm_r, not children of one another.
        const double Roll=FMath::UnwindDegrees(FMath::RadiansToDegrees(2.*FMath::Atan2(WristLocal.X,WristLocal.W))-70.);
        auto Twist=[&](double Share)
        {
            return FQuat(FVector::ForwardVector,FMath::DegreesToRadians(Roll*Share))*
                FQuat(FVector::RightVector,FMath::DegreesToRadians(-1.9))*FQuat(FVector::UpVector,FMath::DegreesToRadians(-1.8));
        };
        Local(DistalTwist,Twist(.98));
        Local(ProximalTwist,Twist(.49));

        const double Grasp=Window(136.,140.3,153.2,157.4);
        const double PalmWeight=Window(128.,136.,160.,174.)*Alpha;
        auto Curl=[&](EJoint J,FVector Open,FVector Closed)
        {
            if(PalmWeight<.0001 || !Bones[J].IsValidToEvaluate(Required))return;
            const auto Parent=Pose.GetParentBoneIndex(Id(J));
            if(!Parent.IsValid())return;
            const FVector Degrees=FMath::Lerp(Open,Closed,Grasp);
            const double Size=Degrees.Size();
            if(Size<UE_SMALL_NUMBER)return;
            const FQuat ParentQ=Space(Parent).GetRotation();
            const FQuat Delta(Art.TransformVectorNoScale(Degrees/Size),FMath::DegreesToRadians(Size*PalmWeight));
            auto& Bone=Pose[Id(J)];
            Bone.SetRotation((ParentQ.Inverse()*Delta*ParentQ*Bone.GetRotation()).GetNormalized());
        };
        Curl(Index,{1.,-14.,-4.},{-4.23,-6.406,-9.728});
        Curl(IndexMid,{0.,-8.,1.},{.266,.945,-.657});
        Curl(Middle,{0.,-6.,2.},{-1.234,-.577,1.557});
        Curl(Thumb,{4.,17.,1.},{-.602,8.35,-2.909});
        Curl(ThumbMid,{0.,3.,1.},{-.971,-4.407,-.087});
        Curl(Ring,{0.,-4.,0.},FVector::ZeroVector);
        Curl(Little,{0.,-3.,0.},FVector::ZeroVector);

        // Let the fingers trail the returning wrist. Targets are sampled from the relaxed
        // pose of this hand, in palm space for each first knuckle and parent space below.
        if(Frame>164. && Frame<188.)
        {
            const FQuat Palm=Space(Id(Wrist)).GetRotation();
            auto Release=[&](EJoint J,const FQuat& Relaxed,double W,bool Proximal)
            {
                if(W<.0001 || !Bones[J].IsValidToEvaluate(Required))return;
                const auto Parent=Pose.GetParentBoneIndex(Id(J));
                if(!Parent.IsValid())return;
                const FQuat Target=Proximal?Space(Parent).GetRotation().Inverse()*Palm*Relaxed:Relaxed;
                auto& Bone=Pose[Id(J)];
                Bone.SetRotation(FQuat::Slerp(Bone.GetRotation(),Target.GetNormalized(),W*Alpha).GetNormalized());
            };
            const double M=Window(164.,173.,180.5,186.5)*.67;
            const double Rg=Window(164.,172.,179.5,186.)*.57;
            const double P=Window(164.,171.,178.5,185.5)*.48;
            const double I=Window(165.,174.,181.,187.)*.24;
            Release(Little,{.24940,-.16056,-.36400,.88290},P,true);
            Release(LittleMid,{0.,0.,-.39317,.91947},P,false);
            Release(Ring,{.14099,-.06945,-.37181,.91491},Rg,true);
            Release(RingMid,{.01491,.04190,-.35862,.93242},Rg,false);
            Release(Middle,{.09963,-.02931,-.37308,.92197},M,true);
            Release(MiddleMid,{0.,0.,-.35173,.93610},M,false);
            Release(Index,{-.07949,.08791,-.21312,.96981},I,true);
            Release(IndexMid,{-.01753,-.02642,-.29080,.95626},I,false);
            Release(Thumb,{-.57149,.46906,-.02859,.67273},Window(165.,174.,180.,187.5)*.49,true);
        }
    }
};
