#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MineCavernDungeonGenerator.h"
#include "MineCavernPortcullisGate.h"
#include "HedgeMazeDungeonGenerator.generated.h"

class AColdSteelFountain;
class ADungeonRandomEventNode;
class AMineCavernPortcullisGate;
class APlayerController;
class UHierarchicalInstancedStaticMeshComponent;
class UNiagaraComponent;
class UPointLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInterface;

/** Role of a planned encounter/event lockable portcullis gate mounted on a Hedge Maze room doorway. */
UENUM(BlueprintType)
enum class EHedgeMazeGateRole : uint8
{
	None             = 0,
	ThemeEntry       = 1, // Theme room incoming doorway (Entry-Only when locked so co-op teammates can enter)
	ThemeExit        = 2, // Theme room outgoing doorway (BlockAll when locked until cleared)
	BossEntry        = 3, // Boss arena incoming doorway (Entry-Only when locked)
	BossVaultLock    = 4, // Boss -> Treasure Vault reward gate (starts LOCKED CLOSED until Boss defeated)
	EventAmbushEntry = 5, // Transition room event ambush incoming / cross-route doorway (Entry-Only when locked)
	EventAmbushExit  = 6  // Transition room event ambush outgoing doorway (Crimson/Combat BlockAll when locked)
};

/** Planned doorway gate socket for a generated Hedge Maze room (supports pre-spawn & on-demand event locking). */
USTRUCT(BlueprintType)
struct FHedgeMazeRoomGateSocket
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	FName RoomCode = NAME_None;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	int32 PortalIndex = INDEX_NONE;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	int32 CorridorId = INDEX_NONE;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	EHedgeMazeGateRole GateRole = EHedgeMazeGateRole::None;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	bool bIsEntrySide = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	bool bIsCrossRoute = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	bool bInitiallyLocked = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	FVector WorldLocation = FVector::ZeroVector;

	/** Gate Actor Yaw: Local +X points INTO room for Entry-Only gates; OUT into corridor for Exit gates (seal light faces room). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	double GateYawDeg = 0.0;

	/** Actor 3D scale for AMineCavernPortcullisGate (1,1,1 for ground-rising Vine-Arch gates & exact underground crypt throats). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	FVector GateScale = FVector::OneVector;

	/** True for outdoor HedgeMaze portals (ground-rising Gothic iron portcullis fused inside Vine Arch);
	 *  false for underground Hidden Passage crypt throats (standard 3-tier telescoping mine gate frame). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|Gates")
	bool bGroundRisingStyle = false;
};

/** Placement descriptor for HedgeMaze Exclusive Event #1: Hidden Passage (carved outward from a random Left/Right outer transition room). */
USTRUCT(BlueprintType)
struct FHedgeMazeHiddenPassagePlacement
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	bool bValid = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	int32 HostRoomNodeId = INDEX_NONE;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FName HostRoomCode = NAME_None;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FString HostBranchTag;

	/** Outer lane index: 0 = Left (-Y outward), 2 = Right (+Y outward). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	int32 LaneIndex = -1;

	/** Starting grid column of the 2-cell (640 cm) carved outer wall portal [DoorX0, DoorX0+1]. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	int32 DoorX0 = 0;

	/** Perimeter room cell Y immediately inside the carved doorway (Rect.Y0 for Left, Rect.Y1-1 for Right). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	int32 EdgeCellY = 0;

	/** World location of the Stone Sentinel Portal root (inner face center of the carved outer hedge wall at Z=0). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector PortalWorldLocation = FVector::ZeroVector;

	/** World yaw (deg) whose Local +X extends outward perpendicular to the main road (-90 deg Left, +90 deg Right). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	double OutwardYawDeg = 0.0;

	/** World center of Enclosed Underground Dungeon Room 1 / Basic Reward Anteroom (Z = -360 cm). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector Room01WorldCenter = FVector::ZeroVector;

	/** World anchor of Room 1's Basic Reward Offering Pedestal (player may claim & turn back safely). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector Room01PedestalWorldLocation = FVector::ZeroVector;

	/** World anchor of the Boss Arena Entrance Forged-Iron Portcullis Gate (AMineCavernPortcullisGate, starts OPEN). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector BossEntryGateWorldLocation = FVector::ZeroVector;

	/** World center of the 40.8 x 38.4 m Hidden Boss Cathedral Arena (Z = -360 cm). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector BossArenaWorldCenter = FVector::ZeroVector;

	/** World anchor of the Locked Boss -> Treasure Vault Forged-Iron Portcullis Gate (starts LOCKED CLOSED). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector VaultIronGateWorldLocation = FVector::ZeroVector;

	/** World center of the 16.8 x 14.4 m Hidden Treasure Vault behind the iron portcullis gate (Z = -360 cm). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector VaultWorldCenter = FVector::ZeroVector;

	/** World anchor of the Treasure Vault Boss Reward Chest Plinth top (Z = -280 cm). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FVector VaultChestPlinthWorldLocation = FVector::ZeroVector;
};

/**
 * Hedge Maze — Modular 320cm Orthogonal Grid, 3-Route Interconnected Braided Dungeon Generator.
 *
 * Macro Route (docked directly onto L_HedgeMaze_Subject T1 North Exit at X=4660, Y=0):
 *   Camp00 (Existing Entry Camp)
 *     -> T1 (Existing 1 Warmup Transition Room)
 *     -> Hub_Split (8x8 Divergence Courtyard: 3 Exits -> Left / Center / Right)
 *     -> 3 Parallel Interconnected Routes (Left / Center / Right), each structured as:
 *          Seg1 (2..3 varied >=4x4 transition rooms)
 *            -> ThemeA (unique large 7x6..8x8 theme room)
 *            -> Seg2 (2..3 varied >=4x4 transition rooms)
 *            -> ThemeB (unique large 7x6..8x8 theme room)
 *            -> Seg3 (1..2 varied >=4x4 transition rooms)
 *        + 3..5 Cross-Route Orthogonal Connectors bridging Left<->Center & Center<->Right!
 *     -> Hub_Conv (8x8 Convergence Courtyard)
 *     -> Boss Arena (10x10 Open Gothic Courtyard)
 *     -> Treasure Vault (6x6 Reward Room behind Boss Arena)
 *
 * Uses batched UHierarchicalInstancedStaticMeshComponent (HISM) pools for ultra-fast (<15 ms)
 * deterministic generation, low draw calls, full multiplayer NetworkSeed replication, dedicated-server
 * decorative stripping, and direct Cold Steel Dungeon Map / War Fog publishing.
 */
UCLASS()
class FPSGAME_API AHedgeMazeDungeonGenerator : public AActor
{
	GENERATED_BODY()

public:
	AHedgeMazeDungeonGenerator();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Tick(float DeltaTime) override;

	/** Replicated authoritative dungeon seed (clients deterministically rebuild identical layout). */
	UPROPERTY(ReplicatedUsing = OnRep_NetworkSeed, VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze")
	int32 NetworkSeed = 0;

	UFUNCTION()
	void OnRep_NetworkSeed();

	/** Deterministic seed used in Editor Preview and when bRandomizeOnEntry is false. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze")
	int32 PreviewSeed = 73109;

	/** When true, authority rolls a fresh random seed on BeginPlay for each run. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze")
	bool bRandomizeOnEntry = true;

	/** Path relative to ProjectContentDir pointing to hedgemaze_catalog.json. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze")
	FString CatalogRelativePath = TEXT("ColdSteelData/hedgemaze_catalog.json");

	/** World origin where the procedural Hub_Split docks onto T1's North Exit Stub (X=4660, Y=0, Z=0). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze")
	FVector DockWorldOrigin = FVector(4660.0, 0.0, 0.0);

	/** Hard minimum corridor separation between any two distinct rooms in 320 cm grid cells (clamped >= 3 = 9.6 m, zero back-to-back rooms). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Corridors", meta = (ClampMin = "3", ClampMax = "6"))
	int32 MinCorridorCells = 3;

	/** Maximum target straight intra-lane corridor length in 320 cm grid cells (keeps corridors crisp and never overly long). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Corridors", meta = (ClampMin = "3", ClampMax = "6"))
	int32 MaxStraightCorridorCells = 4;

	/** When true, authority pre-spawns replicated iron portcullis gates on all Theme Rooms, Boss Arena, and event-flagged Transition Rooms. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "HedgeMaze|Gates")
	bool bPreSpawnPlannedGates = true;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze")
	int32 GeneratedSeed = 0;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze")
	FString LayoutDescription;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze")
	FString LayoutManifestJson;

	/** Rebuild the Hedge Maze in Editor using PreviewSeed. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "HedgeMaze")
	void GeneratePreview();

	/** Deterministically rebuild the full 3-route Hedge Maze using an explicit Seed. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze")
	bool GenerateWithSeed(int32 Seed);

	/** Clear all generated HISM instances, portcullis gates, lights, and map graph state. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "HedgeMaze")
	void ClearGenerated();

	/** Stress-test the 3-route braided orthogonal layout solver across [StartSeed .. StartSeed+Count-1]
	 *  without spawning meshes; verifies 0 overlaps, mandatory >=3-cell corridors between every room, and complete gate coverage. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze")
	FString VerifySeedsBatchJson(int32 StartSeed, int32 Count);

	// ── Authoritative Encounter & Event Access-Control Gate API (事件刷怪关门系统) ──

	/** Ensures every doorway of RoomCode (entry, exit & cross-route flanks) has a live replicated AMineCavernPortcullisGate. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|Gates")
	bool EnsureRoomEncounterGatesSpawned(FName RoomCode);

	/** Authoritatively seals all doorways of RoomCode for an active combat/event encounter (Entry/Cross-Route stay Entry-Only for co-op teammates!). */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|Gates")
	bool LockRoomForEncounter(FName RoomCode, bool bUseCrimsonSeal = false, bool bInstant = false);

	/** Authoritatively unlocks and raises all portcullis gates of RoomCode once the encounter/event is cleared. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|Gates")
	bool UnlockRoomAfterEncounter(FName RoomCode, bool bInstant = false);

	/** Returns true while RoomCode is actively sealed by an encounter/event lock (replicated to clients). */
	UFUNCTION(BlueprintPure, Category = "HedgeMaze|Gates")
	bool IsRoomEncounterLocked(FName RoomCode) const { return HasAuthority() ? LockedEncounterRooms.Contains(RoomCode) : RepLockedEncounterRooms.Contains(RoomCode); }

	/** Returns all planned doorway gate sockets for RoomCode (for event spawners & encounter controllers). */
	UFUNCTION(BlueprintPure, Category = "HedgeMaze|Gates")
	TArray<FHedgeMazeRoomGateSocket> GetRoomGateSockets(FName RoomCode) const;

	/** Returns JSON audit of room spacing, corridor lengths, and doorway-to-gate seal coverage for QA. */
	UFUNCTION(BlueprintCallable, Category = "HedgeMaze|Gates")
	FString AuditLayoutAndGatesJson() const;

	// ── HedgeMaze Exclusive Event #1: Hidden Passage (隐藏通道) ──

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMaze|HiddenPassage")
	FHedgeMazeHiddenPassagePlacement ActiveHiddenPassage;

	/** Teleports PC cleanly in front of the active Stone Sentinel Portal facing inward (for debug & direct arrival). */
	bool TeleportPlayerToHiddenPassage(APlayerController* PC, FString& OutStatus) const;

	/** Teleports PC cleanly into the courtyard hosting the active Crimson Event 「游荡的观者 (wanderingWatcher)」. */
	bool TeleportPlayerToWanderingWatcher(APlayerController* PC, FString& OutStatus) const;

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|Events")
	ADungeonRandomEventNode* GetWanderingWatcherNode() const { return SpawnedWanderingWatcherNode.Get(); }

	/** Teleports PC cleanly into the courtyard hosting HedgeMaze Gold Event #7 「诡异的幽光枯树 (eerieGlowDeadTree)」. */
	bool TeleportPlayerToEerieGlowDeadTree(APlayerController* PC, FString& OutStatus) const;

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|Events")
	ADungeonRandomEventNode* GetEerieGlowDeadTreeNode() const { return SpawnedEerieGlowDeadTreeNode.Get(); }

	/** Teleports PC cleanly into the courtyard hosting HedgeMaze Gold Event #8 「幽灵蔷薇 (ghostRose)」. */
	bool TeleportPlayerToGhostRose(APlayerController* PC, FString& OutStatus) const;

	UFUNCTION(BlueprintPure, Category = "HedgeMaze|Events")
	ADungeonRandomEventNode* GetGhostRoseNode() const { return SpawnedGhostRoseNode.Get(); }

	// ── MineCavern-Parity Debug/QA Dynamic Teleport & Gate Helpers (works on ANY random seed!) ──

	/** Authority-only helper: teleports PC's pawn safely into any generated Hedge Maze room on the current seed
	 *  (supports T1..T6, Ossuary/月光骸骨庭院, Camp, Warmup, HubSplit, HubConv, Boss, Vault, or any transition code). */
	bool TeleportPlayerToRoom(APlayerController* PC, const FString& RoomQuery, bool bPreferCenter, FString& OutStatus);

	/** Lists current seed's randomized theme-to-branch node assignment & available teleport targets. */
	FString GetAvailableRoomCodesSummary() const;

	/** Authority-only debug helper: opens all spawned iron portcullis gates inside the Hedge Maze. */
	int32 UnlockAllGatesForDebug();

	// ── Cold Steel Dungeon Map & War Fog Data Interface (shared struct format with MineCavern) ──
	bool IsMapLayoutReady() const { return bLayoutReady && MapRooms.Num() > 0; }
	const FString& GetMapRunId() const { return MapRunId; }
	const TArray<FMineCavernMapRoom>& GetMapRooms() const { return MapRooms; }
	const TArray<TWeakObjectPtr<class AHedgeWhisperStele>>& GetWhisperSteles() const { return WhisperSteles; }
	const TArray<FMineCavernMapTunnel>& GetMapTunnels() const { return MapCorridors; }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	static constexpr double GridUnitCm = 320.0;
	static constexpr double WallHeightCm = 960.0;
	static constexpr double WallThicknessCm = 160.0;

	struct FGridRect
	{
		int32 X0 = 0;
		int32 Y0 = 0;
		int32 X1 = 0; // exclusive
		int32 Y1 = 0; // exclusive
		int32 Width() const { return X1 - X0; }
		int32 Height() const { return Y1 - Y0; }
		bool Contains(int32 X, int32 Y) const { return X >= X0 && X < X1 && Y >= Y0 && Y < Y1; }
		bool Overlaps(const FGridRect& Other, int32 Margin = 0) const
		{
			return (X0 - Margin) < Other.X1 && (X1 + Margin) > Other.X0
				&& (Y0 - Margin) < Other.Y1 && (Y1 + Margin) > Other.Y0;
		}
	};

	struct FMazeRoom
	{
		int32 NodeId = INDEX_NONE;
		FString Code;
		FString ThemeId;    // Canonical theme identifier (e.g. "HM_Theme_Ossuary") for theme nodes
		FString DisplayName;
		FString Role;       // "camp" | "small_transition" | "divergence_hub" | "fixed_theme_1" | "fixed_theme_2" | "convergence_hub" | "stage_boss" | "treasure_vault"
		FString BranchTag;  // "Entry" | "Left" | "Center" | "Right" | "Convergence" | "Boss" | "Vault"
		FString Centerpiece;
		int32 LaneIndex = -1; // -1=Spine, 0=Left, 1=Center, 2=Right
		int32 SegOrder = 0;   // 0=Seg1, 1=ThemeA, 2=Seg2, 3=ThemeB, 4=Seg3
		bool bBuiltByGenerator = true;
		bool bEventAmbushRoom = false; // Designated event/combat lockable room (pre-spawns gates)
		bool bCrimsonEventSeal = false;
		FGridRect Rect;
		TArray<int32> AdjacentNodeIds;
	};

	struct FMazePortal
	{
		int32 RoomNodeId = INDEX_NONE;
		int32 OtherRoomNodeId = INDEX_NONE;
		int32 CorridorId = INDEX_NONE;
		FVector WorldCenter = FVector::ZeroVector;
		FVector2D OutwardNormal = FVector2D(1.0, 0.0); // pointing from room into corridor
		bool bIsRoomEntry = false;
		bool bCrossRoute = false;
		bool bShortcutGate = false;
		EHedgeMazeGateRole PlannedGateRole = EHedgeMazeGateRole::None;
		bool bInitiallyLocked = false;
	};

	struct FMazeCorridor
	{
		int32 CorridorId = INDEX_NONE;
		int32 FromNodeId = INDEX_NONE;
		int32 ToNodeId = INDEX_NONE;
		bool bCrossRoute = false;
		bool bShortcutGate = false;
		int32 LengthCells = 0; // Linear length in 320cm cells (Cells.Num() / 2)
		TArray<FIntPoint> Cells;
		TArray<FVector> CenterlinePoints;
		TArray<FBox> SegmentBoxes;
	};

	struct FThemeSpec
	{
		FString Code;       // Canonical MineCavern-parity short code ("T1" .. "T6")
		FString Id;
		FString DisplayName;
		FIntPoint Cells = FIntPoint(8, 6);
		FString Centerpiece = TEXT("obelisk");
	};

	struct FSolvedLayout
	{
		int32 Seed = 0;
		bool bValid = false;
		FString ErrorReason;
		TArray<FMazeRoom> Rooms;
		TArray<FMazeCorridor> Corridors;
		TArray<FMazePortal> Portals;
		TMap<FIntPoint, int32> CellOwner; // >=0: Room index in Rooms; <=-2: -(CorridorIndex + 2)
		int32 CrossRouteLinkCount = 0;
		int32 LeftBranchCount = 0;
		int32 CenterBranchCount = 0;
		int32 RightBranchCount = 0;
		int32 OverlapCount = 0;
		int32 MinRoomGapCells = INT32_MAX;
		int32 MinCorridorLenCells = INT32_MAX;
		int32 MaxStraightCorridorLenCells = 0;
		int32 MaxAnyCorridorLenCells = 0;
		int32 MaxLaneEndDeltaX = 0;
		int32 PlannedGateSocketCount = 0;
		int32 PreSpawnGateCount = 0;
		bool bAllReachable = false;
		FHedgeMazeHiddenPassagePlacement HiddenPassage;
	};

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> GeneratorRoot;

	UPROPERTY(Transient)
	TMap<FName, TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> HismPools;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UPointLightComponent>> ManagedSconceLights;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UNiagaraComponent>> ManagedFireVfx;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> ManagedFlameVolumes;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> SpringWater;

	UPROPERTY(Transient)
	TArray<TWeakObjectPtr<AMineCavernPortcullisGate>> SpawnedGateActors;

	UPROPERTY(Transient)
	TWeakObjectPtr<AColdSteelFountain> SpawnedBossFountain;

    UPROPERTY(Transient)
    TArray<TWeakObjectPtr<class AHedgeThornBell>> ThornBells;

    UPROPERTY(Transient)
    TArray<TWeakObjectPtr<class AHedgeWhisperStele>> WhisperSteles;

	UPROPERTY(Transient)
	TWeakObjectPtr<ADungeonRandomEventNode> SpawnedHiddenPassageNode;

	UPROPERTY(Transient)
	TWeakObjectPtr<ADungeonRandomEventNode> SpawnedWanderingWatcherNode;

	FName ActiveWanderingWatcherRoomCode = NAME_None;
	FVector ActiveWanderingWatcherSpawnLoc = FVector::ZeroVector;

	UPROPERTY(Transient)
	TWeakObjectPtr<ADungeonRandomEventNode> SpawnedEerieGlowDeadTreeNode;

	FName ActiveEerieGlowDeadTreeRoomCode = NAME_None;
	FVector ActiveEerieGlowDeadTreeSpawnLoc = FVector::ZeroVector;

	UPROPERTY(Transient)
	TWeakObjectPtr<ADungeonRandomEventNode> SpawnedGhostRoseNode;

	FName ActiveGhostRoseRoomCode = NAME_None;
	FVector ActiveGhostRoseSpawnLoc = FVector::ZeroVector;

	TMap<FName, TArray<FHedgeMazeRoomGateSocket>> RoomGateSockets;
	TMap<FName, TArray<TWeakObjectPtr<AMineCavernPortcullisGate>>> RoomSpawnedGates;
	TSet<FName> LockedEncounterRooms;

	/** Replicated snapshot of LockedEncounterRooms so remote clients display encounter-lock HUD objectives accurately. */
	UPROPERTY(Replicated)
	TArray<FName> RepLockedEncounterRooms;

	void SyncReplicatedLockedRooms();

	TArray<FMineCavernMapRoom> MapRooms;
	TArray<FMineCavernMapTunnel> MapCorridors;
	TMap<FString, FString> RoomThemeIdByCode; // Canonical code ("T1"..) -> ThemeId ("HM_Theme_Ossuary"..)
	FString MapRunId;
	int32 GenerationSerial = 0;
	bool bLayoutReady = false;
	float LightHibernationAccum = 0.0f;
	// Private to the maze's foliage and soil. No state is replicated by this layer.
	UPROPERTY(Transient)
	TObjectPtr<class UMaterialParameterCollection> GardenLightParameters;
	TWeakObjectPtr<class AFPSWeatherManager> GardenWeather;
	double NextGardenWeatherSearch = 0.;
	float LastGardenHour = -1.f;
	void UpdateGardenHour();

	// Cached catalog values
	TArray<FIntPoint> CatalogTransitionSizes;
	TArray<FThemeSpec> CatalogThemes;
	TMap<FString, FString> CatalogMeshPaths;
	TSharedPtr<class FJsonObject> CatalogLeafLitter;
	TMap<FString, FString> CatalogMaterialPaths;
	bool bCatalogLoaded = false;

	bool EnsureCatalogLoaded();
	bool SolveLayout(int32 Seed, FSolvedLayout& OutLayout) const;
	bool BuildGeometryFromLayout(const FSolvedLayout& Layout);
	void BuildGatesFromLayout(const FSolvedLayout& Layout);
	void BuildHiddenPassageEventFromLayout(const FSolvedLayout& Layout);
	void BuildWanderingWatcherEventFromLayout(const FSolvedLayout& Layout);
	void BuildEerieGlowDeadTreeEventFromLayout(const FSolvedLayout& Layout);
	void BuildGhostRoseEventFromLayout(const FSolvedLayout& Layout);
	AMineCavernPortcullisGate* SpawnGateForSocket(const FHedgeMazeRoomGateSocket& Socket, bool bForceLocked, bool bUseCrimsonSeal);
	void PublishMapData(const FSolvedLayout& Layout);
	void UpdateClientLightHibernation();

	UHierarchicalInstancedStaticMeshComponent* GetOrCreateHism(
		FName PoolKey,
		const FString& MeshCatalogKey,
		bool bHasCollision,
		bool bCastShadow,
		bool bDecorativeClientOnly,
		float MaxDrawDistance,
		const FString& MaterialOverrideKey = FString());

	FVector GridPointToWorld(double GX, double GY, double Z = 0.0) const;
	FVector GridCellCenterWorld(int32 GX, int32 GY, double Z = 0.0) const;
};
