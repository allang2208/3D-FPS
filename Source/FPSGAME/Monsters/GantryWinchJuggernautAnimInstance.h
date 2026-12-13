#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "GantryWinchJuggernautAnimInstance.generated.h"

class UAnimSequence;

UENUM()
enum class EGantryJuggernautAnimState : uint8
{
	Idle         = 0,
	Move         = 1,
	HookSweep    = 2,
	CrusherSlam  = 3,
	FurnaceErupt = 4,
	FireballCast = 5,
	Hit          = 6,
	Stagger      = 7,
	Death        = 8,
};

/**
 * Native UE 5.8 AnimInstance for R11 Boss 「绞骸铁魔」 (`SK_GantryWinchJuggernaut`):
 * - Continuous smooth Idle <-> Move stomp blending via MoveAlpha (1:1 matched to 270 cm/s stride).
 * - Smooth LOD-safe mesh-space crossfade (`0.14-0.22 s`) across all 7 60fps AnimSequences
 *   (HookSweep, CrusherSlam, Hit, Stagger, Death <-> Locomotion) with zero hard-cut snaps.
 */
UCLASS(Transient)
class FPSGAME_API UGantryWinchJuggernautAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	UGantryWinchJuggernautAnimInstance();

	void SetAnimInputs(
		EGantryJuggernautAnimState InState,
		UAnimSequence* InPrimaryClip,
		float InPrimaryTime,
		UAnimSequence* InIdleClip,
		float InIdleTime,
		UAnimSequence* InMoveClip,
		float InMoveTime,
		float InMoveAlpha,
		float InBlendSeconds = 0.18f,
		uint32 InActionSerial = 0);

	EGantryJuggernautAnimState State = EGantryJuggernautAnimState::Idle;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PrimaryClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> MoveClip;
	float PrimaryTime = 0.f;
	float IdleTime = 0.f;
	float MoveTime = 0.f;
	float MoveAlpha = 0.f;
	float RequestedBlendSeconds = 0.18f;
	uint32 TransitionSerial = 0;
	uint32 LastActionSerial = 0;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};
