#include "WitchHutResearcherAnimInstance.h"
#include "../Characters/FPSBodyStrideTiming.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"

struct FResearcherAnimProxy final : public FAnimInstanceProxy
{
    explicit FResearcherAnimProxy(UResearcherAnimInstance* InInstance)
        : FAnimInstanceProxy(InInstance)
    {
    }

    static constexpr int32 StateCount = 12;

    UAnimSequence* Clips[StateCount] = {};
    FPSBodyAnimation::FStrideTiming WalkStride{nullptr};
    bool bStrideBuilt = false;

    EResearcherAnimState ActiveState = EResearcherAnimState::Idle;
    EResearcherAnimState PrevState = EResearcherAnimState::Idle;
    float ActiveTime = 0.f;
    float PrevTime = 0.f;
    float BlendAlpha = 1.f;
    float StrideCycles = 0.f;

    EResearcherAnimState DesiredState = EResearcherAnimState::Idle;
    float SpeedCmPerSec = 0.f;
    float RateScale = 1.f;
    float ExplicitTimeSec = -1.f;
    float OutNormalizedPhase = 0.f;
    bool bSnapImmediate = false;

    UAnimSequence* ResolveClip(EResearcherAnimState State) const
    {
        const int32 Idx = static_cast<int32>(State);
        if (Idx >= 0 && Idx < StateCount && Clips[Idx])
        {
            return Clips[Idx];
        }
        return Clips[static_cast<int32>(EResearcherAnimState::Idle)];
    }

    static bool IsLocomotionState(EResearcherAnimState State)
    {
        return State == EResearcherAnimState::Walk;
    }

    static bool IsWorkState(EResearcherAnimState State)
    {
        return State == EResearcherAnimState::BrewCauldron
            || State == EResearcherAnimState::SortSpecimens
            || State == EResearcherAnimState::StudyScroll
            || State == EResearcherAnimState::CheckHerbRack;
    }

    static bool IsOneShotTransferState(EResearcherAnimState State)
    {
        return State == EResearcherAnimState::BoardWagonL || State == EResearcherAnimState::BoardWagonR
            || State == EResearcherAnimState::AlightWagonL || State == EResearcherAnimState::AlightWagonR;
    }

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
        auto* Owner = Cast<UResearcherAnimInstance>(InAnimInstance);
        if (!Owner) return;

        Clips[static_cast<int32>(EResearcherAnimState::Idle)] = Owner->IdleClip;
        Clips[static_cast<int32>(EResearcherAnimState::Walk)] = Owner->WalkClip;
        Clips[static_cast<int32>(EResearcherAnimState::BrewCauldron)] = Owner->BrewCauldronClip;
        Clips[static_cast<int32>(EResearcherAnimState::SortSpecimens)] = Owner->SortSpecimensClip;
        Clips[static_cast<int32>(EResearcherAnimState::StudyScroll)] = Owner->StudyScrollClip;
        Clips[static_cast<int32>(EResearcherAnimState::CheckHerbRack)] = Owner->CheckHerbRackClip;
        Clips[static_cast<int32>(EResearcherAnimState::RideWagon)] = Owner->RideWagonClip;
        Clips[static_cast<int32>(EResearcherAnimState::SitTavern)] = Owner->SitTavernClip;
        Clips[static_cast<int32>(EResearcherAnimState::BoardWagonL)] = Owner->BoardWagonLClip;
        Clips[static_cast<int32>(EResearcherAnimState::BoardWagonR)] = Owner->BoardWagonRClip;
        Clips[static_cast<int32>(EResearcherAnimState::AlightWagonL)] = Owner->AlightWagonLClip;
        Clips[static_cast<int32>(EResearcherAnimState::AlightWagonR)] = Owner->AlightWagonRClip;

        if (!bStrideBuilt && Clips[static_cast<int32>(EResearcherAnimState::Walk)])
        {
            WalkStride = FPSBodyAnimation::FStrideTiming(Clips[static_cast<int32>(EResearcherAnimState::Walk)]);
            bStrideBuilt = true;
        }

        DesiredState = Owner->TargetState;
        SpeedCmPerSec = Owner->MoveSpeedCmPerSec;
        RateScale = FMath::Clamp(Owner->ActionRateScale, 0.7f, 1.4f);
        ExplicitTimeSec = Owner->ExplicitTimeSec;
        bSnapImmediate = Owner->bPendingImmediateSnap;
        Owner->bPendingImmediateSnap = false;
        Owner->ActiveNormalizedPhase = OutNormalizedPhase;
    }

    virtual void Update(float DeltaSeconds) override
    {
        const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
        if (bSnapImmediate)
        {
            PrevState = DesiredState;
            ActiveState = DesiredState;
            BlendAlpha = 1.f;
            bSnapImmediate = false;
        }
        else if (DesiredState != ActiveState)
        {
            PrevState = ActiveState;
            PrevTime = ActiveTime;
            ActiveState = DesiredState;
            ActiveTime = IsLocomotionState(ActiveState) ? ActiveTime : 0.f;
            BlendAlpha = 0.f;
        }

        auto AdvanceClip = [&](EResearcherAnimState State, float& InOutTime)
        {
            UAnimSequence* Clip = ResolveClip(State);
            if (!Clip) return;
            const float Len = FMath::Max(Clip->GetPlayLength(), SMALL_NUMBER);
            if (IsLocomotionState(State))
            {
                const float StrideDist = FMath::Max(60.f, WalkStride.Distance(165.f));
                StrideCycles = FMath::Fmod(StrideCycles + (FMath::Max(SpeedCmPerSec, 35.f) * Dt) / StrideDist, 10000.f);
                InOutTime = WalkStride.Sample(StrideCycles);
            }
            else if (IsOneShotTransferState(State))
            {
                InOutTime = (State == ActiveState && ExplicitTimeSec >= 0.f)
                    ? FMath::Clamp(ExplicitTimeSec, 0.f, Len)
                    : FMath::Clamp(InOutTime + Dt, 0.f, Len);
            }
            else
            {
                const float Rate = IsWorkState(State) ? RateScale : 1.f;
                InOutTime = FMath::Fmod(InOutTime + Dt * Rate, Len);
                if (InOutTime < 0.f) InOutTime += Len;
            }
        };

        AdvanceClip(ActiveState, ActiveTime);
        if (BlendAlpha < 1.f)
        {
            AdvanceClip(PrevState, PrevTime);
            const float BlendDur = (IsOneShotTransferState(ActiveState) || IsOneShotTransferState(PrevState)) ? 0.10f : 0.22f;
            BlendAlpha = FMath::Min(1.f, BlendAlpha + Dt / BlendDur);
        }

        if (UAnimSequence* Cur = ResolveClip(ActiveState))
        {
            const float Len = FMath::Max(Cur->GetPlayLength(), SMALL_NUMBER);
            OutNormalizedPhase = FMath::Frac(ActiveTime / Len);
        }
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        UAnimSequence* CurClip = ResolveClip(ActiveState);
        if (!CurClip)
        {
            Output.ResetToRefPose();
            return true;
        }

        FAnimationPoseData CurData(Output);
        CurClip->GetAnimationPose(CurData, FAnimExtractContext(double(ActiveTime), false));

        if (BlendAlpha < 0.999f)
        {
            UAnimSequence* PrevClip = ResolveClip(PrevState);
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
        return true;
    }
};

FAnimInstanceProxy* UResearcherAnimInstance::CreateAnimInstanceProxy()
{
    return new FResearcherAnimProxy(this);
}

void UResearcherAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
    delete InProxy;
}
