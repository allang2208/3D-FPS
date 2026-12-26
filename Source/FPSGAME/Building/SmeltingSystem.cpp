#include "SmeltingSystem.h"
#include "ForgingSystem.h"
#include "../Tasks/BlacksmithApprenticeship.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelStationNetwork.h"
#include "VoxelBuildWorld.h"
#include "VoxelBuildPrefabActor.h"
#include "VoxelBuildTypes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Engine/GameInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"

namespace
{
    /** UTC ticks → 秒。冶炼按真实世界时间推进（关闭游戏也计入），燃料决定能烧多少。 */
    constexpr double TicksToSeconds=1.0/static_cast<double>(ETimespan::TicksPerSecond);

    int64 NowTicks(){return FDateTime::UtcNow().GetTicks();}
    enum { SmeltBegin=1, SmeltCollect=2, SmeltFuel=3, SmeltUpgrade=4, SmeltTeardown=5,
           CastingEnqueue=6,CastingCollect=7 };

    FColdSteelSmeltIntent MakeIntent(AVoxelBuildWorld* World,FIntVector Cell,int32 Kind)
    {
        FColdSteelSmeltIntent Intent;
        Intent.WorldKey=World->BuildingWorldKey();
        Intent.X=Cell.X;Intent.Y=Cell.Y;Intent.Z=Cell.Z;Intent.Kind=Kind;
        return Intent;
    }
    FIntVector IntentCell(const FColdSteelSmeltIntent& Intent){return FIntVector(Intent.X,Intent.Y,Intent.Z);}
    bool SameIntent(const FColdSteelSmeltIntent& A,const FColdSteelSmeltIntent& B)
    {
        return A.WorldKey==B.WorldKey&&A.X==B.X&&A.Y==B.Y&&A.Z==B.Z&&A.Kind==B.Kind&&A.Item==B.Item&&A.Count==B.Count
            &&A.Recipe==B.Recipe&&A.Batch==B.Batch&&A.Axis==B.Axis&&A.Level==B.Level;
    }
    bool Deduct(FColdSteelProfile& P,const FString& Def,int64 Count)
    {
        int64 Available=0;
        for(const FColdSteelItem& Item:P.Items)
            if(Item.Definition==Def&&(Item.Place==0||Item.Place==ColdSteelInventory::ColdSteelCompartment::Place||(Item.Place==4&&Item.Container.IsEmpty())))Available+=Item.Count;
        if(Available<Count)return false;
        int64 Left=Count;
        for(int32 Place:{0,5,4})
            for(int32 Index=P.Items.Num()-1;Index>=0&&Left>0;--Index)
            {
                FColdSteelItem& Item=P.Items[Index];
                if(Item.Definition!=Def||Item.Place!=Place||(Place==4&&!Item.Container.IsEmpty()))continue;
                const int64 Used=FMath::Min(Left,Item.Count);
                Item.Count-=Used;Left-=Used;
                if(Item.Count<=0)P.Items.RemoveAt(Index);
            }
        return Left==0;
    }
    bool Grant(UColdSteelStatusModel* Model,FColdSteelProfile& P,const FString& Def,int64 Count)
    {
        const FColdSteelItem Item=Model->CreateItem(Def,Count);
        return !Item.Data.IsEmpty()&&ColdSteelInventory::Insert(P.Items,Item);
    }
    void DropIntent(UColdSteelStatusModel* Model,const FColdSteelSmeltIntent& Intent)
    {
        if(!Model)return;
        Model->SyncRuntime();auto P=Model->Snapshot();
        const int32 N=P.SmeltIntents.IndexOfByPredicate([&](const FColdSteelSmeltIntent& E){return SameIntent(E,Intent);});
        if(N!=INDEX_NONE){P.SmeltIntents.RemoveAt(N);Model->CommitState(MoveTemp(P));}
    }
    bool RefundIntent(UColdSteelStatusModel* Model,const FColdSteelSmeltIntent& Intent)
    {
        if(!Model||Intent.Item.IsEmpty()||Intent.Count<=0){DropIntent(Model,Intent);return true;}
        Model->SyncRuntime();auto P=Model->Snapshot();
        if(!Grant(Model,P,Intent.Item,Intent.Count))return false;
        const int32 N=P.SmeltIntents.IndexOfByPredicate([&](const FColdSteelSmeltIntent& E){return SameIntent(E,Intent);});
        if(N!=INDEX_NONE)P.SmeltIntents.RemoveAt(N);
        return Model->CommitState(MoveTemp(P));
    }
}

void UColdSteelSmeltingSystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    // 与 items.json 同一口径：只在进程启动时读一次，改表要重启（无热重载）。
    FString Json;
    const FString Path=FPaths::ProjectContentDir()/TEXT("ColdSteelData/smelting-recipes.json");
    if(!FFileHelper::LoadFileToString(Json,*Path))
    {UE_LOG(LogTemp,Warning,TEXT("Smelting: recipe catalog missing at %s"),*Path);return;}
    TSharedPtr<FJsonObject> Root;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Root)||!Root.IsValid())
    {UE_LOG(LogTemp,Error,TEXT("Smelting: recipe catalog is not valid JSON: %s"),*Path);return;}
    const TArray<TSharedPtr<FJsonValue>>* Rows=nullptr;
    if(!Root->TryGetArrayField(TEXT("recipes"),Rows))
    {UE_LOG(LogTemp,Error,TEXT("Smelting: recipe catalog has no \"recipes\" array: %s"),*Path);return;}
    for(const TSharedPtr<FJsonValue>& Row:*Rows)
    {
        const TSharedPtr<FJsonObject>* O=nullptr;
        if(!Row->TryGetObject(O)||!O||!O->IsValid())continue;
        const FJsonObject& E=**O;
        FColdSteelSmeltingRecipe R;
        FString Id;E.TryGetStringField(TEXT("id"),Id);R.Id=FName(*Id);
        const TSharedPtr<FJsonObject>* In=nullptr,*Out=nullptr;
        if(E.TryGetObjectField(TEXT("input"),In)&&In&&In->IsValid())
        {
            (*In)->TryGetStringField(TEXT("item"),R.Input);
            double N=1.0;(*In)->TryGetNumberField(TEXT("count"),N);R.InputCount=FMath::Max<int64>(1,FMath::RoundToInt64(N));
        }
        if(E.TryGetObjectField(TEXT("output"),Out)&&Out&&Out->IsValid())
        {
            (*Out)->TryGetStringField(TEXT("item"),R.Output);
            double N=1.0;(*Out)->TryGetNumberField(TEXT("count"),N);R.OutputCount=FMath::Max<int64>(1,FMath::RoundToInt64(N));
        }
        E.TryGetNumberField(TEXT("seconds"),R.Seconds);
        // 坏行逐条跳过并点名（与存档"跳过坏记录不整废"同一口径）；重复 id 只留第一条。
        if(R.Id.IsNone()||R.Input.IsEmpty()||R.Output.IsEmpty()||R.Seconds<=0.0
            ||Recipes.ContainsByPredicate([&R](const FColdSteelSmeltingRecipe& X){return X.Id==R.Id;}))
        {UE_LOG(LogTemp,Warning,TEXT("Smelting: skipped malformed/duplicate recipe row: %s"),*Id);continue;}
        Recipes.Add(MoveTemp(R));
    }
    // 顶层 "fuel" 对象：缺省即 wood/60s/600s（10 分钟）；字段坏一条回退默认并点名（面板与结算不判空）。
    const TSharedPtr<FJsonObject>* FuelObj=nullptr;
    if(Root->TryGetObjectField(TEXT("fuel"),FuelObj)&&FuelObj&&FuelObj->IsValid())
    {
        FString Item;(*FuelObj)->TryGetStringField(TEXT("item"),Item);
        double Seconds=Fuel.SecondsPerUnit,Capacity=Fuel.Capacity;
        (*FuelObj)->TryGetNumberField(TEXT("secondsPerUnit"),Seconds);
        (*FuelObj)->TryGetNumberField(TEXT("capacity"),Capacity);
        if(Item.IsEmpty()||Seconds<=0.0||Capacity<=0.0)
        {UE_LOG(LogTemp,Warning,TEXT("Smelting: malformed \"fuel\" block in %s, defaults kept"),*Path);}   // UE_LOG 带 if 结构，else 分支两侧必须加花括号
        else
        {
            Fuel.Item=MoveTemp(Item);
            Fuel.SecondsPerUnit=Seconds;
            // 上限至少装得下一件燃料，否则"添加燃料"永远按不下。
            Fuel.Capacity=FMath::Max(Capacity,Seconds);
        }
    }
    LoadCampfireRecipes();
    UE_LOG(LogTemp,Display,TEXT("Smelting: loaded %d recipe(s) from smelting-recipes.json, fuel=%s %.1fs/unit cap %.1fs"),
        Recipes.Num(),*Fuel.Item,Fuel.SecondsPerUnit,Fuel.Capacity);
}

const FColdSteelSmeltingRecipe* UColdSteelSmeltingSystem::Find(FName Id) const
{
    return Recipes.FindByPredicate([Id](const FColdSteelSmeltingRecipe& R){return R.Id==Id;});
}

UColdSteelStatusModel* UColdSteelSmeltingSystem::Model() const
{
    return ColdSteelAuthority::Model(this);
}

double UColdSteelSmeltingSystem::SpeedMultiplier(int32 Level)
{   return 1.0+.25*(FMath::Clamp(Level,1,VoxelFurnaceMaxLevel)-1);   }

int64 UColdSteelSmeltingSystem::UpgradeCostFor(int32 Level)
{
    // 从 Lv.N 升上去恒为 10×N；满级判定由调用方按轴封顶（VoxelFurnaceAxisMax：燃料仓 6 档）。
    // 以前这里写死 VoxelFurnaceMaxLevel(5) 归零，燃料仓 Lv5→6 那一次会被算成 0 锭（2026-09-24 回头审查发现）。
    return 10*FMath::Max<int64>(1,Level);
}

double UColdSteelSmeltingSystem::FurnaceCapacity(const AVoxelBuildWorld* World,FIntVector Cell) const
{
    if(World&&World->IsCampfireAt(Cell))return Fuel.Capacity;
    const int32 L=IsValid(World)?World->FurnaceUpgradeLevel(Cell,VoxelFurnaceAxisFuelCapacity):1;
    return Fuel.Capacity*L;   // 2026-09-24 数值调参：初始 10 分钟，每级 +10 分钟，Lv6＝60 分钟
}

double UColdSteelSmeltingSystem::JobTotalSeconds(const AVoxelBuildWorld* World,const FVoxelSmeltingJob& Job,
    const FColdSteelSmeltingRecipe& R) const
{
    // 批量与等级都只进分母/分子这一个口径：结算、进度条、剩余时间不会再各算各的。
    const double Mul=IsValid(World)&&!World->IsCampfireAt(Job.Cell)?SpeedMultiplier(World->FurnaceLevel(Job.Cell)):1.0;
    return FMath::Max(.001,R.Seconds*FMath::Max<int64>(1,Job.BatchCount)/Mul);
}

bool UColdSteelSmeltingSystem::SettleFurnace(AVoxelBuildWorld* World,FIntVector Cell)
{
    if(!World||!World->HasAuthority())return false;
    if(!IsValid(World))return false;
    if(World->IsCampfireAt(Cell))return SettleCampfire(World,Cell);
    FVoxelSmeltingJob* Job=World->FindSmeltingMutable(Cell);
    if(Job&&Job->bCasting)return SettleCasting(World,Cell);
    const FColdSteelSmeltingRecipe* R=Job?Find(Job->Recipe):nullptr;
    bool bRuntimeDirty=false;
    bool bPersistDirty=false;
    double FuelSeconds=World->FuelAt(Cell);   // 局部名避开成员 Fuel（FColdSteelSmeltingFuel）
    const double PrevFuel=FuelSeconds;
    const int64 Now=NowTicks();
    bool bJobBurning=false;
    if(Job&&R)
    {
        const double Total=JobTotalSeconds(World,*Job,*R);
        const bool bWasDone=Job->ProgressSeconds>=Total-KINDA_SMALL_NUMBER;
        if(Job->BurnStartTicks>0)
        {
            if(Job->BurnStartTicks>Now){Job->BurnStartTicks=0;bRuntimeDirty=true;bPersistDirty=true;}   // UTC 回拨保护：冻结本段
            else
            {
                const double Elapsed=static_cast<double>(Now-Job->BurnStartTicks)*TicksToSeconds;
                const double Need=FMath::Max(0.0,Total-Job->ProgressSeconds);
                const double Burn=FMath::Min(FMath::Min(Elapsed,Need),FuelSeconds);
                if(Burn>0){Job->ProgressSeconds+=Burn;FuelSeconds-=Burn;bRuntimeDirty=true;}
                // 段被燃料或配方封顶 → 段终（停燃）。整段烧完则必须把段起点推到 Now：
                // LiveProgress 是在 ProgressSeconds 之上再加 (Now-BurnStart)，落账后不推进
                // 会把同一段挂钟计两次——20 秒配方 10 秒就"完成"（2026-09-24 用户实测）。
                if(Burn<Elapsed){Job->BurnStartTicks=0;bRuntimeDirty=true;bPersistDirty=true;}
                else if(Burn>0){Job->BurnStartTicks=Now;bRuntimeDirty=true;}
            }
        }
        // 有料未燃且配方未完（刚添燃料、刚起炉或读档续燃）：开新燃烧段。
        if(Job->BurnStartTicks==0&&FuelSeconds>0&&Job->ProgressSeconds<Total)
        {Job->BurnStartTicks=Now;bRuntimeDirty=true;bPersistDirty=true;}
        if(!bWasDone&&Job->ProgressSeconds>=Total-KINDA_SMALL_NUMBER)bPersistDirty=true;
        bJobBurning=Job->BurnStartTicks>0;   // 本拍起任务段在烧料（进度与存料 1:1，上面已扣）
    }
    // —— 空闲火种（2026-09-24 用户截图定稿："存料 10 秒"挂机不动＝不对；炉内有料就随挂钟
    // 持续燃烧，没矿也烧，烧完即熄）。任务在烧时料已被任务段扣掉，这里只把火种戳钉到
    // Now 防止任务结束后把任务时段重复扣一遍；无任务/完成/配方下架时才独立扣料。——
    if(FuelSeconds>0)
    {
        const int64 Fire=World->FurnaceFireTicks(Cell);
        if(bJobBurning){ if(Fire!=Now)World->SetFurnaceFireTicks(Cell,Now,Fire==0); }
        else if(Fire<=0||Fire>Now){World->SetFurnaceFireTicks(Cell,Now,true);bPersistDirty=true;}   // 起燃/回拨重钉：本拍起算
        else
        {
            const double Burn=FMath::Min(static_cast<double>(Now-Fire)*TicksToSeconds,FuelSeconds);
            if(Burn>0){FuelSeconds-=Burn;bRuntimeDirty=true;}
            const int64 NextFire=FuelSeconds>0?Now:0;
            if(NextFire==0)bPersistDirty=true;
            World->SetFurnaceFireTicks(Cell,NextFire,NextFire==0);           // 烧尽即熄
        }
    }
    else if(World->FurnaceFireTicks(Cell)!=0){World->SetFurnaceFireTicks(Cell,0,true);bPersistDirty=true;}
    if(PrevFuel>0.0&&FuelSeconds<=0.0)bPersistDirty=true;
    World->SetFuel(Cell,FuelSeconds,bPersistDirty);   // 连续燃烧不标脏存档；点火/熄火/状态跃迁才标脏
    if(bPersistDirty)World->MarkSmeltingDirty();
    return bRuntimeDirty;
}

double UColdSteelSmeltingSystem::LiveProgress(const AVoxelBuildWorld* World,FIntVector Cell,
    const FColdSteelSmeltingRecipe*& OutRecipe) const
{
    OutRecipe=nullptr;
    if(!IsValid(World))return -1.0;
    const FVoxelSmeltingJob* Job=World->FindSmelting(Cell);
    if(!Job)return -1.0;
    const FColdSteelSmeltingRecipe* R=Find(Job->Recipe);
    if(!R)return -1.0;
    OutRecipe=R;
    const double Total=JobTotalSeconds(World,*Job,*R);
    double P=FMath::Clamp(Job->ProgressSeconds,0.0,Total);
    if(Job->BurnStartTicks>0&&(!Job->bCasting||!CastingBlocked(World,*Job)))
    {
        const int64 Now=NowTicks();
        if(Now>Job->BurnStartTicks)
        {
            const double Elapsed=static_cast<double>(Now-Job->BurnStartTicks)*TicksToSeconds;
            const double Need=FMath::Max(0.0,Total-P);
            P+=FMath::Min(FMath::Min(Elapsed,Need),FMath::Max(0.0,World->LiveFuelAt(Cell)));
        }
    }
    return P;
}

float UColdSteelSmeltingSystem::Progress(const AVoxelBuildWorld* World,FIntVector Cell) const
{
    const FColdSteelSmeltingRecipe* R=nullptr;
    const double P=LiveProgress(World,Cell,R);
    if(P<0.0||!R||R->Seconds<=0.0)return 0.f;
    const FVoxelSmeltingJob* Job=World->FindSmelting(Cell);
    return FMath::Clamp(static_cast<float>(P/JobTotalSeconds(World,*Job,*R)),0.f,1.f);
}

bool UColdSteelSmeltingSystem::IsDone(const AVoxelBuildWorld* World,FIntVector Cell) const
{
    if(World)if(const auto* Job=World->FindSmelting(Cell);Job&&Job->bCasting)
        return Job->Recipe.IsNone()&&Job->Queue.IsEmpty();
    const FColdSteelSmeltingRecipe* R=nullptr;
    const double P=LiveProgress(World,Cell,R);
    if(P<0.0||!R)return false;
    const FVoxelSmeltingJob* Job=World->FindSmelting(Cell);
    return P>=JobTotalSeconds(World,*Job,*R)-KINDA_SMALL_NUMBER;
}

bool UColdSteelSmeltingSystem::IsBurning(const AVoxelBuildWorld* World,FIntVector Cell) const
{
    if(!IsValid(World))return false;
    const FVoxelSmeltingJob* Job=World->FindSmelting(Cell);
    return Job&&Job->BurnStartTicks>0&&World->LiveFuelAt(Cell)>0&&!IsDone(World,Cell);
}

double UColdSteelSmeltingSystem::RemainingSeconds(const AVoxelBuildWorld* World,FIntVector Cell) const
{
    const FColdSteelSmeltingRecipe* R=nullptr;
    const double P=LiveProgress(World,Cell,R);
    if(P<0.0||!R)return 0.0;
    const FVoxelSmeltingJob* Job=World->FindSmelting(Cell);
    return FMath::Max(0.0,JobTotalSeconds(World,*Job,*R)-P);
}

bool UColdSteelSmeltingSystem::BeginSmelting(AVoxelBuildWorld* World,FIntVector Cell,FName Recipe,FString& Reason,int64 Batch)
{
    if(ColdSteelStationNet::IsClient(this)){Reason=TEXT("等待服务器处理");return ColdSteelStationNet::Request(this,TEXT("smelt.start"),Recipe,Batch,World,Cell);}
    if(!IsValid(World)){Reason=TEXT("建筑世界未就绪");return false;}
    if(!CanUseCampfireTransaction(World,Cell,Reason))return false;
    const FColdSteelSmeltingRecipe* R=Find(Recipe);
    if(!R){Reason=TEXT("该配方不存在");return false;}
    if(!World->IsFuelStationAt(Cell)||R->bCampfire!=World->IsCampfireAt(Cell))
    {Reason=TEXT("该配方不适用于这座工作台");return false;}
    SettleFurnace(World,Cell);
    FIntVector Station;
    const auto* Existing=World->FindSmelting(Cell);
    const bool bCasting=!World->IsCampfireAt(Cell)&&((Existing&&Existing->bCasting)||World->FindAvailableCastingStation(Cell,Station));
    if(Existing&&Existing->bCasting)
    {
        Station=Existing->StationCell;
        const auto* Table=World->PrefabActorAt(Station);
        if((!Table||Table->IsFalling()||Table->PrefabId()!=VoxelCastingStationId)
            &&!World->FindAvailableCastingStation(Cell,Station))
        {Reason=TEXT("铸造台已移除，请在高炉旁重新放置；已有成品仍可领取");return false;}
    }
    if(Existing&&!bCasting){Reason=World->IsCampfireAt(Cell)?TEXT("篝火中已有菜品，请完成并领取后再放入")
        :TEXT("这座高炉正在冶炼；在旁边放置铸造台可开启连续队列");return false;}
    if(bCasting&&Existing&&Existing->Queue.Num()>=CastingQueueCapacity)
    {Reason=TEXT("待冶炼队列已满（最多 8 项）");return false;}
    if(World->FuelAt(Cell)<=0.0){Reason=TEXT("炉内没有燃料，先添加燃料");return false;}
    Batch=FMath::Clamp(Batch,1LL,FMath::Min<int64>(99,BatchCapFor(R->bCampfire?1:World->FurnaceUpgradeLevel(Cell,VoxelFurnaceAxisBatch))));
    auto* Model=ColdSteelAuthority::Model(this);
    if(!Model){Reason=TEXT("角色数据未就绪");return false;}
    // 全有或全无：不足时 ConsumeItem 不扣任何东西并给出"缺少 N（背包+仓库共 M）"文案。
    const int64 Ore=R->InputCount*Batch;
    if(Model->CreateItem(R->Input).Data.IsEmpty()||Model->CreateItem(R->Output).Data.IsEmpty())
    {Reason=TEXT("物品目录缺少该配方的原料或成品");return false;}
    Model->SyncRuntime();auto P=Model->Snapshot();
    if(!Deduct(P,R->Input,Ore)){Reason=FString::Printf(TEXT("缺少 %lld 块（背包+仓库）"),Ore);return false;}
    if(bCasting)
    {
        const bool bHadJob=Existing!=nullptr;
        const FVoxelSmeltingJob Before=Existing?*Existing:FVoxelSmeltingJob();
        auto Intent=MakeIntent(World,Cell,CastingEnqueue);
        Intent.Item=R->Input;Intent.Count=Ore;Intent.Recipe=Recipe.ToString();Intent.Batch=Batch;
        Intent.Level=Before.ActionSerial+1;
        P.SmeltIntents.Add(Intent);
        if(!Model->CommitState(MoveTemp(P))){Reason=TEXT("保存失败，材料未扣除");return false;}
        FString StartReason;
        if(!bHadJob&&!World->BeginSmelting(Cell,Recipe,StartReason,Batch))
        {RefundIntent(Model,Intent);Reason=StartReason;return false;}
        auto* Casting=World->FindSmeltingMutable(Cell);
        Casting->bCasting=true;Casting->StationCell=Station;Casting->ActionSerial=Intent.Level;
        if(bHadJob)
        {
            if(Casting->Recipe.IsNone()&&Casting->Queue.IsEmpty())
            {Casting->Recipe=Recipe;Casting->BatchCount=Batch;Casting->ProducedBatches=0;Casting->ProgressSeconds=0;}
            else {auto& Order=Casting->Queue.AddDefaulted_GetRef();Order.Recipe=Recipe;Order.Batch=Batch;}
        }
        World->MarkSmeltingDirty();
        const uint64 RequiredSerial=World->CurrentSaveMutationSerial();
        if(!World->QueueUrgentAsyncSave())
        {
            if(bHadJob)*World->FindSmeltingMutable(Cell)=Before;else World->ClearSmelting(Cell);
            World->MarkSmeltingDirty();RefundIntent(Model,Intent);
            Reason=TEXT("队列保存失败，本次投料已退回");return false;
        }
        TrackUnsettledIntent(World,Model,RequiredSerial,Intent);SettleCasting(World,Cell);
        return true;
    }
    FColdSteelSmeltIntent Intent=MakeIntent(World,Cell,SmeltBegin);
    Intent.Item=R->Input;Intent.Count=Ore;Intent.Recipe=Recipe.ToString();Intent.Batch=Batch;
    P.SmeltIntents.Add(Intent);
    if(!Model->CommitState(MoveTemp(P))){Reason=TEXT("保存失败，材料未扣除");return false;}
    FString StartReason;
    if(!World->BeginSmelting(Cell,Recipe,StartReason,Batch))
    {
        if(!RefundIntent(Model,Intent))UE_LOG(LogTemp,Error,TEXT("Smelting begin rollback kept an intent @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
        Reason=StartReason;return false;
    }
    const uint64 RequiredSerial=World->CurrentSaveMutationSerial();
    if(!World->QueueUrgentAsyncSave())
    {
        World->ClearSmelting(Cell);
        if(!RefundIntent(Model,Intent))UE_LOG(LogTemp,Error,TEXT("Smelting begin flush failed and refund kept an intent @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
        Reason=TEXT("炉子存档失败，矿料已退回");return false;
    }
    TrackUnsettledIntent(World,Model,RequiredSerial,Intent);
    SettleFurnace(World,Cell);
    return true;
}

void UColdSteelSmeltingSystem::TrackUnsettledIntent(AVoxelBuildWorld* World,UColdSteelStatusModel* StatusModel,uint64 RequiredSerial,const FColdSteelSmeltIntent& Intent)
{
    if(!IsValid(World)||!StatusModel)return;
    if(World->bNetworkTransaction||World->PersistedSaveMutationSerial()>=RequiredSerial)
    {
        StatusModel->DropSettledSmeltIntents({Intent});
        return;
    }
    UnsettledIntents.Add({World,StatusModel,RequiredSerial,Intent});
}

void UColdSteelSmeltingSystem::OnWorldPersistenceConfirmed(AVoxelBuildWorld* World,uint64 PersistedSerial)
{
    if(!World||UnsettledIntents.IsEmpty())return;
    TMap<UColdSteelStatusModel*,TArray<FColdSteelSmeltIntent>> ConfirmedByModel;
    for(int32 i=UnsettledIntents.Num()-1;i>=0;--i)
    {
        const FUnsettledSmeltIntent& Entry=UnsettledIntents[i];
        if(!Entry.World.IsValid()||!Entry.Model.IsValid())
        {
            UnsettledIntents.RemoveAtSwap(i);
            continue;
        }
        if(Entry.World.Get()==World&&Entry.RequiredSaveSerial<=PersistedSerial)
        {
            ConfirmedByModel.FindOrAdd(Entry.Model.Get()).Add(Entry.Intent);
            UnsettledIntents.RemoveAtSwap(i);
        }
    }
    for(auto& Pair:ConfirmedByModel)
        if(Pair.Key)Pair.Key->DropSettledSmeltIntents(Pair.Value);
}

int64 UColdSteelSmeltingSystem::MaxAddableFuelUnits(const AVoxelBuildWorld* World,FIntVector Cell) const
{
    if(!IsValid(World)||!World->IsFuelStationAt(Cell)||Fuel.SecondsPerUnit<=0.0)return 0;
    if(World->IsCampfireAt(Cell)&&World->GetNetMode()!=NM_Standalone)return 0;
    const double Stored=World->LiveFuelAt(Cell);
    const double Cap=FurnaceCapacity(World,Cell);
    const int64 FitUnits=FMath::FloorToInt64((Cap-Stored+1e-6)/Fuel.SecondsPerUnit);
    if(FitUnits<=0)return 0;
    auto* StatusModel=this->Model();
    if(!StatusModel)return 0;
    return FMath::Clamp<int64>(FMath::Min<int64>(FitUnits,StatusModel->CountMaterial(Fuel.Item)),0,99);
}

bool UColdSteelSmeltingSystem::AddFuel(AVoxelBuildWorld* World,FIntVector Cell,FString& Reason,int64 Units)
{
    Units=FMath::Clamp<int64>(Units,1,99);
    if(ColdSteelStationNet::IsClient(this)){Reason=TEXT("等待服务器处理");return ColdSteelStationNet::Request(this,TEXT("smelt.fuel"),NAME_None,Units,World,Cell);}
    if(!IsValid(World)){Reason=TEXT("建筑世界未就绪");return false;}
    if(!CanUseCampfireTransaction(World,Cell,Reason))return false;
    if(!World->IsFuelStationAt(Cell)){Reason=TEXT("目标不是已放置的燃料工作台");return false;}
    SettleFurnace(World,Cell);   // 先把挂钟落账，容量判定才准
    const double Stored=World->FuelAt(Cell);
    const double Cap=FurnaceCapacity(World,Cell);
    const int64 FitUnits=Fuel.SecondsPerUnit>0.0?FMath::FloorToInt64((Cap-Stored+1e-6)/Fuel.SecondsPerUnit):0;
    if(FitUnits<1)
    {Reason=FString::Printf(TEXT("燃料仓剩余不足（上限 %d 分钟）"),FMath::RoundToInt32(Cap/60.0));return false;}
    auto* Model=ColdSteelAuthority::Model(this);
    if(!Model){Reason=TEXT("角色数据未就绪");return false;}
    if(Model->CreateItem(Fuel.Item).Data.IsEmpty()){Reason=TEXT("物品目录缺少该材料");return false;}
    const int64 Owned=Model->CountMaterial(Fuel.Item);
    const int64 ActualUnits=FMath::Min<int64>(Units,FMath::Min<int64>(FitUnits,Owned));
    if(ActualUnits<1){Reason=TEXT("缺少 1 块（背包+仓库）");return false;}
    Model->SyncRuntime();auto P=Model->Snapshot();
    if(!Deduct(P,Fuel.Item,ActualUnits)){Reason=FString::Printf(TEXT("缺少 %lld 块（背包+仓库）"),ActualUnits);return false;}
    const double AddedSeconds=Fuel.SecondsPerUnit*static_cast<double>(ActualUnits);
    FColdSteelSmeltIntent Intent=MakeIntent(World,Cell,SmeltFuel);
    Intent.Item=Fuel.Item;Intent.Count=ActualUnits;Intent.FuelBefore=Stored;Intent.FuelAfter=Stored+AddedSeconds;
    P.SmeltIntents.Add(Intent);
    if(!Model->CommitState(MoveTemp(P))){Reason=TEXT("保存失败，材料未扣除");return false;}
    World->SetFuel(Cell,Stored+AddedSeconds,true);
    if(World->IsCampfireAt(Cell))World->SetFurnaceFireTicks(Cell,NowTicks(),true);
    const uint64 RequiredSerial=World->CurrentSaveMutationSerial();
    if(!World->QueueUrgentAsyncSave())
    {
        World->SetFuel(Cell,Stored,true);
        if(!RefundIntent(Model,Intent))UE_LOG(LogTemp,Error,TEXT("Smelting fuel flush failed and refund kept an intent @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
        Reason=TEXT("炉子存档失败，燃料已退回");return false;
    }
    TrackUnsettledIntent(World,Model,RequiredSerial,Intent);
    SettleFurnace(World,Cell);
    return true;
}

bool UColdSteelSmeltingSystem::CanAddFuel(const AVoxelBuildWorld* World,FIntVector Cell) const
{
    return MaxAddableFuelUnits(World,Cell)>=1;
}

bool UColdSteelSmeltingSystem::CollectSmelting(AVoxelBuildWorld* World,FIntVector Cell,FString& Reason)
{
    if(ColdSteelStationNet::IsClient(this)){Reason=TEXT("等待服务器处理");return ColdSteelStationNet::Request(this,TEXT("smelt.collect"),NAME_None,1,World,Cell);}
    if(!IsValid(World)){Reason=TEXT("建筑世界未就绪");return false;}
    if(!CanUseCampfireTransaction(World,Cell,Reason))return false;
    SettleFurnace(World,Cell);   // 取出前结算：挂钟能兑现的最后几秒不落空
    const FVoxelSmeltingJob* Job=World->FindSmelting(Cell);
    if(!Job){Reason=TEXT("炉内没有矿料");return false;}
    if(Job->bCasting)
    {
        auto* Status=Model();
        if(!Status){Reason=TEXT("角色数据未就绪");return false;}
        Status->SyncRuntime();auto P=Status->Snapshot();
        TArray<FColdSteelSmeltIntent> Intents;
        const auto* Forge = GetGameInstance()->GetSubsystem<UColdSteelForgingSystem>();
        int64 Total=0;int32 Serial=Job->ActionSerial;
        for(const auto& Product:Job->Products)
        {
            int64 Taken=0;
            for(int64 I=0;I<Product.Count&&I<CastingCapacity;++I)
            {
                auto Trial=P;
                if(!Grant(Status,Trial,Product.Item,1))break;
                P=MoveTemp(Trial);++Taken;
            }
            if(Taken>0)
            {
                auto Intent=MakeIntent(World,Cell,CastingCollect);
                Intent.Item=Product.Item;Intent.Count=Taken;Intent.Level=++Serial;
                if (Forge && Forge->FindMetal(FName(*Product.Item))) BlacksmithApprenticeship::CollectIngots(P, Taken);
                Intents.Add(Intent);P.SmeltIntents.Add(Intent);Total+=Taken;
            }
        }
        if(Total<=0){Reason=CastingStored(*Job)>0?TEXT("背包放不下，成品保留在架上"):TEXT("成品架暂无可领取金属锭");return false;}
        if(!Status->CommitState(MoveTemp(P))){Reason=TEXT("保存失败，成品保留在架上");return false;}
        auto* Mutable=World->FindSmeltingMutable(Cell);
        for(const auto& Intent:Intents)
            if(auto* Product=Mutable->Products.FindByPredicate([&](const auto& E){return E.Item==Intent.Item;}))Product->Count-=Intent.Count;
        Mutable->Products.RemoveAll([](const auto& E){return E.Count<=0;});
        Mutable->ActionSerial=Serial;World->MarkSmeltingDirty();
        const uint64 RequiredSerial=World->CurrentSaveMutationSerial();
        if(World->QueueUrgentAsyncSave())for(const auto& Intent:Intents)TrackUnsettledIntent(World,Status,RequiredSerial,Intent);
        SettleCasting(World,Cell);
        Reason=FString::Printf(TEXT("已领取 %lld 块金属锭；剩余成品保留在架上"),Total);
        return true;
    }
    const FColdSteelSmeltingRecipe* R=Find(Job->Recipe);
    if(!R){Reason=TEXT("配方已下架，炉内矿料无法结算");return false;}
    if(!IsDone(World,Cell)){Reason=TEXT("冶炼尚未完成");return false;}
    auto* Model=ColdSteelAuthority::Model(this);
    if(!Model){Reason=TEXT("角色数据未就绪");return false;}
    const int64 OutCount=R->OutputCount*FMath::Max<int64>(1,Job->BatchCount);
    Model->SyncRuntime();auto P=Model->Snapshot();
    if(!Grant(Model,P,R->Output,OutCount)){Reason=TEXT("背包放不下，先整理背包");return false;}
    const auto* Forge = GetGameInstance()->GetSubsystem<UColdSteelForgingSystem>();
    if (!R->bCampfire && Forge && Forge->FindMetal(FName(*R->Output))) BlacksmithApprenticeship::CollectIngots(P, OutCount);
    FColdSteelSmeltIntent Intent=MakeIntent(World,Cell,SmeltCollect);
    Intent.Item=R->Output;Intent.Count=OutCount;Intent.Recipe=Job->Recipe.ToString();Intent.Batch=Job->BatchCount;
    P.SmeltIntents.Add(Intent);
    if(!Model->CommitState(MoveTemp(P))){Reason=TEXT("保存失败，产物仍留在炉内");return false;}
    World->ClearSmelting(Cell);
    const uint64 RequiredSerial=World->CurrentSaveMutationSerial();
    if(World->QueueUrgentAsyncSave())TrackUnsettledIntent(World,Model,RequiredSerial,Intent);
    else UE_LOG(LogTemp,Warning,TEXT("Smelting collect wrote the ingots; furnace file will reconcile @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
    return true;
}

bool UColdSteelSmeltingSystem::RefundForTeardown(AVoxelBuildWorld* World,FIntVector Cell,FString& Reason)
{
    if(!IsValid(World)){Reason=TEXT("建筑世界未就绪");return false;}
    if(World->IsCampfireAt(Cell))return ExecuteCampfire(World,Cell,Model(),nullptr,3,NAME_None,1,Reason);
    SettleFurnace(World,Cell);
    const FVoxelSmeltingJob* Job=World->FindSmelting(Cell);
    const double Stored=World->FuelAt(Cell);
    if(!Job&&Stored<=0.0)return true;   // 炉内本就没有矿料和存料，拆除照常。
    if(!CanUseCampfireTransaction(World,Cell,Reason))return false;
    auto* Model=ColdSteelAuthority::Model(this);
    if(!Model){Reason=TEXT("角色数据未就绪");return false;}
    const FColdSteelSmeltingRecipe* R=Job?Find(Job->Recipe):nullptr;
    // 存料按整件折回木材（不足一件的零头随炉损失——封顶整数件，口径与投入一致）。
    const int64 WoodUnits=FMath::FloorToInt(Stored/Fuel.SecondsPerUnit);
    const int64 Batch=Job?FMath::Max<int64>(1,Job->BatchCount):1;
    TArray<TPair<FString,int64>> Gives;
    if(Job&&Job->bCasting)
    {
        for(const auto& Product:Job->Products)if(Product.Count>0)Gives.Add({Product.Item,Product.Count});
        if(R&&Job->BatchCount>Job->ProducedBatches)
            Gives.Add({R->Input,R->InputCount*(Job->BatchCount-Job->ProducedBatches)});
        for(const auto& Order:Job->Queue)
            if(const auto* Queued=Find(Order.Recipe))Gives.Add({Queued->Input,Queued->InputCount*Order.Batch});
    }
    else if(Job&&R)
    {
        const bool bDone=IsDone(World,Cell);
        Gives.Add({bDone?R->Output:R->Input,(bDone?R->OutputCount:R->InputCount)*Batch});
    }
    else if(Job&&!R)UE_LOG(LogTemp,Warning,TEXT("Smelting teardown: recipe %s removed, ore lost @格(%d,%d,%d)"),
        *Job->Recipe.ToString(),Cell.X,Cell.Y,Cell.Z);   // 配方下架：矿料无法折算，只退燃料（不留卡死的炉子）
    if(WoodUnits>0)Gives.Add({Fuel.Item,WoodUnits});
    Model->SyncRuntime();auto P=Model->Snapshot();
    for(const auto& Give:Gives)if(!Grant(Model,P,Give.Key,Give.Value)){Reason=TEXT("炉内有物料，背包放不下退料");return false;}
    FColdSteelSmeltIntent Intent=MakeIntent(World,Cell,SmeltTeardown);
    P.SmeltIntents.Add(Intent);
    if(!Model->CommitState(MoveTemp(P))){Reason=TEXT("保存失败，炉子未拆除");return false;}
    World->ClearSmelting(Cell);
    World->SetFuel(Cell,0,true);
    const uint64 RequiredSerial=World->CurrentSaveMutationSerial();
    if(World->QueueUrgentAsyncSave())TrackUnsettledIntent(World,Model,RequiredSerial,Intent);
    else UE_LOG(LogTemp,Warning,TEXT("Smelting teardown refunded items; furnace file will reconcile @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
    return true;
}

bool UColdSteelSmeltingSystem::UpgradeFurnace(AVoxelBuildWorld* World,FIntVector Cell,FString& Reason,int32 Axis)
{
    if(ColdSteelStationNet::IsClient(this)){Reason=TEXT("等待服务器处理");return ColdSteelStationNet::Request(this,TEXT("smelt.upgrade"),NAME_None,Axis,World,Cell);}
    if(!IsValid(World)){Reason=TEXT("建筑世界未就绪");return false;}
    if(!World->IsFurnaceAt(Cell)){Reason=TEXT("目标不是已放置的冶炼高炉");return false;}
    const int32 Level=World->FurnaceUpgradeLevel(Cell,Axis);
    if(Level>=VoxelFurnaceAxisMax(Axis)){Reason=TEXT("这座高炉已满级");return false;}
    const int64 Cost=UpgradeCostFor(Level);
    auto* Model=ColdSteelAuthority::Model(this);
    if(!Model){Reason=TEXT("角色数据未就绪");return false;}
    if(Model->CreateItem(TEXT("ironIngot")).Data.IsEmpty()){Reason=TEXT("物品目录缺少该材料");return false;}
    Model->SyncRuntime();auto P=Model->Snapshot();
    if(!Deduct(P,TEXT("ironIngot"),Cost)){Reason=FString::Printf(TEXT("缺少 %lld 块（背包+仓库）"),Cost);return false;}
    FColdSteelSmeltIntent Intent=MakeIntent(World,Cell,SmeltUpgrade);
    Intent.Item=TEXT("ironIngot");Intent.Count=Cost;Intent.Axis=Axis;Intent.Level=Level+1;
    P.SmeltIntents.Add(Intent);
    if(!Model->CommitState(MoveTemp(P))){Reason=TEXT("保存失败，材料未扣除");return false;}
    World->SetFurnaceUpgradeLevel(Cell,Axis,Level+1);
    const uint64 RequiredSerial=World->CurrentSaveMutationSerial();
    if(!World->QueueUrgentAsyncSave())
    {
        World->SetFurnaceUpgradeLevel(Cell,Axis,Level);
        if(!RefundIntent(Model,Intent))UE_LOG(LogTemp,Error,TEXT("Smelting upgrade flush failed and refund kept an intent @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
        Reason=TEXT("炉子存档失败，铁锭已退回");return false;
    }
    TrackUnsettledIntent(World,Model,RequiredSerial,Intent);
    SettleFurnace(World,Cell);
    return true;
}

bool UColdSteelSmeltingSystem::CanUpgrade(const AVoxelBuildWorld* World,FIntVector Cell,int32 Axis) const
{
    if(!IsValid(World)||!World->IsFurnaceAt(Cell))return false;
    const int32 Level=World->FurnaceUpgradeLevel(Cell,Axis);
    if(Level>=VoxelFurnaceAxisMax(Axis))return false;
    auto* Model=this->Model();
    return Model&&Model->CountMaterial(TEXT("ironIngot"))>=UpgradeCostFor(Level);
}

void UColdSteelSmeltingSystem::ReconcileIntents(AVoxelBuildWorld* World)
{
    auto* Model=this->Model();
    if(!IsValid(World)||!Model)return;
    Model->SyncRuntime();
    const FString Key=World->BuildingWorldKey();
    TArray<FColdSteelSmeltIntent> Pending;
    for(const FColdSteelSmeltIntent& Intent:Model->Snapshot().SmeltIntents)
        if(Intent.WorldKey==Key)Pending.Add(Intent);
    TSet<FIntVector> FuelMissedCells;
    for(const FColdSteelSmeltIntent& Intent:Pending)
    {
        const FIntVector Cell=IntentCell(Intent);
        if(Intent.Kind==CastingEnqueue)
        {
            const auto* Job=World->FindSmelting(Cell);
            if(Job&&Job->bCasting&&Job->ActionSerial>=Intent.Level)DropIntent(Model,Intent);
            else RefundIntent(Model,Intent);
        }
        else if(Intent.Kind==CastingCollect)
        {
            auto* Job=World->FindSmeltingMutable(Cell);
            if(Job&&Job->bCasting&&Job->ActionSerial<Intent.Level)
            {
                if(auto* Product=Job->Products.FindByPredicate([&](const auto& E){return E.Item==Intent.Item;}))
                    Product->Count=FMath::Max<int64>(0,Product->Count-Intent.Count);
                Job->Products.RemoveAll([](const auto& E){return E.Count<=0;});
                Job->ActionSerial=Intent.Level;World->MarkSmeltingDirty();
                if(!World->FlushPersistenceNow())continue;
            }
            DropIntent(Model,Intent);
        }
        else if(Intent.Kind==SmeltBegin)
        {
            if(World->FindSmelting(Cell))DropIntent(Model,Intent);
            else if(!RefundIntent(Model,Intent))UE_LOG(LogTemp,Error,TEXT("Smelting reconcile could not refund ore @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
        }
        else if(Intent.Kind==SmeltCollect)
        {
            if(World->FindSmelting(Cell))
            {
                World->ClearSmelting(Cell);
                if(!World->FlushPersistenceNow())continue;
            }
            DropIntent(Model,Intent);
        }
        else if(Intent.Kind==SmeltFuel)
        {
            const double Now=World->FuelAt(Cell);
            const bool bApplied=(Now+1e-3>=Intent.FuelAfter);
            const bool bMissed=!bApplied&&(FuelMissedCells.Contains(Cell)||FMath::IsNearlyEqual(Now,Intent.FuelBefore,0.05));
            if(bMissed)
            {
                FuelMissedCells.Add(Cell);
                if(!RefundIntent(Model,Intent))UE_LOG(LogTemp,Error,TEXT("Smelting reconcile could not refund fuel @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
            }
            else DropIntent(Model,Intent);
        }
        else if(Intent.Kind==SmeltUpgrade)
        {
            if(World->FurnaceUpgradeLevel(Cell,Intent.Axis)>=Intent.Level)DropIntent(Model,Intent);
            else if(!RefundIntent(Model,Intent))UE_LOG(LogTemp,Error,TEXT("Smelting reconcile could not refund upgrade @格(%d,%d,%d)"),Cell.X,Cell.Y,Cell.Z);
        }
        else if(Intent.Kind==SmeltTeardown)
        {
            const bool bLeft=World->FindSmelting(Cell)||World->FuelAt(Cell)>0;
            if(bLeft)
            {
                World->ClearSmelting(Cell);
                World->SetFuel(Cell,0);
                if(!World->FlushPersistenceNow())continue;
            }
            DropIntent(Model,Intent);
        }
    }
}
