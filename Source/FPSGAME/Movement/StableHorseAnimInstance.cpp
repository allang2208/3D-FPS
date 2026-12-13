#include "StableHorseAnimInstance.h"
#include "StableRidingHorse.h"
#include "HorseRiderComponent.h"
#include "../FPSGAMECharacter.h"
#include "Animation/AnimSingleNodeInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "BonePose.h"
#include "TwoBoneIK.h"

namespace StableTurn
{
struct FProxy final : FAnimSingleNodeInstanceProxy
{
    explicit FProxy(UAnimInstance* Instance):FAnimSingleNodeInstanceProxy(Instance){}
    TWeakObjectPtr<UAnimationAsset> PreviousAsset, FromAsset;
    TArray<FTransform> LastPose, FromPose;
    float BlendAge=1.f, BlendDuration=.26f, Turn=0.f, WalkLength=0.f, ClipLength=0.f;
    float Speed2D=0.f, TurnRateDeg=0.f, FwdAccel=0.f;
    float AnimTime=0.f, PhaseSeed=0.f, TailSwingDeg=0.f, TailSwingVel=0.f;
    bool bLiveMotion=false, bTransferring=false, bIsCanter=false, bIsRunStart=false, bIsIdle=false, bIsRear=false, bIsJump=false;

    void PreUpdate(UAnimInstance* Instance,float Dt) override
    {
        FAnimSingleNodeInstanceProxy::PreUpdate(Instance,Dt);
        auto* Single=CastChecked<UStableHorseAnimInstance>(Instance);
        auto* Horse=Cast<AStableRidingHorse>(Instance->GetOwningActor());
        auto* Clip=Single->GetCurrentAsset();
        if(Clip!=PreviousAsset.Get())
        {
            FromAsset=PreviousAsset;
            FromPose=LastPose;
            BlendAge=0.f;
            const bool bSeamlessDepartHandoff=Horse && Horse->CanterAnimation && Horse->RunStartAnimation
                && Clip==Horse->CanterAnimation && FromAsset.Get()==Horse->RunStartAnimation;
            const bool bEnterRunStart=Horse && Horse->RunStartAnimation && Clip==Horse->RunStartAnimation;
            const bool bSlowDownToWalk=Horse && Horse->WalkAnimation && Clip==Horse->WalkAnimation
                && (FromAsset.Get()==Horse->CanterAnimation || FromAsset.Get()==Horse->RunStartAnimation);
            const bool bQuickAction=Horse && (Horse->IsPlayingRear() || Horse->InJump());
            BlendDuration=bSeamlessDepartHandoff?.10f:(bEnterRunStart?.16f:(bQuickAction?.18f:(bSlowDownToWalk?.30f:.26f)));
            PreviousAsset=Clip;
        }
        BlendAge+=Dt;
        const auto* Seq=Cast<UAnimSequence>(Clip);
        ClipLength=Seq?Seq->GetPlayLength():0.f;
        WalkLength=Horse && Horse->WalkAnimation && Clip==Horse->WalkAnimation ? Horse->WalkAnimation->GetPlayLength() : 0.f;
        Turn=WalkLength>0.f ? Horse->GetPivotWeight() : 0.f;

        if(Horse)
        {
            PhaseSeed=float(Horse->GetUniqueID()%97)*.17f;
            Speed2D=float(Horse->GetVelocity().Size2D());
            TurnRateDeg=Horse->GetTurnRateDegrees();
            FwdAccel=Horse->GetForwardAccel();
            bIsCanter=Horse->CanterAnimation && Clip==Horse->CanterAnimation;
            bIsRunStart=Horse->RunStartAnimation && Clip==Horse->RunStartAnimation;
            bIsIdle=(Horse->IdleAnimation && Clip==Horse->IdleAnimation) || (Horse->StallAnimation && Clip==Horse->StallAnimation);
            bIsRear=Horse->IsPlayingRear();
            bIsJump=Horse->InJump();
            bTransferring=false;
            if(const auto* RiderPawn=Horse->GetRider())
                if(const auto* Ride=RiderPawn->FindComponentByClass<UHorseRiderComponent>())
                    bTransferring=Ride->Transferring();
            bLiveMotion=(FMath::Abs(Single->GetPlayRate())>.001f) || bIsRear || bIsJump || Speed2D>2.f || FMath::Abs(TurnRateDeg)>.5f;
            if(bLiveMotion && Dt>0.f && Dt<.25f)
            {
                AnimTime+=Dt;
                const float Swish=(bIsIdle?2.8f:1.6f)*FMath::Sin(2.f*PI*.42f*AnimTime+PhaseSeed);
                const float TargetTail=FMath::Clamp(-TurnRateDeg*.16f+Swish,-20.f,20.f);
                constexpr float W=8.5f, Zeta=.78f;
                const float Step=FMath::Min(Dt,.05f);
                TailSwingVel+=((TargetTail-TailSwingDeg)*(W*W)-TailSwingVel*(2.f*W*Zeta))*Step;
                TailSwingDeg=FMath::Clamp(TailSwingDeg+TailSwingVel*Step,-22.f,22.f);
            }
        }
        else
        {
            Speed2D=TurnRateDeg=FwdAccel=0.f;
            bLiveMotion=bTransferring=bIsCanter=bIsRunStart=bIsIdle=bIsRear=bIsJump=false;
        }
    }

    void PlaceHoof(FCSPose<FCompactPose>& Pose, const FBoneContainer& Bones, FName TipName,bool bFront,const FVector& HorseForward,float Plant,float Phase)
    {
        int32 TipIndex=Bones.GetPoseBoneIndexForBoneName(TipName);
        if(TipIndex==INDEX_NONE)return;
        const auto Tip=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(TipIndex));
        if(Tip==INDEX_NONE)return;
        const auto Ankle=Bones.GetParentBoneIndex(Tip);
        if(Ankle==INDEX_NONE)return;
        const auto Knee=Bones.GetParentBoneIndex(Ankle);
        if(Knee==INDEX_NONE)return;
        const auto Hip=Bones.GetParentBoneIndex(Knee);
        if(Hip==INDEX_NONE)return;
        FTransform A=Pose.GetComponentSpaceTransform(Hip), B=Pose.GetComponentSpaceTransform(Knee);
        FTransform C=Pose.GetComponentSpaceTransform(Ankle);
        const FVector Toe=Pose.GetComponentSpaceTransform(Tip).GetLocation();
        const FVector Rest=Bones.GetReferenceSkeleton().GetBoneAbsoluteTransform(TipIndex).GetLocation();
        const float P=FMath::Frac(Phase-Plant+1.f);
        // During stance, counter-rotate the planted shoe. Swing returns it to the next contact
        // with continuous angular velocity. The vertical lift and fetlock roll come from Walk.
        constexpr float Support=.62f;
        float Travel=P-Support*.5f-FMath::SmoothStep(Support,1.f,P);
        const FQuat Yaw(FVector::UpVector,FMath::DegreesToRadians(-FMath::Sign(Turn)*60.f*Travel));
        FVector Goal=Yaw.RotateVector(Rest);
        Goal.Z=Toe.Z;
        const FVector Axis=(C.GetLocation()-A.GetLocation()).GetSafeNormal();
        const FVector RawBend=FVector::VectorPlaneProject(B.GetLocation()-A.GetLocation(),Axis);
        const FVector Sagittal=FVector::VectorPlaneProject(bFront?-HorseForward:HorseForward,Axis).GetSafeNormal();
        FVector Pole=Sagittal;
        if(!RawBend.IsNearlyZero(.5))
        {
            const FVector Dir=RawBend.GetSafeNormal();
            if(Sagittal.IsNearlyZero() || FVector::DotProduct(Dir,Sagittal)>.25)
            {
                const double Blend=FMath::Clamp((RawBend.Size()-4.)/14.,0.,1.);
                Pole=(Sagittal.IsNearlyZero()?Dir:FMath::Lerp(Sagittal,Dir,Blend)).GetSafeNormal();
            }
        }
        if(Pole.IsNearlyZero())return;
        const FVector AnkleGoal=Goal+Yaw.RotateVector(C.GetLocation()-Toe);
        const FQuat FootRotation=Yaw*C.GetRotation();
        AnimationCore::SolveTwoBoneIK(A,B,C,A.GetLocation()+Pole*100.,AnkleGoal,false,1.,1.);
        C.SetRotation(FootRotation);
        TArray<FBoneTransform,TInlineAllocator<3>> Chain;
        Chain.Emplace(Hip,A);Chain.Emplace(Knee,B);Chain.Emplace(Ankle,C);
        Pose.LocalBlendCSBoneTransforms(Chain,FMath::Abs(Turn));
    }

    void ApplyEquineSecondaryMotion(FCompactPose& Pose, const FVector& HorseFwd)
    {
        const auto& Bones=Pose.GetBoneContainer();
        const FVector HorseUp=FVector::UpVector;
        const FVector HorseRight=FVector::CrossProduct(HorseUp,HorseFwd).GetSafeNormal();
        if(HorseRight.IsNearlyZero())return;

        FCSPose<FCompactPose> CS;
        CS.InitPose(Pose);

        const auto Compact=[&](const TCHAR* Name)->FCompactPoseBoneIndex
        {
            const int32 Idx=Bones.GetPoseBoneIndexForBoneName(FName(Name));
            return Idx!=INDEX_NONE ? Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Idx)) : FCompactPoseBoneIndex(INDEX_NONE);
        };
        const auto RotateCS=[&](FCompactPoseBoneIndex B,const FQuat& DeltaCS)
        {
            if(B==INDEX_NONE || DeltaCS.IsIdentity(1e-6f))return;
            const FQuat OrigCS=CS.GetComponentSpaceTransform(B).GetRotation();
            Pose[B].SetRotation((Pose[B].GetRotation()*(OrigCS.Inverse()*DeltaCS*OrigCS)).GetNormalized());
        };

        const float TurnNorm=FMath::Clamp(TurnRateDeg/88.f,-1.25f,1.25f);
        const float SpeedAlpha=FMath::Clamp(Speed2D/870.f,0.f,1.f);
        const float AccelNorm=FMath::Clamp(FwdAccel/950.f,-1.2f,1.2f)*(bIsRunStart?.30f:1.f);
        const float CanterWave=(bIsCanter && ClipLength>.01f)?FMath::Sin(2.f*PI*GetCurrentTime()/ClipLength):0.f;
        const float Breath=bIsIdle?FMath::Sin(2.f*PI*.27f*AnimTime+PhaseSeed):0.f;
        const float IdleLook=bIsIdle?FMath::Sin(2.f*PI*.11f*AnimTime+PhaseSeed*1.7f):0.f;

        // Preserve exact FixedTransferR18 saddle & stirrup trajectory during mount/dismount, and authored Rear/Jump spine arcs.
        if(!bTransferring && !bIsRear && !bIsJump)
        {
            const float BankDeg=FMath::Clamp(TurnRateDeg*SpeedAlpha*.068f,-6.2f,6.2f);
            if(FMath::Abs(BankDeg)>.02f)
                RotateCS(Compact(TEXT("pelvis")),FQuat(HorseFwd,FMath::DegreesToRadians(-BankDeg)));

            static const TCHAR* Spines[]={TEXT("spine_01"),TEXT("spine_02"),TEXT("spine_03")};
            static constexpr float SpineTurnDeg[]={2.2f,2.8f,3.2f};
            for(int32 I=0;I<3;++I)
            {
                const float YawDeg=SpineTurnDeg[I]*TurnNorm+.55f*CanterWave;
                const float RollDeg=.80f*CanterWave;
                const float PitchDeg=1.35f*AccelNorm+(I==1?.85f*Breath:0.f);
                const FQuat Delta=FQuat(HorseUp,FMath::DegreesToRadians(YawDeg))
                    *FQuat(HorseFwd,FMath::DegreesToRadians(-RollDeg))
                    *FQuat(HorseRight,FMath::DegreesToRadians(PitchDeg));
                RotateCS(Compact(Spines[I]),Delta);
            }

            static const TCHAR* Necks[]={TEXT("neck_01"),TEXT("neck_02"),TEXT("neck_03"),TEXT("head")};
            static constexpr float NeckTurnDeg[]={5.0f,4.8f,4.0f,3.5f};
            static constexpr float NeckPollRoll[]={1.1f,1.4f,1.7f,2.0f};
            static constexpr float NeckAccelPitch[]={1.6f,1.6f,1.2f,-1.9f};
            for(int32 I=0;I<4;++I)
            {
                const float YawDeg=NeckTurnDeg[I]*TurnNorm-.85f*CanterWave+(I>=1?.65f*IdleLook:0.f);
                const float RollDeg=NeckPollRoll[I]*TurnNorm;
                const float PitchDeg=NeckAccelPitch[I]*AccelNorm+(I<3?.55f*Breath:-.75f*Breath);
                const FQuat Delta=FQuat(HorseUp,FMath::DegreesToRadians(YawDeg))
                    *FQuat(HorseFwd,FMath::DegreesToRadians(-RollDeg))
                    *FQuat(HorseRight,FMath::DegreesToRadians(PitchDeg));
                RotateCS(Compact(Necks[I]),Delta);
            }
        }

        // Attentive asymmetric ear flicks & turn focus
        const float EarL=6.5f*FMath::Sin(2.f*PI*.63f*AnimTime+PhaseSeed)+3.5f*FMath::Sin(2.f*PI*1.41f*AnimTime)-5.f*TurnNorm;
        const float EarR=6.5f*FMath::Sin(2.f*PI*.57f*AnimTime+PhaseSeed+1.9f)+3.5f*FMath::Sin(2.f*PI*1.29f*AnimTime+.8f)+5.f*TurnNorm;
        RotateCS(Compact(TEXT("ear_L")),FQuat(HorseUp,FMath::DegreesToRadians(EarL)));
        RotateCS(Compact(TEXT("ear_R")),FQuat(HorseUp,FMath::DegreesToRadians(EarR)));

        // Damped 3D tail pendulum & speed stream lift
        if(!bIsRear && !bIsJump)
        {
            static const TCHAR* Tails[]={TEXT("tail_01"),TEXT("tail_02"),TEXT("tail_03"),TEXT("tail_04")};
            static constexpr float TailShare[]={.32f,.28f,.24f,.16f};
            const float StreamLift=-6.2f*SpeedAlpha*(1.f+.18f*CanterWave);
            for(int32 I=0;I<4;++I)
            {
                const FQuat Delta=FQuat(HorseUp,FMath::DegreesToRadians(TailSwingDeg*TailShare[I]))
                    *FQuat(HorseRight,FMath::DegreesToRadians(StreamLift*TailShare[I]*1.8f));
                RotateCS(Compact(Tails[I]),Delta);
            }
        }
    }

    bool Evaluate(FPoseContext& Output) override
    {
        FAnimSingleNodeInstanceProxy::Evaluate(Output);
        const auto& Bones=Output.Pose.GetBoneContainer();
        FVector HorseForward=FVector::ForwardVector;
        const int32 FrontIdx=Bones.GetPoseBoneIndexForBoneName(TEXT("finger_L"));
        const int32 HindIdx=Bones.GetPoseBoneIndexForBoneName(TEXT("toe_L"));
        if(FrontIdx!=INDEX_NONE && HindIdx!=INDEX_NONE)
        {
            const FVector Span=Bones.GetReferenceSkeleton().GetBoneAbsoluteTransform(FrontIdx).GetLocation()
                -Bones.GetReferenceSkeleton().GetBoneAbsoluteTransform(HindIdx).GetLocation();
            const FVector Flat=FVector(Span.X,Span.Y,0.).GetSafeNormal();
            if(!Flat.IsNearlyZero())HorseForward=Flat;
        }
        if(WalkLength>0.f && FMath::Abs(Turn)>.001f)
        {
            FCSPose<FCompactPose> CS;CS.InitPose(Output.Pose);
            const float Phase=GetCurrentTime()/WalkLength;
            // True 4-beat lateral equine walk order (LH 0.00 -> LF 0.25 -> RH 0.50 -> RF 0.75).
            static const FName Feet[]={TEXT("toe_L"),TEXT("finger_L"),TEXT("toe_R"),TEXT("finger_R")};
            static const bool IsFront[]={false,true,false,true};
            for(int32 I=0;I<4;++I)PlaceHoof(CS,Bones,Feet[I],IsFront[I],HorseForward,I*.25f,Phase);
            FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(CS,Output.Pose);
        }
        if(bLiveMotion)ApplyEquineSecondaryMotion(Output.Pose,HorseForward);

        const int32 Count=Output.Pose.GetNumBones();
        const float Alpha=FMath::SmoothStep(0.f,FMath::Max(BlendDuration,.01f),BlendAge);
        LastPose.SetNumUninitialized(Count);
        for(auto Bone:Output.Pose.ForEachBoneIndex())
        {
            FTransform& T=Output.Pose[Bone];
            if(Alpha<1.f && FromPose.Num()==Count)
            {
                const FTransform Current=T;
                T.Blend(FromPose[Bone.GetInt()],Current,Alpha);
            }
            LastPose[Bone.GetInt()]=T;
        }
        return true;
    }
};
}
FAnimInstanceProxy* UStableHorseAnimInstance::CreateAnimInstanceProxy(){return new StableTurn::FProxy(this);}
