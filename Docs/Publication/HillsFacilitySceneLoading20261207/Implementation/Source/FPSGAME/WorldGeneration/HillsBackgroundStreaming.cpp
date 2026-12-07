#include "HillsBackgroundStreaming.h"
#include "ForestVillageMap.h"
#include "../UI/ProactiveStreamingSubsystem.h"
#include "Engine/AssetManager.h"
#include "Engine/LevelStreaming.h"
#include "Engine/World.h"
#include "HAL/PlatformMemory.h"

namespace
{
constexpr uint64 PressureBytes=1536ull*1024*1024;
constexpr const TCHAR* LaneNames[]={TEXT("settlement"),TEXT("harvest"),TEXT("scenery"),TEXT("roster"),TEXT("village_level"),TEXT("quarry_level"),TEXT("iron_mine_level"),TEXT("lumber_mill_level"),TEXT("witch_hut_level")};
static_assert(UE_ARRAY_COUNT(LaneNames)==static_cast<int32>(EHillsLoadLane::WitchHutLevel)+1);

// Strict dispatch priority: 100m village core (VillageLevel + Settlement) always wins
// before outpost sublevels, harvest meshes, optional scenery, and distant raid rosters.
constexpr EHillsLoadLane PriorityOrder[]={
    EHillsLoadLane::VillageLevel,
    EHillsLoadLane::Settlement,
    EHillsLoadLane::QuarryLevel,
    EHillsLoadLane::IronMineLevel,
    EHillsLoadLane::LumberMillLevel,
    EHillsLoadLane::WitchHutLevel,
    EHillsLoadLane::Harvest,
    EHillsLoadLane::Scenery,
    EHillsLoadLane::Roster
};
static_assert(UE_ARRAY_COUNT(PriorityOrder)==UE_ARRAY_COUNT(LaneNames));

bool Pending(const TSharedPtr<FStreamableHandle>& H)
{
    return H && H->IsActive() && !H->HasLoadCompleted() && !H->WasCanceled();
}
}

bool UHillsBackgroundStreaming::ShouldCreateSubsystem(UObject* Outer) const
{
    return Super::ShouldCreateSubsystem(Outer) && ForestVillageMap::Is(Cast<UWorld>(Outer));
}

bool UHillsBackgroundStreaming::DoesSupportWorldType(EWorldType::Type Type) const
{
    return Type==EWorldType::Game || Type==EWorldType::PIE;
}

bool UHillsBackgroundStreaming::IsTickable() const
{
    if(!Super::IsTickable())return false;
    if(!Batches.IsEmpty() || !EntryRequests.IsEmpty())return true;
    for(const auto& Request:Native)if(Request.Start || Request.IsActive())return true;
    return false;
}

TStatId UHillsBackgroundStreaming::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UHillsBackgroundStreaming,STATGROUP_Tickables);
}

void UHillsBackgroundStreaming::SampleMemory()
{
    const double Now=FPlatformTime::Seconds();
    if(Now<NextMemorySample)return;
    AvailableBytes=FPlatformMemory::GetStats().AvailablePhysical;
    NextMemorySample=Now+1.;
}

int32 UHillsBackgroundStreaming::BatchSize(EHillsLoadLane Lane,bool bInteractive)
{
    SampleMemory();
    const float DeltaSec=GetWorld()?GetWorld()->GetDeltaSeconds():0.f;
    const auto* Proactive=UProactiveStreamingSubsystem::Get(GetWorld());
    const bool bPlayerIdle=Proactive && Proactive->IsPlayerInputIdle();
    const bool Constrained=AvailableBytes<PressureBytes || (bInteractive && !bPlayerIdle && DeltaSec>.035f) || DeltaSec>.045f;
    // One class can bring a large skeletal/animation subtree. Count it separately
    // from small prop paths when deciding how much new work to submit at once.
    // During no-input player idle with healthy memory/frame time, gently absorb idle headroom;
    // during active input, stay low-batch but never stop.
    if(Lane==EHillsLoadLane::Roster)
    {
        if(Constrained)return 2;
        if(bPlayerIdle)return 8;
        return bInteractive?3:6;
    }
    if(Lane==EHillsLoadLane::Scenery)
    {
        if(Constrained)return 6;
        if(bPlayerIdle)return 20;
        return bInteractive?10:16;
    }
    if(Lane==EHillsLoadLane::Settlement && !bInteractive)
    {
        return Constrained?14:32;
    }
    if(Constrained)return 8;
    if(bPlayerIdle)return 24;
    return bInteractive?12:24;
}

TSharedPtr<FStreamableHandle> UHillsBackgroundStreaming::Enqueue(EHillsLoadLane Lane,TArray<FSoftObjectPath> Paths,
    bool bInteractive,TAsyncLoadPriority Priority,FStreamableDelegate OnComplete)
{
    if(Paths.IsEmpty() || GetWorld()->bIsTearingDown)return nullptr;
    FStreamableAsyncLoadParams Params;
    Params.Priority=Priority;
    Params.bStartStalled=true;
    Params.bUseJustInTimeAsyncLoader=true;
    Params.TargetsToStream=MoveTemp(Paths);
    const int32 Count=Params.TargetsToStream.Num();
    const FSoftObjectPath First=Params.TargetsToStream[0];
    if(OnComplete.IsBound())
        Params.OnComplete=FStreamableDelegateWithHandle::CreateLambda(
            [Done=MoveTemp(OnComplete)](TSharedPtr<FStreamableHandle>){Done.ExecuteIfBound();});
    auto Handle=UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Params),
        FString::Printf(TEXT("Hills.Background.%s"),LaneNames[uint8(Lane)]));
    if(Handle)Batches.Add({Lane,Handle,Count,bInteractive,First});
    return Handle;
}

void UHillsBackgroundStreaming::ObserveEntryRequest(const TSharedPtr<FStreamableHandle>& Handle)
{
    if(Pending(Handle) && !Handle->IsStalled())EntryRequests.AddUnique(TWeakPtr<FStreamableHandle>(Handle));
}

bool UHillsBackgroundStreaming::FNativeRequest::IsActive() const
{
    const ULevelStreaming* L=Level.Get();
    if(!L)return false;
    const auto State=L->GetLevelStreamingState();
    if(State==ELevelStreamingState::Loading || State==ELevelStreamingState::MakingVisible ||
        State==ELevelStreamingState::MakingInvisible)return true;
    return State!=ELevelStreamingState::Removed && State!=ELevelStreamingState::FailedToLoad && L->ShouldBeLoaded() &&
        (!L->GetLoadedLevel() || (L->ShouldBeVisible() && !L->IsLevelVisible()));
}

bool UHillsBackgroundStreaming::FNativeRequest::Dispatch()
{
    auto Callback=MoveTemp(Start);
    Start=nullptr;
    Owner.Reset();
    bActiveRequired=bRequired;bRequired=false;
    if(ULevelStreaming* Started=Callback())Level=Started;
    return IsActive();
}

void UHillsBackgroundStreaming::QueueNativeLevel(EHillsLoadLane Lane,UObject* Owner,bool bInteractive,bool bRequired,TFunction<ULevelStreaming*()> Start)
{
    if(!IsValid(Owner) || Owner->GetWorld()!=GetWorld() || GetWorld()->bIsTearingDown)return;
    const int32 Index=static_cast<int32>(Lane)-FirstNativeLane;
    check(Index>=0 && Index<UE_ARRAY_COUNT(Native));
    auto& Request=Native[Index];
    Request.bInteractive=bInteractive;
    Request.bRequired=bRequired;
    if(Request.Owner==Owner && Request.Start)return;
    Request.Owner=Owner;Request.Start=MoveTemp(Start);
}

void UHillsBackgroundStreaming::CancelQueuedNativeLevel(EHillsLoadLane Lane,const UObject* Owner)
{
    const int32 Index=static_cast<int32>(Lane)-FirstNativeLane;
    check(Index>=0 && Index<UE_ARRAY_COUNT(Native));
    auto& Request=Native[Index];
    if(Request.Owner.Get()!=Owner)return;
    Request.Start=nullptr;Request.Owner.Reset();Request.bRequired=false;
}

void UHillsBackgroundStreaming::QueueVillageLevel(UObject* Owner,bool bInteractive,TFunction<ULevelStreaming*()> Start)
{
    QueueNativeLevel(EHillsLoadLane::VillageLevel,Owner,bInteractive,false,MoveTemp(Start));
}

void UHillsBackgroundStreaming::CancelQueuedVillageLevel(const UObject* Owner)
{
    CancelQueuedNativeLevel(EHillsLoadLane::VillageLevel,Owner);
}

void UHillsBackgroundStreaming::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if(GetWorld()->bIsTearingDown)return;
    Batches.RemoveAll([](const FBatch& B){return !Pending(B.Handle.Pin());});
    EntryRequests.RemoveAllSwap([](const auto& H){return !Pending(H.Pin());});
    bool NativePending=false,InteractiveNative=false,RequiredActive=false;
    int32 Running=0;
    for(auto& Request:Native)
    {
        if(!Request.Owner.IsValid())Request.Start=nullptr;
        const bool Active=Request.IsActive();
        if(Active)++Running;
        if(Active && Request.bActiveRequired)RequiredActive=true;
        if(Request.Start || Active){NativePending=true;InteractiveNative|=Request.bInteractive;}
    }
    if(Batches.IsEmpty() && !NativePending)return;
    SampleMemory();
    const bool Interactive=InteractiveNative ||
        Batches.ContainsByPredicate([](const FBatch& B){return B.bInteractive;});
    const auto* Proactive=UProactiveStreamingSubsystem::Get(GetWorld());
    const bool bPlayerIdle=Proactive && Proactive->IsPlayerInputIdle();
    const bool bConstrained=AvailableBytes<PressureBytes || (Interactive && !bPlayerIdle && DeltaSeconds>.035f) || DeltaSeconds>.045f;
    // Behind the loading overlay (!Interactive), saturate I/O cleanly so the 100m village core lands fast.
    Limit=!Interactive ? (bConstrained?2:4) : (bConstrained?1:(bPlayerIdle?3:2));
    bool bSettlementCritical=Native[0].Start || Native[0].IsActive();
    for(const FBatch& B:Batches)
    {
        if(B.Lane==EHillsLoadLane::Settlement)bSettlementCritical=true;
        if(auto H=B.Handle.Pin();H && !H->IsStalled())++Running;
    }
    // A spawn/return gate cannot wait on the background queue it is holding closed.
    // Allow one required native operation to borrow a slot, then count its actual
    // load and visibility work against all subsequent starts.
    for(auto& Request:Native)
        if(Request.Start && Request.bRequired && (!RequiredActive || Running<Limit))
        {
            const bool WasActive=Request.IsActive();
            const bool Active=Request.Dispatch();
            Running+=int32(Active)-int32(WasActive);
            RequiredActive|=Active;
        }
    // These exempt handles are exact, already-submitted entry/encounter packages.
    // They can complete without any stalled background request or world-state gate.
    while(EntryRequests.IsEmpty() && Running<Limit)
    {
        TSharedPtr<FStreamableHandle> Next;
        bool bStartedNative=false;
        for(const EHillsLoadLane PriorityLane:PriorityOrder)
        {
            // Never let optional scenery or raid rosters steal an I/O slot while 100m village core is still loading.
            if(bSettlementCritical && (PriorityLane==EHillsLoadLane::Scenery || PriorityLane==EHillsLoadLane::Roster))
                continue;
            const uint8 Lane=static_cast<uint8>(PriorityLane);
            if(Lane>=FirstNativeLane && Native[Lane-FirstNativeLane].Start)
            {
                auto& Request=Native[Lane-FirstNativeLane];
                const bool WasActive=Request.IsActive();
                Running+=int32(Request.Dispatch())-int32(WasActive);
                bStartedNative=true;
                break;
            }
            for(FBatch& B:Batches)
                if(B.Lane==PriorityLane)
                    if(auto H=B.Handle.Pin();H && H->IsStalled() && Pending(H))
                    {
                        B.StartedAt=FPlatformTime::Seconds();
                        Next=H;break;
                    }
            if(Next)break;
        }
        if(bStartedNative)continue;
        if(!Next)break;
        Next->StartStalledHandle();
        ++Running;
    }
    const double Now=FPlatformTime::Seconds();
    if(Now>=NextDiagnostic)
    {
        NextDiagnostic=Now+5.;
        UE_LOG(LogTemp,Display,TEXT("HILLS_STREAM budget %s"),*Describe());
    }
}

FString UHillsBackgroundStreaming::Describe() const
{
    int32 Waiting[UE_ARRAY_COUNT(LaneNames)]={},Active[UE_ARRAY_COUNT(LaneNames)]={};
    int32 QueuedPaths=0,ActivePaths=0,LoadedPaths=0,Critical=0,ActiveBatches=0;
    double Oldest=0.;
    FSoftObjectPath First;
    for(int32 I=0;I<UE_ARRAY_COUNT(Native);++I)
    {
        const auto& Request=Native[I];
        if(Request.Start){++Waiting[FirstNativeLane+I];Critical+=Request.bRequired?1:0;}
        if(Request.IsActive()){++Active[FirstNativeLane+I];++ActiveBatches;}
    }
    for(const auto& Weak:EntryRequests)Critical+=Pending(Weak.Pin())?1:0;
    for(const FBatch& B:Batches)
    {
        const auto H=B.Handle.Pin();
        if(!Pending(H))continue;
        if(H->IsStalled()){++Waiting[uint8(B.Lane)];QueuedPaths+=B.PathCount;}
        else
        {
            ++Active[uint8(B.Lane)];++ActiveBatches;ActivePaths+=B.PathCount;
            int32 Loaded=0,Requested=0;
            H->GetLoadedCount(Loaded,Requested);LoadedPaths+=Loaded;
            if(Oldest==0. || (B.StartedAt>0. && B.StartedAt<Oldest)){Oldest=B.StartedAt;First=B.FirstPath;}
        }
    }
    FString Detail=FString::Printf(TEXT("world=%s entry=%d active_batches=%d limit=%d active_paths=%d queued_paths=%d free_mb=%llu"),
        *GetNameSafe(GetWorld()),Critical,ActiveBatches,Limit,ActivePaths,QueuedPaths,AvailableBytes/(1024ull*1024));
    for(int32 I=0;I<UE_ARRAY_COUNT(LaneNames);++I)
        Detail+=FString::Printf(TEXT(" %s_active=%d %s_waiting=%d"),LaneNames[I],Active[I],LaneNames[I],Waiting[I]);
    return Detail+FString::Printf(TEXT(" loaded_in_active=%d oldest_active_s=%.2f oldest_batch_first_path=%s"),
        LoadedPaths,Oldest>0.?FPlatformTime::Seconds()-Oldest:0.,*First.ToString());
}

void UHillsBackgroundStreaming::Deinitialize()
{
    for(const FBatch& B:Batches)
        if(auto H=B.Handle.Pin();Pending(H))H->CancelHandle();
    Batches.Reset();EntryRequests.Reset();
    for(auto& Request:Native){Request.Start=nullptr;Request.Owner.Reset();Request.Level.Reset();}
    Super::Deinitialize();
}
