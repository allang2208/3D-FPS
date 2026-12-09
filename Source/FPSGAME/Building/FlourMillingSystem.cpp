#include "FlourMillingSystem.h"
#include "../FPSWeatherManager.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelStationNetwork.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"

namespace
{
    // Prefix all file-local helpers for Unity-build hygiene.
    bool MillDeductMaterial(FColdSteelProfile& P, const FString& Def, int64 Count)
    {
        if (Count <= 0) return true;
        int64 Available = 0;
        for (const FColdSteelItem& Item : P.Items)
        {
            if (Item.Definition == Def
                && (Item.Place == 0
                    || Item.Place == ColdSteelInventory::ColdSteelCompartment::Place
                    || (Item.Place == 4 && Item.Container.IsEmpty())))
            {
                Available += Item.Count;
            }
        }
        if (Available < Count) return false;

        int64 Left = Count;
        // Deduct backpack (0) -> compartment (5) -> personal main warehouse (4) — identical to Crafting/Smelting.
        for (int32 Place : {0, 5, 4})
        {
            for (int32 Index = P.Items.Num() - 1; Index >= 0 && Left > 0; --Index)
            {
                FColdSteelItem& Item = P.Items[Index];
                if (Item.Definition != Def || Item.Place != Place || (Place == 4 && !Item.Container.IsEmpty())) continue;
                const int64 Used = FMath::Min(Left, Item.Count);
                Item.Count -= Used;
                Left -= Used;
                if (Item.Count <= 0) P.Items.RemoveAt(Index);
            }
        }
        return Left == 0;
    }

    bool MillGrantFlourStacks(UColdSteelStatusModel* Model, FColdSteelProfile& P, int64 TotalBags)
    {
        if (!Model || TotalBags <= 0) return false;
        int64 Remaining = TotalBags;
        while (Remaining > 0)
        {
            const int64 Chunk = FMath::Min<int64>(Remaining, UFlourMillingSystem::FlourStackLimit);
            const FColdSteelItem Stack = Model->CreateItem(UFlourMillingSystem::FlourItemId(), Chunk);
            if (Stack.Data.IsEmpty() || !ColdSteelInventory::Insert(P.Items, Stack))
            {
                return false;
            }
            Remaining -= Chunk;
        }
        return true;
    }

    bool MillJobsEquivalent(const FColdSteelFlourMillJob& A, const FColdSteelFlourMillJob& B)
    {
        return A.bActive == B.bActive
            && A.BatchCount == B.BatchCount
            && A.bComplete == B.bComplete
            && A.ClockWorldKey == B.ClockWorldKey
            && FMath::IsNearlyEqual(A.TotalGameHours, B.TotalGameHours, 1e-4)
            && FMath::IsNearlyEqual(A.ElapsedGameHours, B.ElapsedGameHours, 1e-4)
            && FMath::IsNearlyEqual(A.LastClockGameHours, B.LastClockGameHours, 1e-4);
    }
}

void UColdSteelStatusModel::SyncFlourMillJob(const FColdSteelFlourMillJob& Job, bool bPersist)
{
    if (MillJobsEquivalent(Current.FlourMillJob, Job)) return;
    const bool bJustCompleted = Job.bComplete && !Current.FlourMillJob.bComplete;
    Current.FlourMillJob = Job;
    if (bJustCompleted)
    {
        OnChanged.Broadcast();
    }
    if (bPersist && !bNetShadowProfile && !HasUnconfirmedTransactionSave())
    {
        PersistState(Snapshot(), false);
    }
}

void UFlourMillingSystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    ClockTickerHandle = FTSTicker::GetCoreTicker().AddTicker(
        FTickerDelegate::CreateUObject(this, &UFlourMillingSystem::TickAuthorityClocks),
        1.0f);
}

void UFlourMillingSystem::Deinitialize()
{
    if (ClockTickerHandle.IsValid())
    {
        FTSTicker::GetCoreTicker().RemoveTicker(ClockTickerHandle);
        ClockTickerHandle.Reset();
    }
    CachedWeather.Reset();
    CachedWeatherWorld.Reset();
    Super::Deinitialize();
}

UColdSteelStatusModel* UFlourMillingSystem::ActiveModel() const
{
    return ColdSteelAuthority::Model(this);
}

bool UFlourMillingSystem::SampleWorldClock(double& OutCalendarHours, FString& OutWorldKey) const
{
    UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld()) return false;

    if (CachedWeatherWorld.Get() != World || !CachedWeather.IsValid())
    {
        CachedWeatherWorld = World;
        CachedWeather.Reset();
        for (TActorIterator<AFPSWeatherManager> It(World); It; ++It)
        {
            CachedWeather = *It;
            break;
        }
    }
    const AFPSWeatherManager* Weather = CachedWeather.Get();
    if (!Weather || !Weather->IsWeatherStateReady()) return false;

    OutCalendarHours = static_cast<double>(Weather->GetScheduleDay()) * 24.0
        + static_cast<double>(FMath::Clamp(Weather->NormalizedDayTime, 0.f, 1.f)) * 24.0;
    OutWorldKey = UWorld::RemovePIEPrefix(World->GetMapName());
    return FMath::IsFinite(OutCalendarHours);
}

FColdSteelFlourMillJob UFlourMillingSystem::EvaluateJob(const FColdSteelFlourMillJob& Raw) const
{
    FColdSteelFlourMillJob Out = Raw;
    if (!Out.bActive)
    {
        Out.BatchCount = 0;
        Out.ElapsedGameHours = 0.0;
        Out.bComplete = false;
        return Out;
    }

    Out.BatchCount = FMath::Clamp(Out.BatchCount, 1, static_cast<int32>(MaxBatch));
    if (!FMath::IsFinite(Out.TotalGameHours) || Out.TotalGameHours <= 0.0)
    {
        Out.TotalGameHours = HoursPerBag * static_cast<double>(Out.BatchCount);
    }
    if (!FMath::IsFinite(Out.ElapsedGameHours) || Out.ElapsedGameHours < 0.0)
    {
        Out.ElapsedGameHours = 0.0;
    }

    if (Out.bComplete || Out.ElapsedGameHours >= Out.TotalGameHours - 1e-4)
    {
        Out.ElapsedGameHours = Out.TotalGameHours;
        Out.bComplete = true;
        return Out;
    }

    double NowHours = 0.0;
    FString WorldKey;
    if (SampleWorldClock(NowHours, WorldKey))
    {
        const bool bSameWorld = Out.ClockWorldKey.IsEmpty() || Out.ClockWorldKey == WorldKey;
        if (bSameWorld && Out.LastClockGameHours >= 0.0 && NowHours > Out.LastClockGameHours)
        {
            const double DeltaHours = NowHours - Out.LastClockGameHours;
            Out.ElapsedGameHours = FMath::Min(Out.TotalGameHours, Out.ElapsedGameHours + DeltaHours);
        }
        Out.LastClockGameHours = NowHours;
        Out.ClockWorldKey = WorldKey;
        if (Out.ElapsedGameHours >= Out.TotalGameHours - 1e-4)
        {
            Out.ElapsedGameHours = Out.TotalGameHours;
            Out.bComplete = true;
        }
    }
    return Out;
}

void UFlourMillingSystem::AdvanceModelJobClock(UColdSteelStatusModel* Model, bool bAllowPersist)
{
    if (!Model) return;
    const FColdSteelFlourMillJob& Raw = Model->FlourMillJob();
    if (!Raw.bActive || Raw.bComplete) return;

    const FColdSteelFlourMillJob Evaluated = EvaluateJob(Raw);
    if (MillJobsEquivalent(Raw, Evaluated)) return;

    const bool bJustCompleted = Evaluated.bComplete && !Raw.bComplete;
    const bool bSignificantStep = FMath::Abs(Evaluated.ElapsedGameHours - Raw.ElapsedGameHours) >= 0.25;
    Model->SyncFlourMillJob(Evaluated, bAllowPersist && (bJustCompleted || bSignificantStep));
}

bool UFlourMillingSystem::TickAuthorityClocks(float DeltaSeconds)
{
    UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_Client)
    {
        return true;
    }

    const double NowPlatform = FPlatformTime::Seconds();
    const bool bCanPersist = (NowPlatform - LastPersistCheckSeconds) >= 15.0;
    if (bCanPersist)
    {
        LastPersistCheckSeconds = NowPlatform;
    }

    // Host / Standalone local profile
    if (UColdSteelStatusModel* LocalModel = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr)
    {
        AdvanceModelJobClock(LocalModel, bCanPersist);
    }

    // Connected multiplayer guests (server shadow profiles)
    if (const AGameStateBase* GS = World->GetGameState())
    {
        for (APlayerState* PSBase : GS->PlayerArray)
        {
            if (AColdSteelPlayerState* CSPS = Cast<AColdSteelPlayerState>(PSBase))
            {
                if (UColdSteelStatusModel* Shadow = CSPS->GetShadowModel())
                {
                    const bool bWasComplete = Shadow->FlourMillJob().bComplete;
                    AdvanceModelJobClock(Shadow, false);
                    if (!bWasComplete && Shadow->FlourMillJob().bComplete)
                    {
                        CSPS->MarkGuestProfileDirty();
                    }
                }
            }
        }
    }
    return true;
}

FColdSteelFlourMillJob UFlourMillingSystem::CurrentJob(const UColdSteelStatusModel* Model) const
{
    const UColdSteelStatusModel* M = Model ? Model : ActiveModel();
    if (!M) return FColdSteelFlourMillJob{};
    return EvaluateJob(M->FlourMillJob());
}

bool UFlourMillingSystem::HasActiveJob(const UColdSteelStatusModel* Model) const
{
    return CurrentJob(Model).bActive;
}

bool UFlourMillingSystem::IsJobComplete(const UColdSteelStatusModel* Model) const
{
    const FColdSteelFlourMillJob Job = CurrentJob(Model);
    return Job.bActive && Job.bComplete;
}

float UFlourMillingSystem::JobProgress(const UColdSteelStatusModel* Model) const
{
    const FColdSteelFlourMillJob Job = CurrentJob(Model);
    if (!Job.bActive || Job.TotalGameHours <= 0.0) return 0.f;
    if (Job.bComplete) return 1.f;
    return FMath::Clamp(static_cast<float>(Job.ElapsedGameHours / Job.TotalGameHours), 0.f, 1.f);
}

double UFlourMillingSystem::RemainingGameHours(const UColdSteelStatusModel* Model) const
{
    const FColdSteelFlourMillJob Job = CurrentJob(Model);
    if (!Job.bActive || Job.bComplete) return 0.0;
    return FMath::Max(0.0, Job.TotalGameHours - Job.ElapsedGameHours);
}

int64 UFlourMillingSystem::AvailableWheat(const UColdSteelStatusModel* Model) const
{
    const UColdSteelStatusModel* M = Model ? Model : ActiveModel();
    return M ? M->CountMaterial(WheatItemId()) : 0;
}

int64 UFlourMillingSystem::MaxAffordableBatch(const UColdSteelStatusModel* Model) const
{
    const UColdSteelStatusModel* M = Model ? Model : ActiveModel();
    if (!M) return 0;
    if (UDevelopmentTuningSubsystem::IsFreeCrafting(M)) return MaxBatch;
    return FMath::Clamp<int64>(AvailableWheat(M) / WheatPerBag, 0, MaxBatch);
}

bool UFlourMillingSystem::StartMilling(int64 Batch, FString& Reason, AActor* MillKeeper)
{
    Reason.Reset();
    Batch = FMath::Clamp<int64>(Batch, 1, MaxBatch);

    if (ColdSteelStationNet::IsClient(this))
    {
        const bool bSent = ColdSteelStationNet::Request(this, TEXT("mill.start"), NAME_None, Batch, MillKeeper);
        Reason = bSent ? TEXT("正在向风车磨坊提交磨粉请求…") : TEXT("当前操作尚未同步，请稍后重试");
        return bSent;
    }

    UColdSteelStatusModel* M = ActiveModel();
    if (!M)
    {
        Reason = TEXT("角色数据未就绪");
        return false;
    }
    M->SyncRuntime();

    // Ensure windmill is actually repaired in TemperateHills worlds.
    if (UWorld* World = GetWorld())
    {
        for (TActorIterator<ATemperateHillsWorld> It(World); It; ++It)
        {
            if (!It->IsWindmillRepaired())
            {
                Reason = TEXT("风车尚未修复，暂时无法磨粉");
                return false;
            }
            break;
        }
    }

    const FColdSteelFlourMillJob Existing = EvaluateJob(M->FlourMillJob());
    if (Existing.bActive)
    {
        Reason = Existing.bComplete ? TEXT("磨坊已有磨好的面粉，请先取出") : TEXT("石磨正在运转中，请等待本批磨粉完成");
        return false;
    }

    if (M->CreateItem(FlourItemId()).Data.IsEmpty())
    {
        Reason = TEXT("物品目录缺少面粉定义");
        return false;
    }

    const bool bFree = UDevelopmentTuningSubsystem::IsFreeCrafting(M);
    const int64 NeedWheat = WheatPerBag * Batch;
    const int64 HaveWheat = M->CountMaterial(WheatItemId());
    if (!bFree && HaveWheat < NeedWheat)
    {
        Reason = FString::Printf(TEXT("缺少 %lld 份小麦（背包+主仓库共 %lld）"), NeedWheat - HaveWheat, HaveWheat);
        return false;
    }

    FColdSteelProfile Proposed = M->Snapshot();
    if (!bFree && !MillDeductMaterial(Proposed, WheatItemId(), NeedWheat))
    {
        Reason = TEXT("小麦不足，未能开始磨粉");
        return false;
    }

    double NowHours = -1.0;
    FString WorldKey;
    SampleWorldClock(NowHours, WorldKey);

    FColdSteelFlourMillJob NewJob;
    NewJob.bActive = true;
    NewJob.BatchCount = static_cast<int32>(Batch);
    NewJob.TotalGameHours = HoursPerBag * static_cast<double>(Batch);
    NewJob.ElapsedGameHours = 0.0;
    NewJob.LastClockGameHours = NowHours;
    NewJob.ClockWorldKey = WorldKey;
    NewJob.bComplete = false;
    Proposed.FlourMillJob = NewJob;

    if (!M->CommitState(MoveTemp(Proposed)))
    {
        Reason = TEXT("保存失败，小麦未扣除");
        return false;
    }

    Reason = FString::Printf(TEXT("已投入小麦 ×%lld · 预计 %s后出粉（游戏时间）"),
        NeedWheat, *FormatTotalGameHours(NewJob.TotalGameHours));
    return true;
}

bool UFlourMillingSystem::CollectFlour(FString& Reason, AActor* MillKeeper)
{
    Reason.Reset();

    if (ColdSteelStationNet::IsClient(this))
    {
        const bool bSent = ColdSteelStationNet::Request(this, TEXT("mill.collect"), NAME_None, 0, MillKeeper);
        Reason = bSent ? TEXT("正在从磨坊领取面粉…") : TEXT("当前操作尚未同步，请稍后重试");
        return bSent;
    }

    UColdSteelStatusModel* M = ActiveModel();
    if (!M)
    {
        Reason = TEXT("角色数据未就绪");
        return false;
    }
    M->SyncRuntime();

    const FColdSteelFlourMillJob Evaluated = EvaluateJob(M->FlourMillJob());
    if (!Evaluated.bActive)
    {
        Reason = TEXT("磨坊当前没有可领取的面粉");
        return false;
    }
    if (!Evaluated.bComplete)
    {
        Reason = FString::Printf(TEXT("面粉尚未磨好 · 剩余 %s（游戏时间）"),
            *FormatGameHours(FMath::Max(0.0, Evaluated.TotalGameHours - Evaluated.ElapsedGameHours)));
        return false;
    }

    const int64 OutputBags = static_cast<int64>(FMath::Max(1, Evaluated.BatchCount)) * FlourPerBag;
    FColdSteelProfile Proposed = M->Snapshot();
    if (!MillGrantFlourStacks(M, Proposed, OutputBags))
    {
        // Keep completed flour safely stored in the mill!
        M->SyncFlourMillJob(Evaluated, true);
        Reason = TEXT("背包空间不足（每袋占 2×2 格），面粉已安全暂存磨坊");
        return false;
    }

    Proposed.FlourMillJob = FColdSteelFlourMillJob{};
    if (!M->CommitState(MoveTemp(Proposed)))
    {
        Reason = TEXT("保存失败，请稍后重新领取");
        return false;
    }

    Reason = FString::Printf(TEXT("已取出面粉 ×%lld（已放入背包）"), OutputBags);
    return true;
}

FString UFlourMillingSystem::FormatGameHours(double Hours)
{
    if (!FMath::IsFinite(Hours) || Hours <= 0.0) return TEXT("0 分钟");
    const int32 TotalMinutes = FMath::Max(1, FMath::CeilToInt(Hours * 60.0));
    const int32 H = TotalMinutes / 60;
    const int32 Min = TotalMinutes % 60;
    if (H > 0 && Min > 0) return FString::Printf(TEXT("%d 小时 %02d 分钟"), H, Min);
    if (H > 0) return FString::Printf(TEXT("%d 小时"), H);
    return FString::Printf(TEXT("%d 分钟"), Min);
}

FString UFlourMillingSystem::FormatTotalGameHours(double Hours)
{
    const int32 Rounded = FMath::Max(1, FMath::RoundToInt(Hours));
    return FString::Printf(TEXT("%d 小时"), Rounded);
}
