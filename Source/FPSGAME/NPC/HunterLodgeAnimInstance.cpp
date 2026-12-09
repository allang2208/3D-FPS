#include "HunterLodgeAnimInstance.h"
#include "../Characters/FPSBodyBowMotion.h"
#include "../Characters/FPSBodyStrideTiming.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"

struct FHunterLodgeAnimProxy final : public FAnimInstanceProxy
{
    explicit FHunterLodgeAnimProxy(UHunterLodgeAnimInstance* InInstance)
        : FAnimInstanceProxy(InInstance)
    {
    }

    static constexpr int32 StateCount = 11;

    UAnimSequence* Clips[StateCount] = {};
    FPSBodyAnimation::FStrideTiming WalkStride{nullptr};
    bool bStrideBuilt = false;

    EHunterNpcAnimState ActiveState = EHunterNpcAnimState::Idle;
    EHunterNpcAnimState PrevState = EHunterNpcAnimState::Idle;
    float ActiveTime = 0.f;
    float PrevTime = 0.f;
    float BlendAlpha = 1.f;
    float StrideCycles = 0.f;

    EHunterNpcAnimState DesiredState = EHunterNpcAnimState::Idle;
    float SpeedCmPerSec = 0.f;
    float RateScale = 1.f;
    float ExplicitTimeSec = -1.f;
    float OutNormalizedPhase = 0.f;
    bool bSnapImmediate = false;

    bool bOutHasBowCurves = false;
    bool bOutRightHandHold = false;
    FTransform OutBowGrip = FTransform::Identity;
    FVector OutBowNock = FVector::ZeroVector;

    UAnimSequence* ResolveClip(EHunterNpcAnimState State) const
    {
        const int32 Idx = static_cast<int32>(State);
        if (Idx >= 0 && Idx < StateCount && Clips[Idx])
        {
            return Clips[Idx];
        }
        return Clips[static_cast<int32>(EHunterNpcAnimState::Idle)];
    }

    static bool IsLocomotionState(EHunterNpcAnimState State)
    {
        return State == EHunterNpcAnimState::Walk;
    }

    static bool IsOneShotState(EHunterNpcAnimState State)
    {
        return State == EHunterNpcAnimState::BowDraw
            || State == EHunterNpcAnimState::BowRelease
            || State == EHunterNpcAnimState::PickupPrey
            || State == EHunterNpcAnimState::BoardRear
            || State == EHunterNpcAnimState::AlightRear;
    }

    static bool IsBowState(EHunterNpcAnimState State)
    {
        return State == EHunterNpcAnimState::BowCarry
            || State == EHunterNpcAnimState::BowDraw
            || State == EHunterNpcAnimState::BowHold
            || State == EHunterNpcAnimState::BowRelease;
    }

    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override
    {
        FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
        auto* Owner = Cast<UHunterLodgeAnimInstance>(InAnimInstance);
        if (!Owner) return;

        Clips[static_cast<int32>(EHunterNpcAnimState::Idle)] = Owner->IdleClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::Walk)] = Owner->WalkClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::BowCarry)] = Owner->BowCarryClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::BowDraw)] = Owner->BowDrawClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::BowHold)] = Owner->BowHoldClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::BowRelease)] = Owner->BowReleaseClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::PickupPrey)] = Owner->PickupPreyClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::BoardRear)] = Owner->BoardRearClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::RideRearBench)] = Owner->RideRearBenchClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::AlightRear)] = Owner->AlightRearClip;
        Clips[static_cast<int32>(EHunterNpcAnimState::SitTavern)] = Owner->SitTavernClip;

        if (!bStrideBuilt && Clips[static_cast<int32>(EHunterNpcAnimState::Walk)])
        {
            WalkStride = FPSBodyAnimation::FStrideTiming(Clips[static_cast<int32>(EHunterNpcAnimState::Walk)]);
            bStrideBuilt = true;
        }

        DesiredState = Owner->TargetState;
        SpeedCmPerSec = Owner->MoveSpeedCmPerSec;
        RateScale = FMath::Clamp(Owner->ActionRateScale, 0.7f, 1.4f);
        ExplicitTimeSec = Owner->ExplicitTimeSec;
        bSnapImmediate = Owner->bPendingImmediateSnap;
        Owner->bPendingImmediateSnap = false;
        Owner->ActiveNormalizedPhase = OutNormalizedPhase;
        Owner->bHasBowContactCurves = bOutHasBowCurves;
        Owner->bUseRightHandHold = bOutRightHandHold;
        Owner->BowGripInLeftHand = OutBowGrip;
        Owner->BowNockInRightHand = OutBowNock;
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
            if (ExplicitTimeSec >= 0.f)
            {
                ActiveTime = ExplicitTimeSec;
            }
        }
        else if (DesiredState != ActiveState)
        {
            PrevState = ActiveState;
            PrevTime = ActiveTime;
            ActiveState = DesiredState;
            ActiveTime = IsLocomotionState(ActiveState) ? ActiveTime : 0.f;
            BlendAlpha = 0.f;
        }

        auto AdvanceClip = [&](EHunterNpcAnimState State, float& InOutTime)
        {
            UAnimSequence* Clip = ResolveClip(State);
            if (!Clip) return;
            const float Len = FMath::Max(Clip->GetPlayLength(), SMALL_NUMBER);
            if (IsLocomotionState(State))
            {
                const float StrideDist = FMath::Max(65.f, WalkStride.Distance(165.f));
                StrideCycles = FMath::Fmod(StrideCycles + (FMath::Max(SpeedCmPerSec, 35.f) * Dt) / StrideDist, 10000.f);
                InOutTime = WalkStride.Sample(StrideCycles);
            }
            else if (IsOneShotState(State))
            {
                InOutTime = (State == ActiveState && ExplicitTimeSec >= 0.f)
                    ? FMath::Clamp(ExplicitTimeSec, 0.f, Len)
                    : FMath::Clamp(InOutTime + Dt * RateScale, 0.f, Len);
            }
            else
            {
                InOutTime = FMath::Fmod(InOutTime + Dt * RateScale, Len);
                if (InOutTime < 0.f) InOutTime += Len;
            }
        };

        AdvanceClip(ActiveState, ActiveTime);
        if (BlendAlpha < 1.f)
        {
            AdvanceClip(PrevState, PrevTime);
            const bool bFastBlend = (ActiveState == EHunterNpcAnimState::BoardRear || ActiveState == EHunterNpcAnimState::AlightRear
                || PrevState == EHunterNpcAnimState::BoardRear || PrevState == EHunterNpcAnimState::AlightRear
                || ActiveState == EHunterNpcAnimState::BowRelease);
            const float BlendDur = bFastBlend ? 0.10f : 0.22f;
            BlendAlpha = FMath::Min(1.f, BlendAlpha + Dt / BlendDur);
        }

        if (UAnimSequence* Cur = ResolveClip(ActiveState))
        {
            const float Len = FMath::Max(Cur->GetPlayLength(), SMALL_NUMBER);
            OutNormalizedPhase = FMath::Clamp(ActiveTime / Len, 0.f, 1.f);
        }
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        UAnimSequence* CurClip = ResolveClip(ActiveState);
        if (!CurClip)
        {
            Output.ResetToRefPose();
            bOutHasBowCurves = false;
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

        if (IsBowState(ActiveState))
        {
            bOutRightHandHold = (Output.Curve.Get(FPSBodyBowMotion::RightHoldCurve) > 0.5f);
            const FName* GripC = bOutRightHandHold ? FPSBodyBowMotion::RightGripCurves : FPSBodyBowMotion::GripCurves;
            const FQuat GripQ(
                Output.Curve.Get(GripC[3]),
                Output.Curve.Get(GripC[4]),
                Output.Curve.Get(GripC[5]),
                Output.Curve.Get(GripC[6]));
            if (GripQ.SizeSquared() > 0.01f)
            {
                OutBowGrip = FTransform(
                    GripQ.GetNormalized(),
                    FVector(
                        Output.Curve.Get(GripC[0]),
                        Output.Curve.Get(GripC[1]),
                        Output.Curve.Get(GripC[2])));
                OutBowNock = FVector(
                    Output.Curve.Get(FPSBodyBowMotion::NockCurves[0]),
                    Output.Curve.Get(FPSBodyBowMotion::NockCurves[1]),
                    Output.Curve.Get(FPSBodyBowMotion::NockCurves[2]));
                bOutHasBowCurves = true;
            }
            else
            {
                bOutHasBowCurves = false;
            }
        }
        else
        {
            bOutHasBowCurves = false;
            bOutRightHandHold = false;
        }
        return true;
    }
};

bool UHunterLodgeAnimInstance::GetEvaluatedBowContact(
    FTransform& OutGrip, FVector& OutNock, float& OutPhase, bool& bOutRightHandHold) const
{
    const auto& Proxy = GetProxyOnGameThread<FHunterLodgeAnimProxy>();
    OutPhase = Proxy.OutNormalizedPhase;
    bOutRightHandHold = Proxy.bOutRightHandHold;
    if (Proxy.bOutHasBowCurves)
    {
        OutGrip = Proxy.OutBowGrip;
        OutNock = Proxy.OutBowNock;
        return true;
    }
    return false;
}

float UHunterLodgeAnimInstance::GetClipPlayLength(EHunterNpcAnimState State) const
{
    UAnimSequence* Clip = nullptr;
    switch (State)
    {
    case EHunterNpcAnimState::Idle:          Clip = IdleClip; break;
    case EHunterNpcAnimState::Walk:          Clip = WalkClip; break;
    case EHunterNpcAnimState::BowCarry:      Clip = BowCarryClip; break;
    case EHunterNpcAnimState::BowDraw:       Clip = BowDrawClip; break;
    case EHunterNpcAnimState::BowHold:       Clip = BowHoldClip; break;
    case EHunterNpcAnimState::BowRelease:    Clip = BowReleaseClip; break;
    case EHunterNpcAnimState::PickupPrey:    Clip = PickupPreyClip; break;
    case EHunterNpcAnimState::BoardRear:     Clip = BoardRearClip; break;
    case EHunterNpcAnimState::RideRearBench: Clip = RideRearBenchClip; break;
    case EHunterNpcAnimState::AlightRear:    Clip = AlightRearClip; break;
    case EHunterNpcAnimState::SitTavern:     Clip = SitTavernClip; break;
    default: break;
    }
    return Clip ? FMath::Max(Clip->GetPlayLength(), 0.05f) : 0.f;
}

FAnimInstanceProxy* UHunterLodgeAnimInstance::CreateAnimInstanceProxy()
{
    return new FHunterLodgeAnimProxy(this);
}

void UHunterLodgeAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
    delete InProxy;
}
