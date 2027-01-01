#pragma once

#include "CoreMinimal.h"
#include "Engine/BlendableInterface.h"
#include "GameFramework/Actor.h"
#include "UObject/SoftObjectPath.h"
#include "PlanarMarketSanctum.generated.h"

class ASceneTestPortal;
class UDecalComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class UPostProcessComponent;
struct FStreamableHandle;

/**
 * Chapel Basement Planar Market Grand Sanctum ("星穹大圣殿" V3.9c).
 *
 * Multiplayer & Dedicated-Server Architecture:
 *  - Assembled deterministically on every peer (Standalone / Host / Client / Dedicated Server)
 *    at ChapelFloor - (0, 0, 6000 cm) with zero actor replication traffic for the 294 static
 *    architectural instances (26 UInstancedStaticMeshComponents, 0 CPU Tick).
 *  - Dedicated Servers build ONLY blocking collision ISMs and skip all visual-only overhead
 *    meshes (domes, vaults, chandeliers, drop chains, wall lanterns), lights, contact-AO decals,
 *    and underground post-process / fog isolation.
 *  - Implements IBlendableInterface (matching ABuildingDaylight's proven unbounded containment
 *    pattern at Priority=120) so real in-game players at Z = -60 m receive stable subterranean
 *    cinematic exposure + Lumen Hit-Lighting mirror reflections regardless of outdoor day/night,
 *    while client-only local-camera fog isolation prevents L_ForestVillage's Z=-38 m ValleyMist
 *    from blanketing the subterranean hall.
 *  - Two bidirectional server-authoritative ASceneTestPortal actors (bReplicates=true,
 *    bAlwaysRelevant=true) connect the bottom of the Village Chapel Option A crypt stairwell
 *    to the Sanctum's South Grand Arrival Terrace seamlessly for SP & Co-op.
 */
UCLASS()
class FPSGAME_API APlanarMarketSanctum : public AActor, public IBlendableInterface
{
	GENERATED_BODY()

public:
	APlanarMarketSanctum();

	/** Vertical burial depth below the Village Chapel floor datum (cm). */
	static constexpr double UndergroundDepthCm = 6000.0;

	/** Real-time toggle CVar fps.PlanarMarket.Enable (default 1). */
	static bool IsEnabled();

	/** Adds all Sanctum static meshes (and client-only decals/portal VFX) to an async preload batch. */
	static void AddAssetPaths(TArray<FSoftObjectPath>& Out, bool bBlockingOnly = false);

	/** Synchronously completes Sanctum collision assembly on this peer before local teleportation into Z=-60m. */
	static void EnsureBlockingCollisionReady(UWorld* World);

	/**
	 * Deterministic per-peer assembly entry invoked by ATemperateHillsWorld::AssembleChapelParts.
	 * Spawns/reuses the local static Sanctum at ChapelFloor - (0,0,6000) and (on authority)
	 * installs the bidirectional Chapel Crypt <-> Sanctum local teleport portals.
	 */
	static APlanarMarketSanctum* EnsureAssembledForChapel(
		UWorld* World,
		const FVector& ChapelFloor,
		const FQuat& ChapelOrientation,
		double ChapelScale,
		double ChapelSiteYaw);

	/** Headless D3D12 verification / editor preview entry (synchronously loads & builds full visual hall). */
	UFUNCTION(BlueprintCallable, Category = "PlanarMarket")
	void AssembleForPreview();

	/** Active subterranean exposure, filmic contrast & Lumen mirror reflection blendable (Priority=120). */
	virtual void OverrideBlendableSettings(FSceneView& View, float Weight) const override;

	/** World location where arriving players stand on the South Grand Terrace facing North (-Y). */
	FVector GetSanctumArrivalLocation() const { return GetActorLocation() + FVector(0.0, -230.0, 395.0); }
	FRotator GetSanctumArrivalRotation() const { return FRotator(0.0, -90.0, 0.0); }

protected:
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	bool IsDedicatedServerInstance() const;
	bool IsPointInsideSanctumLocal(const FVector& LocalPos) const;
	void BeginAssembly(bool bSyncLoad);
	void BuildStaticInstances(bool bSyncFallback);
	void BuildClientLightingAndPostProcess();
	void BuildClientContactDecals(bool bSyncFallback);
	void BuildClientChapelCryptLights(const FVector& ChapelFloor, const FQuat& ChapelOrientation, double ChapelScale);
	void UpdateClientFogIsolation();
	void RestoreSuppressedFog();
	void EnsureBidirectionalPortalsAuthority(
		const FVector& ChapelFloor,
		const FQuat& ChapelOrientation,
		double ChapelScale,
		double ChapelSiteYaw);

	UPROPERTY(VisibleAnywhere, Category = "PlanarMarket")
	TObjectPtr<USceneComponent> SceneRoot;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> MeshGroups;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UPointLightComponent>> HallLights;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UDecalComponent>> ColumnDecals;

	UPROPERTY(Transient)
	TObjectPtr<UPostProcessComponent> UndergroundPostProcess;

	UPROPERTY(Transient)
	TWeakObjectPtr<ASceneTestPortal> CryptToSanctumPortal;

	UPROPERTY(Transient)
	TWeakObjectPtr<ASceneTestPortal> SanctumToCryptPortal;

	TMap<TWeakObjectPtr<UExponentialHeightFogComponent>, bool> SuppressedFogVisibility;
	FTimerHandle FogIsolationTimer;
	bool bFogSuppressedForLocalCamera = false;

	TSharedPtr<FStreamableHandle> AssetLoadHandle;
	bool bAssembled = false;
	bool bClientChapelLightsBuilt = false;
};
