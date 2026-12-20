#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "LumberjackAnimInstance.generated.h"

class UAnimSequence;

UENUM()
enum class ELumberjackAnimState : uint8
{
    Idle = 0,
    Walk,
    ChopTree,
    SplitLog,
    SawLog,
    CarryLogWalk,
    DriveWagon,
    SitTavern,
    BoardWagonL,
    BoardWagonR,
    AlightWagonL,
    AlightWagonR,
};

/**
 * Lightweight native C++ AnimInstance for the 3 restored Lumber Mill workers (SK_Smith_Body / Jason rig).
 * Crossfades smoothly between standing breath, distance-synced walk, and the 5 dedicated R52 3P clips.
 */
UCLASS(Transient)
class FPSGAME_API ULumberjackAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ChopTreeClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SplitLogClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SawLogClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> CarryLogWalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DriveWagonClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SitTavernClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BoardWagonLClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BoardWagonRClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AlightWagonLClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AlightWagonRClip;

    virtual void NativePostEvaluateAnimation() override;
    bool bUseServerClock = false;
    double MotionStartServerTime = 0.;
    bool HasGripPose(ELumberjackAnimState State) const { return bGripReady && EvaluatedState == State; }
    void SetAnimInputs(ELumberjackAnimState InState, float InSpeedCmPerSec, float InRateScale = 1.f, float InExplicitTimeSec = -1.f);
    float GetActiveNormalizedPhase() const { return ActiveNormalizedPhase; }
    ELumberjackAnimState GetActiveState() const { return TargetState; }

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
    ELumberjackAnimState TargetState = ELumberjackAnimState::Idle;
    float MoveSpeedCmPerSec = 0.f;
    float ActionRateScale = 1.f;
    float ExplicitTimeSec = -1.f;
    bool bGripReady = false;
    ELumberjackAnimState EvaluatedState = ELumberjackAnimState::Idle;
    float ActiveNormalizedPhase = 0.f;

    friend struct FLumberjackAnimProxy;
};
