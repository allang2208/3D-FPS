#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "../Tasks/NewPlayerTutorialTypes.h"
#include "../Tasks/TaskTrackingSubsystem.h"
#include "NewPlayerTutorialSubsystem.generated.h"

class AActor;
class AMinerZombie;
class APawn;
class APlayerController;
class ATemperateHillsWorld;
class AVillageBlacksmithResident;

struct FTutorialTopBannerView
{
    bool bVisible = false;
    bool bCombatTone = false;
    bool bHighlightGold = false;
    FString Badge;
    FString Headline;
    FString Subline;
    FString KeysHint;
};

/**
 * Orchestrates the first-time player onboarding quest on L_ForestPathVillage:
 * Tavern forecourt arrival, circular Blacksmith-centered air wall, downed Blacksmith
 * + 3 Miner Zombies encounter, top tutorial prompt state, First-Aid -> Dialogue handoff,
 * barrier release, Chapel completion, and ITaskTrackingSource snapshot publication.
 */
UCLASS()
class FPSGAME_API UNewPlayerTutorialSubsystem : public UTickableWorldSubsystem, public ITaskTrackingSource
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

    // Static convenience queries for HUD, NightRaid, InteractHint, Dialogue, Consumables, Highlights, Multiplayer.
    static bool IsTutorialActive(const UWorld* World);
    static bool IsBarrierActive(const UWorld* World);
    static bool ShouldBlockMultiplayerGuestJoin(const UWorld* World, FString* OutReason = nullptr);
    static bool IsPotionTutorialActive(const UWorld* World);
    static bool IsStatusTutorialActive(const UWorld* World);
    static bool IsInventoryTutorialActive(const UWorld* World);
    static NewPlayerTutorial::EInventoryHighlightMode GetInventoryHighlightMode(const UWorld* World);
    static bool ShouldHighlightQuickSlot(const UWorld* World, int32 SlotIndex, bool bSlotEmpty, const FString& BoundItemDef);
    static bool IsTutorialBlacksmith(const AActor* Actor);
    static bool CanFirstAidTutorialBlacksmith(const UWorld* World, const AActor* Artisan, FString* OutBlockedReason = nullptr);

    // Local/client-safe onboarding action notifications (auto-routed to authority).
    static void NotifyLootPickedUpWithZ(UWorld* World, APlayerController* PC, int32 PickedCount);
    static void NotifyGiftSwordEquipped(UWorld* World, APlayerController* PC);
    static void NotifyWeaponCycled(UWorld* World, APlayerController* PC);
    static void NotifyHeavyStrikeUsed(UWorld* World, APlayerController* PC);
    static void NotifyDashAttackUsed(UWorld* World, APlayerController* PC);
    static void NotifyAttributePointAllocated(UWorld* World, APlayerController* PC, int32 RemainingPoints);
    static void NotifyPotionUsedFromBackpack(UWorld* World, APlayerController* PC, const FString& Definition);
    static void NotifyPotionBoundToQuickbar(UWorld* World, APlayerController* PC, int32 QuickSlotIndex, const FString& Definition);
    static void NotifyPotionUsedFromQuickbar(UWorld* World, APlayerController* PC, int32 QuickSlotIndex, const FString& Definition);

    ENewPlayerTutorialStage GetCurrentStage() const;
    int32 GetDefeatedZombieCount() const;
    bool IsNewPlayerTestSession() const;
    int32 FindBoundPotionQuickSlot(const APlayerController* PC) const;
    int32 GetRemainingAttributePoints(const APlayerController* PC) const;
    FTutorialTopBannerView BuildTopBannerView(const APlayerController* PC) const;

    // Authority progression notifications & world sync hooks.
    void NotifyWorldTutorialStateChanged(ATemperateHillsWorld* WorldActor);
    void NotifyBlacksmithDialogueAcknowledged(APlayerController* PC);
    void NotifyChapelDialogueCompleted(APlayerController* PC);
    void HandleTutorialPotionActionAuthority(APlayerController* PC, NewPlayerTutorial::EPotionActionKind Action, int32 QuickSlotIndex);
    void OnBlacksmithShopRepaired();

private:
    void ResolveHills();
    void SyncStageFromWorld();
    void EnsureBarrierState(bool bWantBarrier);
    void DestroyBarrier();
    void EnsureBlacksmithBeacon(bool bWantBeacon);
    void DestroyBlacksmithBeacon();
    void EnsureEncounterActors(ENewPlayerTutorialStage Stage);
    void SpawnTutorialBlacksmith(bool bStartDowned);
    void SpawnTutorialZombie(int32 SlotIndex);
    void SpawnWave2TutorialZombie(int32 Wave2Index, bool bUseAlternate = false);
    bool ShouldUseAlternateWave2Spawn() const;
    void RestoreTutorialPlayerVitals(APlayerController* PreferredPC = nullptr);
    void DespawnEncounterZombies();
    void DespawnWave2Zombies();
    void DespawnTutorialBlacksmith();
    FVector SnapToVillageGround(const FVector2D& WorldXY, float CapsuleHalfHeight) const;
    FVector ComputeArenaCenterWorld() const;

    void TickAuthorityProgression(float DeltaTime);
    void TickLocalPresentation(float DeltaTime);
    void TickArenaBoundsSafety();
    void TickLootTutorialSafetyAuthority();
    void TickSwordTutorialAuthority();
    void TickSkillCombatAuthority();
    void TickAttributeTutorialAuthority();
    void TickPotionTutorialSafetyAuthority();
    void SpawnTutorialZombieDropAuthority(int32 SlotIndex, const FVector& WorldPos);
    bool HasEquippedGiftGreatsword(const APlayerController* PC) const;
    bool IsHoldingTwoHandedSword(const APlayerController* PC) const;
    void AdvanceStageAuthority(ENewPlayerTutorialStage NextStage, uint8 NextMask, TOptional<uint32> OverrideFlags = TOptional<uint32>());
    void PersistStageToLocalProfile(ENewPlayerTutorialStage Stage);
    void PostStageTransitionNotices(ENewPlayerTutorialStage PrevStage, ENewPlayerTutorialStage NewStage) const;
    void PostCompletionBannerNotice() const;
    void GrantBlacksmithTutorialGift(APlayerController* PC);
    void GrantTutorialSkillMasteryLevelUp(APlayerController* PC);
    void CompleteSkillCombatAndTriggerLevelUpDialogue(APlayerController* PreferredPC, uint32 NextFlags);
    void OpenForcedBlacksmithDialogue(APlayerController* TargetPC, float DelaySeconds);
    void DispatchPotionAction(APlayerController* PC, NewPlayerTutorial::EPotionActionKind Action, int32 QuickSlotIndex);
    void HandleBlacksmithRevived(APawn* Rescuer);
    void EnsureTrackedSelected(bool bSelect);
    FTrackedTaskView BuildTaskView(bool bForJournal) const;

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AActor> ArenaBarrier;
    TWeakObjectPtr<AActor> BlacksmithBeacon;
    TWeakObjectPtr<AVillageBlacksmithResident> TutorialBlacksmith;
    TArray<TWeakObjectPtr<AMinerZombie>> TutorialZombies;
    TArray<TWeakObjectPtr<AMinerZombie>> Wave2Zombies;
    TArray<float> ZombieLastHealth;
    TArray<FVector> ZombieLastLocations;

    ENewPlayerTutorialStage ObservedStage = ENewPlayerTutorialStage::Inactive;
    uint32 ObservedGeneration = MAX_uint32;
    bool bInitializedObserved = false;
    bool bEncounterSpawned = false;
    bool bWave2Spawned = false;
    bool bCombatAggroBoosted = false;
    double ShowCompletionUntil = 0.0;
    double NextEdgeHintAt = 0.0;
    double NextResolveAt = 0.0;

    // Local Stage-1 move/attack/slide practice feedback (purely UX hints; never softlocks).
    bool bLocalMoved = false;
    bool bLocalSlid = false;
    bool bLocalAttacked = false;
    bool bCapturedInitialSpawn = false;
    FVector LocalSpawnPoint = FVector::ZeroVector;
    int32 LocalInitialMagAmmo = INDEX_NONE;
    float LocalMoveTime = 0.0f;
    int32 LocalBoundPotionSlot = INDEX_NONE;
    double NextPotionSupplyCheckAt = 0.0;
    double NextLootSupplyCheckAt = 0.0;
    double NextSwordCheckAt = 0.0;
    double NextSkillCheckAt = 0.0;
    double Wave2InitialSpawnAt = 0.0;
    double Wave2RespawnAt = 0.0;
    int32 Wave2RespawnCount = 0;
    bool bFallbackLootSpawned = false;
    bool bPendingCompletionNotice = false;

    FTimerHandle AutoDialogueTimer;
};
