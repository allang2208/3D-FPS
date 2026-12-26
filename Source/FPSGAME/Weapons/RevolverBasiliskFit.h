#pragma once
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "Animation/BoneReference.h"
#include "DanWesson715WeaponAssets.h"
#include "TwoBoneIK.h"

// The RSh shares the 715 skeleton, but its fitted rest is supplied by the
// active grip profile. Apply the released-hand takes BEFORE the idle handoff.
// The profile's original reload and inspect layers remain untouched.
struct FRevolverBasiliskFit final : FAnimNode_Base
{
    FPoseLink Source, Reference;
    enum class ETake : uint8
    {
        None, First, Draw, Holster, Charge, Melee,
        FullTwoHand, Fire, Inspect, InspectEmpty, SpeedCOD, SingleCOD, ForegripDraw, BaseBlended
    };
    ETake Take=ETake::None;
    float Time=0.f;
    float BlendedSupport=1.f;
    int32 SingleStartLive=0;
    int32 SingleCount=1;
    bool bSingleEmpty=true;
    TWeakObjectPtr<UAnimSequence> Last;
    FBoneReference Root, Right, Left, IKLeft, Cylinder, Crane, Trigger, Hammer, Extractor, Loader;
    FBoneReference LowerTwistL[2], LowerTwistR[2], UpperTwistL[2], UpperTwistR[2];
    FBoneReference Cases[6], Rounds[6];
    FTransform FrozenTransportInGun = FTransform::Identity;
    bool bHasFrozenTransport = false;
    TArray<FCompactPoseBoneIndex> Mechanism, GraspR, GraspL, IndexR;
    FRevolverBasiliskFit()
    {
        Root.BoneName=TEXT("WPN_root");Right.BoneName=TEXT("hand_r");Left.BoneName=TEXT("hand_l");
        IKLeft.BoneName=TEXT("ik_hand_l");
        Cylinder.BoneName=TEXT("WPN_Cylinder");Crane.BoneName=TEXT("WPN_Crane");
        Trigger.BoneName=TEXT("WPN_Trigger");Hammer.BoneName=TEXT("WPN_Hammer");
        Extractor.BoneName=TEXT("WPN_Extractor");Loader.BoneName=TEXT("WPN_Loader");
        LowerTwistL[0].BoneName=TEXT("lowerarm_twist_01_l");LowerTwistL[1].BoneName=TEXT("lowerarm_twist_02_l");
        LowerTwistR[0].BoneName=TEXT("lowerarm_twist_01_r");LowerTwistR[1].BoneName=TEXT("lowerarm_twist_02_r");
        UpperTwistL[0].BoneName=TEXT("upperarm_twist_01_l");UpperTwistL[1].BoneName=TEXT("upperarm_twist_02_l");
        UpperTwistR[0].BoneName=TEXT("upperarm_twist_01_r");UpperTwistR[1].BoneName=TEXT("upperarm_twist_02_r");
        for(int32 I=0;I<6;++I)
        {
            Cases[I].BoneName=*FString::Printf(TEXT("WPN_Case_%d"),I);
            Rounds[I].BoneName=*FString::Printf(TEXT("WPN_Round_%d"),I);
        }
    }

    static float ClipSupportWeight(const UAnimSequence* Clip, float Seconds)
    {
        if (!Clip) return 1.f;
        const FString Key = Clip->GetName();
        if (Key.EndsWith(TEXT("_super_sprint_loop"))) return 0.f;
        if (Key.EndsWith(TEXT("_super_sprint_in"))) return 1.f - FMath::SmoothStep(.05f, .25f, Seconds);
        if (Key.EndsWith(TEXT("_super_sprint_out"))) return FMath::SmoothStep(.30f, .62f, Seconds);
        return 1.f;
    }

    void ConfigureBase(bool bEnable, float SupportAlpha)
    {
        Last.Reset();
        Time = 0.f;
        BlendedSupport = FMath::Clamp(SupportAlpha, 0.f, 1.f);
        Take = bEnable ? ETake::BaseBlended : ETake::None;
    }

    void Configure(UAnimSequence* Clip,float Seconds)
    {
        Time=Seconds;
        if(!Clip){Take=ETake::None;Last.Reset();bHasFrozenTransport=false;return;}
        if(Last.Get()==Clip)return;
        Last=Clip;Take=ETake::None;bHasFrozenTransport=false;
        const FString Path = Clip->GetPathName();
        if (Path.StartsWith(TEXT("/Game/Weapons/RSH12/ForegripDraw20261222/Animations/")))
        {
            Take = ETake::ForegripDraw;
            return;
        }
        const bool bR2 = Path.StartsWith(TEXT("/Game/Weapons/DanWesson715/BasiliskR2/Animations/"));
        const bool bFull = Path.StartsWith(TEXT("/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/"));
        if(!bR2 && !bFull)return;
        const FString Key=Clip->GetName();
        if(Key.EndsWith(TEXT("_speed_cod")))Take=ETake::SpeedCOD;
        else if(Key.StartsWith(TEXT("A_DW715_single_cod_")))
        {
            const FString Tail = Key.Mid(19);
            FString LP, RP;
            if(Tail.Split(TEXT("_"), &LP, &RP))
            {
                SingleStartLive = FMath::Clamp(FCString::Atoi(*LP), 0, 5);
                SingleCount = FMath::Clamp(FCString::Atoi(*RP), 1, 6 - SingleStartLive);
                bSingleEmpty = (SingleStartLive == 0);
                Take = ETake::SingleCOD;
            }
        }
        else if(Key.EndsWith(TEXT("_draw_first")))Take=ETake::First;
        else if(Key.EndsWith(TEXT("_draw")))Take=ETake::Draw;
        else if(Key.EndsWith(TEXT("_holster")))Take=ETake::Holster;
        else if(Key.Contains(TEXT("_charge_")))Take=ETake::Charge;
        else if(Key.Contains(TEXT("_melee_")))Take=ETake::Melee;
        else if(Key.EndsWith(TEXT("_inspect_empty")))Take=ETake::InspectEmpty;
        else if(Key.EndsWith(TEXT("_inspect")))Take=ETake::Inspect;
        else if(Key.EndsWith(TEXT("_fire")) || Key.EndsWith(TEXT("_fire_ads")))Take=ETake::Fire;
        else if(bFull)Take=ETake::FullTwoHand;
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
        for(auto* B:{&Root,&Right,&Left,&IKLeft,&Cylinder,&Crane,&Trigger,&Hammer,&Extractor,&Loader,
            &LowerTwistL[0],&LowerTwistL[1],&LowerTwistR[0],&LowerTwistR[1],
            &UpperTwistL[0],&UpperTwistL[1],&UpperTwistR[0],&UpperTwistR[1]})
            if(Ref.FindBoneIndex(B->BoneName)!=INDEX_NONE)B->Initialize(Bones);
        for(int32 I=0;I<6;++I)
        {
            if(Ref.FindBoneIndex(Cases[I].BoneName)!=INDEX_NONE)Cases[I].Initialize(Bones);
            if(Ref.FindBoneIndex(Rounds[I].BoneName)!=INDEX_NONE)Rounds[I].Initialize(Bones);
        }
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
    float RightWeight() const
    {
        switch(Take)
        {
        case ETake::Inspect:
            return FMath::Clamp(1.f - FMath::SmoothStep(.08f, .24f, Time) + FMath::SmoothStep(4.35f, 4.70f, Time), 0.f, 1.f);
        case ETake::InspectEmpty:
            return FMath::Clamp(1.f - FMath::SmoothStep(.08f, .24f, Time) + FMath::SmoothStep(7.05f, 7.50f, Time), 0.f, 1.f);
        default:return 1.f;
        }
    }
    float SupportWeight() const
    {
        // Calibrated against R2 / Full R1 wrist-to-frame separation, in clip seconds.
        switch(Take)
        {
        case ETake::First:return FMath::SmoothStep(.75f,.875f,Time);
        case ETake::Draw:return FMath::SmoothStep(.18f,.34f,Time);
        case ETake::Holster:return 1.f-FMath::SmoothStep(0.f,.075f,Time);
        case ETake::Melee:return FMath::Clamp(1.f-FMath::SmoothStep(0.f,.055f,Time)+FMath::SmoothStep(.76f,.95f,Time),0.f,1.f);
        case ETake::Inspect:
            return FMath::Clamp(1.f-FMath::SmoothStep(.06f,.22f,Time)+FMath::SmoothStep(6.25f,6.60f,Time),0.f,1.f);
        case ETake::InspectEmpty:
            return FMath::Clamp(1.f-FMath::SmoothStep(.06f,.22f,Time)+FMath::SmoothStep(7.15f,7.55f,Time),0.f,1.f);
        case ETake::SpeedCOD:
            return FMath::Clamp(1.f-FMath::SmoothStep(.02f,.16f,Time)+FMath::SmoothStep(3.15f,3.55f,Time),0.f,1.f);
        case ETake::SingleCOD:
        {
            const float CloseBeg = DanWesson715WeaponAssets::SingleCODCloseBegin(SingleCount, bSingleEmpty);
            return FMath::Clamp(1.f-FMath::SmoothStep(.02f,.16f,Time)+FMath::SmoothStep(CloseBeg+.42f,CloseBeg+.76f,Time),0.f,1.f);
        }
        case ETake::BaseBlended:return BlendedSupport;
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
        const auto Rigid=[](FTransform X){X.SetScale3D(FVector::OneVector);return X;};
        const FTransform OldGunWorld = World(Output.Pose, G);
        const FTransform OldCylWorld = World(Output.Pose, Drum);
        const FTransform OldLdrWorld = Loader.IsValidToEvaluate(Bones) ? World(Output.Pose, Loader.GetCompactPoseIndex(Bones)) : FTransform::Identity;
        const FVector OldLdrLocalScale = Loader.IsValidToEvaluate(Bones) ? Output.Pose[Loader.GetCompactPoseIndex(Bones)].GetScale3D() : FVector(0.0001f);
        const FVector OldExtDelta = Extractor.IsValidToEvaluate(Bones)
            ? (Output.Pose[Extractor.GetCompactPoseIndex(Bones)].GetTranslation() - Bones.GetRefPoseTransform(Extractor.GetCompactPoseIndex(Bones)).GetTranslation())
            : FVector::ZeroVector;
        FVector OldCaseDelta[6], OldCaseScale[6], OldRoundScale[6];
        FTransform OldCaseWorld[6], OldRoundWorld[6];
        for(int32 I=0;I<6;++I)
        {
            OldCaseDelta[I]=FVector::ZeroVector;OldCaseScale[I]=FVector::OneVector;OldRoundScale[I]=FVector::OneVector;
            OldCaseWorld[I]=FTransform::Identity;OldRoundWorld[I]=FTransform::Identity;
            if(Cases[I].IsValidToEvaluate(Bones))
            {
                const auto CId=Cases[I].GetCompactPoseIndex(Bones);
                OldCaseDelta[I]=Output.Pose[CId].GetTranslation()-Bones.GetRefPoseTransform(CId).GetTranslation();
                OldCaseScale[I]=Output.Pose[CId].GetScale3D();
                OldCaseWorld[I]=World(Output.Pose,CId);
            }
            if(Rounds[I].IsValidToEvaluate(Bones))
            {
                const auto RId=Rounds[I].GetCompactPoseIndex(Bones);
                OldRoundScale[I]=Output.Pose[RId].GetScale3D();
                OldRoundWorld[I]=World(Output.Pose,RId);
            }
        }
        static const FVector BoreAxisRSH(-0.08715352, 0.0, 0.99619484);
        const FVector U1RSH = FVector::CrossProduct(FVector(0., 1., 0.), BoreAxisRSH).GetSafeNormal();
        const FVector U2RSH = FVector::CrossProduct(BoreAxisRSH, U1RSH).GetSafeNormal();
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
                    if(Take==ETake::SingleCOD)
                    {
                        // Continuous 5-chamber ratchet spin strictly around RSh-12's true BoreAxisRSH
                        // (ZERO 5-deg bent-wheel wobble, ZERO 180-deg flip), putting each active RSh-12
                        // chamber directly at DW715's exact open upper-left loading gate (-40.5 deg)!
                        using namespace DanWesson715WeaponAssets;
                        const int32 Cap5 = 5;
                        const int32 S5 = FMath::Clamp(SingleStartLive, 0, Cap5 - 1);
                        const int32 C5 = FMath::Clamp(SingleCount, 1, Cap5 - S5);
                        // Measure RSh-12's 5 real chamber angles in WPN_Cylinder (U1RSH, U2RSH) plane
                        // (exact rest angles: Ch0=+85.0, Ch1=+156.65, Ch2=-130.49, Ch3=-59.51, Ch4=+13.35 deg).
                        float ChAngDeg[5] = { 85.00f, 156.65f, -130.49f, -59.51f, 13.35f };
                        for(int32 Ch = 0; Ch < 5; ++Ch)
                        {
                            if(Cases[Ch].IsValidToEvaluate(Bones))
                            {
                                const FVector P = Neutral.Pose[Cases[Ch].GetCompactPoseIndex(Bones)].GetTranslation();
                                const double X1 = FVector::DotProduct(P, U1RSH);
                                const double X2 = FVector::DotProduct(P, U2RSH);
                                if(X1 * X1 + X2 * X2 > 1e-8)
                                    ChAngDeg[Ch] = FMath::RadiansToDegrees(FMath::Atan2(X2, X1));
                            }
                        }
                        constexpr float GateAngDeg = -40.5f;
                        const float Target0 = FMath::UnwindDegrees(GateAngDeg - ChAngDeg[S5]);
                        const float LoopBeg = SingleCODLoopBegin(bSingleEmpty);
                        const float CloseBeg = SingleCODCloseBegin(SingleCount, bSingleEmpty);
                        float SpinDeg = 0.f;
                        if(Time < LoopBeg + .18f)
                        {
                            SpinDeg = Target0 * FMath::SmoothStep(LoopBeg - .14f, LoopBeg + .18f, Time);
                        }
                        else if(Time < CloseBeg)
                        {
                            SpinDeg = Target0;
                            for(int32 RIdx = 1; RIdx < C5; ++RIdx)
                            {
                                const float PrevStart = SingleCODRoundStart(SingleCount, RIdx - 1, bSingleEmpty);
                                const float PrevDur = SingleCODRoundDuration(SingleCount, RIdx - 1);
                                const float TRatch = PrevStart + .91f * PrevDur + .01f;
                                const float StepDeg = FMath::UnwindDegrees(ChAngDeg[S5 + RIdx] - ChAngDeg[S5 + RIdx - 1]);
                                SpinDeg -= StepDeg * FMath::SmoothStep(TRatch, TRatch + .15f, Time);
                            }
                        }
                        else
                        {
                            float FinalSpin = Target0;
                            for(int32 RIdx = 1; RIdx < C5; ++RIdx)
                                FinalSpin -= FMath::UnwindDegrees(ChAngDeg[S5 + RIdx] - ChAngDeg[S5 + RIdx - 1]);
                            const float RestMult = FMath::RoundToFloat(FinalSpin / 360.f) * 360.f;
                            const float URet = FMath::SmoothStep(CloseBeg + .04f, CloseBeg + .26f, Time);
                            SpinDeg = FMath::Lerp(FinalSpin, RestMult, URet);
                        }
                        Q = FQuat(BoreAxisRSH, FMath::DegreesToRadians(SpinDeg)).GetNormalized();
                    }
                    else
                    {
                        if(Q.W<0.)Q=Q*-1.;
                        // Six-to-five chamber spacing around true axis (angle * 1.2 avoids Slerp>1 clamp).
                        FVector Axis; float Angle = 0.f;
                        Q.ToAxisAndAngle(Axis, Angle);
                        Q = (Angle > 1e-5f) ? FQuat(Axis, Angle * (6.f / 5.f)).GetNormalized() : FQuat::Identity;
                    }
                }
                Fitted.SetRotation((Fitted.GetRotation()*Q).GetNormalized());
            }
            Output.Pose[Id]=Fitted;
        }
        FTransform LoaderTransport = FTransform::Identity;
        FVector SpeedCylShift = FVector::ZeroVector;
        if(Take==ETake::SingleCOD)
        {
            using namespace DanWesson715WeaponAssets;
            if(Extractor.IsValidToEvaluate(Bones))
            {
                const auto EId=Extractor.GetCompactPoseIndex(Bones);
                const double ExtSlide = FVector::DotProduct(OldExtDelta, BoreAxisRSH);
                Output.Pose[EId].AddToTranslation(BoreAxisRSH * (ExtSlide * 1.30));
            }
            if(Loader.IsValidToEvaluate(Bones))
                Output.Pose[Loader.GetCompactPoseIndex(Bones)].SetScale3D(FVector(0.0001f));
            const FTransform NewCylWorld = World(Output.Pose, Drum);
            SpeedCylShift = NewCylWorld.GetLocation() - OldCylWorld.GetLocation();
            const float TRelease = SingleCODCaseRelease(bSingleEmpty);
            const int32 S5 = FMath::Clamp(SingleStartLive, 0, 4);
            const int32 C5 = FMath::Clamp(SingleCount, 1, 5 - S5);
            // Active loading chamber (inside carry/insert window) AND continuous round chamber (zero pop between rounds!).
            int32 ActiveCh = INDEX_NONE;
            int32 RefCh = S5;
            for(int32 RIdx = 0; RIdx < C5; ++RIdx)
            {
                const float RStart = SingleCODRoundStart(SingleCount, RIdx, bSingleEmpty);
                const float TVis = SingleCODVisibleTime(SingleCount, RIdx, bSingleEmpty);
                const float TSeat = SingleCODSeatTime(SingleCount, RIdx, bSingleEmpty);
                if(Time >= RStart) RefCh = S5 + RIdx;
                if(Time >= TVis && Time < TSeat)
                {
                    ActiveCh = S5 + RIdx;
                    break;
                }
            }
            // Zero-roll coaxial transport: maps DW715 active gate chamber -> RSh-12 active 5-shot chamber
            // with minimal bore-tilt alignment (3-7 deg, NEVER 180-deg wrist twist!) and 100x-safe cm coordinates!
            FTransform OldSeatW = FTransform::Identity, NewSeatW = FTransform::Identity;
            FQuat QAlign = FQuat::Identity;
            if(Cases[RefCh].IsValidToEvaluate(Bones))
            {
                const auto RefCId = Cases[RefCh].GetCompactPoseIndex(Bones);
                OldSeatW = Rigid(Bones.GetRefPoseTransform(RefCId) * OldCylWorld);
                NewSeatW = Rigid(Neutral.Pose[RefCId] * NewCylWorld);
                const FVector OldBoreW = OldCylWorld.GetRotation().RotateVector(BoreAxisRSH).GetSafeNormal();
                const FVector NewBoreW = NewCylWorld.GetRotation().RotateVector(BoreAxisRSH).GetSafeNormal();
                QAlign = FQuat::FindBetweenNormals(OldBoreW, NewBoreW).GetNormalized();
                FVector ExtraBore = FVector::ZeroVector;
                if(ActiveCh != INDEX_NONE)
                {
                    const double GapAlong = FMath::Max(0., FVector::DotProduct(OldCaseWorld[ActiveCh].GetLocation() - OldSeatW.GetLocation(), OldBoreW));
                    ExtraBore = NewBoreW * (GapAlong * 0.30);
                }
                const FVector Shift = (NewSeatW.GetLocation() + ExtraBore) - QAlign.RotateVector(OldSeatW.GetLocation());
                LoaderTransport = FTransform(QAlign, Shift, FVector::OneVector);
            }
            for(int32 I=0;I<5;++I)
            {
                if(!Cases[I].IsValidToEvaluate(Bones))continue;
                const auto CId=Cases[I].GetCompactPoseIndex(Bones);
                if(I < S5)
                {
                    // Retained live 12.7mm round stays flush & gleaming in RSh-12 chamber!
                    FTransform C = Neutral.Pose[CId];
                    C.SetScale3D(OldCaseScale[I]);
                    Output.Pose[CId] = C;
                }
                else if(Time <= TRelease + .004f)
                {
                    // Spent 12.7x55mm RSh-12 casing slides 1.3x straight out along BoreAxisRSH -> handoff to URevolverCaseSubsystem!
                    const double SlideM = FVector::DotProduct(OldCaseDelta[I], BoreAxisRSH);
                    FTransform C = Neutral.Pose[CId];
                    C.AddToTranslation(BoreAxisRSH * (SlideM * 1.30));
                    C.SetScale3D(OldCaseScale[I]);
                    Output.Pose[CId] = C;
                }
                else if(I == ActiveCh)
                {
                    // Active pinched 12.7x55mm cartridge transported coaxially with hand_l into RSh-12 chamber (0.0 mm seat error)!
                    const FVector NewPos = LoaderTransport.TransformPosition(OldCaseWorld[I].GetLocation());
                    const FQuat FunnelRel = (OldCaseWorld[I].GetRotation() * OldSeatW.GetRotation().Inverse()).GetNormalized();
                    const FQuat NewRot = (QAlign * FunnelRel * QAlign.Inverse() * NewSeatW.GetRotation()).GetNormalized();
                    const FTransform NewCaseW(NewRot, NewPos, FVector::OneVector);
                    FTransform LocalC = NewCaseW.GetRelativeTransform(NewCylWorld);
                    LocalC.SetScale3D(OldCaseScale[I]);
                    Output.Pose[CId] = LocalC;
                }
                else
                {
                    FTransform C = Neutral.Pose[CId];
                    C.SetScale3D(OldCaseScale[I]);
                    Output.Pose[CId] = C;
                }
                if(Rounds[I].IsValidToEvaluate(Bones))
                {
                    const auto RId=Rounds[I].GetCompactPoseIndex(Bones);
                    FTransform R = Neutral.Pose[RId];
                    R.SetScale3D(OldRoundScale[I]);
                    Output.Pose[RId] = R;
                }
            }
            if(Cases[5].IsValidToEvaluate(Bones)) Output.Pose[Cases[5].GetCompactPoseIndex(Bones)].SetScale3D(FVector::ZeroVector);
            if(Rounds[5].IsValidToEvaluate(Bones)) Output.Pose[Rounds[5].GetCompactPoseIndex(Bones)].SetScale3D(FVector::ZeroVector);
        }
        else if(Take==ETake::SpeedCOD)
        {
            if(Extractor.IsValidToEvaluate(Bones))
            {
                const auto EId=Extractor.GetCompactPoseIndex(Bones);
                const double ExtSlide = FVector::DotProduct(OldExtDelta, BoreAxisRSH);
                Output.Pose[EId].AddToTranslation(BoreAxisRSH * (ExtSlide * 1.30));
            }
            const FTransform NewCylWorld = World(Output.Pose, Drum);
            SpeedCylShift = NewCylWorld.GetLocation() - OldCylWorld.GetLocation();
            if(Loader.IsValidToEvaluate(Bones))
            {
                const auto LId = Loader.GetCompactPoseIndex(Bones);
                // Exact measured DW715 seated WPN_Loader vs RSh-12 5-pocket WPN_Loader in WPN_Cylinder frame (cm)
                // (independent of grip-profile idle loader parking across all 5 DA_RSH12_* profiles!).
                static const FTransform OldSeatInCyl(FQuat::Identity, FVector(-0.30030, -0.00001, 3.43450));
                static const FTransform NewSeatInCyl(FQuat::Identity, FVector(-0.44358, -0.00001, 5.07026));
                const FTransform OldSeatW = OldSeatInCyl * Rigid(OldCylWorld);
                const FTransform NewSeatW = NewSeatInCyl * Rigid(NewCylWorld);
                const FTransform RigidGun = Rigid(OldGunWorld);
                if(Time <= 2.26f || !bHasFrozenTransport)
                {
                    LoaderTransport = OldSeatW.Inverse() * NewSeatW;
                    FrozenTransportInGun = RigidGun * LoaderTransport * RigidGun.Inverse();
                    bHasFrozenTransport = true;
                }
                else
                {
                    // Freeze transport in gun space once rounds release so withdrawing empty 5-pocket loader ignores closing crane.
                    LoaderTransport = RigidGun.Inverse() * FrozenTransportInGun * RigidGun;
                }
                const FTransform NewLdrWorld = Rigid(OldLdrWorld) * LoaderTransport;
                FTransform LocalLdr = NewLdrWorld.GetRelativeTransform(OldGunWorld);
                LocalLdr.SetScale3D(OldLdrLocalScale);
                Output.Pose[LId] = LocalLdr;

                // Five RSh-12 12.7x55mm chambers: 1.3x straight bore eject before 0.96s; rigid 5-round pack on [1.35..2.1667s]; flush seated after.
                for(int32 I=0;I<5;++I)
                {
                    if(!Cases[I].IsValidToEvaluate(Bones))continue;
                    const auto CId=Cases[I].GetCompactPoseIndex(Bones);
                    if(Time < 0.96f)
                    {
                        const double SlideM = FVector::DotProduct(OldCaseDelta[I], BoreAxisRSH);
                        FTransform C = Neutral.Pose[CId];
                        C.AddToTranslation(BoreAxisRSH * (SlideM * 1.30));
                        C.SetScale3D(OldCaseScale[I]);
                        Output.Pose[CId] = C;
                    }
                    else if(Time >= 1.35f && Time < 2.1667f)
                    {
                        const FTransform CaseInCylRSH = Rigid(World(Neutral.Pose, CId)).GetRelativeTransform(Rigid(World(Neutral.Pose, Drum)));
                        const FTransform CaseW = (CaseInCylRSH * NewSeatInCyl.Inverse()) * NewLdrWorld;
                        FTransform LocalC = CaseW.GetRelativeTransform(NewCylWorld);
                        LocalC.SetScale3D(OldCaseScale[I]);
                        Output.Pose[CId] = LocalC;
                    }
                    else
                    {
                        FTransform C = Neutral.Pose[CId];
                        C.SetScale3D(OldCaseScale[I]);
                        Output.Pose[CId] = C;
                    }
                    if(Rounds[I].IsValidToEvaluate(Bones))
                    {
                        const auto RId=Rounds[I].GetCompactPoseIndex(Bones);
                        FTransform R = Neutral.Pose[RId];
                        R.SetScale3D(OldRoundScale[I]);
                        Output.Pose[RId] = R;
                    }
                }
                if(Cases[5].IsValidToEvaluate(Bones)) Output.Pose[Cases[5].GetCompactPoseIndex(Bones)].SetScale3D(FVector::ZeroVector);
                if(Rounds[5].IsValidToEvaluate(Bones)) Output.Pose[Rounds[5].GetCompactPoseIndex(Bones)].SetScale3D(FVector::ZeroVector);
            }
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
        if(Take==ETake::ForegripDraw)
        {
            // Preserve 100% of authored 180 Hz COD gun motion (WPN_root) while anchoring
            // mechanism, hands, fingers, clavicle/elbow flexion plane, and forearm twist
            // directly onto whichever of the 5 RSh-12 foregrip profiles is active.
            for(const auto Id:Mechanism) Output.Pose[Id]=Neutral.Pose[Id];
            if(Loader.IsValidToEvaluate(Bones))
                Output.Pose[Loader.GetCompactPoseIndex(Bones)].SetScale3D(FVector(0.0001f));

            const FTransform Gun=World(Output.Pose,G), IdleGun=World(Neutral.Pose,G);

            auto OrthoFrame = [](const FVector& Dir, const FVector& Normal) -> FQuat
            {
                const FVector X = Dir.GetSafeNormal();
                FVector Y = Normal - X * FVector::DotProduct(Normal, X);
                if (Y.SizeSquared() < 1e-10)
                {
                    const FVector Fallback = FMath::Abs(X.Z) < 0.9 ? FVector::UpVector : FVector::ForwardVector;
                    Y = Fallback - X * FVector::DotProduct(Fallback, X);
                }
                Y.Normalize();
                const FVector Z = FVector::CrossProduct(X, Y).GetSafeNormal();
                FMatrix M = FMatrix::Identity;
                M.SetAxes(&X, &Y, &Z);
                return M.ToQuat().GetNormalized();
            };

            auto FitArmFromNeutral = [&](const FBoneReference& HandRef, const FBoneReference LowerTw[2], const FBoneReference UpperTw[2], const FTransform& TargetHand)
            {
                const auto HandId = HandRef.GetCompactPoseIndex(Bones);
                const auto LoId = Bones.GetParentBoneIndex(HandId);
                if (!LoId.IsValid()) return;
                const auto UpId = Bones.GetParentBoneIndex(LoId);
                if (!UpId.IsValid()) return;
                const auto ClavId = Bones.GetParentBoneIndex(UpId);
                if (!ClavId.IsValid()) return;
                const auto ClavParentId = Bones.GetParentBoneIndex(ClavId);

                const FTransform NClav = World(Neutral.Pose, ClavId);
                const FTransform NUp = World(Neutral.Pose, UpId);
                const FTransform NLo = World(Neutral.Pose, LoId);
                const FTransform NHand = World(Neutral.Pose, HandId);

                const FVector Sh0 = NUp.GetLocation();
                const FVector El0 = NLo.GetLocation();
                const FVector W0 = NHand.GetLocation();
                const FVector Upper0 = El0 - Sh0;
                const FVector Lower0 = W0 - El0;
                const double L1 = Upper0.Size();
                const double L2 = Lower0.Size();
                if (L1 < 1.0 || L2 < 1.0) return;

                const FVector Wrist = TargetHand.GetLocation();
                const FVector DW = Wrist - W0;
                const FVector ShDelta(
                    FMath::Clamp(DW.X * 0.16, -5.0, 5.0),
                    FMath::Clamp(DW.Y * 0.16, -5.0, 5.0),
                    FMath::Clamp(DW.Z * 0.24, -9.5, 2.5));
                const FVector ShBase = Sh0 + ShDelta;

                const FVector VSW = Wrist - ShBase;
                const double Dist = VSW.Size();
                const double OrigSpan = (W0 - Sh0).Size();
                const double MaxSpan = FMath::Max((L1 + L2) * 0.96, FMath::Min((L1 + L2) * 0.999, OrigSpan));
                const double MinSpan = FMath::Abs(L1 - L2) + 0.35;
                const double Span = FMath::Clamp(Dist, MinSpan, MaxSpan);
                const FVector OrigAxis = (W0 - Sh0).GetSafeNormal();
                const FVector Axis = Dist > 1e-4 ? (VSW / Dist) : OrigAxis;
                const FVector ShFinal = Wrist - Axis * Span;

                const double Along = (L1 * L1 - L2 * L2 + Span * Span) / (2.0 * Span);
                const double Perp = FMath::Sqrt(FMath::Max(0.0, L1 * L1 - Along * Along));

                FVector RefPole = Upper0 - OrigAxis * FVector::DotProduct(Upper0, OrigAxis);
                if (RefPole.SizeSquared() < 1e-10) RefPole = FVector(0.0, 0.0, -1.0);
                RefPole.Normalize();
                const FQuat QAxis = FQuat::FindBetweenNormals(OrigAxis, Axis);
                FVector Pole = QAxis.RotateVector(RefPole);
                Pole = (Pole - Axis * FVector::DotProduct(Pole, Axis)).GetSafeNormal();
                if (Pole.SizeSquared() < 1e-10) Pole = RefPole;

                const FVector ElNew = ShFinal + Axis * Along + Pole * Perp;
                const FVector UpperNew = ElNew - ShFinal;
                const FVector LowerNew = Wrist - ElNew;

                const FVector Normal0 = FVector::CrossProduct(Upper0, Lower0);
                const FVector NormalNew = FVector::CrossProduct(UpperNew, LowerNew);
                FQuat QUpRot, QLoRot;
                if (Normal0.SizeSquared() < 1e-8 || NormalNew.SizeSquared() < 1e-8)
                {
                    QUpRot = FQuat::FindBetweenNormals(Upper0.GetSafeNormal(), UpperNew.GetSafeNormal());
                    QLoRot = FQuat::FindBetweenNormals(Lower0.GetSafeNormal(), LowerNew.GetSafeNormal());
                }
                else
                {
                    QUpRot = (OrthoFrame(UpperNew, NormalNew) * OrthoFrame(Upper0, Normal0).Inverse()).GetNormalized();
                    QLoRot = (OrthoFrame(LowerNew, NormalNew) * OrthoFrame(Lower0, Normal0).Inverse()).GetNormalized();
                }

                FTransform ClavW = NClav;
                ClavW.SetLocation(NClav.GetLocation() + (ShFinal - Sh0));
                const FTransform UpW((QUpRot * NUp.GetRotation()).GetNormalized(), ShFinal, NUp.GetScale3D());
                const FTransform LoW((QLoRot * NLo.GetRotation()).GetNormalized(), ElNew, NLo.GetScale3D());
                const FTransform HandW(TargetHand.GetRotation().GetNormalized(), Wrist, NHand.GetScale3D());

                const FTransform ClavParentW = ClavParentId.IsValid() ? World(Output.Pose, ClavParentId) : FTransform::Identity;
                Output.Pose[ClavId] = ClavW.GetRelativeTransform(ClavParentW);
                Output.Pose[UpId] = UpW.GetRelativeTransform(ClavW);
                Output.Pose[LoId] = LoW.GetRelativeTransform(UpW);
                Output.Pose[HandId] = HandW.GetRelativeTransform(LoW);
                for (const auto Id : {ClavId, UpId, LoId, HandId}) Output.Pose[Id].NormalizeRotation();

                for (int32 TIdx = 0; TIdx < 2; ++TIdx)
                {
                    if (UpperTw[TIdx].IsValidToEvaluate(Bones))
                    {
                        const auto TId = UpperTw[TIdx].GetCompactPoseIndex(Bones);
                        Output.Pose[TId] = Neutral.Pose[TId];
                    }
                }

                // Redistribute incremental forearm roll delta across lowerarm_twist_01 (95%) & 02 (55%).
                // Converges to exact 0.000 deg relative to Neutral.Pose at idle!
                const FVector LowerAxis = LowerNew.GetSafeNormal();
                const FQuat ExpectedHandQ = (LoW.GetRotation() * NLo.GetRotation().Inverse() * NHand.GetRotation()).GetNormalized();
                FQuat DiffQ = (HandW.GetRotation() * ExpectedHandQ.Inverse()).GetNormalized();
                if (DiffQ.W < 0.0) DiffQ = DiffQ * -1.0;
                const double SinHalf = FVector::DotProduct(FVector(DiffQ.X, DiffQ.Y, DiffQ.Z), LowerAxis);
                const double TwistRad = FMath::UnwindRadians(2.0 * FMath::Atan2(SinHalf, DiffQ.W));
                static constexpr double TwistShares[2] = { 0.95, 0.55 };
                for (int32 TIdx = 0; TIdx < 2; ++TIdx)
                {
                    if (!LowerTw[TIdx].IsValidToEvaluate(Bones)) continue;
                    const auto TId = LowerTw[TIdx].GetCompactPoseIndex(Bones);
                    const FTransform CarriedW = Neutral.Pose[TId] * LoW;
                    const FQuat TwQ = (FQuat(LowerAxis, TwistRad * TwistShares[TIdx]) * CarriedW.GetRotation()).GetNormalized();
                    const FTransform TwW(TwQ, CarriedW.GetLocation(), CarriedW.GetScale3D());
                    Output.Pose[TId] = TwW.GetRelativeTransform(LoW);
                    Output.Pose[TId].NormalizeRotation();
                }
            };

            // Right hand rigidly anchored to RSh-12 rear grip; index curls from frame-discipline into trigger rest.
            const auto RightId = Right.GetCompactPoseIndex(Bones);
            const FTransform HandRTarget = World(Neutral.Pose, RightId).GetRelativeTransform(IdleGun) * Gun;
            FitArmFromNeutral(Right, LowerTwistR, UpperTwistR, HandRTarget);
            for (const auto Id : GraspR) Output.Pose[Id] = Neutral.Pose[Id];
            const float IdxCurl = FMath::SmoothStep(0.285f, 0.430f, Time);
            for (const auto Id : IndexR)
            {
                Output.Pose[Id].SetRotation(
                    FQuat::Slerp(Output.Pose[Id].GetRotation(), Neutral.Pose[Id].GetRotation(), IdxCurl).GetNormalized());
            }

            // Left hand: coordinate-invariant relative reversed-holster trajectory transported onto whichever
            // of the 5 RSh-12 foregrips is active (using unskinned ik_hand_l = ExpectedDonorL in base clip).
            const auto LeftId = Left.GetCompactPoseIndex(Bones);
            const FTransform SeatedL = World(Neutral.Pose, LeftId).GetRelativeTransform(IdleGun) * Gun;
            FVector PosOffW = FVector::ZeroVector;
            FQuat RotSoftW = FQuat::Identity;
            if (IKLeft.IsValidToEvaluate(Bones))
            {
                const FTransform RawL = World(Output.Pose, LeftId);
                const FTransform ExpL = World(Output.Pose, IKLeft.GetCompactPoseIndex(Bones));
                PosOffW = RawL.GetLocation() - ExpL.GetLocation();
                FQuat RotDeltaW = (RawL.GetRotation() * ExpL.GetRotation().Inverse()).GetNormalized();
                if (RotDeltaW.W < 0.0) RotDeltaW = RotDeltaW * -1.0;
                RotSoftW = FQuat::Slerp(FQuat::Identity, RotDeltaW, 0.42f).GetNormalized();
            }
            constexpr float CatchT = 0.345f;
            const float AppU = FMath::SmoothStep(0.160f, CatchT, Time);
            const float BowOut = FMath::Sin(PI * AppU) * (1.f - 0.20f * AppU);
            float CatchPress = 0.f;
            const float DtCatch = Time - CatchT;
            if (DtCatch > 0.f && DtCatch < 0.125f)
            {
                const float Rise = FMath::SmoothStep(0.f, 0.010f, DtCatch);
                const float Taper = 1.f - FMath::SmoothStep(0.06875f, 0.125f, DtCatch);
                CatchPress = 0.22f * Rise * Taper * FMath::Exp(-24.f * DtCatch) * FMath::Sin(2.f * PI * 14.f * DtCatch);
            }
            // UE component gun space (+X=left, +Y=forward/muzzle, +Z=up):
            // gentle +2.2 cm left outward bow during approach clears vertical/canted/prism/angled HRX-8M shafts.
            const FVector LocalExtra = FVector(2.2, -0.4, -0.8) * BowOut + FVector(-0.18, 0.10, 0.24) * CatchPress;
            const FVector TargetLPos = SeatedL.GetLocation() + PosOffW + Gun.GetRotation().RotateVector(LocalExtra);
            const FQuat TargetLRot = (RotSoftW * SeatedL.GetRotation()).GetNormalized();
            FitArmFromNeutral(Left, LowerTwistL, UpperTwistL, FTransform(TargetLRot, TargetLPos, FVector::OneVector));

            // Left fingers open 32% during reversed-holster sweep, wrapping cleanly onto active foregrip across 0.265..0.355 s.
            const float LClose = FMath::SmoothStep(0.265f, 0.355f, Time);
            for (const auto Id : GraspL)
            {
                const FQuat SeatQ = Neutral.Pose[Id].GetRotation();
                const FQuat OpenQ = FQuat::Slerp(SeatQ, Bones.GetRefPoseTransform(Id).GetRotation(), 0.32f).GetNormalized();
                Output.Pose[Id] = Neutral.Pose[Id];
                Output.Pose[Id].SetRotation(FQuat::Slerp(OpenQ, SeatQ, LClose).GetNormalized());
            }
            return;
        }
        const FTransform Gun=World(Output.Pose,G),IdleGun=World(Neutral.Pose,G);
        const auto SolveHandToTarget=[&](const FBoneReference& HandRef,const FTransform& Target)
        {
            const auto HandId=HandRef.GetCompactPoseIndex(Bones),Lo=Bones.GetParentBoneIndex(HandId);
            if(!Lo.IsValid())return;
            const auto Up=Bones.GetParentBoneIndex(Lo);
            if(!Up.IsValid())return;
            const auto Clav=Bones.GetParentBoneIndex(Up);
            if(!Clav.IsValid())return;
            auto Arm=World(Output.Pose,Up),Fore=World(Output.Pose,Lo),Wrist=World(Output.Pose,HandId);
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
        const auto FitHand=[&](const FBoneReference& HandRef,float Weight)
        {
            if(Weight<=UE_SMALL_NUMBER)return;
            const auto HandId=HandRef.GetCompactPoseIndex(Bones);
            const FTransform Wrist=World(Output.Pose,HandId);
            const FTransform Grip=World(Neutral.Pose,HandId).GetRelativeTransform(IdleGun)*Gun;
            FTransform Target;Target.Blend(Wrist,Grip,Weight);
            SolveHandToTarget(HandRef,Target);
        };
        const float RightW=RightWeight();
        const float Support=SupportWeight();
        FitHand(Right,RightW);
        if(Take==ETake::SpeedCOD || Take==ETake::SingleCOD)
        {
            const auto LHandId = Left.GetCompactPoseIndex(Bones);
            const FTransform WristL = World(Output.Pose, LHandId);
            float CarryW = 0.f, EjectW = 0.f;
            if(Take==ETake::SpeedCOD)
            {
                CarryW = FMath::SmoothStep(1.24f, 1.38f, Time) * (1.f - FMath::SmoothStep(2.58f, 2.78f, Time));
                EjectW = FMath::SmoothStep(0.24f, 0.48f, Time) * (1.f - FMath::SmoothStep(0.95f, 1.24f, Time));
            }
            else
            {
                using namespace DanWesson715WeaponAssets;
                const float LoopBeg = SingleCODLoopBegin(bSingleEmpty);
                const float CloseBeg = SingleCODCloseBegin(SingleCount, bSingleEmpty);
                CarryW = FMath::SmoothStep(LoopBeg, LoopBeg + .18f, Time) * (1.f - FMath::SmoothStep(CloseBeg, CloseBeg + .18f, Time));
                EjectW = FMath::SmoothStep(0.20f, 0.42f, Time) * (1.f - FMath::SmoothStep(LoopBeg - .06f, LoopBeg + .14f, Time));
            }
            if(Support > UE_SMALL_NUMBER)
            {
                FitHand(Left, Support);
            }
            else if(CarryW > UE_SMALL_NUMBER)
            {
                const FTransform Carried = Rigid(WristL) * LoaderTransport;
                FTransform Target; Target.Blend(Rigid(WristL), Carried, CarryW);
                SolveHandToTarget(Left, Target);
            }
            else if(EjectW > UE_SMALL_NUMBER)
            {
                FTransform Shifted = Rigid(WristL);
                Shifted.AddToTranslation(SpeedCylShift * EjectW);
                SolveHandToTarget(Left, Shifted);
            }
        }
        else FitHand(Left,Support);
        for(auto Id:GraspR)
            Output.Pose[Id].SetRotation(FQuat::Slerp(Output.Pose[Id].GetRotation(),Neutral.Pose[Id].GetRotation(),RightW).GetNormalized());
        for(auto Id:GraspL)
            Output.Pose[Id].SetRotation(FQuat::Slerp(Output.Pose[Id].GetRotation(),Neutral.Pose[Id].GetRotation(),Support).GetNormalized());
        // Keep the recorded index release/trigger pull, then relax the three joints into
        // the equipped grip before the whole action yields to the base pose.
        const float Curl=Take==ETake::Melee ? FMath::SmoothStep(.91f,1.21f,Time) :
            Take==ETake::Draw ? FMath::SmoothStep(.41f,.69f,Time) :
            Take==ETake::First ? FMath::SmoothStep(.96f,1.28f,Time) :
            Take==ETake::Fire ? FMath::SmoothStep(.65f,.95f,Time) :
            (Take==ETake::Inspect || Take==ETake::InspectEmpty) ? RightW :
            (Take==ETake::FullTwoHand || Take==ETake::BaseBlended || Take==ETake::SpeedCOD || Take==ETake::SingleCOD) ? 1.f :
            1.f-FMath::SmoothStep(0.f,.09f,Time);
        for(auto Id:IndexR)
            Output.Pose[Id].SetRotation(FQuat::Slerp(Output.Pose[Id].GetRotation(),Neutral.Pose[Id].GetRotation(),Curl).GetNormalized());
    }
};
