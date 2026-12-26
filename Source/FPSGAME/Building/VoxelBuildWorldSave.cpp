#include "VoxelBuildWorld.h"
#include "SmeltingSystem.h"
#include "Engine/GameInstance.h"
#include "VoxelBuildRuntime.h"
#include "VoxelBuildPersistence.h"
#include "VoxelBuildDebug.h"
#include "VoxelCollapseFragment.h"
#include "Async/Async.h"

namespace
{
    /**
     * 审计 P13 第 3 条（计划第 5 节决策 2，用户选 (b)：存档合并到 ≥2 s）。
     *
     * 原行为：第一次置脏把截止时间设为 +0.75 s，后续置脏不重置它，所以持续编辑时
     * 每 0.75 s 就做一次**完整快照**（game thread 拷约 450 KB + 一次 GC 跟踪 UObject 分配
     * + 一次 damage map rehash）。
     *
     * 现行为：截止时间取 `max(Now + 0.75, 上次存档开始 + SaveIntervalSeconds)`。
     * 因为「上次存档开始」在一次存档完成前是固定值，这个值不会随每次编辑往前跑；
     * 置脏又由 `if(!bSaveDirty)` 守着不重算，所以连续建造时存档稳定落在约 2 s 一次，
     * 而不是被无限推后（把崩溃丢失窗口从 0.75 s 放宽到约 2 s，换取快照次数降到约三分之一）。
     */
    constexpr double SaveIntervalSeconds=2.0;

}

void AVoxelBuildWorld::MarkSaveDirty()
{
    if(!HasAuthority())return;
    ++NetworkRevision;
    ++Runtime->SaveMutationSerial;
    // 注意顺序：先判 bSaveDirty 再置位。本函数在持续编辑时会被**反复调用**，
    // 若每次都重算截止时间，就会一直把 SaveAt 推到 Now 之后 —— TickPersistence 的
    // `Now >= SaveAt` 永远不成立，存档彻底停摆（我第一版就是这样，靠一次调度模拟才发现）。
    // 原实现用 `if(!bSaveDirty)` 起到同样的作用，这里保留该保护，只把截止时间的计算换成
    // "不许早于 上次存档开始 + 最小间隔"。
    if(!Runtime->bSaveDirty)
    {
        const double Now=GetWorld()->GetTimeSeconds();
        // 降频：不早于「上次存档开始 + 最小间隔」，从而把相邻两次完整快照拉开到 2 s。
        Runtime->SaveAt=FMath::Max(Now+.75,Runtime->LastSaveStartedSeconds+SaveIntervalSeconds);
    }
    Runtime->bSaveDirty=true;
}

bool AVoxelBuildWorld::Save()
{
    if(!bReady||!HasAuthority())return false;
    MarkSaveDirty();Runtime->SaveAt=0;Message=TEXT("建筑保存已排队");return true;
}
bool AVoxelBuildWorld::FlushPersistenceNow()
{
    if(bNetworkTransaction)return true;
    if(!bReady||!HasAuthority())return false;
    TickPersistence(true);
    if(!Runtime->bSaveFailed)Runtime->bSaveDirty=false;
    return !Runtime->bSaveFailed;
}
bool AVoxelBuildWorld::FlushCampfirePersistence()
{
    if(!bReady||!HasAuthority()||GetNetMode()==NM_Client)return false;
    TickPersistence(true);
    if(!Runtime->bSaveFailed)Runtime->bSaveDirty=false;
    return !Runtime->bSaveFailed;
}
bool AVoxelBuildWorld::QueueUrgentAsyncSave()
{
    if(bNetworkTransaction)return true;
    if(!bReady||!HasAuthority())return false;
    Runtime->bSaveDirty=true;
    Runtime->SaveAt=0.;
    TickPersistence(false);
    return true;
}
uint64 AVoxelBuildWorld::CurrentSaveMutationSerial() const
{
    return Runtime?Runtime->SaveMutationSerial:0;
}
uint64 AVoxelBuildWorld::PersistedSaveMutationSerial() const
{
    return Runtime?Runtime->PersistedSaveSerial:0;
}
bool AVoxelBuildWorld::IsPrefabPersistedOnDisk(const FGuid& InstanceId) const
{
    if(!InstanceId.IsValid()||!Runtime)return false;
    if(Runtime->PersistedPrefabIds.Contains(InstanceId))return true;
    for(const auto& Pair:SceneStations)
    {
        if(const auto* Station=Pair.Value.Get();Station&&Station->PrefabId()==TEXT("campfire")&&Station->IsSceneStationAvailable())
        {
            if(CampfireIdentity(Pair.Key)==InstanceId)return true;
        }
    }
    return false;
}

UVoxelBuildSave* AVoxelBuildWorld::MakeSnapshot() const
{
    auto* Data=NewObject<UVoxelBuildSave>();Data->WorldKey=WorldKey;Data->Cells.Reserve(Cells.Num());
    for(const auto& E:Cells){auto& C=Data->Cells.AddDefaulted_GetRef();C.Position=E.Key;C.Material=E.Value;}
    Data->CellShapes=CellShapes;
    if(VoxelBuildDebug::Enabled()&&!CellShapes.IsEmpty())
        UE_LOG(LogTemp,Warning,TEXT("VOXEL_SNAPSHOT cells=%d shapes=%d"),Data->Cells.Num(),CellShapes.Num());
    for(const auto& E:FreeVolumes)if(!E.Value.Cells.IsEmpty())Data->FreeVolumes.Add(E.Value);
    Data->Prefabs=Prefabs;
    Data->bWorkshopTowerGranted=bWorkshopTowerGranted;
    Data->Smelting=SmeltingJobs;
    Data->Fuel=Fuels;
    Data->Damage=CellDamage;Data->LegacyProtected=LegacyProtected;
    for(const auto& B:SupportGraph->Broken)if(!VolumeMaterialAt(B.A.Volume,B.A.Cell).IsNone()&&!VolumeMaterialAt(B.B.Volume,B.B.Cell).IsNone())
        Data->BrokenBonds.Add(B);
    TSet<FGuid> Replaced;
    for(const auto& E:Runtime->PendingFragments)
    {
        const auto& P=*E.Value;
        if(P.Replaces.IsValid())Replaced.Add(P.Replaces);
        // Sources remain in the static save until their mesh handoff commits.
        if(P.Sources.IsEmpty())Data->Fragments.Add(P.State);
    }
    for(const auto& E:Fragments)if(IsValid(E.Value)&&!Replaced.Contains(E.Key))Data->Fragments.Add(E.Value->Snapshot());
    return Data;
}

void AVoxelBuildWorld::TickPersistence(bool bFlush)
{
    if(!HasAuthority())return;
    auto NotifyConfirmed=[this](uint64 Serial,const TSet<FGuid>& SavedIds)
    {
        Runtime->PersistedSaveSerial=FMath::Max(Runtime->PersistedSaveSerial,Serial);
        Runtime->PersistedPrefabIds.Append(SavedIds);
        if(UGameInstance* GI=GetGameInstance())
            if(auto* Smelting=GI->GetSubsystem<UColdSteelSmeltingSystem>())
                Smelting->OnWorldPersistenceConfirmed(this,Runtime->PersistedSaveSerial);
    };
    if(Runtime->SaveJob.IsValid())
    {
        if(bFlush)Runtime->SaveJob.Wait();
        if(!Runtime->SaveJob.IsReady())return;
        Runtime->bSaveFailed=!Runtime->SaveJob.Get();Runtime->SaveJob=TFuture<bool>();
        if(Runtime->bSaveFailed)
        {
            Runtime->InFlightPrefabIds.Reset();
            Runtime->bSaveDirty=true;Runtime->SaveAt=GetWorld()->GetTimeSeconds()+5;
        }
        else
        {
            NotifyConfirmed(Runtime->InFlightSaveSerial,Runtime->InFlightPrefabIds);
            Runtime->InFlightPrefabIds.Reset();
            if(!Runtime->bSaveDirty)ForgetSavedDefenseRemovals();
        }
    }
    if(bFlush)
    {
        const uint64 CapturedSerial=Runtime->SaveMutationSerial;
        TSet<FGuid> CapturedIds;CapturedIds.Reserve(Prefabs.Num());
        for(const FVoxelBuildPrefabInstance& Piece:Prefabs)
            if(Piece.InstanceId.IsValid())CapturedIds.Add(Piece.InstanceId);
        Runtime->bSaveFailed=!VoxelPersistence::Write(SaveSlot,VoxelPersistence::Take(MakeSnapshot()));
        if(Runtime->bSaveFailed)
        {
            UE_LOG(LogTemp,Error,TEXT("Voxel structure save failed at world shutdown: %s"),*SaveSlot);
        }
        else
        {
            NotifyConfirmed(CapturedSerial,CapturedIds);
            ForgetSavedDefenseRemovals();
        }
        return;
    }
    if(!Runtime->bSaveDirty||GetWorld()->GetTimeSeconds()<Runtime->SaveAt)return;
    // 记录本次存档的开始时刻，供 MarkSaveDirty 做"相邻两次存档至少间隔 N 秒"的降频判定。
    Runtime->LastSaveStartedSeconds=GetWorld()->GetTimeSeconds();
    Runtime->InFlightSaveSerial=Runtime->SaveMutationSerial;
    Runtime->InFlightPrefabIds.Reset();
    Runtime->InFlightPrefabIds.Reserve(Prefabs.Num());
    for(const FVoxelBuildPrefabInstance& Piece:Prefabs)
        if(Piece.InstanceId.IsValid())Runtime->InFlightPrefabIds.Add(Piece.InstanceId);
    auto Payload=VoxelPersistence::Take(MakeSnapshot());Runtime->bSaveDirty=false;
    Runtime->SaveJob=Async(EAsyncExecution::ThreadPool,[Slot=SaveSlot,Payload=MoveTemp(Payload)]() mutable
    {return VoxelPersistence::Write(MoveTemp(Slot),MoveTemp(Payload));});
}
