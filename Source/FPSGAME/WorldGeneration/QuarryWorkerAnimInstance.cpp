#include "QuarryWorkerAnimInstance.h"
#include "../Characters/FPSBodyStrideTiming.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"

struct FQuarryWorkerAnimProxy final : public FAnimInstanceProxy
{
    explicit FQuarryWorkerAnimProxy(UQuarryWorkerAnimInstance* InInstance)
        : FAnimInstanceProxy(InInstance)
    {
    }

    UAnimSequence* Clips[7] = {};
    FPSBodyAnimation::FStrideTiming WalkStride{nullptr};
    FPSBodyAnimation::FStrideTiming CarryStride{nullptr};
    bool bStridesBuilt = false;

    EQuarryWorkerAnimState ActiveState = EQuarryWorkerAnimState::Idle;
    EQuarryWorkerAnimState PrevState = EQuarryWorkerAnimState::Idle;
    float ActiveTime = 0.f;
    float PrevTime = 0.f;
    float BlendAlpha = 1.f;
    float StrideCycles = 0.f;

    EQuarryWorkerAnimState DesiredState = EQuarryWorkerAnimState::Idle;
    float SpeedCmPerSec = 0.f;
    float RateScale = 1.f;
    float OutNormalizedPhase = 0.f;

    UAnimSequence* ResolveClip(EQuarryWorkerAnimState State) const
    {
        const int32 Idx = static_cast<int32>(State);
        if (Idx >= 0 && Idx < 7 && Clips[Idx])
        {
            return Clips[Idx];
        }
        return Clips[static_cast<int32>(EQuarryWorkerAnimState::Idle)];
    }

    static bool IsLocomotionState(EQuarryWorkerAnimState State)
    {
        return State == EQuarryWorkerAnimState::Walk || State == EQuarryWorkerAnimState::CarryStoneWalk;
    }

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
        auto* Owner = Cast<UQuarryWorkerAnimInstance>(InAnimInstance);
        if (!Owner) return;

        Clips[static_cast<int32>(EQuarryWorkerAnimState::Idle)] = Owner->IdleClip;
        Clips[static_cast<int32>(EQuarryWorkerAnimState::Walk)] = Owner->WalkClip;
        Clips[static_cast<int32>(EQuarryWorkerAnimState::PickaxeMine)] = Owner->PickaxeMineClip;
        Clips[static_cast<int32>(EQuarryWorkerAnimState::ChiselStone)] = Owner->ChiselStoneClip;
        Clips[static_cast<int32>(EQuarryWorkerAnimState::CarryStoneWalk)] = Owner->CarryStoneWalkClip;
        Clips[static_cast<int32>(EQuarryWorkerAnimState::DriveWagon)] = Owner->DriveWagonClip;
        Clips[static_cast<int32>(EQuarryWorkerAnimState::SitTavern)] = Owner->SitTavernClip;

        if (!bStridesBuilt && Clips[static_cast<int32>(EQuarryWorkerAnimState::Walk)])
        {
            UAnimSequence* BaseWalk = Clips[static_cast<int32>(EQuarryWorkerAnimState::Walk)];
            WalkStride = FPSBodyAnimation::FStrideTiming(BaseWalk);
            UAnimSequence* CarryWalk = Clips[static_cast<int32>(EQuarryWorkerAnimState::CarryStoneWalk)];
            CarryStride = FPSBodyAnimation::FStrideTiming(CarryWalk ? CarryWalk : BaseWalk, BaseWalk);
            bStridesBuilt = true;
        }

        DesiredState = Owner->TargetState;
        SpeedCmPerSec = Owner->MoveSpeedCmPerSec;
        RateScale = FMath::Clamp(Owner->ActionRateScale, 0.5f, 1.5f);
        Owner->ActiveNormalizedPhase = OutNormalizedPhase;
    }

    virtual void Update(float DeltaSeconds) override
    {
        const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
        if (DesiredState != ActiveState)
        {
            PrevState = ActiveState;
            PrevTime = ActiveTime;
            ActiveState = DesiredState;
            ActiveTime = IsLocomotionState(ActiveState) ? ActiveTime : 0.f;
            BlendAlpha = 0.f;
        }

        auto AdvanceClip = [&](EQuarryWorkerAnimState State, float& InOutTime)
        {
            UAnimSequence* Clip = ResolveClip(State);
            if (!Clip) return;
            const float Len = FMath::Max(Clip->GetPlayLength(), SMALL_NUMBER);
            if (IsLocomotionState(State))
            {
                const auto& Timing = (State == EQuarryWorkerAnimState::CarryStoneWalk) ? CarryStride : WalkStride;
                const float StrideDist = FMath::Max(60.f, Timing.Distance(165.f));
                StrideCycles = FMath::Fmod(StrideCycles + (FMath::Max(SpeedCmPerSec, 35.f) * Dt) / StrideDist, 10000.f);
                InOutTime = Timing.Sample(StrideCycles);
            }
            else
            {
                const float Rate = (State == EQuarryWorkerAnimState::Idle || State == EQuarryWorkerAnimState::DriveWagon || State == EQuarryWorkerAnimState::SitTavern) ? 1.f : RateScale;
                InOutTime = FMath::Fmod(InOutTime + Dt * Rate, Len);
                if (InOutTime < 0.f) InOutTime += Len;
            }
        };

        AdvanceClip(ActiveState, ActiveTime);
        if (BlendAlpha < 1.f)
        {
            AdvanceClip(PrevState, PrevTime);
            BlendAlpha = FMath::Min(1.f, BlendAlpha + Dt / 0.18f);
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

void UQuarryWorkerAnimInstance::SetAnimInputs(EQuarryWorkerAnimState InState, float InSpeedCmPerSec, float InRateScale)
{
    TargetState = InState;
    MoveSpeedCmPerSec = FMath::Max(0.f, InSpeedCmPerSec);
    ActionRateScale = FMath::Clamp(InRateScale, 0.5f, 1.5f);
}

FAnimInstanceProxy* UQuarryWorkerAnimInstance::CreateAnimInstanceProxy()
{
    return new FQuarryWorkerAnimProxy(this);
}

void UQuarryWorkerAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
    delete static_cast<FQuarryWorkerAnimProxy*>(InProxy);
}
