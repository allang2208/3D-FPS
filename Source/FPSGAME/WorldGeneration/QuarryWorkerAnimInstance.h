#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "QuarryWorkerAnimInstance.generated.h"

class UAnimSequence;

UENUM()
enum class EQuarryWorkerAnimState : uint8
{
    Idle = 0,
    Walk,
    PickaxeMine,
    ChiselStone,
    CarryStoneWalk,
    DriveWagon,
    SitTavern,
    BoardWagonL,
    BoardWagonR,
    AlightWagonL,
    AlightWagonR,
};

/**
 * Lightweight native C++ AnimInstance for the 3 restored White Cliffs Quarry workers (SK_Smith_Body / Jason rig).
 * Crossfades smoothly between standing breath, stride-synced walk, pickaxe mining, two-handed mason chiseling,
 * two-handed ashlar block carrying, wagon driving, and sitting at the Village Tavern.
 */
UCLASS(Transient)
class FPSGAME_API UQuarryWorkerAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PickaxeMineClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ChiselStoneClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> CarryStoneWalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DriveWagonClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SitTavernClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BoardWagonLClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BoardWagonRClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AlightWagonLClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AlightWagonRClip;

    virtual void NativePostEvaluateAnimation() override;
    bool bUseServerClock = false;
    double MotionStartServerTime = 0.;
    bool HasGripPose(EQuarryWorkerAnimState State) const { return bGripReady && EvaluatedState == State; }
    void SetAnimInputs(EQuarryWorkerAnimState InState, float InSpeedCmPerSec, float InRateScale = 1.f, float InExplicitTimeSec = -1.f);
    float GetActiveNormalizedPhase() const { return ActiveNormalizedPhase; }
    EQuarryWorkerAnimState GetActiveState() const { return TargetState; }

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
    EQuarryWorkerAnimState TargetState = EQuarryWorkerAnimState::Idle;
    float MoveSpeedCmPerSec = 0.f;
    float ActionRateScale = 1.f;
    float ExplicitTimeSec = -1.f;
    bool bGripReady = false;
    EQuarryWorkerAnimState EvaluatedState = EQuarryWorkerAnimState::Idle;
    float ActiveNormalizedPhase = 0.f;

    friend struct FQuarryWorkerAnimProxy;
};
