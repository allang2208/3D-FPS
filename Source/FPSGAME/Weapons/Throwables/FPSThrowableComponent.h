#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraShakeBase.h"
#include "Components/ActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StreamableManager.h"
#include "FPSThrowableComponent.generated.h"

class UAnimSequence;
class UAudioComponent;
class ULineBatchComponent;
class USceneComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
enum class EThrowableKind : uint8;

UENUM()
enum class EThrowableState : uint8
{
	Idle = 0,
	LoweringWeapon,
	HeldDrawing,
	HeldReady,
	HeldHolstering,
	DrawingPin,
	Cooking,
	Releasing,
	QuickThrowing,
	Cancelling,
	RestoringWeapon,
};

UENUM()
enum class EThrowableHeldLocomotion : uint8
{
	Idle = 0,
	Walk,
	Sprint,
};

/** Stage A: a soft preload before the cotter pin yields. */
UCLASS()
class FPSGAME_API UThrowablePinStrainShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

	float Age = 0.f;
	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& Info) const override;
	virtual void StartShakePatternImpl(const FCameraShakePatternStartParams&) override { Age = 0.f; }
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& Result) override;
	virtual bool IsFinishedImpl() const override { return Age >= 0.15f; }
	virtual void StopShakePatternImpl(const FCameraShakePatternStopParams&) override { Age = 0.15f; }
};

UCLASS()
class FPSGAME_API UThrowablePinStrainCameraShake : public UCameraShakeBase
{
	GENERATED_BODY()
public:
	UThrowablePinStrainCameraShake(const FObjectInitializer& Initializer);
};

/** Stage-B crisp COD break-free pin-pop tactile camera kick (roll torque + micro pitch dip + FOV snap). */
UCLASS()
class FPSGAME_API UThrowablePinPullShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

	float Age = 0.f;
	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& Info) const override;
	virtual void StartShakePatternImpl(const FCameraShakePatternStartParams&) override { Age = 0.f; }
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& Result) override;
	virtual bool IsFinishedImpl() const override { return Age >= 0.28f; }
	virtual void StopShakePatternImpl(const FCameraShakePatternStopParams&) override { Age = 0.28f; }
};

UCLASS()
class FPSGAME_API UThrowablePinPullCameraShake : public UCameraShakeBase
{
	GENERATED_BODY()
public:
	UThrowablePinPullCameraShake(const FObjectInitializer& Initializer);
};

/**
 * First-person skeletal arms mesh with local-space quintic pose crossfading AND rigid hand_r -> WPN_root
 * grip-lock (matching UKukriArmsMeshComponent::FinalizeBoneTransform) so XM-108 never floats, swims, or
 * detaches from the right palm across animations, crossfades, ModularOutfit swaps, or animation compression.
 */
UCLASS()
class FPSGAME_API UThrowableArmsMeshComponent : public USkeletalMeshComponent
{
	GENERATED_BODY()

public:
	void CapturePoseBlend(float DurationSeconds);
	void AdvancePoseBlend(float DeltaSeconds);
	void ClearPoseBlend();
	void SetWeaponGripLock(bool bLock) { bLockWeaponToHand = bLock; }

	virtual void FinalizeBoneTransform() override;

private:
	void CacheGripBones();

	TWeakObjectPtr<USkeletalMesh> CachedGripMesh;
	int32 HandRBoneIndex = INDEX_NONE;
	int32 WeaponBoneIndex = INDEX_NONE;
	bool bLockWeaponToHand = true;

	TArray<FTransform> BlendFromLocal;
	float BlendElapsed = 0.f;
	float BlendDuration = 0.f;
};

/**
 * Multiplayer-authoritative COD Quick-Throwable & Handheld Grenade controller attached to AFPSGAMECharacter.
 *
 * Interaction Contract:
 * 1) QuickBar (1-0) Mode (requires dragging XM-108 onto a QuickBar slot):
 *    - Tap QuickBar key (1-0)   -> instant COD QuickThrow (A_Throw_Frag_QuickThrow).
 *    - Hold QuickBar key (1-0)  -> pull pin + live Magic-style RED ballistic trajectory line & landing reticle.
 *    - Release QuickBar key     -> throw along exact predicted trajectory (or click LMB to throw immediately).
 *    - Right-Click while aiming -> re-pin & cancel cleanly (A_Throw_Frag_Cancel, 0 grenade lost).
 *
 * 2) Backpack Right-Click -> Handheld Equipped Mode:
 *    - Right-click XM-108 in backpack -> raises grenade into hand unpinned (HeldDraw -> HeldReady) with full
 *      locomotion animation matching (HeldIdle / HeldWalk / HeldSprint + strafe/landing/look inertia).
 *    - Tap LMB while holding    -> instant QuickThrow (A_Throw_Frag_QuickThrow).
 *    - Hold LMB while holding   -> pull pin + live RED ballistic trajectory line & landing reticle; release LMB to throw.
 *    - Right-Click while aiming -> re-pin & return smoothly to HeldReady (0 grenade lost).
 *    - Mouse Scroll / other QuickBar item -> holsters grenade cleanly back to equipped weapon.
 *
 * 3) Dedicated Server & Multiplayer Safety:
 *    - Zero 1P/3P meshes, animations, audio, or trajectory lines created on Dedicated Server.
 *    - Server-authoritative inventory reservation, atomic consumption on release, anti-cheat spawn clamp,
 *      death martyrdom drop, and 3P remote proxy synchronization.
 */
UCLASS(ClassGroup = (Custom), meta = (BlueprintSpawnableComponent))
class FPSGAME_API UFPSThrowableComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UFPSThrowableComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static bool BlocksWeaponAttack(const AActor* Pawn);
	/** True whenever throwable is active and stowing the player's equipped weapon/tactical devices (laser/flashlight). */
	static bool IsStowingEquipment(const AActor* Pawn);
	/** True ONLY while actively pulling pin, cooking, throwing, or cancelling (never during peaceful handheld idle). */
	static bool IsBlockingOtherHandActions(const AActor* Pawn);
	/** If Pawn is peacefully holding a grenade in hand (not pin-pulled/throwing), immediately drop it and restore normal equipment. */
	static bool DropHandheldForOtherAction(AActor* Pawn);
	static bool BlocksSprint(const AActor* Pawn);

	bool IsActive() const { return State != EThrowableState::Idle; }
	bool IsHandheldEquipped() const { return bHandheldMode && State != EThrowableState::Idle; }
	bool IsHandheldIdle() const
	{
		return bHandheldMode && (State == EThrowableState::HeldReady
			|| State == EThrowableState::HeldDrawing
			|| (State == EThrowableState::LoweringWeapon && bPendingEquipHandheld));
	}
	bool IsPinPullOrThrowing() const;
	bool IsCooking() const { return State == EThrowableState::Cooking || (State == EThrowableState::DrawingPin && bPinDetached); }
	EThrowableState GetState() const { return State; }

	/** Must be called at start of player equipment tick (same hook as UFPSPotionUseComponent::BeginEquipmentFrame). */
	void BeginEquipmentFrame();

	/** Right-click in backpack/compartment: equip grenade in hand (unpinned ready stance with idle/walk/sprint). */
	bool EquipHandheld(const FString& ItemId, const FString& Definition);

	/** Put away handheld grenade and restore the player's equipped weapon. */
	bool HolsterHandheld(bool bInstant = false);

	/** Triggered when pressing a QuickBar slot (1-0) bound to a throwable (tap = quick throw, hold = red aim line). */
	bool OnQuickSlotPressed(int32 QuickIndex, const FString& ItemId, const FString& Definition);
	/** Triggered when releasing a QuickBar slot (1-0). */
	bool OnQuickSlotReleased(int32 QuickIndex);

	/** Intercept LMB while holding or aiming grenade: tap = quick throw, hold = red aim line & throw on release. */
	bool HandlePrimaryPress();
	bool HandlePrimaryRelease();

	/** Intercept RMB while active: re-pin & cancel when drawing/cooking; suppress underlying gun ADS when holding. */
	bool HandleSecondaryPress();

	/** Priority interrupt / menu / death cleanup. */
	void Cancel(bool bInstant = false);

	/** Authority check when pawn dies while holding a live unpinned grenade (martyrdom drop). */
	void HandleOwnerDeathAuthority();

	/** Readout for HUD/tests: remaining fuse while cooking, or -1 if not cooking. */
	float GetCookRemainingSeconds() const;

	/** Under-crosshair HUD countdown readout once the safety pin is pulled until projectile release. */
	bool GetFuseCountdown(float& OutRemainingSeconds, float& OutTotalSeconds) const;

	/** Shared ballistic origin & launch velocity used by BOTH red trajectory preview and actual projectile spawn. */
	bool ComputeThrowLaunch(bool bOvercookedInHand, FVector& OutSpawnPos, FVector& OutAimDir, FVector& OutLaunchVel) const;

	/** Headless D3D12 QA helper: draws exact live red ballistic arc + landing ring + bounce preview on HostActor. */
	UFUNCTION(BlueprintCallable, Category = "Throwable|QA")
	static void DrawPreviewArcForQA(AActor* HostActor, FVector StartPos, FVector LaunchVel);

protected:
	UFUNCTION(Server, Reliable)
	void ServerSetHandheldVisual(bool bEquipped, uint8 InKind);

	UFUNCTION(Server, Reliable)
	void ServerBeginThrow(const FString& ItemId, FName Definition);

	UFUNCTION(Server, Reliable)
	void ServerReleaseThrow(FVector_NetQuantize SpawnPos, FVector_NetQuantizeNormal AimDir, float CookedSeconds, bool bOvercookedInHand);

	UFUNCTION(Server, Reliable)
	void ServerCancelThrow();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastThirdPersonThrow(uint8 EventKind, uint8 InKind);

	UFUNCTION()
	void OnRep_RemoteVisualState();

private:
	bool CanStartThrowableAction(bool bCloseInventoryIfOpen) const;
	bool BeginLocalThrow(const FString& ItemId, const FString& Definition, bool bHoldToCook, int32 TriggerQuickSlot, bool bFromPrimaryMouse);
	bool BeginThrowFromHandheld(int32 TriggerQuickSlot, bool bFromPrimaryMouse);
	bool EnsureVisualAssetsLoaded();
	void BuildFirstPersonRig();
	void ApplyVisualsForDefinition(const FString& Definition);
	void BeginEquipmentStow();
	void RestoreEquipment();
	void UpdateEquipmentStowVisual(float Weight);
	void SetArmsClip(UAnimSequence* Seq, bool bLoop, float StartTimeSec = 0.f, float BlendSeconds = 0.f);
	void SampleArmsPose(float ClipTimeSec);
	void UpdateHandheldLocomotion(float DeltaTime);
	void UpdateHandheldInertia(float DeltaTime);
	void ResetHandheldInertia();
	void EnterState(EThrowableState NewState, float BlendSeconds = 0.f, float StartClipTimeSec = 0.f);
	void UpdateGrenadePartsForState(float ClipTime);
	bool ShouldShowTrajectoryPreview() const;
	void UpdateTrajectoryPreview();
	void ClearTrajectoryPreview();
	void TriggerReleaseProjectile(bool bOvercookedInHand);
	void CompleteAfterThrow();
	void SpawnLocalDetachedSpoon();
	void SpawnLocalDetachedPinRing();
	void PlayLocalSound(USoundBase* Sound, float Volume = 1.f, float Pitch = 1.f);
	void PlayLocalCameraShake(TSubclassOf<UCameraShakeBase> ShakeClass, float Scale = 1.f) const;
	void FinishAndReset();

	void ExecuteServerRelease(const FVector& SpawnPos, const FVector& AimDir, float CookedSeconds, bool bOvercookedInHand, bool bMartyrdomDrop = false);
	void RefreshRemoteHeldMesh(bool bShow, EThrowableKind Kind);
	void UpdateThirdPersonProxy(float DeltaTime);

	// 1P Visual Components (Client / Listen-Server local owner only — never created on Dedicated Server)
	UPROPERTY(Transient)
	TObjectPtr<UThrowableArmsMeshComponent> ThrowableArms;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeldBody;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeldSpoon;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeldPinRingOnBody;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> HeldPinRingOnFinger;

	UPROPERTY(Transient)
	TObjectPtr<ULineBatchComponent> TrajectoryLines;

	// 3P Remote Proxy Mesh (visible in remote player's right hand while holding or throwing)
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> RemoteHeldMesh;
	float RemoteProxyTimer = 0.f;
	bool bRemotePersistentHold = false;

	// Non-invasive Equipment Stow Pivot (same pattern as UFPSPotionUseComponent)
	struct FEquipmentRoot
	{
		TWeakObjectPtr<USceneComponent> Root;
		TWeakObjectPtr<USceneComponent> Parent;
		FName Socket = NAME_None;
	};
	UPROPERTY(Transient)
	TObjectPtr<USceneComponent> EquipmentPivot;
	TArray<FEquipmentRoot> EquipmentRoots;

	// Preloaded Assets (Client-only)
	TSharedPtr<FStreamableHandle> AssetLoadHandle;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimDrawPinPull;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimCookIdle;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimRelease;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimQuickThrow;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimCancel;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimHeldDraw;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimHeldIdle;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimHeldWalk;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimHeldSprint;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimHeldHolster;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshFull;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshBody;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshSpoon;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshPinRing;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshPinRingFinger;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM440Full;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM440Body;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM440Spoon;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM440PinRing;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM440PinRingFinger;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM84XFull;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM84XBody;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM84XSpoon;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM84XPinRing;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> MeshM84XPinRingFinger;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SoundPinPull;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SoundSpoonPing;
	UPROPERTY(Transient) TObjectPtr<USoundBase> SoundThrowWhoosh;

	// Local 1P Animation & Locomotion State
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> ActiveArmsClip;
	bool bActiveArmsLoop = false;
	float ActiveArmsClipTime = 0.f;
	float CancelEntryClipTime = 0.f;
	EThrowableHeldLocomotion CurrentHeldLoco = EThrowableHeldLocomotion::Idle;
	float HeldGaitRate = 1.f;
	bool bWasGrounded = true;
	float PrevVerticalVel = 0.f;
	float LandDipOffset = 0.f;
	float LandDipVel = 0.f;
	FVector SmoothedSwayOffset = FVector::ZeroVector;
	FRotator SmoothedSwayRot = FRotator::ZeroRotator;
	FRotator LastControlRot = FRotator::ZeroRotator;
	bool bHasLastControlRot = false;
	float InventoryVerifyTimer = 0.f;

	// Local 1P State Machine
	EThrowableState State = EThrowableState::Idle;
	bool bHandheldMode = false;
	bool bPendingEquipHandheld = false;
	float StateElapsed = 0.f;
	float StowWeight = 0.f;
	float CookElapsed = 0.f;
	float InputHoldElapsed = 0.f;
	float ActiveFuseDuration = 3.5f;
	bool bInputHeld = false;
	bool bPrimaryHoldActive = false;
	bool bQuickThrowRequested = false;
	bool bPinStrainStarted = false;
	bool bPinDetached = false;
	bool bPinCleared = false;
	bool bProjectileReleased = false;
	bool bOwnsPrimaryRelease = false;
	int32 ActiveQuickSlot = INDEX_NONE;
	int32 LastDisplayedCookDeci = -1;
	FString LocalItemId;
	FString LocalDefinition;
	uint8 ActiveThrowableKind = 0;
	FString HandheldEquippedWeaponId;
	int32 HandheldEquippedWeaponSlot = INDEX_NONE;

	// Server-authoritative reservation state
	FString ServerReservedItemId;
	FName ServerReservedDef = NAME_None;
	double ServerReservedAt = -1.0;
	bool bServerThrowActive = false;

	// Replicated 3P visual state (late-join / relevancy re-entry + remote 3P laser/flashlight stowing!)
	UPROPERTY(ReplicatedUsing = OnRep_RemoteVisualState)
	uint8 bRepHandheldVisual = 0;

	UPROPERTY(ReplicatedUsing = OnRep_RemoteVisualState)
	uint8 RepHandheldKind = 0;

	UPROPERTY(ReplicatedUsing = OnRep_RemoteVisualState)
	uint8 bRepThrowActive = 0;
};
