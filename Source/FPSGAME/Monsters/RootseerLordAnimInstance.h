#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "RootseerLordAnimInstance.generated.h"

class UAnimSequence;
class UMaterialInstanceDynamic;

/** Base animation states for LORD Monster 「魔眼菌丝树精 (RootseerLord)」. */
UENUM(BlueprintType)
enum class ERootseerLordAnimState : uint8
{
	Idle        = 0 UMETA(DisplayName = "浮空待机"),
	DriftWalk   = 1 UMETA(DisplayName = "慢速漂移"),
	DriftChase  = 2 UMETA(DisplayName = "高速追击漂移"),
	AlertAwaken = 3 UMETA(DisplayName = "警觉苏醒"),
	HitReact    = 4 UMETA(DisplayName = "受击硬直"),
	StunLoop    = 5 UMETA(DisplayName = "破韧眩晕"),
	CustomSkill = 6 UMETA(DisplayName = "首领技能预留"),
	Death       = 7 UMETA(DisplayName = "坠地死亡"),
};

/**
 * Native UE 5.8 C++ Animation State Machine for LORD Monster 「魔眼菌丝树精 (SK_RootseerLord)」:
 * - Zero Blueprint NodeData dependency (uses custom FAnimInstanceProxy + FAnimNode_SequenceEvaluator_Standalone).
 * - Continuous 3-way floating locomotion blending: Idle (3.20s) <-> DriftWalk (2.00s, 200 cm/s) <-> DriftChase (1.40s, 420 cm/s)
 *   plus LOD-safe mesh-space crossfades (0.10..0.24 s) across AlertAwaken, HitReact, StunLoop, CustomSkill, and Death.
 * - Procedural living overlays (post-blend, automatically suspended on Death & Freeze/Petrify):
 *     1) Lateral turn banking on `body_hover` (+-14 deg roll) + opposing slipstream lag on lower root chains.
 *     2) Real-time predatory Magic Eye gaze tracking (`eye_ball`, clamped +-22 deg yaw / +-15 deg pitch) toward combat target.
 *     3) Client-only synchronized MID emissive driving (`EyeGlowIntensity`, `MyceliumPulse`) with dirty-threshold gating
 *        and zero MID allocations on Dedicated Server.
 */
UCLASS(Transient, BlueprintType)
class FPSGAME_API URootseerLordAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	URootseerLordAnimInstance();

	static constexpr float RefDriftWalkSpeedCms  = 200.f;
	static constexpr float RefDriftChaseSpeedCms = 420.f;

	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Smoothly switches animation state (for locomotion, call UpdateLocomotionMetrics instead). */
	void TransitionToState(ERootseerLordAnimState NewState, UAnimSequence* OverrideClip = nullptr, float BlendSeconds = 0.16f, float StartTime = 0.f);

	/** Drives continuous Idle <-> DriftWalk <-> DriftChase blending from real horizontal speed + angular turn velocity. */
	void UpdateLocomotionMetrics(float EffectiveSpeed2D, float YawRateDegPerSec, bool bChaseIntent, float DeltaSeconds);

	/** Updates world-space focus point for the central Magic Eye procedural gaze overlay. */
	void SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint);

	/** Freezes procedural sway/eye-tracking cleanly while Frozen or Petrified. */
	void SetControlFrozen(bool bInFrozen) { bControlFrozen = bInFrozen; }

	/** Drives procedural branch-siphon brace & continuous 3s laser recoil structural tremor (GameThread). */
	void SetLaserShakeState(float InChargeAlpha, float InFireAlpha, float InPulseBeat, float InClockSec);

	/** Drives procedural vigorous left-right canopy shaking for Skill 2 Purple Spore Dust release (GameThread). */
	void SetSporeShakeState(float InShakeAlpha, float InBurstPulse, float InClockSec);

	/** Drives procedural ceremonial levitation & antler flare for Skill 3 Summon Twin Eyes (GameThread). */
	void SetSummonCastState(float InSummonAlpha, float InClockSec);

	/** Drives Phase 2 Rooted Tree Form: smooth ground descent, splayed underground roots & 360° upper torso aim! */
	void BindHangingMaterial(UMaterialInstanceDynamic* Instance);
	void SetRootedTreeState(float InRootedAlpha, float InUpperYawOffsetDeg, float InSapRegenAlpha, float InClockSec);

	/** Returns active state. */
	ERootseerLordAnimState GetAnimState() const { return State; }

	/** Clip references loaded once on init (overridable via CDO / Blueprint if needed). */
	UPROPERTY(EditDefaultsOnly, Category = "RootseerLord|Clips") TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(EditDefaultsOnly, Category = "RootseerLord|Clips") TObjectPtr<UAnimSequence> DriftWalkClip;
	UPROPERTY(EditDefaultsOnly, Category = "RootseerLord|Clips") TObjectPtr<UAnimSequence> DriftChaseClip;
	UPROPERTY(EditDefaultsOnly, Category = "RootseerLord|Clips") TObjectPtr<UAnimSequence> AlertAwakenClip;
	UPROPERTY(EditDefaultsOnly, Category = "RootseerLord|Clips") TObjectPtr<UAnimSequence> HitReactClip;
	UPROPERTY(EditDefaultsOnly, Category = "RootseerLord|Clips") TObjectPtr<UAnimSequence> StunLoopClip;
	UPROPERTY(EditDefaultsOnly, Category = "RootseerLord|Clips") TObjectPtr<UAnimSequence> DeathClip;

	// Live proxy-read state fields (updated exclusively on GameThread in NativeUpdateAnimation)
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PrimaryClip;
	ERootseerLordAnimState State = ERootseerLordAnimState::Idle;
	float PrimaryTime = 0.f;
	float IdleTime = 0.f;
	float WalkTime = 0.f;
	float ChaseTime = 0.f;
	float MoveAlpha = 0.f;
	float ChaseAlpha = 0.f;
	float RequestedBlendSeconds = 0.16f;
	uint32 TransitionSerial = 0;

	// Procedural overlay targets consumed by FRootseerLordAnimProxy
	float BankRollDeg = 0.f;
	float EyeGazeYawDeg = 0.f;
	float EyeGazePitchDeg = 0.f;
	float LaserChargeAlpha = 0.f;
	float LaserFireAlpha = 0.f;
	float LaserPulseBeat = 0.f;
	float LaserShakeClock = 0.f;
	float SporeShakeAlpha = 0.f;
	float SporeBurstPulse = 0.f;
	float SporeShakeClock = 0.f;
	float SummonCastAlpha = 0.f;
	float SummonCastClock = 0.f;
	float RootedTreeAlpha = 0.f;
	float RootedUpperYawDeg = 0.f;
	float RootedSapRegenAlpha = 0.f;
	float RootedTreeClock = 0.f;
	// The original V10 ground roots finish travelling at 46% of the cast.
	static float RootTouchdown(float Age) { return FMath::SmoothStep(0.f, .46f, Age); }
	float RootedTurnDrive = 0.f;
	float RootedCastPhase = 0.f;
#if WITH_EDITOR
	// Same input clips and clocks for the paired, non-game authoring sweep.
	bool bReferenceRootMotion = false;
#endif
	bool bProceduralActive = true;
	bool bControlFrozen = false;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	void EnsureDefaultClipsLoaded();
	void UpdateMaterialGlow(float DeltaSeconds);
	UAnimSequence* ResolveClipForState(ERootseerLordAnimState InState) const;

	bool bHasGazeTarget = false;
	FVector GazeTargetWorld = FVector::ZeroVector;
	float GlowClockSec = 0.f;
	float LastPushedEyeGlow = -1.f;
	float LastPushedMycelium = -1.f;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BodyMID;
	bool bBodyMIDResolved = false;
};
