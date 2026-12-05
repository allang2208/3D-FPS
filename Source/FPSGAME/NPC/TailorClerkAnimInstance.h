#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "TailorClerkAnimInstance.generated.h"

class APlayerController;
class UAnimSequence;

UENUM()
enum class ETailorClerkAnimState : uint8
{
    IdlePoise = 0,
    IdleInspect = 1,
    IdleWelcome = 2,
    Walk = 3
};

/** Persistent single-instance anim proxy for the Village Tailor Shop Clerk (Han Seoyeon).
 *  R4 organic motion controller:
 *   - Calm native-342-bone IdlePoise base layer with spaced one-shot IdleWelcome / IdleInspect gestures (zero robotic looping).
 *   - Phase-aligned, distance-locked indoor Walk with smooth S-curve start/stop blending.
 *   - True Two-Bone IK foot-planted 2-step/3-step turns for BOTH conversation facing and patrol stop pivots.
 *   - Subtle upper-body turn-anticipation lead + live ambient customer head/neck gaze (zero dedicated-server allocation).
 */
UCLASS(Transient)
class FPSGAME_API UTailorClerkAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdlePoiseClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleInspectClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleWelcomeClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;

    ETailorClerkAnimState DesiredState = ETailorClerkAnimState::IdlePoise;
    ETailorClerkAnimState StopRestPose = ETailorClerkAnimState::IdlePoise;
    uint32 ArrivalGestureSerial = 0;

    float MoveSpeedCmPerSec = 0.f;
    float WalkDistanceDeltaCm = 0.f;
    float RemainingWalkDistCm = 0.f;
    float SignedTurnSpeedDegPerSec = 0.f;
    float AuthoredWalkLoopDistanceCm = 238.f;
    float AmbientGazeRadiusCm = 420.f;

    // Synchronized patrol in-place pivot telemetry for real Two-Bone IK foot-planted stepping
    bool bPatrolPivotActive = false;
    float PatrolPivotAngleDeg = 0.f;
    float PatrolPivotAlpha = 0.f;
    float PatrolPivotBodyTravelDeg = 0.f;

    TWeakObjectPtr<APlayerController> ConversationPlayer;
    bool bSnapImmediate = false;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};
