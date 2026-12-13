#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "../Tasks/TaskTrackingSubsystem.h"
#include "../Tasks/VillageRebuildQuestTypes.h"
#include "VillageRebuildQuestSubsystem.generated.h"

class AActor;
class AMinerZombie;
class APlayerController;
class ATemperateHillsWorld;
class AVillageCarpenterResident;

/**
 * Authoritative + client-side coordinator for Main Quest Chapter 1 ("重建村庄"):
 *   - Part 1 (修复能源魔晶): East Gate ambush (downed Craftsman Lawrence + 1 Lantern Miner + 3 Pickaxe Miners),
 *     hold-[E] First Aid, forced rescue dialogue, Golden High-Energy Crystal Block handoff, Nun hand-in ->
 *     auto-unlock "修复水晶" & trigger Village Construction Panel Tutorial.
 *   - Part 2 (重建铁匠铺和木工工坊): Nun woodcutting axe gift, 20 wood gathering, Blacksmith & Carpenter repair
 *     (10 wood each), and shop/workbench intro dialogues with Blacksmith Fox & Carpenter Lawrence.
 */
UCLASS()
class FPSGAME_API UVillageRebuildQuestSubsystem : public UTickableWorldSubsystem, public ITaskTrackingSource
{
    GENERATED_BODY()
public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual bool DoesSupportWorldType(EWorldType::Type WorldType) const override;
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;

    // ITaskTrackingSource
    virtual void AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
    virtual void AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out) override;
    virtual bool ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const override;

    void NotifyWorldStateChanged(ATemperateHillsWorld* WorldActor);

    // Static queries shared with First Aid, HUD Hints, Vitals, and Dialogue UI
    static bool IsAmbushLawrence(const AActor* Actor);
    static bool CanFirstAidAmbushLawrence(const UWorld* World, const AActor* Artisan, FString* OutBlockedReason = nullptr);
    static bool IsEnergyCrystalTechUnlocked(const UWorld* World);
    static int64 CountCarriedWood(const APlayerController* PC);

    // Authoritative quest actions invoked by UChapelDialogueComponent
    bool HandleLawrenceAcceptCrystalAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunCrystalHandInAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunAxeBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleArtisanIntroAckAuthority(APlayerController* PC, bool bCarpenter, FString& OutMessage);
    void HandleAmbushLawrenceDialogueClosedAuthority();
    void MarkPanelTutorialSeenAuthority();

    // Live top-center tutorial-style guidance banner (consumed by UColdSteelTutorialBanner)
    bool ReadBannerView(const APlayerController* LocalPC, FString& OutBadge, FString& OutHeadline,
        FString& OutSubline, FString& OutKeysHint, bool& bOutCombatTone, bool& bOutGoldHighlight) const;

private:
    void ResolveHills();
    void AppendTaskView(const APawn* Viewer, TArray<FTrackedTaskView>& Out, bool bJournal) const;
    FVector SnapToVillageGround(const FVector2D& WorldXY, float CapsuleHalfHeight) const;
    FVector ComputeLawrenceAmbushLocation() const;

    // Encounter lifecycle (implemented in VillageRebuildEncounter.cpp)
    void EnsureEncounterActors(const FVillageRebuildQuestState& State);
    void SpawnAmbushLawrence(bool bStartDowned);
    void SpawnAmbushMiner(int32 SlotIndex);
    void DespawnAmbushMiners();
    void DespawnAmbushLawrence();
    void TickAmbushAuthority(const FVillageRebuildQuestState& State);
    void HandleLawrenceRevived(APawn* Rescuer);
    void OpenForcedLawrenceDialogue(APlayerController* TargetPC, float DelaySeconds);
    bool GrantQuestItemSafe(APlayerController* PC, const FString& Definition, int64 Count, bool& bOutDropped);
    int64 MaxTeamWoodAuthority() const;
    void UpdateGuidanceBeacon(const FVillageRebuildQuestState& State);
    void DestroyGuidanceBeacon();

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AVillageCarpenterResident> AmbushLawrence;
    TArray<TWeakObjectPtr<AMinerZombie>> AmbushMiners;
    TWeakObjectPtr<AActor> GuidanceBeacon;
    FTimerHandle AutoDialogueTimer;
    FTimerHandle DespawnLawrenceTimer;

    EVillageRebuildStage ObservedStage = EVillageRebuildStage::Locked;
    uint8 ObservedFlags = 0;
    uint32 ObservedGeneration = MAX_uint32;
    bool bObservedInit = false;
    bool bAmbushSpawned = false;
    double NextAuthorityPollAt = 0.0;
    double ShowCompletionUntil = 0.0;
    double NextResolveAt = 0.0;
};
