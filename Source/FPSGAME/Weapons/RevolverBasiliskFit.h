#pragma once
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/BoneReference.h"
#include "TwoBoneIK.h"

// The RSh shares the 715 skeleton, but its fitted rest is supplied by the
// active grip profile. Apply the released-hand takes BEFORE the idle handoff.
// The profile's original reload and inspect layers remain untouched.
struct FRevolverBasiliskFit final : FAnimNode_Base
{
    FPoseLink Source, Reference;
    enum class ETake : uint8 { None, First, Draw, Holster, Charge, Melee };
    ETake Take=ETake::None;
    float Time=0.f;
    TWeakObjectPtr<UAnimSequence> Last;
    FBoneReference Root, Right, Left, Cylinder, Crane, Trigger, Hammer;
    TArray<FCompactPoseBoneIndex> Mechanism, GraspR, GraspL, IndexR;
    FRevolverBasiliskFit()
    {
        Root.BoneName=TEXT("WPN_root");Right.BoneName=TEXT("hand_r");Left.BoneName=TEXT("hand_l");
        Cylinder.BoneName=TEXT("WPN_Cylinder");Crane.BoneName=TEXT("WPN_Crane");
        Trigger.BoneName=TEXT("WPN_Trigger");Hammer.BoneName=TEXT("WPN_Hammer");
    }

    void Configure(UAnimSequence* Clip,float Seconds)
    {
        Time=Seconds;
        if(!Clip){Take=ETake::None;Last.Reset();return;}
        if(Last.Get()==Clip)return;
        Last=Clip;Take=ETake::None;
        if(!Clip->GetPathName().StartsWith(TEXT("/Game/Weapons/DanWesson715/BasiliskR2/Animations/")))return;
        const FString Key=Clip->GetName();
        if(Key.EndsWith(TEXT("_draw_first")))Take=ETake::First;
        else if(Key.EndsWith(TEXT("_draw")))Take=ETake::Draw;
        else if(Key.EndsWith(TEXT("_holster")))Take=ETake::Holster;
        else if(Key.Contains(TEXT("_charge_")))Take=ETake::Charge;
        else if(Key.Contains(TEXT("_melee_")))Take=ETake::Melee;
    }

    virtual void Initialize_AnyThread(const FAnimationInitializeContext& C) override
    {
        Source.Initialize(C);Reference.Initialize(C);
    }
    virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& C) override
    {
        Source.CacheBones(C);Reference.CacheBones(C);
        Mechanism.Reset();GraspR.Reset();GraspL.Reset();IndexR.Reset();
        const auto& Bones=C.AnimInstanceProxy->GetRequiredBones();
        const auto& Ref=Bones.GetReferenceSkeleton();
        for(auto* B:{&Root,&Right,&Left,&Cylinder,&Crane,&Trigger,&Hammer})
            if(Ref.FindBoneIndex(B->BoneName)!=INDEX_NONE)B->Initialize(Bones);
        if(Ref.FindBoneIndex(TEXT("WPN_Cylinder"))==INDEX_NONE)return;
        for(int32 I=0;I<Ref.GetNum();++I)
        {
            FBoneReference B;B.BoneName=Ref.GetBoneName(I);B.Initialize(Bones);
            if(!B.IsValidToEvaluate(Bones))continue;
            const auto Id=B.GetCompactPoseIndex(Bones);
            const FString N=B.BoneName.ToString();
            if(N.StartsWith(TEXT("WPN_")) && B.BoneName!=Root.BoneName)Mechanism.Add(Id);
            if(!N.StartsWith(TEXT("thumb_")) && !N.StartsWith(TEXT("index_")) &&
               !N.StartsWith(TEXT("middle_")) && !N.StartsWith(TEXT("pinky_")) && !N.StartsWith(TEXT("ring_")))continue;
            if(N.EndsWith(TEXT("_l")))GraspL.Add(Id);
            if(N.EndsWith(TEXT("_r")))(N.StartsWith(TEXT("index_"))?IndexR:GraspR).Add(Id);
        }
    }
    virtual void Update_AnyThread(const FAnimationUpdateContext& C) override
    {
        Source.Update(C);
        if(Take!=ETake::None)Reference.Update(C);
    }
    float SupportWeight() const
    {
        // Calibrated against R2's wrist-to-frame separation, in clip seconds.
        switch(Take)
        {
        case ETake::First:return FMath::SmoothStep(.75f,.875f,Time);
        case ETake::Draw:return FMath::SmoothStep(.18f,.34f,Time);
        case ETake::Holster:return 1.f-FMath::SmoothStep(0.f,.075f,Time);
        case ETake::Melee:return 1.f-FMath::SmoothStep(0.f,.055f,Time)+FMath::SmoothStep(.76f,.95f,Time);
        default:return 1.f;
        }
    }
    virtual void Evaluate_AnyThread(FPoseContext& Output) override
    {
        Source.Evaluate(Output);
        if(Take==ETake::None)return;
        const auto& Bones=Output.Pose.GetBoneContainer();
        if(!Root.IsValidToEvaluate(Bones)||!Right.IsValidToEvaluate(Bones)||!Left.IsValidToEvaluate(Bones)||
           !Cylinder.IsValidToEvaluate(Bones)||!Crane.IsValidToEvaluate(Bones)||
           !Trigger.IsValidToEvaluate(Bones)||!Hammer.IsValidToEvaluate(Bones))return;
        FPoseContext Neutral(Output);
        Reference.Evaluate(Neutral);
        const auto G=Root.GetCompactPoseIndex(Bones);
        const auto Drum=Cylinder.GetCompactPoseIndex(Bones);
        const auto Yoke=Crane.GetCompactPoseIndex(Bones);
        const auto Spur=Hammer.GetCompactPoseIndex(Bones);
        const auto Shoe=Trigger.GetCompactPoseIndex(Bones);
        const auto World=[&Bones](const FCompactPose& Pose,FCompactPoseBoneIndex Id)
        {
            FTransform X=FTransform::Identity;
            for(;Id.IsValid();Id=Bones.GetParentBoneIndex(Id))X=X*Pose[Id];
            return X;
        };
        // Each mechanical offset is expressed around the RSh's own pivot.
        // Delta is relative to the unprofiled donor bind, not the bent wrist.
        for(const auto Id:Mechanism)
        {
            FTransform Fitted=Neutral.Pose[Id];
            if(Id==Drum || Id==Yoke || Id==Spur || Id==Shoe)
            {
                FQuat Q=(Bones.GetRefPoseTransform(Id).GetRotation().Inverse()*Output.Pose[Id].GetRotation()).GetNormalized();
                if(Id==Drum)
                {
                    if(Q.W<0.)Q=Q*-1.;
                    // Six-to-five chamber spacing. The donor never spins over
                    // half a turn in these takes, so the shortest arc is unique.
                    Q=FQuat::Slerp(FQuat::Identity,Q,6./5.).GetNormalized();
                }
                Fitted.SetRotation((Fitted.GetRotation()*Q).GetNormalized());
            }
            Output.Pose[Id]=Fitted;
        }
        if(Take==ETake::Charge)
        {
            // RSh ADS moves the calibrated sight frame, unlike the donor's
            // offset ADS pose. Keep the live idle arms and all mounted optics.
            for(int32 I=0;I<Output.Pose.GetNumBones();++I)
            {
                const FCompactPoseBoneIndex Id(I);
                if(Id!=Drum && Id!=Shoe && Id!=Spur && !IndexR.Contains(Id))Output.Pose[Id]=Neutral.Pose[Id];
            }
            const float Pull=FMath::SmoothStep(0.f,.038f,Time);
            for(auto Id:IndexR)
                Output.Pose[Id].SetRotation(FQuat::Slerp(Neutral.Pose[Id].GetRotation(),Output.Pose[Id].GetRotation(),Pull).GetNormalized());
            return;
        }
        const FTransform Gun=World(Output.Pose,G),IdleGun=World(Neutral.Pose,G);
        const auto FitHand=[&](const FBoneReference& HandRef,float Weight)
        {
            if(Weight<=UE_SMALL_NUMBER)return;
            const auto HandId=HandRef.GetCompactPoseIndex(Bones),Lo=Bones.GetParentBoneIndex(HandId);
            if(!Lo.IsValid())return;
            const auto Up=Bones.GetParentBoneIndex(Lo);
            if(!Up.IsValid())return;
            const auto Clav=Bones.GetParentBoneIndex(Up);
            if(!Clav.IsValid())return;
            auto Arm=World(Output.Pose,Up),Fore=World(Output.Pose,Lo),Wrist=World(Output.Pose,HandId);
            const FTransform Grip=World(Neutral.Pose,HandId).GetRelativeTransform(IdleGun)*Gun;
            FTransform Target;Target.Blend(Wrist,Grip,Weight);
            const double A=FVector::Dist(Arm.GetLocation(),Fore.GetLocation()),B=FVector::Dist(Fore.GetLocation(),Wrist.GetLocation());
            if(A<1. || B<1.)return;
            const FVector Ray=Target.GetLocation()-Arm.GetLocation();
            // The fitted vertical grip can sit farther down the barrel. Pay
            // the tiny excess at the collar, never by elongating a forearm.
            const FVector Shift=Ray.GetSafeNormal()*FMath::Max(0.,Ray.Size()-(A+B-.08));
            if(!Shift.IsNearlyZero())
            {
                const auto Parent=Bones.GetParentBoneIndex(Clav);
                const auto Space=World(Output.Pose,Parent);
                Output.Pose[Clav].AddToTranslation(Space.InverseTransformVector(Shift));
                Arm.AddToTranslation(Shift);Fore.AddToTranslation(Shift);Wrist.AddToTranslation(Shift);
            }
            const FVector Pole=Fore.GetLocation();
            AnimationCore::SolveTwoBoneIK(Arm,Fore,Wrist,Pole,Target.GetLocation(),A,B,false,1.,1.);
            Wrist.SetRotation(Target.GetRotation());
            Output.Pose[Up]=Arm.GetRelativeTransform(World(Output.Pose,Clav));
            Output.Pose[Lo]=Fore.GetRelativeTransform(Arm);
            Output.Pose[HandId]=Wrist.GetRelativeTransform(Fore);
            for(const auto Id:{Up,Lo,HandId})Output.Pose[Id].NormalizeRotation();
        };
        const float Support=SupportWeight();
        FitHand(Right,1.f);FitHand(Left,Support);
        for(auto Id:GraspR)Output.Pose[Id]=Neutral.Pose[Id];
        for(auto Id:GraspL)
            Output.Pose[Id].SetRotation(FQuat::Slerp(Output.Pose[Id].GetRotation(),Neutral.Pose[Id].GetRotation(),Support).GetNormalized());
        // Keep the recorded index release, then relax the three joints into
        // the equipped grip before the whole action yields to the base pose.
        const float Curl=Take==ETake::Melee ? FMath::SmoothStep(.91f,1.21f,Time) :
            Take==ETake::Draw ? FMath::SmoothStep(.41f,.69f,Time) :
            Take==ETake::First ? FMath::SmoothStep(.96f,1.28f,Time) : 1.f-FMath::SmoothStep(0.f,.09f,Time);
        for(auto Id:IndexR)
            Output.Pose[Id].SetRotation(FQuat::Slerp(Output.Pose[Id].GetRotation(),Neutral.Pose[Id].GetRotation(),Curl).GetNormalized());
    }
};
