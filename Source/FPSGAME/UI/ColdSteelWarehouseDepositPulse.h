#pragma once

#include "CoreMinimal.h"
#include "ColdSteelInventoryTypes.h"

class UColdSteelStatusModel;

/**
 * Pure client-side presentation tracker for newly deposited warehouse/storage items.
 * Stored out-of-line by weak model reference so UColdSteelStatusModel's binary layout
 * stays unchanged and Dedicated Servers / shadow models incur zero overhead.
 */
namespace ColdSteelWarehouseDepositPulse
{
    inline constexpr float LapSeconds = 0.78f;
    inline constexpr float TotalLaps = 3.0f;
    inline constexpr float TotalDuration = LapSeconds * TotalLaps;

    struct FActivePulse
    {
        FString InstanceId;
        FString Container;
        int32 Cell = INDEX_NONE;
        int32 Page = 0;
        uint32 Sequence = 0;

        bool IsActive() const { return !InstanceId.IsEmpty(); }
    };

    /**
     * Resolve the exact warehouse item (Place == 4, Container == TargetContainer) that received
     * a deposit from outside TargetContainer (new placement, swap, stack merge, or multi-use merge).
     */
    bool ResolveTarget(
        const TArray<FColdSteelItem>& BeforeItems,
        const TArray<FColdSteelItem>& AfterItems,
        const FString& TargetContainer,
        const FString& PreferredMovedId,
        FString& OutInstanceId,
        int32& OutCell);

    /** Stage a pending deposit target before CommitState; consumed right before OnChanged.Broadcast(). */
    void Stage(const UColdSteelStatusModel* Model, const FString& InstanceId, const FString& Container, int32 Cell);

    /** Discard any unconsumed staged deposit target. */
    void ClearStaged(const UColdSteelStatusModel* Model);

    /** RAII guard ensuring failed/rejected commits never leave stale staged targets behind. */
    struct FScopedStage
    {
        const UColdSteelStatusModel* Model = nullptr;
        explicit FScopedStage(const UColdSteelStatusModel* InModel) : Model(InModel) {}
        ~FScopedStage() { if (Model) ClearStaged(Model); }
    };

    /** Commit any staged target on Model: switch WarehousePage and replace active pulse (cancelling any prior pulse). */
    void CommitStaged(UColdSteelStatusModel& Model);

    /** Immediately switch Model->WarehousePage and start/replace the 3-turn pulse on InstanceId. */
    void Activate(UColdSteelStatusModel& Model, const FString& InstanceId, const FString& Container, int32 Cell);

    /** Query current active pulse state for Model. */
    FActivePulse Get(const UColdSteelStatusModel* Model);

    /** Cancel any active pulse (e.g., manual page turn, sort, or closing/reopening warehouse). */
    void Clear(const UColdSteelStatusModel* Model);

    /** Cancel active pulse only if its sequence matches (used on natural 3-turn completion). */
    void ClearIfSequence(const UColdSteelStatusModel* Model, uint32 Sequence);

    /** Snapshot pre-request state for multiplayer shared containers (NetView.*) before async deposit RPC. */
    void BeginNetDeposit(
        const UColdSteelStatusModel* Model,
        const FString& Container,
        const TArray<FColdSteelItem>& CurrentItems,
        const FString& PreferredMovedId = FString());

    /** Clear pending multiplayer shared-container deposit state. */
    void ClearNetDeposit(const UColdSteelStatusModel* Model);

    /** Complete a multiplayer shared-container deposit upon receiving the server container view. */
    void FinishNetDeposit(
        UColdSteelStatusModel& Model,
        const FString& ViewKey,
        const TArray<FColdSteelItem>& UpdatedItems);
}
