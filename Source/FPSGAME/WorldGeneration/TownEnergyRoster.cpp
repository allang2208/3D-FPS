#include "TownEnergyRoster.h"
#include "TownEnergy.h"
#include "ChapelShrine.h"
#include "VillageDefenseState.h"
#include "VillageDefenseSection.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/World.h"
#include "TimerManager.h"

FGuid TownEnergy::CircuitId(const AVillageDefenseSection* Device)
{
    if(Device->GetPlacedId().IsValid())return Device->GetPlacedId();
    return FGuid(0x47524944,0,uint32(Group(Device)),uint32(Device->GetSectionId()));
}

int32 FTownGrid::Fixed() const
{
    int32 Total=0;
    for(int32 I=0;I<TownEnergy::Gate;++I)if(Shops&(1<<I))Total+=TownEnergy::Units[I];
    return Total;
}

int32 FTownGrid::Available() const
{
    return bOffline || Tier<1?0:FMath::Max(0,TownEnergy::Capacity(Tier)-Fixed());
}

TArray<uint8> FTownGrid::Automatic(int32 PreviewTier) const
{
    using namespace TownEnergy;
    TArray<uint8> Result;
    Result.Init(Waiting,Rows.Num());
    if(bOffline)return Result;
    int32 Left=Capacity(PreviewTier>0?PreviewTier:Tier)-Fixed();
    // Rows are ordered by group then persistent identity, never by spawn order.
    for(int32 I=0;I<Rows.Num();)
    {
        const uint8 Kind=Rows[I].Group;
        int32 End=I+1;
        while(End<Rows.Num() && Rows[End].Group==Kind)++End;
        const int32 Cost=(End-I)*Units[Kind];
        if(Cost<=Left)
        {
            for(int32 J=I;J<End;++J)Result[J]=Supplied;
            Left-=Cost;
        }
        else if(Kind==Search)
        {
            // Retain lit fixtures first, then fill each remaining whole circuit.
            for(int32 Pass=0;Pass<2;++Pass)
                for(int32 J=I;J<End && Left>=Units[Search];++J)
                    if((Rows[J].Feed==Supplied)==(Pass==0))
                    {
                        Result[J]=Supplied;
                        Left-=Units[Search];
                    }
        }
        I=End;
    }
    return Result;
}

const FTownCircuit* AChapelShrine::FindCircuit(const FGuid& Id) const
{
    const int32* Index=CircuitIndex.Find(Id);
    return Index && Grid.Rows.IsValidIndex(*Index) && Grid.Rows[*Index].Id==Id?&Grid.Rows[*Index]:nullptr;
}

void AChapelShrine::OnRep_Grid()
{
    CircuitIndex.Reset();
    for(int32 I=0;I<Grid.Rows.Num();++I)CircuitIndex.Add(Grid.Rows[I].Id,I);
    if(!HasActorBegunPlay() && !IsActorBeginningPlay())return;
    // A swap between identical fixtures need not change group totals. Avoid
    // rebuilding unrelated device presentation when a different circuit changes.
    TSet<FGuid> Active;
    for(const auto& Row:Grid.Rows)if(Row.Feed==TownEnergy::Supplied)Active.Add(Row.Id);
    for(const auto& Ref:Consumers)if(auto* D=Ref.Get())
    {
        const FGuid Id=TownEnergy::CircuitId(D);
        if(!bAppliedGrid || LastActiveCircuits.Contains(Id)!=Active.Contains(Id))D->RefreshGridPower();
    }
    LastActiveCircuits=MoveTemp(Active);
    bAppliedGrid=true;
}

void UVillageDefenseState::PlanGrid(const FGuid& WorldId,FTownGrid& Grid)
{
    using namespace TownEnergy;
    auto* Save=Load(WorldId);
    Grid.bManual=Save->bManualGrid;
    if(Save->LastGridSerial.Num()<Count)Save->LastGridSerial.SetNumZeroed(Count);
    int32 Left=Grid.Available();
    bool bAdded=false;
    const TArray<uint8> AutoFeed=Grid.bManual?TArray<uint8>():Grid.Automatic();
    for(int32 I=0;I<Grid.Rows.Num();++I)
    {
        auto& Row=Grid.Rows[I];
        if(const int32* Serial=Save->GridSerials.Find(Row.Id))Row.Serial=*Serial;
        else
        {
            Row.Serial=++Save->LastGridSerial[Row.Group];
            Save->GridSerials.Add(Row.Id,Row.Serial);
            bAdded=true;
        }
        if(!Grid.bManual){Row.Feed=AutoFeed[I];continue;}
        const uint8 Choice=Save->GridChoices.FindRef(Row.Id);
        Row.Feed=Choice==Disabled?Disabled:Waiting;
        if(Choice==Supplied && Left>=Units[Row.Group])
        {
            Row.Feed=Supplied;
            Left-=Units[Row.Group];
        }
    }
    if(bAdded)
    {
        Dirty.Add(WorldId);
        if(!GetWorld()->GetTimerManager().IsTimerActive(SaveTimer))
            GetWorld()->GetTimerManager().SetTimer(SaveTimer,this,&ThisClass::Flush,2.f,false);
    }
}

bool UVillageDefenseState::ApplyGrid(AChapelShrine& Core,APawn* Player,uint32 Revision,bool Automatic,
    const TArray<uint8>& Feeds,bool ConfirmGates,FString& Result)
{
    using namespace TownEnergy;
    const auto* Wallet=ColdSteelAuthority::ForPawn(Player);
    if(!Core.HasAuthority() || !Wallet || Wallet->ProfileView().Health<=0 || !Reach(Player,&Core))
    {Result=TEXT("请重新靠近能源魔晶。");return false;}
    if(bPurchasing || Core.IsDormant())
    {Result=TEXT("魔晶当前无法分配能源。");return false;}
    Core.RefreshPower();
    const FTownGrid& Grid=Core.Grid;
    if(!Revision || Revision!=Grid.Revision || (Automatic?!Feeds.IsEmpty():Feeds.Num()!=Grid.Rows.Num()))
    {Result=TEXT("设施或供能已变化，请按最新名册重新分配。");return false;}

    // Indices are scoped to this exact revision. Never trust a cost, capacity
    // or automatic choice from the client.
    const TArray<uint8> AutoFeed=Automatic?Grid.Automatic():TArray<uint8>();
    const auto& Next=Automatic?AutoFeed:Feeds;
    int32 Left=Grid.Available();
    bool bChanged=Grid.bManual==Automatic;
    for(int32 I=0;I<Grid.Rows.Num();++I)
    {
        const auto& Row=Grid.Rows[I];
        if(Next[I]>Disabled)
        {Result=TEXT("分配状态无效。");return false;}
        if(Next[I]==Supplied)Left-=Units[Row.Group];
        if(Left<0){Result=TEXT("可分配能源不足。");return false;}
        if(Row.Group==Gate && Row.Feed==Supplied && Next[I]!=Supplied && !ConfirmGates)
        {Result=TEXT("停用城门会使其应急开启，请再次确认。");return false;}
        bChanged|=Row.Feed!=Next[I];
    }
    if(!bChanged){Result=TEXT("供能分配没有变化。");return false;}
    auto* Save=Load(Core.WorldId);
    if(Save->PendingRepair.IsPending()){Result=TEXT("请等待上一笔结算完成。");return false;}
    auto Previous=Save->GridChoices;
    const bool bWasManual=Save->bManualGrid;
    Save->bManualGrid=!Automatic;
    if(Automatic)Save->GridChoices.Reset();
    else for(int32 I=0;I<Grid.Rows.Num();++I)Save->GridChoices.Add(Grid.Rows[I].Id,Next[I]);
    if(!WriteNow(*Save))
    {
        Save->bManualGrid=bWasManual;
        Save->GridChoices=MoveTemp(Previous);
        Result=TEXT("分配保存失败，已保留原有供电。");
        return false;
    }
    Core.RefreshPower();
    Result=FString::Printf(TEXT("%s，可分配 %d 点。"),Automatic?TEXT("已恢复自动供电"):TEXT("分配已应用"),Left);
    return true;
}
