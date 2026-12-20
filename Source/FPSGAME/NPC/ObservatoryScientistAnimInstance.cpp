#include "ObservatoryScientistAnimInstance.h"
#include "ResidentGaze.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "TwoBoneIK.h"
#include "GameFramework/GameStateBase.h"
#include "Engine/World.h"

namespace ObservatoryScientistTurn
{
struct FFootstep
{
    float Angle = 0.f;
    float Lift = 0.f;

    void Swing(float Time, float Begin, float End, float From, float To)
    {
        const float T = FMath::Clamp((Time - Begin) / (End - Begin), 0.f, 1.f);
        Angle = FMath::Lerp(From, To, FMath::SmoothStep(0.f, 1.f, T));
        Lift = FMath::Square(FMath::Sin(PI * T)) * FMath::GetMappedRangeValueClamped(
            FVector2D(0., 90.), FVector2D(0., 7.), FMath::Abs(To - From));
    }
};
}

struct FObservatoryScientistAnimProxy final : public FAnimInstanceProxy
{
    explicit FObservatoryScientistAnimProxy(UObservatoryScientistAnimInstance* InInstance)
        : FAnimInstanceProxy(InInstance)
    {
    }

    static constexpr int32 StateCount = static_cast<int32>(EScientistResearchAnim::Rest);
    static constexpr float RestMeshYaw = -90.f;
    static constexpr float CrossfadeSeconds = 0.42f;

    UAnimSequence* Clips[StateCount] = {};
    EScientistResearchAnim ActiveAnim = EScientistResearchAnim::StandingIdle;
    EScientistResearchAnim PrevAnim = EScientistResearchAnim::StandingIdle;
    EScientistResearchAnim DesiredAnim = EScientistResearchAnim::StandingIdle;
    uint8 ActiveSeq = 0;
    uint8 DesiredSeq = 0;
    float SyncedSeconds = -1.f;
    float SeatFraction = 0.f;
    bool bStair = false;
    FVector StairOffset = FVector::ZeroVector;
    FQuat StairYaw = FQuat::Identity;
    float StairPhase = 0.f;
    bool bAscending = false;
    double LandingDelta[2] = {};

    // R6 preserves the R5 four-step timing in the moving tangent frame of flight B.
    // Preserve their ankle roll and torso motion. Only compensate the difference
    // between the swept capsule (discrete tread tops) and the smooth helical path.
    void SampleStairs(const USkeletalMeshComponent& Body)
    {
        const FVector Base(-17520,39815,7023);
        const FVector Delta=Body.GetComponentLocation()-Base;
        if(Delta.Z < -4. || Delta.Z>464. || FMath::Abs(Delta.Size2D()-92.)>15.) return;
        // Flight B spans 289..611 degrees. Place atan2's seam on the flat
        // landing at 270, outside every tread (including steps 21..26).
        const double Degrees=450.+FMath::UnwindDegrees(
            FMath::RadiansToDegrees(FMath::Atan2(Delta.Y,Delta.X))-90.);
        constexpr double Rise=460./26.;
        const double Index=(Degrees-295.)/(310./26.)+.5;
        if(Index<-.48 || Index>26.55) return;
        const FVector Radial=Delta.GetSafeNormal2D();
        const FVector Tangent(-Radial.Y,Radial.X,0.);
        const double Heading=FVector::DotProduct(Body.GetRightVector(),Tangent);
        if(FMath::Abs(Heading)<.6) return;
        bStair=true;
        bAscending=Heading>=0.;
        const double Sign=bAscending ? 1. : -1.;
        const double Progress=Sign*Index;
        StairPhase=FMath::Frac(32.+Progress*.25);
        const FVector Center=Base+92.*Radial+FVector(0,0,FMath::Clamp(Index,0.,26.)*Rise);
        StairOffset=Body.GetComponentTransform().InverseTransformPosition(Center);
        const double Angle=FMath::FindDeltaAngleDegrees(Body.GetRightVector().Rotation().Yaw,(Sign*Tangent).Rotation().Yaw);
        StairYaw=FQuat(FVector::UpVector,FMath::DegreesToRadians(Angle));

        // The first and last strides share a foot with a flat landing.
        auto Level=[](double I) { return FMath::Clamp(I,0.,26.)-I; };
        for(int32 I=0; I<2; ++I)
        {
            const double Start=2.*FMath::FloorToInt((Progress-I+.55)*.5)+I;
            const double U=FMath::SmoothStep(.55,1.45,Progress-Start);
            LandingDelta[I]=Rise*(FMath::Lerp(Level(Sign*Start),Level(Sign*(Start+2.)),U)-Level(Index));
        }
    }
    float ActiveTime = 0.f;
    float PrevTime = 0.f;
    float BlendAlpha = 1.f;
    bool bSnapImmediate = false;
    bool bInConversation = false;
    bool bWasInConversation = false;

    float TurnStartYaw = RestMeshYaw;
    float TurnAngle = 0.f;
    float TurnElapsed = 0.f;
    float TurnDuration = 0.f;
    float TurnBodyTravel = 0.f;
    ObservatoryScientistTurn::FFootstep Step[2];
    FResidentGaze Gaze;

    UAnimSequence* ResolveClip(EScientistResearchAnim Anim) const
    {
        const int32 Idx = static_cast<int32>(Anim);
        if (Idx >= 0 && Idx < StateCount && Clips[Idx])
        {
            return Clips[Idx];
        }
        return Clips[static_cast<int32>(EScientistResearchAnim::StandingIdle)];
    }

    void AdvanceTurnFrame(USkeletalMeshComponent& Body, const APlayerController* Viewer, float DeltaSeconds)
    {
        if (TurnDuration <= 0.f)
        {
            float Goal = RestMeshYaw;
            bool bWantTurn = false;

            const APawn* Pawn = Viewer && Viewer->IsLocalController() && Viewer->GetWorld() == Body.GetWorld()
                ? Viewer->GetPawn() : nullptr;
            if (Pawn && Body.GetOwner())
            {
                const FVector Towards = Pawn->GetActorLocation() - Body.GetComponentLocation();
                if (Towards.SizeSquared2D() > UE_KINDA_SMALL_NUMBER)
                {
                    const FVector ParentDir = Body.GetAttachParent()
                        ? Body.GetAttachParent()->GetSocketTransform(Body.GetAttachSocketName()).InverseTransformVectorNoScale(Towards)
                        : Towards;
                    Goal = ParentDir.Rotation().Yaw - 90.f;
                    bWantTurn = true;
                }
            }
            else if (bWasInConversation || FMath::Abs(FMath::FindDeltaAngleDegrees(Body.GetRelativeRotation().Yaw, RestMeshYaw)) > 3.f)
            {
                // Smoothly turn back to the 2F study desk/room orientation after conversation ends.
                Goal = RestMeshYaw;
                bWantTurn = true;
            }

            if (!bWantTurn) return;

            TurnStartYaw = Body.GetRelativeRotation().Yaw;
            TurnAngle = FMath::FindDeltaAngleDegrees(TurnStartYaw, Goal);
            if (FMath::Abs(TurnAngle) < 3.f) return;

            TurnDuration = FMath::GetMappedRangeValueClamped(FVector2D(0., 180.), FVector2D(0.18, 0.48), FMath::Abs(TurnAngle));
            TurnElapsed = 0.f;
        }

        TurnElapsed += FMath::Max(DeltaSeconds, 0.f);
        const float T = FMath::Min(TurnElapsed / TurnDuration, 1.f);
        TurnBodyTravel = TurnAngle * FMath::SmoothStep(0.f, 1.f, T);
        Body.SetRelativeRotation(FRotator(0., TurnStartYaw + TurnBodyTravel, 0.));
        if (T >= 1.f)
        {
            TurnDuration = 0.f;
            return;
        }

        const int32 Lead = TurnAngle > 0.f ? 0 : 1;
        if (FMath::Abs(TurnAngle) > 88.f)
        {
            if (T < 0.5f) Step[Lead].Swing(T, 0.f, 0.30f, 0.f, TurnAngle * 0.5f);
            else Step[Lead].Swing(T, 0.70f, 1.f, TurnAngle * 0.5f, TurnAngle);
            Step[1 - Lead].Swing(T, 0.30f, 0.70f, 0.f, TurnAngle);
        }
        else
        {
            Step[Lead].Swing(T, 0.f, 0.5f, 0.f, TurnAngle);
            Step[1 - Lead].Swing(T, 0.5f, 1.f, 0.f, TurnAngle);
        }
    }

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
        auto* Owner = Cast<UObservatoryScientistAnimInstance>(InAnimInstance);
        if (!Owner) return;

        Clips[static_cast<int32>(EScientistResearchAnim::StandingIdle)] = Owner->IdleClip;
        Clips[static_cast<int32>(EScientistResearchAnim::StudyNotes)] = Owner->StudyNotesClip;
        Clips[static_cast<int32>(EScientistResearchAnim::WriteCalc)] = Owner->WriteCalcClip;
        Clips[static_cast<int32>(EScientistResearchAnim::PonderChin)] = Owner->PonderChinClip;
        Clips[static_cast<int32>(EScientistResearchAnim::InspectAstrolabe)] = Owner->InspectAstrolabeClip;
        Clips[static_cast<int32>(EScientistResearchAnim::Walk)] = Owner->WalkClip;
        Clips[static_cast<int32>(EScientistResearchAnim::SeatedWork)] = Owner->SeatedWorkClip;

        Clips[static_cast<int32>(EScientistResearchAnim::SitDown)] = Owner->SitDownClip;
        Clips[static_cast<int32>(EScientistResearchAnim::StandUp)] = Owner->StandUpClip;
        Clips[static_cast<int32>(EScientistResearchAnim::Ascend)] = Owner->AscendClip;
        Clips[static_cast<int32>(EScientistResearchAnim::Descend)] = Owner->DescendClip;
        const bool Fixed = Owner->TargetAnim>=EScientistResearchAnim::Walk;
        const APlayerController* Viewer = Fixed ? nullptr : Owner->ConversationPlayer.Get();
        bWasInConversation = bInConversation;
        bInConversation = (Viewer != nullptr);

        if (USkeletalMeshComponent* Body = Owner->GetSkelMeshComponent())
        {
            bStair=false;
            if(Owner->AscendClip && Owner->DescendClip && (Owner->TargetAnim==EScientistResearchAnim::Walk || Owner->TargetAnim==EScientistResearchAnim::StandingIdle))
                SampleStairs(*Body);
            // On a tread keep both planted contacts in the same frame for
            // every peer. A conversation must not pivot the body off the stair.
            if(bStair)
            {
                Viewer=nullptr;
                bInConversation=false;
            }
            SeatFraction=FMath::Clamp((Body->GetComponentLocation().Y-38865.)/75.,0.,1.);
            const AGameStateBase* GS=Body->GetWorld()->GetGameState();
            SyncedSeconds=GS && Owner->ClipStartTime>0. ? FMath::Max(0.,GS->GetServerWorldTimeSeconds()-Owner->ClipStartTime) : -1.;
            AdvanceTurnFrame(*Body, Viewer, DeltaSeconds);
            Gaze.UpdateTarget(*Body, Viewer, DeltaSeconds);
        }

        DesiredAnim = bInConversation ? EScientistResearchAnim::StandingIdle : Owner->TargetAnim;
        if (bStair)
            DesiredAnim=bAscending ? EScientistResearchAnim::Ascend : EScientistResearchAnim::Descend;
        DesiredSeq = Owner->TargetSeq;
        bSnapImmediate = Owner->bPendingImmediateSnap;
        Owner->bPendingImmediateSnap = false;
    }

    virtual void Update(float DeltaSeconds) override
    {
        const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
        if (bSnapImmediate)
        {
            PrevAnim = DesiredAnim;
            ActiveAnim = DesiredAnim;
            ActiveSeq = DesiredSeq;
            ActiveTime = 0.f;
            BlendAlpha = 1.f;
            bSnapImmediate = false;
        }
        else if (DesiredAnim != ActiveAnim || (!bInConversation && DesiredSeq != ActiveSeq))
        {
            const bool bSameResolvedClip = (ResolveClip(DesiredAnim) == ResolveClip(ActiveAnim));
            ActiveSeq = DesiredSeq;
            if (!bSameResolvedClip)
            {
                PrevAnim = ActiveAnim;
                PrevTime = ActiveTime;
                ActiveAnim = DesiredAnim;
                ActiveTime = 0.f;
                BlendAlpha = 0.f;
            }
            else
            {
                ActiveAnim = DesiredAnim;
            }
        }

        auto AdvanceClip = [&](EScientistResearchAnim Anim, float& InOutTime)
        {
            if (UAnimSequence* Clip = ResolveClip(Anim))
            {
                const float Len = FMath::Max(Clip->GetPlayLength(), SMALL_NUMBER);
                if(Anim==EScientistResearchAnim::Ascend || Anim==EScientistResearchAnim::Descend)
                {
                    if(Anim==ActiveAnim) InOutTime=Len*StairPhase;
                    return;
                }
                if(Anim==EScientistResearchAnim::SitDown || Anim==EScientistResearchAnim::StandUp)
                {
                    if(Anim==ActiveAnim) InOutTime=Len*(Anim==EScientistResearchAnim::SitDown ? SeatFraction : 1.f-SeatFraction);
                    return;
                }
                const float Rate=Anim==EScientistResearchAnim::Walk ? 105.f/96.f : 1.f;
                InOutTime=FMath::Fmod(Anim==ActiveAnim && !bInConversation && SyncedSeconds>=0.f ?
                    SyncedSeconds*Rate : InOutTime+Dt*Rate,Len);
                if (InOutTime < 0.f) InOutTime += Len;
            }
        };

        AdvanceClip(ActiveAnim, ActiveTime);
        if (BlendAlpha < 1.f)
        {
            AdvanceClip(PrevAnim, PrevTime);
            const bool ShortBlend=ActiveAnim>=EScientistResearchAnim::SeatedWork || PrevAnim>=EScientistResearchAnim::SeatedWork;
            BlendAlpha = FMath::Min(1.f, BlendAlpha + Dt / (ShortBlend ? .14f : CrossfadeSeconds));
        }
    }

    void ApplyFootsteps(FPoseContext& Output)
    {
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        const auto Compact = [&Bones](FName Name)
        {
            const int32 Index = Bones.GetPoseBoneIndexForBoneName(Name);
            return Index == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index));
        };
        static const FName PelvisName(TEXT("pelvis")), RightFoot(TEXT("foot_r")), LeftFoot(TEXT("foot_l"));
        const FCompactPoseBoneIndex Pelvis = Compact(PelvisName);
        if (Pelvis == INDEX_NONE) return;
        if (bStair)
        {
            // No per-leg solver in the flight. The baked contact already includes
            // both pivot points, the curved inside/outside stride and weight shift.
            FCSPose<FCompactPose> Aligned;
            Aligned.InitPose(Output.Pose);
            FTransform Hips=Aligned.GetComponentSpaceTransform(Pelvis);
            const double W=FMath::SmoothStep(0.,1.,double(BlendAlpha));
            const FQuat Facing=FQuat::Slerp(FQuat::Identity,StairYaw,W);
            Hips.SetLocation(Facing.RotateVector(Hips.GetLocation())+StairOffset*W);
            Hips.SetRotation((Facing*Hips.GetRotation()).GetNormalized());
            TArray<FBoneTransform,TInlineAllocator<1>> Change;
            Change.Emplace(Pelvis,Hips);
            Aligned.LocalBlendCSBoneTransforms(Change,1.f);
            FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Aligned,Output.Pose);
            if(FMath::Abs(LandingDelta[0])+FMath::Abs(LandingDelta[1])<.01) return;
        }
        const FCompactPoseBoneIndex Feet[] = { Compact(RightFoot), Compact(LeftFoot) };
        if (Feet[0] == INDEX_NONE || Feet[1] == INDEX_NONE) return;

        FCSPose<FCompactPose> Pose;
        Pose.InitPose(Output.Pose);
        FTransform Target[2];
        FVector KneeDirection[2];
        FCompactPoseBoneIndex Thigh[2], Calf[2];
        for (int32 I = 0; I < 2; ++I)
        {
            Calf[I] = Bones.GetParentBoneIndex(Feet[I]);
            if (Calf[I] == INDEX_NONE) return;
            Thigh[I] = Bones.GetParentBoneIndex(Calf[I]);
            if (Thigh[I] == INDEX_NONE) return;
            const FTransform& Ankle = Pose.GetComponentSpaceTransform(Feet[I]);
            const FVector Hip = Pose.GetComponentSpaceTransform(Thigh[I]).GetLocation();
            const FVector Knee = Pose.GetComponentSpaceTransform(Calf[I]).GetLocation();
            const FVector Axis = (Ankle.GetLocation() - Hip).GetSafeNormal();
            const float LocalYaw = bStair ? 0.f : Step[I].Angle - TurnBodyTravel;
            const FQuat FootTurn(FVector::UpVector, FMath::DegreesToRadians(LocalYaw));
            Target[I] = Ankle;
            Target[I].SetRotation((FootTurn * Ankle.GetRotation()).GetNormalized());
            Target[I].SetLocation(bStair ? Ankle.GetLocation()+FVector(0,0,LandingDelta[I]*BlendAlpha) : FootTurn.RotateVector(Ankle.GetLocation()) + FVector(0., 0., Step[I].Lift));
            FVector Bend = FVector::VectorPlaneProject(Knee - Hip, Axis);
            if (!Bend.Normalize()) Bend = FVector::RightVector;
            KneeDirection[I] = FQuat(FVector::UpVector, FMath::DegreesToRadians(0.4f * LocalYaw)).RotateVector(Bend);
        }

        const int32 Planted = Step[0].Lift > Step[1].Lift ? 1 : 0;
        const float Weight = bStair ? 0.f : FMath::Max(Step[0].Lift, Step[1].Lift) / 7.f;
        FTransform Hips = Pose.GetComponentSpaceTransform(Pelvis);
        const FVector ToSupport = (Target[Planted].GetLocation() - Hips.GetLocation()).GetSafeNormal2D();
        FVector Shift = Weight * (1.8f * ToSupport - FVector(0., 0., 1.0));
        for (int32 I = 0; I < 2; ++I)
        {
            const FVector H = Pose.GetComponentSpaceTransform(Thigh[I]).GetLocation();
            const FVector K = Pose.GetComponentSpaceTransform(Calf[I]).GetLocation();
            const FVector F = Pose.GetComponentSpaceTransform(Feet[I]).GetLocation();
            const double Reach = FMath::Max(FVector::Distance(H, F), 0.995 * (FVector::Distance(H, K) + FVector::Distance(K, F)));
            const FVector Span = H + Shift - Target[I].GetLocation();
            const double Height = FMath::Sqrt(FMath::Max(0., Reach * Reach - Span.SizeSquared2D()));
            Shift.Z -= FMath::Max(0., Span.Z - Height);
        }
        Hips.AddToTranslation(Shift);
        TArray<FBoneTransform, TInlineAllocator<1>> PelvicChange;
        PelvicChange.Emplace(Pelvis, Hips);
        Pose.LocalBlendCSBoneTransforms(PelvicChange, 1.f);
        for (int32 I = 0; I < 2; ++I)
        {
            FTransform Hip = Pose.GetComponentSpaceTransform(Thigh[I]);
            FTransform Knee = Pose.GetComponentSpaceTransform(Calf[I]);
            FTransform Ankle = Pose.GetComponentSpaceTransform(Feet[I]);
            const FVector Pole = Hip.GetLocation() + KneeDirection[I] * 80.;
            AnimationCore::SolveTwoBoneIK(Hip, Knee, Ankle, Pole, Target[I].GetLocation(), false, 1., 1.);
            Ankle.SetRotation(Target[I].GetRotation());
            TArray<FBoneTransform, TInlineAllocator<3>> Leg;
            Leg.Emplace(Thigh[I], Hip);
            Leg.Emplace(Calf[I], Knee);
            Leg.Emplace(Feet[I], Ankle);
            Pose.LocalBlendCSBoneTransforms(Leg, 1.f);
        }
        FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(Pose, Output.Pose);
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        UAnimSequence* CurClip = ResolveClip(ActiveAnim);
        if (!CurClip)
        {
            Output.ResetToRefPose();
            return true;
        }

        FAnimationPoseData CurData(Output);
        CurClip->GetAnimationPose(CurData, FAnimExtractContext(double(ActiveTime), false));

        if (BlendAlpha < 0.999f)
        {
            UAnimSequence* PrevClip = ResolveClip(PrevAnim);
            if (PrevClip && PrevClip != CurClip)
            {
                FCompactPose PrevPose;
                FBlendedCurve PrevCurve;
                UE::Anim::FStackAttributeContainer PrevAttrs;
                PrevPose.SetBoneContainer(&Output.Pose.GetBoneContainer());
                PrevCurve.InitFrom(Output.Curve);
                FAnimationPoseData PrevData(PrevPose, PrevCurve, PrevAttrs);
                PrevClip->GetAnimationPose(PrevData, FAnimExtractContext(double(PrevTime), false));

                const float SmoothAlpha = FMath::SmoothStep(0.f, 1.f, BlendAlpha);
                FCompactPose BlendedPose;
                FBlendedCurve BlendedCurve;
                UE::Anim::FStackAttributeContainer BlendedAttrs;
                BlendedPose.SetBoneContainer(&Output.Pose.GetBoneContainer());
                BlendedCurve.InitFrom(Output.Curve);
                FAnimationPoseData BlendedData(BlendedPose, BlendedCurve, BlendedAttrs);

                FAnimationRuntime::BlendTwoPosesTogether(CurData, PrevData, SmoothAlpha, BlendedData);
                Output.Pose.MoveBonesFrom(BlendedPose);
                Output.Curve.MoveFrom(BlendedCurve);
                Output.CustomAttributes.MoveFrom(BlendedAttrs);
            }
        }

        if (bStair || TurnDuration > 0.f)
        {
            ApplyFootsteps(Output);
        }
        Gaze.Apply(Output);
        return true;
    }
};

FAnimInstanceProxy* UObservatoryScientistAnimInstance::CreateAnimInstanceProxy()
{
    return new FObservatoryScientistAnimProxy(this);
}

void UObservatoryScientistAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
    delete InProxy;
}
