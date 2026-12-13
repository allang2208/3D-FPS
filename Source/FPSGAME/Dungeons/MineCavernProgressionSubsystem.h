#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "../Tasks/TaskTrackingSubsystem.h"
#include "MineCavernProgressionSubsystem.generated.h"

class AActor;
class ADungeonRandomEventNode;
class AMineCavernDungeonGenerator;
class AMineCavernPortcullisGate;
class UStaticMeshComponent;

/** Replicated per-room progression & gate summary stored on AMineCavernDungeonGenerator so clients stay 100% in sync. */
USTRUCT(BlueprintType)
struct FPSGAME_API FMineCavernRoomProgressRep
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	int32 NodeId = INDEX_NONE;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	FName RoomCode = NAME_None;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	FString DisplayName;

	/** "camp" | "small_transition" | "fixed_theme_1" | "fixed_theme_2" | "convergence_hub" | "stage_boss" */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	FString Role;

	/** "Entry" | "Main" | "Left" | "Right" | "Convergence" | "Boss" */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	FString BranchTag;

	/** True when this small room rolled a red-glow high-risk event that locks its exit portcullis until resolved. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bHasCrimsonEventLock = false;

	/** True when this small room rolled an optional gold-glow event (never locks exit). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bHasGoldEvent = false;

	/** Display name of the spawned random event (e.g. "恶魔雕像", "炸药储藏库"). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	FString EventDisplayName;

	/** True once the room's random event choice has been resolved (or none existed). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bEventResolved = false;

	/** True while a small-room event combat (e.g. Broken Crystal Dagger Option 1/2) actively locks the exit portcullis. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bEventCombatLocked = false;

	/** True for large theme rooms (R10, R11, R12) whose gates lock until monsters/boss are cleared. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bIsThemeCombatRoom = false;

	/** True once a player has entered the theme combat room and sealed its entry/exit iron portcullises. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bEncounterActive = false;

	/** True once the theme room's combat objective is cleared and its iron gates have opened. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bRoomCleared = false;

	/** True when no live monsters have been registered yet (placeholder mode for upcoming monster authoring). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bUsesMonsterPlaceholder = true;

	/** Live defeat progress; TargetKillCount==0 means placeholder mode (displays 0/1 placeholder until configured). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	int32 KilledCount = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	int32 TargetKillCount = 0;

	/** Optional override objective label supplied by future monster spawners via ConfigureThemeRoomEncounter(). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	FString CustomObjectiveText;

	/** Optional override hint text supplied by future monster spawners via ConfigureThemeRoomEncounter(). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	FString CustomHintText;
};

/**
 * Authoritative & replicated progression, iron-gate lock controller, monster-encounter developer interface,
 * and top-left HUD Task Tracker (ITaskTrackingSource) for White Cliffs Quarry Cavern (L_QuarryCavern_Subject).
 *
 * Progression Rules:
 *  1. Red-glow high-risk events (IsHighRiskCrimsonEvent): lock the room's exit iron portcullis until a choice is committed.
 *  2. Gold-glow events: never lock doors; players freely choose whether to interact or skip.
 *  3. Large theme rooms (R10, R11, R12): match Abandoned Facility's ADungeonThemeEncounter pattern:
 *       - Entry iron portcullis stays open until a player enters, then seals Entry-Only (late teammates can walk in).
 *       - Exit iron portcullis (R10/R11) and Reward Vault portcullis (R12) remain sealed until room monsters/boss are cleared.
 *       - Exposes clean C++/Blueprint APIs (ConfigureThemeRoomEncounter / RegisterThemeRoomMonster /
 *         ReportThemeRoomMonsterKilled / MarkThemeRoomCleared) + top-left tracker placeholders ready for future monster authoring.
 */
UCLASS()
class FPSGAME_API UMineCavernProgressionSubsystem : public UTickableWorldSubsystem, public ITaskTrackingSource
{
	GENERATED_BODY()

public:
	static const FName MineCavernTaskId;

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override;

	static UMineCavernProgressionSubsystem* Get(const UWorld* World);

	/** Bound automatically by AMineCavernDungeonGenerator at the end of SpawnSolvedLayout(). */
	void BindGenerator(AMineCavernDungeonGenerator* InGenerator);
	void UnbindGenerator(AMineCavernDungeonGenerator* InGenerator);

	/** Registers a spawned iron portcullis gate for a room (Entry or Exit). */
	void RegisterRoomGate(FName RoomCode, AMineCavernPortcullisGate* Gate, bool bIsEntryGate);
	bool HasRoomEntryGate(FName RoomCode) const;
	bool HasRoomExitGates(FName RoomCode) const;

	/** Registers R12's Reward Vault portcullis leaf mesh so it lifts cleanly when R12 is cleared. */
	void RegisterBossRewardPortcullis(UStaticMeshComponent* LeafComp);

	/** Registers a small room's spawned random event node and binds its resolution delegate if Crimson. */
	void RegisterRoomEventNode(FName RoomCode, ADungeonRandomEventNode* EventNode);

	/** Called when a room's crimson high-risk event choice resolves on authority; immediately opens its exit gate. */
	void NotifyCrimsonEventResolved(FName RoomCode, ADungeonRandomEventNode* EventNode);

	/** Locks BOTH incoming Entry (Entry-Only seal) & Exit iron portcullises for event-triggered combat until all monsters clear. */
	void LockRoomExitForEventCombat(FName RoomCode, const FText& ObjectiveText, const TArray<AActor*>& TrackedEnemies);

	/** Unlocks incoming Entry & Exit iron portcullises once event-triggered combat / covenant dialogue completes. */
	void UnlockRoomExitForEventCombat(FName RoomCode);

	// =========================================================================
	// Developer Interface for Future Theme-Room Monster Placement (R10/R11/R12)
	// =========================================================================

	/** Customizes the top-left tracker objective wording & target count for a theme room ("R10", "R11", "R12"). */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Encounter")
	void ConfigureThemeRoomEncounter(
		FName RoomCode,
		const FText& ObjectiveText,
		const FText& HintText,
		int32 TargetKillCount);

	/** Registers a spawned monster or boss into RoomCode; subsystem tracks kills & auto-unlocks all gates on clear! */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Encounter")
	void RegisterThemeRoomMonster(FName RoomCode, AActor* Monster, bool bIsBoss = false);

	/** Batch-registers multiple monsters into RoomCode. */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Encounter")
	void RegisterThemeRoomMonsters(FName RoomCode, const TArray<AActor*>& Monsters);

	/** Manual kill-increment hook for custom spawners that manage monster lifetimes externally. */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Encounter")
	void ReportThemeRoomMonsterKilled(FName RoomCode, int32 Delta = 1);

	/** Immediately marks a theme room ("R10", "R11", "R12") cleared and smoothly opens its Entry + Exit (+ Vault) gates. */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Encounter")
	void MarkThemeRoomCleared(FName RoomCode);

	/** Unlocks every active portcullis gate in the cavern (dev/QA helper). */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Encounter")
	void UnlockAllGatesForDebug();

	/** Teleports the local/authority player safely into any generated cavern room on the current random seed. */
	bool TeleportPlayerToRoomForDebug(const FString& RoomQuery, bool bPreferCenter, FString& OutStatus);

	UFUNCTION(BlueprintPure, Category = "MineCavern|Encounter")
	bool IsThemeRoomCleared(FName RoomCode) const;

	UFUNCTION(BlueprintPure, Category = "MineCavern|Encounter")
	bool IsThemeRoomEncounterActive(FName RoomCode) const;

	UFUNCTION(BlueprintPure, Category = "MineCavern|Encounter")
	bool IsCrimsonEventResolved(FName RoomCode) const;

	bool IsEventCombatLocked(FName RoomCode) const
	{
		const auto* Progress = FindProgressConst(RoomCode);
		return Progress && Progress->bEventCombatLocked;
	}

	/** Queries the exact world-space bounding box & center of a generated room (R10/R11/R12/M1..M8) for monster spawning. */
	UFUNCTION(BlueprintPure, Category = "MineCavern|Encounter")
	bool GetGeneratedRoomBounds(FName RoomCode, FBox& OutBounds, FVector& OutCenter) const;

	/** Returns a JSON diagnostic snapshot of all rooms, gate states, and tracker views (used by automated QA). */
	UFUNCTION(BlueprintCallable, Category = "MineCavern|Debug")
	FString DebugDumpStateJson() const;

	// =========================================================================
	// ITaskTrackingSource (Top-Left HUD Quest Tracker + J-Key Quest Journal)
	// =========================================================================
	virtual void AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
	virtual void AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
	virtual bool ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const override;

	/** Builds the live top-left tracker card for Viewer at WorldPosition (exposed for deterministic QA checks). */
	bool BuildTrackingView(const FVector& PlayerPos, int32& InOutLastNodeId, FTrackedTaskView& Out) const;

private:
	struct FRoomRuntimeBinding
	{
		FName RoomCode = NAME_None;
		TWeakObjectPtr<AMineCavernPortcullisGate> EntryGate;
		TArray<TWeakObjectPtr<AMineCavernPortcullisGate>> ExitGates;
		TWeakObjectPtr<ADungeonRandomEventNode> EventNode;
		FDelegateHandle ResolvedHandle;
		TArray<TWeakObjectPtr<AActor>> TrackedMonsters;
		TSet<TWeakObjectPtr<AActor>> CountedDeadMonsters;
		TArray<TWeakObjectPtr<AActor>> EventCombatMonsters;
	};

	void PollAuthorityEncounters();
	void UpdateBossRewardPortcullis(float DeltaTime);
	void EnsureLocalTaskSelected();
	void PushProgressToGenerator();
	FMineCavernRoomProgressRep* FindProgressMutable(FName RoomCode);
	const FMineCavernRoomProgressRep* FindProgressConst(FName RoomCode) const;
	const TArray<FMineCavernRoomProgressRep>& GetAuthoritativeOrReplicatedProgress() const;
	int32 ResolveRoomNodeAtPosition(const FVector& Pos, int32 FallbackNodeId) const;
	FString FindNextThemeRoomName(int32 CurrentNodeId) const;
	bool AreAllMajorThemeRoomsCleared() const;
	void HandleCrimsonEventResolvedCallback(ADungeonRandomEventNode* Node);

	TWeakObjectPtr<AMineCavernDungeonGenerator> BoundGenerator;
	TMap<FName, FRoomRuntimeBinding> RoomBindings;
	TMap<TWeakObjectPtr<const APawn>, int32> ViewerLastRoom;

	TWeakObjectPtr<UStaticMeshComponent> BossRewardLeafComp;
	FVector BossRewardClosedRelLoc = FVector::ZeroVector;
	bool bBossRewardLocCaptured = false;
	float BossRewardOpenAlpha = 0.0f;

	float PollAccumSec = 0.0f;
	bool bAutoSelectedLocalTask = false;
	TArray<FMineCavernRoomProgressRep> EmptyProgressFallback;
};
