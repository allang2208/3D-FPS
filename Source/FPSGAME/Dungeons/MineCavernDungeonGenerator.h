#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MineCavernProgressionSubsystem.h"
#include "MineCavernDungeonGenerator.generated.h"

/** Lightweight world-space room node published by AMineCavernDungeonGenerator for Cold Steel Dungeon Map & War Fog. */
struct FMineCavernMapRoom
{
	int32 NodeId = INDEX_NONE;
	FString Code;
	FString DisplayName;
	FString Role; // "camp" | "small_transition" | "fixed_theme_1" | "fixed_theme_2" | "convergence_hub" | "stage_boss"
	FString BranchTag; // "Entry" | "Main" | "Left" | "Right" | "Convergence" | "Boss"
	int32 ZoneId = 0;  // 0=Entry/R10, 1=Main(R11), 2=LeftBranch, 3=RightBranch, 4=Convergence/Boss
	FBox WorldBounds = FBox(ForceInit);
	FVector InteriorCenter = FVector::ZeroVector;
	double GroundZ = 0.0;
	TArray<FVector2D> FootprintPolygon; // Oriented world-space XY corners for crisp architectural room outlines
	TArray<int32> AdjacentNodeIds;      // Undirected room-graph edges (supports multi-branch convergence graphs!)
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
 * White Cliffs Quarry Cavern — Full-Scale 3-Route Diamond Modular Dungeon Generator.
 *
 * Exploration Macro Route (starting directly at R8 Camp Back Passage Mine Portal):
 *   Entry (R8 Camp)
 *     -> SegA (2 unique warmup transitions from M1..M26)
 *     -> R10 (3-Exit Divergence Hub: Exit_Main / Exit_Left / Exit_Right)
 *     -> 3 Parallel Full-Length Branches (Main, Left, Right), each structured as:
 *          Seg1 (2..3 trans) -> ThemeA -> Seg2 (2..3 trans) -> ThemeB -> Seg3 (1..2 trans)
 *        using 20..26 unique transitions (M1..M26, 0 duplicates) and all 6 unique branch
 *        theme rooms (R11, T1..T5, 2 per branch, 0 duplicates)
 *     -> 3 Simultaneous Smooth Procedural C2 Cubic-Bezier Closing Tunnels
 *          (C2_CloseMain, C2_CloseLeft, C2_CloseRight) into Optimal 3-Way Centroid R_Conv
 *     -> Stage Boss Arena (R12 Mine Boss Forge Cathedral + 24K Gold Chest Vault)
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

	/** When true at runtime, Zone 0..4 assets & geometry are front-loaded during UTransitLoadingSubsystem's entry loading screen so entering R10 combat has ZERO streaming or NavMesh hitches. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dungeon|Performance")
	bool bFrontLoadAllZonesInLoadingScreen = true;

	/** When true (and bFrontLoadAllZonesInLoadingScreen is false), Zone 0 loads synchronously while Zones 1..4 stream lazily via FStreamableManager; also keeps client far-zone light hibernation active. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dungeon|Performance")
	bool bEnableZoneAsyncStreaming = true;

	/** When true, unpopulated placeholder theme rooms (R10/R11/R12 before monsters are wired via ConfigureThemeRoomEncounter/RegisterThemeRoomMonster) keep all iron portcullis gates OPEN for free multi-route inspection; automatically locks once monsters are configured. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Dungeon|Gates")
	bool bKeepPlaceholderThemeGatesOpen = true;

	bool ShouldKeepPlaceholderThemeGatesOpen() const { return bKeepPlaceholderThemeGatesOpen; }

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

	/** Run live Chaos Physics component-level Terrain trace audit across all generated doorway seams
	 *  (immune to raised railway rails/sleepers/plinths); returns JSON summary with per-seam metrics. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon")
	FString AuditSeamsTerrainJson() const;

	/** Run live Chaos Physics & placement audit across all spawned AMineCavernPortcullisGate instances
	 *  (verifies floor snap <= 1.5 cm, 0 closed-gate bypass holes, >= 325 cm open headroom, and Crimson/Theme lock rules). */
	UFUNCTION(BlueprintCallable, Category = "Dungeon")
	FString AuditPortcullisGatesJson() const;

	/** Report per-zone streaming partitions (Zone 0 sync entry vs Zones 1..4 async branches), asset counts,
	 *  on-disk StaticMesh MB footprint, and active light hibernation state. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon")
	FString AuditStreamingZonesJson() const;

	/** Audit all spawned abandonedOreCart events on mine rails: measures all 4 wheel-to-rail contact gaps in live Chaos. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon")
	FString AuditRailCartSeatingJson() const;

#if WITH_EDITOR
	/** Editor/commandlet-only QA helper: ensures World->FXSystem exists in headless D3D12 commandlet,
	 *  synchronously compiles + ForceSolo-prewarms spawned Niagara VFX (T4 waterfall mist/spray/crowns, T2 drips, T5 campfire),
	 *  and returns live per-emitter SimCache particle counts as JSON. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon|QA")
	FString PrewarmCavernVfxForQA(float SimSeconds = 2.8f);

	/** Restores batched (ForceSolo=false) Niagara simulation on spawned room components before saving the map. */
	UFUNCTION(BlueprintCallable, Category = "Dungeon|QA")
	void RestoreCavernVfxAfterQA();
#endif

	/** Computes safe grounded respawn transform standing directly in front of the R8 entrance camp Goddess Statue (Diana). */
	UFUNCTION(BlueprintCallable, Category = "Dungeon")
	bool GetCavernCampGoddessRespawnTransform(FTransform& OutTransform) const;

	/** Marks a player controller so their next respawn in the random dungeon occurs at the R8 Goddess Statue. */
	void MarkControllerForGoddessRespawn(AController* Controller);

	/** Called by AFPSGAMEGameMode::RestartPlayer when a player who died in the random dungeon respawns. */
	bool ConsumeCavernGoddessRespawnTransform(AController* Controller, FTransform& OutTransform);

	/** Authority-only debug/QA helper: teleports PC's pawn safely into any generated cavern room
	 *  (e.g. "T1" / "Crystal" / "蓝晶", "T2".."T5", "R8", "R10", "R11", "R_Conv", "R12", "M1".."M26")
	 *  on the current random seed, materializing its streaming zone and waking local lights immediately. */
	bool TeleportPlayerToRoom(APlayerController* PC, const FString& RoomQuery, bool bPreferCenter, FString& OutStatus);

	/** Lists room codes present in the current generated cavern layout (for debug teleport help). */
	FString GetAvailableRoomCodesSummary() const;

	virtual void Tick(float DeltaTime) override;

	/** Replicated per-room progression & gate states consumed by UMineCavernProgressionSubsystem & top-left HUD tracker. */
	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon")
	TArray<FMineCavernRoomProgressRep> ReplicatedRoomProgress;

	const TArray<FMineCavernRoomProgressRep>& GetRoomProgress() const { return ReplicatedRoomProgress; }
	TArray<FMineCavernRoomProgressRep>& GetMutableRoomProgress() { return ReplicatedRoomProgress; }

	/** Ensures Entry (incoming corridor) & Exit portcullis gates exist for RoomCode before locking room combat. */
	bool EnsureRoomCombatGatesSpawned(FName RoomCode);

	/** Read-only spatial graph consumed by FColdSteelDungeonMap & FColdSteelWorldMapData (valid once IsLayoutReady()). */
	bool IsLayoutReady() const { return GeneratedSeed != 0 && !MapRooms.IsEmpty(); }
	/** True when layout AND all frame-spread zones have finished materializing (consumed by UDungeonRoomSubsystem). */
	bool IsCavernAssemblyReady() const;
	bool HasCavernAssemblyFailed() const { return bAssemblyFailed; }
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

	TSharedPtr<struct FMineCavernStreamingState> StreamingState;
	float StreamPollAccumSec = 0.0f;
	int32 LastSolvedInputSeed = 0;
	bool bAssemblyFailed = false;
	TSet<TWeakObjectPtr<AController>> PendingGoddessRespawnControllers;

	bool IsStreamedRoomInstance() const;
	FVector GetCavernInstanceOffset() const;

	void SpawnSolvedLayout(int32 Seed, bool bEditorPreview);
	void StepLoadingScreenPreparation();
	void MaterializeSingleTunnel(int32 ZoneId, int32 TunIdx, bool bEditorPreview);
	void MaterializeSingleRoom(int32 ZoneId, int32 RoomIdx, bool bEditorPreview);
	void MaterializeZoneGates(int32 ZoneId, bool bEditorPreview);
	void MaterializeZone(int32 ZoneId, bool bEditorPreview);
	void RequestAsyncZoneLoad(int32 ZoneId);
	void UpdateZoneStreamingAndLights();
	void CheckBridgeChasmFalls();
	void UpdateT3SkylightWeatherVFX();
	void RefreshActiveZoneNavMeshBounds();
	void UpdateNavMeshBounds(const FBox& CombinedBounds);
};
