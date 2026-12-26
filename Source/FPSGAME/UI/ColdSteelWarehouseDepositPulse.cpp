#include "ColdSteelWarehouseDepositPulse.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelWarehouseRules.h"
#include "Misc/App.h"

namespace ColdSteelWarehouseDepositPulse
{
namespace
{
struct FStagedTarget
{
    FString InstanceId;
    FString Container;
    int32 Cell = INDEX_NONE;
    bool IsValid() const { return !InstanceId.IsEmpty() && Cell >= 0; }
    void Reset() { InstanceId.Reset(); Container.Reset(); Cell = INDEX_NONE; }
};

struct FPendingNetDeposit
{
    bool bActive = false;
    FString Container;
    FString PreferredMovedId;
    TArray<FColdSteelItem> BeforeItems;
    void Reset() { bActive = false; Container.Reset(); PreferredMovedId.Reset(); BeforeItems.Reset(); }
};

struct FModelState
{
    TWeakObjectPtr<const UColdSteelStatusModel> Model;
    FActivePulse Active;
    FStagedTarget Staged;
    FPendingNetDeposit NetPending;
    uint32 NextSequence = 0;
};

TArray<FModelState>& Registry()
{
    static TArray<FModelState> States;
    return States;
}

void PruneStale()
{
    Registry().RemoveAll([](const FModelState& Entry) { return !Entry.Model.IsValid(); });
}

FModelState* FindState(const UColdSteelStatusModel* Model)
{
    if (!Model) return nullptr;
    for (FModelState& Entry : Registry())
    {
        if (Entry.Model.Get() == Model) return &Entry;
    }
    return nullptr;
}

FModelState& FindOrAddState(const UColdSteelStatusModel* Model)
{
    PruneStale();
    if (FModelState* Existing = FindState(Model)) return *Existing;
    FModelState& Added = Registry().AddDefaulted_GetRef();
    Added.Model = Model;
    return Added;
}

bool CanTrackVisuals(const UColdSteelStatusModel* Model)
{
    if (!Model || !FApp::CanEverRender()) return false;
    if (Model->IsNetShadowProfile() || Model->IsStagingNetworkContainer()) return false;
    return Model->bWarehouseOpen || Model->bMountBagOpen || Model->bIncineratorOpen;
}
} // namespace

bool ResolveTarget(
    const TArray<FColdSteelItem>& BeforeItems,
    const TArray<FColdSteelItem>& AfterItems,
    const FString& TargetContainer,
    const FString& PreferredMovedId,
    FString& OutInstanceId,
    int32& OutCell)
{
    OutInstanceId.Reset();
    OutCell = INDEX_NONE;

    auto InTarget = [&](const FColdSteelItem& Item)
    {
        return Item.Place == ColdSteelWarehouse::Place && Item.Container == TargetContainer;
    };

    const FColdSteelItem* PreferredBefore = nullptr;
    if (!PreferredMovedId.IsEmpty())
    {
        PreferredBefore = BeforeItems.FindByPredicate([&](const FColdSteelItem& Item)
        {
            return Item.InstanceId == PreferredMovedId;
        });
        // Rearranging an item that is already inside this storage container is not a deposit.
        if (PreferredBefore && InTarget(*PreferredBefore)) return false;

        if (const FColdSteelItem* PreferredAfter = AfterItems.FindByPredicate([&](const FColdSteelItem& Item)
            {
                return Item.InstanceId == PreferredMovedId && InTarget(Item);
            }))
        {
            OutInstanceId = PreferredAfter->InstanceId;
            OutCell = PreferredAfter->Cell;
            return true;
        }
    }

    const FString PreferredDef = PreferredBefore ? PreferredBefore->Definition : FString();

    // Check newly introduced instances in target storage (overflow split stacks or batch moves).
    const FColdSteelItem* NewAny = nullptr;
    const FColdSteelItem* NewSameDef = nullptr;
    for (const FColdSteelItem& After : AfterItems)
    {
        if (!InTarget(After)) continue;
        const FColdSteelItem* Before = BeforeItems.FindByPredicate([&](const FColdSteelItem& Item)
        {
            return Item.InstanceId == After.InstanceId;
        });
        if (!Before || !InTarget(*Before))
        {
            NewAny = &After;
            if (!PreferredDef.IsEmpty() && After.Definition == PreferredDef)
            {
                NewSameDef = &After;
            }
        }
    }
    if (const FColdSteelItem* Pick = NewSameDef ? NewSameDef : NewAny)
    {
        OutInstanceId = Pick->InstanceId;
        OutCell = Pick->Cell;
        return true;
    }

    // Check existing stacks / multi-use items in target storage that absorbed the deposit.
    const FColdSteelItem* MergedAny = nullptr;
    const FColdSteelItem* MergedSameDef = nullptr;
    for (const FColdSteelItem& After : AfterItems)
    {
        if (!InTarget(After)) continue;
        const FColdSteelItem* Before = BeforeItems.FindByPredicate([&](const FColdSteelItem& Item)
        {
            return Item.InstanceId == After.InstanceId && InTarget(Item);
        });
        if (!Before) continue;
        if (After.Count > Before->Count || After.Data != Before->Data)
        {
            MergedAny = &After;
            if (!PreferredDef.IsEmpty() && After.Definition == PreferredDef)
            {
                MergedSameDef = &After;
            }
        }
    }
    if (const FColdSteelItem* Pick = MergedSameDef ? MergedSameDef : MergedAny)
    {
        OutInstanceId = Pick->InstanceId;
        OutCell = Pick->Cell;
        return true;
    }

    return false;
}

void Stage(const UColdSteelStatusModel* Model, const FString& InstanceId, const FString& Container, int32 Cell)
{
    if (!CanTrackVisuals(Model) || InstanceId.IsEmpty() || Cell < 0) return;
    FModelState& State = FindOrAddState(Model);
    State.Staged.InstanceId = InstanceId;
    State.Staged.Container = Container;
    State.Staged.Cell = Cell;
}

void ClearStaged(const UColdSteelStatusModel* Model)
{
    if (FModelState* State = FindState(Model))
    {
        State->Staged.Reset();
    }
}

void Activate(UColdSteelStatusModel& Model, const FString& InstanceId, const FString& Container, int32 Cell)
{
    if (!CanTrackVisuals(&Model) || InstanceId.IsEmpty() || Cell < 0) return;
    if (Container != Model.ActiveContainer) return;

    const FColdSteelItem* Live = Model.FindItem(InstanceId);
    if (!Live || !Model.InOpenStorage(*Live)) return;

    const int32 LiveCell = Live->Cell;
    const int32 Capacity = Model.OpenStorageCapacity();
    const int32 Pages = FMath::Max(1, Capacity / ColdSteelWarehouse::CellsPerPage);
    const int32 TargetPage = Model.bMountBagOpen
        ? 0
        : FMath::Clamp(LiveCell / ColdSteelWarehouse::CellsPerPage, 0, Pages - 1);

    if (!Model.bMountBagOpen)
    {
        Model.WarehousePage = TargetPage;
    }

    FModelState& State = FindOrAddState(&Model);
    State.Active.InstanceId = Live->InstanceId;
    State.Active.Container = Live->Container;
    State.Active.Cell = LiveCell;
    State.Active.Page = TargetPage;
    State.Active.Sequence = ++State.NextSequence;
}

void CommitStaged(UColdSteelStatusModel& Model)
{
    FModelState* State = FindState(&Model);
    if (!State || !State->Staged.IsValid()) return;
    const FStagedTarget Pending = State->Staged;
    State->Staged.Reset();
    Activate(Model, Pending.InstanceId, Pending.Container, Pending.Cell);
}

FActivePulse Get(const UColdSteelStatusModel* Model)
{
    if (const FModelState* State = FindState(Model))
    {
        return State->Active;
    }
    return FActivePulse{};
}

void Clear(const UColdSteelStatusModel* Model)
{
    if (FModelState* State = FindState(Model))
    {
        State->Staged.Reset();
        if (State->Active.IsActive())
        {
            State->Active.InstanceId.Reset();
            State->Active.Container.Reset();
            State->Active.Cell = INDEX_NONE;
            State->Active.Page = 0;
            State->Active.Sequence = ++State->NextSequence;
        }
    }
}

void ClearIfSequence(const UColdSteelStatusModel* Model, uint32 Sequence)
{
    if (FModelState* State = FindState(Model))
    {
        if (State->Active.IsActive() && State->Active.Sequence == Sequence)
        {
            State->Active.InstanceId.Reset();
            State->Active.Container.Reset();
            State->Active.Cell = INDEX_NONE;
            State->Active.Page = 0;
            State->Active.Sequence = ++State->NextSequence;
        }
    }
}

void BeginNetDeposit(
    const UColdSteelStatusModel* Model,
    const FString& Container,
    const TArray<FColdSteelItem>& CurrentItems,
    const FString& PreferredMovedId)
{
    if (!CanTrackVisuals(Model) || Container.IsEmpty())
    {
        ClearNetDeposit(Model);
        return;
    }

    FModelState& State = FindOrAddState(Model);
    State.NetPending.Reset();
    State.NetPending.bActive = true;
    State.NetPending.Container = Container;
    State.NetPending.PreferredMovedId = PreferredMovedId;
    for (const FColdSteelItem& Item : CurrentItems)
    {
        if ((Item.Place == ColdSteelWarehouse::Place && Item.Container == Container)
            || (!PreferredMovedId.IsEmpty() && Item.InstanceId == PreferredMovedId))
        {
            State.NetPending.BeforeItems.Add(Item);
        }
    }
}

void ClearNetDeposit(const UColdSteelStatusModel* Model)
{
    if (FModelState* State = FindState(Model))
    {
        State->NetPending.Reset();
    }
}

void FinishNetDeposit(
    UColdSteelStatusModel& Model,
    const FString& ViewKey,
    const TArray<FColdSteelItem>& UpdatedItems)
{
    FModelState* State = FindState(&Model);
    if (!State || !State->NetPending.bActive) return;

    const FPendingNetDeposit Pending = MoveTemp(State->NetPending);
    State->NetPending.Reset();

    if (Pending.Container != ViewKey || !CanTrackVisuals(&Model)) return;

    FString LandedId;
    int32 LandedCell = INDEX_NONE;
    if (ResolveTarget(Pending.BeforeItems, UpdatedItems, ViewKey, Pending.PreferredMovedId, LandedId, LandedCell))
    {
        Activate(Model, LandedId, ViewKey, LandedCell);
    }
}
} // namespace ColdSteelWarehouseDepositPulse
