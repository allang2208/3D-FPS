#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "MagicCrystalConstructAnimInstance.generated.h"

class UAnimSequence;

UENUM()
enum class ECrystalConstructAnimState : uint8
{
	Idle         = 0,
	Move         = 1,
	Phase2Emerge = 2,
	Slam         = 3,
	Volley       = 4,
	Pulse        = 5,
	Eruption     = 6,
	Hit          = 7,
	Stagger      = 8,
	Death        = 9,
};

/**
 * Native UE 5.8 AnimInstance for Phase 2 Boss 「魔晶构造体」 (`SK_MagicCrystalConstruct_Phase2`):
 * - Continuous smooth Idle <-> Move hover blending via MoveAlpha (zero frozen snaps).
 * - Smooth LOD-safe mesh-space crossfade (`0.14-0.22 s`) across all 10 clips
 *   (Emerge, Slam, Volley, Pulse, Eruption, Hit, Stagger, Death <-> Locomotion)
 *   replacing hard-cut single-node playback.
 */
UCLASS(Transient)
class FPSGAME_API UMagicCrystalConstructAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	UMagicCrystalConstructAnimInstance();

	void SetAnimInputs(
		ECrystalConstructAnimState InState,
		UAnimSequence* InPrimaryClip,
		float InPrimaryTime,
		UAnimSequence* InIdleClip,
		float InIdleTime,
		UAnimSequence* InMoveClip,
		float InMoveTime,
		float InMoveAlpha,
		float InBlendSeconds = 0.18f,
		uint32 InActionSerial = 0);

	ECrystalConstructAnimState State = ECrystalConstructAnimState::Idle;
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
