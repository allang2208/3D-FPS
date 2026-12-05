#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MineCavernDungeonGenerator.generated.h"

/** Lightweight world-space room node published by AMineCavernDungeonGenerator for Cold Steel Dungeon Map & War Fog. */
struct FMineCavernMapRoom
{
	int32 NodeId = INDEX_NONE;
	FString Code;
	FString DisplayName;
	FString Role; // "camp" | "split" | "small_transition" | "fixed_theme_1" | "fixed_theme_2" | "stage_boss"
	FBox WorldBounds = FBox(ForceInit);
	FVector InteriorCenter = FVector::ZeroVector;
	double GroundZ = 0.0;
	TArray<FVector2D> FootprintPolygon; // Oriented world-space XY corners for crisp architectural room outlines
	TArray<int32> AdjacentNodeIds;      // Undirected room-graph edges (supports linear & future branching routes!)
};

/** Lightweight curved subterranean corridor descriptor published for War Fog footprints & smooth map rendering. */
struct FMineCavernMapTunnel
{
	int32 TunnelId = INDEX_NONE;
	int32 FromNodeId = INDEX_NONE;
	int32 ToNodeId = INDEX_NONE;
	double HalfWidthCm = 260.0;
	TArray<FVector> CenterlinePoints;   // Ordered world-space points along the Cubic Bezier / module centerline
	TArray<FBox> SegmentBoxes;          // Tight overlapping world-space AABBs along the curved tunnel for fog tracking
};

/**
 * White Cliffs Quarry Cavern — Seeded Curved-Corridor Modular Dungeon Generator.
 *
 * Exploration Macro Route (starting at R9 Split Room South Exit):
 *   Entry (R8 Camp + R9 Split)
 *     -> Segment A (2..3 unique small transition rooms from M1..M8)
 *     -> Fixed Theme Room 1 (R10 Mine Room 01 — Turntable Hall)
 *     -> Segment B (2..3 unique small transition rooms from M1..M8)
 *     -> Fixed Theme Room 2 (random pick from FixedTheme2Pool — R11 Mine Room 02 + future 2B)
 *     -> Segment C (1..2 unique small transition rooms from M1..M8)
 *     -> Stage Boss Arena (R12 Mine Boss Forge Cathedral + 24K Gold Chest Vault)
 *
 * Connected by continuous Cubic Bezier USplineMeshComponent curved & sloped subterranean
 * rock tunnels (min horizontal radius >= 5.5 m, max slope <= 10 deg) with universal portal
 * socket collars sealing every room-to-tunnel seam. Publishes neutral Event & Combat Anchors
 * in LayoutManifestJson for Phase 2 random-event integration.
 */
UCLASS()
class FPSGAME_API AMineCavernDungeonGenerator : public AActor
{
	GENERATED_BODY()

public:
	AMineCavernDungeonGenerator();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Replicated authoritative dungeon seed (clients rebuild deterministically on receipt). */
	UPROPERTY(ReplicatedUsing = OnRep_NetworkSeed, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon")
	int32 NetworkSeed = 0;

	UFUNCTION()
	void OnRep_NetworkSeed();

	/** Deterministic seed used in Editor Preview and when bRandomizeOnEntry is false. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dungeon")
	int32 PreviewSeed = 48219;

	/** When true, authority rolls a fresh random seed on BeginPlay for every expedition run. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dungeon")
	bool bRandomizeOnEntry = true;

	/** Path relative to ProjectContentDir pointing to mine_cavern_catalog.json. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dungeon")
	FString CatalogRelativePath = TEXT("ColdSteelData/mine_cavern_catalog.json");

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon")
	int32 GeneratedSeed = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon")
	FString LayoutDescription;

	/** Full world-space layout manifest including all placed rooms, curved tunnel Bezier curves,
	 *  and transformed neutral Event & Combat Anchors (E_Center, E_FlankA/B, E_High, E_SpawnA/B/C, etc.). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon")
	FString LayoutManifestJson;

	/** Rebuild the dungeon inside the Editor using PreviewSeed. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Dungeon")
	void GeneratePreview();

	/** Rebuild the dungeon using an explicit Seed (callable from Editor Python / Blueprint). */
	UFUNCTION(BlueprintCallable, Category = "Dungeon")
	bool GenerateWithSeed(int32 Seed);

	/** Destroy all generated room and curved-tunnel actors owned by this generator. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Dungeon")
	void ClearGenerated();

	/** Stress-test the 3D OBB backtracking curved-corridor layout solver across [StartSeed .. StartSeed+Count-1]
	 *  without spawning actors; always returns a JSON summary string with pass/fail counts and metrics. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon")
	FString VerifySeedsBatchJson(int32 StartSeed, int32 Count);

	/** Read-only spatial graph consumed by FColdSteelDungeonMap & FColdSteelWorldMapData (valid once IsLayoutReady()). */
	bool IsLayoutReady() const { return GeneratedSeed != 0 && !MapRooms.IsEmpty(); }
	FString GetMapRunId() const { return GeneratedSeed != 0 ? FString::Printf(TEXT("MineSeed_%d"), GeneratedSeed) : FString(); }
	FVector GetMapEntryPosition() const { return MapEntryPosition; }
	const TArray<FMineCavernMapRoom>& GetMapRooms() const { return MapRooms; }
	const TArray<FMineCavernMapTunnel>& GetMapTunnels() const { return MapTunnels; }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	UPROPERTY()
	TArray<TObjectPtr<AActor>> GeneratedActors;

	FVector MapEntryPosition = FVector(1200.0, -150.0, 0.0);
	TArray<FMineCavernMapRoom> MapRooms;
	TArray<FMineCavernMapTunnel> MapTunnels;

	void SpawnSolvedLayout(int32 Seed, bool bEditorPreview);
	void UpdateNavMeshBounds(const FBox& CombinedBounds);
};
