#pragma once

#include "CoreMinimal.h"
#include "Engine/StreamableManager.h"
#include "Subsystems/WorldSubsystem.h"
#include "HillsBackgroundStreaming.generated.h"

class ULevelStreaming;
enum class EHillsLoadLane : uint8 { Settlement, Harvest, Scenery, Roster, VillageLevel, QuarryLevel, IronMineLevel, LumberMillLevel, WitchHutLevel };

/** One admission budget per world. Owners retain and cancel their normal streamable handles. */
UCLASS()
class UHillsBackgroundStreaming : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
    virtual bool IsTickable() const override;
    virtual TStatId GetStatId() const override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void Deinitialize() override;

    int32 BatchSize(EHillsLoadLane Lane,bool bInteractive);
    TSharedPtr<FStreamableHandle> Enqueue(EHillsLoadLane Lane,TArray<FSoftObjectPath> Paths,bool bInteractive,
        TAsyncLoadPriority Priority,FStreamableDelegate OnComplete={});
    void ObserveEntryRequest(const TSharedPtr<FStreamableHandle>& Handle);
    void QueueVillageLevel(UObject* Owner,bool bInteractive,TFunction<ULevelStreaming*()> Start);
    void CancelQueuedVillageLevel(const UObject* Owner);
    void QueueNativeLevel(EHillsLoadLane Lane,UObject* Owner,bool bInteractive,bool bRequired,TFunction<ULevelStreaming*()> Start);
    void CancelQueuedNativeLevel(EHillsLoadLane Lane,const UObject* Owner);
    FString Describe() const;

private:
    struct FBatch
    {
        EHillsLoadLane Lane;
        TWeakPtr<FStreamableHandle> Handle;
        int32 PathCount;
        bool bInteractive;
        FSoftObjectPath FirstPath;
        double StartedAt=0.;
    };
    TArray<FBatch> Batches;
    TArray<TWeakPtr<FStreamableHandle>> EntryRequests;
    struct FNativeRequest
    {
        TWeakObjectPtr<UObject> Owner;
        TFunction<ULevelStreaming*()> Start;
        TWeakObjectPtr<ULevelStreaming> Level;
        bool bInteractive=false,bRequired=false,bActiveRequired=false;
        bool IsActive() const;
        bool Dispatch();
    };
    static constexpr int32 FirstNativeLane=static_cast<int32>(EHillsLoadLane::VillageLevel);
    FNativeRequest Native[static_cast<int32>(EHillsLoadLane::WitchHutLevel)-FirstNativeLane+1];
    uint8 NextLane=0;
    double NextMemorySample=0.,NextDiagnostic=0.;
    uint64 AvailableBytes=0;
    int32 Limit=3;
    void SampleMemory();
};
