#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/NetSerialization.h"
#include "M1911DeadeyeBountyComponent.generated.h"

class AActor;
class UColdSteelStatusModel;
class UMaterialInstanceDynamic;
class USkinnedMeshComponent;
class USoundBase;
struct FStreamableHandle;

USTRUCT()
struct FM1911DeadeyeState
{
	GENERATED_BODY()

	// Canonical sorted InstanceIds of the currently active Deadeye Bounty M1911 pistol(s) (1 in single/lone-left, 2 in dual-wield).
	UPROPERTY() FString TrackedInstanceA;
	UPROPERTY() FString TrackedInstanceB;
	UPROPERTY() uint8 Stacks = 0; // 0..6 shared across single or dual-wield Deadeye Bounty (6 lit -> 7th Finale armed)
	UPROPERTY() uint8 FinaleCounter = 0;
	UPROPERTY() bool bLastFinaleWasWeakpoint = false;
	UPROPERTY() double GripSurgeEndServerTime = 0.0; // > Now => 6s "死眼余势" (+10% MoveSpeed, -15% Recoil)
	UPROPERTY() FString GripSurgeInstanceId;
	UPROPERTY() uint32 Revision = 0;
};

/** Lightweight read-only HUD snapshot for the unified Deadeye Bounty bar (zero heap allocations). */
struct FM1911DeadeyeHUDHand
{
	int32 Stacks = 0;           // 0..6 currently lit bullets
	bool bArmed = false;        // true when Stacks >= 6 (7th round Finale armed)
	bool bLeftHand = false;     // always false for unified centered bar
	int32 LastLitIndex = -1;    // 0..6 most recently ignited bullet index
	float IgnitionAge = 99.f;   // seconds since LastLitIndex ignited
	float FinaleAge = 99.f;     // seconds since 7th Finale burst triggered
	bool bFinaleWeakpoint = false;
};

/**
 * Server-authoritative Legendary system for M1911 "死眼赏金Deadeye Bounty" (`m1911_deadeye_bounty`)
 * & companion Special grip "死眼防滑纹" (`m1911_deadeye_grip`):
 *  - Supports Single-Wield (1P/3P), Lone Left-Hand, Legacy Dual-Wield, and MW19 Dual Akimbo on ONE unified shared 7-round bar.
 *  - Each critical hit adds +20% crit damage, stacking up to 7 stacks (+140% max); non-crit hits never break stacks.
 *    Crits 1..6 light brass cartridge rounds 1..6 (+20%..+120% crit damage) and arm round #7 ("最后一发").
 *  - Round #7 (Finale, 7th stack = +140% crit damage):
 *      * Hitting a non-weakpoint body part counts as a guaranteed critical hit (+140% crit damage).
 *      * Hitting a weakpoint / crit zone doubles the final settled damage (x2.0 on top of +140% crit damage).
 *      * Consuming the Finale on confirmed hit flashes all 7 rounds gold across both guns & HUD and resets stacks to 0.
 *  - Switching weapons, unequipping/swapping an active M1911, removing the Deadeye body mod, or owner death resets stacks to 0.
 *  - Drives `DeadeyeLit`, `DeadeyeArmed`, `AdsDim` on `M_N9_DeadeyePips` in unison across all active Deadeye meshes (zero-op on DedicatedServer).
 */
UCLASS(ClassGroup=(Weapons), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UM1911DeadeyeBountyComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	static constexpr int32 MaxStacks = 7;
	static constexpr int32 FinaleTriggerStacks = 6; // 6 lit -> 7th bullet is the Finale ("最后一发")
	static constexpr float CritDamageBonusPerStack = 0.20f;
	static constexpr float FinaleWeakpointFinalDamageMult = 2.0f;
	static constexpr float GripSurgeDurationSeconds = 6.0f;
	static constexpr float GripSurgeMoveSpeedMultiplier = 1.10f;
	static constexpr float GripSurgeRecoilMultiplier = 0.85f;
	static constexpr float IgnitionAnimSeconds = 0.42f;
	static constexpr float FinaleBurstSeconds = 0.68f;

	static constexpr const TCHAR* HUDMaterialPath =
		TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/HUD/M_N9DE_DeadeyeHUD.M_N9DE_DeadeyeHUD");

	static constexpr const TCHAR* ParamLit = TEXT("DeadeyeLit");
	static constexpr const TCHAR* ParamArmed = TEXT("DeadeyeArmed");
	static constexpr const TCHAR* ParamAdsDim = TEXT("AdsDim");
	static constexpr const TCHAR* StatusMark = TEXT("m1911DeadeyeMark");
	static constexpr const TCHAR* StatusFinale = TEXT("m1911DeadeyeFinale");
	static constexpr const TCHAR* StatusGripSurge = TEXT("m1911DeadeyeGripSurge");

	static constexpr const TCHAR* TallyCueSoundPath =
		TEXT("/Game/Weapons/AzureRunesword20260913/Sword_Hit.Sword_Hit");
	static constexpr const TCHAR* FinaleCueSoundPath =
		TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_A.SW_N9DE_FinalePing_A");
	static constexpr const TCHAR* FinalePingASoundPath =
		TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_A.SW_N9DE_FinalePing_A");
	static constexpr const TCHAR* FinalePingDSoundPath =
		TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_D.SW_N9DE_FinalePing_D");
	static constexpr const TCHAR* FinalePingA3DSoundPath =
		TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_A_3D.SW_N9DE_FinalePing_A_3D");
	static constexpr const TCHAR* FinalePingD3DSoundPath =
		TEXT("/Game/Weapons/M1911/DeadeyeBounty_20261227/Audio/SW_N9DE_FinalePing_D_3D.SW_N9DE_FinalePing_D_3D");

	UM1911DeadeyeBountyComponent();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	void Configure(const UColdSteelStatusModel* InProfile);
	void NotifyWorldWeaponChanged();
	void HandleOwnerDeath();

	// Server-authoritative combat hooks (ring-buffer deduplicated per FireSequence for dual-wield interleaved piercing rounds)
	void AddCritStackAuthority(const FString& WeaponInstance, uint32 FireSequence, AActor* Victim);
	bool ConsumeFinaleOnHitAuthority(const FString& WeaponInstance, uint32 FireSequence, const FVector& ImpactPoint, bool bWasWeakpoint, AActor* Victim);

	// Query helpers
	int32 StacksFor(const FString& WeaponInstance) const;
	bool IsFinaleArmedFor(const FString& WeaponInstance) const;
	int32 MaxActiveStacks() const;
	bool HasAnyFinaleArmed() const;
	bool IsActiveEquipped() const;
	float GripSurgeRemainingSeconds() const;
	bool IsGripSurgeActive() const { return GripSurgeRemainingSeconds() > 0.f; }
	void GetHUDDisplayState(TArray<FM1911DeadeyeHUDHand, TInlineAllocator<2>>& OutHands) const;
	/** Unified local-player GPU MID for M_N9DE_DeadeyeHUD (always nullptr on DedicatedServer or remote proxies). */
	UMaterialInstanceDynamic* HUDMaterial(bool bLeftHand = false) const;

	static float MoveSpeedMultiplierFor(const AActor* Owner);
	static float RecoilMultiplierFor(const AActor* Owner);
	static bool IsValidCountedVictim(const AActor* Victim, const AActor* Shooter);

private:
	UPROPERTY(ReplicatedUsing=OnRep_State) FM1911DeadeyeState State;
	UFUNCTION() void OnRep_State();

	UFUNCTION(NetMulticast, Unreliable) void MulticastFinaleCue(FVector_NetQuantize ImpactPoint, bool bWasWeakpoint);

	TWeakObjectPtr<const UColdSteelStatusModel> Profile;

	// Authority-only FireSequence ring buffer: safely deduplicates piercing hits even when dual-wield L/R bullets arrive out of order.
	static constexpr int32 FireSeqRingSize = 8;
	uint32 RecentFireSeqs[FireSeqRingSize] = {};
	uint8 RecentFireSeqHead = 0;

	// Client-side local animation state for the unified HUD bar & synchronized gun-body pips
	struct FSharedAnimTracker
	{
		uint8 LastStacks = 0;
		uint8 LastFinaleCounter = 0;
		int32 LastLitIndex = -1;
		double LastLitTime = -100.0;
		double LastFinaleTime = -100.0;
		bool bLastFinaleWeakpoint = false;
	};
	FSharedAnimTracker SharedAnim;
	int32 LastNotifiedStacks = -1;
	bool bLastNotifiedArmed = false;
	bool bLastNotifiedGripSurge = false;
	double LastNotifiedGripSurgeEnd = 0.0;
	bool bReceivedInitialState = false;
	bool bPipsCachesDirty = true;

	// Cached per-mesh Pips MIDs with dirty-checked scalar values (zero per-frame GetComponents/FString allocs or 120 Hz RT spam)
	struct FPipsMIDCache
	{
		TWeakObjectPtr<USkinnedMeshComponent> Mesh;
		TWeakObjectPtr<const USkeletalMesh> Asset;
		int32 SlotIdx = INDEX_NONE;
		TWeakObjectPtr<UMaterialInstanceDynamic> MID;
		float LastLit = -1.f;
		float LastArmed = -1.f;
		float LastAdsDim = -1.f;
	};
	TArray<FPipsMIDCache, TInlineAllocator<4>> PipsCaches;

	// Local-player-only unified HUD shader MID
	UPROPERTY(Transient) mutable TObjectPtr<UMaterialInstanceDynamic> HUDMaterialMID;
	mutable TSharedPtr<FStreamableHandle> HUDLoad;
	void LoadHUD() const;

	// Async-preloaded Tally & M1-Garand-inspired A/D Finale ping SoundWaves (1P stereo & 3P spatial mono; zero on DedicatedServer)
	UPROPERTY(Transient) mutable TObjectPtr<USoundBase> TallyCueSound;
	UPROPERTY(Transient) mutable TObjectPtr<USoundBase> FinalePingA;
	UPROPERTY(Transient) mutable TObjectPtr<USoundBase> FinalePingD;
	UPROPERTY(Transient) mutable TObjectPtr<USoundBase> FinalePingA3D;
	UPROPERTY(Transient) mutable TObjectPtr<USoundBase> FinalePingD3D;
	mutable TSharedPtr<FStreamableHandle> AudioLoad;
	void LoadFinaleAudio() const;

	const UColdSteelStatusModel* ResolveModel() const;
	double ServerClock() const;
	bool HasDeadeyeGripOnInstance(const FString& InstanceId) const;
	FString FindAnyActiveDeadeyeGripInstance() const;
	void CollectActiveDeadeyeHands(TArray<TPair<FString, bool>, TInlineAllocator<2>>& OutHands) const;
	void ResolveCanonicalActiveInstances(FString& OutA, FString& OutB) const;
	bool SyncTrackedInstancesAuthority();
	bool IsTrackedInstance(const FString& InstanceId) const;
	bool HasAnyTrackedInstance() const { return !State.TrackedInstanceA.IsEmpty() || !State.TrackedInstanceB.IsEmpty(); }
	bool HasRecentFireSeq(uint32 FireSequence) const;
	void RecordRecentFireSeq(uint32 FireSequence);
	void ResetRecentFireSeqs();
	void SyncLocalAnimTrackers(bool bPlayLocalTallyCue, bool bSuppressAnim = false);
	void PlayLocalTallySound(int32 NewStacks) const;
	void PlayFinaleSound(const FVector& ImpactPoint, bool bWasWeakpoint) const;
	void RebuildPipsCaches();
	void UpdatePipsMIDs();
	void NotifyStatusTilesIfChanged(bool bForce = false);
	void RefreshTickState();
};
