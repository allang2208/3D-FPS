#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Info.h"
#include "Subsystems/WorldSubsystem.h"
#include "DungeonRoomSubsystem.generated.h"

class AColdSteelPlayerState;
class AAuthoredDungeonGenerator;
class AMineCavernDungeonGenerator;
class ULevelStreamingDynamic;
class USceneComponent;
class APostProcessVolume;
class UPostProcessComponent;
class UAudioComponent;
enum class EDungeonRoomReadiness : uint8 { Loading, Arrival, Complete, Failed };

/** The persistent hub publishes the shared instance name; participating clients stream that level. */
UCLASS()
class FPSGAME_API ADungeonRoomState : public AInfo
{
    GENERATED_BODY()
public:
    ADungeonRoomState();
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    UPROPERTY(ReplicatedUsing=OnRep_Instance) FGuid Instance;
    UFUNCTION() void OnRep_Instance();
};

/** A room is one network world. Moving between hub and dungeon never replaces that world. */
UCLASS()
class FPSGAME_API UDungeonRoomSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    static UDungeonRoomSubsystem* Get(const UWorld* World);
    static bool Supports(const UWorld* World);
    /** True when World is the Temperate Hills / Forest Village map hosting streamed Quarry Cavern (L_QuarryCavern_Subject). */
    static bool IsMineCavernHost(const UWorld* World);
    /** Full package path of the dungeon hosted by World (Facility for DayNight_Lighting, Quarry Cavern for L_ForestPathVillage). */
    static FString HostedDungeonMapPackage(const UWorld* World);
    /** Short map name of the dungeon hosted by World (e.g. L_Dungeon_Randomized / L_QuarryCavern_Subject). */
    static FString HostedDungeonMapName(const UWorld* World);
    /** Localized label of the host region for return / cancel notices. */
    static FString HostReturnLabel(const UWorld* World);
    static bool IsDungeonPawn(const APawn* Pawn);
    static bool IsDungeonActor(const AActor* Actor);
    static FVector DungeonOffset() { return FVector(200000,0,50000); }
    static FString LogicalMap(const AActor* Actor);
    /** Qualify generated event targets by instance; a late RPC cannot open a new run's same-named door. */
    static FString SceneActorKey(const AActor* Actor);
    virtual void Tick(float DeltaTime) override;
    virtual TStatId GetStatId() const override;
    virtual bool IsTickable() const override;
    virtual void Deinitialize() override;

    bool HasOccupants() const;
    bool HasPendingEntry() const { return !Pending.IsEmpty(); }
    bool HasInstance() const;
    bool QueueEntry(const TArray<AColdSteelPlayerState*>& Players,FString& Reason);
    bool ReturnPlayer(AColdSteelPlayerState* Player,AActor* Portal,bool Confirm,FString& Reason);
    void AcknowledgeEntry(AColdSteelPlayerState* Player,FGuid Token,FGuid Instance,APawn* Pawn,bool bCompletePreload);
    void FinishClientLoading(AColdSteelPlayerState* Player,FGuid Token,FGuid Instance,bool bSucceeded);
    void CancelEntry(AColdSteelPlayerState* Player,FGuid Token);
    void ApplyInstance(ADungeonRoomState* State);
    bool LocalAssemblyReady(FGuid Instance) const;
    EDungeonRoomReadiness LocalReadiness(FGuid Instance) const;
    ULevel* ReadyDungeonLevel() const;
    bool FindSpawn(bool Dungeon,APawn* Pawn,FTransform& Out) const;
    void RefreshPresentation();

private:
    friend class UColdSteelDungeonFogCheckCommandlet;
    struct FEntry
    {
        TWeakObjectPtr<AColdSteelPlayerState> Player;
        TWeakObjectPtr<APawn> Pawn;
        FGuid Token;
        double Started=0.;
        bool Ready=false;
        bool bCompletePreload=false;
    };
    struct FAdmittedPlayer
    {
        FGuid Token;
        FTransform LastWalkable;
        bool bReturnRequested=false;
    };
    UPROPERTY(Transient) TObjectPtr<ADungeonRoomState> RoomState;
    UPROPERTY(Transient) TObjectPtr<ULevelStreamingDynamic> Streaming;
    TArray<TWeakObjectPtr<ULevelStreamingDynamic>> Retiring;
    TArray<FEntry> Pending;
    TMap<TWeakObjectPtr<AColdSteelPlayerState>,FTransform> ReturnPositions;
    TMap<TWeakObjectPtr<AColdSteelPlayerState>,FAdmittedPlayer> Admitted;
    mutable TWeakObjectPtr<AAuthoredDungeonGenerator> CachedGenerator;
    mutable TWeakObjectPtr<AMineCavernDungeonGenerator> CachedMineGenerator;
    TArray<FBox> ArrivalCells;
    FString InventoryRunId;
    FGuid LoadedInstance;
    float Accumulator=0.f;
    bool bLoadFailed=false;
    double RetireRetryAt=0.;
    bool MovePlayer(AColdSteelPlayerState* Player,const FTransform& Destination);
    bool MoveToHub(AColdSteelPlayerState* Player);
    void RecoverFailedPlayers(bool bInstanceFailed);
    void CacheArrivalCells(const class UDungeonRunSubsystem& Run);
    void FinishEntry(int32 Index,const FString& Reason);
    void ReleaseInstance();
    AAuthoredDungeonGenerator* Generator() const;
    AMineCavernDungeonGenerator* MineGenerator() const;

    struct FEnvironmentComponent { TWeakObjectPtr<USceneComponent> Component; bool Hidden=false; bool Dungeon=false; bool Suppressed=false; };
    struct FEnvironmentVolume { TWeakObjectPtr<APostProcessVolume> Volume; bool Enabled=true; bool Dungeon=false; bool Suppressed=false; };
    struct FEnvironmentPostProcess { TWeakObjectPtr<UPostProcessComponent> Component; bool Enabled=true; bool Dungeon=false; bool Suppressed=false; };
    struct FEnvironmentAudio { TWeakObjectPtr<UAudioComponent> Component; float Volume=1.f; bool Dungeon=false; bool Suppressed=false; };
    TArray<FEnvironmentComponent> EnvironmentComponents;
    TArray<FEnvironmentVolume> EnvironmentVolumes;
    TArray<FEnvironmentPostProcess> EnvironmentPostProcess;
    TArray<FEnvironmentAudio> EnvironmentAudio;
    TSet<TWeakObjectPtr<AActor>> EnvironmentActors;
    bool bPresentationDungeon=false;
    bool bPresentationInitialized=false;
    double NextEnvironmentScan=0.;
    void UpdateEnvironment(bool Dungeon);
    void RestoreEnvironment();
};
