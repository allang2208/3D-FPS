#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "CrimsonAntlerMothAnimInstance.generated.h"

class UAnimSequence;

/** Native animation state machine states for Elite Hovering Moth 「赤角飞蛾 (CrimsonAntlerMoth)」. */
UENUM(BlueprintType)
enum class ECrimsonAntlerMothAnimState : uint8
{
	Idle             = 0  UMETA(DisplayName = "待机悬停"),
	FlyForward       = 1  UMETA(DisplayName = "飞行追击"),
	Hit              = 2  UMETA(DisplayName = "受击硬直"),
	Stun             = 3  UMETA(DisplayName = "眩晕失衡"),
	Knockdown        = 4  UMETA(DisplayName = "击倒坠地"),
	DownedLoop       = 5  UMETA(DisplayName = "倒地挣扎"),
	KnockdownRecover = 6  UMETA(DisplayName = "倒地起身"),
	AttackDive       = 7  UMETA(DisplayName = "掠袭爪斩"),
	AttackWingGust   = 8  UMETA(DisplayName = "绯尘翼风"),
	SkillLullaby     = 9  UMETA(DisplayName = "琥珀催眠礼赞"),
	AttackAntlerRam  = 10 UMETA(DisplayName = "赤角重撞"),
	AttackMeleeSweep = 11 UMETA(DisplayName = "翼爪横扫二连"),
	Death            = 12 UMETA(DisplayName = "死亡倒地"),
};

/**
 * Pure native UE 5.8 C++ Animation State Machine for 「赤角飞蛾 (SK_CrimsonAntlerMoth)」:
 *
 * - Zero AnimBlueprint NodeData dependency (FAnimInstanceProxy + FAnimNode_SequenceEvaluator_Standalone
 *   + FAnimNode_TransitionPoseEvaluator LOD-safe mesh-space crossfades).
 * - Phase-locked Idle (1.60s) <-> FlyForward (1.20s) locomotion blend driven by real horizontal speed,
 *   plus subtle client-side yaw-turn banking roll & head gaze overlay (zero Dedicated Server cost,
 *   cleanly paused when Frozen or Petrified).
 * - Maps 1:1 to all 13 imported 60 fps AnimSequences under /Game/Monsters/CrimsonAntlerMoth/Animations/.
 */
UCLASS(Transient, BlueprintType)
class FPSGAME_API UCrimsonAntlerMothAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	static constexpr float RefFlySpeedCms = 540.f;
	static constexpr float LocomotionWingRateScale = 0.68f;

	UCrimsonAntlerMothAnimInstance();

	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Smoothly switches state-machine clip (for Idle/FlyForward, call UpdateLocomotionMetrics too). */
	void TransitionToState(ECrimsonAntlerMothAnimState NewState, float BlendSeconds = 0.14f, float StartTime = 0.f);

	/** Drives continuous Idle <-> FlyForward blending from real horizontal speed + angular yaw rate. */
	void UpdateLocomotionMetrics(float EffectiveSpeed2D, float YawRateDegPerSec, bool bChaseIntent, float DeltaSeconds);

	/** Updates world-space focus point for subtle head/thorax gaze tracking while hovering/chasing. */
	void SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint);

	/** Cleanly pauses procedural overlays & clip time advancement while Frozen or Petrified. */
	void SetControlFrozen(bool bInFrozen) { bControlFrozen = bInFrozen; }

	/** Returns active animation state. */
	ECrimsonAntlerMothAnimState GetAnimState() const { return State; }

	/** Returns current primary clip play length (safe fallback if clip not yet loaded). */
	float GetStateClipLength(ECrimsonAntlerMothAnimState InState) const;
	// The wing audio and both sequence evaluators share one normalized four-beat cycle.
	float WingCyclesPerSecond(float IdleLength, float FlyLength) const;

	// ── All 13 60fps AnimSequences under /Game/Monsters/CrimsonAntlerMoth/Animations/ ──
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> FlyForwardClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> HitClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> StunClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> KnockdownClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> DownedLoopClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> KnockdownRecoverClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> AttackDiveClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> AttackWingGustClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> SkillLullabyClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> AttackAntlerRamClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> AttackMeleeSweepClip;
	UPROPERTY(EditDefaultsOnly, Category = "CrimsonAntlerMoth|Clips") TObjectPtr<UAnimSequence> DeathClip;

	// ── Live proxy-read state fields (written exclusively on GameThread in NativeUpdateAnimation) ──
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PrimaryClip;
	ECrimsonAntlerMothAnimState State = ECrimsonAntlerMothAnimState::Idle;
	float PrimaryTime = 0.f;
	float IdleTime = 0.f;
	float FlyTime = 0.f;
	float FlyAlpha = 0.f;
	float RequestedBlendSeconds = 0.14f;
	uint32 TransitionSerial = 0;

	// Procedural overlays consumed by FCrimsonAntlerMothAnimProxy
	float GazeYawDeg = 0.f;
	float GazePitchDeg = 0.f;
	float TurnBankRollDeg = 0.f;
	bool bProceduralActive = true;
	bool bControlFrozen = false;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	void EnsureDefaultClipsLoaded();
	UAnimSequence* ResolveClipForState(ECrimsonAntlerMothAnimState InState) const;

	bool bDefaultClipsSearched = false;
	bool bHasGazeTarget = false;
	FVector GazeTargetWorld = FVector::ZeroVector;
	float CachedSpeed2D = 0.f;
	float CachedYawRateDeg = 0.f;
};
