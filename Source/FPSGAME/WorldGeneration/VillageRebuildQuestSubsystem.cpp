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
        if (auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
        {
            Tracking->UnregisterSource(this);
        }
    }
    DespawnAmbushMiners();
    DespawnAmbushLawrence();
    DestroyGuidanceBeacon();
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
        if (State.HasFlag(FVillageRebuildQuestState::FlagCrystalTechUnlocked) || State.IsPart2() || State.IsCompleted())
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

    if (!Hills->HasAuthority()) return;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    EnsureEncounterActors(State);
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
    ObservedStage = NewStage;
    ObservedFlags = State.Flags;
    ObservedGeneration = State.Generation;
    bObservedInit = true;

    if (bGenChanged && WorldActor->HasAuthority())
    {
        DespawnAmbushMiners();
        DespawnAmbushLawrence();
    }

    UpdateGuidanceBeacon(State);
    if (World->GetNetMode() == NM_DedicatedServer) return;

    auto* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>();
    auto* GI = World->GetGameInstance();
    auto* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;

    if (NewStage == PrevStage)
    {
        if (bGenChanged && State.IsActive() && Tracking && Tracking->SelectedTask().IsNone())
        {
            Tracking->SelectTask(VillageRebuildQuest::TaskId);
        }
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
        return;
    }

    if (PrevStage == EVillageRebuildStage::Locked && State.IsActive())
    {
        if (Tracking && (Tracking->SelectedTask().IsNone() || Tracking->SelectedTask() == NewPlayerTutorial::TaskId))
        {
            Tracking->SelectTask(VillageRebuildQuest::TaskId);
        }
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
        Model->PostBannerNotice(TEXT("任务一「修复能源魔晶」完成！"),
            TEXT("金色悬浮魔晶已重新升空恢复供电！返回与修女交谈，接取「重建铁匠铺和木工工坊」。"),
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
    else if (NewStage == EVillageRebuildStage::Completed)
    {
        ShowCompletionUntil = World->GetTimeSeconds() + 6.5;
        if (Model)
        {
            Model->PostBannerNotice(TEXT("主线第一章 · 重建村庄 圆满完成"),
                TEXT("能源中枢、铁匠铺与木工工坊全部恢复运转！接下来可自由探索与继续扩建村庄。"),
                FString(), 5.5f, EColdSteelNoticeTone::Success);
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
        : (State.IsPart2() ? INVTEXT("主线第一章 · 重建铁匠铺和木工工坊") : INVTEXT("主线第一章 · 重建村庄"));
    Task.Area = bJournal ? INVTEXT("主线任务 · 林道村庄") : INVTEXT("林道村庄");
    Task.Priority = 135;
    Task.State = State.IsCompleted() ? ETrackedTaskState::Completed : ETrackedTaskState::InProgress;

    const APlayerController* PC = Cast<APlayerController>(Viewer->GetController());
    const int32 WoodHeld = static_cast<int32>(FMath::Clamp<int64>(CountCarriedWood(PC), 0, 9999));
    const bool bSmithDone = Hills->IsVillageBlacksmithRepaired();
    const bool bCarpDone = Hills->IsVillageCarpenterRepaired();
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
            Task.Stage = INVTEXT("与教堂修女交谈");
            Task.Hint = INVTEXT("在教堂与修女交谈，领取伐木斧并了解重建铁匠铺与木工工坊的木材需求。");
            PushObj(VillageRebuildQuest::ObjGetAxeFromNun, INVTEXT("向修女领取伐木斧"), 0, 1, ETrackedObjectiveState::Active);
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
    else
    {
        Task.Stage = INVTEXT("已完成 · 村庄重焕生机");
        Task.Hint = INVTEXT("金色悬浮魔晶已唤醒，铁匠铺与木工工坊已全面复原并开业。");
        PushObj(VillageRebuildQuest::ObjReportNunCrystal, INVTEXT("修复教堂前的金色悬浮魔晶"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjRepairBlacksmith, INVTEXT("重建铁匠铺并拜访铁匠·福克斯"), 1, 1, ETrackedObjectiveState::Completed);
        PushObj(VillageRebuildQuest::ObjRepairCarpenter, INVTEXT("修复木工工坊并拜访木匠·劳伦斯"), 1, 1, ETrackedObjectiveState::Completed);
    }
}

bool UVillageRebuildQuestSubsystem::ReadJournalDetails(const APawn* Viewer, const FTrackedTaskView& Task, FTaskJournalDetails& Out) const
{
    if (!IsValid(Viewer) || Task.Id != VillageRebuildQuest::TaskId || !Hills.IsValid()) return false;
    const FVillageRebuildQuestState State = Hills->GetVillageRebuildQuestState();
    const EVillageRebuildStage Stage = State.GetStage();
    const bool bPart1Done = State.IsPart2() || State.IsCompleted();
    const bool bSmithDone = Hills->IsVillageBlacksmithRepaired();
    const bool bCarpDone = Hills->IsVillageCarpenterRepaired();

    Out.Introduction = INVTEXT("林道村庄依托教堂前的「金色悬浮魔晶」供能。位面波动与怪物袭扰令魔晶坠落停摆，工坊工匠·劳伦斯外出取回「金色高能魔晶块」却在东边城门外遭到矿工伏击。救回劳伦斯并唤醒魔晶后，即可借助修女的村庄建设体系砍木备料、重建铁匠铺与木工工坊，让村庄重新站稳脚跟。");
    Out.Reward = INVTEXT("解锁「修复水晶」恢复全村供电与村庄建设面板教程；获赠伐木斧；复原铁匠铺（铁匠·福克斯）与木工工坊（木匠·劳伦斯）及配套工作台。");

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
        INVTEXT("两位工匠复工后，前往各自店铺听取商品与工作台介绍即可完成主线第一章。"),
        State.IsCompleted() ? ETrackedObjectiveState::Completed : (Stage == EVillageRebuildStage::VisitArtisans ? ETrackedObjectiveState::Active : ETrackedObjectiveState::Pending),
        (State.HasFlag(FVillageRebuildQuestState::FlagTalkedBlacksmith) ? 1 : 0) + (State.HasFlag(FVillageRebuildQuestState::FlagTalkedCarpenter) ? 1 : 0), 2);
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

    default:
        return false;
    }
}
