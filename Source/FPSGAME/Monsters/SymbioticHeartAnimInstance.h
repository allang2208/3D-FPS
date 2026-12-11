#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "SymbioticHeartAnimInstance.generated.h"

class UAnimSequence;
class UMaterialInstanceDynamic;

/** Core locomotion, combat-reaction & Boss skill animation states for 「共生心脏 (SymbioticHeart)」. */
UENUM(BlueprintType)
enum class ESymbioticHeartAnimState : uint8
{
	Idle           = 0  UMETA(DisplayName = "待机"),
	Move           = 1  UMETA(DisplayName = "移动"),
	HitReact       = 2  UMETA(DisplayName = "硬直"),
	StunLoop       = 3  UMETA(DisplayName = "眩晕"),
	Knockdown      = 4  UMETA(DisplayName = "击飞倒地"),
	GetUp          = 5  UMETA(DisplayName = "起身"),
	GrabCharge     = 6  UMETA(DisplayName = "投技冲锋抓取"),
	GrabWhiff      = 7  UMETA(DisplayName = "投技落空硬直"),
	GrabHoldThrow  = 8  UMETA(DisplayName = "投技举起折磨投掷"),
	RitualSway     = 9  UMETA(DisplayName = "仪式摇摆·魔晶落石"),
	HeartResonance = 10 UMETA(DisplayName = "心脏共振·剧烈搏动"),
	KickAttack     = 11 UMETA(DisplayName = "蓄力重踢"),
	Death          = 12 UMETA(DisplayName = "死亡倒地"),
};

/**
 * Native UE 5.8 C++ Animation State Machine for Boss 「共生心脏 (SK_SymbioticHeart)」:
 * - Drives 6x 60fps IK-grounded non-linear clips: Idle, Walk (91.03 cm/s), HitReact, StunLoop, Knockdown, GetUp.
 * - Continuous smooth Idle <-> Move blending (MoveAlpha + stride speed matching) and LOD-safe mesh-space
 *   crossfades (0.07..0.22 s) across all state transitions (incl. seamless Knockdown -> GetUp -> Idle).
 * - ALWAYS-ON dual-layer cardiac heartbeat ("时刻保持心脏跳动状态"):
 *     1) Post-blend procedural physiological lub-dub overlay on `heart_core` (scale & systole surge)
 *        and `rib_jaw_l` / `rib_jaw_r` (synchronized ribcage flare) that NEVER pauses during crossfades,
 *        stuns, or downed holds (accelerates 62 -> 84 BPM under stress; halts only when bHeartbeatActive=false).
 *     2) Synchronized GPU shader parameters (`HeartbeatActive`, `HeartbeatBpm`) pushed to Slot 0 & Slot 1 MIDs
 *        on client/listen-server (zero MID allocations on Dedicated Server).
 */
UCLASS(Transient, BlueprintType)
class FPSGAME_API USymbioticHeartAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	USymbioticHeartAnimInstance();

	/** Measured ground walk speed of A_SymbioticHeart_Walk (176 cm stride / 1.9333 s = 91.03 cm/s). */
	static constexpr float AnimationWalkSpeedCms = 91.03f;

	/** Default resting cardiac rhythm (62 BPM, period 0.9677 s). */
	static constexpr float DefaultHeartbeatBpm = 62.0f;

	/** Elevated cardiac rhythm under impact/stun/knockdown stress (84 BPM). */
	static constexpr float StressedHeartbeatBpm = 84.0f;

	/** Explosive melee kick cardiac rhythm (88 BPM). */
	static constexpr float KickHeartbeatBpm = 88.0f;

	/** Aggressive cardiac rhythm during Grab Charge / Whiff (96 BPM). */
	static constexpr float GrabChargeHeartbeatBpm = 96.0f;

	/** Ritual chanting cardiac rhythm during Crystal Meteor Summon (104 BPM). */
	static constexpr float RitualMeteorHeartbeatBpm = 104.0f;

	/** Frantic cardiac rhythm while hoisting & draining a grabbed target (112 BPM). */
	static constexpr float GrabDrainHeartbeatBpm = 112.0f;

	/** Violent war-drum cardiac pounding during Heart Resonance shockwaves (142 BPM!). */
	static constexpr float HeartResonanceHeartbeatBpm = 142.0f;

	/** Exact playback time inside A_SymbioticHeart_Death where cardiac rupture extinguishes the heartbeat. */
	static constexpr float DeathCardiacRuptureSeconds = 0.72f;

	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Authoritative / external driver entry (matches MagicCrystalConstructAnimInstance contract). */
	void SetAnimInputs(
		ESymbioticHeartAnimState InState,
		UAnimSequence* InPrimaryClip,
		float InPrimaryTime,
		float InIdleTime,
		float InMoveTime,
		float InMoveAlpha,
		float InBlendSeconds = 0.16f,
		uint32 InActionSerial = 0);

	/** Autonomous state-machine helpers (for Boss Actor / F6 test / animation preview). */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void SetMoveSpeed(float SpeedCmPerSec);

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void TriggerHitReact();

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void SetStunned(bool bInStunned);

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void TriggerKnockdown(float InHoldDownSeconds = 1.25f);

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void RequestGetUp();

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void TriggerGrabCharge();

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void EnterGrabHoldThrow();

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void EnterGrabWhiff();

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void CancelGrabToLocomotion();

	/** Synchronizes GrabCharge clip phase with live GrabComponent phase (1=Telegraph, 2=Charging, 3=Snatching)
	 *  so long-distance charges loop the charge stride seamlessly and snap to the 1.38s claw clasp on exact Snatch! */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void SetGrabChargePhaseHint(uint8 InPhaseHint);

	/** Enters raised-arm synchronous sway loop (`A_SymbioticHeart_RitualSway`) for Crystal Meteor or Heart Resonance (142 BPM). */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void EnterRitualSway(bool bInHeartResonanceMode = false);

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void ExitSkillToLocomotion(float BlendSeconds = 0.16f);

	/** Plays non-linear heavy kick (`A_SymbioticHeart_KickAttack`: slow coiled windup -> blazing 0.14s whip kick). */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void TriggerKickAttack();

	/** Enters terminal Death state (`A_SymbioticHeart_Death`), halting heartbeat permanently at cardiac rupture (0.72 s). */
	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void TriggerDeath();

	UFUNCTION(BlueprintCallable, Category = "SymbioticHeart|Anim")
	void SetHeartbeatState(bool bInActive, float InBpmOverride = -1.f);

	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Anim")
	ESymbioticHeartAnimState GetAnimState() const { return State; }

	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Anim")
	bool IsDeadState() const { return State == ESymbioticHeartAnimState::Death; }

	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Anim")
	bool IsKnockedDownOrGettingUp() const
	{
		return State == ESymbioticHeartAnimState::Knockdown || State == ESymbioticHeartAnimState::GetUp;
	}

	UFUNCTION(BlueprintPure, Category = "SymbioticHeart|Anim")
	bool IsInGrabSequence() const
	{
		return State == ESymbioticHeartAnimState::GrabCharge
			|| State == ESymbioticHeartAnimState::GrabWhiff
			|| State == ESymbioticHeartAnimState::GrabHoldThrow;
	}

	UPROPERTY(Transient, BlueprintReadOnly, Category = "SymbioticHeart|Anim")
	ESymbioticHeartAnimState State = ESymbioticHeartAnimState::Idle;

	UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> HitReactClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> StunLoopClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> KnockdownClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> GetUpClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> GrabChargeClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> GrabWhiffClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> GrabHoldThrowClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> RitualSwayClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> KickAttackClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> DeathClip;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PrimaryClip;

	float PrimaryTime = 0.f;
	float IdleTime = 0.f;
	float MoveTime = 0.f;
	float MoveAlpha = 0.f;
	float RequestedBlendSeconds = 0.16f;
	uint32 TransitionSerial = 0;
	uint32 LastActionSerial = 0;

	/** Continuous always-on cardiac clock (seconds) & active state read by proxy on any thread. */
	float HeartbeatClockSec = 0.f;
	float EffectiveHeartbeatBpm = DefaultHeartbeatBpm;
	float HeartbeatAmpScale = 1.0f;
	bool bHeartbeatActive = true;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;

private:
	void EnsureDefaultClipsLoaded();
	void TransitionToState(ESymbioticHeartAnimState NewState, UAnimSequence* NewClip, float BlendSeconds, bool bForceRetrigger = false);
	void SyncMaterialHeartbeatParams();

	bool bExternallyDriven = false;
	bool bStunned = false;
	uint8 GrabChargePhaseHint = 0; // 1=Telegraph, 2=Charging, 3=Snatching
	float CurrentMoveSpeedCms = 0.f;
	float KnockdownHoldRemaining = 0.f;
	float CustomBpmOverride = -1.f;
	float LastPushedBpm = -1.f;
	int32 LastPushedActive = -1;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> HeartbeatMIDs;
};
