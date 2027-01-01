// Original full-body dual-gun performance owns the complete carried arm.
// Retargeted local rotations include the source twist stations. Do not replace
// the wrist, infer a new elbow plane, or reset helpers after this layer.
bool FControls::DualSourceOwnsArm(int32 Side) const
{
    const auto& Hand=Side==0?State.RightHand:State.LeftHand;
    return bDualPistolReference&&PistolArmActive(Side)&&
        (!FPSBodyPistolMotion::UsesRelativeAction(State,Side)||Hand.bReloading);
}

void FControls::ApplyDualSourceShot(FPoseContext& Out)
{
    if(!bDualPistolReference)return;
    for(int32 Side=0;Side<2;++Side)
    {
        if(!DualSourceOwnsArm(Side)||FPSBodyPistolMotion::UsesRelativeAction(State,Side)||
            (State.ConsumeHands&(1<<Side))||DualShotWeight[Side]<=ZERO_ANIMWEIGHT_THRESH)continue;
        FPoseContext Shot(Out),Base(Out);
        DualShot[Side].Evaluate(Shot);DualShotBase[Side].Evaluate(Base);
        for(const auto Bone:DualSourceBones[Side])
        {
            // The owning gun adds its actual source recoil to today's gait.
            // Torso/other arm and the per-gun mechanical clock stay independent.
            const FQuat DeltaQ=(Shot.Pose[Bone].GetRotation()*Base.Pose[Bone].GetRotation().Inverse()).GetNormalized();
            Out.Pose[Bone].SetRotation((FQuat::Slerp(FQuat::Identity,DeltaQ,DualShotWeight[Side])*
                Out.Pose[Bone].GetRotation()).GetNormalized());
        }
    }
}

void FControls::AimDualSourceArms(FCSPose<FCompactPose>& Pose)
{
    if(!bDualPistolReference)return;
    const auto& Bones=Pose.GetPose().GetBoneContainer();
    const float Weight=1.f-Sprint;
    const FQuat SourceAim=FQuat(FVector::UpVector,FMath::DegreesToRadians(FMath::Clamp(State.AimYaw,-35.f,35.f)*Weight))*
        FQuat(FVector::ForwardVector,FMath::DegreesToRadians(FMath::Clamp(State.AimPitch,-50.f,55.f)*Weight));
    for(int32 Side=0;Side<2;++Side)
    {
        if(!DualSourceOwnsArm(Side)||(State.ConsumeHands&(1<<Side))||!Hands[Side].IsValidToEvaluate(Bones))continue;
        const auto Wrist=Hands[Side].GetCompactPoseIndex(Bones);
        const auto Shoulder=Bones.GetParentBoneIndex(Bones.GetParentBoneIndex(Wrist));
        auto Arm=Pose.GetComponentSpaceTransform(Shoulder);
        FQuat Transport=FQuat::Identity;
        const auto& Hand=Side==0?State.RightHand:State.LeftHand;
        if((ActionWristMask&(1<<Side))&&Hand.bReloading&&!Hand.bRevolver)
        {
            // FPS reload throws are framed around a camera. Transport the
            // complete library arm through a smaller version of that gesture;
            // never bend the wrist first and chase the resulting gun bounds.
            const auto Palm=Pose.GetComponentSpaceTransform(Wrist);
            const auto& Relative=ActionHands[Side];
            const FVector Reach=Palm.GetLocation()-Arm.GetLocation();
            const FVector Motion=Palm.GetRotation().RotateVector(Relative.GetLocation()*PoseScale*.35f);
            const FQuat Swing=FQuat::FindBetweenNormals(Reach.GetSafeNormal(),(Reach+Motion).GetSafeNormal());
            FQuat RelativeRotation=Relative.GetRotation();
            if(RelativeRotation.W<0.)RelativeRotation=RelativeRotation*-1.;
            const double Angle=RelativeRotation.GetAngle();
            const double Strength=Angle>UE_SMALL_NUMBER?FMath::Min(.20,FMath::DegreesToRadians(15.)/Angle):.20;
            const FQuat Tilt=FQuat::Slerp(FQuat::Identity,RelativeRotation,Strength).GetNormalized();
            Transport=(Swing*Palm.GetRotation()*Tilt*Palm.GetRotation().Inverse()).GetNormalized();
        }
        if((SeatedG18DrumHands&(1<<Side))&&Sprint>ZERO_ANIMWEIGHT_THRESH&&
            !Hand.bReloading&&!Hand.bEquipping&&!FPSBodyPistolMotion::UsesRelativeAction(State,Side))
        {
            // Swing the entire carried chain out on the back stroke. The drum
            // stays seated on its own receiver; never offset the magazine or
            // drive the opposite hand. Blend in with the authored sprint.
            const FVector Palm=Pose.GetComponentSpaceTransform(Wrist).GetLocation();
            const FVector Ray=Palm-Arm.GetLocation();
            const double Rear=1.-FMath::SmoothStep(2.,30.,Ray.Y/FMath::Max(.01,double(PoseScale.Y)));
            const double Outward=(Side?1.:-1.)*9.*PoseScale.X*Rear*Ease(Sprint);
            if(FMath::Abs(Outward)>.001&&Ray.SizeSquared()>1.)
                Transport=FQuat::FindBetweenNormals(Ray.GetSafeNormal(),
                    (Ray+FVector(Outward,0.,0.)).GetSafeNormal());
        }
        Arm.SetRotation((SourceAim*Transport*Arm.GetRotation()).GetNormalized());
        TArray<FBoneTransform,TInlineAllocator<1>> Change;Change.Emplace(Shoulder,Arm);
        Pose.LocalBlendCSBoneTransforms(Change,1.f);
    }
}

void FControls::BlendDualSourceTransition(FPoseContext& Out)
{
    // A two-handed single switches between the donor and a relative strike.
    // Cache the final arm chains on both sides, including the last reload IK,
    // so the donor cannot snap straight to idle when the executor releases.
    const bool Single=!State.bDual&&(FPSBodyPistolMotion::IsRightSingle(State)||FPSBodyPistolMotion::HasRightSupport(State))
        &&State.Motion==EFPSBodyMotion::Ground&&State.ConsumeHands==0
        &&(State.Action==EFPSBodyAction::None||State.Action==EFPSBodyAction::Reload||
            State.Action==EFPSBodyAction::ReloadEmpty||State.Action==EFPSBodyAction::GunBash);
    if((!bDualPistolReference&&!Single)||FPSBodyPoses::Traversing(State.Motion)||State.Action==EFPSBodyAction::Dead)
    {
        for(int32 Side=0;Side<2;++Side){DualSourceLast[Side].Reset();DualSourceEntry[Side].Reset();}
        return;
    }
    // Keep the donor's elbow plane and twist. Bend only near full extension.
    // Work in upper-arm space and counter-rotate at the palm so the barrel
    // keeps its aim, the weapon moves with the hand, and bone lengths stay fixed.
    const auto LimitCarryReach=[&](int32 Side)
    {
        const auto& Bones=Out.Pose.GetBoneContainer();
        if(Single||!DualSourceOwnsArm(Side)||(State.ConsumeHands&(1<<Side))||
            !Hands[Side].IsValidToEvaluate(Bones))return;
        const auto W=Hands[Side].GetCompactPoseIndex(Bones);
        const auto E=Bones.GetParentBoneIndex(W);
        const auto S=Bones.GetParentBoneIndex(E);
        auto& Upper=Out.Pose[S];auto& Lower=Out.Pose[E];auto& Palm=Out.Pose[W];
        const FVector A=Lower.GetTranslation();
        const FVector B=Lower.TransformVector(Palm.GetTranslation());
        const double L1=A.Size(),L2=B.Size(),Total=L1+L2;
        const double Distance=(A+B).Size();
        if(L1<UE_KINDA_SMALL_NUMBER||L2<UE_KINDA_SMALL_NUMBER||Distance<=.955*Total)return;
        FVector Hinge=FVector::CrossProduct(A,B);
        if(!Hinge.Normalize())return;
        const double Excess=Distance/Total-.955;
        const double Goal=Total*(.955+.010*Excess/(.010+Excess));
        const double CosGoal=(Goal*Goal-L1*L1-L2*L2)/(2.*L1*L2);
        const double Flex=FMath::Acos(FMath::Clamp(CosGoal,-1.,1.))-
            FMath::Acos(FMath::Clamp(FVector::DotProduct(A,B)/(L1*L2),-1.,1.));
        const FQuat Bend(Hinge,Flex);
        const FQuat Align=FQuat::FindBetweenNormals((A+Bend.RotateVector(B)).GetSafeNormal(),(A+B).GetSafeNormal());
        const FQuat OldLower=Lower.GetRotation();
        const FQuat NewLower=(Bend*OldLower).GetNormalized();
        Upper.SetRotation((Upper.GetRotation()*Align).GetNormalized());
        Lower.SetRotation(NewLower);
        Palm.SetRotation(((Align*NewLower).Inverse()*OldLower*Palm.GetRotation()).GetNormalized());
    };
    for(int32 Side=0;Side<2;++Side)
    {
        const FName Channel=Single?(State.Action==EFPSBodyAction::GunBash?FName(TEXT("SingleStrike")):
            FPSBodyPistolMotion::IsSingleReload(State)?FName(TEXT("SingleReload")):FName(TEXT("SingleCarry")))
            :FPSBodyPistolMotion::HandChannel(State,Side);
        const FString& Instance=Single?(FPSBodyPistolMotion::IsRightSingle(State)?State.WeaponInstance:State.OffhandInstance):
            Side==0?State.WeaponInstance:State.OffhandInstance;
        const int32 Count=DualSourceBones[Side].Num();
        const bool History=DualSourceInstance[Side]==Instance&&DualSourceLast[Side].Num()==Count;
        if(!History)
        {DualSourceAge[Side]=1.f;DualSourceEntry[Side].Reset();}
        else if(Channel!=DualSourceChannel[Side])
        {
            DualSourceEntry[Side]=DualSourceLast[Side];
            // Cast/food/traversal already own their entrance blend. On returning
            // to a pistol, blend the entire arm instead of only chasing a wrist.
            DualSourceAge[Side]=Single?(Channel==TEXT("SingleReload")?1.f:0.f):
                FPSBodyPistolMotion::IsPistolChannel(Channel)?0.f:1.f;
        }
        DualSourceInstance[Side]=Instance;DualSourceChannel[Side]=Channel;
        DualSourceAge[Side]+=Delta;
        const float Seconds=Single?(Channel==TEXT("SingleStrike")?.075f:.18f):.12f;
        const float Weight=Ease(DualSourceAge[Side]/Seconds);
        DualSourceLast[Side].SetNum(Count,EAllowShrinking::No);
        for(int32 I=0;I<Count;++I)
        {
            const auto Bone=DualSourceBones[Side][I];
            if(History&&Weight<1.f&&DualSourceEntry[Side].Num()==Count)
            {
                FTransform Blended;Blended.Blend(DualSourceEntry[Side][I],Out.Pose[Bone],Weight);
                Out.Pose[Bone]=Blended;
            }
        }
        LimitCarryReach(Side);
        for(int32 I=0;I<Count;++I)DualSourceLast[Side][I]=Out.Pose[DualSourceBones[Side][I]];
    }
    // External-action recovery must capture the final displayed arm, including
    // this whole-chain handover, rather than the pre-blend procedural target.
    FCSPose<FCompactPose> Final;Final.InitPose(Out.Pose);
    const auto& Bones=Out.Pose.GetBoneContainer();
    LastPistolTorso=Final.GetComponentSpaceTransform(Spine.GetCompactPoseIndex(Bones));
    LastPistolTorso.SetScale3D(FVector::OneVector);
    for(int32 Side=0;Side<2;++Side)if(Hands[Side].IsValidToEvaluate(Bones))
        LastHands[Side]=Final.GetComponentSpaceTransform(Hands[Side].GetCompactPoseIndex(Bones));
}
