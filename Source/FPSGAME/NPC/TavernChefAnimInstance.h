#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "TavernChefAnimInstance.generated.h"

class APlayerController;
class UAnimSequence;

/**
 * Custom AnimInstance for AVillageTavernChef (主厨巴纳比):
 *  - Loops calm 60fps breathing idle (A_Smith_StandingBreath) as base pose.
 *  - Blends speed-matched 60fps optical-mocap inspection stroll (A_Chef_KitchenStroll,
 *    natural stride speed 148.95 cm/s -> zero foot slide across all walk & pivot speeds).
 *  - Smoothly Hermite cross-fades station actions (A_Chef_ArmsCrossedLook, A_Chef_ApproveNod)
 *    synced deterministically to ServerWorldTimeSeconds (zero RPCs, zero hard pops).
 *  - Performs 2-bone foot-planted conversation turns + FResidentGaze when a local player
 *    greets him, plus soft ambient glances at kitchen guests when idle.
 */
UCLASS(Transient)
class FPSGAME_API UTavernChefAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	static constexpr float NaturalStrollSpeedCmS = 148.95f;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> IdleClip = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ArmsCrossedClip = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ApproveNodClip = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> StrollClip = nullptr;

	/** Active conversation partner set via AVillageTavernChef::SetLocalConversation. */
	TWeakObjectPtr<APlayerController> ConversationPlayer;

	/** Driven each frame on Game Thread by AVillageTavernChef patrol controller. */
	float TargetWalkAlpha = 0.f;
	float TargetWalkSpeedCmS = 0.f;

	/** Desired station action (-1 = none, 0 = ArmsCrossedLook, 1 = ApproveNod). */
	int32 DesiredActionIndex = INDEX_NONE;
	float DesiredActionTime = 0.f;
	float DesiredActionAlpha = 0.f;

	/** Soft proximity gaze radius inside 1F kitchen when standing idle. */
	float AmbientGazeRadiusCm = 380.f;

	/** Deterministic preview override for headless D3D12 verification:
	 *  -1 = Idle, 0 = ArmsCrossedLook, 1 = ApproveNod, 2 = KitchenStroll. */
	bool bPreviewOverride = false;
	int32 PreviewClipIndex = -1;
	float PreviewTimeSeconds = 0.f;

	/** Consumed on wake-up from off-floor sleep to snap cleanly to live server clock. */
	bool bNeedsClockResync = false;

	/** True while Body relative yaw is still turned away from RestYaw after a conversation. */
	bool bBodyTurnedForConversation = false;

	void SetClips(
		UAnimSequence* InIdle,
		UAnimSequence* InArmsCrossed,
		UAnimSequence* InApproveNod,
		UAnimSequence* InStroll);

	void SetPatrolMotion(
		float InWalkAlpha,
		float InWalkSpeedCmS,
		int32 InActionIndex,
		float InActionTime,
		float InActionAlpha);

	void ResyncToServerClock();
	void SetPreviewPose(int32 InClipIndex, float InTimeSeconds);
	void ClearPreviewPose();

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};
