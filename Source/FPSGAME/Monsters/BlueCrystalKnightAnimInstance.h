#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "BlueCrystalKnightAnimInstance.generated.h"

class UAnimSequence;

UENUM()
enum class EBlueCrystalKnightAnimState : uint8
{
    Idle              = 0,
    Walk              = 1,
    Sprint            = 2,
    BasicSlash        = 3,
    JudgmentCharge    = 4,
    JudgmentThrust    = 5,
    CrystalVolley     = 6,
    Whirlwind         = 7,
    Phase2ArmRip      = 8,
    Hit               = 9,
    Stagger           = 10,
    Death             = 11,
    Kneel             = 12,
};

/**
 * Native UE 5.8 AnimInstance for Boss 「侵蚀骑士·Анна」 (SK_BlueCrystalKnight on SK_Kaitlin_Base_Skeleton):
 * - Continuous phase-locked 3-way locomotion graph (Idle <-> Walk <-> Sprint) with zero frozen-pose snaps
 *   and zero in-place moonwalking when speed drops.
 * - Smooth mesh-space crossfade blending across combat state transitions (with LOD-safe HistoryPoses reset).
 * - Upper/lower body bone split (spine_01+) so:
 *     1) Walk & Sprint reuse Kaitlin's player legs layered with 2H/1H greatsword carry upper body.
 *     2) Skill 2 (裁决重击) allows WALK-ONLY movement while charging with the heavy thrust pose held on upper body.
 * - Phase 2 Single-Handed Optimization (单手挥剑): poises clavicle_l & upperarm_l outward/back for balance.
 */
UCLASS(Transient)
class FPSGAME_API UBlueCrystalKnightAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    UBlueCrystalKnightAnimInstance();

    void SetAnimInputs(
        EBlueCrystalKnightAnimState InState,
        UAnimSequence* InPrimaryClip,
        float InPrimaryTime,
        UAnimSequence* InIdleClip,
        float InIdleTime,
        UAnimSequence* InWalkClip,
        float InWalkTime,
        UAnimSequence* InSprintClip,
        float InSprintTime,
        float InMoveAlpha,
        float InSprintAlpha,
        float InUpperBodyLayerWeight,
        bool bInPhase2,
        float InBlendSeconds = 0.22f,
        float InKneelElapsed = 0.f);

    EBlueCrystalKnightAnimState State = EBlueCrystalKnightAnimState::Idle;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> PrimaryClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> SprintClip;
    float PrimaryTime = 0.f;
    float IdleTime = 0.f;
    float WalkTime = 0.f;
    float SprintTime = 0.f;
    float MoveAlpha = 0.f;
    float SprintAlpha = 0.f;
    float UpperBodyLayerWeight = 0.f;
    bool bPhase2SingleHanded = false;
    float KneelElapsed = 0.f;
    float RequestedBlendSeconds = 0.22f;
    uint32 TransitionSerial = 0;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
