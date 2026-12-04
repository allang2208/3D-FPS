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

    static constexpr int32 StateCount = 5;
    static constexpr float RestMeshYaw = -90.f;
    static constexpr float CrossfadeSeconds = 0.42f;

    UAnimSequence* Clips[StateCount] = {};
    EScientistResearchAnim ActiveAnim = EScientistResearchAnim::StandingIdle;
    EScientistResearchAnim PrevAnim = EScientistResearchAnim::StandingIdle;
    EScientistResearchAnim DesiredAnim = EScientistResearchAnim::StandingIdle;
    uint8 ActiveSeq = 0;
    uint8 DesiredSeq = 0;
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

        const APlayerController* Viewer = Owner->ConversationPlayer.Get();
        bWasInConversation = bInConversation;
        bInConversation = (Viewer != nullptr);

        if (USkeletalMeshComponent* Body = Owner->GetSkelMeshComponent())
        {
            AdvanceTurnFrame(*Body, Viewer, DeltaSeconds);
            Gaze.UpdateTarget(*Body, Viewer, DeltaSeconds);
        }

        DesiredAnim = bInConversation ? EScientistResearchAnim::StandingIdle : Owner->TargetAnim;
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
                InOutTime = FMath::Fmod(InOutTime + Dt, Len);
                if (InOutTime < 0.f) InOutTime += Len;
            }
        };

        AdvanceClip(ActiveAnim, ActiveTime);
        if (BlendAlpha < 1.f)
        {
            AdvanceClip(PrevAnim, PrevTime);
            BlendAlpha = FMath::Min(1.f, BlendAlpha + Dt / CrossfadeSeconds);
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
        const FCompactPoseBoneIndex Feet[] = { Compact(RightFoot), Compact(LeftFoot) };
        if (Pelvis == INDEX_NONE || Feet[0] == INDEX_NONE || Feet[1] == INDEX_NONE) return;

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
            const float LocalYaw = Step[I].Angle - TurnBodyTravel;
            const FQuat FootTurn(FVector::UpVector, FMath::DegreesToRadians(LocalYaw));
            Target[I] = Ankle;
            Target[I].SetRotation((FootTurn * Ankle.GetRotation()).GetNormalized());
            Target[I].SetLocation(FootTurn.RotateVector(Ankle.GetLocation()) + FVector(0., 0., Step[I].Lift));
            FVector Bend = FVector::VectorPlaneProject(Knee - Hip, Axis);
            if (!Bend.Normalize()) Bend = FVector::RightVector;
            KneeDirection[I] = FQuat(FVector::UpVector, FMath::DegreesToRadians(0.4f * LocalYaw)).RotateVector(Bend);
        }

        const int32 Planted = Step[0].Lift > Step[1].Lift ? 1 : 0;
        const float Weight = FMath::Max(Step[0].Lift, Step[1].Lift) / 7.f;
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

        if (TurnDuration > 0.f)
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
