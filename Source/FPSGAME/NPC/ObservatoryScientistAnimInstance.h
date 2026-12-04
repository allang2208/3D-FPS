#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "ObservatoryScientistAnimInstance.generated.h"

class APlayerController;
class UAnimSequence;

UENUM()
enum class EScientistResearchAnim : uint8
{
    StandingIdle = 0,
    StudyNotes = 1,
    WriteCalc = 2,
    PonderChin = 3,
    InspectAstrolabe = 4,
};

/**
 * Native C++ Animation State Machine for AMountainObservatoryScientist (SK_Obs_Scientist):
 *  - Smooth 0.42s crossfade blending across StandingIdle + 4 Colab HY-Motion 2F study research clips
 *    (StudyNotes, WriteCalc, PonderChin, InspectAstrolabe), with graceful fallback to StandingIdle.
 *  - During local [E] conversation, smoothly blends back to StandingIdle, pivots toward the player
 *    with planted-foot 2-bone leg IK footsteps + FResidentGaze head/neck tracking, and smoothly
 *    turns back to the 2F study rest orientation once the conversation ends.
 */
UCLASS(Transient)
class FPSGAME_API UObservatoryScientistAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> StudyNotesClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WriteCalcClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PonderChinClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> InspectAstrolabeClip;

    TWeakObjectPtr<APlayerController> ConversationPlayer;

    void SetResearchState(EScientistResearchAnim InAnim, uint8 InSeq, bool bSnapImmediate = false)
    {
        TargetAnim = InAnim;
        TargetSeq = InSeq;
        if (bSnapImmediate)
        {
            bPendingImmediateSnap = true;
        }
    }

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
    friend struct FObservatoryScientistAnimProxy;

    EScientistResearchAnim TargetAnim = EScientistResearchAnim::StandingIdle;
    uint8 TargetSeq = 0;
    bool bPendingImmediateSnap = false;
};
