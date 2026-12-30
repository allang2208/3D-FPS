// R15. Operate on the live packed pose, never copy a foreign arm or weapon hierarchy.
// Animation space is centimetres. Profiles contain only a cradle transform, a support
// wrist relative to the weapon, and native finger rotations. Do not scale any bones.
namespace P18Motion
{
static double Ease(double A,double B,double T)
{
    const double X=FMath::Clamp((T-A)/(B-A),0.,1.);
    return X*X*X*(10.+X*(-15.+6.*X));
}
static FTransform Space(const FCompactPose& Pose,FCompactPoseBoneIndex I)
{
    FTransform Result=FTransform::Identity;
    for(;I.IsValid();I=Pose.GetBoneContainer().GetParentBoneIndex(I))Result=Result*Pose[I];
    return Result;
}
static FTransform Rigid(FTransform X)
{
    X.SetScale3D(FVector::OneVector);X.NormalizeRotation();return X;
}
struct FArm
{
    FBoneReference Hand,IK,Twist1,Twist2,Aux;
    TArray<FBoneReference> Fingers;
    void Setup(const FBoneContainer& Bones,bool Left)
    {
        auto Init=[&](FBoneReference& Ref,const TCHAR* Part)
        {
            Ref=FBoneReference();
            Ref.BoneName=FName(*(FString(Part)+(Left?TEXT("_l"):TEXT("_r"))));
            if(Bones.GetReferenceSkeleton().FindBoneIndex(Ref.BoneName)!=INDEX_NONE)Ref.Initialize(Bones);
        };
        Init(Hand,TEXT("hand"));Init(IK,TEXT("ik_hand"));
        Init(Twist1,TEXT("lowerarm_twist_01"));Init(Twist2,TEXT("lowerarm_twist_02"));Init(Aux,TEXT("lowerarm_aux"));
        Fingers.Reset();
        for(const TCHAR* Digit:{TEXT("index"),TEXT("middle"),TEXT("ring"),TEXT("pinky"),TEXT("thumb")})
        {
            if(FCString::Strcmp(Digit,TEXT("thumb"))!=0)Init(Fingers.AddDefaulted_GetRef(),*(FString(Digit)+TEXT("_metacarpal")));
            for(int32 J=1;J<=3;++J)Init(Fingers.AddDefaulted_GetRef(),*FString::Printf(TEXT("%s_0%d"),Digit,J));
        }
    }
    bool Valid(const FBoneContainer& Bones) const
    {
        if(!Hand.IsValidToEvaluate(Bones))return false;
        auto I=Hand.GetCompactPoseIndex(Bones);
        for(int32 J=0;J<4;++J)
        {
            I=Bones.GetParentBoneIndex(I);
            if(!I.IsValid())return false;
        }
        return true;
    }
    void Solve(FCompactPose& Pose,const FTransform& Target,const FVector& Bias) const
    {
        const auto& Bones=Pose.GetBoneContainer();
        const auto H=Hand.GetCompactPoseIndex(Bones),L=Bones.GetParentBoneIndex(H),U=Bones.GetParentBoneIndex(L);
        const auto Clav=Bones.GetParentBoneIndex(U);
        const FTransform Palm=Space(Pose,H),Lower=Space(Pose,L),Upper=Space(Pose,U),Shoulder=Space(Pose,Clav);
        const FVector Start=Upper.GetLocation(),E=Lower.GetLocation(),W=Palm.GetLocation(),Z=Target.GetLocation();
        const double A=(E-Start).Size(),B=(W-E).Size();
        if(A<.01||B<.01)return;
        const FVector Reach=Z-Start;
        const double Span=Reach.Size();
        if(Span<.001)return;
        const FVector Line=Reach/Span;
        // Move a clavicle only into the end of its reach, with a C1 soft knee.
        const auto Yield=[](double X){return X<=-.70?0.:X>=0.?X+.35:FMath::Square(X+.70)/1.40;};
        const FVector Slide=Line*(Yield(Span-A-B)-Yield(FMath::Abs(A-B)-Span));
        const FVector P=Start+Slide;
        if(!Slide.IsNearlyZero())
        {
            const auto Parent=Space(Pose,Bones.GetParentBoneIndex(Clav));
            Pose[Clav].AddToTranslation(Parent.InverseTransformVector(Slide));
        }
        const double D=FMath::Max(.001,FVector::Distance(P,Z));
        const double Along=(A*A+D*D-B*B)/(2.*D);
        // Carry the bend plane with the reaching hand. A fixed pole can pass
        // through the reach line as the wrist drops below the port.
        const FVector RestLine=(W-Start).GetSafeNormal();
        const FVector RestBend=FVector::VectorPlaneProject(E-Start,RestLine).GetSafeNormal(
            UE_SMALL_NUMBER,Upper.GetRotation().GetAxisZ());
        const FVector Transport=FQuat::FindBetweenNormals(RestLine,Line).RotateVector(RestBend);
        const FVector Perp=FVector::VectorPlaneProject(Transport*16.+Bias,Line).GetSafeNormal(UE_SMALL_NUMBER,Transport);
        const FVector Joint=P+Line*Along+Perp*FMath::Sqrt(FMath::Max(0.,A*A-Along*Along));
        const FVector Axis=(Z-Joint).GetSafeNormal();
        const FQuat UpperR=FQuat::FindBetweenVectors(E-Start,Joint-P)*Upper.GetRotation();
        const FQuat Swing=FQuat::FindBetweenVectors(W-E,Z-Joint)*Lower.GetRotation();
        const FQuat Roll=Target.GetRotation()*(Swing*Lower.GetRotation().Inverse()*Palm.GetRotation()).Inverse();
        const double Turn=FMath::UnwindRadians(2.*FMath::Atan2(FVector::DotProduct(Axis,FVector(Roll.X,Roll.Y,Roll.Z)),Roll.W));
        const FQuat LowerR=FQuat(Axis,Turn*.42)*Swing;
        Pose[U].SetRotation((Shoulder.GetRotation().Inverse()*UpperR).GetNormalized());
        Pose[L].SetRotation((UpperR.Inverse()*LowerR).GetNormalized());
        Pose[H].SetRotation((LowerR.Inverse()*Target.GetRotation()).GetNormalized());
        // Distribute axial rotation instead of baking it into a single wrist joint.
        const auto ApplyTwist=[&](const FBoneReference& Bone,double Weight)
        {
            if(!Bone.IsValidToEvaluate(Bones))return;
            const auto I=Bone.GetCompactPoseIndex(Bones);
            if(Bones.GetParentBoneIndex(I)!=L)return;
            const FQuat Twist(LowerR.UnrotateVector(Axis),Turn*.58*Weight);
            Pose[I].SetRotation((Twist*Pose[I].GetRotation()).GetNormalized());
        };
        ApplyTwist(Twist1,1.);ApplyTwist(Twist2,.5);ApplyTwist(Aux,.25);
        if(IK.IsValidToEvaluate(Bones))
        {
            const auto I=IK.GetCompactPoseIndex(Bones);
            const auto Parent=Space(Pose,Bones.GetParentBoneIndex(I));
            const auto Moved=Space(Pose,I).GetRelativeTransform(Rigid(Palm))*Target;
            Pose[I]=Moved.GetRelativeTransform(Parent);Pose[I].NormalizeRotation();
        }
    }
};
}
