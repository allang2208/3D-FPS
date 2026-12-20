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
    Walk, SeatedWork, SitDown, StandUp, Ascend, Descend, Rest,
};

// One RepNotify for the clock and the pose. Sleep retains a reconstructible pose
// for a peer that first sees the actor after the last visitor has left.
USTRUCT()
struct FObservatoryPlayback
{
    GENERATED_BODY()

    UPROPERTY() double StartedAt = 0.;
    UPROPERTY() EScientistResearchAnim Pose = EScientistResearchAnim::StandingIdle;
    UPROPERTY() uint8 Sequence = 0;
    UPROPERTY() bool bSleeping = false;

    EScientistResearchAnim State() const { return bSleeping ? EScientistResearchAnim::Rest : Pose; }
    void Set(EScientistResearchAnim Next,double Now)
    {
        bSleeping = Next==EScientistResearchAnim::Rest;
        if (!bSleeping) Pose=Next;
        else if (Pose!=EScientistResearchAnim::SeatedWork && Pose!=EScientistResearchAnim::SitDown &&
                 Pose!=EScientistResearchAnim::StandUp) Pose=EScientistResearchAnim::StandingIdle;
        StartedAt=bSleeping ? 0. : Now;
        ++Sequence;
    }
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
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SeatedWorkClip;

    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SitDownClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> StandUpClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AscendClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> DescendClip;
    double ClipStartTime = 0.;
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
