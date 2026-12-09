#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "HunterLodgeAnimInstance.generated.h"

class UAnimSequence;

UENUM()
enum class EHunterNpcAnimState : uint8
{
    Idle = 0,
    Walk,
    BowCarry,
    BowDraw,
    BowHold,
    BowRelease,
    PickupPrey,
    BoardRear,
    RideRearBench,
    AlightRear,
    SitTavern,
};

/**
 * Dedicated zero-Blueprint FAnimInstanceProxy driving the Hilltop Hunting Lodge Hunter NPC
 * (SK_Smith_Body / SKM_Jason_body_Skeleton):
 *  - Stride-synced walking (zero foot-sliding), Hunter's Longbow Carry/Draw/Hold/Release with live
 *    SparrowBowGrip & SparrowBowNock curve readout, Kneel PickupPrey, Rear Tailboard Board/Sit/Alight,
 *    and calibrated Tavern Stool sitting.
 */
UCLASS()
class FPSGAME_API UHunterLodgeAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BowCarryClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BowDrawClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BowHoldClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BowReleaseClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PickupPreyClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BoardRearClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> RideRearBenchClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AlightRearClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SitTavernClip;

    EHunterNpcAnimState TargetState = EHunterNpcAnimState::Idle;
    float MoveSpeedCmPerSec = 0.f;
    float ActionRateScale = 1.f;
    float ExplicitTimeSec = -1.f;
    bool bPendingImmediateSnap = false;
    float ActiveNormalizedPhase = 0.f;

    // Sampled SparrowBow contact curves from active bow clip (read by AHunterLodgeNpc::OnBodyPoseFinalized).
    bool bHasBowContactCurves = false;
    bool bUseRightHandHold = false;
    FTransform BowGripInLeftHand = FTransform::Identity;
    FVector BowNockInRightHand = FVector::ZeroVector;

    void SetAnimInputs(EHunterNpcAnimState InState, float InSpeedCmPerSec, float InRateScale = 1.f,
        bool bSnapImmediate = false, float InExplicitTimeSec = -1.f)
    {
        TargetState = InState;
        MoveSpeedCmPerSec = InSpeedCmPerSec;
        ActionRateScale = InRateScale;
        ExplicitTimeSec = InExplicitTimeSec;
        if (bSnapImmediate)
        {
            bPendingImmediateSnap = true;
        }
    }

    // Zero-frame-lag readout of evaluated SparrowBowGrip / SparrowBowRightGrip / SparrowBowNock curves straight from active proxy.
    bool GetEvaluatedBowContact(FTransform& OutGrip, FVector& OutNock, float& OutPhase, bool& bOutRightHandHold) const;
    float GetClipPlayLength(EHunterNpcAnimState State) const;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;
};
