#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "../Tasks/TaskTrackingSubsystem.h"
#include "../Tasks/IronMineQuestTypes.h"
#include "IronMineQuestSubsystem.generated.h"

class AActor;
class ACharacter;
class AColdSteelDoubleDoor;
class AIronMineAditMistVFX;
class ATemperateHillsWorld;
class ULevel;
struct FStreamableHandle;

/**
 * Manages the L_ForestPathVillage "Rebuild Redridge Iron Mine" quest line:
 *  - Switches IronMine_Compound between IronMine.Ruin and IronMine.Restored across
 *    L_ForestIronMine distance-streaming unload/reload cycles (host & clients)
 *  - Enforces UVillageInteriorLighting::ApplyVolumetricBudget on Iron Mine practical lights
 *  - Asynchronously preloads and spawns the ruined iron mine garrison (2 Witches, 4 Infected Dogs, 1 Hand-Brain)
 *  - Tracks authoritative lethal kills per slot (ignoring non-lethal destruction & streaming despawns)
 *  - Publishes unified HUD Tracker & Quest Journal snapshots via ITaskTrackingSource
 */
UCLASS()
class FPSGAME_API UIronMineQuestSubsystem : public UTickableWorldSubsystem, public ITaskTrackingSource
{
    GENERATED_BODY()
public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual bool DoesSupportWorldType(EWorldType::Type WorldType) const override;
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;

    void NotifyQuestStateChanged(ATemperateHillsWorld* WorldActor);

    static void AddRestoredEntryAssets(TArray<FSoftObjectPath>& Paths);
    bool PrepareRestoredEntry(ATemperateHillsWorld& Source, ULevel& Level, AActor& Anchor);
    bool IsRestoredEntry(const AActor* Anchor) const
    {
        return Anchor && Anchor == CompoundActor.Get() && bAppliedCompoundState && bAppliedRepaired;
    }

    // ITaskTrackingSource
    virtual void AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
    virtual void AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
    virtual bool ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const override;

private:
    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AActor> CompoundActor;
    TArray<TWeakObjectPtr<ACharacter>> SpawnedSlots;
    TArray<TWeakObjectPtr<AColdSteelDoubleDoor>> CampDoors;
    TWeakObjectPtr<AIronMineAditMistVFX> AditMistVFX;
    TSharedPtr<FStreamableHandle> MonsterPreload;

    bool bAssetsReady = false;
    bool bAppliedCompoundState = false;
    bool bAppliedRepaired = false;
    bool bCompoundNavInvoker = false;
    bool bInitializedObservedState = false;
    bool bObservedAllCleared = false;
    bool bLocalProximityFocusLatched = false;
    EIronMineQuestStage ObservedStage = EIronMineQuestStage::Locked;
    uint32 ObservedGeneration = MAX_uint32;
    double NextTickAt = 0.0;
    double NextActorScanAt = 0.0;
    double NextAssetRetryAt = 0.0;
    int32 AssetFailures = 0;
    FDelegateHandle LevelAddedHandle;

    void HandleLevelAddedToWorld(ULevel* Level, UWorld* World);
    void ResolveWorldActors();
    void ApplyCompoundState(bool bRepaired);
    void SyncCampDoors(bool bRepaired);
    void DestroyCampDoors();
    void SyncAditMistVFX(bool bRepaired);
    void DestroyAditMistVFX();
    void RequestMonsterAssets();
    void OnMonsterAssetsLoaded();
    void UpdateAuthorityGarrison();
    void SpawnSlotMonster(int32 SlotIndex);
    void DespawnAllMonsters();
    bool IsAnyPlayerNearIronMine(float RadiusCm) const;
    bool IsLocalPlayerNearIronMine(float RadiusCm) const;
    bool IsLocalPlayerNearVillage(float RadiusCm) const;
    void TickLocalProximityFocus();
    void AppendQuestView(const APawn* Viewer, TArray<FTrackedTaskView>& Out, ETaskViewPurpose Purpose);
};
