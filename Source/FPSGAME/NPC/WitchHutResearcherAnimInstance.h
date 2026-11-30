#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "WitchHutResearcherAnimInstance.generated.h"

class UAnimSequence;

UENUM()
enum class EResearcherAnimState : uint8
{
    Idle = 0,
    Walk,
    BrewCauldron,
    SortSpecimens,
    StudyScroll,
    CheckHerbRack,
    RideWagon,
    SitTavern,
};

/**
 * Dedicated 8-state native C++ Animation State Machine for the Witch's Hut Field Researcher
 * (SK_FemaleResearcher / 342-bone metahuman_base_skel compatible):
 *   - Idle, Stride-Synced Walk (zero foot-sliding),
 *   - 4 Bespoke Work Loops (BrewCauldron, SortSpecimens, StudyScroll, CheckHerbRack) scaled by Outpost tempo,
 *   - 2 Bespoke Natural Relaxed Seated Loops (RideWagon, SitTavern),
 *   - Instant pose snap on player-proximity wakeup (zero stale-pose / T-pose pop!).
 */
UCLASS()
class FPSGAME_API UResearcherAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> BrewCauldronClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SortSpecimensClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> StudyScrollClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> CheckHerbRackClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> RideWagonClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SitTavernClip;

    void SetAnimInputs(EResearcherAnimState InState, float InSpeedCmPerSec, float InActionRateScale = 1.f, bool bSnapImmediate = false)
    {
        TargetState = InState;
        MoveSpeedCmPerSec = InSpeedCmPerSec;
        ActionRateScale = InActionRateScale;
        if (bSnapImmediate)
        {
            bPendingImmediateSnap = true;
        }
    }

    float GetActiveNormalizedPhase() const { return ActiveNormalizedPhase; }

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
    friend struct FResearcherAnimProxy;

    EResearcherAnimState TargetState = EResearcherAnimState::Idle;
    float MoveSpeedCmPerSec = 0.f;
    float ActionRateScale = 1.f;
    float ActiveNormalizedPhase = 0.f;
    bool bPendingImmediateSnap = false;
};
