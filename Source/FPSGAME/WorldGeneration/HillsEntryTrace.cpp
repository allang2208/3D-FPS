#include "HillsEntryTrace.h"
#include "HillsEntryTraceSubsystem.h"
#include "ForestVillageMap.h"
#include "../Building/ColdSteelDoor.h"
#include "Dom/JsonObject.h"
#include "DynamicRHI.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "HAL/PlatformProcess.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Parse.h"
#include "RenderTimer.h"
#include "RHIStats.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/SoftObjectPath.h"
#include "UnrealClient.h"

namespace
{
bool Requested()
{
#if UE_BUILD_SHIPPING
    return false;
#else
    static const bool bRequested=FParse::Param(FCommandLine::Get(),TEXT("HillsEntryTrace"));
    return bRequested;
#endif
}

UHillsEntryTraceSubsystem* Observer(const UObject* Context)
{
    if(!Requested() || !Context || !IsInGameThread()) return nullptr;
    const UGameInstance* GI=Cast<UGameInstance>(Context);
    if(!GI) GI=Context->GetTypedOuter<UGameInstance>();
    if(!GI && Context->GetWorld()) GI=Context->GetWorld()->GetGameInstance();
    return GI ? GI->GetSubsystem<UHillsEntryTraceSubsystem>() : nullptr;
}

FString Participant(const AController* PC)
{
    if(!PC) return TEXT("world");
    const auto* PS=PC->GetPlayerState<APlayerState>();
    return FString::Printf(TEXT("%s/%d"),*PC->GetName(),PS?PS->GetPlayerId():INDEX_NONE);
}

using FFields=TSharedRef<FJsonObject>;
struct FWindow
{
    TArray<double> Wall,Game,Render,GPU;
};
struct FSyncPackage
{
    int32 Count=0;
    double First=0,Last=0;
};
}

struct FHillsEntryTraceRun
{
    FGuid Trip=FGuid::NewGuid(), Team;
    double Start=FPlatformTime::Seconds(),Released=0,LastFrame=0,NextMemory=0;
    TWeakObjectPtr<UWorld> Destination;
    bool bWorldStarted=false,bFramesDone=false,bMoved=false,bObservedInput=false;
    TMap<TWeakObjectPtr<const APlayerController>,TMap<FName,bool>> Conditions;
    TSet<FString> Interactors;
    TWeakObjectPtr<const APawn> MovingPawn;
    TWeakObjectPtr<const AColdSteelDoor> RequestedDoor;
    bool bDoorWasOpen=false;
    double DoorRequestAt=0;
    FVector StartPosition=FVector::ZeroVector,Direction=FVector::ZeroVector;
    uint64 InputFrame=MAX_uint64;
    double InputAt=0;
    FWindow Windows[2];
    TArray<FName> ActiveScopes;
    TMap<FName,TMap<FString,FSyncPackage>> SyncPackages;

    void UpdateScope(FName Event)
    {
        // Synchronous guest loads can nest (for example a chapel inside settlement assembly).
        static const TPair<FName,FName> Pairs[]={
            {TEXT("map_load_begin"),TEXT("map_load_end")},
            {TEXT("GroundAssemblyBegin"),TEXT("GroundAssemblyEnd")},
            {TEXT("SettlementAssemblyBegin"),TEXT("SettlementAssemblyEnd")},
            {TEXT("ChapelAssemblyBegin"),TEXT("ChapelAssemblyEnd")},
            {TEXT("VillageBindingBegin"),TEXT("VillageBindingEnd")},
            {TEXT("departure_save_begin"),TEXT("departure_save_complete")}};
        for(const auto& Pair:Pairs)
        {
            if(Event==Pair.Key) { ActiveScopes.AddUnique(Pair.Key); return; }
            if(Event==Pair.Value) { ActiveScopes.RemoveSingle(Pair.Key); return; }
        }
    }

    void Emit(const UWorld* World,FName Event,FFields Fields=MakeShared<FJsonObject>()) const
    {
        Fields->SetStringField(TEXT("trip"),Trip.ToString(EGuidFormats::Digits));
        if(Team.IsValid()) Fields->SetStringField(TEXT("team"),Team.ToString(EGuidFormats::Digits));
        Fields->SetNumberField(TEXT("pid"),FPlatformProcess::GetCurrentProcessId());
        Fields->SetNumberField(TEXT("t_s"),FPlatformTime::Seconds()-Start);
        Fields->SetStringField(TEXT("event"),Event.ToString());
        if(World)
        {
            Fields->SetStringField(TEXT("map"),World->GetMapName());
            const TCHAR* Role=World->GetNetMode()==NM_Client?TEXT("client"):
                World->GetNetMode()==NM_ListenServer?TEXT("listen"):World->GetNetMode()==NM_DedicatedServer?TEXT("server"):TEXT("solo");
            Fields->SetStringField(TEXT("net"),Role);
        }
        FString Line;
        auto Writer=TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Line);
        FJsonSerializer::Serialize(Fields,Writer);
        UE_LOG(LogTemp,Display,TEXT("HILLS_ENTRY_AB %s"),*Line);
    }

    void FlushSync(const UWorld* World)
    {
        // Aggregate outside the measured loading/assembly calls. Each item is a game-thread
        // sync package request observed in this process, not a per-package I/O duration.
        for(const auto& Scope:SyncPackages)
        for(const auto& Pair:Scope.Value)
        {
            FFields F=MakeShared<FJsonObject>();
            F->SetStringField(TEXT("scope"),Scope.Key.ToString());
            F->SetStringField(TEXT("package"),Pair.Key);
            F->SetNumberField(TEXT("requests"),Pair.Value.Count);
            F->SetNumberField(TEXT("first_s"),Pair.Value.First);
            F->SetNumberField(TEXT("last_s"),Pair.Value.Last);
            Emit(World,TEXT("sync_package"),F);
        }
        SyncPackages.Reset();
    }

    void EmitWindow(const UWorld* World,int32 Index)
    {
        auto Metric=[&](const TCHAR* Name,TArray<double>& Values)
        {
            if(Values.IsEmpty()) return;
            Values.Sort();
            FFields F=MakeShared<FJsonObject>();
            F->SetStringField(TEXT("metric"),Name);
            F->SetStringField(TEXT("window_s"),Index?TEXT("5-30"):TEXT("0-5"));
            F->SetNumberField(TEXT("n"),Values.Num());
            F->SetNumberField(TEXT("median_ms"),(Values[(Values.Num()-1)/2]+Values[Values.Num()/2])*.5);
            F->SetNumberField(TEXT("p95_ms"),Values[FMath::CeilToInt(Values.Num()*.95)-1]);
            F->SetNumberField(TEXT("max_ms"),Values.Last());
            int32 Long=0;
            for(double V:Values) if(V>50.) ++Long;
            F->SetNumberField(TEXT("over50"),Long);
            Emit(World,TEXT("frame_window"),F);
        };
        FWindow& W=Windows[Index];
        Metric(TEXT("wall"),W.Wall); Metric(TEXT("game"),W.Game);
        Metric(TEXT("render"),W.Render); Metric(TEXT("gpu"),W.GPU);
    }
};

bool UHillsEntryTraceSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    return Super::ShouldCreateSubsystem(Outer) && Requested() && !IsRunningCommandlet();
}

void UHillsEntryTraceSubsystem::NoteSyncPackage(const FString& Package)
{
    if(!Run || Run->bFramesDone) return;
    const FName Scope=Run->ActiveScopes.IsEmpty()?FName(TEXT("outside_measured_scope")):Run->ActiveScopes.Last();
    auto& P=Run->SyncPackages.FindOrAdd(Scope).FindOrAdd(Package);
    P.Last=FPlatformTime::Seconds()-Run->Start;
    if(++P.Count==1) P.First=P.Last;
}

void UHillsEntryTraceSubsystem::Close(const TCHAR* Reason)
{
    if(SyncHandle.IsValid()) FCoreDelegates::OnSyncLoadPackage.Remove(SyncHandle);
    SyncHandle.Reset();
    if(!Run) return;
    FFields F=MakeShared<FJsonObject>();
    F->SetStringField(TEXT("reason"),Reason);
    F->SetBoolField(TEXT("full_frame_window"),Run->bFramesDone);
    Run->Emit(GetWorld(),TEXT("trip_end"),F);
    Run->FlushSync(GetWorld());
    Run.Reset();
}

void UHillsEntryTraceSubsystem::Deinitialize()
{
    Close(TEXT("game_instance_end"));
    Super::Deinitialize();
}

bool UHillsEntryTraceSubsystem::IsTickable() const
{
    return !IsTemplate() && Run && Run->Released>0 &&
        (!Run->bFramesDone || Run->MovingPawn.IsValid() || Run->RequestedDoor.IsValid());
}
TStatId UHillsEntryTraceSubsystem::GetStatId() const
{
    RETURN_QUICK_DECLARE_CYCLE_STAT(UHillsEntryTraceSubsystem,STATGROUP_Tickables);
}

void UHillsEntryTraceSubsystem::Tick(float DeltaSeconds)
{
    if(!Run || !Run->Released) return;
    auto& R=*Run;
    const double Now=FPlatformTime::Seconds();
    if(const auto* Door=R.RequestedDoor.Get())
    {
        if(Now-R.DoorRequestAt>10. || Door->GetWorld()!=R.Destination.Get()) R.RequestedDoor.Reset();
        else if(Door->IsDoorOpen()!=R.bDoorWasOpen)
        {
            FFields F=MakeShared<FJsonObject>();
            F->SetStringField(TEXT("target"),Door->GetName());
            F->SetBoolField(TEXT("open"),Door->IsDoorOpen());
            R.Emit(GetWorld(),TEXT("door_replication_observed"),F);
            R.RequestedDoor.Reset();
        }
    }
    if(const auto* Pawn=R.MovingPawn.Get())
    {
        const FVector Offset=Pawn->GetActorLocation()-R.StartPosition;
        const double Age=Now-R.InputAt;
        if(Age>1. || Pawn->GetWorld()!=R.Destination.Get()) R.MovingPawn.Reset();
        else if(FVector::DotProduct(Offset,R.Direction)>.5 && Offset.Size()<=FMath::Max(50.,Age*1800.) &&
            FVector::DotProduct(Pawn->GetVelocity(),R.Direction)>0.)
        {
            R.bMoved=true; R.MovingPawn.Reset();
            FFields F=MakeShared<FJsonObject>();
            F->SetNumberField(TEXT("delta_cm"),Offset.Size());
            F->SetStringField(TEXT("player"),Participant(Pawn->GetController()));
            R.Emit(GetWorld(),TEXT("effective_movement"),F);
        }
    }
    if(R.bFramesDone) return;
    // Wall intervals are assigned by their starting time, including a stall across either boundary.
    const double Previous=R.LastFrame;
    R.LastFrame=Now;
    if(Previous>0. && Previous<R.Released+30.)
    {
        FWindow& W=R.Windows[(Previous-R.Released)>=5.?1:0];
        W.Wall.Add(1000.*(Now-Previous));
        if(GGameThreadTime) W.Game.Add(FPlatformTime::ToMilliseconds(GGameThreadTime));
        if(!GUsingNullRHI)
        {
            if(GRenderThreadTime) W.Render.Add(FPlatformTime::ToMilliseconds(GRenderThreadTime));
            const uint32 GPUCycles=RHIGetGPUFrameCycles(0);
            if(GPUCycles) W.GPU.Add(FPlatformTime::ToMilliseconds(GPUCycles));
        }
    }
    if(!GUsingNullRHI && Now>=R.NextMemory)
    {
        R.NextMemory=Now+1.;
        FTextureMemoryStats Stats; RHIGetTextureMemoryStats(Stats);
        FFields F=MakeShared<FJsonObject>();
        F->SetNumberField(TEXT("texture_pool_bytes"),Stats.TexturePoolSize);
        F->SetNumberField(TEXT("streaming_bytes"),Stats.StreamingMemorySize);
        F->SetNumberField(TEXT("nonstreaming_bytes"),Stats.NonStreamingMemorySize);
        R.Emit(GetWorld(),TEXT("texture_memory"),F);
    }
    if(Now>=R.Released+30.)
    {
        R.bFramesDone=true;
        R.EmitWindow(GetWorld(),0); R.EmitWindow(GetWorld(),1);
        R.Emit(GetWorld(),TEXT("frame_capture_complete"));
        R.FlushSync(GetWorld());
    }
}

namespace HillsEntryTrace
{
bool Enabled(const UObject* Context) { return Observer(Context)!=nullptr; }

FGuid Id(const UObject* Context)
{
    auto* S=Observer(Context);
    return S && S->Run ? S->Run->Trip : FGuid();
}

bool Pending(const UObject* Context,const FGuid& TeamTravelId)
{
    auto* S=Observer(Context);
    return S && S->Run && !S->Run->bWorldStarted &&
        (!TeamTravelId.IsValid() || !S->Run->Team.IsValid() || S->Run->Team==TeamTravelId);
}

void Begin(const UObject* Context,const TCHAR* Reason,const FGuid& TeamTravelId)
{
    auto* S=Observer(Context);
    if(!S) return;
    if(TeamTravelId.IsValid() && S->Run && S->Run->bWorldStarted && S->Run->Team==TeamTravelId) return;
    if(S->Run && (S->Run->bWorldStarted ||
        (TeamTravelId.IsValid() && S->Run->Team.IsValid() && TeamTravelId!=S->Run->Team)))
        S->Close(TEXT("next_trip"));
    const bool bNew=!S->Run;
    if(bNew)
    {
        S->Run=MakeShared<FHillsEntryTraceRun>();
        // The sync-load delegate is process-global and cannot attribute individual PIE worlds.
        if(!GIsEditor || (Context->GetWorld() && Context->GetWorld()->WorldType==EWorldType::Game))
            S->SyncHandle=FCoreDelegates::OnSyncLoadPackage.AddUObject(S,&UHillsEntryTraceSubsystem::NoteSyncPackage);
    }
    if(TeamTravelId.IsValid()) S->Run->Team=TeamTravelId;
    Mark(Context,bNew?TEXT("trip_begin"):TEXT("trip_source"),Reason);
    if(bNew)
    {
        FFields Meta=MakeShared<FJsonObject>();
        Meta->SetNumberField(TEXT("schema"),1);
        Meta->SetBoolField(TEXT("sync_package_monitor"),S->SyncHandle.IsValid());
        Meta->SetBoolField(TEXT("null_rhi"),GUsingNullRHI);
        S->Run->Emit(Context->GetWorld(),TEXT("trace_configuration"),Meta);
    }
}

void BeforeMap(const UObject* Context,const FString& Destination)
{
    auto* S=Observer(Context);
    if(!S) return;
    if(S->Run && S->Run->bWorldStarted) S->Close(TEXT("world_travel"));
    if(!S->Run && Destination.Contains(ForestVillageMap::Name)) Begin(Context,TEXT("preload_map"));
    Mark(Context,TEXT("map_load_begin"));
}

void StartWorld(const UObject* Context)
{
    auto* S=Observer(Context);
    if(!S) return;
    UWorld* World=Context->GetWorld();
    if(!S->Run || (S->Run->bWorldStarted && S->Run->Destination!=World))
        Begin(Context,TEXT("destination_world"));
    if(S->Run->bWorldStarted) return;
    S->Run->bWorldStarted=true;
    S->Run->Destination=World;
    // A joining peer may only have a network address here. ForestArrivalResolved
    // records the authority's actual entrance once the initial snapshot arrives.
    FString Route=World->GetNetMode()==NM_Client?TEXT("awaiting_authority_route"):TEXT("chapel");
    for(const TCHAR* Option:{TEXT("VisitVillage"),TEXT("VisitLumberMill"),TEXT("VisitWitchHut"),TEXT("VisitQuarry"),TEXT("QuarryCavernReturn")})
        if(World->URL.HasOption(Option)) Route=Option;
    Mark(Context,TEXT("world_begin"),Route);
}

void Mark(const UObject* Context,FName Event,const FString& Detail)
{
    if(auto* S=Observer(Context); S && S->Run)
    {
        S->Run->UpdateScope(Event);
        FFields F=MakeShared<FJsonObject>();
        if(!Detail.IsEmpty()) F->SetStringField(TEXT("detail"),Detail);
        S->Run->Emit(Context->GetWorld(),Event,F);
    }
}

void MarkFor(const UObject* Context,const FGuid& Trip,FName Event,const FString& Detail)
{
    auto* S=Observer(Context);
    if(S && S->Run && Trip==S->Run->Trip && S->Run->Destination.Get()==Context->GetWorld())
        Mark(Context,Event,Detail);
}

void State(const UObject* Context,const TCHAR* Name,bool bReady,const APlayerController* Player)
{
    auto* S=Observer(Context);
    if(!S || !S->Run) return;
    const FName Key(Name);
    auto& Conditions=S->Run->Conditions.FindOrAdd(Player);
    if(const bool* Last=Conditions.Find(Key); Last && *Last==bReady) return;
    Conditions.Add(Key,bReady);
    FFields F=MakeShared<FJsonObject>();
    F->SetStringField(TEXT("condition"),Name);
    F->SetStringField(TEXT("player"),Participant(Player));
    F->SetBoolField(TEXT("ready"),bReady);
    S->Run->Emit(Context->GetWorld(),TEXT("condition"),F);
}

void Paths(const UObject* Context,FName Batch,const TArray<FSoftObjectPath>& Assets)
{
    auto* S=Observer(Context);
    if(!S || !S->Run) return;
    // Keep each log line under common tool truncation limits. Resolving a soft path here only looks up live objects.
    for(int32 First=0; First<Assets.Num(); First+=8)
    {
        TArray<TSharedPtr<FJsonValue>> Items;
        for(int32 I=First;I<FMath::Min(First+8,Assets.Num());++I)
        {
            FFields Item=MakeShared<FJsonObject>();
            Item->SetStringField(TEXT("path"),Assets[I].ToString());
            Item->SetBoolField(TEXT("already_resolved"),Assets[I].ResolveObject()!=nullptr);
            Items.Add(MakeShared<FJsonValueObject>(Item));
        }
        FFields F=MakeShared<FJsonObject>();
        F->SetStringField(TEXT("batch"),Batch.ToString());
        F->SetNumberField(TEXT("first"),First);
        F->SetArrayField(TEXT("items"),Items);
        S->Run->Emit(Context->GetWorld(),TEXT("resource_paths"),F);
    }
}

void InputReleased(const UObject* Context)
{
    auto* S=Observer(Context);
    if(!S || !S->Run || !S->Run->bWorldStarted || S->Run->Released>0.) return;
    S->Run->Released=FPlatformTime::Seconds();
    S->Run->LastFrame=S->Run->Released;
    Mark(Context,TEXT("input_released"));
}

void MovementInput(const APawn* Pawn,const FVector& WorldDirection,float Scale)
{
    auto* S=Observer(Pawn);
    if(!S || !S->Run || !S->Run->Released || S->Run->bMoved || !Pawn->IsLocallyControlled() ||
        FMath::IsNearlyZero(Scale) || WorldDirection.IsNearlyZero() || Pawn->IsMoveInputIgnored()) return;
    auto& R=*S->Run;
    const double Now=FPlatformTime::Seconds();
    const FVector Direction=WorldDirection.GetSafeNormal()*FMath::Sign(Scale);
    if(R.MovingPawn.Get()!=Pawn || Now-R.InputAt>1. || FVector::DotProduct(Direction,R.Direction)<-.5)
    {
        R.MovingPawn=Pawn; R.StartPosition=Pawn->GetActorLocation(); R.InputAt=Now; R.Direction=Direction;
    }
    else if(R.InputFrame==GFrameCounter)
    {
        const FVector Combined=(R.Direction+Direction).GetSafeNormal();
        if(!Combined.IsNearlyZero())R.Direction=Combined;
    }
    else R.Direction=Direction;
    R.InputFrame=GFrameCounter;
    if(!R.bObservedInput)
    {
        R.bObservedInput=true;
        Mark(Pawn,TEXT("move_input"),Participant(Pawn->GetController()));
    }
}

void DoorAttempt(const APawn* Pawn,const AActor* Target)
{
    auto* S=Observer(Pawn);
    if(!S || !S->Run || !S->Run->bWorldStarted || !Target) return;
    Mark(Pawn,TEXT("door_use_attempt"),Target->GetName());
    if(Pawn->GetNetMode()==NM_Client && Pawn->IsLocallyControlled())
        if(const auto* Door=Cast<AColdSteelDoor>(Target))
        {
            S->Run->RequestedDoor=Door;
            S->Run->bDoorWasOpen=Door->IsDoorOpen();
            S->Run->DoorRequestAt=FPlatformTime::Seconds();
        }
}

void Interaction(const UObject* Context,const APawn* Instigator,const AActor* Target,FName Action)
{
    auto* S=Observer(Context);
    if(!S || !S->Run || !S->Run->bWorldStarted || !Instigator || !Target) return;
    const FString Player=Participant(Instigator->GetController());
    if(S->Run->Interactors.Contains(Player)) return;
    S->Run->Interactors.Add(Player);
    FFields F=MakeShared<FJsonObject>();
    F->SetStringField(TEXT("player"),Player);
    F->SetStringField(TEXT("action"),Action.ToString());
    F->SetStringField(TEXT("target"),Target->GetName());
    F->SetBoolField(TEXT("authority"),Target->HasAuthority());
    F->SetBoolField(TEXT("local"),Instigator->IsLocallyControlled());
    S->Run->Emit(Context->GetWorld(),TEXT("interaction_succeeded"),F);
}
void Close(const UObject* Context,const TCHAR* Reason)
{
    if(auto* S=Observer(Context)) S->Close(Reason);
}
}
