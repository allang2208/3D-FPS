#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/StreamableManager.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "HedgeMazeCampController.generated.h"

class AVoxelBuildWorld;
class AColdSteelCampfire;
class UStaticMeshComponent;

/**
 * Fixed, non-destructible interactive camp station (Workbench / Campfire) registered as a
 * SceneStation on the Hedge Maze Camp's transient AVoxelBuildWorld.
 * Supports full single-player, listen-server, client, and dedicated-server interaction
 * without touching or polluting player home construction saves.
 */
UCLASS()
class FPSGAME_API AHedgeMazeCampStation : public AVoxelBuildPrefabActor
{
	GENERATED_BODY()

public:
	AHedgeMazeCampStation();

	virtual bool IsSceneStation() const override { return true; }
	virtual bool IsSceneStationAvailable() const override { return !IsFalling() && !PrefabId().IsNone(); }
	virtual void OnRep_Owner() override;
	virtual void OnRep_Configuration() override;

	/** Re-registers this fixed station on its owning AVoxelBuildWorld (safe on both authority & clients). */
	void SyncStationRegistration();

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
};

/**
 * Network-addressable central Goddess Statue actor for the Hedge Maze Entry Camp.
 * Rolls a fresh statue from Content/ColdSteelData/shrines.json on every dungeon entry (Authority),
 * replicates RunId + Seed to all clients so every peer loads the identical statue & blessing,
 * and binds into UDungeonRunSubsystem::BindExternalDungeonShrine for full [E] blessing interaction.
 */
UCLASS()
class FPSGAME_API AHedgeMazeShrineActor : public AActor
{
	GENERATED_BODY()

public:
	AHedgeMazeShrineActor();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	void InitializeAuthoritative(FGuid InRunId, int32 InSeed, const FVector& InFaceTarget, double InStatueScale);

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> ShrineRoot;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> StatueMesh;

	UPROPERTY(ReplicatedUsing = OnRep_ShrineIdentity)
	FGuid RunId;

	UPROPERTY(ReplicatedUsing = OnRep_ShrineIdentity)
	int32 ShrineSeed = 0;

	UPROPERTY(Replicated)
	FVector FaceTarget = FVector(-920.0, 0.0, 0.0);

	UPROPERTY(Replicated)
	double StatueScale = 1.0;

	UFUNCTION()
	void OnRep_ShrineIdentity();

	void BeginLoadAndBind();
	void FinishBindShrine();

	TSharedPtr<FStreamableHandle> MeshLoadHandle;
	bool bBound = false;
};

/**
 * Entry Camp Orchestrator for the Hedge Maze Dungeon (/Game/GameMaps/Design/L_HedgeMaze_Subject).
 * Placed directly in the level with authored anchors for:
 *   1. Central Random Goddess Statue (rolled fresh from shrines.json every entry + pedestal)
 *   2. Interactive Workbench inside Tent 1 (via transient read-only AVoxelBuildWorld SceneStation)
 *   3. Interactive Campfire next to the shrine (via transient SceneStation + AColdSteelCampfire with initial burning fuel)
 */
UCLASS()
class FPSGAME_API AHedgeMazeCampController : public AActor
{
	GENERATED_BODY()

public:
	AHedgeMazeCampController();

	/** Top of the central weathered stone dais where the Goddess pedestal & random statue sit. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	FVector ShrineAnchorLocation = FVector(0.0, 0.0, 34.0);

	/** World position the random Goddess Statue faces (arrival clearing / campfire). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	FVector ShrineFaceTarget = FVector(-920.0, 0.0, 3.0);

	/** Uniform scale applied to the rolled Goddess Statue mesh. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	double ShrineStatueScale = 1.0;

	/** World location & rotation of the interactive Workbench inside Workshop Tent 1. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	FVector WorkbenchAnchorLocation = FVector(-147.0, 847.7, 10.4);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	FRotator WorkbenchAnchorRotation = FRotator(0.0, -102.0, 0.0);

	/** World location & rotation of the interactive Campfire beside the central shrine. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	FVector CampfireAnchorLocation = FVector(-460.0, -240.0, 2.0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	FRotator CampfireAnchorRotation = FRotator(0.0, 25.0, 0.0);

	/** Starting burn fuel (seconds) so the entry camp fire greets explorers warm and lit. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Camp")
	double InitialCampfireFuelSeconds = 3600.0;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> PedestalMesh;

	UPROPERTY(Transient)
	TObjectPtr<AHedgeMazeShrineActor> SpawnedShrine;

	UPROPERTY(Transient)
	TObjectPtr<AVoxelBuildWorld> CampBuildWorld;

	UPROPERTY(Transient)
	TObjectPtr<AHedgeMazeCampStation> WorkbenchStation;

	UPROPERTY(Transient)
	TObjectPtr<AHedgeMazeCampStation> CampfireStation;

	UPROPERTY(Transient)
	TObjectPtr<AColdSteelCampfire> CampfireActor;

	void SpawnCampStationsAuthority();
	void SeatPedestal();
};
