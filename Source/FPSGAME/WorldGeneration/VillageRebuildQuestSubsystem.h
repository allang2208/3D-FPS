#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "../Tasks/TaskTrackingSubsystem.h"
#include "../Tasks/VillageRebuildQuestTypes.h"
#include "VillageRebuildQuestSubsystem.generated.h"

class AActor;
class AFleshHandMonster;
class AMinerZombie;
class APlayerController;
class AStableRidingHorse;
class ATemperateHillsWorld;
class AVillageCarpenterResident;
class AVillageStablemasterMounted;
class AWitchRebuiltMonster;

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

    // Static queries shared with First Aid, HUD Hints, Vitals, Tutorial Banner, and Dialogue UI
    static bool IsAmbushLawrence(const AActor* Actor);
    static bool IsWildernessPerkins(const AActor* Actor);
    static bool IsMountTutorialActive(const UWorld* World);
    static bool CanFirstAidAmbushLawrence(const UWorld* World, const AActor* Artisan, FString* OutBlockedReason = nullptr);
    static bool IsEnergyCrystalTechUnlocked(const UWorld* World);
    static int64 CountCarriedWood(const APlayerController* PC);
    static int64 CountCarriedStone(const APlayerController* PC);

    // Authoritative quest actions invoked by UChapelDialogueComponent
    bool HandleLawrenceAcceptCrystalAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunCrystalHandInAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunAxeBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleArtisanIntroAckAuthority(APlayerController* PC, bool bCarpenter, FString& OutMessage);
    bool HandleFoxAcceptStoneQuestAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleFoxDeliverStoneAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunWallBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunStableBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandlePerkinsAcceptGiftHorseAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleCompleteHorseTutorialAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunStableRepairBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandlePerkinsStableCompleteAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunLumberStartBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunLumberCampaignBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunLumberCompleteAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunMineBriefingAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunMineCompleteAuthority(APlayerController* PC, FString& OutMessage);
    bool HandleNunMineHiddenAckAuthority(APlayerController* PC, FString& OutMessage);
    void HandleAmbushLawrenceDialogueClosedAuthority();
    void HandlePerkinsWildernessDialogueClosedAuthority(APlayerController* PC);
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
    int64 MaxTeamStoneAuthority() const;
    void UpdateGuidanceBeacon(const FVillageRebuildQuestState& State);
    void DestroyGuidanceBeacon();

    // Part 4 Wilderness Stablemaster Perkins encounter & Horse Tutorial (implemented in VillageRebuildStableEncounter.cpp)
    void EnsurePerkinsEncounterActors(const FVillageRebuildQuestState& State);
    void DespawnPerkinsEncounter();
    void TickPerkinsEncounterAuthority(const FVillageRebuildQuestState& State);
    void OpenForcedPerkinsDialogue(APlayerController* TargetPC, float DelaySeconds);
    bool GrantPerkinsGiftHorseAuthority(APlayerController* PC, FString& OutHorseName);
    void ProtectEncounterPlayersForDialogueAuthority();
    void ClearEncounterDialogueInvulnAuthority(APlayerController* SpecificPC = nullptr);
    void TickHorseTutorialLocal(float DeltaTime, const FVillageRebuildQuestState& State);
    void ResetHorseTutorialLocal();

    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    TWeakObjectPtr<AVillageCarpenterResident> AmbushLawrence;
    TArray<TWeakObjectPtr<AMinerZombie>> AmbushMiners;
    TWeakObjectPtr<AVillageStablemasterMounted> WildernessPerkins;
    TWeakObjectPtr<AStableRidingHorse> PerkinsMount;
    TArray<TWeakObjectPtr<AStableRidingHorse>> WildernessLooseHorses;
    TWeakObjectPtr<AWitchRebuiltMonster> WildernessWitch;
    TWeakObjectPtr<AFleshHandMonster> WildernessFleshHand;
    TWeakObjectPtr<AActor> GuidanceBeacon;
    FTimerHandle AutoDialogueTimer;
    FTimerHandle DespawnLawrenceTimer;
    FTimerHandle AutoPerkinsDialogueTimer;
    FTimerHandle DespawnPerkinsTimer;

    EVillageRebuildStage ObservedStage = EVillageRebuildStage::Locked;
    uint8 ObservedFlags = 0;
    uint16 ObservedFlagsExt = 0;
    uint32 ObservedGeneration = MAX_uint32;
    bool bObservedInit = false;
    bool bAmbushSpawned = false;
    bool bPerkinsEncounterSpawned = false;
    double NextAuthorityPollAt = 0.0;
    double ShowCompletionUntil = 0.0;
    double NextResolveAt = 0.0;
    bool bGuidanceBeaconDirty = false;
    double NextBeaconRefreshAt = 0.0;

    // Client-local interactive Horse Tutorial progress (Part 4 Stage == HorseTutorial)
    int32 HorseTutorialStep = 0; // 0=Deploy, 1=Summon&Mount, 2=Canter/Stamina&EscapeInfo, 3=Dismount/Return
    bool bHorseTutInitialized = false;
    bool bHorseTutHadDeployedAtStart = false;
    bool bHorseTutSawMountPage = false;
    bool bHorseTutSentComplete = false;
    float HorseTutCanterAccumSec = 0.f;
    float HorseTutStep2ElapsedSec = 0.f;
};
