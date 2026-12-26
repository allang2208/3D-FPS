#include "PriestessGuardAnimInstance.h"
#include "PriestessGuardLord.h"
#include "PriestessGuardTuning.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "TwoBoneIK.h"

struct FPriestessGuardProxy final : FAnimInstanceProxy
{
    using M = EPriestessMotion;
    explicit FPriestessGuardProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

    FPriestessPlayback Clock;
    UAnimSequence* Current = nullptr;
    UAnimSequence* Previous = nullptr;
    TArray<FTransform> VisiblePose, Interrupted;
    uint32 BoneSerial = 0, LastRevision = 0;

    virtual void PreUpdate(UAnimInstance* Instance, float Dt) override
    {
        FAnimInstanceProxy::PreUpdate(Instance, Dt);
        const auto* Guard = Cast<APriestessGuardLord>(Instance->TryGetPawnOwner());
        if (!Guard) { Current = Previous = nullptr; return; }
        Clock = Guard->Playback();
        Current = Guard->Clip(Clock.Active);
        Previous = Clock.Alpha < 1.f && !Clock.bSnapshot ? Guard->Clip(Clock.From) : nullptr;
    }

    static void StripTravel(FCompactPose& Pose, M State)
    {
        if (State == M::ChargeThrust || State == M::Whirlwind)
        {
            const FCompactPoseBoneIndex Root(0);
            Pose[Root].SetTranslation(Pose.GetBoneContainer().GetRefPoseTransform(Root).GetTranslation());
        }
    }

    static void FitAttackStep(FCompactPose& Local,M State,float Seconds,uint8 Distance)
    {
        if (!Distance) return;
        const FVector Right=PriestessGuardTuning::FootOffset(State,Seconds,Distance,false);
        const FVector Left=PriestessGuardTuning::FootOffset(State,Seconds,Distance,true);
        if (Right.IsNearlyZero() && Left.IsNearlyZero()) return;
        const auto& Bones=Local.GetBoneContainer();
        FCSPose<FCompactPose> Body;
        Body.InitPose(Local);
        const auto Fit=[&](FName Name,const FVector& Offset)
        {
            const int32 Index=Bones.GetPoseBoneIndexForBoneName(Name);
            if (Index==INDEX_NONE || Offset.IsNearlyZero()) return;
            const auto Foot=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index));
            if (Foot==INDEX_NONE) return;
            const auto Knee=Bones.GetParentBoneIndex(Foot);
            if (Knee==INDEX_NONE) return;
            const auto Hip=Bones.GetParentBoneIndex(Knee);
            if (Hip==INDEX_NONE) return;
            FTransform A=Body.GetComponentSpaceTransform(Hip);
            FTransform B=Body.GetComponentSpaceTransform(Knee);
            FTransform C=Body.GetComponentSpaceTransform(Foot);
            const FQuat Ankle=C.GetRotation();
            const FVector Axis=(C.GetLocation()-A.GetLocation()).GetSafeNormal();
            const FVector Bend=FVector::VectorPlaneProject(B.GetLocation()-A.GetLocation(),Axis)
                .GetSafeNormal(UE_SMALL_NUMBER,FVector::RightVector);
            const FVector Pole=B.GetLocation()+Bend*45.;
            const FVector Goal=C.GetLocation()+Offset;
            AnimationCore::SolveTwoBoneIK(A,B,C,Pole,Goal,false,1.,1.);
            C.SetRotation(Ankle);
            const FBoneTransform Changes[]={{Hip,A},{Knee,B},{Foot,C}};
            Body.LocalBlendCSBoneTransforms(MakeArrayView(Changes),1.f);
        };
        Fit(TEXT("foot_r"),Right);
        Fit(TEXT("foot_l"),Left);
        FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Body,Local);
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        if (!Current) { Output.ResetToRefPose(); return true; }
        FAnimationPoseData Data(Output);
        Current->GetAnimationPose(Data, FAnimExtractContext(double(Clock.Time), false));
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        const int32 Count = Output.Pose.GetNumBones();
        if (!Count) return true;
        StripTravel(Output.Pose, Clock.Active);
        FitAttackStep(Output.Pose,Clock.Active,Clock.Time,Clock.StepCm);
        if (BoneSerial != Bones.GetSerialNumber() || VisiblePose.Num() != Count)
        {
            BoneSerial = Bones.GetSerialNumber();
            VisiblePose.SetNum(Count);
            Interrupted.Reset();
        }
        else if (Clock.Revision != LastRevision && Clock.bSnapshot)
            Interrupted = VisiblePose;
        LastRevision = Clock.Revision;

        // Advance both clips during normal handoffs. A second interruption can only
        // resume from the already blended pose. Never double-apply either root track.
        FCompactPose Outgoing;
        if (Previous)
        {
            FBlendedCurve Curve;
            UE::Anim::FStackAttributeContainer Attributes;
            Outgoing.SetBoneContainer(&Bones);
            Curve.InitFrom(Output.Curve);
            FAnimationPoseData SourceData(Outgoing, Curve, Attributes);
            Previous->GetAnimationPose(SourceData, FAnimExtractContext(double(Clock.FromTime), false));
            StripTravel(Outgoing, Clock.From);
            FitAttackStep(Outgoing,Clock.From,Clock.FromTime,Clock.FromStepCm);
        }
        const bool Frozen = Clock.bSnapshot && Interrupted.Num()==Count && Clock.Alpha<1.f;
        for (int32 I = 0; I < Count; ++I)
        {
            const FCompactPoseBoneIndex Index(I);
            FTransform& Dest = Output.Pose[Index];
            if (Previous || Frozen)
            {
                VisiblePose[I].Blend(Previous ? Outgoing[Index] : Interrupted[I], Dest, Clock.Alpha);
                Dest = VisiblePose[I];
            }
            else VisiblePose[I] = Dest;
        }
        return true;
    }
};

FAnimInstanceProxy* UPriestessGuardAnimInstance::CreateAnimInstanceProxy() { return new FPriestessGuardProxy(this); }
void UPriestessGuardAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }
