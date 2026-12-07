#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Subsystems/WorldSubsystem.h"
#include "HillsPortalMapPrefetch.generated.h"

class ASceneTestPortal;
class APawn;
struct FStreamableHandle;

/** A world owns at most one speculative hills map request, regardless of the number of doors. */
UCLASS()
class UHillsPortalMapPrefetch : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    static constexpr float CloseRadiusCm=600.f;
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
    virtual void Deinitialize() override;
    void RegisterDoor(ASceneTestPortal* Portal);
    void RemoveDoor(ASceneTestPortal* Portal);
    void NotifyLocalApproach(ASceneTestPortal* Portal,const APawn* Pawn);
    TSharedPtr<FStreamableHandle> TakeForTravel(const ASceneTestPortal* Portal,double& OutLeadSeconds,FString& OutDecision);
private:
    void Update();
    void ReleaseRequest(const TCHAR* Reason);
    void StopMonitor();
    TArray<TWeakObjectPtr<ASceneTestPortal>> Doors;
    TSharedPtr<FStreamableHandle> Handle;
    FTSTicker::FDelegateHandle Monitor;
    double StartedAt=0.;
    double LastSampleAt=0.;
    double LastLowMemoryAt=-1.;
    double RetryAt=0.;
    double SampleDistance=-1.;
    int64 SamplePhysicalMiB=-1,SampleVirtualMiB=-1;
    int32 NearbyChecks=0,IntentChecks=0,PressureSkips=0;
    const TCHAR* LastReason=TEXT("no_sample");
    const TCHAR* LastRelease=TEXT("none");
    bool bWaitForExit=false;
};
