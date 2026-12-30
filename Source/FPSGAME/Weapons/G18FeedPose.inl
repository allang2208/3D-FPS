#include "SmartFeedSolver.inl"
// Insert after aim and normal weapon motion. PreUpdate pins the clip on the
// character component, then only copied timing data is read off the game thread.
struct FP18FeedPoseNode final : FAnimNode_Base
{
    FPoseLink Base,Feed;
    FBoneReference Gun;
    FG18LoadPose Sample;
    P18Motion::FArm Arms[2];
    FG18LoadPose ExitSample;
    bool bRecover=false;
    float ExitTime=0.f;
    void CaptureMotion(bool NewRig)
    {
        if(NewRig){ExitSample=FG18LoadPose{};bRecover=false;}
        if(Sample.Native.IsSet())
        {
            bRecover=false;ExitTime=0.f;
            ExitSample=Sample;
        }
        else if(ExitSample.Native.IsSet())
        {
            ExitTime+=StepSeconds;
            const float Duration=FMath::Min(.34f,FMath::Max(.09f,ExitSample.Time*.8f));
            bRecover=ExitTime<Duration && ExitSample.Time<1.12f && Sample.Weight==0.f;
            if(!bRecover)ExitSample=FG18LoadPose{};
        }
    }
    void ApplyMotion(FCompactPose& Pose,FCompactPoseBoneIndex G)
    {
        using namespace P18Motion;
        const auto& S=bRecover?ExitSample:Sample;
        const auto& Motion=S.Native.GetValue();
        const auto& Bones=Pose.GetBoneContainer();
        const auto& Support=Arms[S.Left?1:0];
        const auto& Main=Arms[S.Left?0:1];
        if(!Support.Valid(Bones)||!Main.Valid(Bones))return;
        const auto GunPose=Space(Pose,G);
        const auto Origin=Rigid(GunPose);
        const auto Palm=Rigid(Space(Pose,Main.Hand.GetCompactPoseIndex(Bones))).GetRelativeTransform(Origin);
        const auto Live=Rigid(Space(Pose,Support.Hand.GetCompactPoseIndex(Bones))).GetRelativeTransform(Origin);
        const double T=S.Time;
        const double Blend=Ease(.041,.236,T)*(1.-Ease(.936,1.164,T));
        const double Side=S.Left?-1.:1.;
        const double Duration=FMath::Clamp(double(S.Time)*.8,.09,.34);
        const double Recovery=bRecover?Ease(0.,Duration,ExitTime):0.;
        auto Offset=Motion.Weapon;
        FTransform Target=Motion.Wrist;
        // Start and finish in the actual live grip, including magazine, grip and aim changes.
        Target.AddToTranslation((Live.GetTranslation()-Motion.Rest.GetTranslation())*(1.-Blend));
        const auto LiveCorrection=Live.GetRotation()*Motion.Rest.GetRotation().Inverse();
        Target.SetRotation((FQuat::Slerp(LiveCorrection,FQuat::Identity,Blend)*Target.GetRotation()).GetNormalized());
        if(bRecover)
        {
            const auto Hold=Offset;
            Offset.Blend(Hold,FTransform::Identity,Recovery);
            const auto Prev=Target;
            Target.Blend(Prev,Live,Recovery);
            const double Arc=FMath::Sin(PI*Recovery)*Ease(.01,.25,T)*(1.-Ease(.9,1.14,T));
            Target.AddToTranslation(FVector(9.*Side,0.,-11.)*Arc);
        }
        const auto Mounted=Offset*Origin;
        const double MainDraw=Ease(.012,.335,T)*(1.-Ease(.81,1.17,T))*(1.-Recovery);
        const double FreeDraw=Ease(.012,.208,T)*(1.-Ease(.912,1.167,T))*(1.-Recovery);
        Main.Solve(Pose,Palm*Mounted,Origin.TransformVectorNoScale(FVector(-2.6*Side,1.,-1.3))*MainDraw);
        Support.Solve(Pose,Target*Mounted,Origin.TransformVectorNoScale(FVector(5.*Side,1.5,-5.8))*FreeDraw);
        for(int32 J=0;J<Support.Fingers.Num();++J)
        {
            const auto& Finger=Support.Fingers[J];
            if(!(Motion.FingerMask&(1u<<J)) || !Finger.IsValidToEvaluate(Bones))continue;
            auto& Bone=Pose[Finger.GetCompactPoseIndex(Bones)];
            const auto Adjusted=FQuat::Slerp(Bone.GetRotation()*Motion.Grip[J].Inverse(),FQuat::Identity,Blend)*Motion.Fingers[J];
            Bone.SetRotation(FQuat::Slerp(Adjusted,Bone.GetRotation(),Recovery).GetNormalized());
        }
        FTransform Weapon=Mounted;
        Weapon.SetScale3D(GunPose.GetScale3D());
        Pose[G]=Weapon.GetRelativeTransform(Space(Pose,Bones.GetParentBoneIndex(G)));
        Pose[G].NormalizeRotation();
    }



    // The paired reload supplies just the carrying arm. Keep the live grip
    // (including fitted grips and finger poses) and move the complete launcher
    // with it. Never import loose magazines, rounds or cylinder tracks.
    template<typename TRead>
    bool BlendPairedArm(FCompactPose& Pose,FCompactPoseBoneIndex G,bool Left,float Weight,TRead Read)
    {
        const auto& Bones=Pose.GetBoneContainer();
        const auto& Arm=Arms[Left?0:1];
        if(!Arm.Hand.IsValidToEvaluate(Bones))return false;
        const auto H=Arm.Hand.GetCompactPoseIndex(Bones);
        const auto StartPalm=P18Motion::Space(Pose,H);
        const auto StartGun=P18Motion::Space(Pose,G);
        const auto Grip=StartGun.GetRelativeTransform(StartPalm);
        auto Rotate=[&](FCompactPoseBoneIndex I)
        {
            Pose[I].SetRotation(FQuat::Slerp(Pose[I].GetRotation(),Read(I).GetRotation(),Weight).GetNormalized());
        };
        int32 Depth=0;
        for(auto I=H;I.IsValid();I=Bones.GetParentBoneIndex(I),++Depth)
        {
            Rotate(I);
            // Allow the collar and its parents to travel. Preserve segment
            // lengths and all local scales through both ends of the blend.
            if(Depth>=3)Pose[I].SetTranslation(FMath::Lerp(Pose[I].GetTranslation(),Read(I).GetTranslation(),Weight));
        }
        for(const auto* Ref:{&Arm.Twist1,&Arm.Twist2,&Arm.Aux})
            if(Ref->IsValidToEvaluate(Bones))Rotate(Ref->GetCompactPoseIndex(Bones));
        // At full weight this is the authored shoulder-to-wrist chain,
        // including the collar travel that takes the hand out of frame.
        // Rebuild the weapon from the live palm without a second IK/tilt pass.
        const auto Mounted=Grip*P18Motion::Space(Pose,H);
        Pose[G]=Mounted.GetRelativeTransform(P18Motion::Space(Pose,Bones.GetParentBoneIndex(G)));
        Pose[G].NormalizeRotation();
        return true;
    }

    // Keep the final pose for the single G18 reload tail and for an
    // interrupted paired marker reload (e.g. V pressed before the latch).
    // This also absorbs the frame on which gameplay retires the action and
    // the hip/ADS graph resumes. Never carry a snapshot across rig changes.
    TArray<FTransform> ReturnPose;
    bool bCaptureReturn=false,bAllowReturn=false;
    bool bPairedTail=false,bTailLeft=false;
    float ReturnAge=0.f,StepSeconds=0.f;
    void ConfigureReturn(const UFPSGunplayAnimInstance& Data,bool Single,bool NewRig,float Delta)
    {
        StepSeconds=FMath::Max(0.f,Delta);
        CaptureMotion(NewRig);
        const auto* Clip=Data.ActionClip.Get();
        if(NewRig){ReturnPose.Reset();bPairedTail=false;}
        if(Sample.PairedReload)
        {
            bPairedTail=true;bTailLeft=Sample.Left;
            bCaptureReturn=Sample.PairMoving && Sample.Weight>UE_SMALL_NUMBER;
            bAllowReturn=false;
            return;
        }
        if(Sample.Native.IsSet() || bRecover)
        {
            bPairedTail=false;
            ReturnPose.Reset();bCaptureReturn=bAllowReturn=false;
            return;
        }
        const bool Manual=Sample.Sequence!=nullptr;
        bCaptureReturn=Single && (Manual?Sample.Time>=.98f:
            Clip && Data.ActionTime>=Clip->GetPlayLength()-.405f && Clip->GetName().Contains(TEXT("reload")));
        if(bCaptureReturn)bPairedTail=false;
        bAllowReturn=(Single || bPairedTail) && !NewRig && !Manual && !Clip && Sample.RecoilTime<0.f && !Sample.Dip;
    }
    void FinishReturn(FCompactPose& Pose)
    {
        if(bCaptureReturn)
        {
            ReturnPose.SetNumUninitialized(Pose.GetNumBones());
            for(auto I:Pose.ForEachBoneIndex())ReturnPose[I.GetInt()]=Pose[I];
            ReturnAge=0.f;
            return;
        }
        if(ReturnPose.IsEmpty())return;
        const float TimeToIdle=bPairedTail?.225f:.115f;
        if(!bAllowReturn || ReturnAge>=TimeToIdle || ReturnPose.Num()!=Pose.GetNumBones())
        {
            ReturnPose.Reset();
            return;
        }
        ReturnAge+=FMath::Min(StepSeconds,.04f);
        const float Progress=FMath::SmoothStep(0.f,TimeToIdle,ReturnAge);
        const auto& Bones=Pose.GetBoneContainer();
        if(!Gun.IsValidToEvaluate(Bones)){ReturnPose.Reset();return;}
        const auto GunIndex=Gun.GetCompactPoseIndex(Bones);
        if(bPairedTail)
        {
            BlendPairedArm(Pose,GunIndex,bTailLeft,1.f-Progress,
                [&](FCompactPoseBoneIndex I)->const FTransform&{return ReturnPose[I.GetInt()];});
            return;
        }
        for(auto I:Pose.ForEachBoneIndex())
        {
            bool Child=false;
            for(auto J=Bones.GetParentBoneIndex(I);J.IsValid();J=Bones.GetParentBoneIndex(J))
                if(J==GunIndex){Child=true;break;}
            if(Child)continue;
            FTransform Result;
            Result.Blend(ReturnPose[I.GetInt()],Pose[I],Progress);
            Pose[I]=Result;
        }
    }
    FP18FeedPoseNode(){Gun.BoneName=TEXT("WPN_root");}

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& C) override
    {
        Base.Initialize(C);Feed.Initialize(C);
    }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& C) override
    {
        Base.CacheBones(C);Feed.CacheBones(C);ReturnPose.Reset();bPairedTail=false;
        const auto& Bones=C.AnimInstanceProxy->GetRequiredBones();
        if(Bones.GetReferenceSkeleton().FindBoneIndex(Gun.BoneName)!=INDEX_NONE)
        {
            Gun.Initialize(Bones);
            Arms[0].Setup(Bones,true);Arms[1].Setup(Bones,false);
        }
        ExitSample=FG18LoadPose{};bRecover=false;
    }
    virtual void Update_AnyThread(const FAnimationUpdateContext& C) override
    {
        Base.Update(C);
        if(Sample.Sequence && (Sample.Weight>UE_SMALL_NUMBER || Sample.PairedReload))Feed.Update(C);
    }
    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Base.Evaluate(Output);
        BlendFeed(Output);
        FinishReturn(Output.Pose);
        if(Sample.RecoilTime<0.f || Sample.RecoilScale<=0.f)return;
        auto& Pose=Output.Pose;
        const auto& Bones=Pose.GetBoneContainer();
        if(!Gun.IsValidToEvaluate(Bones))return;
        FTransform Socket=FTransform::Identity;
        for(auto I=Gun.GetCompactPoseIndex(Bones);I.IsValid();I=Bones.GetParentBoneIndex(I))
            Socket=Socket*Pose[I];
        const FVector F=Socket.GetUnitAxis(EAxis::Y);
        const FVector U=Socket.GetUnitAxis(EAxis::Z);
        const FVector Axis=FVector::CrossProduct(F,U).GetSafeNormal();
        const double Side=Sample.Left?-1.:1.;
        const float T=Sample.RecoilTime;
        auto Pulse=[T](float A,float Peak,float End)
        {
            return FMath::SmoothStep(A,Peak,T)*(1.f-FMath::SmoothStep(Peak,End,T));
        };
        // Axial hit precedes wrist rise. One small counter-rotation settles it.
        const double Tail=Sample.Weight>0.f?.32:1.;
        const double Drive=Sample.RecoilScale*(Pulse(0.f,.032f,.158f)-.115*Tail*Pulse(.127f,.187f,.288f));
        const double Lift=Sample.RecoilScale*(Pulse(.004f,.062f,.20f)-.15*Tail*Pulse(.166f,.222f,G18Feed::RecoilSeconds));
        const FQuat R=FQuat(Axis,FMath::DegreesToRadians(7.35*Lift))*
            FQuat(F,FMath::DegreesToRadians(Side*2.2*Drive))*FQuat(U,FMath::DegreesToRadians(.86*Side*Lift));
        const FVector Pivot=Socket.GetLocation()-F*5.35-U*4.1;
        const FVector Shift=-2.42*Drive*F+.31*Lift*U;
        auto& Root=Pose[FCompactPoseBoneIndex(0)];
        Root=Root*FTransform(R,Pivot+Shift-R.RotateVector(Pivot));
        Root.NormalizeRotation();
    }
    void BlendFeed(FPoseContext& Output)
    {
        if(!bRecover && Sample.Weight<=UE_SMALL_NUMBER && !Sample.PairedReload)return;
        auto& Pose=Output.Pose;
        const auto& Bones=Pose.GetBoneContainer();
        if(!Gun.IsValidToEvaluate(Bones))return;
        const auto RootIndex=Gun.GetCompactPoseIndex(Bones);
        if(Sample.Native.IsSet() || bRecover)
        {
            ApplyMotion(Pose,RootIndex);
            return;
        }
        if(Sample.Sequence)
        {
            FPoseContext Gesture(Output);
            Feed.Evaluate(Gesture);
            if(Sample.PairedReload)
            {
                // Even a temporarily missing palm must not let the raw
                // magazine, spent cases or mechanical tracks reach the rig.
                BlendPairedArm(Pose,RootIndex,Sample.Left,Sample.Weight,
                    [&](FCompactPoseBoneIndex I)->const FTransform&{return Gesture.Pose[I];});
                return;
            }
            // Preserve the original empty slide, round, and magazine tracks.
            // Only the reference frame of the assembled weapon is animated.
            for(const auto Index:Pose.ForEachBoneIndex())
            {
                bool Mechanism=false;
                for(auto P=Bones.GetParentBoneIndex(Index);P.IsValid();P=Bones.GetParentBoneIndex(P))
                    if(P==RootIndex){Mechanism=true;break;}
                if(Mechanism)continue;
                FTransform Mixed;
                Mixed.Blend(Pose[Index],Gesture.Pose[Index],Sample.Weight);
                Pose[Index]=Mixed;
            }
            return;
        }

        // On one-handed rigs rotate the whole held assembly at the current
        // grip pivot. Keep the native fingers, sight alignment and weapon grip.
        const float T=Sample.Time;
        const float Sign=Sample.Left?-1.f:1.f;
        const auto Gate=[T](float A,float B){return FMath::SmoothStep(A,B,T);};
        const float Cock=Gate(0.f,.052f)*(1.f-Gate(.052f,.133f));
        const float Lift=Gate(.014f,.214f)*(1.f-Gate(.398f,.627f));
        const float Latch=Gate(.289f,.35f)*(1.f-Gate(.35f,.416f))*.23f+
            Gate(.375f,.43f)*(1.f-Gate(.43f,.509f))*.31f;
        const float Ring=Gate(.442f,.502f)*(1.f-Gate(.502f,.569f));
        const float Settle=Gate(.533f,.593f)*(1.f-Gate(.593f,.63f));
        FTransform Grip=FTransform::Identity;
        for(auto I=RootIndex;I.IsValid();I=Bones.GetParentBoneIndex(I))Grip=Grip*Pose[I];
        const FVector F=Grip.GetUnitAxis(EAxis::Y);
        const FVector U=Grip.GetUnitAxis(EAxis::Z);
        const FVector Side=Grip.GetUnitAxis(EAxis::X)*Sign;
        const float Drive=Lift-.037f*Cock-.018f*Settle;
        const float Kick=Latch-.052f*Ring;
        const FVector Shift=Sample.Dip?(-4.8*U-2.2*F)*Lift:
            U*(3.5*Drive+1.04*Kick)-F*(5.7*Drive+1.3*Kick)+Side*(2.2*Drive);
        const double Roll=Sample.Dip?-5.*Lift:31.*Drive+3.8*Kick;
        const FQuat Rotation=FQuat(F,FMath::DegreesToRadians(Roll*Sign))*
            FQuat(U,FMath::DegreesToRadians(Sign*(Sample.Dip?3.:-17.)*Drive))*
            FQuat(Side,FMath::DegreesToRadians(Sample.Dip?-8.*Lift:3.1*Drive+4.7*Kick));
        const FVector Pivot=Grip.GetLocation();
        auto& Root=Pose[FCompactPoseBoneIndex(0)];
        Root=Root*FTransform(Rotation,Pivot+Shift-Rotation.RotateVector(Pivot));
        Root.NormalizeRotation();
    }
};
