#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/PoseSnapshot.h"
#include "ChainWatcherAnimInstance.generated.h"

class UAnimSequence;

/** Base animation states for Elite Monster 「锁链观者 (ChainWatcher)」. */
UENUM(BlueprintType)
enum class EChainWatcherAnimState : uint8
{
	Idle         = 0 UMETA(DisplayName = "待机"),
	Walk         = 1 UMETA(DisplayName = "巡逻行走"),
	Chase        = 2 UMETA(DisplayName = "追击快步"),
	HitReact     = 3 UMETA(DisplayName = "受击硬直"),
	Stagger      = 4 UMETA(DisplayName = "破韧眩晕"),
	CustomAttack = 5 UMETA(DisplayName = "攻击技能预留"),
	Death        = 6 UMETA(DisplayName = "死亡倒地"),
};

/**
 * Native UE 5.8 C++ Animation State Machine for 「锁链观者 (SK_ChainWatcher)」:
 * - Zero Blueprint NodeData dependency (uses custom FAnimInstanceProxy + FAnimNode_SequenceEvaluator_Standalone).
 * - Continuous Idle <-> Walk <-> Chase locomotion blending + LOD-safe crossfades across HitReact, Stagger,
 *   reserved CustomAttack, and Death. Gracefully falls back to RefPose + subtle organic breathing if
 *   Colab AnimSequences have not been imported yet.
 * - Supports HoldClipAtTime & HoldSnapshot for Miner-Standard Scheme C V2 decaying SLERP death ragdoll.
 * - Client-only real-time 60Hz procedural damped spring-pendulum physics driving:
 *     1) All 6 hanging iron lantern chains (lantern_chain_01..06_{a,b} -> lantern_01..06) in the grape cluster.
 *     2) Left wrist broken hanging chain (wrist_chain_l_01 -> wrist_chain_l_02).
 *     3) Giant eyeball core predatory gaze tracking (eyeball_core, clamped +-18 deg yaw / +-12 deg pitch).
 *   Zero overhead on NM_DedicatedServer and automatically frozen during Freeze/Petrify/Death snapshot.
 */
UCLASS(Transient, BlueprintType)
class FPSGAME_API UChainWatcherAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	static constexpr int32 NumLanternChains = 6;
	static constexpr float RefWalkSpeedCms  = 125.f;
	static constexpr float RefChaseSpeedCms = 300.f;

	UChainWatcherAnimInstance();

	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Smoothly switches animation state (for locomotion, call UpdateLocomotionMetrics instead). */
	void TransitionToState(EChainWatcherAnimState NewState, UAnimSequence* OverrideClip = nullptr, float BlendSeconds = 0.16f, float StartTime = 0.f);

	/** Drives continuous Idle <-> Walk <-> Chase blending from real horizontal speed + angular turn velocity. */
	void UpdateLocomotionMetrics(float EffectiveSpeed2D, float YawRateDegPerSec, bool bChaseIntent, float DeltaSeconds);

	/** Updates world-space focus point for the giant eyeball procedural gaze overlay. */
	void SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint);

	/** Freezes procedural chain sway & eyeball tracking cleanly while Frozen or Petrified. */
	void SetControlFrozen(bool bInFrozen) { bControlFrozen = bInFrozen; }

	/** Holds active primary clip at an exact timestamp (used by Scheme C V2 ragdoll handoff velocity sampling). */
	void HoldClipAtTime(float Seconds);

	/** Synchronizes combat attack playback time cleanly across server host and remote clients. */
	void SetCombatTime(float Seconds);

	/** Drives live ocular pressure & beam-recoil tremor during Attack 2 EyeballLaser (client-only). */
	void SetLaserShakeState(float InChargeAlpha, float InFireAlpha, float InPulseBeat, float InClockSec);

	/** Holds a captured world-space ragdoll corpse snapshot at zero ongoing simulation cost. */
	void HoldSnapshot(const FPoseSnapshot& Pose);

	/** Returns active state. */
	EChainWatcherAnimState GetAnimState() const { return State; }

	// Optional 60fps AnimSequence clips (auto-loaded if present under /Game/Monsters/ChainWatcher/Animations/)
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> WalkClip;
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> ChaseClip;
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> HitClip;
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> DeathClip;
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> AttackLanternWhipClip;
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> AttackEyeBeamClip;
	UPROPERTY(EditDefaultsOnly, Category = "ChainWatcher|Clips") TObjectPtr<UAnimSequence> AttackGroundSlamClip;

	// Live proxy-read state fields (updated exclusively on GameThread in NativeUpdateAnimation)
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PrimaryClip;
	UPROPERTY(Transient) FPoseSnapshot HeldSnapshot;
	bool bHoldingSnapshot = false;
	bool bHoldingClipTime = false;
	bool bExternalCombatClock = false;

	EChainWatcherAnimState State = EChainWatcherAnimState::Idle;
	float PrimaryTime = 0.f;
	float IdleTime = 0.f;
	float WalkTime = 0.f;
	float ChaseTime = 0.f;
	float MoveAlpha = 0.f;
	float ChaseAlpha = 0.f;
	float ChainPhysicsAlpha = 1.f;
	float RequestedBlendSeconds = 0.16f;
	uint32 TransitionSerial = 0;

	// Procedural overlay outputs consumed by FChainWatcherAnimProxy (in degrees)
	float BreathClockSec = 0.f;
	float BreathAmp = 1.f;
	float EyeGazeYawDeg = 0.f;
	float EyeGazePitchDeg = 0.f;
	float LaserChargeAlpha = 0.f;
	float LaserFireAlpha = 0.f;
	float LaserPulseBeat = 0.f;
	float LaserShakeClock = 0.f;
	float LanternPitchDeg[NumLanternChains] = {};
	float LanternRollDeg[NumLanternChains]  = {};
	float LanternTipLagPitchDeg[NumLanternChains] = {};
	float LanternTipLagRollDeg[NumLanternChains]  = {};
	float LanternTwistDeg[NumLanternChains] = {};
	float WristChainPitchDeg = 0.f;
	float WristChainRollDeg  = 0.f;
	bool bProceduralActive = true;
	bool bControlFrozen = false;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	void EnsureDefaultClipsLoaded();
	void StepProceduralPhysics(float DeltaSeconds);
	UAnimSequence* ResolveClipForState(EChainWatcherAnimState InState) const;

	bool bDefaultClipsSearched = false;
	bool bHasGazeTarget = false;
	FVector GazeTargetWorld = FVector::ZeroVector;
	FVector PrevWorldVelocity = FVector::ZeroVector;
	float PrevActorYawDeg = 0.f;
	bool bHasPrevKinematics = false;
	float CachedSpeed2D = 0.f;
	float CachedYawRateDeg = 0.f;

	// 2-DOF damped pendulum integrator state for 6 lantern chains + 1 left wrist chain
	float LanternPitchVel[NumLanternChains] = {};
	float LanternRollVel[NumLanternChains]  = {};
	float LanternTwistVel[NumLanternChains] = {};
	float WristPitchVel = 0.f;
	float WristRollVel  = 0.f;
};
