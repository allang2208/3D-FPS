#pragma once

#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "HillsEntryTraceSubsystem.generated.h"

struct FHillsEntryTraceRun;

/** Passive observer, instantiated only for -HillsEntryTrace. One travel clock per game instance. */
UCLASS()
class UHillsEntryTraceSubsystem : public UGameInstanceSubsystem, public FTickableGameObject
{
    GENERATED_BODY()
public:
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
    virtual void Deinitialize() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual bool IsTickable() const override;
    virtual UWorld* GetTickableGameObjectWorld() const override { return GetWorld(); }
    virtual TStatId GetStatId() const override;

    void NoteSyncPackage(const FString& Package);
    void Close(const TCHAR* Reason);
    TSharedPtr<FHillsEntryTraceRun> Run;
    FDelegateHandle SyncHandle;
};
