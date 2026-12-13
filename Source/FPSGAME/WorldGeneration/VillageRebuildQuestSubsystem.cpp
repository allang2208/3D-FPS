#include "VillageRebuildQuestSubsystem.h"
#include "ChapelShrine.h"
#include "ForestVillageMap.h"
#include "TemperateHillsWorld.h"
#include "TownEnergy.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../NPC/VillageCarpenterResident.h"
#include "../Tasks/NewPlayerTutorialTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"

bool UVillageRebuildQuestSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    const UWorld* World = Cast<UWorld>(Outer);
    return World && World->IsGameWorld() && ForestVillageMap::Is(World);
}

bool UVillageRebuildQuestSubsystem::DoesSupportWorldType(EWorldType::Type WorldType) const
{
    return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void UVillageRebuildQuestSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Collection.InitializeDependency<UTaskTrackingSubsystem>();
    AmbushMiners.SetNum(VillageRebuildQuest::AmbushMonsterCount);
    if (UWorld* World = GetWorld())
    {
        if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
        {
            Tracking->RegisterSource(this);
        }
    }
}

void UVillageRebuildQuestSubsystem::Deinitialize()
{
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(AutoDialogueTimer);
        World->GetTimerManager().ClearTimer(DespawnLawrenceTimer);
        World->GetTimerManager().ClearTimer(AutoPerkinsDialogueTimer);
        World->GetTimerManager().ClearTimer(DespawnPerkinsTimer);
        if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
        {
            Tracking->UnregisterSource(this);
        }
    }
    DespawnAmbushMiners();
    DespawnAmbushLawrence();
    DespawnPerkinsEncounter();
    DestroyGuidanceBeacon();
    ResetHorseTutorialLocal();
    AmbushMiners.Reset();
    Hills.Reset();
    Super::Deinitialize();
}

TStatId UVillageRebuildQuestSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UVillageRebuildQuestSubsystem, STATGROUP_Tickables);
}

bool UVillageRebuildQuestSubsystem::IsAmbushLawrence(const AActor* Actor)
{
    if (!IsValid(Actor)) return false;
    if (const auto* Artisan = Cast<AVillageArtisanMerchant>(Actor); Artisan && Artisan->IsAmbushQuestLawrence())
    {
        return true;
    }
    return Actor->ActorHasTag(VillageRebuildQuest::TagAmbushLawrence);
}

bool UVillageRebuildQuestSubsystem::CanFirstAidAmbushLawrence(const UWorld* World, const AActor* Artisan, FString* OutBlockedReason)
{
    if (!IsAmbushLawrence(Artisan) || !World) return true;
    const auto* Sub = World->GetSubsystem<UVillageRebuildQuestSubsystem>();
    if (!Sub || !Sub->Hills.IsValid()) return true;
    const EVillageRebuildStage Stage = Sub->Hills->GetVillageRebuildQuestState().GetStage();
    if (Stage == EVillageRebuildStage::RescueLawrenceCombat)
    {
        if (OutBlockedReason) *OutBlockedReason = TEXT("请先击败周围伏击的矿工，再急救工坊工匠·劳伦斯");
        return false;
    }
    return Stage == EVillageRebuildStage::FirstAidLawrence;
}

bool UVillageRebuildQuestSubsystem::IsEnergyCrystalTechUnlocked(const UWorld* World)
{
    if (!World) return true;
    const AChapelShrine* Core = TownEnergy::Get(World);
    if (Core && !Core->IsDormant()) return true;
    if (const auto* Sub = World->GetSubsystem<UVillageRebuildQuestSubsystem>(); Sub && Sub->Hills.IsValid())
    {
        const FVillageRebuildQuestState& State = Sub->Hills->GetVillageRebuildQuestState();
        if (State.HasFlag(FVillageRebuildQuestState::FlagCrystalTechUnlocked) || State.IsPart2() || State.IsPart3() || State.IsPart4() || State.IsPart5() || State.IsPart6() || State.IsCompleted())
        {
            return true;
        }
        if (Sub->Hills->IsAuditMode() || Sub->Hills->GetVillagePlansUnlockedMask() != 0) return true;
        if (Core && Core->IsDormant()) return false;
    }
    return !Core || !Core->IsDormant();
}

int64 UVillageRebuildQuestSubsystem::CountCarriedWood(const APlayerController* PC)
{
    if (PC && IsValid(PC->GetPawn()))
    {
        if (const UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(PC->GetPawn()))
        {
            return Auth->CountMaterial(VillageRebuildQuest::WoodItemId);
        }
        if (const UGameInstance* GI = PC->GetGameInstance())
        {
            if (const UColdSteelStatusModel* Local = GI->GetSubsystem<UColdSteelStatusModel>())
            {
                return Local->CountMaterial(VillageRebuildQuest::WoodItemId);
            }
        }
    }
    return 0;
}

int64 UVillageRebuildQuestSubsystem::CountCarriedStone(const APlayerController* PC)
{
    if (PC && IsValid(PC->GetPawn()))
    {
        if (const UColdSteelStatusModel* Auth = ColdSteelAuthority::ForPawn(PC->GetPawn()))
        {
            return Auth->CountMaterial(VillageRebuildQuest::StoneItemId);
        }
        if (const UGameInstance* GI = PC->GetGameInstance())
        {
            if (const UColdSteelStatusModel* Local = GI->GetSubsystem<UColdSteelStatusModel>())
            {
                return Local->CountMaterial(VillageRebuildQuest::StoneItemId);
            }
        }
    }
    return 0;
}

void UVillageRebuildQuestSubsystem::ResolveHills()
{
    UWorld* World = GetWorld();
    if (!World || Hills.IsValid()) return;
    const double Now = World->GetTimeSeconds();
    if (Now < NextResolveAt) return;
    NextResolveAt = Now + 0.5;
    for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
    {
        if (IsValid(*It) && It->IsForestVillage())
        {
            Hills = *It;
            NotifyWorldStateChanged(*It);
            break;
        }
    }
}

void UVillageRebuildQuestSubsystem::Tick(float DeltaTime)
{
    UWorld* World = GetWorld();
    if (!World) return;
    ResolveHills();
    if (!Hills.IsValid()) return;

    const double Now = World->GetTimeSeconds();
    if (ShowCompletionUntil > 0.0 && Now >= ShowCompletionUntil && World->GetNetMode() != NM_DedicatedServer)
    {
        ShowCompletionUntil = 0.0;
        if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
        {
            Tracking->ClearSelectedTask(VillageRebuildQuest::TaskId);
        }
    }

    const FVillageRebuildQuestState LiveState = Hills->GetVillageRebuildQuestState();
    if (World->GetNetMode() != NM_DedicatedServer)
    {
        // Retry guidance beacon once deterministic client village placement finishes, and keep dynamic stream-stone beacons fresh.
        if (bGuidanceBeaconDirty && Hills->GetVillageSite().bPlaced)
        {
            UpdateGuidanceBeacon(LiveState);
        }
        else if ((LiveState.GetStage() == EVillageRebuildStage::GatherStone
            || LiveState.GetStage() == EVillageRebuildStage::RepairTavern)
            && Now >= NextBeaconRefreshAt)
        {
            NextBeaconRefreshAt = Now + 2.0;
            UpdateGuidanceBeacon(LiveState);
        }
    }
    TickHorseTutorialLocal(DeltaTime, LiveState);

    if (!Hills->HasAuthority()) return;
    const FVillageRebuildQuestState State = LiveState;
    EnsureEncounterActors(State);
    EnsurePerkinsEncounterActors(State);
    if (!State.IsActive()) return;

    if (Now < NextAuthorityPollAt) return;
    NextAuthorityPollAt = Now + 0.30;

    const EVillageRebuildStage Stage = State.GetStage();
    if (Stage == EVillageRebuildStage::RescueLawrenceCombat)
    {
        TickAmbushAuthority(State);
        return;
    }

    if (Stage == EVillageRebuildStage::GatherWood || Stage == EVillageRebuildStage::RebuildWorkshops)
    {
        const bool bSmithDone = Hills->IsVillageBlacksmithRepaired();
        const bool bCarpDone = Hills->IsVillageCarpenterRepaired();
        if (bSmithDone && bCarpDone)
        {
            Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::VisitArtisans, State.DefeatedMask, State.Flags);
            return;
        }
        const int64 NeededWood = (bSmithDone ? 0 : VillageRebuildQuest::WoodCostPerWorkshop)
            + (bCarpDone ? 0 : VillageRebuildQuest::WoodCostPerWorkshop);
        const int64 TeamWood = MaxTeamWoodAuthority();
        if (Stage == EVillageRebuildStage::GatherWood && TeamWood >= NeededWood)
        {
            Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::RebuildWorkshops, State.DefeatedMask, State.Flags);
        }
        else if (Stage == EVillageRebuildStage::RebuildWorkshops && TeamWood < NeededWood)
        {
            Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::GatherWood, State.DefeatedMask, State.Flags);
        }
        return;
    }

    if (Stage >= EVillageRebuildStage::TalkFoxForPickaxe && Stage <= EVillageRebuildStage::RepairWall)
    {
        if (Hills->IsVillageWallRepaired())
        {
            const EVillageRebuildStage AfterWall = !Hills->IsStableRepaired()
                ? EVillageRebuildStage::TalkNunForStable
                : (!Hills->IsLumberMillRepaired() ? EVillageRebuildStage::TalkNunForLumberMill : EVillageRebuildStage::TalkNunForMine);
            Hills->SetVillageRebuildStateAuthority(AfterWall, State.DefeatedMask, State.Flags);
            return;
        }
        if (Stage == EVillageRebuildStage::GatherStone || Stage == EVillageRebuildStage::DeliverStoneToFox)
        {
            const int64 TeamStone = MaxTeamStoneAuthority();
            if (Stage == EVillageRebuildStage::GatherStone && TeamStone >= VillageRebuildQuest::StoneCostForWall)
            {
                Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::DeliverStoneToFox, State.DefeatedMask, State.Flags);
            }
            else if (Stage == EVillageRebuildStage::DeliverStoneToFox && TeamStone < VillageRebuildQuest::StoneCostForWall)
            {
                Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::GatherStone, State.DefeatedMask, State.Flags);
            }
        }
        return;
    }

    if (Stage == EVillageRebuildStage::SearchAndRescuePerkins)
    {
        TickPerkinsEncounterAuthority(State);
        return;
    }

    if (Stage == EVillageRebuildStage::TalkNunForStableRepair || Stage == EVillageRebuildStage::RepairStable)
    {
        if (Hills->IsStableRepaired())
        {
            Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::TalkPerkinsAtStable, State.DefeatedMask, State.Flags);
        }
        return;
    }

    if (Stage == EVillageRebuildStage::RepairTavern)
    {
        if (Hills->IsTavernRepaired())
        {
            const FLumberMillQuestState LM = Hills->GetLumberMillQuestState();
            const EVillageRebuildStage NextStage = LM.bRepaired
                ? EVillageRebuildStage::ReportLumberMillToNun
                : EVillageRebuildStage::TalkNunForLumberCampaign;
            Hills->SetVillageRebuildStateAuthority(NextStage, State.DefeatedMask, State.Flags, State.FlagsExt, false);
        }
        return;
    }

    if (Stage == EVillageRebuildStage::ClearLumberMillMonsters)
    {
        const FLumberMillQuestState LM = Hills->GetLumberMillQuestState();
        if (LM.bRepaired || LumberMillQuest::AreAllMonstersDefeated(LM.DefeatedMask))
        {
            Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::ReportLumberMillToNun,
                State.DefeatedMask, State.Flags, State.FlagsExt, false);
        }
        return;
    }

    if (Stage == EVillageRebuildStage::ExploreMineCavern)
    {
        if (State.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineBossCleared))
        {
            Hills->SetVillageRebuildStateAuthority(EVillageRebuildStage::ReportMineToNun,
                State.DefeatedMask, State.Flags, State.FlagsExt, false);
        }
    }
}

void UVillageRebuildQuestSubsystem::NotifyWorldStateChanged(ATemperateHillsWorld* WorldActor)
{
    if (!IsValid(WorldActor) || !WorldActor->IsForestVillage()) return;
    Hills = WorldActor;
    UWorld* World = GetWorld();
    if (!World) return;

    const FVillageRebuildQuestState State = WorldActor->GetVillageRebuildQuestState();
    const EVillageRebuildStage NewStage = State.GetStage();
    const bool bGenChanged = !bObservedInit || ObservedGeneration != State.Generation;
    const EVillageRebuildStage PrevStage = bGenChanged ? EVillageRebuildStage::Locked : ObservedStage;
    const uint8 PrevFlags = bGenChanged ? 0u : ObservedFlags;
    const uint16 PrevFlagsExt = bGenChanged ? 0u : ObservedFlagsExt;
    ObservedStage = NewStage;
    ObservedFlags = State.Flags;
    ObservedFlagsExt = State.FlagsExt;
    ObservedGeneration = State.Generation;
    bObservedInit = true;

    if (bGenChanged && WorldActor->HasAuthority())
    {
        DespawnAmbushMiners();
        DespawnAmbushLawrence();
        DespawnPerkinsEncounter();
    }

    UpdateGuidanceBeacon(State);
    if (World->GetNetMode() == NM_DedicatedServer) return;

    auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>();
    auto* GI = World->GetGameInstance();
    auto* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;

    if (bGenChanged)
    {
        if (State.IsActive() && Tracking
            && (Tracking->SelectedTask().IsNone() || Tracking->SelectedTask() == NewPlayerTutorial::TaskId))
        {
            Tracking->SelectTask(VillageRebuildQuest::TaskId);
        }
        if (NewStage == EVillageRebuildStage::HorseTutorial)
        {
            ResetHorseTutorialLocal();
        }
        if (World->GetNetMode() == NM_Client && State.IsActive() && Model)
        {
            const TCHAR* PartTitle = State.IsPart1() ? TEXT("任务一 · 修复能源魔晶")
                : (State.IsPart2() ? TEXT("任务二 · 重建铁匠铺和木工工坊")
                : (State.IsPart3() ? TEXT("任务三 · 采集石材")
                : (State.IsPart4() ? TEXT("任务四 · 恢复马厩")
                : (State.IsPart5() ? TEXT("任务五 · 收复伐木场")
                : TEXT("任务六 · 探寻矿洞")))));
            Model->PostBannerNotice(
                FString::Printf(TEXT("已同步主机主线进度 · %s"), PartTitle),
                TEXT("联机主线进度以主机为准，已自动同步追踪目标与地图指引（按 [J] 可查看详情）。"),
                FString(), 4.8f, EColdSteelNoticeTone::Info);
        }
        else if (State.ShouldTriggerStandaloneMineHiddenDialogue() && Model)
        {
            Model->PostBannerNotice(TEXT("已从白崖深窟归来"),
                TEXT("回到城镇后首次前往教堂与修女交谈，向她汇报此次矿洞深处的发现。"),
                FString(), 5.0f, EColdSteelNoticeTone::Info);
        }
        else if (World->GetNetMode() != NM_Client && NewStage == EVillageRebuildStage::ReportMineToNun && Model)
        {
            Model->PostBannerNotice(TEXT("矿洞探索完成 · 击败矿洞首领 ✓"),
                TEXT("返回林道村庄教堂向修女汇报矿洞中的发现！"),
                FString(), 5.2f, EColdSteelNoticeTone::Success);
        }
        return;
    }

    if (NewStage == PrevStage)
    {
        if (NewStage == EVillageRebuildStage::VisitArtisans && State.Flags != PrevFlags && Model)
        {
            const bool bNewFox = (State.Flags & FVillageRebuildQuestState::FlagTalkedBlacksmith) != 0u
                && (PrevFlags & FVillageRebuildQuestState::FlagTalkedBlacksmith) == 0u;
            const bool bNewLaw = (State.Flags & FVillageRebuildQuestState::FlagTalkedCarpenter) != 0u
                && (PrevFlags & FVillageRebuildQuestState::FlagTalkedCarpenter) == 0u;
            if (bNewFox)
            {
                Model->PostBannerNotice(TEXT("已拜访铁匠·福克斯 ✓"),
                    TEXT("接下来前往对面木工工坊，与木匠·劳伦斯交谈了解木工店铺与工作台。"),
                    FString(), 4.2f, EColdSteelNoticeTone::Success);
            }
            else if (bNewLaw)
            {
                Model->PostBannerNotice(TEXT("已拜访木匠·劳伦斯 ✓"),
                    TEXT("接下来前往对面铁匠铺，与铁匠·福克斯交谈了解铁匠铺与铸造台。"),
                    FString(), 4.2f, EColdSteelNoticeTone::Success);
            }
        }
        if (NewStage == EVillageRebuildStage::SearchAndRescuePerkins && State.FlagsExt != PrevFlagsExt && Model)
        {
            const bool bFoundNow = (State.FlagsExt & FVillageRebuildQuestState::ExtFlagPerkinsFound) != 0u
                && (PrevFlagsExt & FVillageRebuildQuestState::ExtFlagPerkinsFound) == 0u;
            if (bFoundNow)
            {
                Model->PostBannerNotice(TEXT("发现马厩管理员·珀金斯！"),
                    TEXT("珀金斯正骑马持高地长弓苦战 1 只巫婆与 1 只巨手，周围有三匹受惊马匹，立即驰援！"),
                    FString(), 5.0f, EColdSteelNoticeTone::Warning);
            }
        }
        return;
    }

    if (PrevStage == EVillageRebuildStage::Locked && State.IsActive() && Tracking
        && (Tracking->SelectedTask().IsNone() || Tracking->SelectedTask() == NewPlayerTutorial::TaskId))
    {
        Tracking->SelectTask(VillageRebuildQuest::TaskId);
    }

    if (PrevStage == EVillageRebuildStage::Locked && NewStage == EVillageRebuildStage::RescueLawrenceCombat)
    {
        if (Model)
        {
            Model->PostBannerNotice(TEXT("主线第一章 · 修复能源魔晶"),
                TEXT("工坊工匠·劳伦斯在东边城门外运送金色高能魔晶块时遭遇矿工伏击，立即出东门营救！"),
                FString(), 4.8f, EColdSteelNoticeTone::Info);
        }
    }
    else if (NewStage == EVillageRebuildStage::FirstAidLawrence && Model)
    {
        Model->PostBannerNotice(TEXT("伏击矿工已全部击溃 ✓"),
            TEXT("靠近倒地的工坊工匠·劳伦斯，长按 [E] 键为他进行急救！"),
            FString(), 4.2f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::ReportCrystalToNun && Model)
    {
        Model->PostBannerNotice(TEXT("已接过金色高能魔晶块 ✓"),
            TEXT("携带魔晶块返回教堂向修女交差，开启村庄建设并修复金色悬浮魔晶！"),
            FString(), 4.6f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::TalkNunForAxe && Model)
    {
        Model->PostBannerNotice(TEXT("任务一完成 · 已自动接取「重建铁匠铺和木工工坊」"),
            TEXT("金色悬浮魔晶已重新升空恢复供电！前往与修女了解情况并领取伐木斧。"),
            FString(), 5.0f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::GatherWood && Model)
    {
        Model->PostBannerNotice(TEXT("主线第一章 · 重建铁匠铺和木工工坊"),
            TEXT("修女已赠予伐木斧！前往村外砍树收集 20 块木材（铁匠铺与木工工坊各需 10 块）。"),
            FString(), 4.8f, EColdSteelNoticeTone::Info);
    }
    else if (NewStage == EVillageRebuildStage::RebuildWorkshops && Model)
    {
        Model->PostBannerNotice(TEXT("木材已备齐 ✓"),
            TEXT("返回教堂找修女打开「村庄建设」，分别消耗 10 木材修复铁匠铺与木工工坊！"),
            FString(), 4.5f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::VisitArtisans && Model)
    {
        Model->PostBannerNotice(TEXT("铁匠铺与木工工坊已全面复原 ✓"),
            TEXT("前往分别与铁匠·福克斯和木匠·劳伦斯交谈，了解店铺、商品与工作台用途。"),
            FString(), 4.8f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::TalkFoxForPickaxe && Model)
    {
        Model->PostBannerNotice(TEXT("任务二完成 · 已自动接取「采集石材」"),
            TEXT("第一步：前往铁匠铺与铁匠·福克斯了解情况并领取十字镐。"),
            FString(), 5.0f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::GatherStone && Model)
    {
        Model->PostBannerNotice(TEXT("主线第一章 · 采集石材"),
            TEXT("铁匠·福克斯已赠予十字镐！前往村东溪流边开采收集 20 块石块。"),
            TEXT("Icons/stone.png"), 4.8f, EColdSteelNoticeTone::Info);
    }
    else if (NewStage == EVillageRebuildStage::DeliverStoneToFox && Model)
    {
        Model->PostBannerNotice(TEXT("20 块石块已采齐 ✓"),
            TEXT("携带石块返回铁匠铺找铁匠·福克斯交付任务三进度。"),
            TEXT("Icons/stone.png"), 4.6f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::TalkNunForWall && Model)
    {
        Model->PostBannerNotice(TEXT("石材验明合格 ✓"),
            TEXT("福克斯请你立即带着 20 块石块回到教堂找修女，商议修复村庄矮墙。"),
            TEXT("Icons/stone.png"), 4.8f, EColdSteelNoticeTone::Info);
    }
    else if (NewStage == EVillageRebuildStage::RepairWall && Model)
    {
        Model->PostBannerNotice(TEXT("刻不容缓 · 修复村庄围墙"),
            TEXT("打开教堂修女的「村庄建设」面板，消耗 20 块石块修复「修复城墙」阻挡夜晚怪物！"),
            TEXT("Icons/stone.png"), 4.8f, EColdSteelNoticeTone::Info);
    }
    else if (NewStage == EVillageRebuildStage::TalkNunForStable && Model)
    {
        Model->PostBannerNotice(TEXT("任务三完成 · 已自动接取「恢复马厩」"),
            TEXT("村庄围墙已修筑稳固！第一步：前往教堂与修女了解马厩与失踪管理员的情况。"),
            FString(), 5.0f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::SearchAndRescuePerkins && Model)
    {
        Model->PostBannerNotice(TEXT("主线第一章 · 恢复马厩"),
            TEXT("已在 [M] 键大地图标出东原旷野的大致搜寻范围！前往旷野寻找失踪的马厩管理员·珀金斯。"),
            FString(), 5.0f, EColdSteelNoticeTone::Info);
    }
    else if (NewStage == EVillageRebuildStage::TalkPerkinsWilderness && Model)
    {
        Model->PostBannerNotice(TEXT("旷野怪物已尽数击溃 ✓"),
            TEXT("马厩管理员·珀金斯正在向你致谢！对话期间已为你开启临时无敌保护。"),
            FString(), 4.2f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::HorseTutorial && Model)
    {
        ResetHorseTutorialLocal();
        Model->PostBannerNotice(TEXT("获赠良马 · 开启马匹教程 ✓"),
            TEXT("按 [Tab/B] 打开背包进入「马匹」页查看属性并设为出战，随后按 [X] 召唤体验骑乘！"),
            FString(), 5.0f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::TalkNunForStableRepair && Model)
    {
        Model->PostBannerNotice(TEXT("马匹教程完成 ✓"),
            TEXT("策马返回村庄教堂向修女复命，免费修复被摧毁的东门马厩！"),
            FString(), 4.8f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::RepairStable && Model)
    {
        Model->PostBannerNotice(TEXT("免费修复东门马厩"),
            TEXT("在修女的「村庄建设」面板点击「修复马厩」（无任何消耗），迎回珀金斯与马群！"),
            FString(), 4.6f, EColdSteelNoticeTone::Info);
    }
    else if (NewStage == EVillageRebuildStage::TalkPerkinsAtStable && Model)
    {
        Model->PostBannerNotice(TEXT("东门马厩已全面复原 ✓"),
            TEXT("前往东门马厩与归位的马厩管理员·珀金斯交谈，完成任务四「恢复马厩」！"),
            FString(), 4.8f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::TalkNunForLumberMill && Model)
    {
        Model->PostBannerNotice(TEXT("任务四完成 · 已自动接取「收复伐木场」"),
            TEXT("东门马厩已恢复营业！第一步：前往教堂与修女对话了解周边营地情况。"),
            FString(), 5.0f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::RepairTavern && Model)
    {
        Model->PostBannerNotice(TEXT("主线第一章 · 收复伐木场"),
            TEXT("收复外围营地前须先重建酒馆以容纳工作人员歇脚：备齐 20 木材与 20 石块后在「村庄建设」中修复酒馆！"),
            FString(), 5.2f, EColdSteelNoticeTone::Info);
    }
    else if (NewStage == EVillageRebuildStage::TalkNunForLumberCampaign && Model)
    {
        Model->PostBannerNotice(TEXT("酒馆重建完成 ✓"),
            TEXT("工作人员终于有了歇脚之所！返回教堂与修女交谈，听取林道伐木场的怪物情报并出发收复。"),
            FString(), 5.0f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::ClearLumberMillMonsters && Model)
    {
        if (Tracking && Tracking->SelectedTask() != VillageRebuildQuest::TaskId)
        {
            Tracking->SelectTask(VillageRebuildQuest::TaskId);
        }
        Model->PostBannerNotice(TEXT("出发收复林道伐木场"),
            TEXT("沿村东林道前往破败伐木场（M 键已标记），清剿 2 只巫婆、4 只感染犬与 1 只手脑！"),
            FString(), 5.0f, EColdSteelNoticeTone::Warning);
    }
    else if (NewStage == EVillageRebuildStage::ReportLumberMillToNun && Model)
    {
        Model->PostBannerNotice(TEXT("伐木场怪物已全部清除 ✓"),
            TEXT("返回教堂向修女汇报恢复伐木场，并了解野外营地的据点升级内容！"),
            FString(), 5.0f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::TalkNunForMine && Model)
    {
        Model->PostBannerNotice(TEXT("任务五完成 · 已自动接取「探寻矿洞」"),
            TEXT("林道伐木场全面复原并开放外围据点升级！第一步：与教堂修女对话了解矿场近况。"),
            FString(), 5.5f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::ExploreMineCavern && Model)
    {
        if (Tracking && Tracking->SelectedTask() != VillageRebuildQuest::TaskId)
        {
            Tracking->SelectTask(VillageRebuildQuest::TaskId);
        }
        const bool bQuarryOpen = Hills.IsValid() && Hills->IsQuarryRepaired();
        Model->PostBannerNotice(TEXT("主线第一章 · 探寻矿洞"),
            bQuarryOpen
                ? TEXT("前往村南白崖采石场进入白崖深窟，完成一次矿洞探索（击败矿洞深处首领）！")
                : TEXT("前往村南白崖采石场收复营地并打通矿洞入口，随后深入矿洞击败首领查明异变！"),
            FString(), 5.2f, EColdSteelNoticeTone::Warning);
    }
    else if (NewStage == EVillageRebuildStage::ReportMineToNun && Model)
    {
        if (Tracking && Tracking->SelectedTask().IsNone())
        {
            Tracking->SelectTask(VillageRebuildQuest::TaskId);
        }
        Model->PostBannerNotice(TEXT("矿洞探索完成 · 击败矿洞首领 ✓"),
            TEXT("返回林道村庄教堂向修女汇报矿洞中的发现！"),
            FString(), 5.2f, EColdSteelNoticeTone::Success);
    }
    else if (NewStage == EVillageRebuildStage::Completed)
    {
        if (PrevStage != EVillageRebuildStage::Locked)
        {
            ShowCompletionUntil = World->GetTimeSeconds() + 6.5;
            if (Model)
            {
                Model->PostBannerNotice(TEXT("主线第一章 · 探寻矿洞 完成"),
                    TEXT("已向修女汇报矿洞魔晶异变真相，主线第一章圆满告一段落！"),
                    FString(), 5.8f, EColdSteelNoticeTone::Success);
            }
        }
        else if (State.ShouldTriggerStandaloneMineHiddenDialogue() && Model)
        {
            Model->PostBannerNotice(TEXT("已从白崖深窟归来"),
                TEXT("回到城镇后首次前往教堂与修女交谈，向她汇报此次矿洞深处的发现。"),
                FString(), 5.2f, EColdSteelNoticeTone::Info);
        }
    }
}

void UVillageRebuildQuestSubsystem::AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
    AppendTaskView(Viewer, Out, false);
}

void UVillageRebuildQuestSubsystem::AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
    AppendTaskView(Viewer, Out, true);
}

void UVillageRebuildQuestSubsystem::AppendTaskView(const APawn* Viewer, TArray<FTrackedTaskView>& Out, bool bJournal) const
{
    if (!IsValid(Viewer) || !Hills.IsValid()) return;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    const EVillageRebuildStage Stage = State.GetStage();
    if (Stage == EVillageRebuildStage::Locked) return;

    const UWorld* World = GetWorld();
    const double Now = World ? World->GetTimeSeconds() : 0.0;
    if (!bJournal && Stage == EVillageRebuildStage::Completed && (ShowCompletionUntil <= 0.0 || Now >= ShowCompletionUntil))
    {
        return;
    }

    auto& Task = Out.AddDefaulted_GetRef();
    Task.Id = VillageRebuildQuest::TaskId;
    Task.InstanceId = FString::Printf(TEXT("%s/%u"),
        Hills->WorldId.IsValid() ? *Hills->WorldId.ToString() : TEXT("rebuild_ch1"),
        State.Generation ? State.Generation : 1u);
    Task.Title = State.IsPart1()
        ? INVTEXT("主线第一章 · 修复能源魔晶")
        : (State.IsPart2() ? INVTEXT("主线第一章 · 重建铁匠铺和木工工坊")
        : (State.IsPart3() ? INVTEXT("主线第一章 · 采集石材")
        : (State.IsPart4() ? INVTEXT("主线第一章 · 恢复马厩")
        : (State.IsPart5() ? INVTEXT("主线第一章 · 收复伐木场")
        : (State.IsPart6() ? INVTEXT("主线第一章 · 探寻矿洞") : INVTEXT("主线第一章 · 重建村庄"))))));
    Task.Area = bJournal ? INVTEXT("主线任务 · 林道村庄") : INVTEXT("林道村庄");
    Task.Priority = 135;
    Task.State = State.IsCompleted() ? ETrackedTaskState::Completed : ETrackedTaskState::InProgress;

    const APlayerController* PC = Cast<APlayerController>(Viewer->GetController());
    const int32 WoodHeld = static_cast<int32>(FMath::Clamp<int64>(CountCarriedWood(PC), 0, 9999));
    const int32 StoneHeld = static_cast<int32>(FMath::Clamp<int64>(CountCarriedStone(PC), 0, 9999));
    const bool bSmithDone = Hills->IsVillageBlacksmithRepaired();
    const bool bCarpDone = Hills->IsVillageCarpenterRepaired();
    const bool bWallDone = Hills->IsVillageWallRepaired();
    const bool bFoxDone = State.HasFlag(FVillageRebuildQuestState::FlagTalkedBlacksmith);
    const bool bLawDone = State.HasFlag(FVillageRebuildQuestState::FlagTalkedCarpenter);

    auto PushObj = [&](FName Id, const FText& Text, int32 Cur, int32 Max, ETrackedObjectiveState ObjState)
    {
        auto& Obj = Task.Objectives.AddDefaulted_GetRef();
        Obj.Id = Id;
        Obj.Text = Text;
        Obj.Current = Cur;
        Obj.Target = Max;
        Obj.State = ObjState;
    };

    if (State.IsPart1())
    {
        switch (Stage)
        {
        case EVillageRebuildStage::RescueLawrenceCombat:
            Task.Stage = INVTEXT("前往东门外解救劳伦斯");
            Task.Hint = INVTEXT("出东边城门迎战伏击的 1 只提灯矿工与 3 只十字镐矿工，解救倒地的工坊工匠·劳伦斯。");
            PushObj(VillageRebuildQuest::ObjDefeatAmbush, INVTEXT("击败东门外伏击矿工（1 提灯 + 3 十字镐）"),
                State.DefeatedAmbushCount(), VillageRebuildQuest::AmbushMonsterCount, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::FirstAidLawrence:
            Task.Stage = INVTEXT("急救工坊工匠·劳伦斯");
            Task.Hint = INVTEXT("走近倒地的工坊工匠·劳伦斯，长按 [E] 键为他急救。");
            PushObj(VillageRebuildQuest::ObjAidLawrence, INVTEXT("按住 [E] 急救工坊工匠·劳伦斯"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::TalkLawrenceAfterRescue:
            Task.Stage = INVTEXT("与工坊工匠·劳伦斯交谈");
            Task.Hint = INVTEXT("告知劳伦斯「修女让我来协助你」，接过金色高能魔晶块。");
            PushObj(VillageRebuildQuest::ObjTalkLawrence, INVTEXT("向劳伦斯说明来意并接过魔晶块"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::ReportCrystalToNun:
        default:
            Task.Stage = INVTEXT("回教堂向修女交差");
            Task.Hint = INVTEXT("携带金色高能魔晶块返回教堂与修女交谈，打开村庄建设面板并解锁「修复水晶」。");
            PushObj(VillageRebuildQuest::ObjReportNunCrystal, INVTEXT("向教堂修女交付金色高能魔晶块"), 0, 1, ETrackedObjectiveState::Active);
            break;
        }
    }
    else if (State.IsPart2())
    {
        switch (Stage)
        {
        case EVillageRebuildStage::TalkNunForAxe:
            Task.Stage = INVTEXT("第一步 · 与教堂修女了解情况");
            Task.Hint = INVTEXT("在教堂与修女了解工坊重建所需木材，并领取免费赠送的伐木斧。");
            PushObj(VillageRebuildQuest::ObjGetAxeFromNun, INVTEXT("与修女了解情况并领取伐木斧"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::GatherWood:
        {
            const int32 Need = (bSmithDone ? 0 : 10) + (bCarpDone ? 0 : 10);
            Task.Stage = INVTEXT("村外砍树收集木材");
            Task.Hint = INVTEXT("装备伐木斧前往村庄外砍树，备齐 20 块木材（铁匠铺与木工工坊修复各需 10 块）。");
            PushObj(VillageRebuildQuest::ObjGatherWood, INVTEXT("收集木材（用于修复双工坊）"),
                FMath::Min(WoodHeld, Need), Need, ETrackedObjectiveState::Active);
            break;
        }
        case EVillageRebuildStage::RebuildWorkshops:
            Task.Stage = INVTEXT("修复铁匠铺与木工工坊");
            Task.Hint = INVTEXT("找教堂修女打开「村庄建设」，各消耗 10 块木材修复铁匠铺与木工工坊。");
            PushObj(VillageRebuildQuest::ObjRepairBlacksmith, INVTEXT("修复铁匠铺（消耗 10 木材）"),
                bSmithDone ? 1 : 0, 1, bSmithDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            PushObj(VillageRebuildQuest::ObjRepairCarpenter, INVTEXT("修复木工工坊（消耗 10 木材）"),
                bCarpDone ? 1 : 0, 1, bCarpDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::VisitArtisans:
        default:
            Task.Stage = INVTEXT("拜访福克斯与劳伦斯");
            Task.Hint = INVTEXT("前往已修复的铁匠铺与木工工坊，分别与铁匠·福克斯、木匠·劳伦斯交谈。");
            PushObj(VillageRebuildQuest::ObjTalkFox, INVTEXT("与铁匠·福克斯交谈（了解店铺与铸造台）"),
                bFoxDone ? 1 : 0, 1, bFoxDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            PushObj(VillageRebuildQuest::ObjTalkLawrenceShop, INVTEXT("与木匠·劳伦斯交谈（了解店铺与木工台）"),
                bLawDone ? 1 : 0, 1, bLawDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            break;
        }
    }
    else if (State.IsPart3())
    {
        switch (Stage)
        {
        case EVillageRebuildStage::TalkFoxForPickaxe:
            Task.Stage = INVTEXT("第一步 · 向铁匠·福克斯了解情况");
            Task.Hint = INVTEXT("前往铁匠铺与铁匠·福克斯了解修墙石材情况，并领取免费赠送的十字镐。");
            PushObj(VillageRebuildQuest::ObjTalkFoxPickaxe, INVTEXT("与铁匠·福克斯了解情况并领取十字镐"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::GatherStone:
            Task.Stage = INVTEXT("前往溪流边采集石块");
            Task.Hint = INVTEXT("装备十字镐前往村东溪流边敲碎露头石块（按大小产 1~2 块），收集 20 块石块。");
            PushObj(VillageRebuildQuest::ObjGatherStone, INVTEXT("采集石块（溪流边开采）"),
                FMath::Min(StoneHeld, VillageRebuildQuest::StoneCostForWall), VillageRebuildQuest::StoneCostForWall, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::DeliverStoneToFox:
            Task.Stage = INVTEXT("回铁匠·福克斯处交付进度");
            Task.Hint = INVTEXT("携带 20 块石块返回铁匠铺与福克斯交谈，听取修建村墙指引。");
            PushObj(VillageRebuildQuest::ObjDeliverStoneFox, INVTEXT("回铁匠·福克斯处交付 20 块石块进度"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::TalkNunForWall:
            Task.Stage = INVTEXT("回教堂与修女商议修复围墙");
            Task.Hint = INVTEXT("携带 20 块石块返回教堂与修女交谈，准备修复围墙阻挡夜晚入侵的怪物。");
            PushObj(VillageRebuildQuest::ObjTalkNunWall, INVTEXT("与教堂修女交谈修复围墙事宜"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::RepairWall:
        default:
            Task.Stage = INVTEXT("在村庄建设面板修复围墙");
            Task.Hint = INVTEXT("在教堂修女的「村庄建设」面板中选择「修复城墙」，消耗 20 块石块完成围墙修复。");
            PushObj(VillageRebuildQuest::ObjRepairWall, INVTEXT("修复村庄围墙（消耗 20 石块）"),
                bWallDone ? 1 : 0, 1, bWallDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            break;
        }
    }
    else if (State.IsPart4())
    {
        const bool bStableDone = Hills->IsStableRepaired();
        switch (Stage)
        {
        case EVillageRebuildStage::TalkNunForStable:
            Task.Stage = INVTEXT("第一步 · 与教堂修女了解情况");
            Task.Hint = INVTEXT("围墙已修筑稳固，回教堂与修女了解失踪的马厩管理员·珀金斯与被毁马厩的情况。");
            PushObj(VillageRebuildQuest::ObjTalkNunStable, INVTEXT("与教堂修女对话了解情况"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::SearchAndRescuePerkins:
            if (!State.HasExtFlag(FVillageRebuildQuestState::ExtFlagPerkinsFound))
            {
                Task.Stage = INVTEXT("在东原旷野搜寻马厩管理员·珀金斯");
                Task.Hint = INVTEXT("按 [M] 查看大地图旷野搜寻范围（圆心并非精确位置），跨过东溪木桥自行搜寻丘陵草坡。");
                PushObj(VillageRebuildQuest::ObjSearchPerkins, INVTEXT("前往东原旷野搜寻范围找到珀金斯与走散马匹"), 0, 1, ETrackedObjectiveState::Active);
            }
            else
            {
                Task.Stage = INVTEXT("驰援珀金斯 · 击败巫婆与巨手");
                Task.Hint = INVTEXT("珀金斯正骑马以长弓牵制怪物（伤害有限无法独立击杀），快击溃 1 只巫婆与 1 只巨手！");
                PushObj(VillageRebuildQuest::ObjDefeatPerkinsMonsters, INVTEXT("击败围攻珀金斯的怪物（1 巫婆 + 1 巨手）"),
                    State.DefeatedPerkinsMonstersCount(), 2, ETrackedObjectiveState::Active);
            }
            break;
        case EVillageRebuildStage::TalkPerkinsWilderness:
            Task.Stage = INVTEXT("与马厩管理员·珀金斯交谈");
            Task.Hint = INVTEXT("听取珀金斯的致谢并收下答谢良马（对话期间受临时无敌保护）。");
            PushObj(VillageRebuildQuest::ObjTalkPerkinsWilderness, INVTEXT("与珀金斯对话并接受答谢马匹"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::HorseTutorial:
            Task.Stage = INVTEXT("完成马匹基础教程");
            Task.Hint = INVTEXT("按上方指引在背包「马匹」页设为出战、按 [X] 召唤、长按 [E] 上下马并熟悉 [Shift] 体力条与 60 秒逃跑保护机制。");
            PushObj(VillageRebuildQuest::ObjHorseTutorial, INVTEXT("完成马匹属性/出战/召唤/骑乘与体力教学"),
                FMath::Clamp(HorseTutorialStep, 0, 4), 4, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::TalkNunForStableRepair:
            Task.Stage = INVTEXT("回教堂向修女复命");
            Task.Hint = INVTEXT("返回林道村庄教堂向修女回报珀金斯平安脱险，准备免费修复东门马厩。");
            PushObj(VillageRebuildQuest::ObjReportNunStable, INVTEXT("回教堂向修女复命并开启马厩修复"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::RepairStable:
            Task.Stage = INVTEXT("免费修复东门马厩");
            Task.Hint = INVTEXT("在修女的「村庄建设」面板选中「修复马厩」免费修复（无需任何材料或灵魂代价）。");
            PushObj(VillageRebuildQuest::ObjRepairStable, INVTEXT("在村庄建设面板免费修复「修复马厩」"),
                bStableDone ? 1 : 0, 1, bStableDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::TalkPerkinsAtStable:
        default:
            Task.Stage = INVTEXT("前往东门马厩与珀金斯交谈");
            Task.Hint = INVTEXT("东门马厩已复原，前往东门马厩与归位的马厩管理员·珀金斯对话完成任务。");
            PushObj(VillageRebuildQuest::ObjTalkPerkinsStable, INVTEXT("在东门马厩与马厩管理员·珀金斯交谈"), 0, 1, ETrackedObjectiveState::Active);
            break;
        }
    }
    else if (State.IsPart5())
    {
        const bool bTavernDone = Hills->IsTavernRepaired();
        const FLumberMillQuestState LM = Hills->GetLumberMillQuestState();
        const int32 Witches = LumberMillQuest::WitchesDefeated(LM.DefeatedMask);
        const int32 Dogs = LumberMillQuest::DogsDefeated(LM.DefeatedMask);
        const int32 Brain = LumberMillQuest::HandBrainDefeated(LM.DefeatedMask);
        const int32 Total = LumberMillQuest::TotalDefeated(LM.DefeatedMask);

        switch (Stage)
        {
        case EVillageRebuildStage::TalkNunForLumberMill:
            Task.Stage = INVTEXT("第一步 · 与教堂修女了解情况");
            Task.Hint = INVTEXT("东门马厩已恢复营业，前往教堂与修女对话了解周边失联物资营地的近况。");
            PushObj(VillageRebuildQuest::ObjTalkNunLumberStart, INVTEXT("与教堂修女对话了解情况"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::RepairTavern:
            Task.Stage = INVTEXT("重建酒馆（20 木材 / 20 石块）");
            Task.Hint = INVTEXT("先备齐 20 块木材与 20 块石块，在修女「村庄建设」中修复「重建酒馆」，以便容纳外围营地工作人员歇脚。");
            PushObj(VillageRebuildQuest::ObjGatherWood, INVTEXT("准备木材（重建酒馆）"),
                FMath::Min(WoodHeld, VillageRebuildQuest::WoodCostForTavern), VillageRebuildQuest::WoodCostForTavern,
                WoodHeld >= VillageRebuildQuest::WoodCostForTavern ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            PushObj(VillageRebuildQuest::ObjGatherStone, INVTEXT("准备石块（重建酒馆）"),
                FMath::Min(StoneHeld, VillageRebuildQuest::StoneCostForTavern), VillageRebuildQuest::StoneCostForTavern,
                StoneHeld >= VillageRebuildQuest::StoneCostForTavern ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            PushObj(VillageRebuildQuest::ObjRepairTavern, INVTEXT("在村庄建设面板修复「重建酒馆」"),
                bTavernDone ? 1 : 0, 1, bTavernDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::TalkNunForLumberCampaign:
            Task.Stage = INVTEXT("回教堂听取伐木场敌情");
            Task.Hint = INVTEXT("酒馆已重建完成，回教堂与修女对话了解林道伐木场的怪物分布并正式出发收复。");
            PushObj(VillageRebuildQuest::ObjTalkNunLumberBriefing, INVTEXT("与教堂修女交谈，出发收复伐木场"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::ClearLumberMillMonsters:
            Task.Stage = FText::Format(INVTEXT("清剿林道伐木场怪物 ({0}/{1})"), Total, LumberMillQuest::TotalMonsters);
            Task.Hint = INVTEXT("沿村东伐木林道前往破败伐木场（M 键地图已标记），清除盘踞其中的 2 只巫婆、4 只感染犬与 1 只手脑。");
            PushObj(VillageRebuildQuest::ObjClearLumberWitches, INVTEXT("清除伐木场的巫婆"),
                Witches, LumberMillQuest::WitchCount,
                Witches >= LumberMillQuest::WitchCount ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            PushObj(VillageRebuildQuest::ObjClearLumberDogs, INVTEXT("清除伐木场的感染犬"),
                Dogs, LumberMillQuest::DogCount,
                Dogs >= LumberMillQuest::DogCount ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            PushObj(VillageRebuildQuest::ObjClearLumberHandBrain, INVTEXT("清除伐木场的手脑"),
                Brain, LumberMillQuest::HandBrainCount,
                Brain >= LumberMillQuest::HandBrainCount ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::ReportLumberMillToNun:
        default:
            Task.Stage = INVTEXT("回教堂向修女汇报并了解营地升级");
            Task.Hint = INVTEXT("伐木场怪物已全部肃清！返回教堂向修女汇报恢复伐木场，并了解野外营地的升级系统。");
            PushObj(VillageRebuildQuest::ObjReportNunLumberUpgrade, INVTEXT("向修女汇报恢复伐木场并了解外围据点升级"), 0, 1, ETrackedObjectiveState::Active);
            break;
        }
    }
    else if (State.IsPart6())
    {
        const bool bQuarryDone = Hills->IsQuarryRepaired();
        const FQuarryQuestState QS = Hills->GetQuarryQuestState();
        const int32 QTotal = QuarryQuest::TotalDefeated(QS.DefeatedMask);
        const bool bQuarryMonstersCleared = QuarryQuest::AreAllMonstersDefeated(QS.DefeatedMask);
        const bool bMineDone = State.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineBossCleared);

        // STRICT NO-SPOILER RULE: Never mention Anna, Pavel, or Crystal Construct in tracker/journal!
        switch (Stage)
        {
        case EVillageRebuildStage::TalkNunForMine:
            Task.Stage = INVTEXT("第一步 · 与教堂修女了解情况");
            Task.Hint = INVTEXT("林道伐木场已收复，前往教堂与修女对话了解魔晶矿场失联的情况。");
            PushObj(VillageRebuildQuest::ObjTalkNunMineStart, INVTEXT("与教堂修女对话了解情况"), 0, 1, ETrackedObjectiveState::Active);
            break;
        case EVillageRebuildStage::ExploreMineCavern:
            if (!bQuarryDone)
            {
                Task.Stage = bQuarryMonstersCleared
                    ? INVTEXT("回报修女恢复采石场，开启矿洞入口")
                    : FText::Format(INVTEXT("收复白崖采石场 ({0}/{1}) 并探索矿洞"), QTotal, QuarryQuest::TotalMonsters);
                Task.Hint = bQuarryMonstersCleared
                    ? INVTEXT("白崖采石场怪物已清剿完毕，回教堂找修女恢复采石场即可打通矿洞入口，随后完成一次矿洞探索并击败矿洞首领。")
                    : INVTEXT("前往村南白崖采石场清除盘踞怪物并回报修女恢复采石场，打通矿洞入口后深入矿洞击败矿洞首领。");
                PushObj(VillageRebuildQuest::ObjReclaimQuarryForMine,
                    bQuarryMonstersCleared
                        ? INVTEXT("回教堂向修女汇报，恢复白崖采石场并打通矿洞入口")
                        : INVTEXT("清剿白崖采石场怪物并回修女恢复采石场"),
                    bQuarryMonstersCleared ? 0 : QTotal,
                    bQuarryMonstersCleared ? 1 : QuarryQuest::TotalMonsters,
                    ETrackedObjectiveState::Active);
                PushObj(VillageRebuildQuest::ObjClearMineCavern,
                    INVTEXT("深入白崖深窟完成一次矿洞探索（击败矿洞首领）"),
                    bMineDone ? 1 : 0, 1,
                    bMineDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Pending);
            }
            else
            {
                Task.Stage = INVTEXT("深入白崖深窟并击败矿洞首领");
                Task.Hint = INVTEXT("从村南白崖采石场的矿洞入口进入白崖深窟，完成一次矿洞探索并击败深处首领，查明矿场失联的原因。");
                PushObj(VillageRebuildQuest::ObjReclaimQuarryForMine,
                    INVTEXT("收复白崖采石场并打通矿洞入口"), 1, 1, ETrackedObjectiveState::Completed);
                PushObj(VillageRebuildQuest::ObjClearMineCavern,
                    INVTEXT("深入白崖深窟完成一次矿洞探索（击败矿洞首领）"),
                    bMineDone ? 1 : 0, 1,
                    bMineDone ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active);
            }
            break;
        case EVillageRebuildStage::ReportMineToNun:
        default:
            Task.Stage = INVTEXT("返回教堂向修女汇报矿洞调查结果");
            Task.Hint = INVTEXT("已击败白崖深窟首领并查明矿洞异变原因！返回教堂向修女汇报。");
            PushObj(VillageRebuildQuest::ObjReportNunMine, INVTEXT("返回教堂向修女汇报矿洞调查结果"), 0, 1, ETrackedObjectiveState::Active);
            break;
        }
    }
    else
    {
        Task.Stage = INVTEXT("已完成 · 第一章圆满落幕");
        Task.Hint = INVTEXT("能源中枢、双工坊、围墙、东门马厩、酒馆、伐木场均已复原，并已查明白崖深窟矿洞异变真相。");
        PushObj(VillageRebuildQuest::ObjReportNunCrystal, INVTEXT("修复教堂前的金色悬浮魔晶"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjRepairBlacksmith, INVTEXT("重建铁匠铺并拜访铁匠·福克斯"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjRepairCarpenter, INVTEXT("修复木工工坊并拜访木匠·劳伦斯"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjRepairWall, INVTEXT("采集 20 石块并修复村庄围墙"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjTalkPerkinsStable, INVTEXT("旷野营救珀金斯、学习骑乘并恢复东门马厩"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjReportNunLumberUpgrade, INVTEXT("重建酒馆（20木/20石）、收复伐木场并解锁外围据点升级"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjReportNunMine, INVTEXT("收复白崖采石场、完成一次矿洞探索并向修女汇报真相"), 1, 1, ETrackedObjectiveState::Completed);
    }
}

bool UVillageRebuildQuestSubsystem::ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const
{
    if (!IsValid(Viewer) || Task.Id != VillageRebuildQuest::TaskId || !Hills.IsValid()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    const EVillageRebuildStage Stage = State.GetStage();
    const bool bPart1Done = State.IsPart2() || State.IsPart3() || State.IsPart4() || State.IsPart5() || State.IsPart6() || State.IsCompleted();
    const bool bPart2Done = State.IsPart3() || State.IsPart4() || State.IsPart5() || State.IsPart6() || State.IsCompleted();
    const bool bPart3Done = State.IsPart4() || State.IsPart5() || State.IsPart6() || State.IsCompleted();
    const bool bPart4Done = State.IsPart5() || State.IsPart6() || State.IsCompleted();
    const bool bPart5Done = State.IsPart6() || State.IsCompleted();
    const bool bSmithDone = Hills->IsVillageBlacksmithRepaired();
    const bool bCarpDone = Hills->IsVillageCarpenterRepaired();
    const bool bWallDone = Hills->IsVillageWallRepaired();
    const bool bStableDone = Hills->IsStableRepaired();
    const bool bTavernDone = Hills->IsTavernRepaired();
    const bool bQuarryDone = Hills->IsQuarryRepaired();
    const bool bMineDone = State.HasExtFlag(FVillageRebuildQuestState::ExtFlagMineBossCleared);
    const FLumberMillQuestState LM = Hills->GetLumberMillQuestState();

    // STRICT NO-SPOILER RULE: Never mention Anna, Pavel, or Crystal Construct in journal introduction/steps!
    Out.Introduction = INVTEXT("林道村庄依托教堂前的「金色悬浮魔晶」供能，其日常维护与升级皆依赖次级蓝色魔晶。唤醒魔晶、重建双工坊、修筑围墙、恢复东门马厩并收复伐木场后，位于村南白崖采石场的魔晶矿洞却已全员失联、前去调查的队伍亦杳无音信。前往白崖采石场收复营地并深入矿洞查明异变源头。");
    Out.Reward = INVTEXT("获赠伐木斧、十字镐与良马一匹；复原能源中枢、双工坊、围墙、东门马厩、酒馆、林道伐木场与白崖采石场，并查明白崖深窟矿洞的异变真相。");

    auto PushStep = [&](FName Id, const FText& Text, const FText& Hint, ETrackedObjectiveState S, int32 Cur = 0, int32 Max = 0)
    {
        auto& Row = Out.Steps.AddDefaulted_GetRef();
        Row.Id = Id; Row.Text = Text; Row.Hint = Hint; Row.State = S; Row.Current = Cur; Row.Target = Max;
    };

    PushStep(VillageRebuildQuest::ObjDefeatAmbush, INVTEXT("1. 出东门击败伏击矿工并急救工坊工匠·劳伦斯"),
        INVTEXT("东门外有 1 只提灯矿工与 3 只十字镐矿工围攻倒地的劳伦斯；肃清怪物后长按 [E] 急救并告知来意取回金色高能魔晶块。"),
        Stage >= EVillageRebuildStage::ReportCrystalToNun ? ETrackedObjectiveState::Completed : ETrackedObjectiveState::Active,
        Stage >= EVillageRebuildStage::FirstAidLawrence ? 4 : State.DefeatedAmbushCount(), 4);
    PushStep(VillageRebuildQuest::ObjReportNunCrystal, INVTEXT("2. 回教堂向修女交差，解锁「修复水晶」并学习村庄建设面板"),
        INVTEXT("将金色高能魔晶块交予修女，自动解锁首个科技点「修复水晶」唤醒魔晶，完成任务一「修复能源魔晶」。"),
        bPart1Done ? ETrackedObjectiveState::Completed : (Stage == EVillageRebuildStage::ReportCrystalToNun ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        bPart1Done ? 1 : 0, 1);
    PushStep(VillageRebuildQuest::ObjGatherWood, INVTEXT("3. 向修女领取伐木斧，村外砍树收集 20 块木材"),
        INVTEXT("装备伐木斧前往村庄外砍伐林木，修复铁匠铺与木工工坊各需要 10 块木材。"),
        Stage >= EVillageRebuildStage::RebuildWorkshops ? ETrackedObjectiveState::Completed : ((Stage == EVillageRebuildStage::TalkNunForAxe || Stage == EVillageRebuildStage::GatherWood) ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending));
    PushStep(VillageRebuildQuest::ObjRepairBlacksmith, INVTEXT("4. 在村庄建设面板修复铁匠铺与木工工坊（各 10 木材）"),
        INVTEXT("在修女「村庄建设」中分别消耗 10 块木材重建铁匠铺与修复木工工坊。"),
        (bSmithDone && bCarpDone) ? ETrackedObjectiveState::Completed : (Stage == EVillageRebuildStage::RebuildWorkshops ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        (bSmithDone ? 1 : 0) + (bCarpDone ? 1 : 0), 2);
    PushStep(VillageRebuildQuest::ObjTalkFox, INVTEXT("5. 与铁匠·福克斯及木匠·劳伦斯交谈，了解店铺、商品与工作台"),
        INVTEXT("两位工匠复工后，前往各自店铺听取商品与工作台介绍，完成任务二「重建铁匠铺和木工工坊」。"),
        bPart2Done ? ETrackedObjectiveState::Completed : (Stage == EVillageRebuildStage::VisitArtisans ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        (State.HasFlag(FVillageRebuildQuestState::FlagTalkedBlacksmith) ? 1 : 0) + (State.HasFlag(FVillageRebuildQuestState::FlagTalkedCarpenter) ? 1 : 0), 2);
    PushStep(VillageRebuildQuest::ObjGatherStone, INVTEXT("6. 与铁匠·福克斯了解情况领取十字镐，前往东边溪流采集 20 块石块并回报"),
        INVTEXT("前往铁匠铺找福克斯了解修墙石材并领取十字镐，装备十字镐到溪流岸边采齐 20 块石块后回福克斯处交付进度。"),
        Stage >= EVillageRebuildStage::TalkNunForWall ? ETrackedObjectiveState::Completed
            : ((Stage >= EVillageRebuildStage::TalkFoxForPickaxe && Stage <= EVillageRebuildStage::DeliverStoneToFox) ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending));
    PushStep(VillageRebuildQuest::ObjRepairWall, INVTEXT("7. 回教堂找修女，在村庄建设面板消耗 20 石块修复围墙"),
        INVTEXT("听取修女关于夜间防御的叮嘱，进入「村庄建设」选择「修复城墙」消耗 20 块石块完成围墙修复。"),
        (bWallDone || bPart3Done) ? ETrackedObjectiveState::Completed
            : ((Stage == EVillageRebuildStage::TalkNunForWall || Stage == EVillageRebuildStage::RepairWall) ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        (bWallDone || bPart3Done) ? 1 : 0, 1);
    PushStep(VillageRebuildQuest::ObjSearchPerkins, INVTEXT("8. 与修女了解马厩变故，前往东原旷野搜寻并解救珀金斯"),
        INVTEXT("在 M 键大地图查看旷野大致搜寻范围，找到骑马持长弓苦战 1 巫婆与 1 巨手的马厩管理员·珀金斯并击溃怪物。"),
        Stage >= EVillageRebuildStage::HorseTutorial ? ETrackedObjectiveState::Completed
            : ((Stage >= EVillageRebuildStage::TalkNunForStable && Stage <= EVillageRebuildStage::TalkPerkinsWilderness) ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        Stage >= EVillageRebuildStage::TalkPerkinsWilderness ? 2 : State.DefeatedPerkinsMonstersCount(), 2);
    PushStep(VillageRebuildQuest::ObjHorseTutorial, INVTEXT("9. 接受珀金斯答谢良马，完成马匹属性/出战/召唤/骑乘教程"),
        INVTEXT("在背包「马匹」页设置出战，按 [X] 召唤、长按 [E] 上下马、按住 [Shift] 感受马匹体力条并了解 60 秒逃跑休养机制。"),
        Stage >= EVillageRebuildStage::TalkNunForStableRepair ? ETrackedObjectiveState::Completed
            : (Stage == EVillageRebuildStage::HorseTutorial ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending));
    PushStep(VillageRebuildQuest::ObjRepairStable, INVTEXT("10. 回教堂找修女免费修复东门马厩，并前往马厩与珀金斯交谈"),
        INVTEXT("在修女「村庄建设」面板零代价修复「修复马厩」，随后到东门马厩与归位的马厩管理员·珀金斯对话收官任务四。"),
        bPart4Done ? ETrackedObjectiveState::Completed
            : ((Stage >= EVillageRebuildStage::TalkNunForStableRepair && Stage <= EVillageRebuildStage::TalkPerkinsAtStable) ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        (bStableDone ? 1 : 0) + (bPart4Done ? 1 : 0), 2);
    PushStep(VillageRebuildQuest::ObjRepairTavern, INVTEXT("11. 与修女对话了解失联营地情况，备齐 20 木材 / 20 石块重建酒馆"),
        INVTEXT("与修女了解周边失联营地情况后，在「村庄建设」消耗 20 木材与 20 石块重建酒馆，为营地工作人员提供食宿歇脚之所。"),
        (bTavernDone && Stage >= EVillageRebuildStage::TalkNunForLumberCampaign) || bPart5Done ? ETrackedObjectiveState::Completed
            : ((Stage == EVillageRebuildStage::TalkNunForLumberMill || Stage == EVillageRebuildStage::RepairTavern) ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        bTavernDone ? 1 : 0, 1);
    PushStep(VillageRebuildQuest::ObjClearLumberWitches, INVTEXT("12. 听取修女情报，前往东林道清剿伐木场全部怪物（7 只）"),
        INVTEXT("沿村东伐木林道前往破败伐木场（M 键已标记），清剿 2 只巫婆、4 只感染犬与 1 只手脑。"),
        Stage >= EVillageRebuildStage::ReportLumberMillToNun ? ETrackedObjectiveState::Completed
            : ((Stage == EVillageRebuildStage::TalkNunForLumberCampaign || Stage == EVillageRebuildStage::ClearLumberMillMonsters) ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        Stage >= EVillageRebuildStage::ReportLumberMillToNun ? LumberMillQuest::TotalMonsters : LumberMillQuest::TotalDefeated(LM.DefeatedMask), LumberMillQuest::TotalMonsters);
    PushStep(VillageRebuildQuest::ObjReportNunLumberUpgrade, INVTEXT("13. 回教堂向修女汇报恢复伐木场，了解野外营地升级内容"),
        INVTEXT("向修女汇报后永久恢复林道伐木场并开启每日运木车队，同时了解「村庄建设 → 外围据点」的营地升级体系。"),
        bPart5Done ? ETrackedObjectiveState::Completed
            : (Stage == EVillageRebuildStage::ReportLumberMillToNun ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        bPart5Done ? 1 : 0, 1);
    PushStep(VillageRebuildQuest::ObjTalkNunMineStart, INVTEXT("14. 与教堂修女对话，了解蓝色魔晶矿场与白崖采石场的情况"),
        INVTEXT("了解金色魔晶的蓝色魔晶供能来源以及白崖采石场矿洞全员失联的变故。"),
        Stage >= EVillageRebuildStage::ExploreMineCavern ? ETrackedObjectiveState::Completed
            : (Stage == EVillageRebuildStage::TalkNunForMine ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        Stage >= EVillageRebuildStage::ExploreMineCavern ? 1 : 0, 1);
    PushStep(VillageRebuildQuest::ObjClearMineCavern, INVTEXT("15. 收复白崖采石场，并完成一次白崖深窟矿洞探索（击败矿洞首领）"),
        INVTEXT("清剿并恢复村南白崖采石场打通矿洞入口，随后进入白崖深窟突破险境并击败矿洞深处首领。"),
        (Stage >= EVillageRebuildStage::ReportMineToNun || bMineDone) ? ETrackedObjectiveState::Completed
            : (Stage == EVillageRebuildStage::ExploreMineCavern ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        (bQuarryDone ? 1 : 0) + ((Stage >= EVillageRebuildStage::ReportMineToNun || bMineDone) ? 1 : 0), 2);
    PushStep(VillageRebuildQuest::ObjReportNunMine, INVTEXT("16. 返回教堂向修女汇报矿洞调查结果，完成「探寻矿洞」"),
        INVTEXT("将在白崖深窟深处查明的魔晶异变真相回报教堂修女，完成主线第一章任务六。"),
        State.IsCompleted() ? ETrackedObjectiveState::Completed
            : (Stage == EVillageRebuildStage::ReportMineToNun ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        State.IsCompleted() ? 1 : 0, 1);
    return true;
}

bool UVillageRebuildQuestSubsystem::ReadBannerView(const APlayerController* LocalPC, FString& OutBadge, FString& OutHeadline,
    FString& OutSubline, FString& OutKeysHint, bool& bOutCombatTone, bool& bOutGoldHighlight) const
{
    if (!Hills.IsValid()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    if (!State.IsActive()) return false;

    bOutCombatTone = false;
    bOutGoldHighlight = false;

    const int32 WoodHeld = static_cast<int32>(FMath::Clamp<int64>(CountCarriedWood(LocalPC), 0, 9999));
    const int32 StoneHeld = static_cast<int32>(FMath::Clamp<int64>(CountCarriedStone(LocalPC), 0, 9999));
    const bool bSmithDone = Hills->IsVillageBlacksmithRepaired();
    const bool bCarpDone = Hills->IsVillageCarpenterRepaired();

    switch (State.GetStage())
    {
    case EVillageRebuildStage::RescueLawrenceCombat:
        OutBadge = TEXT("主线第一章 · 修复能源魔晶（1/4）");
        OutHeadline = FString::Printf(TEXT("前往东门外解救工坊工匠·劳伦斯（已击溃 %d / 4）"), State.DefeatedAmbushCount());
        OutSubline = TEXT("东边城门外有 1 只提灯矿工与 3 只十字镐矿工正在围攻倒地的劳伦斯，肃清伏击者后方能急救。");
        OutKeysHint = TEXT("沿主街向东出城门 · 跟随金色光柱定位");
        bOutCombatTone = true;
        return true;

    case EVillageRebuildStage::FirstAidLawrence:
        OutBadge = TEXT("主线第一章 · 修复能源魔晶（2/4）");
        OutHeadline = TEXT("伏击矿工已肃清 · 立即急救工坊工匠·劳伦斯");
        OutSubline = TEXT("走近跪倒在地的劳伦斯，长按 E 键为他急救并询问金色高能魔晶块的下落。");
        OutKeysHint = TEXT("长按 [E] 键急救工匠");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkLawrenceAfterRescue:
        OutBadge = TEXT("主线第一章 · 修复能源魔晶（3/4）");
        OutHeadline = TEXT("与脱险的工坊工匠·劳伦斯交谈");
        OutSubline = TEXT("告知他「修女让我来协助你」，接过沉重的金色高能魔晶块。");
        OutKeysHint = TEXT("靠近劳伦斯按 [E] 交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::ReportCrystalToNun:
        OutBadge = TEXT("主线第一章 · 修复能源魔晶（4/4）");
        OutHeadline = TEXT("携带金色高能魔晶块返回教堂向修女交差");
        OutSubline = TEXT("与修女交谈即可开启村庄建设面板、自动解锁「修复水晶」并唤醒倒伏的金色悬浮魔晶。");
        OutKeysHint = TEXT("返回西侧教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkNunForAxe:
        OutBadge = TEXT("主线第一章 · 重建铁匠铺和木工工坊（1/4）");
        OutHeadline = TEXT("能源已恢复 · 找修女领取伐木斧开启工坊重建");
        OutSubline = TEXT("与教堂修女交谈领取免费伐木斧，准备前往村外砍树备料。");
        OutKeysHint = TEXT("教堂内按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::GatherWood:
    {
        const int32 Need = (bSmithDone ? 0 : 10) + (bCarpDone ? 0 : 10);
        OutBadge = TEXT("主线第一章 · 重建铁匠铺和木工工坊（2/4）");
        OutHeadline = FString::Printf(TEXT("装备伐木斧前往村外砍树收集木材（%d / %d）"), FMath::Min(WoodHeld, Need), Need);
        OutSubline = TEXT("在背包中装备伐木斧，出城门挥斧砍伐树木拾取木材——修复铁匠铺与木工工坊各需 10 块木材。");
        OutKeysHint = TEXT("[Tab] 装备伐木斧 · [鼠标左键] 砍树 · [Z] 范围拾取木材");
        return true;
    }

    case EVillageRebuildStage::RebuildWorkshops:
        OutBadge = TEXT("主线第一章 · 重建铁匠铺和木工工坊（3/4）");
        OutHeadline = FString::Printf(TEXT("木材已齐 · 返回教堂修复铁匠铺与木工工坊（%d / 2）"), (bSmithDone ? 1 : 0) + (bCarpDone ? 1 : 0));
        OutSubline = TEXT("与修女交谈打开「村庄建设」，分别消耗 10 块木材解锁修复「重建铁匠铺」与「修复木工工坊」。");
        OutKeysHint = TEXT("教堂找修女 → 村庄建设 → 修复双工坊");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::VisitArtisans:
    {
        const bool bFox = State.HasFlag(FVillageRebuildQuestState::FlagTalkedBlacksmith);
        const bool bLaw = State.HasFlag(FVillageRebuildQuestState::FlagTalkedCarpenter);
        OutBadge = TEXT("主线第一章 · 重建铁匠铺和木工工坊（4/4）");
        OutHeadline = FString::Printf(TEXT("拜访两位复工工匠（%d / 2）"), (bFox ? 1 : 0) + (bLaw ? 1 : 0));
        OutSubline = (!bFox && !bLaw)
            ? TEXT("分别前往铁匠铺与木工工坊，与铁匠·福克斯和木匠·劳伦斯交谈了解商品与工作台。")
            : (!bFox ? TEXT("已了解木工工坊 · 接下来前往对面铁匠铺与铁匠·福克斯交谈。")
                     : TEXT("已了解铁匠铺 · 接下来前往对面木工工坊与木匠·劳伦斯交谈。"));
        OutKeysHint = TEXT("靠近工匠按 [E] 交谈");
        bOutGoldHighlight = true;
        return true;
    }

    case EVillageRebuildStage::TalkFoxForPickaxe:
        OutBadge = TEXT("主线第一章 · 采集石材（1/5）");
        OutHeadline = TEXT("前往铁匠铺找铁匠·福克斯了解情况并领取十字镐");
        OutSubline = TEXT("铁匠·福克斯将赠予你一把十字镐，并指引你前往村东溪流边开采修墙所需的石材。");
        OutKeysHint = TEXT("前往铁匠铺 · 按 [E] 与铁匠·福克斯交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::GatherStone:
        OutBadge = TEXT("主线第一章 · 采集石材（2/5）");
        OutHeadline = FString::Printf(TEXT("装备十字镐到村东溪流边采集石块（%d / %d）"),
            FMath::Min(StoneHeld, VillageRebuildQuest::StoneCostForWall), VillageRebuildQuest::StoneCostForWall);
        OutSubline = TEXT("在背包右键装备十字镐，沿东门大道前往溪流岸边敲碎露头石块（按大小产 1~2 块，2×2 占格）。");
        OutKeysHint = TEXT("[Tab] 装备十字镐 · [鼠标左键] 采石 · [Z] 拾取石块");
        return true;

    case EVillageRebuildStage::DeliverStoneToFox:
        OutBadge = TEXT("主线第一章 · 采集石材（3/5）");
        OutHeadline = TEXT("已备齐 20 块石块 · 回铁匠铺找铁匠·福克斯交付");
        OutSubline = TEXT("带着采好的 20 块石块回铁匠铺向福克斯报喜，他会指引你前往修女处修筑矮墙。");
        OutKeysHint = TEXT("返回铁匠铺 · 按 [E] 与铁匠·福克斯交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkNunForWall:
        OutBadge = TEXT("主线第一章 · 采集石材（4/5）");
        OutHeadline = TEXT("携带 20 块石块返回教堂找修女修复围墙");
        OutSubline = TEXT("夜幕随时可能引来怪物袭村，立即回教堂与修女交谈并开启围墙修复工程。");
        OutKeysHint = TEXT("返回教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::RepairWall:
        OutBadge = TEXT("主线第一章 · 采集石材（5/5）");
        OutHeadline = TEXT("打开「村庄建设」消耗 20 石块修复村庄围墙");
        OutSubline = TEXT("与修女交谈进入「村庄建设」面板，选中「修复城墙」消耗 20 块石块完成矮墙与村门修筑。");
        OutKeysHint = TEXT("教堂找修女 → 村庄建设 → 修复城墙（20 石块）");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkNunForStable:
        OutBadge = TEXT("主线第一章 · 恢复马厩（1/6）");
        OutHeadline = TEXT("围墙已修筑完成 · 回教堂向修女了解马厩情况");
        OutSubline = TEXT("这片位面十分辽阔，远行必须依靠马匹；去教堂向修女了解被毁马厩与失踪管理员的下落。");
        OutKeysHint = TEXT("返回教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::SearchAndRescuePerkins:
        if (!State.HasExtFlag(FVillageRebuildQuestState::ExtFlagPerkinsFound))
        {
            OutBadge = TEXT("主线第一章 · 恢复马厩（2/6）");
            OutHeadline = TEXT("前往东原旷野搜寻失踪的马厩管理员·珀金斯");
            OutSubline = TEXT("按 [M] 查看大地图淡金搜寻圆圈（圆心为大致范围），跨过东溪木桥在草坡丘陵中搜寻珀金斯与马群。");
            OutKeysHint = TEXT("按 [M] 打开大地图查看东原旷野搜寻范围");
            bOutGoldHighlight = true;
            return true;
        }
        OutBadge = TEXT("主线第一章 · 恢复马厩（2/6）");
        OutHeadline = FString::Printf(TEXT("驰援骑马战斗的珀金斯 · 击败巫婆与巨手（%d / 2）"), State.DefeatedPerkinsMonstersCount());
        OutSubline = TEXT("珀金斯正持高地长弓在马背上牵制敌人，快集中火力击败 1 只巫婆与 1 只巨手！");
        OutKeysHint = TEXT("击败现场全部怪物 · 胜利后将触发临时无敌安全对话");
        bOutCombatTone = true;
        return true;

    case EVillageRebuildStage::TalkPerkinsWilderness:
        OutBadge = TEXT("主线第一章 · 恢复马厩（3/6）");
        OutHeadline = TEXT("与马厩管理员·珀金斯交谈并收下答谢良马");
        OutSubline = TEXT("怪物已尽数击溃，珀金斯正准备赠予你一匹良马并嘱托你先回教堂复命。");
        OutKeysHint = TEXT("靠近骑马的珀金斯按 [E] 交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::HorseTutorial:
        if (GetWorld() && GetWorld()->GetNetMode() == NM_Client)
        {
            const UGameInstance* GI = GetWorld()->GetGameInstance();
            const UColdSteelStatusModel* LocalModel = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
            if (!LocalModel || LocalModel->ProfileView().MountRoster.Horses.IsEmpty())
            {
                OutBadge = TEXT("马匹教程 · 已同步主机进度");
                OutHeadline = TEXT("主机正在体验马匹教程 · 完成后一同回村修复马厩");
                OutSubline = TEXT("当前主机正处于获赠良马后的马匹教程阶段；若你暂未拥有坐骑，可随队护航并在东门马厩修复后选购良马。");
                OutKeysHint = TEXT("等待主机完成骑乘体验 · 随后回教堂免费修复东门马厩");
                bOutGoldHighlight = true;
                return true;
            }
        }
        if (HorseTutorialStep <= 0)
        {
            OutBadge = TEXT("马匹教程 · 第 1 / 4 步 · 属性与出战");
            OutHeadline = TEXT("按 [Tab/B] 打开背包 →「马匹」页，查看属性并点击「设为出战」");
            OutSubline = TEXT("在马匹栏可检视坐骑生命、体力、速度、六维成长词缀与马具/鞍囊槽；点击「设为出战」即可绑定随行坐骑。");
            OutKeysHint = TEXT("[Tab / B] 打开背包 → 点击上方「马匹」标签 → 设为出战");
            bOutGoldHighlight = true;
            return true;
        }
        if (HorseTutorialStep == 1)
        {
            OutBadge = TEXT("马匹教程 · 第 2 / 4 步 · 召唤与上马");
            OutHeadline = TEXT("在空地按 [X] 吹哨召唤出战马匹，靠近后长按 [E] 翻身上马");
            OutSubline = TEXT("按 [X] 可随时召唤或收回出战马匹；下马时靠近坐骑短按 [E] 切换跟随/原地待命，长按 [E] 上马。");
            OutKeysHint = TEXT("[X] 吹哨召唤/收回 · 靠近长按 [E] 上马 · 短按 [E] 跟随/待命");
            bOutGoldHighlight = true;
            return true;
        }
        if (HorseTutorialStep == 2)
        {
            OutBadge = TEXT("马匹教程 · 第 3 / 4 步 · 体力条与逃跑保护");
            OutHeadline = TEXT("按住 [Shift] 疾驰体验马匹体力条（[Space] 跳跃）");
            OutSubline = TEXT("疾驰与跳跃会消耗下方马匹体力条，耗尽力竭后放慢或停步即可回体；马匹气血归零不会永久死亡，而是受惊甩落骑手逃离并进入 60 秒休养冷却（静止可自愈，马匹详情页也可喂药水回血）。");
            OutKeysHint = TEXT("按住 [Shift] 疾驰 · [Space] 跳跃 · 留意下方马匹生命/体力条");
            bOutGoldHighlight = true;
            return true;
        }
        OutBadge = TEXT("马匹教程 · 第 4 / 4 步 · 下马与启程回村");
        OutHeadline = TEXT("减速后长按 [E] 练习下马，或直接策马返回村庄找修女复命");
        OutSubline = TEXT("已掌握全部马匹基础要领！长按 [E] 下马或策马跨越东溪木桥回村即可结束教程并前往教堂修复马厩。");
        OutKeysHint = TEXT("长按 [E] 下马 · 或策马向西回林道村庄");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkNunForStableRepair:
        OutBadge = TEXT("主线第一章 · 恢复马厩（5/6）");
        OutHeadline = TEXT("策马返回村庄教堂向修女复命，免费修复东门马厩");
        OutSubline = TEXT("将珀金斯平安脱险的消息告知修女，即可在村庄建设中零代价复原东门马厩。");
        OutKeysHint = TEXT("返回教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::RepairStable:
        OutBadge = TEXT("主线第一章 · 恢复马厩（5/6）");
        OutHeadline = TEXT("打开「村庄建设」免费修复「修复马厩」（无任何消耗）");
        OutSubline = TEXT("在修女的村庄建设树选中「修复马厩」一键复原马厩建筑与围栏，迎回珀金斯与马群。");
        OutKeysHint = TEXT("教堂找修女 → 村庄建设 → 修复马厩（免费）");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkPerkinsAtStable:
        OutBadge = TEXT("主线第一章 · 恢复马厩（6/6）");
        OutHeadline = TEXT("前往东门马厩与归位的马厩管理员·珀金斯交谈");
        OutSubline = TEXT("东门马厩已恢复如新！前往东门马厩找珀金斯听取马市与马具介绍，圆满完成主线任务四。");
        OutKeysHint = TEXT("前往村东门马厩 · 按 [E] 与珀金斯交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkNunForLumberMill:
        OutBadge = TEXT("主线第一章 · 收复伐木场（1/4）");
        OutHeadline = TEXT("第一步 · 返回教堂与修女对话了解情况");
        OutSubline = TEXT("城镇周边的物资营地目前均已失联被怪物占据；前往教堂向修女了解收复计划。");
        OutKeysHint = TEXT("返回教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::RepairTavern:
    {
        const bool bWoodOk = WoodHeld >= VillageRebuildQuest::WoodCostForTavern;
        const bool bStoneOk = StoneHeld >= VillageRebuildQuest::StoneCostForTavern;
        OutBadge = TEXT("主线第一章 · 收复伐木场（2/4）");
        OutHeadline = (bWoodOk && bStoneOk)
            ? TEXT("材料已齐 · 找修女打开「村庄建设」重建酒馆（20 木 / 20 石）")
            : FString::Printf(TEXT("备齐材料重建酒馆：木材 %d/20 · 石块 %d/20"),
                FMath::Min(WoodHeld, VillageRebuildQuest::WoodCostForTavern),
                FMath::Min(StoneHeld, VillageRebuildQuest::StoneCostForTavern));
        OutSubline = (bWoodOk && bStoneOk)
            ? TEXT("20 块木材与 20 块石块均已就绪！回教堂打开「村庄建设 → 重建酒馆」，为营地工作人员建好歇脚之所。")
            : TEXT("收复外围营地前须先重建酒馆以容纳工作人员休息（需 20 木材 + 20 石块：村外砍树、溪流岸边采石）。");
        OutKeysHint = (bWoodOk && bStoneOk)
            ? TEXT("教堂找修女 → 村庄建设 → 重建酒馆（20 木材 / 20 石块）")
            : TEXT("伐木斧砍树集木 · 十字镐沿东溪采石 · 凑齐后找修女重建酒馆");
        bOutGoldHighlight = (bWoodOk && bStoneOk);
        return true;
    }

    case EVillageRebuildStage::TalkNunForLumberCampaign:
        OutBadge = TEXT("主线第一章 · 收复伐木场（3/4）");
        OutHeadline = TEXT("酒馆已建成 · 回教堂找修女了解伐木场敌情并出发");
        OutSubline = TEXT("工作人员已有安身歇脚的酒馆！与修女交谈确认林道伐木场的怪物分布，正式启程收复。");
        OutKeysHint = TEXT("返回教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::ClearLumberMillMonsters:
    {
        const FLumberMillQuestState LM = Hills->GetLumberMillQuestState();
        const int32 Witches = LumberMillQuest::WitchesDefeated(LM.DefeatedMask);
        const int32 Dogs = LumberMillQuest::DogsDefeated(LM.DefeatedMask);
        const int32 Brain = LumberMillQuest::HandBrainDefeated(LM.DefeatedMask);
        const int32 Total = LumberMillQuest::TotalDefeated(LM.DefeatedMask);
        OutBadge = TEXT("主线第一章 · 收复伐木场（3/4）");
        OutHeadline = FString::Printf(TEXT("清剿林道伐木场怪物（%d / %d） · 巫婆 %d/2 · 感染犬 %d/4 · 手脑 %d/1"),
            Total, LumberMillQuest::TotalMonsters, Witches, Dogs, Brain);
        OutSubline = TEXT("沿村东伐木林道前往破败伐木场（M 键已标记）：提防巫婆远程掷毒与感染犬扑咬，手脑咆哮时暴露口部弱点！");
        OutKeysHint = TEXT("按 [M] 查看林道伐木场位置 · 肃清全部 7 只怪物");
        bOutCombatTone = true;
        return true;
    }

    case EVillageRebuildStage::ReportLumberMillToNun:
        OutBadge = TEXT("主线第一章 · 收复伐木场（4/4）");
        OutHeadline = TEXT("伐木场怪物已肃清 · 回教堂向修女汇报并了解营地升级");
        OutSubline = TEXT("返回教堂找修女汇报收复捷报，永久恢复林道伐木场并了解野外营地的据点升级内容。");
        OutKeysHint = TEXT("返回教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::TalkNunForMine:
        OutBadge = TEXT("主线第一章 · 探寻矿洞（1/3）");
        OutHeadline = TEXT("第一步 · 与教堂修女对话了解矿洞情况");
        OutSubline = TEXT("伐木场已恢复运转！前往教堂向修女了解金色魔晶的供能来源与白崖采石场矿洞失联的变故。");
        OutKeysHint = TEXT("教堂内 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    case EVillageRebuildStage::ExploreMineCavern:
    {
        const bool bQuarryDone = Hills->IsQuarryRepaired();
        const FQuarryQuestState QS = Hills->GetQuarryQuestState();
        const int32 QTotal = QuarryQuest::TotalDefeated(QS.DefeatedMask);
        const bool bQuarryCleared = QuarryQuest::AreAllMonstersDefeated(QS.DefeatedMask);
        OutBadge = TEXT("主线第一章 · 探寻矿洞（2/3）");
        if (!bQuarryDone)
        {
            OutHeadline = bQuarryCleared
                ? TEXT("采石场怪物已清剿 · 回教堂恢复采石场以打通矿洞入口")
                : FString::Printf(TEXT("前往村南收复白崖采石场（%d / %d），随后深入矿洞"), QTotal, QuarryQuest::TotalMonsters);
            OutSubline = bQuarryCleared
                ? TEXT("向修女汇报恢复白崖采石场即可清理塌方、开放白崖深窟入口，进而深入矿洞击败首领。")
                : TEXT("先清剿盘踞白崖采石场的怪物并回修女恢复营地，打通白崖深窟入口后完成一次矿洞探索（击败矿洞首领）。");
            OutKeysHint = bQuarryCleared
                ? TEXT("返回教堂找修女选择「我已经清理了采石场」")
                : TEXT("按 [M] 查看村南白崖采石场位置 · 清剿怪物并恢复营地");
            bOutCombatTone = !bQuarryCleared;
            bOutGoldHighlight = bQuarryCleared;
        }
        else
        {
            OutHeadline = TEXT("深入白崖深窟完成一次矿洞探索（击败矿洞首领）");
            OutSubline = TEXT("从白崖采石场崖壁入口进入白崖深窟，突破沿途矿道险境并击败矿洞深处首领，查明矿场失联原因。");
            OutKeysHint = TEXT("前往白崖采石场崖壁入口 · 按 [E] 进入白崖深窟");
            bOutCombatTone = true;
        }
        return true;
    }

    case EVillageRebuildStage::ReportMineToNun:
        OutBadge = TEXT("主线第一章 · 探寻矿洞（3/3）");
        OutHeadline = TEXT("已击败矿洞首领 · 回教堂向修女汇报矿洞真相");
        OutSubline = TEXT("返回林道村庄教堂，向修女汇报矿洞深处魔晶异变的真相。");
        OutKeysHint = TEXT("返回教堂 · 按 [E] 与修女交谈");
        bOutGoldHighlight = true;
        return true;

    default:
        return false;
    }
}
