#pragma once

#include "CoreMinimal.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Actor.h"
#include "../Building/VoxelBuildPrefabActor.h"
#include "MineCavernCampStation.generated.h"

class AVoxelBuildWorld;
class AColdSteelCampfire;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Replicated fixed scene-station wrapper for White Cliffs Quarry Cavern R8 Entrance Camp:
 *  - Workbench (PrefabId = workbench_table, opens identical UColdSteelWorkbenchWidget)
 *  - Campfire  (PrefabId = campfire, attaches AColdSteelCampfire -> identical UColdSteelCampfirePanel)
 *
 * Backed by a transient AVoxelBuildWorld (SetTransientDungeonMode(true)) so it NEVER touches
 * persistent player building saves or campfire disk journals while preserving full Standalone,
 * Listen Server, Client, and Dedicated Server crafting & campfire cooking parity.
 */
UCLASS()
class FPSGAME_API AMineCavernCampStation : public AVoxelBuildPrefabActor
{
	GENERATED_BODY()

public:
	AMineCavernCampStation();

	virtual bool IsSceneStation() const override { return true; }
	virtual bool IsSceneStationAvailable() const override;

	/** Configures this scene station on Authority as a normal crafting workbench. */
	void InitializeCampWorkbench(AVoxelBuildWorld* InBuildWorld, UStaticMesh* InWorkbenchMesh);

	/** Configures this scene station on Authority as a shared interactive campfire (spawns & attaches AColdSteelCampfire). */
	void InitializeCampCampfire(AVoxelBuildWorld* InBuildWorld, double InitialFuelSeconds = 300.0);

	virtual void OnRep_Owner() override;
	virtual void OnRep_Configuration() override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	void SyncStationRegistration();
	void ApplyCampfireHostVisualPolicy();
};

/** Atomic replicated identity for R8 camp Goddess Statue so clients & late-joiners never observe partial unpacks. */
USTRUCT()
struct FMineCampShrineIdentity
{
	GENERATED_BODY()

	UPROPERTY()
	FGuid RunId;

	UPROPERTY()
	int32 ShrineSeed = 0;

	UPROPERTY()
	FVector_NetQuantize FaceTarget = FVector::ZeroVector;

	UPROPERTY()
	float StatueScale = 1.12f;
};

/**
 * Replicated dynamic Goddess Statue for White Cliffs Quarry Cavern R8 Entrance Camp.
 * Authority rolls a fresh RunId & ShrineSeed from Content/ColdSteelData/shrines.json on EVERY dungeon entry
 * and replicates them atomically to all clients & late-joiners; each side loads the chosen statue mesh,
 * seats its base flush onto the stone pedestal top, faces the plaza avenue, and binds to UDungeonRunSubsystem.
 */
UCLASS()
class FPSGAME_API AMineCavernCampShrineActor : public AActor
{
	GENERATED_BODY()

public:
	AMineCavernCampShrineActor();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	void InitializeAuthoritative(FGuid InRunId, int32 InSeed, const FVector& InFaceTarget, double InStatueScale = 1.12);

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> ShrineRoot = nullptr;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> StatueMesh = nullptr;

	UPROPERTY(ReplicatedUsing = OnRep_ShrineIdentity)
	FMineCampShrineIdentity Identity;

	UFUNCTION()
	void OnRep_ShrineIdentity();

	void BeginLoadAndBind();
	void FinishBindShrine();

	TSharedPtr<FStreamableHandle> MeshLoadHandle;
	bool bBound = false;
};
