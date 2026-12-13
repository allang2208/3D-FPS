#include "HorseRiderComponent.h"
#include "StableRidingHorse.h"
#include "../FPSGAMECharacter.h"
#include "Camera/CameraTypes.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"

float UHorseRiderComponent::EyeHeightOffset() const
{
    if(!Active())return 0.f;
    // The character root already follows the stirrup and saddle. Only the lean
    // and gait need an eye offset on top of the standard anatomical camera.
    return EyeBob*GaitViewScale*(1.f-FirstPersonADSAimWeight())-6.f*FMath::Sin(PI*MountAmount());
}

namespace RiderPose
{
    struct FJoint { int32 Index; FQuat Orientation; };
    // Keep the wrist and boot inside the anatomical cone of their solved parent.
    static FQuat LimitRotation(const FQuat& Neutral,const FQuat& Goal,float LimitDegrees)
    {
        const double Angle=Neutral.AngularDistance(Goal);
        if(Angle<=FMath::DegreesToRadians(LimitDegrees))return Goal;
        return FQuat::Slerp(Neutral,Goal,FMath::DegreesToRadians(LimitDegrees)/Angle).GetNormalized();
    }
    // Solve in component space using a true 1-DOF elbow hinge axis (matching Leg() & motion SKILL §7-8)
    // so arms never accumulate wild axial shoulder/forearm twist during high flexion or buck-off flail.
    static void Solve(const FReferenceSkeleton& Ref,const TArray<FTransform>& Base,
        FName Upper,FName Lower,FName End,const FVector& Goal,const FVector& Pole,
        TArray<FJoint,TInlineAllocator<16>>& Joints)
    {
        const int32 A=Ref.FindBoneIndex(Upper),B=Ref.FindBoneIndex(Lower),C=Ref.FindBoneIndex(End);
        if(A==INDEX_NONE||B==INDEX_NONE||C==INDEX_NONE)return;
        const FVector Shoulder=Base[A].GetLocation(),Elbow=Base[B].GetLocation(),Wrist=Base[C].GetLocation();
        const FVector Seg1=Elbow-Shoulder,Seg2=Wrist-Elbow;
        const FVector Axis=(Goal-Shoulder).GetSafeNormal();
        const FVector Bend=FVector::VectorPlaneProject(Pole,Axis).GetSafeNormal();
        if(Axis.IsNearlyZero()||Bend.IsNearlyZero())return;
        const double L1=Seg1.Size(),L2=Seg2.Size();
        if(L1<1.||L2<1.)return;
        // Ease smoothly into extension before full lock to avoid straight-arm snapping.
        const double Reach=L1+L2,SoftZone=Reach*.18,Limit=Reach*.985;
        const double Start=Limit-SoftZone;
        const double Requested=FMath::Max((Goal-Shoulder).Size(),FMath::Abs(L1-L2)+1.5);
        const double D=Requested<=Start?Requested:Limit-SoftZone*FMath::Exp(-(Requested-Start)/SoftZone);
        const double Along=(D*D+L1*L1-L2*L2)/(2.*D);
        const FVector ToElbow=Axis*Along+Bend*FMath::Sqrt(FMath::Max(0.,L1*L1-Along*Along));
        const FVector ToWrist=Axis*D-ToElbow;
        // Derive consistent bind hinge axis perpendicular to the natural A-pose elbow bend plane.
        FVector RestHinge=FVector::CrossProduct(Seg1.GetSafeNormal(),Seg2.GetSafeNormal());
        if(RestHinge.SizeSquared()<1e-5)
            RestHinge=FVector::CrossProduct(Seg1.GetSafeNormal(),FVector::UpVector);
        RestHinge.Normalize();
        FVector Hinge=FVector::CrossProduct(Axis,Bend).GetSafeNormal();
        if(FVector::DotProduct(Hinge,RestHinge)<0.)Hinge*=-1.;
        const FQuat UpperBind=FRotationMatrix::MakeFromXY(Seg1,RestHinge).ToQuat();
        const FQuat LowerBind=FRotationMatrix::MakeFromXY(Seg2,RestHinge).ToQuat();
        const FQuat UpperQ=(FRotationMatrix::MakeFromXY(ToElbow,Hinge).ToQuat()*UpperBind.Inverse()*Base[A].GetRotation()).GetNormalized();
        const FQuat LowerQ=(FRotationMatrix::MakeFromXY(ToWrist,Hinge).ToQuat()*LowerBind.Inverse()*Base[B].GetRotation()).GetNormalized();
        const FQuat HandQ=(LowerQ*Base[B].GetRotation().Inverse()*Base[C].GetRotation()).GetNormalized();
        Joints.Add({A,UpperQ});
        Joints.Add({B,LowerQ});
        Joints.Add({C,HandQ});
    }
    // Keep the knee's hinge axis on the same side for both segments. Using two
    // independent shortest-arc swings loses the axial rotation at high hip flexion.
    static void Leg(const TArray<FTransform>& Base,int32 Hip,int32 Knee,int32 Foot,
        const FVector& Goal,const FVector& Pole,const FVector& RefFront,const FQuat& Boot,const FVector& Toe,float Release,
        TArray<FJoint,TInlineAllocator<16>>& Joints)
    {
        const FVector A=Base[Hip].GetLocation();
        const FVector Thigh=Base[Knee].GetLocation()-A;
        const FVector Shin=Base[Foot].GetLocation()-Base[Knee].GetLocation();
        const FVector BallGoal=Goal+Boot.RotateVector(Toe);
        const double L1=Thigh.Size(),L2=Shin.Size(),Limit=L1+L2-.65;
        if(L1<1. || L2<1.)return;
        const FVector RestHinge=FVector::CrossProduct((Thigh+Shin).GetSafeNormal(),RefFront).GetSafeNormal();
        const FQuat ThighBind=FRotationMatrix::MakeFromXY(Thigh,RestHinge).ToQuat();
        const FQuat ShinBind=FRotationMatrix::MakeFromXY(Shin,RestHinge).ToQuat();
        FQuat FootFrame=Boot,UpperFrame=Base[Hip].GetRotation(),LowerFrame=Base[Knee].GetRotation();
        // Solve around the ball of the foot so changing ankle pitch does not drag the stirrup.
        for(int Pass=0;Pass<3;++Pass)
        {
            const FVector Aim=BallGoal-FootFrame.RotateVector(Toe)-A;
            const FVector Line=Aim.GetSafeNormal();
            const FVector Bend=FVector::VectorPlaneProject(Pole,Line).GetSafeNormal();
            if(Line.IsNearlyZero()||Bend.IsNearlyZero())return;
            const double Reach=FMath::Max(Aim.Size(),FMath::Abs(L1-L2)+1.);
            const double D=Reach>Limit-4.?Limit-4.*FMath::Exp(-(Reach-Limit+4.)/4.):Reach;
            const double Along=(D*D+L1*L1-L2*L2)/(2.*D);
            const FVector ToKnee=Line*Along+Bend*FMath::Sqrt(FMath::Max(0.,L1*L1-Along*Along));
            const FVector Hinge=FVector::CrossProduct(Line,Bend).GetSafeNormal();
            UpperFrame=(FRotationMatrix::MakeFromXY(ToKnee,Hinge).ToQuat()*ThighBind.Inverse()*Base[Hip].GetRotation()).GetNormalized();
            LowerFrame=(FRotationMatrix::MakeFromXY(Line*D-ToKnee,Hinge).ToQuat()*ShinBind.Inverse()*Base[Knee].GetRotation()).GetNormalized();
            if(Release<=KINDA_SMALL_NUMBER||Pass==2)break;
            const FQuat Carried=LowerFrame*Base[Knee].GetRotation().Inverse()*Base[Foot].GetRotation();
            FootFrame=FQuat::Slerp(Boot,LimitRotation(Carried,Boot,32.f),Release).GetNormalized();
        }
        Joints.Add({Hip,UpperFrame});
        Joints.Add({Knee,LowerFrame});
        Joints.Add({Foot,FootFrame});
    }

}
void UHorseRiderComponent::ApplyPose(USkeletalMeshComponent& Mesh,TArray<FTransform>& Bones)
{
    if(State.Phase==ERiderPhase::Seated)BuildContactPose(Mesh,Bones);
}

void UHorseRiderComponent::BuildContactPose(USkeletalMeshComponent& Mesh,TArray<FTransform>& Bones)
{
    auto* Asset=Mesh.GetSkeletalMeshAsset();
    if(!Active()||!IsValid(State.Horse)||!Player.IsValid()||!Asset)return;
    const auto& Ref=Asset->GetRefSkeleton();
    const auto& Local=Ref.GetRefBonePose();
    if(Bones.Num()!=Local.Num()||Bones.IsEmpty())return;
    const int32 Hip=Ref.FindBoneIndex(TEXT("pelvis"));
    if(Hip==INDEX_NONE)return;
    if(PoseAsset.Get()!=Asset)
    {
        PoseAsset=Asset;
        ReferenceCS=Local;
        for(int32 I=1;I<Local.Num();++I)
            ReferenceCS[I]=Local[I]*ReferenceCS[Ref.GetParentIndex(I)];
        SaddleLegBones.Init(false,Local.Num());
        const int32 LeftLeg=Ref.FindBoneIndex(TEXT("thigh_l")),RightLeg=Ref.FindBoneIndex(TEXT("thigh_r"));
        for(int32 I=0;I<Local.Num();++I)
        {
            const int32 Parent=Ref.GetParentIndex(I);
            SaddleLegBones[I]=I==LeftLeg||I==RightLeg||(Parent!=INDEX_NONE&&SaddleLegBones[Parent]);
        }
        GripLocalTurns.Reset();
        for(const bool bLeft:{true,false})
        {
            const TCHAR* Side=bLeft?TEXT("l"):TEXT("r");
            const auto Bone=[&](const TCHAR* Digit,int32 Segment)
            {return Ref.FindBoneIndex(*FString::Printf(TEXT("%s_%02d_%s"),Digit,Segment,Side));};
            const int32 Index=Bone(TEXT("index"),1),Pinky=Bone(TEXT("pinky"),1),Middle=Bone(TEXT("middle"),1);
            const int32 Tip=Bone(TEXT("middle"),3);
            if(Index==INDEX_NONE||Pinky==INDEX_NONE||Middle==INDEX_NONE||Tip==INDEX_NONE)continue;
            FVector KnuckleAxis=(ReferenceCS[Index].GetLocation()-ReferenceCS[Pinky].GetLocation()).GetSafeNormal();
            const FVector Fingers=ReferenceCS[Tip].GetLocation()-ReferenceCS[Middle].GetLocation();
            if(FVector::CrossProduct(KnuckleAxis,Fingers).Z>0.)KnuckleAxis*=-1.;
            for(const TCHAR* Digit:{TEXT("index"),TEXT("middle"),TEXT("ring"),TEXT("pinky")})
                for(int32 Segment=1;Segment<=3;++Segment)
                {
                    const int32 I=Bone(Digit,Segment);
                    if(I==INDEX_NONE)continue;
                    const float Degrees=Segment==2?46.f:(Segment==1?33.f:24.f);
                    GripLocalTurns.Add(I,FQuat(ReferenceCS[I].GetRotation().UnrotateVector(KnuckleAxis),
                        FMath::DegreesToRadians(Degrees)));
                }
        }
    }
    const float P=MountAmount();
    const float Weight=FMath::SmoothStep(.02f,.23f,P);
    if(Weight<=0.f)return;
    const bool Seated=State.Phase==ERiderPhase::Seated;
    const auto& Horse=*State.Horse;
    const float RearP=(Seated && Horse.IsRetreating())?FMath::Clamp(Horse.GetRearProgress()/.40f,0.f,1.f):0.f;
    const FTransform& BodyFrame=Mesh.GetComponentTransform();
    FTransform Frame=BodyFrame;
    const FQuat Ground=Seated?Horse.GroundTilt():FQuat::Identity;
    if(Seated)
    {
        // Solve legs in the saddle's heading while the body graph faces the weapon aim.
        const FQuat Turn=Ground*Horse.GetActorQuat()*Player->GetActorQuat().Inverse();
        Frame.SetRotation((Turn*BodyFrame.GetRotation()).GetNormalized());
        Frame.SetLocation(Player->GetActorLocation()+Turn.RotateVector(BodyFrame.GetLocation()-Player->GetActorLocation()));
    }
    const FVector F=Ground.RotateVector(Horse.GetActorForwardVector()),R=Ground.RotateVector(Horse.GetActorRightVector()),Z=Ground.GetUpVector();
    const FVector Seat=Horse.Saddle();
    const FVector NearSide=State.bFromRight?R:-R;
    const auto S=[P](float A,float B){return FMath::SmoothStep(A,B,P);};
    const FVector Approach=FMath::Lerp(State.Start.GetLocation(),State.Ground,S(0,.22f));
    const FQuat GroundYaw=RiderFacing(FMath::Min(P,.23f)).Quaternion();
    const FTransform GroundFrame=Mesh.GetRelativeTransform()*FTransform(GroundYaw,Approach);
    const FVector StandingHip=GroundFrame.TransformPosition(Bones[Hip].GetLocation())-Approach;
    const FVector HipGoal=Frame.InverseTransformPosition(RiderRoot(P)+Z*(State.Phase==ERiderPhase::Seated?SeatCompression:0.f)+StandingHip*(1.f-S(.30f,.62f)));
    const FVector Offset=HipGoal-ReferenceCS[Hip].GetLocation();
    const auto Goal=[&](const FVector& World){return Frame.InverseTransformPosition(World)-Offset;};
    const auto Axis=[&](const FVector& World){return Frame.InverseTransformVectorNoScale(World);};
    const FVector NearGrip=Seat+F*22.f+NearSide*19.f+Z*9.f;
    // The pushing hand moves from the cantle to the pommel after the rider rises.
    const FVector FarGrip=FMath::Lerp(Seat-F*16.f+NearSide*16.f+Z*8.f,
        Seat+F*15.f-NearSide*7.f+Z*10.f,S(.48f,.79f));
    TArray<RiderPose::FJoint,TInlineAllocator<16>> Joints;
    const FVector RiderForward=Seated?F:Player->GetActorForwardVector(),RiderRight=Seated?R:Player->GetActorRightVector();
    const FVector RefFront=Axis(RiderForward);
    const float Flight=S(.32f,.65f)*(1.f-S(.77f,.98f));
    for(const bool Left:{true,false})
    {
        const int32 A=Ref.FindBoneIndex(Left?TEXT("thigh_l"):TEXT("thigh_r"));
        const int32 B=Ref.FindBoneIndex(Left?TEXT("calf_l"):TEXT("calf_r"));
        const int32 C=Ref.FindBoneIndex(Left?TEXT("foot_l"):TEXT("foot_r"));
        const int32 Ball=Ref.FindBoneIndex(Left?TEXT("ball_l"):TEXT("ball_r"));
        if(A==INDEX_NONE||B==INDEX_NONE||C==INDEX_NONE||Ball==INDEX_NONE)continue;
        const bool Support=Left!=State.bFromRight;
        const FVector Out=Left?-R:R;
        const float ToeOut=Left?-18.f:19.f;
        // R57: Heels-down (-7.0 deg) cavalry boot pitch seated on top of SK_Tack_Saddle_Mounted's stirrup tread bar.
        const float BootPitchDeg=Seated?-7.0f:(Support?0.f:22.f*Flight);
        const FQuat BootTurn=FQuat(Axis(Z),FMath::DegreesToRadians(ToeOut*S(.2f,.8f)))*
            FQuat(Axis(RiderRight),FMath::DegreesToRadians(BootPitchDeg));
        const FVector Toe=ReferenceCS[Ball].GetLocation()-ReferenceCS[C].GetLocation();
        const FVector Tread=Horse.Stirrup(Left);
        const FVector SeatedFoot=Tread+Z*2.8f-Frame.TransformVector(BootTurn.RotateVector(Toe));
        const FVector Planted=GroundFrame.TransformPosition(Bones[C].GetLocation());
        FVector Foot;
        if(Support)
        {
            const float Engage=State.Phase==ERiderPhase::Dismounting?S(.19f,.46f):S(.095f,.39f);
            Foot=FMath::Lerp(Planted,SeatedFoot,Engage);
            // Free the boot to the outside of the iron before sliding down.
            if(State.Phase==ERiderPhase::Dismounting)Foot+=Out*13.f*S(.12f,.35f)*(1.f-S(.50f,.76f));
        }
        else
        {
            const FVector Near=Seat-F*38.f+NearSide*46.f+Z*3.f;
            const FVector Far=Seat-F*37.f-NearSide*39.f+Z*9.f;
            Foot=FMath::Lerp(Planted,Near,S(.30f,.61f));
            Foot=FMath::Lerp(Foot,Far,S(.57f,.86f));
            Foot+=Z*18.f*FMath::Sin(PI*S(.57f,.86f));
            Foot=FMath::Lerp(Foot,SeatedFoot,S(.78f,.99f));
        }
        const float StepUp=Support?S(.05f,.22f)*(1.f-S(.40f,.63f)):0.f;
        // Lead the swing with the knee; seated knees abduct cleanly around SK_Tack_Saddle_Mounted's tailored leather flaps.
        const FVector StandingPole=RiderForward+RiderRight*(Left?-.20f:.20f);
        const FVector RidingPole=F*(Seated?.30f:1.f)+Out*(Seated?1.00f:(Support?.45f:.52f))+Z*(Seated?.12f:0.f);
        const FVector Pole=FMath::Lerp(StandingPole,RidingPole,S(.10f,.72f))
            +Out*(Support?0.f:.75f*Flight)+(F*.30f+Z*.45f)*StepUp;
        RiderPose::Leg(ReferenceCS,A,B,C,Goal(Foot),Axis(Pole),RefFront,
            BootTurn*ReferenceCS[C].GetRotation(),ReferenceCS[C].GetRotation().UnrotateVector(Toe),
            Seated?(.78f*FMath::SmoothStep(.55f,1.f,RearP)):(Support?.82f*S(.06f,.20f)*(1.f-S(.48f,.72f)):Flight),Joints);
    }
    if(Seated)
    {
        const FTransform SaddleToBody=Frame.GetRelativeTransform(BodyFrame);
        FVector HipInBody=SaddleToBody.TransformPosition(HipGoal);
        const FVector BodyHorseFwd=BodyFrame.InverseTransformVectorNoScale(F).GetSafeNormal();
        const FVector BodyHorseRight=BodyFrame.InverseTransformVectorNoScale(R).GetSafeNormal();
        float JumpLandShock=0.f;
        const float JumpTwoPoint=RearP<=.001f ? Horse.GetJumpPoseAlpha(&JumpLandShock) : 0.f;
        if(RearP>.001f)
            HipInBody+=BodyHorseFwd*(-9.f*FMath::SmoothStep(.12f,1.f,RearP))
                +BodyHorseRight*((State.bFromRight?6.5f:-6.5f)*FMath::SmoothStep(.35f,1.f,RearP));
        else if(JumpTwoPoint>.001f || JumpLandShock>.001f)
            HipInBody+=BodyHorseFwd*(5.5f*JumpTwoPoint-3.0f*JumpLandShock);
        const FVector OffsetToSeat=HipInBody-Bones[Hip].GetLocation();
        const float PelvisBackDeg=RearP>.001f?15.f*FMath::SmoothStep(.12f,1.f,RearP):(-10.f*JumpTwoPoint+5.f*JumpLandShock);
        const float PelvisSlipRollDeg=RearP>.001f?(State.bFromRight?7.f:-7.f)*FMath::SmoothStep(.32f,1.f,RearP):0.f;
        const FQuat PelvisTilt=(RearP>.001f || JumpTwoPoint>.001f || JumpLandShock>.001f)
            ? FQuat(BodyHorseRight,FMath::DegreesToRadians(-PelvisBackDeg))*FQuat(BodyHorseFwd,FMath::DegreesToRadians(-PelvisSlipRollDeg))
            : FQuat::Identity;

        // Subtle live riding upper-body banking, Two-Point equestrian jump fold & Rear balance-loss lean-back around spine_01.
        const int32 Spine1=Ref.FindBoneIndex(TEXT("spine_01"));
        FQuat UpperTilt=FQuat::Identity;
        if(RearP>.001f)
        {
            const float BrakeJolt=FMath::SmoothStep(0.f,.18f,RearP)*(1.f-FMath::SmoothStep(.18f,.38f,RearP));
            const float TorsoPitchDeg=5.5f*BrakeJolt-27.f*FMath::SmoothStep(.12f,1.f,RearP);
            const float TorsoRollDeg=(State.bFromRight?12.5f:-12.5f)*FMath::SmoothStep(.30f,1.f,RearP);
            UpperTilt=FQuat(BodyHorseRight,FMath::DegreesToRadians(TorsoPitchDeg))
                *FQuat(BodyHorseFwd,FMath::DegreesToRadians(-TorsoRollDeg));
        }
        else
        {
            const float Speed2D=float(Horse.GetVelocity().Size2D());
            const float TurnRate=Horse.GetTurnRateDegrees();
            const float JumpTorsoPitch=21.f*JumpTwoPoint-7.5f*JumpLandShock;
            if(Speed2D>5.f || FMath::Abs(TurnRate)>1.f || FMath::Abs(JumpTorsoPitch)>.05f)
            {
                const float BankDeg=FMath::Clamp(TurnRate*FMath::Clamp(Speed2D/1160.f,0.f,1.f)*.042f,-3.8f,3.8f);
                const float SurgePitchDeg=(Horse.InJump()?0.f:FMath::Clamp(Horse.GetForwardAccel()/950.f,-1.f,1.f)*2.0f)+JumpTorsoPitch;
                UpperTilt=FQuat(BodyHorseFwd,FMath::DegreesToRadians(-BankDeg))
                    *FQuat(BodyHorseRight,FMath::DegreesToRadians(SurgePitchDeg));
            }
        }
        const bool bApplyUpperTilt=!UpperTilt.IsIdentity(1e-5f) && Spine1!=INDEX_NONE;
        const FVector SpinePivot=bApplyUpperTilt?(Bones[Spine1].GetLocation()+OffsetToSeat):FVector::ZeroVector;

        // R56: Distribute horizontal aim-vs-horse yaw smoothly across spine_01..spine_04 so looking/aiming
        // sideways or behind on horseback never wrings 90-150 deg into the single pelvis->spine_01 joint,
        // while spine_05, clavicles, arms, hands and ik_hand_gun keep 100% exact aim/weapon alignment.
        const int32 SpineBones[4]={
            Ref.FindBoneIndex(TEXT("spine_01")),
            Ref.FindBoneIndex(TEXT("spine_02")),
            Ref.FindBoneIndex(TEXT("spine_03")),
            Ref.FindBoneIndex(TEXT("spine_04")),
        };
        static constexpr float SpineHorseTwistShare[4]={0.76f,0.52f,0.28f,0.10f};
        const float HorseRelYawDeg=FMath::Clamp(
            FMath::FindDeltaAngleDegrees(Player->GetActorRotation().Yaw,Horse.GetActorRotation().Yaw),-155.f,155.f);
        const FVector BodyUp=BodyFrame.InverseTransformVectorNoScale(FVector::UpVector).GetSafeNormal();
        const bool bDistributeSpineTwist=FMath::Abs(HorseRelYawDeg)>1.0f && !BodyUp.IsNearlyZero();

        // Keep the complete evaluated weapon pose (including root-space weapon/hand IK,
        // spine correctives and melee windup). All of it receives the same seat translation.
        for(int32 I=1;I<Bones.Num();++I)
        {
            if(I==Hip)
            {
                Bones[I]=ReferenceCS[I]*SaddleToBody;
                Bones[I].SetRotation((PelvisTilt*Bones[I].GetRotation()).GetNormalized());
                Bones[I].SetLocation(HipInBody);
            }
            else if(SaddleLegBones[I])
            {
                Bones[I]=Local[I]*Bones[Ref.GetParentIndex(I)];
                for(const auto& Joint:Joints)
                    if(Joint.Index==I)
                    {
                        Bones[I].SetRotation((SaddleToBody.GetRotation()*Joint.Orientation).GetNormalized());
                        break;
                    }
            }
            else
            {
                Bones[I].AddToTranslation(OffsetToSeat);
                if(bDistributeSpineTwist)
                {
                    for(int32 SIdx=0;SIdx<4;++SIdx)
                    {
                        if(I==SpineBones[SIdx])
                        {
                            const FQuat TwistQ(BodyUp,FMath::DegreesToRadians(HorseRelYawDeg*SpineHorseTwistShare[SIdx]));
                            Bones[I].SetLocation(HipInBody+TwistQ.RotateVector(Bones[I].GetLocation()-HipInBody));
                            Bones[I].SetRotation((TwistQ*Bones[I].GetRotation()).GetNormalized());
                            break;
                        }
                    }
                }
                if(bApplyUpperTilt)
                {
                    Bones[I].SetLocation(SpinePivot+UpperTilt.RotateVector(Bones[I].GetLocation()-SpinePivot));
                    Bones[I].SetRotation((UpperTilt*Bones[I].GetRotation()).GetNormalized());
                }
            }
        }
        // During Rear buck-off, blend arms toward frantic rein-pull / balance reach so hands don't stay frozen on ADS.
        if(RearP>.06f)
        {
            const float ArmPull=FMath::SmoothStep(.06f,.52f,RearP);
            const float SlipFlail=FMath::SmoothStep(.55f,1.f,RearP);
            const FVector LeftGoalW=Seat+F*(18.f-24.f*RearP)-R*(14.f+18.f*SlipFlail)+Z*(24.f+16.f*RearP);
            const FVector RightGoalW=Seat+F*(18.f-24.f*RearP)+R*(14.f+18.f*SlipFlail)+Z*(24.f+16.f*RearP);
            TArray<RiderPose::FJoint,TInlineAllocator<16>> ArmJoints;
            RiderPose::Solve(Ref,Bones,TEXT("upperarm_l"),TEXT("lowerarm_l"),TEXT("hand_l"),
                BodyFrame.InverseTransformPosition(LeftGoalW),BodyFrame.InverseTransformVectorNoScale(-F-R),ArmJoints);
            RiderPose::Solve(Ref,Bones,TEXT("upperarm_r"),TEXT("lowerarm_r"),TEXT("hand_r"),
                BodyFrame.InverseTransformPosition(RightGoalW),BodyFrame.InverseTransformVectorNoScale(-F+R),ArmJoints);
            TArray<FTransform> PullCS=Bones;
            for(int32 I=1;I<PullCS.Num();++I)
            {
                if(SaddleLegBones[I] || I==Hip)continue;
                bool bSolved=false;
                for(const auto& AJ:ArmJoints)
                    if(AJ.Index==I)
                    {
                        PullCS[I]=Local[I]*PullCS[Ref.GetParentIndex(I)];
                        PullCS[I].SetRotation(AJ.Orientation.GetNormalized());
                        bSolved=true;
                        break;
                    }
                if(!bSolved && Ref.BoneIsChildOf(I,Ref.FindBoneIndex(TEXT("clavicle_l"))))
                    PullCS[I]=Local[I]*PullCS[Ref.GetParentIndex(I)];
                else if(!bSolved && Ref.BoneIsChildOf(I,Ref.FindBoneIndex(TEXT("clavicle_r"))))
                    PullCS[I]=Local[I]*PullCS[Ref.GetParentIndex(I)];
            }
            for(int32 I=Bones.Num()-1;I>=1;--I)
            {
                if(SaddleLegBones[I] || I==Hip)continue;
                const int32 Parent=Ref.GetParentIndex(I);
                FTransform BaseLoc=Bones[I].GetRelativeTransform(Bones[Parent]);
                const FTransform PullLoc=PullCS[I].GetRelativeTransform(PullCS[Parent]);
                BaseLoc.BlendWith(PullLoc,ArmPull);
                Bones[I]=BaseLoc;
            }
            for(int32 I=1;I<Bones.Num();++I)
                if(!SaddleLegBones[I] && I!=Hip)
                    Bones[I]=Bones[I]*Bones[Ref.GetParentIndex(I)];
        }
        return;
    }
    const int32 Spine=Ref.FindBoneIndex(TEXT("spine_01"));
    // Lean over the saddle while loading the near iron; the head never drives camera roll.
    const float Lean=FMath::Sin(PI*S(.15f,.96f));
    const FQuat LeanQ=Spine!=INDEX_NONE?
        FQuat(Axis(R),FMath::DegreesToRadians(5.f+14.f*Lean))*
        FQuat(Axis(F),FMath::DegreesToRadians((State.bFromRight?9.f:-9.f)*Lean)):FQuat::Identity;
    const FVector Pivot=Spine!=INDEX_NONE?ReferenceCS[Spine].GetLocation():FVector::ZeroVector;
    if(Spine!=INDEX_NONE)Joints.Add({Spine,LeanQ*ReferenceCS[Spine].GetRotation()});
    const int32 FirstArm=Joints.Num();
    const auto ArmGoal=[&](const FVector& World){return Pivot+LeanQ.UnrotateVector(Goal(World)-Pivot);};
    RiderPose::Solve(Ref,ReferenceCS,TEXT("upperarm_l"),TEXT("lowerarm_l"),TEXT("hand_l"),ArmGoal(State.bFromRight?FarGrip:NearGrip),LeanQ.UnrotateVector(Axis(-F-R)),Joints);
    RiderPose::Solve(Ref,ReferenceCS,TEXT("upperarm_r"),TEXT("lowerarm_r"),TEXT("hand_r"),ArmGoal(State.bFromRight?NearGrip:FarGrip),LeanQ.UnrotateVector(Axis(-F+R)),Joints);
    for(int32 I=FirstArm;I<Joints.Num();++I)Joints[I].Orientation=LeanQ*Joints[I].Orientation;
    // Orient the knuckles toward the pommel during the transfer.
    for(const bool bLeft:{true,false})
    {
        const int32 Hand=Ref.FindBoneIndex(bLeft?TEXT("hand_l"):TEXT("hand_r"));
        const int32 Finger=Ref.FindBoneIndex(bLeft?TEXT("middle_01_l"):TEXT("middle_01_r"));
        if(Hand==INDEX_NONE||Finger==INDEX_NONE)continue;
        const FVector AcrossHand=(ReferenceCS[Finger].GetLocation()-ReferenceCS[Hand].GetLocation()).GetSafeNormal();
        const FVector Reach=(F*.68f+R*(bLeft?.28f:-.28f)-Z*.65f).GetSafeNormal();
        for(auto& Joint:Joints)if(Joint.Index==Hand)
            Joint.Orientation=RiderPose::LimitRotation(Joint.Orientation,
                FQuat::FindBetweenNormals(AcrossHand,Axis(Reach))*ReferenceCS[Hand].GetRotation(),33.f);
    }
    // Rebuild the target hierarchy once. Twist, garment and finger bones follow their real parents.
    TArray<FTransform> Target;
    Target.SetNumUninitialized(Bones.Num());
    // Fixed transfers own the saddle grip. The graph blends it into the current weapon pose.
    for(int32 I=0;I<Bones.Num();++I)
    {
        const int32 Parent=Ref.GetParentIndex(I);
        FTransform BoneLocal=Local[I];
        if(const FQuat* Grip=GripLocalTurns.Find(I))BoneLocal.ConcatenateRotation(*Grip);
        Target[I]=Parent==INDEX_NONE?BoneLocal:BoneLocal*Target[Parent];
        if(I==Hip)Target[I].SetLocation(HipGoal);
        for(const auto& Joint:Joints)
            if(I==Joint.Index){Target[I].SetRotation(Joint.Orientation.GetNormalized());break;}
    }
    // Blend the held weapon pose down the hierarchy, in parent space. Blending
    // component-space endpoints independently shortens the arms midway through a reach.
    for(int32 I=Bones.Num()-1;I>=0;--I)
    {
        const int32 Parent=Ref.GetParentIndex(I);
        FTransform Incoming=Parent==INDEX_NONE?Bones[I]:Bones[I].GetRelativeTransform(Bones[Parent]);
        const FTransform& TargetBone=Target[I];
        const FTransform Desired=Parent==INDEX_NONE?TargetBone:TargetBone.GetRelativeTransform(Target[Parent]);
        Incoming.BlendWith(Desired,Weight);
        Bones[I]=Incoming;
    }
    for(int32 I=1;I<Bones.Num();++I)
    {
        Bones[I]=Bones[I]*Bones[Ref.GetParentIndex(I)];
    }
}
