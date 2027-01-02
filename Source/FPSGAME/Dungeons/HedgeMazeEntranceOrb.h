#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/SoftObjectPath.h"
#include "HedgeMazeEntranceOrb.generated.h"

class UPointLightComponent;
class USphereComponent;
class UStaticMeshComponent;
struct FStreamableHandle;

/**
 * Overworld Hedge Maze dungeon entrance placed in L_ForestPathVillage (East Plains clearing).
 *
 * V3 Photorealistic Abyssal Singularity visuals (client-only, skipped on Dedicated Servers, 0 CPU tick):
 *  1. SingularityCoreMesh     - boiling-WPO abyssal dark-violet event horizon + 2-depth parallax photosphere
 *  2. CoronaFlaresMesh        - alpha-blended tattered dark-ether storm vapor corona + skewed accretion disk
 *  3. GravitationalLensMesh   - real UE5 IndexOfRefraction gravitational lensing distortion shell
 *  4. DarkEtherSwirlMesh      - 8 wide ruffled billowing dark-violet smoky spiral tendrils + glowing plasma crests
 *  5. EnergyFilamentsMesh     - 10 jagged crackling electric-violet arcane lightning filaments racing inward
 *  6. GroundSiphonMesh        - swirling meadow-to-orb mist updraft funnel + 6 rising mist strands
 *  7. ConvergingSparksMesh    - 220 velocity-stretched GPU-WPO helical inward sparks & violet cinders
 *  + Shadowless Unitless violet practical point light (ue5-lighting-workflow compliant)
 *
 * Gameplay (server + client):
 *  - Replicated, always-relevant actor tagged "HedgeMaze.Entrance"
 *  - Query+Physics interaction sphere so players aim & press [E] within 4.8 m to open the
 *    ColdSteel Expedition screen for L_HedgeMaze_Subject.
 */
UCLASS()
class FPSGAME_API AHedgeMazeEntranceOrb : public AActor
{
	GENERATED_BODY()

public:
	AHedgeMazeEntranceOrb();

	/** Relative vertical height of the orb center above the terrain surface (cm). */
	static constexpr float OrbCenterZCm = 205.0f;
	/** Interaction / blocking collision sphere radius around orb center (cm). */
	static constexpr float InteractSphereRadiusCm = 126.0f;
	/** Actor tag used by ColdSteelWorldInteraction, ExpeditionController & TeamTravel. */
	static const FName EntranceTag;

	/** Adds all client-side mesh, texture, and material paths to an async preload batch. */
	static void AddAssetPaths(TArray<FSoftObjectPath>& Out);

	/** Authority helper: spawns a single idempotent AHedgeMazeEntranceOrb snapped to live ground Z. */
	static AHedgeMazeEntranceOrb* EnsureSpawnedInForestVillage(UWorld* World, const FVector2D& WorldXY, double GroundZHint);

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	bool ShouldCreateClientVisuals() const;
	void RequestAndApplyVisualAssets();
	void ApplyLoadedVisualAssets();

	UPROPERTY(VisibleAnywhere, Category = "HedgeMaze|Entrance")
	TObjectPtr<USceneComponent> SceneRoot;

	UPROPERTY(VisibleAnywhere, Category = "HedgeMaze|Entrance")
	TObjectPtr<USphereComponent> InteractSphere;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SingularityCoreMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> CoronaFlaresMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> GravitationalLensMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> DarkEtherSwirlMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> EnergyFilamentsMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> GroundSiphonMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> ConvergingSparksMesh;

	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> OrbLight;

	TSharedPtr<FStreamableHandle> VisualLoadHandle;
};
