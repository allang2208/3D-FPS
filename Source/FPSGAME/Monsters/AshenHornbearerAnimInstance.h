#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "AshenHornbearerAnimInstance.generated.h"

class UAnimSequence;

/** Basic state machine animation states for LORD Monster 「烬角圣鹿 (AshenHornbearer)」. */
UENUM(BlueprintType)
enum class EAshenHornbearerAnimState : uint8
{
	Idle        = 0 UMETA(DisplayName = "待机"),
	Walk        = 1 UMETA(DisplayName = "巡逻行走"),
	Run         = 2 UMETA(DisplayName = "奔跑追击"),
	HitReact    = 3 UMETA(DisplayName = "受击硬直"),
	Stun        = 4 UMETA(DisplayName = "眩晕摇晃"),
	Knockdown   = 5 UMETA(DisplayName = "击倒坠地"),
	DownLoop    = 6 UMETA(DisplayName = "倒地挣扎"),
	GetUp        = 7  UMETA(DisplayName = "起身爬起"),
	ChargeStart  = 8  UMETA(DisplayName = "冲刺蓄力起冲"),
	ChargeLoop   = 9  UMETA(DisplayName = "鹿角加速冲刺"),
	ChargeImpact     = 10 UMETA(DisplayName = "冲撞甩头重击"),
	CustomSkill      = 11 UMETA(DisplayName = "首领技能预留"),
	Death            = 12 UMETA(DisplayName = "死亡倒地"),
	MeleeDoubleStomp = 13 UMETA(DisplayName = "近战双蹄蹬踏"),
	BrazierFireCast  = 14 UMETA(DisplayName = "摇头火碗连射"),
	SpinHindKick     = 15 UMETA(DisplayName = "旋身后蹄飞踢"),
};

/**
 * Native UE 5.8 C++ Animation State Machine & Real-Time Wind/Motion Ribbon Physics for LORD 「烬角圣鹿 (SK_AshenHornbearer)」:
 *
 * - Zero AnimBlueprint NodeData dependency (custom FAnimInstanceProxy + FAnimNode_SequenceEvaluator_Standalone).
 * - Continuous 3-way quadruped locomotion blending: Idle (4.00s) <-> Walk (1.40s, 190 cm/s) <-> Run (0.76s, 480 cm/s)
 *   plus LOD-safe mesh-space crossfades across HitReact, Stun, Knockdown -> DownLoop -> GetUp, CustomSkill, and Death.
 * - Client-only real-time 60Hz (4-substep Verlet) world-space physics driving all 6 antler red silk ribbon chains
 *   (30 bones: ribbon_{l,r}_outer_{a,b}_01..05, ribbon_{l,r}_inner_01..05):
 *     * Responds naturally to ambient shifting wind gusts + traveling silk flutter waves (even while standing Idle).
 *     * Responds dynamically to antler/head motion inertia, locomotion slipstream drag, hit recoil, stun sway,
 *       and knockdown/death collapses with strict ground-plane drape clamping (never clips underground or explodes).
 *     * Zero overhead on NM_DedicatedServer and cleanly frozen while Frozen or Petrified.
 */
UCLASS(Transient, BlueprintType)
class FPSGAME_API UAshenHornbearerAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	static constexpr int32 NumRibbonChains   = 6;
	static constexpr int32 SegmentsPerRibbon = 5;
	static constexpr float RefWalkSpeedCms   = 190.f;
	static constexpr float RefRunSpeedCms    = 480.f;
	static constexpr float RefChargeSpeedCms = 860.f;

	UAshenHornbearerAnimInstance();

	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Smoothly switches state-machine clip (for Idle/Walk/Run, call UpdateLocomotionMetrics instead). */
	void TransitionToState(EAshenHornbearerAnimState NewState, UAnimSequence* OverrideClip = nullptr, float BlendSeconds = 0.16f, float StartTime = 0.f);

	/** Drives continuous Idle <-> Walk <-> Run blending from real horizontal speed + angular yaw rate. */
	void UpdateLocomotionMetrics(float EffectiveSpeed2D, float YawRateDegPerSec, bool bChaseIntent, float DeltaSeconds);

	/** Updates world-space focus point for subtle noble head/neck gaze tracking while standing/moving. */
	void SetGazeTargetWorld(bool bHasTarget, const FVector& WorldPoint);

	/** Cleanly freezes procedural ribbon wind & gaze while Frozen or Petrified. */
	void SetControlFrozen(bool bInFrozen) { bControlFrozen = bInFrozen; }

	/** Sets current world floor Z underneath the stag so knocked-down/dead ribbons drape cleanly onto terrain. */
	void SetGroundFloorZ(float InFloorZ) { GroundFloorZ = InFloorZ; }

	/** Returns active animation state. */
	EAshenHornbearerAnimState GetAnimState() const { return State; }

	/** Returns current primary clip play length (safe fallback if clip not yet imported). */
	float GetStateClipLength(EAshenHornbearerAnimState InState) const;

	// ── 15 Dedicated 60fps State-Machine & Boss Combat Clips (auto-loaded from /Game/Monsters/AshenHornbearer/Animations/) ──
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> IdleClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> WalkClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> RunClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> HitReactClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> StunClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> KnockdownClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> DownLoopClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> GetUpClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> ChargeStartClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> ChargeLoopClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> ChargeImpactClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> MeleeDoubleStompClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> BrazierFireCastClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> SpinHindKickClip;
	UPROPERTY(EditDefaultsOnly, Category = "AshenHornbearer|Clips") TObjectPtr<UAnimSequence> DeathClip;

	// ── Live proxy-read state fields (written exclusively on GameThread in NativeUpdateAnimation) ──
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> PrimaryClip;
	EAshenHornbearerAnimState State = EAshenHornbearerAnimState::Idle;
	float PrimaryTime = 0.f;
	float IdleTime = 0.f;
	float WalkTime = 0.f;
	float RunTime = 0.f;
	float MoveAlpha = 0.f;
	float RunAlpha = 0.f;
	float RequestedBlendSeconds = 0.16f;
	uint32 TransitionSerial = 0;

	// Procedural overlays consumed by FAshenHornbearerAnimProxy
	float GazeYawDeg = 0.f;
	float GazePitchDeg = 0.f;
	float TurnLeanRollDeg = 0.f;
	bool bProceduralActive = true;
	bool bControlFrozen = false;

	// Live world-space solved segment directions (converted to component-space in GameThread) for all 6x5 red ribbons!
	FVector RibbonTargetDirCS[NumRibbonChains][SegmentsPerRibbon];
	float RibbonPhysicsBlend = 0.f;
	bool bRibbonPhysicsValid = false;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	struct FRibbonVerletChain
	{
		FVector Pos[SegmentsPerRibbon + 1];
		FVector Prev[SegmentsPerRibbon + 1];
		float SegLen[SegmentsPerRibbon];
		bool bInitialized = false;
	};

	void EnsureDefaultClipsLoaded();
	void StepRibbonVerletPhysics(float DeltaSeconds);
	UAnimSequence* ResolveClipForState(EAshenHornbearerAnimState InState) const;

	bool bDefaultClipsSearched = false;
	bool bHasGazeTarget = false;
	FVector GazeTargetWorld = FVector::ZeroVector;
	float GroundFloorZ = 0.f;
	float WindClockSec = 0.f;
	float CachedSpeed2D = 0.f;
	float CachedYawRateDeg = 0.f;
	FVector PrevActorPos = FVector::ZeroVector;
	bool bHasPrevActorPos = false;
	bool bRibbonRootBonesCached = false;
	int32 CachedRibbonRootBoneIdx[NumRibbonChains];
	FRibbonVerletChain RibbonChains[NumRibbonChains];
};
