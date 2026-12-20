#include "LumberjackAnimInstance.h"
#include "../Characters/FPSBodyStrideTiming.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "OutpostArmClearance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"

struct FLumberjackAnimProxy final : public FAnimInstanceProxy
{
    explicit FLumberjackAnimProxy(ULumberjackAnimInstance* InInstance)
        : FAnimInstanceProxy(InInstance)
    {
    }

    static constexpr int32 StateCount = 12;
    UAnimSequence* Clips[StateCount] = {};
    FPSBodyAnimation::FStrideTiming WalkStride{nullptr};
    FPSBodyAnimation::FStrideTiming CarryStride{nullptr};
    bool bStridesBuilt = false;

    ELumberjackAnimState ActiveState = ELumberjackAnimState::Idle;
    ELumberjackAnimState PrevState = ELumberjackAnimState::Idle;
    float ActiveTime = 0.f;
    float PrevTime = 0.f;
    float BlendAlpha = 1.f;
    float StrideCycles = 0.f;

    ELumberjackAnimState DesiredState = ELumberjackAnimState::Idle;
    float SpeedCmPerSec = 0.f;
    float RateScale = 1.f;
    float ExplicitTimeSec = -1.f;
    float OutNormalizedPhase = 0.f;
    double Elapsed = -1.;

    UAnimSequence* ResolveClip(ELumberjackAnimState State) const
    {
        const int32 Idx = static_cast<int32>(State);
        if (Idx >= 0 && Idx < StateCount && Clips[Idx])
        {
            return Clips[Idx];
        }
        return Clips[static_cast<int32>(ELumberjackAnimState::Idle)];
    }

    static bool IsLocomotionState(ELumberjackAnimState State)
    {
        return State == ELumberjackAnimState::Walk || State == ELumberjackAnimState::CarryLogWalk;
    }

    static bool IsOneShotTransferState(ELumberjackAnimState State)
    {
        return State == ELumberjackAnimState::BoardWagonL || State == ELumberjackAnimState::BoardWagonR
            || State == ELumberjackAnimState::AlightWagonL || State == ELumberjackAnimState::AlightWagonR;
    }

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
        auto* Owner = Cast<ULumberjackAnimInstance>(InAnimInstance);
        if (!Owner) return;

        Clips[static_cast<int32>(ELumberjackAnimState::Idle)] = Owner->IdleClip;
        Clips[static_cast<int32>(ELumberjackAnimState::Walk)] = Owner->WalkClip;
        Clips[static_cast<int32>(ELumberjackAnimState::ChopTree)] = Owner->ChopTreeClip;
        Clips[static_cast<int32>(ELumberjackAnimState::SplitLog)] = Owner->SplitLogClip;
        Clips[static_cast<int32>(ELumberjackAnimState::SawLog)] = Owner->SawLogClip;
        Clips[static_cast<int32>(ELumberjackAnimState::CarryLogWalk)] = Owner->CarryLogWalkClip;
        Clips[static_cast<int32>(ELumberjackAnimState::DriveWagon)] = Owner->DriveWagonClip;
        Clips[static_cast<int32>(ELumberjackAnimState::SitTavern)] = Owner->SitTavernClip;
        Clips[static_cast<int32>(ELumberjackAnimState::BoardWagonL)] = Owner->BoardWagonLClip;
        Clips[static_cast<int32>(ELumberjackAnimState::BoardWagonR)] = Owner->BoardWagonRClip;
        Clips[static_cast<int32>(ELumberjackAnimState::AlightWagonL)] = Owner->AlightWagonLClip;
        Clips[static_cast<int32>(ELumberjackAnimState::AlightWagonR)] = Owner->AlightWagonRClip;

        if (!bStridesBuilt && Clips[static_cast<int32>(ELumberjackAnimState::Walk)])
        {
            UAnimSequence* BaseWalk = Clips[static_cast<int32>(ELumberjackAnimState::Walk)];
            WalkStride = FPSBodyAnimation::FStrideTiming(BaseWalk);
            UAnimSequence* CarryWalk = Clips[static_cast<int32>(ELumberjackAnimState::CarryLogWalk)];
            CarryStride = FPSBodyAnimation::FStrideTiming(CarryWalk ? CarryWalk : BaseWalk, BaseWalk);
            bStridesBuilt = true;
        }

        DesiredState = Owner->TargetState;
        SpeedCmPerSec = Owner->MoveSpeedCmPerSec;
        RateScale = FMath::Clamp(Owner->ActionRateScale, 0.5f, 1.5f);
        ExplicitTimeSec = Owner->ExplicitTimeSec;
        Elapsed = -1.;
        if (Owner->bUseServerClock)
        {
            if (const UWorld* World = Owner->GetWorld())
            {
                const AGameStateBase* GS = World->GetGameState();
                const double Now = GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
                Elapsed = FMath::Max(0., Now - Owner->MotionStartServerTime);
            }
        }
        else Owner->ActiveNormalizedPhase = OutNormalizedPhase;
    }

    virtual void Update(float DeltaSeconds) override
    {
        const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
        if (DesiredState != ActiveState)
        {
            // Replication may skip the brief braking pose. Keep a long stride
            // out of the stump when the remote worker equips a tool at the dock.
            const bool bMissedBrake = ActiveState == ELumberjackAnimState::Walk &&
                (DesiredState == ELumberjackAnimState::SplitLog || DesiredState == ELumberjackAnimState::ChopTree ||
                 DesiredState == ELumberjackAnimState::SawLog);
            PrevState = bMissedBrake ? ELumberjackAnimState::Idle : ActiveState;
            PrevTime = bMissedBrake ? 0.f : ActiveTime;
            ActiveState = DesiredState;
            ActiveTime = IsLocomotionState(ActiveState) ? ActiveTime : 0.f;
            BlendAlpha = 0.f;
        }

        auto AdvanceClip = [&](ELumberjackAnimState State, float& InOutTime)
        {
            UAnimSequence* Clip = ResolveClip(State);
            if (!Clip) return;
            const float Len = FMath::Max(Clip->GetPlayLength(), SMALL_NUMBER);
            if (IsLocomotionState(State))
            {
                const auto& Timing = (State == ELumberjackAnimState::CarryLogWalk) ? CarryStride : WalkStride;
                const float StrideDist = FMath::Max(60.f, Timing.Distance(165.f));
                const float TravelRate = FMath::Max(SpeedCmPerSec, 35.f) / StrideDist;
                if (Elapsed >= 0. && State == ActiveState)
                    StrideCycles = float(FMath::Fmod(Elapsed * TravelRate, 10000.));
                else if (Elapsed < 0.) StrideCycles = FMath::Fmod(StrideCycles + TravelRate * Dt, 10000.f);
                // A fading walk cannot advance the new carry cycle a second time.
                if (State == ActiveState || Elapsed < 0.) InOutTime = Timing.Sample(StrideCycles);
                else InOutTime = FMath::Fmod(InOutTime + Dt * TravelRate * Timing.Duration(), Len);
            }
            else if (IsOneShotTransferState(State))
            {
                InOutTime = (State == ActiveState && ExplicitTimeSec >= 0.f)
                    ? FMath::Clamp(ExplicitTimeSec, 0.f, Len)
                    : FMath::Clamp(InOutTime + Dt, 0.f, Len);
            }
            else
            {
                const float Rate = (State == ELumberjackAnimState::Idle || State == ELumberjackAnimState::DriveWagon || State == ELumberjackAnimState::SitTavern) ? 1.f : RateScale;
                InOutTime = (State == ActiveState && Elapsed >= 0.)
                    ? float(FMath::Fmod(Elapsed * Rate, double(Len)))
                    : FMath::Fmod(InOutTime + Dt * Rate, Len);
                if (InOutTime < 0.f) InOutTime += Len;
            }
        };

        AdvanceClip(ActiveState, ActiveTime);
        if (BlendAlpha < 1.f)
        {
            AdvanceClip(PrevState, PrevTime);
            const float BlendDur = (IsOneShotTransferState(ActiveState) || IsOneShotTransferState(PrevState)) ? 0.10f : 0.18f;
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
                const auto UsesTool=[](ELumberjackAnimState S)
                {
                    return S>ELumberjackAnimState::Walk && S<ELumberjackAnimState::DriveWagon;
                };
                if (Elapsed>=0. && (UsesTool(ActiveState) || UsesTool(PrevState)))
                    OutpostArmClearance::Apply(Output.Pose,SmoothAlpha);
            }
        }
        return true;
    }
};

void ULumberjackAnimInstance::SetAnimInputs(ELumberjackAnimState InState, float InSpeedCmPerSec, float InRateScale, float InExplicitTimeSec)
{
    TargetState = InState;
    MoveSpeedCmPerSec = FMath::Max(0.f, InSpeedCmPerSec);
    ActionRateScale = FMath::Clamp(InRateScale, 0.5f, 1.5f);
    ExplicitTimeSec = InExplicitTimeSec;
}

FAnimInstanceProxy* ULumberjackAnimInstance::CreateAnimInstanceProxy()
{
    return new FLumberjackAnimProxy(this);
}

void ULumberjackAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
    delete static_cast<FLumberjackAnimProxy*>(InProxy);
}


void ULumberjackAnimInstance::NativePostEvaluateAnimation()
{
    Super::NativePostEvaluateAnimation();
    if (!bUseServerClock) return;
    const auto& Proxy = GetProxyOnGameThread<FLumberjackAnimProxy>();
    ActiveNormalizedPhase = Proxy.OutNormalizedPhase;
    EvaluatedState = Proxy.ActiveState;
    bGripReady = Proxy.BlendAlpha >= .999f && Proxy.ResolveClip(Proxy.ActiveState) != IdleClip;
}
