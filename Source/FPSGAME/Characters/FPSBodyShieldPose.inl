// Body-native ergonomic 3P offhand shield layer (Side 1 / left arm only).
// Mirrors Staff.NativeArm.Carry onto the left arm in native bind frames so all
// clavicle, shoulder, elbow, twist and corrective helpers stay anatomically
// clean on both Jason and Kaitlin. Drives 6 distinct 3P shield motions:
//   0 = Carry (Idle / Walk / Jog / Sprint / Crouch, stride-matched)
//   1 = Equip (weighty low-hip draw into ready carry)
//   2 = AttackYield (smooth outer-left clearance while main hand swings/aims)
//   3 = Guard (decisive cross-chest brace squaring iron boss forward)
//   4 = GuardHit (crisp shock-absorption recoil and recovery into Guard)
//   5 = GuardBreak (violent knock-open stagger, dazed hold, fatigued return)
//   6 = ShieldBash (explosive forward sweeping shield bash quick melee)
//   7 = ShieldSlam (BV1rm4y1Z7g8 0-30s cross-chest windup -> wide outward left-arm fan sweep -> arrest hold -> return)
//   8 = ShieldCharge (braced chest-center buckler bull-rush -> ram peak -> hard arrest -> crisp return)
//   9 = PistolBraceADS (tactical shield-braced pistol ADS: upper-right buckler rim supports aiming pistol arm)
//  10 = ShieldThrow (wide behind-shoulder backswing -> circular centrifugal whip release -> catch-ready wait)
//  11 = ShieldThrowCatch (open-palm reach intercept -> heavy catch slam recoil absorb -> Carry)
void FControls::BlendShieldArm(FPoseContext& Out,FCSPose<FCompactPose>& Pose)
{
    if(!bTorchLibraryReady||!bShieldEquipment||
        State.Action==EFPSBodyAction::Dead||FPSBodyPoses::Traversing(State.Motion))
    {
        bHadShieldArm=false;LastShieldPoseMode=0;ShieldArmBlendAge=0.f;LastShieldArmPose.Reset();
        return;
    }
    const auto& Bones=Out.Pose.GetBoneContainer();
    const int32 Count=Bones.GetCompactPoseNumBones();
    if(!Hands[1].IsValidToEvaluate(Bones)||PistolArmMirror.IsEmpty())
    {
        bHadShieldArm=false;LastShieldPoseMode=0;ShieldArmBlendAge=0.f;LastShieldArmPose.Reset();
        return;
    }

    const bool Consuming=ConsumeWeight>ZERO_ANIMWEIGHT_THRESH;
    const bool BusyLeft=State.Action==EFPSBodyAction::DoorPush||
        (State.Action==EFPSBodyAction::Cast&&State.Contacts.Channel!=TEXT("StaffCast"))||
        FPSBodyPistolMotion::OffhandItemHidden(State);
    const bool ExternalWrist=(ActionWristMask&2)!=0;
    if(Consuming||BusyLeft||ExternalWrist)
    {
        bHadShieldArm=false;LastShieldPoseMode=0;ShieldArmBlendAge=0.f;LastShieldArmPose.Reset();
        return;
    }

    const uint8 Mode=State.ShieldPose;
    const float P=FMath::Clamp(State.ShieldPoseProgress,0.f,1.f);
    const float WalkAlpha=GaitWeight*(bFalling?0.f:1.f);
    const float StanceScale=(1.f-WalkAlpha)*(1.f-.70f*Crouch);

    // Athletic lower-body combat stance for Guard (3/4), ShieldBash step-in (6), ShieldSlam rotational pivot (7),
    // and ShieldCharge coiled sprinter prep / skid-brake (8). Fades cleanly to 0 via (1 - WalkAlpha) so real
    // authored Walk.Fwd -> Jog.Fwd running strides own the legs during movement and active Shield Charge rush!
    const bool bGroundStanceReady=!bFalling&&State.Motion==EFPSBodyMotion::Ground
        &&AuthoredSlideWeight<=ZERO_ANIMWEIGHT_THRESH&&!bAuthoredTraversal
        &&Pelvis.IsValidToEvaluate(Bones)&&Feet[0].IsValidToEvaluate(Bones)&&Feet[1].IsValidToEvaluate(Bones);
    if(bGroundStanceReady&&StanceScale>ZERO_ANIMWEIGHT_THRESH&&(Mode==3||Mode==4||Mode==6||Mode==7||Mode==8||Mode==9))
    {
        FVector PelvisShift=FVector::ZeroVector;
        float HipYawDeg=0.f;
        FVector FootOff[2]={FVector::ZeroVector,FVector::ZeroVector}; // [0]=foot_r (-X), [1]=foot_l (+X)

        if(Mode==3)
        {
            const float G=Ease(P);
            PelvisShift=FVector(0.f,1.5f,-3.8f)*G;
            HipYawDeg=5.5f*G;
            FootOff[0]=FVector(-2.5f,-9.5f,0.f)*G;
            FootOff[1]=FVector(3.0f,10.5f,0.f)*G;
        }
        else if(Mode==4)
        {
            const float HitKick=FMath::Sin(PI*FMath::Clamp(P/.38f,0.f,1.f))*FMath::Exp(-P*4.5f);
            PelvisShift=FVector(0.f,1.5f-2.8f*HitKick,-3.8f-1.8f*HitKick);
            HipYawDeg=5.5f-4.5f*HitKick;
            FootOff[0]=FVector(-2.5f,-9.5f,0.f);
            FootOff[1]=FVector(3.0f,10.5f,0.f);
        }
        else if(Mode==6)
        {
            // ShieldBash step-in: crisp load -> explosive left-foot forward drive -> smooth recovery.
            float Load=0.f,Drive=0.f,LiftL=0.f;
            if(P<.11f)
            {
                Load=Ease(P/.11f);
            }
            else if(P<.22f)
            {
                const float S=FMath::Clamp((P-.11f)/.11f,0.f,1.f);
                Load=1.f-S;
                Drive=FMath::Pow(S,1.45f);
                LiftL=FMath::Sin(PI*S)*4.5f;
            }
            else if(P<.54f)
            {
                const float H=Ease((P-.22f)/.32f);
                Drive=FMath::Lerp(1.f,.85f,H);
            }
            else
            {
                Drive=.85f*(1.f-Ease((P-.54f)/.46f));
            }
            PelvisShift=FVector(0.f,-2.f*Load+5.5f*Drive,-2.8f*Load-4.8f*Drive);
            HipYawDeg=-4.f*Load+8.f*Drive;
            FootOff[0]=FVector(-2.f,-4.f*Load-10.f*Drive,0.f);
            FootOff[1]=FVector(2.5f*Drive,15.5f*Drive,LiftL);
        }
        else if(Mode==7)
        {
            // ShieldSlam 120-deg fan sweep: clockwise coil -> grounded counterclockwise pivot planting left foot.
            float Env=0.f,Coil=0.f,Sweep=0.f,LiftL=0.f;
            if(P<.145f)
            {
                Env=Coil=Ease(P/.145f);
            }
            else if(P<.285f)
            {
                const float S=FMath::Clamp((P-.145f)/.140f,0.f,1.f);
                Env=1.f;
                Coil=1.f-S;
                Sweep=FMath::Pow(S,1.50f);
                LiftL=FMath::Sin(PI*S)*5.0f;
            }
            else if(P<.600f)
            {
                Env=1.f;
                Sweep=FMath::Lerp(1.f,.88f,Ease((P-.285f)/.315f));
            }
            else
            {
                const float R=1.f-Ease((P-.600f)/.400f);
                Env=R;
                Sweep=.88f*R;
            }
            PelvisShift=FVector(2.5f*Sweep,2.5f*Env,-4.2f*Coil-5.2f*Sweep);
            HipYawDeg=7.f*Coil-11.f*Sweep;
            FootOff[0]=FVector(-3.5f*Env,-8.f*Env,0.f);
            FootOff[1]=FVector(9.5f*Sweep,13.5f*Sweep,LiftL);
        }
        else if(Mode==8)
        {
            // ShieldCharge V4 lower-body anchors:
            //   0.000..0.222: coiled sprinter guard-brace crouch (left foot planted forward, right foot pushing back)
            //   0.222..0.689: StanceScale fades to 0 as real Walk->Jog running gait takes over; catches low brace on early arrest!
            //   0.689..0.833: heavy planted lead-foot skid-brake stance -> 0.833..1.000 crisp stand-up.
            float Prep=0.f,Brake=0.f;
            if(P<.161f)Prep=Ease(P/.161f);
            else if(P<.222f)Prep=FMath::Lerp(1.f,1.15f,Ease((P-.161f)/.061f));
            else if(P<.689f)Prep=1.05f;
            else if(P<.833f)Brake=FMath::Lerp(1.15f,.85f,Ease((P-.689f)/.144f));
            else Brake=.85f*(1.f-Ease((P-.833f)/.167f));

            const float W=FMath::Max(Prep,Brake);
            PelvisShift=FVector(0.f,4.5f*Prep-2.5f*Brake,-7.5f*Prep-6.8f*Brake);
            HipYawDeg=6.5f*W;
            FootOff[0]=FVector(-3.5f*W,-16.f*Prep-13.f*Brake,0.f);
            FootOff[1]=FVector(4.f*W,14.f*Prep+20.f*Brake,0.f);
        }
        else if(Mode==9)
        {
            // Tactical Pistol-Shield Braced ADS stance: grounded athletic shooting base with left foot planted forward.
            const float B=Ease(P);
            PelvisShift=FVector(0.f,1.8f,-3.2f)*B;
            HipYawDeg=7.5f*B;
            FootOff[0]=FVector(-3.0f,-10.5f,0.f)*B;
            FootOff[1]=FVector(2.5f,9.5f,0.f)*B;
        }

        PelvisShift*=StanceScale;
        HipYawDeg*=StanceScale;
        FootOff[0]*=StanceScale;
        FootOff[1]*=StanceScale;

        if(!PelvisShift.IsNearlyZero()||!FMath::IsNearlyZero(HipYawDeg))
        {
            FTransform FootTargets[2];
            FLegReference Legs[2];
            for(int32 I=0;I<2;++I)
            {
                const auto FootIdx=Feet[I].GetCompactPoseIndex(Bones);
                const auto KneeIdx=Bones.GetParentBoneIndex(FootIdx);
                const auto ThighIdx=Bones.GetParentBoneIndex(KneeIdx);
                FootTargets[I]=Pose.GetComponentSpaceTransform(FootIdx);
                Legs[I].Set(Pose.GetComponentSpaceTransform(ThighIdx).GetLocation(),
                    Pose.GetComponentSpaceTransform(KneeIdx).GetLocation(),FootTargets[I].GetLocation());
            }
            const auto HipIdx=Pelvis.GetCompactPoseIndex(Bones);
            auto HipT=Pose.GetComponentSpaceTransform(HipIdx);
            const FVector HipOrigin=HipT.GetLocation();
            const FQuat HipYawQ(FVector::UpVector,FMath::DegreesToRadians(HipYawDeg));
            HipT.SetRotation((HipYawQ*HipT.GetRotation()).GetNormalized());
            HipT.AddToTranslation(PelvisShift*PoseScale);
            TArray<FBoneTransform,TInlineAllocator<1>> HipChange;
            HipChange.Emplace(HipIdx,HipT);
            Pose.LocalBlendCSBoneTransforms(HipChange,1.f);

            const FQuat FootYawQ(FVector::UpVector,FMath::DegreesToRadians(HipYawDeg*.45f));
            for(int32 I=0;I<2;++I)
            {
                const auto FootIdx=Feet[I].GetCompactPoseIndex(Bones);
                const auto KneeIdx=Bones.GetParentBoneIndex(FootIdx);
                const auto ThighIdx=Bones.GetParentBoneIndex(KneeIdx);
                const FVector NewHipLoc=Pose.GetComponentSpaceTransform(ThighIdx).GetLocation();
                FTransform Target=FootTargets[I];
                Target.SetLocation(HipOrigin+FootYawQ.RotateVector(Target.GetLocation()-HipOrigin)+FootOff[I]*PoseScale);
                Target.SetLocation(Legs[I].Reachable(NewHipLoc,Target.GetLocation()));
                Target.SetRotation((FootYawQ*Target.GetRotation()).GetNormalized());
                const FVector ForwardPole=NewHipLoc+FVector(I==0?-18.f:18.f,82.f,-22.f)*PoseScale;
                const FVector Pole=FMath::Lerp(Legs[I].Pole(NewHipLoc,Target.GetLocation()),ForwardPole,.55f);
                Solve(Pose,Feet[I],Target,Pole,1.f);
            }
        }
    }

    // Subtle upper-torso bracing/recoil during Guard, GuardHit, GuardBreak, ShieldBash, ShieldSlam, and ShieldCharge.
    // Body mesh space: +X left, +Y forward, +Z up.
    // +TorsoYaw rotates left shoulder (+X) forward (+Y) into the block/bash; -TorsoYaw opens left shoulder backward.
    if((Mode==3||Mode==4||Mode==5||Mode==6||Mode==7||Mode==8||Mode==9||Mode==10||Mode==11)&&Spine.IsValidToEvaluate(Bones))
    {
        float TorsoYaw=0.f,TorsoPitch=0.f;
        if(Mode==3)
        {
            const float Brace=Ease(P);
            TorsoYaw=11.f*Brace;
            TorsoPitch=-4.5f*Brace;
        }
        else if(Mode==4)
        {
            const float HitKick=FMath::Sin(PI*FMath::Clamp(P/.38f,0.f,1.f))*FMath::Exp(-P*4.5f);
            TorsoYaw=11.f-12.f*HitKick;
            TorsoPitch=-4.5f+5.5f*HitKick;
        }
        else if(Mode==5)
        {
            const float Open=Ease(P/.18f);
            const float Rec=1.f-Ease((P-.62f)/.38f);
            const float Tremor=FMath::Sin(P*32.f)*1.4f*Open*Rec;
            TorsoYaw=(-15.f*Open*Rec)+Tremor;
            TorsoPitch=7.f*Open*Rec;
        }
        else if(Mode==6)
        {
            // Refined 3P Quick Shield Bash (0.46 s): compact coil -> square-boss centerline punch -> tactile kinetic settle.
            if(P<.11f)
            {
                const float W=Ease(P/.11f);
                TorsoYaw=FMath::Lerp(0.f,-8.f,W);
                TorsoPitch=FMath::Lerp(0.f,2.5f,W);
            }
            else if(P<.22f)
            {
                const float S=FMath::Clamp((P-.11f)/.11f,0.f,1.f);
                const float K=FMath::Pow(S,1.50f);
                TorsoYaw=FMath::Lerp(-8.f,18.f,K);
                TorsoPitch=FMath::Lerp(2.5f,-7.5f,K);
            }
            else if(P<.54f)
            {
                const float F=Ease((P-.22f)/.32f);
                TorsoYaw=FMath::Lerp(18.f,14.f,F);
                TorsoPitch=FMath::Lerp(-7.5f,-5.5f,F);
            }
            else
            {
                const float R=Ease((P-.54f)/.46f);
                TorsoYaw=FMath::Lerp(14.f,0.f,R);
                TorsoPitch=FMath::Lerp(-5.5f,0.f,R);
            }
        }
        else if(Mode==7)
        {
            // Refined 3P Shield Slam (0.54 s): clean front-chest gather -> wide 120-deg front-left horizontal whip -> kinetic arrest.
            if(P<.145f)
            {
                const float W=Ease(P/.145f);
                TorsoYaw=FMath::Lerp(0.f,15.f,W);
                TorsoPitch=FMath::Lerp(0.f,-4.5f,W);
            }
            else if(P<.285f)
            {
                const float S=FMath::Clamp((P-.145f)/.140f,0.f,1.f);
                const float K=FMath::Pow(S,1.55f);
                TorsoYaw=FMath::Lerp(15.f,-12.f,K);
                TorsoPitch=FMath::Lerp(-4.5f,2.f,K);
            }
            else if(P<.600f)
            {
                const float H=Ease((P-.285f)/.315f);
                TorsoYaw=FMath::Lerp(-12.f,-10.f,H);
                TorsoPitch=FMath::Lerp(2.f,1.f,H);
            }
            else
            {
                const float R=Ease((P-.600f)/.400f);
                TorsoYaw=FMath::Lerp(-10.f,0.f,R);
                TorsoPitch=FMath::Lerp(1.f,0.f,R);
            }
        }
        else if(Mode==8)
        {
            // Shield Charge V4 (0.90 s): centered guard-brace prep -> aggressive forward-leaning accelerating bull-rush -> brake.
            if(P<.161f)
            {
                const float B=Ease(P/.161f);
                TorsoYaw=FMath::Lerp(0.f,11.f,B);
                TorsoPitch=FMath::Lerp(0.f,-6.5f,B);
            }
            else if(P<.222f)
            {
                const float C=Ease((P-.161f)/.061f);
                TorsoYaw=FMath::Lerp(11.f,13.f,C);
                TorsoPitch=FMath::Lerp(-6.5f,-10.5f,C);
            }
            else if(P<.622f)
            {
                const float U=(P-.222f)/.400f;
                const float Phase=3.2f*(.20f*U+.80f*U*U)*2.f*PI;
                const float Pulse=FMath::Sin(Phase)*FMath::Sin(PI*U)*(.35f+.65f*U);
                TorsoYaw=13.f+1.8f*Pulse;
                TorsoPitch=-10.5f-4.0f*U-1.2f*FMath::Abs(Pulse);
            }
            else if(P<.689f)
            {
                const float S=Ease((P-.622f)/.067f);
                TorsoYaw=FMath::Lerp(13.f,15.f,S);
                TorsoPitch=FMath::Lerp(-14.5f,-15.5f,S);
            }
            else if(P<.833f)
            {
                const float A=Ease((P-.689f)/.144f);
                TorsoYaw=FMath::Lerp(15.f,11.f,A);
                TorsoPitch=FMath::Lerp(-15.5f,-5.0f,A);
            }
            else
            {
                const float R=Ease((P-.833f)/.167f);
                TorsoYaw=FMath::Lerp(11.f,0.f,R);
                TorsoPitch=FMath::Lerp(-5.0f,0.f,R);
            }
        }
        else if(Mode==9)
        {
            const float Brace=Ease(P);
            TorsoYaw=5.8f*Brace;
            TorsoPitch=-2.2f*Brace;
        }
        else if(Mode==10)
        {
            // ShieldThrow (0.667 s): wide behind-left-shoulder backswing -> centrifugal whip release -> catch-ready wait.
            if(P<.300f)
            {
                const float W=Ease(P/.300f);
                TorsoYaw=FMath::Lerp(0.f,-16.f,W);
                TorsoPitch=FMath::Lerp(0.f,3.5f,W);
            }
            else if(P<.450f)
            {
                const float K=FMath::Pow(FMath::Clamp((P-.300f)/.150f,0.f,1.f),1.35f);
                TorsoYaw=FMath::Lerp(-16.f,18.f,K);
                TorsoPitch=FMath::Lerp(3.5f,-6.0f,K);
            }
            else if(P<.750f)
            {
                const float H=Ease((P-.450f)/.300f);
                TorsoYaw=FMath::Lerp(18.f,10.f,H);
                TorsoPitch=FMath::Lerp(-6.0f,-2.5f,H);
            }
            else
            {
                const float R=Ease((P-.750f)/.250f);
                TorsoYaw=FMath::Lerp(10.f,3.f,R);
                TorsoPitch=FMath::Lerp(-2.5f,-1.0f,R);
            }
        }
        else if(Mode==11)
        {
            // ShieldThrowCatch (0.567 s): open-palm intercept reach -> weighty recoil absorb -> Carry.
            if(P<.235f)
            {
                const float U=Ease(P/.235f);
                TorsoYaw=FMath::Lerp(3.f,9.f,U);
                TorsoPitch=FMath::Lerp(-1.f,-3.5f,U);
            }
            else if(P<.530f)
            {
                const float U=1.f-FMath::Pow(1.f-FMath::Clamp((P-.235f)/.295f,0.f,1.f),2.1f);
                TorsoYaw=FMath::Lerp(9.f,-10.f,U);
                TorsoPitch=FMath::Lerp(-3.5f,4.5f,U);
            }
            else
            {
                const float R=Ease((P-.530f)/.470f);
                TorsoYaw=FMath::Lerp(-10.f,0.f,R);
                TorsoPitch=FMath::Lerp(4.5f,0.f,R);
            }
        }
        if(!FMath::IsNearlyZero(TorsoYaw)||!FMath::IsNearlyZero(TorsoPitch))
        {
            const auto ChestIdx=Spine.GetCompactPoseIndex(Bones);
            auto ChestT=Pose.GetComponentSpaceTransform(ChestIdx);
            const FQuat Turn=FQuat(FVector::UpVector,FMath::DegreesToRadians(TorsoYaw))*
                FQuat(FVector::ForwardVector,FMath::DegreesToRadians(TorsoPitch));
            ChestT.SetRotation((Turn*ChestT.GetRotation()).GetNormalized());
            TArray<FBoneTransform,TInlineAllocator<1>> Change;
            Change.Emplace(ChestIdx,ChestT);
            Pose.LocalBlendCSBoneTransforms(Change,1.f);
        }
    }

    Out.Pose=Pose.GetPose();
    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Pose,Out.Pose);

    FPoseContext Authored(Out);
    TorchCarry.Evaluate(Authored);

    const auto Wrist=Hands[1].GetCompactPoseIndex(Bones);
    const auto Elbow=Bones.GetParentBoneIndex(Wrist);
    const auto Upper=Bones.GetParentBoneIndex(Elbow);
    const auto Clavicle=Bones.GetParentBoneIndex(Upper);
    const auto Chest=Bones.GetParentBoneIndex(Clavicle);

    // Mirror the complete anatomical right-arm donor (clavicle..hand + twist/corrective helpers)
    // onto the left arm in native bind frames.
    const auto ReflectX=[](const FQuat& Q){return FQuat(Q.X,-Q.Y,-Q.Z,Q.W).GetNormalized();};
    FCSPose<FCompactPose> RightCS;RightCS.InitPose(Authored.Pose);
    const FQuat ChestBind=HammerCastChestBind;
    const FQuat MirroredChest=(ReflectX(RightCS.GetComponentSpaceTransform(Chest).GetRotation()*ChestBind.Inverse())*ChestBind).GetNormalized();
    TArray<FQuat,TInlineAllocator<64>> MirroredCS;
    MirroredCS.SetNum(PistolArmMirror.Num());
    for(int32 I=0;I<PistolArmMirror.Num();++I)
    {
        const auto& Pair=PistolArmMirror[I];
        const FQuat RightRot=RightCS.GetComponentSpaceTransform(Pair.Right).GetRotation();
        MirroredCS[I]=(ReflectX(RightRot*Pair.RightBind.Inverse())*Pair.LeftBind).GetNormalized();
    }
    for(int32 I=0;I<PistolArmMirror.Num();++I)
    {
        const auto& Pair=PistolArmMirror[I];
        const FQuat ParentRot=Pair.Parent!=INDEX_NONE?MirroredCS[Pair.Parent]:MirroredChest;
        Authored.Pose[Pair.Left]=Bones.GetRefPoseTransform(Pair.Left);
        Authored.Pose[Pair.Left].SetRotation((ParentRot.Inverse()*MirroredCS[I]).GetNormalized());
    }

    // Lock hand_l local rotation cleanly to neutral straight wrist so the forearm
    // stays dead-center inside the wooden buckler's rear leather strap (系带) in every pose.
    const FQuat RefWristRot=Bones.GetRefPoseTransform(Wrist).GetRotation();
    Authored.Pose[Wrist].SetRotation(RefWristRot);

    // Compute ergonomic clavicle + shoulder + 1-DOF elbow staging in live torso heading frame.
    // Body mesh axes: +Y forward, +X left, +Z up.
    // +Yaw turns forward (+Y) toward right (-X / across chest), -Yaw opens outward left (+X).
    // +Pitch lifts arm up (+Z), -Pitch lowers arm down (-Z).
    // +Roll abducts left arm outward (+X), -Roll adducts inward (-X).
    // +ElbowDelta increases elbow flexion, -ElbowDelta extends forearm.
    const float Stride=FMath::Sin(GaitPhase*2.f*PI+PI)*WalkAlpha;
    const float Breath=FMath::Sin(Clock*2.0f+1.2f)*(1.f-WalkAlpha);
    const float ClampedPitch=FMath::Clamp(State.AimPitch,-38.f,45.f);

    // Natural relaxed medieval Carry pose (V2 calibrated to TorchCarry's 90-deg bent donor elbow):
    // Negative ElbowDelta (-18 deg) + lowered Pitch (-46 deg) lets the upper arm hang naturally beside the left
    // ribcage and the buckler rest comfortably at hip/lower-rib height (X ~ +18..24 cm, Y ~ +22..26 cm, Z ~ 106..113 cm).
    const float CarryYaw=-26.f+14.f*Sprint+Stride*(2.5f+2.0f*Sprint);
    const float CarryPitch=-46.f+ClampedPitch*.18f*(1.f-.45f*Sprint)+16.f*Sprint-4.f*Crouch+Stride*(3.2f+2.8f*Sprint)+Breath*1.0f;
    const float CarryRoll=24.f+2.f*Sprint-2.f*Crouch;
    const float CarryElbow=-18.f+22.f*Sprint+6.f*Crouch-FMath::Max(0.f,ClampedPitch)*.14f-1.8f*Stride+Breath*.5f;
    const float CarryClavYaw=-5.f+4.f*Sprint;
    const float CarryClavPitch=-6.f+3.f*Sprint;

    // Natural Centered Guard Hold pose (V2): forearm braced comfortably across mid-upper chest
    // (X ~ -8..-13 cm in combat stance, Y ~ +24..28 cm, Z ~ 129..133 cm) so the warrior peers cleanly OVER
    // the top iron rim while squaring the iron boss decisively forward (FrontNormal.Y >= 0.93).
    const float GuardYaw=16.f;
    const float GuardPitch=-25.f+ClampedPitch*.42f-4.f*Crouch+Breath*.6f;
    const float GuardRoll=25.f;
    const float GuardElbow=22.f-FMath::Max(0.f,ClampedPitch)*.15f;
    const float GuardClavYaw=10.f;
    const float GuardClavPitch=-3.f;

    // Attack Yield pose: opens buckler cleanly wider outer-left & lower so main-hand slashes/shots have wide clearance.
    const float YieldYaw=-46.f;
    const float YieldPitch=-44.f+ClampedPitch*.18f-4.f*Crouch;
    const float YieldRoll=36.f;
    const float YieldElbow=-22.f;
    const float YieldClavYaw=-10.f;
    const float YieldClavPitch=-7.f;

    float ShoulderYaw=CarryYaw,ShoulderPitch=CarryPitch,ShoulderRoll=CarryRoll,ElbowDelta=CarryElbow;
    float ClavYaw=CarryClavYaw,ClavPitch=CarryClavPitch;

    if(Mode==0&&State.Family==TEXT("Pistol"))
    {
        // Sympathetic in-place 3P recoil tremor when firing pistol in hipfire (zero AttackYield dodging).
        const float ShotAge=FMath::Max(0.f,Clock-State.LastShotAt);
        if(ShotAge<0.20f)
        {
            const float Onset=1.f-FMath::Exp(-ShotAge/0.012f);
            const float Decay=FMath::Exp(-18.f*ShotAge)*(1.f-FMath::SmoothStep(0.12f,0.20f,ShotAge));
            const float K=Onset*Decay;
            ShoulderPitch-=2.2f*K;
            ShoulderYaw-=1.4f*K;
            ElbowDelta+=1.8f*K;
        }
    }
    if(Mode==1)
    {
        // Equip: non-linear wide-left hip haul with oak-and-iron snap-in overshoot & critically damped settle into Carry.
        const auto Quintic=[](float U){U=FMath::Clamp(U,0.f,1.f);return U*U*U*(10.f+U*(-15.f+6.f*U));};
        if(P<=.64f)
        {
            const float S=P/.64f;
            const float K=1.f-FMath::Pow(1.f-Ease(S),1.35f);
            const float Bow=FMath::Sin(PI*S);
            ShoulderYaw=FMath::Lerp(-54.f,CarryYaw+3.5f,K)-8.f*Bow;
            ShoulderPitch=FMath::Lerp(-60.f,CarryPitch+5.5f,K)-3.f*Bow;
            ShoulderRoll=FMath::Lerp(38.f,CarryRoll-2.5f,K)+7.f*Bow;
            ElbowDelta=FMath::Lerp(-26.f,CarryElbow+4.f,K);
            ClavYaw=FMath::Lerp(-12.f,CarryClavYaw+1.5f,K);
            ClavPitch=FMath::Lerp(-10.f,CarryClavPitch+1.8f,K);
        }
        else
        {
            const float T=(P-.64f)/.36f;
            const float D=1.f-Quintic(T);
            const float Dip=FMath::Sin(PI*T)*(1.f-T);
            ShoulderYaw=CarryYaw+3.5f*D;
            ShoulderPitch=CarryPitch+5.5f*D-1.2f*Dip;
            ShoulderRoll=CarryRoll-2.5f*D;
            ElbowDelta=CarryElbow+4.f*D-1.f*Dip;
            ClavYaw=CarryClavYaw+1.5f*D;
            ClavPitch=CarryClavPitch+1.8f*D-.5f*Dip;
        }
    }
    else if(Mode==2)
    {
        // AttackYield: P is smooth yield weight [0..1].
        const float Y=Ease(P);
        ShoulderYaw=FMath::Lerp(CarryYaw,YieldYaw,Y);
        ShoulderPitch=FMath::Lerp(CarryPitch,YieldPitch,Y);
        ShoulderRoll=FMath::Lerp(CarryRoll,YieldRoll,Y);
        ElbowDelta=FMath::Lerp(CarryElbow,YieldElbow,Y);
        ClavYaw=FMath::Lerp(CarryClavYaw,YieldClavYaw,Y);
        ClavPitch=FMath::Lerp(CarryClavPitch,YieldClavPitch,Y);
    }
    else if(Mode==3)
    {
        // Guard Raise / Hold / Lower: P is GuardPoseTime / GuardRaiseSeconds in [0..1].
        const float G=Ease(P);
        ShoulderYaw=FMath::Lerp(CarryYaw,GuardYaw,G);
        ShoulderPitch=FMath::Lerp(CarryPitch,GuardPitch,G);
        ShoulderRoll=FMath::Lerp(CarryRoll,GuardRoll,G);
        ElbowDelta=FMath::Lerp(CarryElbow,GuardElbow,G);
        ClavYaw=FMath::Lerp(CarryClavYaw,GuardClavYaw,G);
        ClavPitch=FMath::Lerp(CarryClavPitch,GuardClavPitch,G);
    }
    else if(Mode==4)
    {
        // GuardHit: sharp shock-absorption punch back & slightly outward, then snappy recovery into GuardHold.
        const float Impulse=P<.18f?Ease(P/.18f):(1.f-Ease((P-.18f)/.82f));
        const float Snap=FMath::Sin(PI*FMath::Clamp((P-.35f)/.55f,0.f,1.f))*3.f;
        ShoulderYaw=GuardYaw-14.f*Impulse+Snap*.5f;
        ShoulderPitch=GuardPitch-6.f*Impulse+Snap*.6f;
        ShoulderRoll=GuardRoll+9.f*Impulse;
        ElbowDelta=GuardElbow+10.f*Impulse-Snap*.5f;
        ClavYaw=GuardClavYaw-8.f*Impulse;
        ClavPitch=GuardClavPitch-4.f*Impulse;
    }
    else if(Mode==5)
    {
        // GuardBreak: knocked violently wide outer-left, dazed tremor hold, fatigued return to Carry.
        if(P<.18f)
        {
            const float K=Ease(P/.18f);
            ShoulderYaw=FMath::Lerp(GuardYaw,-54.f,K);
            ShoulderPitch=FMath::Lerp(GuardPitch,-18.f,K);
            ShoulderRoll=FMath::Lerp(GuardRoll,46.f,K);
            ElbowDelta=FMath::Lerp(GuardElbow,-18.f,K);
            ClavYaw=FMath::Lerp(GuardClavYaw,-16.f,K);
            ClavPitch=FMath::Lerp(GuardClavPitch,-6.f,K);
        }
        else if(P<.64f)
        {
            const float Tremor=FMath::Sin((P-.18f)*36.f)*2.2f*(1.f-(P-.18f)/.46f);
            const float Droop=Ease((P-.18f)/.46f);
            ShoulderYaw=-54.f+8.f*Droop+Tremor;
            ShoulderPitch=-18.f-8.f*Droop+Tremor*.5f;
            ShoulderRoll=46.f-4.f*Droop;
            ElbowDelta=-18.f+4.f*Droop;
            ClavYaw=-16.f+4.f*Droop;
            ClavPitch=-6.f-2.f*Droop;
        }
        else
        {
            const float R=Ease((P-.64f)/.36f);
            ShoulderYaw=FMath::Lerp(-46.f,CarryYaw,R);
            ShoulderPitch=FMath::Lerp(-26.f,CarryPitch,R);
            ShoulderRoll=FMath::Lerp(42.f,CarryRoll,R);
            ElbowDelta=FMath::Lerp(-14.f,CarryElbow,R);
            ClavYaw=FMath::Lerp(-12.f,CarryClavYaw,R);
            ClavPitch=FMath::Lerp(-8.f,CarryClavPitch,R);
        }
    }
    else if(Mode==6)
    {
        // Refined 3P Quick Shield Bash (V2): compact chest chamber -> square-boss forward punch (keeping athletic elbow
        // bend +8 deg so the forearm-strapped iron boss smashes dead forward n.Y >= 0.88 instead of turning sideways!).
        const float AimLift=ClampedPitch*.42f-4.f*Crouch;
        if(P<.11f)
        {
            const float W=Ease(P/.11f);
            ShoulderYaw=FMath::Lerp(CarryYaw,6.f,W);
            ShoulderPitch=FMath::Lerp(CarryPitch,-24.f+AimLift,W);
            ShoulderRoll=FMath::Lerp(CarryRoll,24.f,W);
            ElbowDelta=FMath::Lerp(CarryElbow,24.f,W);
            ClavYaw=FMath::Lerp(CarryClavYaw,-3.f,W);
            ClavPitch=FMath::Lerp(CarryClavPitch,-2.f,W);
        }
        else if(P<.22f)
        {
            const float S=FMath::Clamp((P-.11f)/.11f,0.f,1.f);
            const float K=FMath::Pow(S,1.50f);
            ShoulderYaw=FMath::Lerp(6.f,10.f,K);
            ShoulderPitch=FMath::Lerp(-24.f+AimLift,-10.f+AimLift,K);
            ShoulderRoll=FMath::Lerp(24.f,16.f,K);
            ElbowDelta=FMath::Lerp(24.f,2.f,K);
            ClavYaw=FMath::Lerp(-3.f,16.f,K);
            ClavPitch=FMath::Lerp(-2.f,0.f,K);
        }
        else if(P<.54f)
        {
            // Tactile kinetic absorption settle (natural weight transfer instead of robotic statue hold).
            const float F=Ease((P-.22f)/.32f);
            ShoulderYaw=FMath::Lerp(10.f,9.f,F);
            ShoulderPitch=FMath::Lerp(-10.f+AimLift,-13.f+AimLift,F);
            ShoulderRoll=FMath::Lerp(16.f,19.f,F);
            ElbowDelta=FMath::Lerp(2.f,7.f,F);
            ClavYaw=FMath::Lerp(16.f,13.f,F);
            ClavPitch=FMath::Lerp(0.f,-1.f,F);
        }
        else
        {
            const float R=Ease((P-.54f)/.46f);
            ShoulderYaw=FMath::Lerp(9.f,CarryYaw,R);
            ShoulderPitch=FMath::Lerp(-13.f+AimLift,CarryPitch,R);
            ShoulderRoll=FMath::Lerp(19.f,CarryRoll,R);
            ElbowDelta=FMath::Lerp(7.f,CarryElbow,R);
            ClavYaw=FMath::Lerp(13.f,CarryClavYaw,R);
            ClavPitch=FMath::Lerp(-1.f,CarryClavPitch,R);
        }
    }
    else if(Mode==7)
    {
        // Refined 3P Shield Slam (V2):
        //   0.000..0.145: clean chest-height gather (Z ~ 130 cm, Y ~ 24 cm, zero chest clipping)
        //   0.145..0.285: explosive 120-deg horizontal outward whip finishing wide FRONT-LEFT (Y > 25 cm, n.Y >= 0!)
        //   0.285..0.600: weighty momentum arrest settle -> 0.600..1.000 crisp return to Carry.
        const float AimLift=ClampedPitch*.38f-4.f*Crouch;
        if(P<.145f)
        {
            const float W=Ease(P/.145f);
            ShoulderYaw=FMath::Lerp(CarryYaw,18.f,W);
            ShoulderPitch=FMath::Lerp(CarryPitch,-23.f+AimLift,W);
            ShoulderRoll=FMath::Lerp(CarryRoll,20.f,W);
            ElbowDelta=FMath::Lerp(CarryElbow,22.f,W);
            ClavYaw=FMath::Lerp(CarryClavYaw,10.f,W);
            ClavPitch=FMath::Lerp(CarryClavPitch,-2.f,W);
        }
        else if(P<.285f)
        {
            const float S=FMath::Clamp((P-.145f)/.140f,0.f,1.f);
            const float K=FMath::Pow(S,1.55f);
            const float RiseArc=FMath::Sin(PI*S)*4.5f;
            ShoulderYaw=FMath::Lerp(18.f,-15.f,K);
            ShoulderPitch=FMath::Lerp(-23.f+AimLift,-8.f+AimLift,K)+RiseArc;
            ShoulderRoll=FMath::Lerp(20.f,22.f,K);
            ElbowDelta=FMath::Lerp(22.f,-2.f,K);
            ClavYaw=FMath::Lerp(10.f,-6.f,K);
            ClavPitch=FMath::Lerp(-2.f,1.f,K);
        }
        else if(P<.600f)
        {
            const float H=Ease((P-.285f)/.315f);
            ShoulderYaw=FMath::Lerp(-15.f,-13.f,H);
            ShoulderPitch=FMath::Lerp(-8.f+AimLift,-10.f+AimLift,H);
            ShoulderRoll=FMath::Lerp(22.f,21.f,H);
            ElbowDelta=FMath::Lerp(-2.f,0.f,H);
            ClavYaw=FMath::Lerp(-6.f,-5.f,H);
            ClavPitch=FMath::Lerp(1.f,0.f,H);
        }
        else
        {
            const float R=Ease((P-.600f)/.400f);
            ShoulderYaw=FMath::Lerp(-13.f,CarryYaw,R);
            ShoulderPitch=FMath::Lerp(-10.f+AimLift,CarryPitch,R);
            ShoulderRoll=FMath::Lerp(21.f,CarryRoll,R);
            ElbowDelta=FMath::Lerp(0.f,CarryElbow,R);
            ClavYaw=FMath::Lerp(-5.f,CarryClavYaw,R);
            ClavPitch=FMath::Lerp(0.f,CarryClavPitch,R);
        }
    }
    else if(Mode==8)
    {
        // Shield Charge V4 (0.90 s): centered chest-height guard-brace prep -> accelerating bull-rush -> compact ram -> brake -> Carry.
        const float AimLift=ClampedPitch*.38f-4.f*Crouch;
        const float BraceYaw=GuardYaw+0.5f;
        const float BracePitch=-23.5f+AimLift;
        const float BraceRoll=GuardRoll-2.f;
        const float BraceElbow=GuardElbow+2.f;
        const float BraceClavYaw=GuardClavYaw+1.f;
        const float BraceClavPitch=GuardClavPitch+.5f;
        if(P<.161f)
        {
            const float B=Ease(P/.161f);
            ShoulderYaw=FMath::Lerp(CarryYaw,GuardYaw,B);
            ShoulderPitch=FMath::Lerp(CarryPitch,GuardPitch,B);
            ShoulderRoll=FMath::Lerp(CarryRoll,GuardRoll,B);
            ElbowDelta=FMath::Lerp(CarryElbow,GuardElbow,B);
            ClavYaw=FMath::Lerp(CarryClavYaw,GuardClavYaw,B);
            ClavPitch=FMath::Lerp(CarryClavPitch,GuardClavPitch,B);
        }
        else if(P<.222f)
        {
            const float C=Ease((P-.161f)/.061f);
            ShoulderYaw=FMath::Lerp(GuardYaw,BraceYaw,C);
            ShoulderPitch=FMath::Lerp(GuardPitch,BracePitch,C);
            ShoulderRoll=FMath::Lerp(GuardRoll,BraceRoll,C);
            ElbowDelta=FMath::Lerp(GuardElbow,BraceElbow,C);
            ClavYaw=FMath::Lerp(GuardClavYaw,BraceClavYaw,C);
            ClavPitch=FMath::Lerp(GuardClavPitch,BraceClavPitch,C);
        }
        else if(P<.622f)
        {
            const float U=(P-.222f)/.400f;
            const float Phase=3.2f*(.20f*U+.80f*U*U)*2.f*PI;
            const float ChargeStride=FMath::Sin(Phase)*FMath::Sin(PI*U)*(.35f+.65f*U);
            ShoulderYaw=BraceYaw+1.2f*ChargeStride;
            ShoulderPitch=BracePitch+1.0f*FMath::Abs(ChargeStride);
            ShoulderRoll=BraceRoll-1.2f*FMath::Abs(ChargeStride);
            ElbowDelta=BraceElbow-2.0f*FMath::Abs(ChargeStride);
            ClavYaw=BraceClavYaw+1.4f*FMath::Abs(ChargeStride);
            ClavPitch=BraceClavPitch+.6f*ChargeStride;
        }
        else if(P<.689f)
        {
            const float S=Ease((P-.622f)/.067f);
            ShoulderYaw=FMath::Lerp(BraceYaw,GuardYaw+1.5f,S);
            ShoulderPitch=FMath::Lerp(BracePitch,-20.f+AimLift,S);
            ShoulderRoll=FMath::Lerp(BraceRoll,GuardRoll-4.f,S);
            ElbowDelta=FMath::Lerp(BraceElbow,GuardElbow-5.f,S);
            ClavYaw=FMath::Lerp(BraceClavYaw,GuardClavYaw+4.f,S);
            ClavPitch=FMath::Lerp(BraceClavPitch,GuardClavPitch+1.2f,S);
        }
        else if(P<.833f)
        {
            const float A=Ease((P-.689f)/.144f);
            ShoulderYaw=FMath::Lerp(GuardYaw+1.5f,GuardYaw,A);
            ShoulderPitch=FMath::Lerp(-20.f+AimLift,GuardPitch,A);
            ShoulderRoll=FMath::Lerp(GuardRoll-4.f,GuardRoll,A);
            ElbowDelta=FMath::Lerp(GuardElbow-5.f,GuardElbow,A);
            ClavYaw=FMath::Lerp(GuardClavYaw+4.f,GuardClavYaw,A);
            ClavPitch=FMath::Lerp(GuardClavPitch+1.2f,GuardClavPitch,A);
        }
        else
        {
            const float R=Ease((P-.833f)/.167f);
            ShoulderYaw=FMath::Lerp(GuardYaw,CarryYaw,R);
            ShoulderPitch=FMath::Lerp(GuardPitch,CarryPitch,R);
            ShoulderRoll=FMath::Lerp(GuardRoll,CarryRoll,R);
            ElbowDelta=FMath::Lerp(GuardElbow,CarryElbow,R);
            ClavYaw=FMath::Lerp(GuardClavYaw,CarryClavYaw,R);
            ClavPitch=FMath::Lerp(GuardClavPitch,CarryClavPitch,R);
        }
    }
    else if(Mode==9)
    {
        // Pistol-Shield Braced ADS V2: square the buckler PERPENDICULAR to the aim direction (matching GuardHold's
        // frontal shield wall, FrontNormal.Y >= 0.94) so the left forearm crosses horizontally across the chest
        // and post-GunAim 2-Bone IK in FFPSBodyGunAimNode seats the top iron rim cleanly beneath the aimed pistol.
        const float BraceYaw=16.5f;
        const float BracePitch=-27.5f+ClampedPitch*.62f-4.f*Crouch+Breath*.25f;
        const float BraceRoll=24.5f;
        const float BraceElbow=21.0f-FMath::Max(0.f,ClampedPitch)*.14f;
        const float BraceClavYaw=11.0f;
        const float BraceClavPitch=-2.5f;
        const float G=Ease(P);
        const float Settle=FMath::Sin(PI*FMath::Clamp((P-.65f)/.35f,0.f,1.f))*0.85f;
        ShoulderYaw=FMath::Lerp(CarryYaw,BraceYaw,G)+Settle*.20f;
        ShoulderPitch=FMath::Lerp(CarryPitch,BracePitch,G)-Settle*.40f;
        ShoulderRoll=FMath::Lerp(CarryRoll,BraceRoll,G)-Settle*.20f;
        ElbowDelta=FMath::Lerp(CarryElbow,BraceElbow,G)+Settle*.25f;
        ClavYaw=FMath::Lerp(CarryClavYaw,BraceClavYaw,G);
        ClavPitch=FMath::Lerp(CarryClavPitch,BraceClavPitch,G);
    }
    else if(Mode==10)
    {
        // ShieldThrow V6 (0.667 s, release at P=0.45):
        //   0.000..0.300: wide behind-left-shoulder backswing coil
        //   0.300..0.450: explosive circular centrifugal sling release
        //   0.450..0.550: cross-body follow-through -> 0.550..0.750 arrest -> 0.750..1.000 open catch-ready wait.
        const float AimLift=ClampedPitch*.42f-4.f*Crouch;
        if(P<.300f)
        {
            const float W=Ease(P/.300f);
            ShoulderYaw=FMath::Lerp(CarryYaw,-64.f,W);
            ShoulderPitch=FMath::Lerp(CarryPitch,-14.f+AimLift,W);
            ShoulderRoll=FMath::Lerp(CarryRoll,44.f,W);
            ElbowDelta=FMath::Lerp(CarryElbow,-14.f,W);
            ClavYaw=FMath::Lerp(CarryClavYaw,-16.f,W);
            ClavPitch=FMath::Lerp(CarryClavPitch,3.f,W);
        }
        else if(P<.450f)
        {
            const float K=FMath::Pow(FMath::Clamp((P-.300f)/.150f,0.f,1.f),1.32f);
            ShoulderYaw=FMath::Lerp(-64.f,16.f,K);
            ShoulderPitch=FMath::Lerp(-14.f+AimLift,-6.f+AimLift,K);
            ShoulderRoll=FMath::Lerp(44.f,14.f,K);
            ElbowDelta=FMath::Lerp(-14.f,-32.f,K);
            ClavYaw=FMath::Lerp(-16.f,14.f,K);
            ClavPitch=FMath::Lerp(3.f,-1.f,K);
        }
        else if(P<.550f)
        {
            const float F=Ease((P-.450f)/.100f);
            ShoulderYaw=FMath::Lerp(16.f,24.f,F);
            ShoulderPitch=FMath::Lerp(-6.f+AimLift,-10.f+AimLift,F);
            ShoulderRoll=FMath::Lerp(14.f,10.f,F);
            ElbowDelta=FMath::Lerp(-32.f,-26.f,F);
            ClavYaw=FMath::Lerp(14.f,16.f,F);
            ClavPitch=FMath::Lerp(-1.f,-2.f,F);
        }
        else if(P<.750f)
        {
            const float H=Ease((P-.550f)/.200f);
            ShoulderYaw=FMath::Lerp(24.f,12.f,H);
            ShoulderPitch=FMath::Lerp(-10.f+AimLift,-18.f+AimLift,H);
            ShoulderRoll=FMath::Lerp(10.f,16.f,H);
            ElbowDelta=FMath::Lerp(-26.f,-10.f,H);
            ClavYaw=FMath::Lerp(16.f,8.f,H);
            ClavPitch=FMath::Lerp(-2.f,-3.f,H);
        }
        else
        {
            const float R=Ease((P-.750f)/.250f);
            ShoulderYaw=FMath::Lerp(12.f,-14.f,R);
            ShoulderPitch=FMath::Lerp(-18.f+AimLift,-28.f+AimLift,R);
            ShoulderRoll=FMath::Lerp(16.f,22.f,R);
            ElbowDelta=FMath::Lerp(-10.f,6.f,R);
            ClavYaw=FMath::Lerp(8.f,0.f,R);
            ClavPitch=FMath::Lerp(-3.f,-4.f,R);
        }
    }
    else if(Mode==11)
    {
        // ShieldThrowCatch V6 (0.567 s, contact slam at P=0.235):
        //   0.000..0.235: forward open-palm reach intercept
        //   0.235..0.530: heavy catch impact recoil absorb
        //   0.530..0.676: oak-and-iron rebound -> 0.676..1.000 Carry settle.
        const float AimLift=ClampedPitch*.42f-4.f*Crouch;
        if(P<.235f)
        {
            const float U=Ease(P/.235f);
            ShoulderYaw=FMath::Lerp(-14.f,8.f,U);
            ShoulderPitch=FMath::Lerp(-28.f+AimLift,-14.f+AimLift,U);
            ShoulderRoll=FMath::Lerp(22.f,18.f,U);
            ElbowDelta=FMath::Lerp(6.f,-14.f,U);
            ClavYaw=FMath::Lerp(0.f,10.f,U);
            ClavPitch=FMath::Lerp(-4.f,-1.f,U);
        }
        else if(P<.530f)
        {
            const float U=1.f-FMath::Pow(1.f-FMath::Clamp((P-.235f)/.295f,0.f,1.f),2.1f);
            ShoulderYaw=FMath::Lerp(8.f,-30.f,U);
            ShoulderPitch=FMath::Lerp(-14.f+AimLift,-36.f+AimLift,U);
            ShoulderRoll=FMath::Lerp(18.f,34.f,U);
            ElbowDelta=FMath::Lerp(-14.f,26.f,U);
            ClavYaw=FMath::Lerp(10.f,-10.f,U);
            ClavPitch=FMath::Lerp(-1.f,-7.f,U);
        }
        else if(P<.676f)
        {
            const float B=Ease((P-.530f)/.146f);
            ShoulderYaw=FMath::Lerp(-30.f,-22.f,B);
            ShoulderPitch=FMath::Lerp(-36.f+AimLift,-34.f+AimLift,B);
            ShoulderRoll=FMath::Lerp(34.f,27.f,B);
            ElbowDelta=FMath::Lerp(26.f,4.f,B);
            ClavYaw=FMath::Lerp(-10.f,-4.f,B);
            ClavPitch=FMath::Lerp(-7.f,-5.f,B);
        }
        else
        {
            const float R=Ease((P-.676f)/.324f);
            ShoulderYaw=FMath::Lerp(-22.f,CarryYaw,R);
            ShoulderPitch=FMath::Lerp(-34.f+AimLift,CarryPitch,R);
            ShoulderRoll=FMath::Lerp(27.f,CarryRoll,R);
            ElbowDelta=FMath::Lerp(4.f,CarryElbow,R);
            ClavYaw=FMath::Lerp(-4.f,CarryClavYaw,R);
            ClavPitch=FMath::Lerp(-5.f,CarryClavPitch,R);
        }
    }

    // Apply pure 1-DOF elbow hinge delta around anatomical flexion axis.
    if(!FMath::IsNearlyZero(ElbowDelta)&&!TorchElbowHinge[1].IsNearlyZero())
    {
        const FQuat Flex(TorchElbowHinge[1],FMath::DegreesToRadians(ElbowDelta));
        Authored.Pose[Elbow].SetRotation((Flex*Authored.Pose[Elbow].GetRotation()).GetNormalized());
    }

    // Anchor clavicle & upperarm cleanly in the live torso heading frame.
    // Unarmed (Lone Shield) idle stands ~18 deg more open than armed combat stances;
    // add smooth forward squaring during Guard/GuardHit/ShieldBash so Lone Shield also
    // squares perpendicular to the sightline without altering armed stances.
    const FQuat SourceUpperCS=(MirroredChest*Authored.Pose[Clavicle].GetRotation()*Authored.Pose[Upper].GetRotation()).GetNormalized();
    const FQuat ChestDelta=(Pose.GetComponentSpaceTransform(Chest).GetRotation()*MirroredChest.Inverse()).GetNormalized();
    const FVector Forward=ChestDelta.RotateVector(FVector::RightVector);
    const float ChestYawDeg=FMath::RadiansToDegrees(FMath::Atan2(-Forward.X,Forward.Y));
    const FQuat Heading(FVector::UpVector,FMath::DegreesToRadians(ChestYawDeg));

    float SightAlignWeight=0.f;
    if(Mode==3||Mode==9)SightAlignWeight=Ease(P);
    else if(Mode==4)SightAlignWeight=1.f;
    else if(Mode==6)
    {
        if(P>=.11f&&P<.22f)SightAlignWeight=Ease((P-.11f)/.11f);
        else if(P>=.22f&&P<.54f)SightAlignWeight=1.f;
        else if(P>=.54f)SightAlignWeight=1.f-Ease((P-.54f)/.46f);
    }
    else if(Mode==8)
    {
        if(P<.161f)SightAlignWeight=Ease(P/.161f);
        else if(P<.833f)SightAlignWeight=1.f;
        else SightAlignWeight=1.f-Ease((P-.833f)/.167f);
    }
    const float ExtraSightYaw=(State.Family==TEXT("Unarmed")?12.f:0.f)*SightAlignWeight;
    const FQuat ArmHeading(FVector::UpVector,FMath::DegreesToRadians(ChestYawDeg+ExtraSightYaw));
    ClavYaw+=ExtraSightYaw*.35f;

    if(!FMath::IsNearlyZero(ClavYaw)||!FMath::IsNearlyZero(ClavPitch))
    {
        const FQuat ClavStage=Heading
            *FQuat(FVector::UpVector,FMath::DegreesToRadians(ClavYaw))
            *FQuat(FVector::ForwardVector,FMath::DegreesToRadians(ClavPitch))
            *Heading.Inverse();
        const FQuat LiveChestRot=Pose.GetComponentSpaceTransform(Chest).GetRotation();
        const FQuat ClavWorld=(ClavStage*LiveChestRot*Authored.Pose[Clavicle].GetRotation()).GetNormalized();
        Authored.Pose[Clavicle].SetRotation((LiveChestRot.Inverse()*ClavWorld).GetNormalized());
    }

    const FQuat Stage=FQuat(FVector::UpVector,FMath::DegreesToRadians(ShoulderYaw))
        *FQuat(FVector::RightVector,FMath::DegreesToRadians(ShoulderRoll))
        *FQuat(FVector::ForwardVector,FMath::DegreesToRadians(ShoulderPitch));
    const FQuat Support=(ArmHeading*Stage*SourceUpperCS).GetNormalized();
    const FQuat Parent=(Pose.GetComponentSpaceTransform(Chest).GetRotation()*Authored.Pose[Clavicle].GetRotation()).GetNormalized();
    Authored.Pose[Upper].SetRotation((Parent.Inverse()*Support).GetNormalized());

    // Smooth entry/mode crossfade so equip, guard, hit, break, yield and un-stow never pop.
    const bool ModeChanged=!bHadShieldArm||LastShieldPoseMode!=Mode;
    if(ModeChanged)
    {
        ShieldArmEntryPose.SetNum(Count);
        for(int32 I=0;I<Count;++I)if(BookMotionBones.IsValidIndex(I)&&BookMotionBones[I])
            ShieldArmEntryPose[I]=bHadShieldArm&&LastShieldArmPose.Num()==Count
                ?LastShieldArmPose[I]:Out.Pose[FCompactPoseBoneIndex(I)];
        ShieldArmBlendAge=0.f;
        // Fast response on impact/guard/bash/slam/charge/braced-ADS; silky return on carry/yield.
        ShieldArmBlendSeconds=(Mode==6||Mode==7||Mode==8||Mode==10||Mode==11)?.022f:(Mode==4||Mode==5)?.045f:(Mode==3||LastShieldPoseMode==3||Mode==9||LastShieldPoseMode==9)?.085f:(Mode==2||LastShieldPoseMode==2)?.10f:.14f;
    }
    ShieldArmBlendAge+=Delta;
    const float Alpha=Ease(ShieldArmBlendAge/FMath::Max(.01f,ShieldArmBlendSeconds));

    for(int32 I=0;I<Count;++I)if(BookMotionBones.IsValidIndex(I)&&BookMotionBones[I])
    {
        const FCompactPoseBoneIndex Bone(I);
        FTransform Mixed;
        Mixed.Blend(ShieldArmEntryPose[I],Authored.Pose[Bone],Alpha);
        Out.Pose[Bone]=Mixed;
    }
    bHadShieldArm=true;
    LastShieldPoseMode=Mode;

    Pose.InitPose(Out.Pose);

    // 3P main-hand right-arm opening during Guard (Mode==3/4), ShieldBash (Mode==6), ShieldSlam (Mode==7), and ShieldCharge (Mode==8):
    // smoothly abduct & lower right shoulder outward (-X / right flank) in torso heading frame so 3P
    // kukri/hatchet/staff/torch/pistol/fist stay completely clear of the braced/sweeping 52.5 cm buckler.
    // Pistol-Shield Braced ADS (Mode==9) and Pistol GuardHit (Mode==4 with Pistol) keep the right hand aiming straight
    // forward so FFPSBodyGunAimNode aims cleanly without fighting a pre-applied UpperR rotation; Mode==9 then aligns
    // the left buckler rim directly underneath the post-GunAim barrel via analytical 2-Bone IK.
    const bool bPistolGuardHit=(Mode==4)&&(State.Family==TEXT("Pistol"));
    if((Mode==3||(Mode==4&&!bPistolGuardHit)||Mode==6||Mode==7||Mode==8)&&Hands[0].IsValidToEvaluate(Bones)&&(ActionWristMask&1)==0)
    {
        float RightYield=0.f;
        if(Mode==3)RightYield=Ease(P);
        else if(Mode==4)RightYield=1.f;
        else
        {
            const float YieldIn=Mode==8?.14f:(Mode==7?.10f:.11f);
            const float YieldHoldEnd=Mode==8?.833f:(Mode==7?.600f:.54f);
            if(P<YieldIn)RightYield=Ease(P/YieldIn);
            else if(P<YieldHoldEnd)RightYield=1.f;
            else RightYield=1.f-Ease((P-YieldHoldEnd)/(1.f-YieldHoldEnd));
        }
        if(RightYield>ZERO_ANIMWEIGHT_THRESH)
        {
            const auto WristR=Hands[0].GetCompactPoseIndex(Bones);
            const auto ElbowR=Bones.GetParentBoneIndex(WristR);
            const auto UpperR=Bones.GetParentBoneIndex(ElbowR);
            const auto ClavR=Bones.GetParentBoneIndex(UpperR);
            if(UpperR.IsValid()&&ClavR.IsValid())
            {
                // Body mesh axes: +Y forward, -X right, +Z up. +Yaw turns +Y outward toward right (-X); -Pitch lowers gently.
                const float YawAmt=(Mode==7||Mode==8)?20.f:(Mode==6?16.f:13.f);
                const float PitchAmt=(Mode==7||Mode==8)?-8.f:(Mode==6?-5.f:-5.f);
                const FQuat OpenStage=Heading
                    *FQuat(FVector::UpVector,FMath::DegreesToRadians(YawAmt*RightYield))
                    *FQuat(FVector::ForwardVector,FMath::DegreesToRadians(PitchAmt*RightYield))
                    *Heading.Inverse();
                const FQuat ParentR=Pose.GetComponentSpaceTransform(ClavR).GetRotation();
                const FQuat UpperCS=Pose.GetComponentSpaceTransform(UpperR).GetRotation();
                Out.Pose[UpperR].SetRotation((ParentR.Inverse()*(OpenStage*UpperCS).GetNormalized()).GetNormalized());
                Pose.InitPose(Out.Pose);
            }
        }
    }

    // Pistol + offhand shield reload sling-back & weighty sweeping return (replicated via OffhandReloadPhase/Progress).
    const bool bShieldReloadLower=State.OffhandReloadPhase==uint8(EOffhandReloadPhase::Lower);
    const bool bShieldReloadRaise=State.OffhandReloadPhase==uint8(EOffhandReloadPhase::Raise);
    if(Mode==0&&(bShieldReloadLower||bShieldReloadRaise||BookReloadLowerWeight>ZERO_ANIMWEIGHT_THRESH)&&
        Spine.IsValidToEvaluate(Bones)&&Hands[1].IsValidToEvaluate(Bones))
    {
        const auto Quintic=[](float U){U=FMath::Clamp(U,0.f,1.f);return U*U*U*(10.f+U*(-15.f+6.f*U));};
        float PitchDeg=0.f,YawDeg=0.f,RollDeg=0.f;
        if(bShieldReloadLower)
        {
            const float LP=FMath::Clamp(State.OffhandReloadProgress/FOffhandReloadHandoff::BodyLowerTransferStart,0.f,1.f);
            if(LP<=.14f)
            {
                const float U=Ease(LP/.14f);
                PitchDeg=6.5f*U;
                YawDeg=7.0f*U;
                RollDeg=-5.0f*U;
            }
            else
            {
                const float S=(LP-.14f)/.86f;
                const float W=Ease(FMath::Pow(S,.78f));
                const float Arc=FMath::Sin(PI*S);
                PitchDeg=FMath::Lerp(6.5f,-56.f,W)+5.f*Arc;
                YawDeg=FMath::Lerp(7.0f,-44.f,W)-10.f*Arc;
                RollDeg=FMath::Lerp(-5.0f,22.f,W)+6.f*Arc;
            }
        }
        else if(bShieldReloadRaise&&FPSBodyPistolMotion::ReturningToOffhand(State))
        {
            const float L=FMath::Clamp(
                (State.OffhandReloadProgress-FOffhandReloadHandoff::BodyReturnTransferFraction)/
                (1.f-FOffhandReloadHandoff::BodyReturnTransferFraction),0.f,1.f);
            if(L<=.62f)
            {
                const float S=L/.62f;
                const float K=1.f-FMath::Pow(1.f-Ease(S),1.35f);
                const float Bow=FMath::Sin(PI*S);
                PitchDeg=FMath::Lerp(-56.f,6.5f,K)-4.f*Bow;
                YawDeg=FMath::Lerp(-44.f,4.5f,K)-12.f*Bow;
                RollDeg=FMath::Lerp(22.f,-3.5f,K)+6.f*Bow;
            }
            else
            {
                const float T=(L-.62f)/.38f;
                const float D=1.f-Quintic(T);
                const float Dip=FMath::Sin(PI*T)*(1.f-T);
                PitchDeg=6.5f*D-1.4f*Dip;
                YawDeg=4.5f*D;
                RollDeg=-3.5f*D;
            }
        }
        else
        {
            const float W=FMath::Clamp(BookReloadLowerWeight,0.f,1.f);
            PitchDeg=-56.f*W;
            YawDeg=-44.f*W;
            RollDeg=22.f*W;
        }
        if(FMath::Abs(PitchDeg)>1e-3f||FMath::Abs(YawDeg)>1e-3f||FMath::Abs(RollDeg)>1e-3f)
        {
            const FTransform ChestT=Pose.GetComponentSpaceTransform(Spine.GetCompactPoseIndex(Bones));
            const FQuat Anatomy=(ChestT.GetRotation()*BookChestBind.Inverse()).GetNormalized();
            const auto W=Hands[1].GetCompactPoseIndex(Bones),E=Bones.GetParentBoneIndex(W),S=Bones.GetParentBoneIndex(E);
            const auto C=Bones.GetParentBoneIndex(S);
            const FVector Pivot=Pose.GetComponentSpaceTransform(S).GetLocation();
            const FQuat SlingQ=(
                FQuat(Anatomy.RotateVector(FVector::UpVector),FMath::DegreesToRadians(YawDeg))*
                FQuat(Anatomy.RotateVector(FVector::ForwardVector),FMath::DegreesToRadians(PitchDeg))*
                FQuat(Anatomy.RotateVector(FVector::RightVector),FMath::DegreesToRadians(RollDeg))).GetNormalized();
            TArray<FBoneTransform,TInlineAllocator<24>> Changes;
            for(int32 I=0;I<BookMotionBones.Num();++I)if(BookMotionBones[I])
            {
                const FCompactPoseBoneIndex Bone(I);if(Bone==C)continue;
                auto Target=Pose.GetComponentSpaceTransform(Bone);
                Target.SetLocation(Pivot+SlingQ.RotateVector(Target.GetLocation()-Pivot));
                Target.SetRotation((SlingQ*Target.GetRotation()).GetNormalized());
                Changes.Emplace(Bone,Target);
            }
            Pose.LocalBlendCSBoneTransforms(Changes,1.f);
            Out.Pose=Pose.GetPose();
            FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Pose,Out.Pose);
        }
    }

    LastShieldArmPose.SetNum(Count);
    for(int32 I=0;I<Count;++I)if(BookMotionBones.IsValidIndex(I)&&BookMotionBones[I])
        LastShieldArmPose[I]=Out.Pose[FCompactPoseBoneIndex(I)];
    LastHands[1]=Pose.GetComponentSpaceTransform(Hands[1].GetCompactPoseIndex(Bones));
}
