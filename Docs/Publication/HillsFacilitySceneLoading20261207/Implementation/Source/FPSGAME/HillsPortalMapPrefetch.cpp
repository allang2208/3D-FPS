#include "HillsPortalMapPrefetch.h"
#include "SceneTestPortal.h"
#include "WorldGeneration/ForestVillageMap.h"
#include "WorldGeneration/HillsUnifiedEntry.h"
#include "UI/TransitLoadingSubsystem.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMemory.h"

namespace
{
constexpr double ApproachCm=1800.;
constexpr double MovingApproachCm=3300.;
constexpr double LeaveCm=3900.;
constexpr double MaxSpeculativeSeconds=90.;
constexpr double PressureRecoverySeconds=3.;
constexpr uint64 MiB=1024ull*1024;
constexpr uint64 GiB=1024ull*1024*1024;
}

bool UHillsPortalMapPrefetch::DoesSupportWorldType(EWorldType::Type Type) const
{
    return Type==EWorldType::Game || Type==EWorldType::PIE;
}

void UHillsPortalMapPrefetch::RegisterDoor(ASceneTestPortal* Door)
{
    if(!Door || Door->GetWorld()!=GetWorld() || GetWorld()->GetNetMode()!=NM_Standalone ||
        IsRunningCommandlet() || Door->DestinationMap()!=ForestVillageMap::Package)return;
    if(Doors.Contains(Door))return;
    Doors.Add(Door);
    if(!Monitor.IsValid())
        Monitor=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this,
            [this](float){Update();return true;}),.2f);
    Update();
}

void UHillsPortalMapPrefetch::NotifyLocalApproach(ASceneTestPortal* Portal,const APawn* Pawn)
{
    if(!Portal || !Pawn || !Pawn->IsLocallyControlled() || Pawn->GetWorld()!=GetWorld() ||
        !Doors.Contains(Portal))return;
    Update();
}

void UHillsPortalMapPrefetch::RemoveDoor(ASceneTestPortal* Door)
{
    Doors.RemoveAll([Door](const auto& Weak){return !Weak.IsValid() || Weak.Get()==Door;});
    if(Doors.IsEmpty())
    {
        StopMonitor();
        ReleaseRequest(TEXT("last_door_removed"));
        bWaitForExit=false;
    }
}

void UHillsPortalMapPrefetch::ReleaseRequest(const TCHAR* Reason)
{
    if(!Handle)return;
    LastRelease=Reason;
    UE_LOG(LogTemp,Display,TEXT("FOREST_ENTRY portal_prefetch_release reason=%s lead_s=%.3f"),
        Reason,FPlatformTime::Seconds()-StartedAt);
    Handle->CancelHandle();
    Handle.Reset();
}

void UHillsPortalMapPrefetch::Update()
{
    auto* World=GetWorld();
    const double Now=FPlatformTime::Seconds();
    LastSampleAt=Now;
    SampleDistance=-1.;
    SamplePhysicalMiB=SampleVirtualMiB=-1;
    auto* GI=World->GetGameInstance();
    auto* PC=GI?GI->GetFirstLocalPlayerController(World):nullptr;
    APawn* Pawn=PC?PC->GetPawn():nullptr;
    const auto* Loading=GI?GI->GetSubsystem<UTransitLoadingSubsystem>():nullptr;
    if(World->bIsTearingDown || World->IsPaused() || World->GetNetMode()!=NM_Standalone ||
        !Pawn || Pawn->GetWorld()!=World || !PC->PlayerInput || !Loading ||
        !HillsUnifiedEntry::IsEnabled(this) || Loading->IsCompletePreloadSelected() ||
        Loading->IsHoldingGameplayInput() || PC->bShowMouseCursor)
    {
        if(World->bIsTearingDown)LastReason=TEXT("world_teardown");
        else if(!Pawn || !PC->PlayerInput)LastReason=TEXT("no_local_input");
        else if(!Loading || !HillsUnifiedEntry::IsEnabled(this) || Loading->IsCompletePreloadSelected())LastReason=TEXT("mode_disabled");
        else LastReason=TEXT("menu_pause_or_input_held");
        ReleaseRequest(LastReason);return;
    }

    bool bNearby=false,bInsideRadius=false,bCanUseNow=false;
    const TCHAR* Intent=nullptr;
    const FVector Position=Pawn->GetActorLocation();
    const FVector Facing=PC->GetControlRotation().Vector().GetSafeNormal2D();
    const FVector Velocity=Pawn->GetVelocity();
    for(const auto& Weak:Doors)
    {
        const auto* Door=Weak.Get();
        if(!Door || Door->DestinationMap()!=ForestVillageMap::Package)continue;
        const FVector Delta=Door->GetActorLocation()-Position;
        const double Distance=Delta.Size2D();
        if(SampleDistance<0. || Distance<SampleDistance)SampleDistance=Distance;
        if(FMath::Abs(Delta.Z)>450. || Distance>LeaveCm)continue;
        bNearby=true;
        bInsideRadius|=Distance<=ApproachCm;
        // The real E interaction has no facing test. A close pawn is enough; a
        // moving pawn can announce its approach early while looking elsewhere.
        if(Door->IsWithinInteractionRange(Pawn)){Intent=TEXT("interaction_range");bCanUseNow=true;break;}
        if(Distance<=CloseRadiusCm){Intent=TEXT("close");continue;}
        const FVector Direction=Delta.GetSafeNormal2D();
        const double ClosingSpeed=FVector::DotProduct(Direction,Velocity);
        if(!Intent && Distance<=MovingApproachCm && ClosingSpeed>=120. &&
            ClosingSpeed>=Velocity.Size2D()*.6 && Distance<=ApproachCm+ClosingSpeed*2.)
            Intent=TEXT("moving_towards");
        else if(!Intent && Distance<=ApproachCm && FVector::DotProduct(Facing,Direction)>.5)
            Intent=TEXT("facing");
    }
    if(!bNearby)
    {
        NearbyChecks=IntentChecks=PressureSkips=0;
        LastReason=TEXT("outside_range_or_height");ReleaseRequest(TEXT("left_area"));bWaitForExit=false;return;
    }
    ++NearbyChecks;
    if(Intent)++IntentChecks;
    if(bWaitForExit)
    {
        if(!Intent)bWaitForExit=false;
        LastReason=TEXT("awaiting_new_approach");return;
    }
    if(PC->IsMoveInputIgnored() && !bCanUseNow){LastReason=TEXT("movement_held");ReleaseRequest(LastReason);return;}
    if(!Handle && !Intent){LastReason=bInsideRadius?TEXT("not_approaching_or_facing"):TEXT("outside_approach_range");return;}
    if(!Handle && Now<RetryAt){LastReason=TEXT("load_retry_cooldown");return;}
    const auto Memory=FPlatformMemory::GetStats();
    SamplePhysicalMiB=Memory.AvailablePhysical/MiB;SampleVirtualMiB=Memory.AvailableVirtual/MiB;
    const uint64 Reserve=Handle?2*GiB:4*GiB;
    const bool bPressure=Memory.AvailablePhysical<Reserve || Memory.AvailableVirtual<Reserve;
    if(bPressure)
    {
        ++PressureSkips;
        LastLowMemoryAt=Now;
        LastReason=TEXT("memory_pressure");
        ReleaseRequest(LastReason);
        return;
    }
    if(!Handle && LastLowMemoryAt>=0. && Now-LastLowMemoryAt<PressureRecoverySeconds)
    {LastReason=TEXT("memory_recovering");return;}
    if(Handle && (Handle->HasError() || Handle->WasCanceled()))
    {
        LastReason=Handle->HasError()?TEXT("request_error"):TEXT("request_cancelled");
        ReleaseRequest(LastReason);RetryAt=Now+5.;return;
    }
    if(Handle && Now-StartedAt>MaxSpeculativeSeconds)
    {
        LastReason=TEXT("request_expired");ReleaseRequest(LastReason);bWaitForExit=true;return;
    }
    if(Handle){LastReason=Handle->HasLoadCompleted()?TEXT("ready"):TEXT("in_flight");return;}

    FStreamableAsyncLoadParams Params;
    Params.TargetsToStream.Emplace(FString(ForestVillageMap::Package)+TEXT(".")+ForestVillageMap::Name);
    Params.Priority=FStreamableManager::DefaultAsyncLoadPriority-1;
    Params.bUseJustInTimeAsyncLoader=true;
    StartedAt=Now;
    Handle=UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Params),TEXT("Hills.PortalApproach"));
    if(!Handle){LastReason=TEXT("request_unavailable");RetryAt=Now+5.;return;}
    LastReason=TEXT("in_flight");
    UE_LOG(LogTemp,Display,TEXT("FOREST_ENTRY portal_prefetch_begin map=%s intent=%s distance_cm=%.0f free_phys_mib=%lld free_virtual_mib=%lld"),
        ForestVillageMap::Package,Intent,SampleDistance,SamplePhysicalMiB,SampleVirtualMiB);
}

TSharedPtr<FStreamableHandle> UHillsPortalMapPrefetch::TakeForTravel(const ASceneTestPortal* Portal,double& OutLeadSeconds,FString& OutDecision)
{
    OutLeadSeconds=0.;
    bWaitForExit=true;
    const bool bRegistered=Doors.ContainsByPredicate([Portal](const auto& Weak){return Weak.Get()==Portal;});
    const TCHAR* Reason=bRegistered?LastReason:TEXT("door_not_registered");
    if(!HillsUnifiedEntry::IsEnabled(this))Reason=TEXT("mode_disabled");
    else if(Handle)
        Reason=Handle->WasCanceled()?TEXT("request_cancelled"):Handle->HasError()?TEXT("request_error"):
            Handle->HasLoadCompleted()?TEXT("ready"):TEXT("in_flight");
    const double Now=FPlatformTime::Seconds();
    const auto Memory=FPlatformMemory::GetStats();
    OutDecision=FString::Printf(TEXT("reason=%s registered=%d doors=%d sample_age_s=%.3f sample_distance_cm=%.0f sample_phys_mib=%lld sample_virtual_mib=%lld confirm_phys_mib=%llu confirm_virtual_mib=%llu near_checks=%d intent_checks=%d pressure_skips=%d last_release=%s"),
        Reason,int32(bRegistered),Doors.Num(),LastSampleAt>0.?Now-LastSampleAt:-1.,SampleDistance,SamplePhysicalMiB,
        SampleVirtualMiB,uint64(Memory.AvailablePhysical/MiB),uint64(Memory.AvailableVirtual/MiB),
        NearbyChecks,IntentChecks,PressureSkips,LastRelease);
    if(!Portal || Portal->GetWorld()!=GetWorld() || Portal->DestinationMap()!=ForestVillageMap::Package ||
        !HillsUnifiedEntry::IsEnabled(this) || (Handle && (Handle->WasCanceled() || Handle->HasError())))
    {
        ReleaseRequest(TEXT("unavailable_on_confirm"));return {};
    }
    if(!Handle)return {};
    OutLeadSeconds=Now-StartedAt;
    return MoveTemp(Handle);
}

void UHillsPortalMapPrefetch::StopMonitor()
{
    if(Monitor.IsValid()){FTSTicker::RemoveTicker(Monitor);Monitor.Reset();}
}

void UHillsPortalMapPrefetch::Deinitialize()
{
    StopMonitor();
    ReleaseRequest(TEXT("world_teardown"));Doors.Reset();
    Super::Deinitialize();
}
