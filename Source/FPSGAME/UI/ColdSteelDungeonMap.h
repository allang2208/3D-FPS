#pragma once

#include "CoreMinimal.h"

class AMineCavernDungeonGenerator;
class AHedgeMazeDungeonGenerator;
class APawn;
class APlayerController;
class UDungeonRunSubsystem;
struct FMineCavernMapRoom;
struct FMineCavernMapTunnel;

/** gamedev-inspired 3-state room exploration visibility: Hidden (war fog) -> Scouted (adjacent / event reveal) -> Visited. */
enum class EDungeonMapNodeVisibility : uint8
{
    Hidden = 0,
    Scouted = 1,
    Visited = 2,
};

struct FColdSteelDungeonPatch
{
    FBox2D Bounds;
    int32 Footprint;
    bool bPassage;
    double GroundZ = 0.;
};

struct FColdSteelDungeonLabel
{
    FVector2D Point;
    FString Text;
    int32 RampNode = INDEX_NONE;
    TOptional<int32> Destination;
    int32 RoomNode = INDEX_NONE;
};

struct FColdSteelDungeonRoomNode
{
    int32 NodeId = INDEX_NONE;
    FString Code;
    FString DisplayName;
    FString Role; // "camp" | "split" | "small_transition" | "fixed_theme_1" | "fixed_theme_2" | "stage_boss" | "facility"
    int32 Floor = 0;
    FBox WorldBounds = FBox(ForceInit);
    FVector InteriorCenter = FVector::ZeroVector;
    TArray<FVector2D> FootprintPolygon;
    TArray<int32> AdjacentNodeIds;
    TArray<FVector> ExtraBakeSeeds;
    EDungeonMapNodeVisibility Visibility = EDungeonMapNodeVisibility::Hidden;
    bool bScoutedByEvent = false;
};

struct FColdSteelDungeonTunnelPath
{
    int32 TunnelId = INDEX_NONE;
    int32 FromNodeId = INDEX_NONE;
    int32 ToNodeId = INDEX_NONE;
    int32 Floor = 0;
    double HalfWidthCm = 260.;
    TArray<FVector2D> CenterlineXY;
    TArray<FVector> CenterlinePts;
};

/** Exact Marching-Squares world-space contour polyline for a newly scouted room (used for animated golden contour pulse). */
struct FMineScoutContourLoop
{
    int32 NodeId = INDEX_NONE;
    int32 Hop = 1;
    bool bClosed = true;
    TArray<FVector2D> WorldPoints;
};

/** Transient metadata recording the most recent map-exploration scout reveal for golden pulse animation & auto-framing. */
struct FColdSteelDungeonScoutPulse
{
    uint32 Serial = 0;
    int32 OriginNodeId = INDEX_NONE;
    FVector2D OriginXY = FVector2D::ZeroVector;
    int32 NewlyScoutedCount = 0;
    TMap<int32, int32> NodeHops;             // Pulsed room NodeId -> BFS hop distance (>= 1)
    TSet<int32> NewlyRevealedNodes;          // Rooms that transitioned Hidden -> Scouted in THIS pulse (hidden until ripple hits)
    TSet<int32> UpgradedFromAdjacentNodes;   // Rooms that were ice-blue adjacent-scouted and upgraded to gold in THIS pulse
    TMap<int32, double> NodeCenterDistCm;    // Pulsed room NodeId -> radial distance from OriginXY to room walkable centroid
    TMap<int32, double> NodeMinDistCm;       // Pulsed room NodeId -> radial distance from OriginXY to nearest room point
    TMap<int32, double> NodeMaxDistCm;       // Pulsed room NodeId -> radial distance from OriginXY to farthest room point
    double MaxWaveRadiusCm = 2800.0;         // Radial world distance for primary discovery ripple to sweep past all pulsed rooms
    TArray<int32> HighlightTunnels;          // Connecting tunnel indices leading into/between pulsed rooms
    FBox2D HighlightBounds = FBox2D(ForceInit);
};

struct FColdSteelDungeonMapFloor
{
    FBox2D Bounds = FBox2D(ForceInit);
    TArray<FColdSteelDungeonPatch> Patches;
    TMap<FIntPoint, TArray<int32>> Tiles;
    TArray<FColdSteelDungeonLabel> Labels;
    void ForEachVisiblePatch(const FBox2D& View,TFunctionRef<void(const FColdSteelDungeonPatch&)> Draw) const;
};

/** Owned by the local player's menu and updated even when the M map is closed. */
struct FColdSteelDungeonMap
{
    /** Maintain this local player's current run even while the map is closed or the player is in the hub. */
    bool Update(APlayerController* Player);
    bool IsKnown(FVector2D Point, int32 Floor) const;
    bool MarkerGround(APawn& Viewer,FVector2D Point,int32 Floor,FVector& Position) const;
    bool IsLandmarkKnown(FVector Position, int32 Floor, bool bAllowScoutedRoom = false) const;
    int32 LandmarkFloor(FVector Position) const;
    static FString FloorName(int32 Floor);

    /** Reveal 1..6 layers beyond the visited rooms' adjacent frontier. Returns newly scouted count. */
    int32 RevealNodesByDepth(int32 Depth);
    bool IsMineCavern() const { return bMineCavernMode; }
    bool IsHedgeMaze() const { return bHedgeMazeMode; }
    const FString& ActiveRunId() const { return RunId; }
    int32 ActiveRoomNodeId() const { return CurrentRoomNodeId; }
    int32 VisitedRoomCount() const;
    int32 ScoutedOrVisitedRoomCount() const;
    int32 TotalRoomCount() const { return RoomNodes.Num(); }
    const TMap<int32, FColdSteelDungeonRoomNode>& GetRoomNodes() const { return RoomNodes; }
    const TArray<FColdSteelDungeonTunnelPath>& GetTunnelPaths() const { return TunnelPaths; }
    EDungeonMapNodeVisibility GetRoomVisibility(int32 NodeId) const;
    int32 FindRoomNodeAt(FVector Position) const;

    /** Physics-sampled high-resolution walkable-area silhouette & SDF contour rasterizer for Mine Cavern.
     *  When PrePulseMask is supplied, hides NewlyRevealedNodes and renders UpgradedFromAdjacentNodes in pre-pulse ice-blue
     *  so the expanding golden discovery ripple can unveil newly scouted rooms progressively from near to far! */
    bool BuildMineSilhouettePixels(
        UWorld* World,
        FBox2D& OutBounds,
        int32& OutTexW,
        int32& OutTexH,
        TArray<FColor>& OutPixels,
        const FColdSteelDungeonScoutPulse* PrePulseMask = nullptr);
    /** Builds dedicated golden contour + interior wash textures and exact Marching-Squares contour polylines for ActiveScoutPulse rooms. */
    bool BuildMineScoutPulseOverlay(
        UWorld* World,
        FBox2D& OutBounds,
        int32& OutTexW,
        int32& OutTexH,
        TArray<FColor>& OutContourPixels,
        TArray<FColor>& OutFillPixels,
        TArray<FMineScoutContourLoop>& OutLoops);
    bool GetRoomWalkableBounds(int32 NodeId, FBox2D& OutBounds, FVector2D& OutCentroid) const;
    int32 GetMineWalkableCellCount() const { return MineGrid.WalkableCount; }
    int32 GetMineRevealedCellCount() const { return MineGrid.RevealedCount; }
    int32 GetMineBakedRoomCount() const { return MineGrid.BakedRooms.Num(); }
    int32 GetMineBakedTunnelCount() const { return MineGrid.BakedTunnels.Num(); }
    void DebugBindHedgeMazeAndReveal(AHedgeMazeDungeonGenerator& HedgeGen, bool bRevealAllRooms);

    TArray<int32> DiscoveredFloors;
    TMap<int32, FColdSteelDungeonMapFloor> Layers;
    int32 PlayerFloor = 0;
    FString PlayerArea;
    uint32 Revision = 0;
    uint32 LayoutSerial = 0;
    FColdSteelDungeonScoutPulse ActiveScoutPulse;

private:
    friend class UColdSteelDungeonFogCheckCommandlet;
    struct FFootprint
    {
        FBox Box;
        int32 Node, Floor;
        double GroundZ;
        bool bPassage, bFallback;
        FName ModuleTag;
    };
    struct FRamp
    {
        double MiddleZ;
        int32 Lower, Upper;
        TArray<FVector> Path;
        TArray<double> Distance;
        double HalfWidth;
        void SetPath(const TArray<FVector>& Anchors,FVector Low,FVector High);
        double Project(FVector At,double& Along) const;
    };

    TWeakObjectPtr<UDungeonRunSubsystem> Source;
    TWeakObjectPtr<AMineCavernDungeonGenerator> MineSource;
    TWeakObjectPtr<AHedgeMazeDungeonGenerator> HedgeMazeSource;
    TWeakObjectPtr<APlayerController> Owner;
    TWeakObjectPtr<APawn> SamplingPawn;
    TWeakObjectPtr<ULevel> BoundLevel;
    FString RunId;
    bool bMineCavernMode = false;
    bool bHedgeMazeMode = false;
    int32 CurrentRoomNodeId = INDEX_NONE;
    TMap<int32, FColdSteelDungeonRoomNode> RoomNodes;
    TArray<FColdSteelDungeonTunnelPath> TunnelPaths;
    TArray<FFootprint> Footprints;
    TMap<FIntPoint, TArray<int32>> SpatialBins;
    TMap<int32, FRamp> Ramps;
    struct FDeckAnchor { FVector Point; int32 Floor; };
    TMap<int32,TArray<FDeckAnchor>> DeckAnchors;
    int32 LastFootprint = INDEX_NONE;
    FVector LastSample = FVector(UE_DOUBLE_BIG_NUMBER);
    double RetryBlockedAt = DBL_MAX;
    void Bind(UDungeonRunSubsystem& Run);
    void BindMineCavern(AMineCavernDungeonGenerator& MineGen);
    void BindHedgeMaze(AHedgeMazeDungeonGenerator& HedgeGen);
    void BindProceduralGraph(ULevel* Level, const FString& InRunId, const TArray<FMineCavernMapRoom>& InRooms, const TArray<FMineCavernMapTunnel>& InTunnels, const TCHAR* TagPrefix);
    void ResetExploration();
    void PauseSampling();
    void Record(APawn& Pawn);
    int32 FindFootprint(FVector At,const UPrimitiveComponent* Support=nullptr) const;
    int32 FloorFor(int32 Footprint, FVector At,const UPrimitiveComponent* Support=nullptr) const;
    void RecordGround(APawn& Pawn,FVector At,const UPrimitiveComponent* Support);
    bool MarkRoomNodeVisited(int32 NodeId);
    bool MarkRoomNodeScoutedByClue(int32 NodeId);
    struct FMineRoomWalkStats
    {
        FBox2D Bounds = FBox2D(ForceInit);
        FVector2D SumXY = FVector2D::ZeroVector;
        int32 Count = 0;
    };
    struct FMineWalkableGrid
    {
        bool bInitialized = false;
        FBox2D Bounds = FBox2D(ForceInit);
        double CellSize = 40.0;
        int32 W = 0; // Columns along +Y (East)
        int32 H = 0; // Rows along -X (North -> South)
        TArray<uint8> Walkable;   // 1 = confirmed walkable cavern/tunnel floor
        TArray<uint8> Revealed;   // 1 = directly seen by player War Fog LOS
        TArray<float> FloorZ;     // Exact floor Z in cm
        TArray<int16> OwnerNode;  // >=0 Room NodeId, <0 Tunnel (-(1+TunnelId)), INT16_MIN unset
        TSet<int32> BakedRooms;
        TSet<int32> BakedTunnels;
        TMap<int32, FMineRoomWalkStats> RoomStats;
        int32 ProcessedCrumbs = 0;
        int32 WalkableCount = 0;
        int32 RevealedCount = 0;
        bool IsCellRevealed(FVector2D XY) const;
    };
    FMineWalkableGrid MineGrid;
    TArray<FVector> MineVisitCrumbs;
    void InitMineWalkableGrid();
    bool BakeMineRoomWalkable(UWorld* World, const FColdSteelDungeonRoomNode& Room, const FCollisionQueryParams& Query);
    bool BakeMineTunnelWalkable(UWorld* World, const FColdSteelDungeonTunnelPath& Tunnel, const FCollisionQueryParams& Query);
    bool RevealMineCrumbs(UWorld* World, const FCollisionQueryParams& Query, bool bReprocessAll);
    TWeakObjectPtr<const UPrimitiveComponent> LastSupport;
    bool Reveal(FIntPoint Tile, int32 Footprint, int32 Floor, const FBox2D& Rect, double GroundZ=UE_DOUBLE_BIG_NUMBER);
};
