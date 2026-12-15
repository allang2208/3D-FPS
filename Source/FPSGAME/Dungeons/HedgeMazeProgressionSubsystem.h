#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "../Tasks/TaskTrackingSubsystem.h"
#include "HedgeMazeProgressionSubsystem.generated.h"

class AHedgeMazeDungeonGenerator;
class APawn;

/**
 * Progression & Top-Left HUD Task Tracker / J-Key Quest Journal source (ITaskTrackingSource)
 * for Hedge Maze (L_HedgeMaze_Subject).
 *
 * Mirrors UMineCavernProgressionSubsystem's zero-spoiler tactical tracking style:
 *   - Title: "树篱迷宫"
 *   - Area:  Live room display name resolved from AHedgeMazeDungeonGenerator::GetMapRooms()
 *   - Objective & Hint: Context-aware per room role (Camp / Warmup / Divergence Hub /
 *     Transition Courtyard / Theme Courtyard / Convergence Hub / Boss Arena / Treasure Vault)
 *     and live portcullis lock state (IsRoomEncounterLocked).
 *   - Dedicated-server safe: zero UI/HUD work on NM_DedicatedServer; clients automatically
 *     bind when OnRep_NetworkSeed rebuilds the identical layout locally.
 */
UCLASS()
class FPSGAME_API UHedgeMazeProgressionSubsystem : public UTickableWorldSubsystem, public ITaskTrackingSource
{
	GENERATED_BODY()

public:
	static const FName HedgeMazeTaskId;

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override;

	UFUNCTION(BlueprintCallable, Category = "HedgeMaze")
	static UHedgeMazeProgressionSubsystem* Get(const UWorld* World);

	/** Bound automatically by AHedgeMazeDungeonGenerator at the end of GenerateWithSeed(). */
	void BindGenerator(AHedgeMazeDungeonGenerator* InGenerator);
	void UnbindGenerator(AHedgeMazeDungeonGenerator* InGenerator);
	bool HasActiveHedgeMaze() const { return BoundGenerator.IsValid(); }

	// =========================================================================
	// ITaskTrackingSource (Top-Left HUD Quest Tracker + J-Key Quest Journal)
	// =========================================================================
	virtual void AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
	virtual void AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
	virtual bool ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const override;

	/** Builds the live top-left tracker card for Viewer at WorldPosition (exposed for deterministic QA checks). */
	bool BuildTrackingView(const FVector& PlayerPos, int32& InOutLastNodeId, FTrackedTaskView& Out) const;

	/** Headless QA helper: evaluates the top-left tracker card at WorldLocation and returns JSON summary. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|QA")
	FString DebugBuildTrackingSummaryForLocation(const FVector& WorldLocation) const;

	/** Headless QA helper: dumps bound generator rooms & sample tracker cards across key spine/theme nodes as JSON. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|QA")
	FString DebugDumpStateJson() const;

private:
	void EnsureLocalTaskSelected();
	int32 ResolveRoomNodeAtPosition(const FVector& Pos, int32 FallbackNodeId) const;

	TWeakObjectPtr<AHedgeMazeDungeonGenerator> BoundGenerator;
	TMap<TWeakObjectPtr<const APawn>, int32> ViewerLastRoom;
	float PollAccumSec = 0.0f;
	bool bAutoSelectedLocalTask = false;
};
