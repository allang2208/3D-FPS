#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AuthoredDungeonLighting.h"
#include "FacilityAtmosphere.h"
#include "DungeonSharedProgress.h"
#include "AuthoredDungeonGenerator.generated.h"

struct FAuthoredDungeonBuildState;
class UCharacterMovementComponent;

/** Rigid authored modules, seeded socket assembly and reserved branch sectors. */
UCLASS()
class FPSGAME_API AAuthoredDungeonGenerator : public AActor
{
    GENERATED_BODY()
public:
    AAuthoredDungeonGenerator();
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    UPROPERTY(ReplicatedUsing=OnRep_NetworkRun) FString NetworkRunId;
    UPROPERTY(ReplicatedUsing=OnRep_NetworkRun) int32 NetworkSeed=0;
    UPROPERTY(ReplicatedUsing=OnRep_NetworkRun) FString NetworkFailure;
    UFUNCTION() void OnRep_NetworkRun();
    bool AcceptNetworkLayout(const FString& RunId, int32 Seed, const TArray<FString>& Parts);
    // Small, always-relevant progress replication is independent of bulk world snapshots.
    UPROPERTY(ReplicatedUsing=OnRep_SharedProgress) FDungeonSharedProgress SharedProgress;
    UFUNCTION() void OnRep_SharedProgress();
    TMap<FString,int32> NetworkActorCounts;
    UPROPERTY(EditAnywhere, Category="Dungeon") int32 PreviewSeed=92247;
    UPROPERTY(EditAnywhere, Category="Dungeon") bool bRandomizeOnEntry=true;
    UPROPERTY(EditAnywhere, Category="Dungeon", meta=(MultiLine=true)) FString ModuleCatalogJson;
    /** Legacy import compatibility. PreSave moves these references to ModuleAssetPaths. */
    UPROPERTY(EditAnywhere, Category="Dungeon") TArray<TObjectPtr<UObject>> ModuleAssets;
    UPROPERTY(VisibleAnywhere, Category="Dungeon") int32 GeneratedSeed=0;
    UPROPERTY(VisibleAnywhere, Category="Dungeon") FString LayoutDescription;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Dungeon") FString LayoutManifestJson;
    UFUNCTION(CallInEditor, Category="Dungeon") void GeneratePreview();
    /** On-demand CPU preparation report. Never represents GPU work or frame-time savings. */
    FString GetGenerationMetricsJson() const;
    bool IsFacilityArrivalReady() const;
    const FString* GetNetworkLayoutForTransfer() const;
    FVector RuntimeOffset() const;
    bool IsPreparationPending() const { return bWaitingNetworkLayout || BuildState.IsValid(); }
#if WITH_EDITOR
    virtual void PreSave(FObjectPreSaveContext SaveContext) override;
#endif
protected:
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
private:
    friend class UFacilitySpawnRecheckCommandlet;
    UPROPERTY() TArray<TObjectPtr<AActor>> GeneratedActors;
    UPROPERTY(Transient) TArray<TObjectPtr<UObject>> GenerationResources;
    TSharedPtr<FAuthoredDungeonBuildState, ESPMode::ThreadSafe> BuildState;
    TArray<TWeakObjectPtr<UCharacterMovementComponent>> HeldMovement;
    uint64 GenerationSerial = 0;
    FString LastGenerationMetricsJson;
    FString RequestedNetworkRunId;
    FString AcceptedNetworkRunId, PendingNetworkLayout;
    bool bWaitingNetworkLayout=false;
    // Run identities prevent a previous generation's replicated readiness authorizing a new map.
    UPROPERTY(Replicated) FString AuthorityArrivalRunId;
    UPROPERTY(Replicated) FString AuthorityCompleteRunId;
    bool RequestDungeonNavigation();
    void PumpFacilityArrival(double Deadline,bool bEncounterResourcesReady);
    void ReleaseFacilityArrivalInput();
    void PrepareAssembly();
    void PumpAssembly(bool bSynchronous);
    void FinishAssembly(bool bSynchronous);
    void RollbackAssembly();
    void CancelAssembly();
    void HoldPlayers();
    void ReleasePlayers();
    void OwnGenerated(AActor* Actor, int32 ModuleIndex);
    UObject* ResolveGenerationAsset(const FString& Path);
    void Generate(int32 Seed);
    void ClearGenerated();
    void UpdateRoomLighting();
    void StartRoomLighting();
    void ResetRoomLighting();
    TArray<FAuthoredDungeonLightModule> LightModules;
    FTimerHandle RoomLightingTimer;
    double LastLightingUpdateSeconds = 0.0;
    bool bLightingOptimizationApplied = false;
    TArray<FAuthoredDungeonRenderGroup> RenderGroups;
    FFacilityAtmosphere Atmosphere;
    int32 RoomHideCursor = 0;
    void UpdateRoomRendering(const TArray<bool>& Wanted, const FVector* Eye, double Now);
    void ResetRoomRendering();
    bool PumpGenerationResources(double Deadline, int32 MaxInFlight);
    void CancelGenerationResources();
public:
    /** Cook dependencies without eagerly loading every possible room with the map. */
    UPROPERTY(EditAnywhere, Category="Dungeon") TArray<TSoftObjectPtr<UObject>> ModuleAssetPaths;
};
