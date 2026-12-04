#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "TavernKeeperAnimInstance.generated.h"

class APlayerController;
class UAnimSequence;

/**
 * Custom AnimInstance for AVillageTavernKeeper:
 *  - Loops her natural 60fps Idle clip continuously as base pose.
 *  - Plays server-clock-synced randomized tavern actions (WipeCounter, HandsOnHips,
 *    ListenBard, WarmWelcome) with smooth 0.45s Hermite cross-fades (zero hard pops,
 *    zero RPCs, deterministic across all multiplayer clients).
 *  - Softly pauses custom actions & performs 2-bone foot-planted conversation turns +
 *    FResidentGaze when a local player talks to her, plus gentle ambient proximity gaze
 *    when guests approach the oak bar counter.
 */
UCLASS(Transient)
class FPSGAME_API UTavernKeeperAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> IdleClip = nullptr;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAnimSequence>> RandomClips;

	/** Index in RandomClips that faces toward the Bard (ambient player gaze yields during this clip). */
	int32 ListenBardClipIndex = 2;

	/** Active conversation partner set via AVillageTavernKeeper::SetLocalConversation. */
	TWeakObjectPtr<APlayerController> ConversationPlayer;

	/** Horizontal radius in front of the bar counter within which she softly glances at approaching guests. */
	float AmbientGazeRadiusCm = 420.f;

	/** Deterministic preview override for headless D3D12 verification (ClipIndex < 0 = Idle, >= 0 = RandomClips[idx]). */
	bool bPreviewOverride = false;
	int32 PreviewClipIndex = -1;
	float PreviewTimeSeconds = 0.f;

	/** Set by AVillageTavernKeeper when waking from off-floor sleep to snap cleanly to live server clock. */
	bool bNeedsClockResync = false;

	void SetClips(UAnimSequence* InIdle, const TArray<UAnimSequence*>& InRandomClips, int32 InListenBardIndex = 2);
	void ResyncToServerClock();
	void SetPreviewPose(int32 InClipIndex, float InTimeSeconds);
	void ClearPreviewPose();

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};
