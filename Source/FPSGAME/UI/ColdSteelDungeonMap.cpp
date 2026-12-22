#include "ColdSteelDungeonMap.h"
#include "../Dungeons/DungeonRunSubsystem.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../Dungeons/DungeonRandomEventNode.h"
#include "../Dungeons/MineCavernDungeonGenerator.h"
#include "../Dungeons/MineCavernPortcullisGate.h"
#include "../Dungeons/HedgeMazeDungeonGenerator.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "Algo/Reverse.h"
#include "Components/ShapeComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

namespace
{
    constexpr double TileSize = 200.;
    constexpr double BinSize = 1600.;

    FIntPoint Grid(FVector2D P, double Size)
    {
        return {FMath::FloorToInt32(P.X / Size), FMath::FloorToInt32(P.Y / Size)};
    }

    int32 DeckOffset(double Z, double Base)
    {
        const int32 Offset=FDungeonRunNode::FloorAtElevation(Z,Base);
        // Some authored decks have a full storey of clearance but are less than half
        // the 540 cm module spacing (e.g. the 240 cm gallery in the generator hall).
        if (Offset==0 && FMath::Abs(Z-Base)>=200.) return Z>Base?1:-1;
        return Offset;
    }

    bool IsAuthoredDeckSupport(const UPrimitiveComponent* Component)
    {
        const auto* Mesh=Cast<UStaticMeshComponent>(Component);
        if (!Mesh || !Mesh->GetStaticMesh()) return false;
        const FString Name=Mesh->GetStaticMesh()->GetName();
        return Name.EndsWith(TEXT("_Platforms")) || Name.EndsWith(TEXT("_BridgeDecks")) ||
            Name.EndsWith(TEXT("_GalleryDeck")) || Name.EndsWith(TEXT("_Stairs"));
    }

    bool IsAboveSameDeck(const APawn& Pawn,const UPrimitiveComponent& Support,FVector At,const FBox2D& Rect)
    {
        const FVector2D Points[]={Rect.GetCenter(),Rect.Min,Rect.Max,
            {Rect.Min.X,Rect.Max.Y},{Rect.Max.X,Rect.Min.Y}};
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(DungeonMapDeck),false,&Pawn);
        for (FVector2D XY : Points)
        {
            FHitResult Hit;
            const FVector Top(XY,At.Z+30.),Bottom(XY,At.Z-35.);
            if (!Pawn.GetWorld()->LineTraceSingleByChannel(Hit,Top,Bottom,ECC_Pawn,Query) ||
                Hit.GetComponent()!=&Support || Hit.ImpactNormal.Z<.65) return false;
        }
        return true;
    }

    /**
     * Fixed War-Fog LOS & Barrier Check (fixes 3 legacy defects while preserving 100% closed-door integrity):
     *  1) Never runs OverlapBlockingTest(Start, FullTileExtent) — standing near a wall/pillar/prop behind
     *     the player no longer blinds all 8 surrounding tiles!
     *  2) Ignores APawn actors (monsters & teammates) so combat entities never blind map exploration, while
     *     still testing both ECC_Visibility & ECC_Pawn against closed doors, gates & rock walls.
     *  3) Tests 5 rays from player torso to Rect center + all 4 inset corners (0.5 cm inset): by convexity,
     *     any straight door/wall plane crossing Rect at any yaw places at least one corner on the far side and
     *     blocks the ray cleanly; sloped mine corridors follow target Z smoothly so 10-deg ramps never self-occlude.
     */
    bool IsPatchClear(const APawn& Pawn, FVector Feet, const FBox2D& Rect, double TargetGroundZ, bool bAllowSlopeFollow, TArrayView<const AActor* const> IgnoredPawns)
    {
        const UWorld* World = Pawn.GetWorld();
        if (!World) return false;
        const double HalfHeight = FMath::Max(12., double(Pawn.GetSimpleCollisionHalfHeight()));
        const FVector Start(Feet.X, Feet.Y, Feet.Z + HalfHeight);

        double EndZ = Start.Z;
        if (bAllowSlopeFollow && FMath::IsFinite(TargetGroundZ))
        {
            EndZ = FMath::Clamp(TargetGroundZ + HalfHeight, Start.Z - 135., Start.Z + 135.);
        }

        FCollisionQueryParams Query(SCENE_QUERY_STAT(DungeonMapReveal), false, &Pawn);
        for (const AActor* Other : IgnoredPawns)
        {
            Query.AddIgnoredActor(Other);
        }

        const FVector2D Size = Rect.GetSize();
        const double PadX = FMath::Min(0.5, Size.X * 0.15);
        const double PadY = FMath::Min(0.5, Size.Y * 0.15);
        const FVector2D MinP(Rect.Min.X + PadX, Rect.Min.Y + PadY);
        const FVector2D MaxP(Rect.Max.X - PadX, Rect.Max.Y - PadY);
        const FVector2D Targets[5] = {
            Rect.GetCenter(),
            MinP,
            MaxP,
            FVector2D(MinP.X, MaxP.Y),
            FVector2D(MaxP.X, MinP.Y)
        };

        for (ECollisionChannel Channel : {ECC_Visibility, ECC_Pawn})
        {
            for (const FVector2D& XY : Targets)
            {
                const FVector End(XY.X, XY.Y, EndZ);
                if (FVector::DistSquared(Start, End) <= 1.0) continue;
                if (World->LineTraceTestByChannel(Start, End, Channel, Query))
                {
                    return false;
                }
            }
        }
        return true;
    }

    AMineCavernDungeonGenerator* FindReadyMineCavernGenerator(const UWorld* World, const APawn* Viewer = nullptr)
    {
        if (!World) return nullptr;
        const FString MapName = Viewer ? UDungeonRoomSubsystem::LogicalMap(Viewer) : UGameplayStatics::GetCurrentLevelName(World, true);
        if (MapName != TEXT("L_QuarryCavern_Subject")) return nullptr;
        for (TActorIterator<AMineCavernDungeonGenerator> It(const_cast<UWorld*>(World)); It; ++It)
        {
            if (IsValid(*It) && It->IsLayoutReady())
            {
                return *It;
            }
        }
        return nullptr;
    }

    AHedgeMazeDungeonGenerator* FindReadyHedgeMazeGenerator(const UWorld* World, const APawn* Viewer = nullptr)
    {
        if (!World) return nullptr;
        const FString MapName = Viewer ? UDungeonRoomSubsystem::LogicalMap(Viewer) : UGameplayStatics::GetCurrentLevelName(World, true);
        if (MapName != TEXT("L_HedgeMaze_Subject")) return nullptr;
        for (TActorIterator<AHedgeMazeDungeonGenerator> It(const_cast<UWorld*>(World)); It; ++It)
        {
            if (IsValid(*It) && It->IsMapLayoutReady())
            {
                return *It;
            }
        }
        return nullptr;
    }
}

void FColdSteelDungeonMap::FRamp::SetPath(const TArray<FVector>& Anchors,FVector Low,FVector High)
{
    if (Anchors.Num()<2) return;
    const bool bReverse=Anchors[0].Equals(High,2.) && Anchors.Last().Equals(Low,2.);
    if (!bReverse && !(Anchors[0].Equals(Low,2.) && Anchors.Last().Equals(High,2.))) return;
    Path=Anchors;
    if (bReverse) Algo::Reverse(Path);
    Distance.Add(0.);
    for (int32 I=1; I<Path.Num(); ++I) Distance.Add(Distance.Last()+FVector::Distance(Path[I],Path[I-1]));
}

double FColdSteelDungeonMap::FRamp::Project(FVector At,double& Along) const
{
    double Best=DBL_MAX;
    for (int32 I=1; I<Path.Num(); ++I)
    {
        const FVector Delta=Path[I]-Path[I-1];
        const double LengthSquared=Delta.SizeSquared();
        if (LengthSquared<1.) continue;
        const double T=FMath::Clamp(FVector::DotProduct(At-Path[I-1],Delta)/LengthSquared,0.,1.);
        const double Squared=FVector::DistSquared(At,Path[I-1]+T*Delta);
        if (Squared<Best)
        {
            Best=Squared;
            Along=FMath::Lerp(Distance[I-1],Distance[I],T);
        }
    }
    return FMath::Sqrt(Best);
}

void FColdSteelDungeonMapFloor::ForEachVisiblePatch(const FBox2D& View,TFunctionRef<void(const FColdSteelDungeonPatch&)> Draw) const
{
    if (!Bounds.Intersect(View)) return;
    const FIntPoint Min=Grid(FVector2D::Max(Bounds.Min,View.Min),TileSize);
    const FIntPoint Max=Grid(FVector2D::Min(Bounds.Max,View.Max),TileSize);
    const int64 SpanX=int64(Max.X)-Min.X+1, SpanY=int64(Max.Y)-Min.Y+1;
    if (SpanX*SpanY < Tiles.Num())
    {
        for (int32 X=Min.X; X<=Max.X; ++X)
            for (int32 Y=Min.Y; Y<=Max.Y; ++Y)
                if (const auto* Indices=Tiles.Find({X,Y}))
                    for (int32 I : *Indices) Draw(Patches[I]);
        return;
    }
    for (const auto& Tile : Tiles)
        for (int32 I : Tile.Value)
            if (Patches[I].Bounds.Intersect(View)) Draw(Patches[I]);
}

FString FColdSteelDungeonMap::FloorName(int32 Floor)
{
    if (Floor == 0) return TEXT("入口层");
    if (Floor > 0) return FString::Printf(TEXT("上 %d 层"),Floor);
    return FString::Printf(TEXT("地下 %d 层"),-Floor);
}

void FColdSteelDungeonMap::ResetExploration()
{
    const uint32 NextLayout = LayoutSerial+1;
    const auto Player=Owner;
    *this = FColdSteelDungeonMap();
    LayoutSerial = NextLayout;
    Owner=Player;
}

void FColdSteelDungeonMap::PauseSampling()
{
    SamplingPawn.Reset();
    LastSample=FVector(UE_DOUBLE_BIG_NUMBER);
    LastSupport.Reset();
    LastFootprint=INDEX_NONE;
    RetryBlockedAt=0.;
    PlayerArea.Reset();
}

int32 FColdSteelDungeonMap::VisitedRoomCount() const
{
    int32 Count = 0;
    for (const auto& Pair : RoomNodes)
    {
        if (Pair.Value.Visibility == EDungeonMapNodeVisibility::Visited) ++Count;
    }
    return Count;
}

int32 FColdSteelDungeonMap::ScoutedOrVisitedRoomCount() const
{
    int32 Count = 0;
    for (const auto& Pair : RoomNodes)
    {
        if (Pair.Value.Visibility != EDungeonMapNodeVisibility::Hidden) ++Count;
    }
    return Count;
}

EDungeonMapNodeVisibility FColdSteelDungeonMap::GetRoomVisibility(int32 NodeId) const
{
    if (const auto* Node = RoomNodes.Find(NodeId)) return Node->Visibility;
    return EDungeonMapNodeVisibility::Hidden;
}

int32 FColdSteelDungeonMap::FindRoomNodeAt(FVector Position) const
{
    const int32 Part = FindFootprint(Position);
    if (Part != INDEX_NONE)
    {
        const int32 NodeId = Footprints[Part].Node;
        if (RoomNodes.Contains(NodeId)) return NodeId;
    }
    int32 BestId = INDEX_NONE;
    double BestDistSq = DBL_MAX;
    for (const auto& Pair : RoomNodes)
    {
        const FBox& B = Pair.Value.WorldBounds;
        if (B.IsValid && B.ExpandBy(160.).IsInsideOrOn(Position))
        {
            const double D2 = FVector::DistSquared2D(Position, Pair.Value.InteriorCenter);
            if (D2 < BestDistSq) { BestDistSq = D2; BestId = Pair.Key; }
        }
    }
    return BestId;
}

namespace
{
bool IsSecretUnrevealedRole(const FString& Role)
{
    return Role == TEXT("hidden_passage")
        || Role == TEXT("hidden_boss")
        || Role == TEXT("hidden_vault")
        || Role == TEXT("isolated_vault");
}
}

bool FColdSteelDungeonMap::MarkRoomNodeVisited(int32 NodeId)
{
    auto* Node = RoomNodes.Find(NodeId);
    if (!Node) return false;
    bool bChanged = false;
    if (Node->Visibility != EDungeonMapNodeVisibility::Visited)
    {
        Node->Visibility = EDungeonMapNodeVisibility::Visited;
        bChanged = true;
    }
    const bool bSelfIsSecret = IsSecretUnrevealedRole(Node->Role);
    // gamedev DungeonFogOfWar::visit — automatically scout directly adjacent connected rooms (depth 1),
    // EXCEPT secret/hidden chambers (e.g. HM_HiddenPassage_* / isolated vaults), which stay completely
    // concealed until the player physically enters them!
    for (int32 NeighborId : Node->AdjacentNodeIds)
    {
        if (auto* Adj = RoomNodes.Find(NeighborId))
        {
            if (!bSelfIsSecret && IsSecretUnrevealedRole(Adj->Role))
            {
                continue;
            }
            if (Adj->Visibility == EDungeonMapNodeVisibility::Hidden)
            {
                Adj->Visibility = EDungeonMapNodeVisibility::Scouted;
                if (Adj->WorldBounds.IsValid)
                {
                    auto& AdjLayer = Layers.FindOrAdd(Adj->Floor);
                    AdjLayer.Bounds += FVector2D(Adj->WorldBounds.Min);
                    AdjLayer.Bounds += FVector2D(Adj->WorldBounds.Max);
                }
                bChanged = true;
            }
        }
    }
    if (bChanged)
    {
        if (auto* Layer = Layers.Find(Node->Floor))
        {
            if (Node->WorldBounds.IsValid)
            {
                Layer->Bounds += FVector2D(Node->WorldBounds.Min);
                Layer->Bounds += FVector2D(Node->WorldBounds.Max);
            }
        }
        ++Revision;
    }
    return bChanged;
}

bool FColdSteelDungeonMap::MarkRoomNodeScoutedByClue(int32 NodeId)
{
    auto* Node = RoomNodes.Find(NodeId);
    if (!Node) return false;
    bool bChanged = false;
    if (Node->Visibility == EDungeonMapNodeVisibility::Hidden)
    {
        Node->Visibility = EDungeonMapNodeVisibility::Scouted;
        bChanged = true;
    }
    if (!Node->bScoutedByEvent)
    {
        Node->bScoutedByEvent = true;
        bChanged = true;
    }
    if (Node->WorldBounds.IsValid)
    {
        auto& Layer = Layers.FindOrAdd(Node->Floor);
        Layer.Bounds += FVector2D(Node->WorldBounds.Min);
        Layer.Bounds += FVector2D(Node->WorldBounds.Max);
    }
    if (!DiscoveredFloors.Contains(Node->Floor))
    {
        DiscoveredFloors.Add(Node->Floor);
        DiscoveredFloors.Sort();
    }
    if (bChanged)
    {
        ++Revision;
    }
    return bChanged;
}

int32 FColdSteelDungeonMap::RevealNodesByDepth(int32 Depth)
{
    if (RoomNodes.IsEmpty() || Depth <= 0) return 0;
    const int32 MaxHops = 1 + FMath::Min(Depth, 6); // Normal adjacency plus up to six lantern layers.

    // Choose BFS seed: player's current room, or nearest visited room, or entry node 0.
    int32 OriginNode = CurrentRoomNodeId;
    if (!RoomNodes.Contains(OriginNode))
    {
        double BestDistSq = DBL_MAX;
        for (const auto& Pair : RoomNodes)
        {
            if (Pair.Value.Visibility == EDungeonMapNodeVisibility::Visited)
            {
                const double D2 = LastSample.X < 1e30 ? FVector::DistSquared2D(LastSample, Pair.Value.InteriorCenter) : 0.;
                if (D2 < BestDistSq) { BestDistSq = D2; OriginNode = Pair.Key; }
            }
        }
    }
    if (!RoomNodes.Contains(OriginNode))
    {
        OriginNode = RoomNodes.Contains(0) ? 0 : RoomNodes.CreateConstIterator()->Key;
    }

    // Exact gamedev _revealNodesByDepth semantics adapted for 3D FPS backtracking:
    // Seed BFS distance 0 with all currently Visited rooms (or OriginNode if none visited yet)
    // so backtracking to an earlier event never wastes scout depth on already-explored chambers!
    TMap<int32, int32> FinalDistances;
    TArray<int32> Frontier;
    for (const auto& Pair : RoomNodes)
    {
        if (Pair.Value.Visibility == EDungeonMapNodeVisibility::Visited)
        {
            FinalDistances.Add(Pair.Key, 0);
            Frontier.Add(Pair.Key);
        }
    }
    if (Frontier.IsEmpty())
    {
        FinalDistances.Add(OriginNode, 0);
        Frontier.Add(OriginNode);
    }
    for (int32 Index = 0; Index < Frontier.Num(); ++Index)
    {
        const int32 Id = Frontier[Index];
        const int32 Hops = FinalDistances.FindChecked(Id);
        if (Hops >= MaxHops) break; // Multi-source FIFO: all remaining nodes are at the limit.
        for (int32 Adj : RoomNodes.FindChecked(Id).AdjacentNodeIds)
        {
            if (const auto* AdjNode = RoomNodes.Find(Adj); AdjNode && !FinalDistances.Contains(Adj))
            {
                // Never scout or traverse into unvisited secret rooms (HM_HiddenPassage_*, isolated vaults) via events/scouting!
                if (IsSecretUnrevealedRole(AdjNode->Role) && AdjNode->Visibility != EDungeonMapNodeVisibility::Visited)
                {
                    continue;
                }
                FinalDistances.Add(Adj, Hops + 1);
                Frontier.Add(Adj);
            }
        }
    }

    int32 NewlyScouted = 0;
    TMap<int32, int32> PulsedNodeHops;
    TSet<int32> NewlyRevealedSet;
    TSet<int32> UpgradedAdjacentSet;
    for (const auto& Pair : FinalDistances)
    {
        const int32 Id = Pair.Key;
        const int32 Hop = Pair.Value;
        if (auto* N = RoomNodes.Find(Id))
        {
            if (N->Visibility == EDungeonMapNodeVisibility::Hidden)
            {
                N->Visibility = EDungeonMapNodeVisibility::Scouted;
                N->bScoutedByEvent = true;
                ++NewlyScouted;
                NewlyRevealedSet.Add(Id);
                PulsedNodeHops.Add(Id, FMath::Max(1, Hop));
                auto& Layer = Layers.FindOrAdd(N->Floor);
                if (N->WorldBounds.IsValid)
                {
                    Layer.Bounds += FVector2D(N->WorldBounds.Min);
                    Layer.Bounds += FVector2D(N->WorldBounds.Max);
                }
                if (!DiscoveredFloors.Contains(N->Floor))
                {
                    DiscoveredFloors.Add(N->Floor);
                    DiscoveredFloors.Sort();
                }
            }
            else if (N->Visibility == EDungeonMapNodeVisibility::Scouted && Hop >= 1)
            {
                // Upgrade previously adjacent-scouted frontier rooms to golden event-scouted & include them in the wave!
                if (!N->bScoutedByEvent)
                {
                    UpgradedAdjacentSet.Add(Id);
                }
                N->bScoutedByEvent = true;
                PulsedNodeHops.Add(Id, Hop);
            }
        }
    }

    // Fallback when every room ahead was already Visited: still pulse rooms within Hop >= 1 so exploration feedback is never silent.
    if (PulsedNodeHops.IsEmpty())
    {
        for (const auto& Pair : FinalDistances)
        {
            if (Pair.Value >= 1 && RoomNodes.Contains(Pair.Key))
            {
                PulsedNodeHops.Add(Pair.Key, Pair.Value);
            }
        }
    }

    if (!PulsedNodeHops.IsEmpty())
    {
        ActiveScoutPulse.Serial += 1;
        ActiveScoutPulse.OriginNodeId = OriginNode;
        if (LastSample.X < 1e30)
        {
            ActiveScoutPulse.OriginXY = FVector2D(LastSample);
        }
        else if (const auto* OrigNode = RoomNodes.Find(OriginNode))
        {
            ActiveScoutPulse.OriginXY = FVector2D(OrigNode->InteriorCenter);
        }
        ActiveScoutPulse.NewlyScoutedCount = FMath::Max(NewlyScouted, PulsedNodeHops.Num());
        ActiveScoutPulse.NodeHops = MoveTemp(PulsedNodeHops);
        ActiveScoutPulse.NewlyRevealedNodes = MoveTemp(NewlyRevealedSet);
        ActiveScoutPulse.UpgradedFromAdjacentNodes = MoveTemp(UpgradedAdjacentSet);
        ActiveScoutPulse.NodeCenterDistCm.Reset();
        ActiveScoutPulse.NodeMinDistCm.Reset();
        ActiveScoutPulse.NodeMaxDistCm.Reset();
        ActiveScoutPulse.MaxWaveRadiusCm = 1800.0;
        ActiveScoutPulse.HighlightTunnels.Reset();
        ActiveScoutPulse.HighlightBounds = FBox2D(ForceInit);
        ActiveScoutPulse.HighlightBounds += ActiveScoutPulse.OriginXY;
        if (const auto* OrigNode = RoomNodes.Find(OriginNode))
        {
            if (OrigNode->WorldBounds.IsValid)
            {
                ActiveScoutPulse.HighlightBounds += FVector2D(OrigNode->WorldBounds.Min);
                ActiveScoutPulse.HighlightBounds += FVector2D(OrigNode->WorldBounds.Max);
            }
        }
        for (const auto& Pair : ActiveScoutPulse.NodeHops)
        {
            if (const auto* N = RoomNodes.Find(Pair.Key))
            {
                const FVector2D C(N->InteriorCenter);
                const double CtrD = FVector2D::Distance(ActiveScoutPulse.OriginXY, C);
                double MinD = CtrD;
                double MaxD = CtrD;
                ActiveScoutPulse.HighlightBounds += C;
                if (N->WorldBounds.IsValid)
                {
                    const FVector2D BMin(N->WorldBounds.Min);
                    const FVector2D BMax(N->WorldBounds.Max);
                    ActiveScoutPulse.HighlightBounds += BMin;
                    ActiveScoutPulse.HighlightBounds += BMax;
                    const FVector2D Corners[4] = {
                        FVector2D(BMin.X, BMin.Y), FVector2D(BMax.X, BMin.Y),
                        FVector2D(BMax.X, BMax.Y), FVector2D(BMin.X, BMax.Y)
                    };
                    for (const FVector2D& K : Corners)
                    {
                        const double KD = FVector2D::Distance(ActiveScoutPulse.OriginXY, K);
                        MinD = FMath::Min(MinD, KD);
                        MaxD = FMath::Max(MaxD, KD);
                    }
                }
                ActiveScoutPulse.NodeCenterDistCm.Add(Pair.Key, CtrD);
                ActiveScoutPulse.NodeMinDistCm.Add(Pair.Key, MinD);
                ActiveScoutPulse.NodeMaxDistCm.Add(Pair.Key, MaxD);
                ActiveScoutPulse.MaxWaveRadiusCm = FMath::Max(ActiveScoutPulse.MaxWaveRadiusCm, MaxD + 450.0);
            }
        }
        for (int32 Tid = 0; Tid < TunnelPaths.Num(); ++Tid)
        {
            const FColdSteelDungeonTunnelPath& TP = TunnelPaths[Tid];
            const bool bA = ActiveScoutPulse.NodeHops.Contains(TP.FromNodeId);
            const bool bB = ActiveScoutPulse.NodeHops.Contains(TP.ToNodeId);
            if (!bA && !bB) continue;
            const EDungeonMapNodeVisibility VA = GetRoomVisibility(TP.FromNodeId);
            const EDungeonMapNodeVisibility VB = GetRoomVisibility(TP.ToNodeId);
            if (VA != EDungeonMapNodeVisibility::Hidden && VB != EDungeonMapNodeVisibility::Hidden)
            {
                ActiveScoutPulse.HighlightTunnels.Add(Tid);
                for (const FVector2D& Pt : TP.CenterlineXY)
                {
                    ActiveScoutPulse.HighlightBounds += Pt;
                    ActiveScoutPulse.MaxWaveRadiusCm = FMath::Max(
                        ActiveScoutPulse.MaxWaveRadiusCm,
                        FVector2D::Distance(ActiveScoutPulse.OriginXY, Pt) + 350.0);
                }
            }
        }
        ++Revision;
    }
    return NewlyScouted;
}

bool FColdSteelDungeonMap::Update(APlayerController* Player)
{
    if (!Player || !Player->IsLocalController()) return false;
    // A menu belongs to one controller. A remote pawn or another local player's menu
    // cannot contribute exploration to this session.
    if (!Owner.IsExplicitlyNull() && Owner.Get()!=Player) return false;
    Owner=Player;

    UWorld* World = Player->GetWorld();
    auto* Run=UDungeonRunSubsystem::Get(World);
    ULevel* Level=Run?Run->MapLevel():nullptr;
    if (Level)
    {
        if (bMineCavernMode || Source.Get()!=Run || RunId!=Run->RunId() || BoundLevel.Get()!=Level) Bind(*Run);
        APawn* Pawn=Player->GetPawn();
        const auto* State=Pawn?Pawn->GetPlayerState<AColdSteelPlayerState>():nullptr;
        if (!Pawn || Pawn->GetController()!=Player || !UDungeonRoomSubsystem::IsDungeonPawn(Pawn) ||
            (State && State->RoomTransferToken.IsValid()))
        {
            PauseSampling();
            return false;
        }
        if (SamplingPawn.Get()!=Pawn) PauseSampling();
        SamplingPawn=Pawn;
        Record(*Pawn);
        return true;
    }

    // White Cliffs Quarry Cavern (L_QuarryCavern_Subject) — seeded modular mine dungeon!
    APawn* MineViewerPawn = Player->GetPawn();
    if (AMineCavernDungeonGenerator* MineGen = FindReadyMineCavernGenerator(World, MineViewerPawn))
    {
        ULevel* MineLevel = MineGen->GetLevel();
        const FString MineRunId = MineGen->GetMapRunId();
        if (!bMineCavernMode || MineSource.Get()!=MineGen || RunId!=MineRunId || BoundLevel.Get()!=MineLevel)
        {
            BindMineCavern(*MineGen);
        }
        APawn* Pawn = MineViewerPawn;
        const auto* State = Pawn ? Pawn->GetPlayerState<AColdSteelPlayerState>() : nullptr;
        if (!Pawn || Pawn->GetController()!=Player || !UDungeonRoomSubsystem::IsDungeonPawn(Pawn) || (State && State->RoomTransferToken.IsValid()))
        {
            PauseSampling();
            return false;
        }
        if (SamplingPawn.Get()!=Pawn) PauseSampling();
        SamplingPawn=Pawn;
        Record(*Pawn);
        return true;
    }

    // Hedge Maze Dungeon (L_HedgeMaze_Subject) — 3-route braided rectangular modular dungeon!
    if (AHedgeMazeDungeonGenerator* HedgeGen = FindReadyHedgeMazeGenerator(World, MineViewerPawn))
    {
        ULevel* HedgeLevel = HedgeGen->GetLevel();
        const FString HedgeRunId = HedgeGen->GetMapRunId();
        if (!bMineCavernMode || !bHedgeMazeMode || HedgeMazeSource.Get()!=HedgeGen || RunId!=HedgeRunId || BoundLevel.Get()!=HedgeLevel)
        {
            BindHedgeMaze(*HedgeGen);
        }
        // Phase 2 Storyline: once Priestess is pacified in HM_HubConv, automatically highlight strangeLeafPile & T1 rooms on map!
        if (HedgeGen->GetHubConvState() == 3)
        {
            if (HedgeGen->GetStrangeLeafPileRoomNodeId() != INDEX_NONE)
            {
                MarkRoomNodeScoutedByClue(HedgeGen->GetStrangeLeafPileRoomNodeId());
            }
            if (HedgeGen->GetT1OssuaryRoomNodeId() != INDEX_NONE)
            {
                MarkRoomNodeScoutedByClue(HedgeGen->GetT1OssuaryRoomNodeId());
            }
        }
        APawn* Pawn = MineViewerPawn;
        if (!Pawn || Pawn->GetController()!=Player)
        {
            PauseSampling();
            return false;
        }
        if (SamplingPawn.Get()!=Pawn) PauseSampling();
        SamplingPawn=Pawn;
        Record(*Pawn);
        return true;
    }

    if (!RunId.IsEmpty()) ResetExploration();
    PauseSampling();
    return false;
}

void FColdSteelDungeonMap::Bind(UDungeonRunSubsystem& Run)
{
    ResetExploration();
    bMineCavernMode = false;
    Source = &Run;
    BoundLevel=Run.MapLevel();
    RunId = Run.RunId();
    auto Add = [this](const FBox& Box, int32 Node, int32 Floor, double Z, bool bPassage, bool bFallback,FName ModuleTag)
    {
        if (!Box.IsValid || Box.Min.X >= Box.Max.X || Box.Min.Y >= Box.Max.Y) return;
        const int32 Index = Footprints.Add({Box, Node, Floor, Z, bPassage, bFallback,ModuleTag});
        const FIntPoint Min = Grid(FVector2D(Box.Min), BinSize), Max = Grid(FVector2D(Box.Max), BinSize);
        for (int32 X = Min.X; X <= Max.X; ++X)
            for (int32 Y = Min.Y; Y <= Max.Y; ++Y)
                SpatialBins.FindOrAdd({X,Y}).Add(Index);
    };

    // The fixed spawn room is outside the generated node graph.
    Add(Run.StartRoomBounds(), INDEX_NONE, 0, Run.EntryPosition().Z, false, true,NAME_None);
    for (const FDungeonRunNode& Node : Run.AllNodes())
    {
        if (Node.Id == INDEX_NONE || !Node.Volume.IsValid) continue;
        const FName ModuleTag(*FString::Printf(TEXT("DungeonModule.%d.%s"),Node.Id,*Node.Module));
        if (Node.bConnector && Node.Doors.Num() == 2)
        {
            const double A = Node.Doors[0].FloorCenter.Z, B = Node.Doors[1].FloorCenter.Z;
            const int32 Low = FDungeonRunNode::FloorAtElevation(FMath::Min(A,B), Run.EntryPosition().Z);
            const int32 High = FDungeonRunNode::FloorAtElevation(FMath::Max(A,B), Run.EntryPosition().Z);
            if (Low != High)
            {
                auto& Ramp=Ramps.Add(Node.Id);
                Ramp.MiddleZ=(A+B)*.5;
                Ramp.Lower=Low;
                Ramp.Upper=High;
                Ramp.HalfWidth=FMath::Max(Node.Doors[0].Width,Node.Doors[1].Width)*.5;
                Ramp.SetPath(Node.NavigationAnchors,Node.Doors[A<B?0:1].FloorCenter,Node.Doors[A<B?1:0].FloorCenter);
            }
        }
        if (!Node.bConnector)
        {
            for (const FVector& Anchor : Node.NavigationAnchors)
            {
                const int32 Offset=DeckOffset(Anchor.Z,Node.Origin.Z);
                if (Offset!=0) DeckAnchors.FindOrAdd(Node.Id).Add({Anchor,Node.Floor+Offset});
            }
            // Populate room-graph metadata for facility rooms too so RevealNodesByDepth works uniformly!
            FColdSteelDungeonRoomNode RN;
            RN.NodeId = Node.Id;
            RN.Code = FString::Printf(TEXT("N%d"), Node.Id);
            RN.DisplayName = Run.MapAreaName(Node);
            RN.Role = TEXT("facility");
            RN.Floor = Node.Floor;
            RN.WorldBounds = Node.Volume;
            RN.InteriorCenter = Node.Volume.GetCenter();
            RN.FootprintPolygon = {
                { Node.Volume.Min.X, Node.Volume.Min.Y }, { Node.Volume.Max.X, Node.Volume.Min.Y },
                { Node.Volume.Max.X, Node.Volume.Max.Y }, { Node.Volume.Min.X, Node.Volume.Max.Y }
            };
            RoomNodes.Add(Node.Id, MoveTemp(RN));
        }
        // Walk masks carry authored floor and balcony heights. Occupancy boxes cover the remaining
        // playable doorways, stairs and modules that have no walk mask; only record footsteps there.
        for (const FBox& Box : Node.WalkCells)
        {
            const int32 Floor = Node.Floor + DeckOffset(Box.Min.Z,Node.Origin.Z);
            Add(Box,Node.Id,Floor,Box.Min.Z,Node.bConnector,false,ModuleTag);
        }
        auto AddOccupancy = [&](const FBox& Box)
        {
            Add(Box,Node.Id,Node.Floor,FMath::Clamp(Node.Origin.Z,Box.Min.Z,Box.Max.Z),Node.bConnector,true,ModuleTag);
        };
        if (Node.Cells.IsEmpty()) AddOccupancy(Node.Volume);
        else for (const FBox& Box : Node.Cells) AddOccupancy(Box);
    }
}

void FColdSteelDungeonMap::BindMineCavern(AMineCavernDungeonGenerator& MineGen)
{
    ResetExploration();
    bMineCavernMode = true;
    bHedgeMazeMode = false;
    MineSource = &MineGen;
    HedgeMazeSource.Reset();
    BindProceduralGraph(MineGen.GetLevel(), MineGen.GetMapRunId(), MineGen.GetMapRooms(), MineGen.GetMapTunnels(), TEXT("MineCavern"));
}

void FColdSteelDungeonMap::BindHedgeMaze(AHedgeMazeDungeonGenerator& HedgeGen)
{
    ResetExploration();
    bMineCavernMode = true;
    bHedgeMazeMode = true;
    MineSource.Reset();
    HedgeMazeSource = &HedgeGen;
    BindProceduralGraph(HedgeGen.GetLevel(), HedgeGen.GetMapRunId(), HedgeGen.GetMapRooms(), HedgeGen.GetMapTunnels(), TEXT("HedgeMaze"));
}

void FColdSteelDungeonMap::BindProceduralGraph(
    ULevel* Level,
    const FString& InRunId,
    const TArray<FMineCavernMapRoom>& InRooms,
    const TArray<FMineCavernMapTunnel>& InTunnels,
    const TCHAR* TagPrefix)
{
    BoundLevel = Level;
    RunId = InRunId;

    auto AddFootprint = [this](const FBox& Box, int32 Node, int32 Floor, double Z, bool bPassage, bool bFallback, FName ModuleTag)
    {
        if (!Box.IsValid || Box.Min.X >= Box.Max.X || Box.Min.Y >= Box.Max.Y) return;
        const int32 Index = Footprints.Add({Box, Node, Floor, Z, bPassage, bFallback, ModuleTag});
        const FIntPoint Min = Grid(FVector2D(Box.Min), BinSize), Max = Grid(FVector2D(Box.Max), BinSize);
        for (int32 X = Min.X; X <= Max.X; ++X)
            for (int32 Y = Min.Y; Y <= Max.Y; ++Y)
                SpatialBins.FindOrAdd({X,Y}).Add(Index);
    };

    for (const FMineCavernMapRoom& MR : InRooms)
    {
        FColdSteelDungeonRoomNode RN;
        RN.NodeId = MR.NodeId;
        RN.Code = MR.Code;
        RN.DisplayName = MR.DisplayName;
        RN.Role = MR.Role;
        RN.Floor = 0;
        RN.WorldBounds = MR.WorldBounds;
        RN.InteriorCenter = MR.InteriorCenter;
        RN.FootprintPolygon = MR.FootprintPolygon;
        RN.AdjacentNodeIds = MR.AdjacentNodeIds;
        RN.ExtraBakeSeeds = MR.ExtraBakeSeeds;
        RN.Visibility = EDungeonMapNodeVisibility::Hidden;
        RoomNodes.Add(MR.NodeId, MoveTemp(RN));

        const FBox FootBox = MR.WorldBounds.ExpandBy(FVector(40., 40., 160.));
        const FName Tag(*FString::Printf(TEXT("%s.Room.%s"), TagPrefix, *MR.Code));
        AddFootprint(FootBox, MR.NodeId, 0, MR.GroundZ, /*bPassage=*/false, /*bFallback=*/false, Tag);
    }

    for (const FMineCavernMapTunnel& MT : InTunnels)
    {
        FColdSteelDungeonTunnelPath TP;
        TP.TunnelId = MT.TunnelId;
        TP.FromNodeId = MT.FromNodeId;
        TP.ToNodeId = MT.ToNodeId;
        TP.Floor = 0;
        TP.HalfWidthCm = MT.HalfWidthCm;
        TP.CenterlinePts = MT.CenterlinePoints;
        TP.CenterlineXY.Reserve(MT.CenterlinePoints.Num());
        for (const FVector& P : MT.CenterlinePoints)
        {
            TP.CenterlineXY.Add(FVector2D(P.X, P.Y));
        }
        TunnelPaths.Add(MoveTemp(TP));

        const int32 TunnelNodeId = -(100 + MT.TunnelId);
        const FName Tag(*FString::Printf(TEXT("%s.Tunnel.%02d"), TagPrefix, MT.TunnelId));
        for (int32 si = 0; si < MT.SegmentBoxes.Num(); ++si)
        {
            const double SegZ = MT.CenterlinePoints.IsValidIndex(si)
                ? (MT.CenterlinePoints.IsValidIndex(si + 1)
                    ? 0.5 * (MT.CenterlinePoints[si].Z + MT.CenterlinePoints[si + 1].Z)
                    : MT.CenterlinePoints[si].Z)
                : 0.0;
            AddFootprint(MT.SegmentBoxes[si], TunnelNodeId, 0, SegZ, /*bPassage=*/true, /*bFallback=*/false, Tag);
        }
    }
}

int32 FColdSteelDungeonMap::FindFootprint(FVector At,const UPrimitiveComponent* Support) const
{
    const auto* Candidates = SpatialBins.Find(Grid(FVector2D(At), BinSize));
    if (!Candidates) return INDEX_NONE;
    const bool bSharedMesh=Support && Support->IsA<UInstancedStaticMeshComponent>();
    int32 Best = INDEX_NONE;
    double BestScore = DBL_MAX;
    for (int32 Index : *Candidates)
    {
        const FFootprint& Part = Footprints[Index];
        const FBox& B = Part.Box;
        if (At.X < B.Min.X || At.X > B.Max.X || At.Y < B.Min.Y || At.Y > B.Max.Y ||
            At.Z < B.Min.Z-24. || At.Z > B.Max.Z+30.) continue;
        const double Height = FMath::Abs(At.Z-Part.GroundZ);
        // The manifest extends walk masks up to the room ceiling. A lower mask cannot
        // identify the player on an overpass. Prefer a matching authored surface.
        double Score = Height + (Part.bFallback ? 70. : 0.) + (bMineCavernMode && Part.bPassage ? 25. : 0.);
        if (const auto* Ramp=Ramps.Find(Part.Node); Ramp && !Ramp->Path.IsEmpty())
        {
            double Along=0.;
            // The bounding volume of the triple-flight stair includes both overlapping flights.
            Score=FMath::Max(0.,Ramp->Project(At,Along)-Ramp->HalfWidth);
        }
        if (Support && !Part.ModuleTag.IsNone() && (bSharedMesh ? Support->ComponentHasTag(Part.ModuleTag) :
            (Support->GetOwner() && Support->GetOwner()->ActorHasTag(Part.ModuleTag)))) Score-=10000.;
        if (Index==LastFootprint) Score-=.1;
        if (Score < BestScore) { Best = Index; BestScore = Score; }
    }
    return Best;
}

int32 FColdSteelDungeonMap::FloorFor(int32 Index, FVector At,const UPrimitiveComponent* Support) const
{
    if (bMineCavernMode) return 0;
    const FFootprint& Part = Footprints[Index];
    if (const FRamp* Ramp = Ramps.Find(Part.Node))
    {
        if (Ramp->Path.IsEmpty()) return At.Z > Ramp->MiddleZ ? Ramp->Upper : Ramp->Lower;
        double Along=0.;
        Ramp->Project(At,Along);
        const double FromMiddle=Along-Ramp->Distance.Last()*.5;
        if (Support && Footprints.IsValidIndex(LastFootprint) && Footprints[LastFootprint].Node==Part.Node &&
            FMath::Abs(FromMiddle)<=12.) return PlayerFloor;
        return FromMiddle>0. ? Ramp->Upper : Ramp->Lower;
    }
    // Some mezzanines have navigation anchors but no separate walk mask. Confirm a
    // matching authored elevation so standing on a crate cannot unlock a new floor.
    if ((Part.bFallback || FMath::Abs(At.Z-Part.GroundZ)>=180.) && Part.Node!=INDEX_NONE)
    {
        if (const auto* Anchors=DeckAnchors.Find(Part.Node))
        {
            if (Support && !IsAuthoredDeckSupport(Support)) return Part.Floor;
            double Best=60.;
            int32 Floor=Part.Floor;
            for (const auto& Anchor : *Anchors)
            {
                const double Difference=FMath::Abs(At.Z-Anchor.Point.Z);
                if (Difference<Best && (Support || FVector::DistSquared2D(At,Anchor.Point)<=FMath::Square(140.)))
                {
                    Best=Difference;
                    Floor=Anchor.Floor;
                }
            }
            return Floor;
        }
    }
    return Part.Floor;
}

int32 FColdSteelDungeonMap::LandmarkFloor(FVector At) const
{
    if (bMineCavernMode) return 0;
    const int32 Index = FindFootprint(At);
    if (Index != INDEX_NONE) return FloorFor(Index, At);
    return Source.IsValid() ? FDungeonRunNode::FloorAtElevation(At.Z,Source->EntryPosition().Z) : 0;
}

bool FColdSteelDungeonMap::IsKnown(FVector2D Point, int32 Floor) const
{
    if (bMineCavernMode && Floor == 0 && MineGrid.IsCellRevealed(Point))
    {
        return true;
    }
    const auto* Layer = Layers.Find(Floor);
    const auto* Indices = Layer ? Layer->Tiles.Find(Grid(Point,TileSize)) : nullptr;
    if (Indices)
        for (int32 I : *Indices)
            if (Layer->Patches[I].Bounds.IsInsideOrOn(Point)) return true;
    return false;
}

bool FColdSteelDungeonMap::IsLandmarkKnown(FVector At, int32 Floor, bool bAllowScoutedRoom) const
{
    if (bMineCavernMode)
    {
        if (Floor != 0) return false;
        const int32 NodeId = FindRoomNodeAt(At);
        if (const auto* RN = RoomNodes.Find(NodeId))
        {
            if (RN->Visibility == EDungeonMapNodeVisibility::Visited) return true;
            if (bAllowScoutedRoom && RN->Visibility == EDungeonMapNodeVisibility::Scouted) return true;
        }
        return IsKnown(FVector2D(At), 0);
    }
    if (!Source.IsValid()) return false;
    const auto* Layer = Layers.Find(Floor);
    const FVector2D XY(At);
    const auto* Indices = Layer ? Layer->Tiles.Find(Grid(XY,TileSize)) : nullptr;
    if (!Indices) return false;
    const int32 Part = FindFootprint(At);
    if (Part == INDEX_NONE || FloorFor(Part,At)!=Floor) return false;
    for (int32 I : *Indices)
    {
        const auto& Patch = Layer->Patches[I];
        if (Footprints[Patch.Footprint].Node==Footprints[Part].Node && Patch.Bounds.IsInsideOrOn(XY) &&
            FloorFor(Patch.Footprint,At)==Floor)
            return true;
    }
    return false;
}

bool FColdSteelDungeonMap::MarkerGround(APawn& Viewer,FVector2D Point,int32 Floor,FVector& Position) const
{
    const auto* Layer=Layers.Find(Floor);
    const auto* Indices=Layer?Layer->Tiles.Find(Grid(Point,TileSize)):nullptr;
    if (!BoundLevel.IsValid()) return false;

    double SearchZ = 0.0;
    int32 ExpectedNode = INDEX_NONE;
    bool bHaveRef = false;
    if (Indices)
    {
        for (int32 I : *Indices)
        {
            const auto& Patch = Layer->Patches[I];
            if (Patch.Bounds.IsInsideOrOn(Point))
            {
                SearchZ = Patch.GroundZ;
                ExpectedNode = Footprints[Patch.Footprint].Node;
                bHaveRef = true;
                break;
            }
        }
    }
    // In Mine Cavern, also permit placing markers anywhere inside a Visited or Scouted room!
    if (!bHaveRef && bMineCavernMode && Floor == 0)
    {
        for (const auto& Pair : RoomNodes)
        {
            if (Pair.Value.Visibility == EDungeonMapNodeVisibility::Hidden) continue;
            const FBox& B = Pair.Value.WorldBounds;
            if (B.IsValid && Point.X >= B.Min.X && Point.X <= B.Max.X && Point.Y >= B.Min.Y && Point.Y <= B.Max.Y)
            {
                SearchZ = Pair.Value.InteriorCenter.Z;
                ExpectedNode = Pair.Key;
                bHaveRef = true;
                break;
            }
        }
    }
    if (!bHaveRef) return false;

    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    const FCollisionQueryParams Query(SCENE_QUERY_STAT(DungeonMarkerGround),false,&Viewer);
    double Best=DBL_MAX;

    if (bMineCavernMode)
    {
        TArray<FHitResult> Hits;
        Viewer.GetWorld()->LineTraceMultiByObjectType(Hits, FVector(Point, SearchZ + 320.), FVector(Point, SearchZ - 320.), Objects, Query);
        for (const auto& Hit : Hits)
        {
            if (!Hit.GetActor() || Hit.ImpactNormal.Z < 0.55) continue;
            const double Distance = FMath::Abs(Hit.ImpactPoint.Z - SearchZ);
            if (Distance < Best) { Best = Distance; Position = Hit.ImpactPoint; }
        }
        if (Best == DBL_MAX)
        {
            Position = FVector(Point, SearchZ);
            return true;
        }
        return true;
    }

    if (!Indices) return false;
    for (int32 I:*Indices)
    {
        const auto& Patch=Layer->Patches[I];
        if (!Patch.Bounds.IsInsideOrOn(Point)) continue;
        TArray<FHitResult> Hits;
        // Start close to the observed walk surface, never above the whole stacked building.
        Viewer.GetWorld()->LineTraceMultiByObjectType(Hits,FVector(Point,Patch.GroundZ+160.),
            FVector(Point,Patch.GroundZ-160.),Objects,Query);
        for (const auto& Hit:Hits)
        {
            if (!Hit.GetActor() || Hit.GetActor()->GetLevel()!=BoundLevel.Get() || Hit.ImpactNormal.Z<.5) continue;
            const int32 Part=FindFootprint(Hit.ImpactPoint,Hit.GetComponent());
            if (Part==INDEX_NONE || Footprints[Part].Node!=Footprints[Patch.Footprint].Node ||
                FloorFor(Part,Hit.ImpactPoint,Hit.GetComponent())!=Floor) continue;
            const double Distance=FMath::Abs(Hit.ImpactPoint.Z-Patch.GroundZ);
            if (Distance<Best) { Best=Distance; Position=Hit.ImpactPoint; }
        }
    }
    return Best<DBL_MAX;
}

bool FColdSteelDungeonMap::Reveal(FIntPoint Tile, int32 Index, int32 Floor, const FBox2D& Rect,double GroundZ)
{
    auto& Layer = Layers.FindOrAdd(Floor);
    auto& Indices = Layer.Tiles.FindOrAdd(Tile);
    // Avoid duplicate or fully-contained overdraw patches; cleanly promote smaller sub-patches when a door opens.
    int32 Reuse=INDEX_NONE;
    for (int32 I=Indices.Num()-1; I>=0; --I)
    {
        auto& Patch=Layer.Patches[Indices[I]];
        if (Patch.Footprint!=Index) continue;
        if (Patch.Bounds.IsInsideOrOn(Rect.Min) && Patch.Bounds.IsInsideOrOn(Rect.Max))
        {
            return false; // Already completely covered!
        }
        if (Rect.IsInsideOrOn(Patch.Bounds.Min) && Rect.IsInsideOrOn(Patch.Bounds.Max))
        {
            if (Reuse==INDEX_NONE) Reuse=Indices[I];
            else Indices.RemoveAtSwap(I);
        }
    }
    if (GroundZ==UE_DOUBLE_BIG_NUMBER) GroundZ=Footprints[Index].GroundZ;
    if (Reuse==INDEX_NONE)
    {
        Indices.Add(Layer.Patches.Add({Rect, Index, Footprints[Index].bPassage, GroundZ}));
    }
    else
    {
        Layer.Patches[Reuse].Bounds = Rect;
        Layer.Patches[Reuse].GroundZ = GroundZ;
    }
    Layer.Bounds += Rect;
    return true;
}

void FColdSteelDungeonMap::Record(APawn& Pawn)
{
    FVector At = Pawn.GetNavAgentLocation();
    const UPrimitiveComponent* Support=nullptr;
    if (const auto* Character = Cast<ACharacter>(&Pawn))
    {
        const auto* Movement=Character->GetCharacterMovement();
        if (!Movement) return;
        if (Movement->IsMovingOnGround())
        {
            if (Movement->CurrentFloor.IsWalkableFloor())
            {
                Support=Movement->CurrentFloor.HitResult.GetComponent();
                At.Z-=Movement->CurrentFloor.GetDistanceToFloor();
            }
        }
        else if (bMineCavernMode)
        {
            // Bug fix: brief airborne steps/jumps over mine gravel or rails should NOT drop fog sampling!
            const int32 Probe = FindFootprint(At);
            if (Probe == INDEX_NONE || FMath::Abs(At.Z - Footprints[Probe].GroundZ) > 180.)
            {
                return;
            }
        }
        else
        {
            return;
        }
    }
    RecordGround(Pawn,At,Support);
}

void FColdSteelDungeonMap::RecordGround(APawn& Pawn,FVector At,const UPrimitiveComponent* Support)
{
    const double Now=Pawn.GetWorld()->GetTimeSeconds();
    if (At==LastSample && Support==LastSupport.Get() && Now<RetryBlockedAt) return;
    RetryBlockedAt=DBL_MAX;
    LastSample = At;
    LastSupport=Support;
    const int32 Index = FindFootprint(At,Support);
    if (Index == INDEX_NONE) { LastFootprint=INDEX_NONE; PlayerArea.Reset(); return; }
    const FFootprint& Part = Footprints[Index];
    const int32 Floor = FloorFor(Index,At,Support);
    const bool bEntered = LastFootprint!=Index || PlayerFloor!=Floor;
    LastFootprint=Index;
    PlayerFloor=Floor;

    if (RoomNodes.Contains(Part.Node))
    {
        CurrentRoomNodeId = Part.Node;
        MarkRoomNodeVisited(Part.Node);
    }

    const FIntPoint Here = Grid(FVector2D(At),TileSize);
    const FRamp* Ramp = Ramps.Find(Part.Node);
    const bool bTightMultiDeck = !bMineCavernMode && (Part.bFallback || Ramp || FMath::Abs(At.Z-Part.GroundZ)>=180.);
    // Generous wall-clipped LOS reveal radius (fixes legacy 2m Roomba-crawl):
    // - Mine Cavern rooms: 5 tiles (10m radius / 20m diameter) | Mine curved tunnels: 2 tiles (4m)
    // - Facility rooms: 2 tiles (4m, preserves 14m network-lifecycle isolation) | Ramps/Decks: 0 (tight exact step)
    const int32 Radius = bTightMultiDeck ? 0 : (bMineCavernMode ? (Part.bPassage ? 2 : 5) : 2);
    const bool bAllowSlope = bMineCavernMode || (Ramp != nullptr);

    bool bAdded = false;
    TArray<const AActor*, TInlineAllocator<16>> IgnoredPawns;
    if (UWorld* World = Pawn.GetWorld())
    {
        for (TActorIterator<APawn> It(World); It; ++It)
        {
            if (const APawn* Other = *It; IsValid(Other) && Other != &Pawn)
            {
                IgnoredPawns.Add(Other);
            }
        }
    }
    TArray<FBox2D,TInlineAllocator<8>> Pending;
    for (int32 X=Here.X-Radius; X<=Here.X+Radius; ++X)
        for (int32 Y=Here.Y-Radius; Y<=Here.Y+Radius; ++Y)
        {
            const FVector2D Min(FMath::Max(X*TileSize,Part.Box.Min.X),FMath::Max(Y*TileSize,Part.Box.Min.Y));
            const FVector2D Max(FMath::Min((X+1)*TileSize,Part.Box.Max.X),FMath::Min((Y+1)*TileSize,Part.Box.Max.Y));
            if (Min.X>=Max.X || Min.Y>=Max.Y) continue;
            const FIntPoint Tile(X,Y);
            const FBox2D Whole(Min,Max);
            Pending.Add(Whole);
            while (!Pending.IsEmpty())
            {
                const FBox2D Rect=Pending.Pop(EAllowShrinking::No);
                bool bKnown=false;
                if (const auto* Layer=Layers.Find(Floor))
                    if (const auto* Indices=Layer->Tiles.Find(Tile))
                        for (int32 I : *Indices)
                        {
                            const auto& Old=Layer->Patches[I];
                            if (Old.Footprint==Index && Old.Bounds.IsInsideOrOn(Rect.Min) &&
                                Old.Bounds.IsInsideOrOn(Rect.Max)) { bKnown=true; break; }
                        }
                if (bKnown) continue;
                if (IsPatchClear(Pawn, At, Rect, bAllowSlope ? Part.GroundZ : At.Z, bAllowSlope, IgnoredPawns)
                    && (!Support || Floor==Part.Floor || Ramp || IsAboveSameDeck(Pawn,*Support,At,Rect)))
                {
                    bAdded|=Reveal(Tile,Index,Floor,Rect,At.Z);
                    continue;
                }
                RetryBlockedAt=Now+.5;
                // Only subdivide the player's tile. Neighbours behind a leaf stay dark
                // and do not generate a fan of collision queries on each sample.
                if (Tile!=Here || Rect.GetSize().GetMax()<=TileSize/8.) continue;
                const FVector2D Mid=Rect.GetCenter();
                for (int32 A=0; A<2; ++A)
                    for (int32 B=0; B<2; ++B)
                    {
                        const FBox2D Sub({A?Mid.X:Rect.Min.X,B?Mid.Y:Rect.Min.Y},
                            {A?Rect.Max.X:Mid.X,B?Rect.Max.Y:Mid.Y});
                        if (Rect==Whole || Sub.IsInsideOrOn(FVector2D(At))) Pending.Add(Sub);
                    }
            }
        }
    if (bMineCavernMode)
    {
        if (MineVisitCrumbs.IsEmpty() || FVector::DistSquared(MineVisitCrumbs.Last(), At) >= FMath::Square(100.0))
        {
            MineVisitCrumbs.Add(At);
            bAdded = true;
        }
        if (!IsKnown(FVector2D(At), Floor))
        {
            const FBox2D FeetRect(FVector2D(At.X - 65., At.Y - 65.), FVector2D(At.X + 65., At.Y + 65.));
            bAdded |= Reveal(Here, Index, Floor, FeetRect, At.Z);
        }
    }
    if (bAdded)
    {
        ++Revision;
        if (!DiscoveredFloors.Contains(Floor)) { DiscoveredFloors.Add(Floor); DiscoveredFloors.Sort(); }
    }
    if (!IsKnown(FVector2D(At),Floor)) { LastFootprint=INDEX_NONE; PlayerArea.Reset(); return; }
    if (!bEntered) return;

    auto& Labels=Layers.FindChecked(Floor).Labels;
    if (Ramp)
    {
        const bool bLower=Floor==Ramp->Lower;
        PlayerArea=TEXT("跨层通道");
        if (!Labels.ContainsByPredicate([&](const auto& Label){ return Label.RampNode==Part.Node; }))
        {
            Labels.Add({FVector2D(At), bLower?TEXT("上行"):TEXT("下行"), Part.Node, bLower?Ramp->Upper:Ramp->Lower, INDEX_NONE});
            ++Revision;
        }
        return;
    }

    if (bMineCavernMode)
    {
        if (const auto* RN = RoomNodes.Find(Part.Node))
        {
            PlayerArea = RN->DisplayName;
            // Anchor room label cleanly at geometric InteriorCenter (not doorway edge!) and deduplicate by RoomNode.
            // Skip duplicate room label for Entry Camp since the Start landmark already renders "探险营地" with the camp emblem.
            const bool bSkipDuplicateCamp = (RN->Role == TEXT("camp"));
            if (!bSkipDuplicateCamp && !RN->DisplayName.IsEmpty() && !Labels.ContainsByPredicate([&](const auto& L){ return L.RoomNode == RN->NodeId; }))
            {
                Labels.Add({FVector2D(RN->InteriorCenter), RN->DisplayName, INDEX_NONE, TOptional<int32>(), RN->NodeId});
                ++Revision;
            }
        }
        else
        {
            PlayerArea = bHedgeMazeMode ? TEXT("树篱甬道") : TEXT("弯曲矿道");
        }
        return;
    }

    const FDungeonRunNode* Node=Source.IsValid()?Source->NodeById(Part.Node):nullptr;
    const FString Name=Node ? Source->MapAreaName(*Node) : FString(TEXT("起始区"));
    PlayerArea=Name.IsEmpty() ? (Part.bPassage?TEXT("连接通道"):TEXT("过渡区域")) : Name;
    const FVector2D LabelPos = (Node && Node->Volume.IsValid) ? FVector2D(Node->Volume.GetCenter()) : FVector2D(At);
    if (!Name.IsEmpty() && !Labels.ContainsByPredicate([&](const auto& Label){
        return (Part.Node != INDEX_NONE && Label.RoomNode == Part.Node) || Label.Text == Name; }))
    {
        Labels.Add({LabelPos, Name, INDEX_NONE, TOptional<int32>(), Part.Node});
        ++Revision;
    }
}


namespace MineSilhouetteInternal
{
    constexpr int16 OwnerUnset = INT16_MIN;

    static double DistSqPointToPolylineXY(FVector2D P, const TArray<FVector2D>& Poly, double& OutNearestZ, const TArray<FVector>& Poly3D)
    {
        double BestD2 = DBL_MAX;
        OutNearestZ = Poly3D.IsEmpty() ? 0.0 : Poly3D[0].Z;
        for (int32 i = 0; i + 1 < Poly.Num(); ++i)
        {
            const FVector2D A = Poly[i];
            const FVector2D B = Poly[i + 1];
            const FVector2D AB = B - A;
            const double Len2 = AB.SizeSquared();
            const double T = (Len2 > 1e-4) ? FMath::Clamp(FVector2D::DotProduct(P - A, AB) / Len2, 0.0, 1.0) : 0.0;
            const FVector2D Closest = A + AB * T;
            const double D2 = FVector2D::DistSquared(P, Closest);
            if (D2 < BestD2)
            {
                BestD2 = D2;
                if (Poly3D.IsValidIndex(i) && Poly3D.IsValidIndex(i + 1))
                {
                    OutNearestZ = FMath::Lerp(Poly3D[i].Z, Poly3D[i + 1].Z, T);
                }
            }
        }
        return BestD2;
    }

    static const FCollisionObjectQueryParams& WalkableObjectTypes()
    {
        static const FCollisionObjectQueryParams Params = []()
        {
            FCollisionObjectQueryParams P;
            P.AddObjectTypesToQuery(ECC_WorldStatic);
            P.AddObjectTypesToQuery(ECC_WorldDynamic);
            return P;
        }();
        return Params;
    }

    static bool ProbeWalkableCell(
        const UWorld* World,
        const FCollisionQueryParams& Query,
        double Wx, double Wy, double RefZ,
        double UpSpan, double DownSpan, double MaxDeltaZ,
        double& OutHitZ)
    {
        TArray<FHitResult> Hits;
        if (!World->LineTraceMultiByObjectType(Hits, FVector(Wx, Wy, RefZ + UpSpan), FVector(Wx, Wy, RefZ - DownSpan), WalkableObjectTypes(), Query))
        {
            return false;
        }
        double BestDelta = DBL_MAX;
        double BestZ = 0.0;
        for (const FHitResult& H : Hits)
        {
            if (H.bStartPenetrating || H.ImpactNormal.Z < 0.60f) continue;
            const UPrimitiveComponent* Comp = H.GetComponent();
            if (!Comp || Comp->GetCollisionResponseToChannel(ECC_Pawn) != ECR_Block) continue;
            const double Dz = FMath::Abs(H.ImpactPoint.Z - RefZ);
            if (Dz <= MaxDeltaZ && Dz < BestDelta)
            {
                BestDelta = Dz;
                BestZ = H.ImpactPoint.Z;
            }
        }
        if (BestDelta == DBL_MAX) return false;

        // Player torso clearance capsule ([+48..+156 cm]): steps over floor pebbles/rails while carving every rock wall, pillar & tent!
        const FVector TorsoCenter(Wx, Wy, BestZ + 102.0);
        if (World->OverlapBlockingTestByChannel(TorsoCenter, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(22.f, 54.f), Query))
        {
            return false;
        }
        OutHitZ = BestZ;
        return true;
    }

    static bool CanStepBetween(
        const UWorld* World,
        const FCollisionQueryParams& Query,
        double Ax, double Ay, double Az,
        double Bx, double By, double Bz)
    {
        // Use ECC_Pawn channel test so ECR_Ignore query volumes (e.g. HedgeMazeGrade PostProcess UBoxComponent)
        // never falsely block flood-fill, while every solid wall/hedge/pillar blocks cleanly!
        return !World->LineTraceTestByChannel(FVector(Ax, Ay, Az + 84.0), FVector(Bx, By, Bz + 84.0), ECC_Pawn, Query);
    }

    static void SmoothField3x3(TArray<float>& Field, int32 W, int32 H, int32 Passes)
    {
        TArray<float> Temp;
        Temp.SetNumUninitialized(W * H);
        for (int32 Pass = 0; Pass < Passes; ++Pass)
        {
            for (int32 r = 0; r < H; ++r)
            {
                const int32 rb = r * W;
                for (int32 c = 0; c < W; ++c)
                {
                    const float L = Field[rb + FMath::Max(0, c - 1)];
                    const float M = Field[rb + c];
                    const float R = Field[rb + FMath::Min(W - 1, c + 1)];
                    Temp[rb + c] = 0.25f * L + 0.50f * M + 0.25f * R;
                }
            }
            for (int32 r = 0; r < H; ++r)
            {
                const int32 rb = r * W;
                const int32 prb = FMath::Max(0, r - 1) * W;
                const int32 nrb = FMath::Min(H - 1, r + 1) * W;
                for (int32 c = 0; c < W; ++c)
                {
                    Field[rb + c] = 0.25f * Temp[prb + c] + 0.50f * Temp[rb + c] + 0.25f * Temp[nrb + c];
                }
            }
        }
    }

    static float SampleBilinear(const TArray<float>& Grid, int32 W, int32 H, float Fx, float Fy)
    {
        const float Cx = FMath::Clamp(Fx, 0.f, float(W - 1));
        const float Cy = FMath::Clamp(Fy, 0.f, float(H - 1));
        const int32 X0 = FMath::FloorToInt(Cx);
        const int32 Y0 = FMath::FloorToInt(Cy);
        const int32 X1 = FMath::Min(X0 + 1, W - 1);
        const int32 Y1 = FMath::Min(Y0 + 1, H - 1);
        const float Tx = Cx - float(X0);
        const float Ty = Cy - float(Y0);
        const float V00 = Grid[Y0 * W + X0];
        const float V10 = Grid[Y0 * W + X1];
        const float V01 = Grid[Y1 * W + X0];
        const float V11 = Grid[Y1 * W + X1];
        return FMath::Lerp(FMath::Lerp(V00, V10, Tx), FMath::Lerp(V01, V11, Tx), Ty);
    }

    static void BlurWalkableField(TArray<float>& Field, const TArray<uint8>& Mask, int32 W, int32 H, int32 Passes)
    {
        static constexpr float Kernel[5] = { 0.0625f, 0.25f, 0.375f, 0.25f, 0.0625f };
        TArray<float> Temp;
        Temp.SetNumUninitialized(W * H);
        for (int32 Pass = 0; Pass < Passes; ++Pass)
        {
            // Horizontal pass (strictly restricted to walkable cells so fog/scout NEVER bleeds through rock walls!)
            for (int32 r = 0; r < H; ++r)
            {
                const int32 RowBase = r * W;
                for (int32 c = 0; c < W; ++c)
                {
                    const int32 Idx = RowBase + c;
                    if (!Mask[Idx]) { Temp[Idx] = 0.f; continue; }
                    float Sum = 0.f, WSum = 0.f;
                    for (int32 k = -2; k <= 2; ++k)
                    {
                        const int32 nc = c + k;
                        if (nc >= 0 && nc < W && Mask[RowBase + nc])
                        {
                            const float w = Kernel[k + 2];
                            Sum += Field[RowBase + nc] * w;
                            WSum += w;
                        }
                    }
                    Temp[Idx] = (WSum > 1e-4f) ? (Sum / WSum) : Field[Idx];
                }
            }
            // Vertical pass
            for (int32 r = 0; r < H; ++r)
            {
                const int32 RowBase = r * W;
                for (int32 c = 0; c < W; ++c)
                {
                    const int32 Idx = RowBase + c;
                    if (!Mask[Idx]) { Field[Idx] = 0.f; continue; }
                    float Sum = 0.f, WSum = 0.f;
                    for (int32 k = -2; k <= 2; ++k)
                    {
                        const int32 nr = r + k;
                        if (nr >= 0 && nr < H && Mask[nr * W + c])
                        {
                            const float w = Kernel[k + 2];
                            Sum += Temp[nr * W + c] * w;
                            WSum += w;
                        }
                    }
                    Field[Idx] = (WSum > 1e-4f) ? (Sum / WSum) : Temp[Idx];
                }
            }
        }
    }
}

bool FColdSteelDungeonMap::FMineWalkableGrid::IsCellRevealed(FVector2D XY) const
{
    if (!bInitialized || W <= 0 || H <= 0 || !Bounds.IsInsideOrOn(XY)) return false;
    const int32 Col = FMath::FloorToInt((XY.Y - Bounds.Min.Y) / CellSize);
    const int32 Row = FMath::FloorToInt((Bounds.Max.X - XY.X) / CellSize);
    if (Col < 0 || Col >= W || Row < 0 || Row >= H) return false;
    const int32 Idx = Row * W + Col;
    return Walkable[Idx] != 0 && Revealed[Idx] != 0;
}

void FColdSteelDungeonMap::InitMineWalkableGrid()
{
    if (MineGrid.bInitialized || RoomNodes.IsEmpty()) return;

    FBox2D Full(ForceInit);
    for (const auto& Pair : RoomNodes)
    {
        if (Pair.Value.WorldBounds.IsValid)
        {
            Full += FVector2D(Pair.Value.WorldBounds.Min);
            Full += FVector2D(Pair.Value.WorldBounds.Max);
        }
    }
    for (const FColdSteelDungeonTunnelPath& TP : TunnelPaths)
    {
        for (const FVector2D& Pt : TP.CenterlineXY)
        {
            Full += Pt - FVector2D(TP.HalfWidthCm + 350.0);
            Full += Pt + FVector2D(TP.HalfWidthCm + 350.0);
        }
    }
    if (!Full.bIsValid) return;

    Full = Full.ExpandBy(800.0);
    const FVector2D Span = Full.GetSize();
    // Crisp fixed 35..38 cm resolution across the entire dungeon (tight cropped at texture shading time!)
    const double MaxDim = bHedgeMazeMode ? 1120.0 : 960.0;
    const int32 MaxGrid = bHedgeMazeMode ? 1152 : 980;
    const double Cell = FMath::Max(bHedgeMazeMode ? 38.0 : 35.0, FMath::Max(Span.X, Span.Y) / MaxDim);
    const int32 W = FMath::Clamp(FMath::CeilToInt(Span.Y / Cell), 32, MaxGrid);
    const int32 H = FMath::Clamp(FMath::CeilToInt(Span.X / Cell), 32, MaxGrid);

    // Snap Bounds exactly to (W * Cell, H * Cell) so texel projection matches Project() to sub-pixel accuracy!
    const FVector2D MinSnap(Full.Max.X - double(H) * Cell, Full.Min.Y);
    const FVector2D MaxSnap(Full.Max.X, Full.Min.Y + double(W) * Cell);

    MineGrid.Bounds = FBox2D(MinSnap, MaxSnap);
    MineGrid.CellSize = Cell;
    MineGrid.W = W;
    MineGrid.H = H;
    const int32 Total = W * H;
    MineGrid.Walkable.Init(0, Total);
    MineGrid.Revealed.Init(0, Total);
    MineGrid.FloorZ.Init(0.f, Total);
    MineGrid.OwnerNode.Init(MineSilhouetteInternal::OwnerUnset, Total);
    MineGrid.BakedRooms.Reset();
    MineGrid.BakedTunnels.Reset();
    MineGrid.RoomStats.Reset();
    MineGrid.ProcessedCrumbs = 0;
    MineGrid.WalkableCount = 0;
    MineGrid.RevealedCount = 0;
    MineGrid.bInitialized = true;
}

bool FColdSteelDungeonMap::BakeMineRoomWalkable(UWorld* World, const FColdSteelDungeonRoomNode& Room, const FCollisionQueryParams& Query)
{
    if (!MineGrid.bInitialized || !World || !Room.WorldBounds.IsValid) return false;

    const int32 W = MineGrid.W;
    const int32 H = MineGrid.H;
    const double Cell = MineGrid.CellSize;
    auto WorldToCell = [&](FVector2D XY, int32& OutC, int32& OutR) -> bool
    {
        OutC = FMath::FloorToInt((XY.Y - MineGrid.Bounds.Min.Y) / Cell);
        OutR = FMath::FloorToInt((MineGrid.Bounds.Max.X - XY.X) / Cell);
        return OutC >= 0 && OutC < W && OutR >= 0 && OutR < H;
    };
    auto CellToWorld = [&](int32 C, int32 R) -> FVector2D
    {
        return FVector2D(MineGrid.Bounds.Max.X - (double(R) + 0.5) * Cell, MineGrid.Bounds.Min.Y + (double(C) + 0.5) * Cell);
    };

    const FBox AllowedBox = Room.WorldBounds.ExpandBy(FVector(260.0, 260.0, 320.0));
    const FBox2D Allowed2D(FVector2D(AllowedBox.Min), FVector2D(AllowedBox.Max));

    // Build strictly INTERIOR candidate seeds (authored room anchors + InteriorCenter + concentric rings +
    // inward-shifted tunnel portals + player crumbs). Never scatter blind grid points outside inner walls!
    const FBox InnerSeedBox = Room.WorldBounds.ExpandBy(FVector(-90.0, -90.0, 260.0));
    const FBox2D InnerSeed2D(FVector2D(InnerSeedBox.Min), FVector2D(InnerSeedBox.Max));
    TArray<FVector, TInlineAllocator<96>> Seeds;
    for (const FVector& ExtraSeed : Room.ExtraBakeSeeds)
    {
        Seeds.Add(ExtraSeed);
    }
    Seeds.Add(Room.InteriorCenter);
    const double RingRadii[5] = { 120.0, 260.0, 420.0, 640.0, 880.0 };
    const int32 RingCount = bHedgeMazeMode ? 5 : 2;
    for (int32 ri = 0; ri < RingCount; ++ri)
    {
        const double Rad = RingRadii[ri];
        for (int32 k = 0; k < 8; ++k)
        {
            const double Ang = double(k) * (PI * 0.25);
            const FVector Cand = Room.InteriorCenter + FVector(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, 0.0);
            if (!bHedgeMazeMode || InnerSeed2D.IsInsideOrOn(FVector2D(Cand)))
            {
                Seeds.Add(Cand);
            }
        }
    }
    for (const FColdSteelDungeonTunnelPath& TP : TunnelPaths)
    {
        if (TP.FromNodeId == Room.NodeId && !TP.CenterlinePts.IsEmpty())
        {
            const FVector EndPt = TP.CenterlinePts[0];
            Seeds.Add(EndPt);
            const FVector2D InDir = FVector2D(Room.InteriorCenter - EndPt).GetSafeNormal();
            if (!InDir.IsNearlyZero()) Seeds.Add(EndPt + FVector(InDir.X * 180.0, InDir.Y * 180.0, 0.0));
        }
        if (TP.ToNodeId == Room.NodeId && !TP.CenterlinePts.IsEmpty())
        {
            const FVector EndPt = TP.CenterlinePts.Last();
            Seeds.Add(EndPt);
            const FVector2D InDir = FVector2D(Room.InteriorCenter - EndPt).GetSafeNormal();
            if (!InDir.IsNearlyZero()) Seeds.Add(EndPt + FVector(InDir.X * 180.0, InDir.Y * 180.0, 0.0));
        }
    }
    for (const FVector& Crumb : MineVisitCrumbs)
    {
        if (Allowed2D.IsInsideOrOn(FVector2D(Crumb))) Seeds.Add(Crumb);
    }

    TArray<int32> Queue;
    Queue.Reserve(1024);
    TSet<int32> VisitedLocal;
    VisitedLocal.Reserve(2048);

    auto IsBlockedByOtherRoomSeam = [&](FVector2D XY) -> bool
    {
        // Keep overlapping Camp(R8)/Split(R9) or adjacent rooms cleanly partitioned at the midpoint seam
        // so an unscouted/different room is not swallowed by this room's owner ID.
        const double MyDist2 = FVector2D::DistSquared(XY, FVector2D(Room.InteriorCenter));
        for (int32 AdjId : Room.AdjacentNodeIds)
        {
            if (const auto* Adj = RoomNodes.Find(AdjId))
            {
                if (Adj->WorldBounds.IsValid)
                {
                    const FBox2D Adj2D(FVector2D(Adj->WorldBounds.Min), FVector2D(Adj->WorldBounds.Max));
                    if (Adj2D.IsInsideOrOn(XY))
                    {
                        const double AdjDist2 = FVector2D::DistSquared(XY, FVector2D(Adj->InteriorCenter));
                        if (Adj->Visibility == EDungeonMapNodeVisibility::Hidden) return true;
                        if (AdjDist2 < MyDist2) return true;
                    }
                }
            }
        }
        return false;
    };

    auto RecordCell = [&](int32 Idx, double HitZ, FVector2D XY)
    {
        if (!MineGrid.Walkable[Idx])
        {
            MineGrid.Walkable[Idx] = 1;
            MineGrid.FloorZ[Idx] = float(HitZ);
            ++MineGrid.WalkableCount;
        }
        // Assign ownership to this room if unset or currently tunnel
        if (MineGrid.OwnerNode[Idx] == MineSilhouetteInternal::OwnerUnset || MineGrid.OwnerNode[Idx] < 0)
        {
            MineGrid.OwnerNode[Idx] = int16(Room.NodeId);
            auto& Stat = MineGrid.RoomStats.FindOrAdd(Room.NodeId);
            Stat.Bounds += XY;
            Stat.SumXY += XY;
            ++Stat.Count;
        }
    };

    for (const FVector& S : Seeds)
    {
        int32 sc = 0, sr = 0;
        if (!WorldToCell(FVector2D(S), sc, sr)) continue;
        const int32 Idx = sr * W + sc;
        if (VisitedLocal.Contains(Idx)) continue;
        const FVector2D XY = CellToWorld(sc, sr);
        if (!Allowed2D.IsInsideOrOn(XY) || IsBlockedByOtherRoomSeam(XY)) continue;

        double HitZ = 0.0;
        if (MineSilhouetteInternal::ProbeWalkableCell(World, Query, XY.X, XY.Y, S.Z, 220.0, 260.0, 240.0, HitZ))
        {
            VisitedLocal.Add(Idx);
            RecordCell(Idx, HitZ, XY);
            Queue.Add(Idx);
        }
    }

    static constexpr int32 DC[4] = { 1, -1, 0, 0 };
    static constexpr int32 DR[4] = { 0, 0, 1, -1 };
    int32 Head = 0;
    while (Head < Queue.Num())
    {
        const int32 CurIdx = Queue[Head++];
        const int32 CurR = CurIdx / W;
        const int32 CurC = CurIdx % W;
        const FVector2D CurXY = CellToWorld(CurC, CurR);
        const double CurZ = double(MineGrid.FloorZ[CurIdx]);

        for (int32 d = 0; d < 4; ++d)
        {
            const int32 NC = CurC + DC[d];
            const int32 NR = CurR + DR[d];
            if (NC < 0 || NC >= W || NR < 0 || NR >= H) continue;
            const int32 NIdx = NR * W + NC;
            if (VisitedLocal.Contains(NIdx)) continue;
            const FVector2D NXY = CellToWorld(NC, NR);
            if (!Allowed2D.IsInsideOrOn(NXY) || IsBlockedByOtherRoomSeam(NXY)) continue;

            double NextZ = 0.0;
            if (!MineSilhouetteInternal::ProbeWalkableCell(World, Query, NXY.X, NXY.Y, CurZ, 120.0, 130.0, 68.0, NextZ)) continue;
            if (!MineSilhouetteInternal::CanStepBetween(World, Query, CurXY.X, CurXY.Y, CurZ, NXY.X, NXY.Y, NextZ)) continue;

            VisitedLocal.Add(NIdx);
            RecordCell(NIdx, NextZ, NXY);
            Queue.Add(NIdx);
        }
    }
    return Queue.Num() > 0;
}

bool FColdSteelDungeonMap::BakeMineTunnelWalkable(UWorld* World, const FColdSteelDungeonTunnelPath& Tunnel, const FCollisionQueryParams& Query)
{
    if (!MineGrid.bInitialized || !World || Tunnel.CenterlinePts.Num() < 2) return false;

    const int32 W = MineGrid.W;
    const int32 H = MineGrid.H;
    const double Cell = MineGrid.CellSize;
    auto WorldToCell = [&](FVector2D XY, int32& OutC, int32& OutR) -> bool
    {
        OutC = FMath::FloorToInt((XY.Y - MineGrid.Bounds.Min.Y) / Cell);
        OutR = FMath::FloorToInt((MineGrid.Bounds.Max.X - XY.X) / Cell);
        return OutC >= 0 && OutC < W && OutR >= 0 && OutR < H;
    };
    auto CellToWorld = [&](int32 C, int32 R) -> FVector2D
    {
        return FVector2D(MineGrid.Bounds.Max.X - (double(R) + 0.5) * Cell, MineGrid.Bounds.Min.Y + (double(C) + 0.5) * Cell);
    };

    const double MaxCorridorDistSq = FMath::Square(Tunnel.HalfWidthCm + 240.0);
    const int16 TunnelOwner = int16(-(1 + Tunnel.TunnelId));

    TArray<int32> Queue;
    Queue.Reserve(512);
    TSet<int32> VisitedLocal;
    VisitedLocal.Reserve(1024);

    auto RecordCell = [&](int32 Idx, double HitZ)
    {
        if (!MineGrid.Walkable[Idx])
        {
            MineGrid.Walkable[Idx] = 1;
            MineGrid.FloorZ[Idx] = float(HitZ);
            ++MineGrid.WalkableCount;
        }
        if (MineGrid.OwnerNode[Idx] == MineSilhouetteInternal::OwnerUnset)
        {
            MineGrid.OwnerNode[Idx] = TunnelOwner;
        }
    };

    // Seed densely along the 3D tunnel centerline (+ slight left/right offsets) so curved/sloped passages merge seamlessly into both rooms!
    for (int32 i = 0; i + 1 < Tunnel.CenterlinePts.Num(); ++i)
    {
        const FVector A = Tunnel.CenterlinePts[i];
        const FVector B = Tunnel.CenterlinePts[i + 1];
        const double SegLen = FVector::Dist2D(A, B);
        const int32 Sub = FMath::Max(1, FMath::CeilToInt(SegLen / 100.0));
        const FVector2D Dir2D = FVector2D(B - A).GetSafeNormal();
        const FVector2D Perp(-Dir2D.Y, Dir2D.X);

        for (int32 s = 0; s <= Sub; ++s)
        {
            const FVector Pt = FMath::Lerp(A, B, double(s) / double(Sub));
            for (double Off : { 0.0, -65.0, 65.0 })
            {
                const FVector2D SeedXY = FVector2D(Pt) + Perp * Off;
                int32 sc = 0, sr = 0;
                if (!WorldToCell(SeedXY, sc, sr)) continue;
                const int32 Idx = sr * W + sc;
                if (VisitedLocal.Contains(Idx)) continue;
                const FVector2D XY = CellToWorld(sc, sr);
                double HitZ = 0.0;
                if (MineSilhouetteInternal::ProbeWalkableCell(World, Query, XY.X, XY.Y, Pt.Z, 200.0, 240.0, 220.0, HitZ))
                {
                    VisitedLocal.Add(Idx);
                    RecordCell(Idx, HitZ);
                    Queue.Add(Idx);
                }
            }
        }
    }

    static constexpr int32 DC[4] = { 1, -1, 0, 0 };
    static constexpr int32 DR[4] = { 0, 0, 1, -1 };
    int32 Head = 0;
    while (Head < Queue.Num())
    {
        const int32 CurIdx = Queue[Head++];
        const int32 CurR = CurIdx / W;
        const int32 CurC = CurIdx % W;
        const FVector2D CurXY = CellToWorld(CurC, CurR);
        const double CurZ = double(MineGrid.FloorZ[CurIdx]);

        for (int32 d = 0; d < 4; ++d)
        {
            const int32 NC = CurC + DC[d];
            const int32 NR = CurR + DR[d];
            if (NC < 0 || NC >= W || NR < 0 || NR >= H) continue;
            const int32 NIdx = NR * W + NC;
            if (VisitedLocal.Contains(NIdx)) continue;
            const FVector2D NXY = CellToWorld(NC, NR);

            double NearestZ = CurZ;
            if (MineSilhouetteInternal::DistSqPointToPolylineXY(NXY, Tunnel.CenterlineXY, NearestZ, Tunnel.CenterlinePts) > MaxCorridorDistSq)
            {
                continue;
            }
            double NextZ = 0.0;
            if (!MineSilhouetteInternal::ProbeWalkableCell(World, Query, NXY.X, NXY.Y, CurZ, 120.0, 130.0, 68.0, NextZ)) continue;
            if (FMath::Abs(NextZ - NearestZ) > 260.0) continue;
            if (!MineSilhouetteInternal::CanStepBetween(World, Query, CurXY.X, CurXY.Y, CurZ, NXY.X, NXY.Y, NextZ)) continue;

            VisitedLocal.Add(NIdx);
            RecordCell(NIdx, NextZ);
            Queue.Add(NIdx);
        }
    }
    return Queue.Num() > 0;
}

bool FColdSteelDungeonMap::RevealMineCrumbs(UWorld* World, const FCollisionQueryParams& Query, bool bReprocessAll)
{
    if (!MineGrid.bInitialized || !World || MineVisitCrumbs.IsEmpty()) return false;

    const int32 W = MineGrid.W;
    const int32 H = MineGrid.H;
    const double Cell = MineGrid.CellSize;
    const double SightRadiusCm = bHedgeMazeMode ? 1850.0 : 1250.0;
    const double SightRadiusSq = SightRadiusCm * SightRadiusCm;
    constexpr double FeetFreeRadiusSq = 180.0 * 180.0;
    const int32 CellRad = FMath::CeilToInt(SightRadiusCm / Cell);

    auto IsOwnerEligibleForReveal = [&](int16 CellOwner) -> bool
    {
        if (CellOwner >= 0)
        {
            return GetRoomVisibility(int32(CellOwner)) == EDungeonMapNodeVisibility::Visited;
        }
        if (CellOwner != MineSilhouetteInternal::OwnerUnset)
        {
            const int32 Tid = -(int32(CellOwner) + 1);
            if (TunnelPaths.IsValidIndex(Tid))
            {
                const auto& TP = TunnelPaths[Tid];
                const auto* FromNode = RoomNodes.Find(TP.FromNodeId);
                const auto* ToNode   = RoomNodes.Find(TP.ToNodeId);
                const bool bFromSecret = FromNode && IsSecretUnrevealedRole(FromNode->Role);
                const bool bToSecret   = ToNode && IsSecretUnrevealedRole(ToNode->Role);
                // Tunnels leading into a secret chamber (e.g. Stone Sentinel stairwell) stay hidden until the secret chamber itself is visited!
                if (bToSecret && !bFromSecret)
                {
                    return GetRoomVisibility(TP.ToNodeId) == EDungeonMapNodeVisibility::Visited;
                }
                if (bFromSecret && !bToSecret)
                {
                    return GetRoomVisibility(TP.FromNodeId) == EDungeonMapNodeVisibility::Visited;
                }
                return GetRoomVisibility(TP.FromNodeId) == EDungeonMapNodeVisibility::Visited
                    || GetRoomVisibility(TP.ToNodeId) == EDungeonMapNodeVisibility::Visited;
            }
        }
        return false;
    };

    bool bAnyNew = false;
    const int32 StartIdx = bReprocessAll ? 0 : MineGrid.ProcessedCrumbs;
    for (int32 ci = StartIdx; ci < MineVisitCrumbs.Num(); ++ci)
    {
        const FVector Crumb = MineVisitCrumbs[ci];
        const int32 CenterC = FMath::FloorToInt((Crumb.Y - MineGrid.Bounds.Min.Y) / Cell);
        const int32 CenterR = FMath::FloorToInt((MineGrid.Bounds.Max.X - Crumb.X) / Cell);
        const int32 C0 = FMath::Max(0, CenterC - CellRad);
        const int32 C1 = FMath::Min(W - 1, CenterC + CellRad);
        const int32 R0 = FMath::Max(0, CenterR - CellRad);
        const int32 R1 = FMath::Min(H - 1, CenterR + CellRad);
        const FVector Eye(Crumb.X, Crumb.Y, Crumb.Z + 132.0);

        for (int32 r = R0; r <= R1; ++r)
        {
            const double Wx = MineGrid.Bounds.Max.X - (double(r) + 0.5) * Cell;
            const int32 RowBase = r * W;
            for (int32 c = C0; c <= C1; ++c)
            {
                const int32 Idx = RowBase + c;
                if (!MineGrid.Walkable[Idx] || MineGrid.Revealed[Idx]) continue;
                if (!IsOwnerEligibleForReveal(MineGrid.OwnerNode[Idx])) continue;

                const double Wy = MineGrid.Bounds.Min.Y + (double(c) + 0.5) * Cell;
                const double Dx = Wx - Crumb.X;
                const double Dy = Wy - Crumb.Y;
                const double D2 = Dx * Dx + Dy * Dy;
                if (D2 > SightRadiusSq) continue;

                const double TargetZ = double(MineGrid.FloorZ[Idx]);
                if (FMath::Abs(TargetZ - Crumb.Z) > 360.0) continue;

                bool bClear = (D2 <= FeetFreeRadiusSq);
                if (!bClear)
                {
                    const FVector Target(Wx, Wy, TargetZ + 104.0);
                    bClear = !World->LineTraceTestByChannel(Eye, Target, ECC_Pawn, Query);
                }
                if (bClear)
                {
                    MineGrid.Revealed[Idx] = 1;
                    ++MineGrid.RevealedCount;
                    bAnyNew = true;
                }
            }
        }
    }
    MineGrid.ProcessedCrumbs = MineVisitCrumbs.Num();
    return bAnyNew;
}

bool FColdSteelDungeonMap::GetRoomWalkableBounds(int32 NodeId, FBox2D& OutBounds, FVector2D& OutCentroid) const
{
    if (const auto* Stat = MineGrid.RoomStats.Find(NodeId); Stat && Stat->Count > 0 && Stat->Bounds.bIsValid)
    {
        OutBounds = Stat->Bounds;
        OutCentroid = Stat->SumXY / double(Stat->Count);
        return true;
    }
    return false;
}

bool FColdSteelDungeonMap::BuildMineSilhouettePixels(
    UWorld* World,
    FBox2D& OutBounds,
    int32& OutTexW,
    int32& OutTexH,
    TArray<FColor>& OutPixels,
    const FColdSteelDungeonScoutPulse* PrePulseMask)
{
    if (!bMineCavernMode || !World || RoomNodes.IsEmpty()) return false;
    InitMineWalkableGrid();
    if (!MineGrid.bInitialized) return false;

    // Build shared collision query ignoring pawns, random event props, lockable portcullis gates
    // (so sealed boss/ambush gates never break corridor-to-room silhouette continuity) and non-blocking query volumes!
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MineSilhouetteBake), false);
    for (TActorIterator<APawn> It(World); It; ++It)
    {
        if (IsValid(*It)) Query.AddIgnoredActor(*It);
    }
    for (TActorIterator<ADungeonRandomEventNode> It(World); It; ++It)
    {
        if (IsValid(*It)) Query.AddIgnoredActor(*It);
    }
    for (TActorIterator<AMineCavernPortcullisGate> It(World); It; ++It)
    {
        if (IsValid(*It)) Query.AddIgnoredActor(*It);
    }
    auto IgnoreNonBlockingShapes = [&](AActor* OwnerActor)
    {
        if (!IsValid(OwnerActor)) return;
        TInlineComponentArray<UShapeComponent*> Shapes(OwnerActor);
        for (UShapeComponent* S : Shapes)
        {
            if (IsValid(S) && S->GetCollisionResponseToChannel(ECC_Pawn) != ECR_Block)
            {
                Query.AddIgnoredComponent(S);
            }
        }
    };
    IgnoreNonBlockingShapes(HedgeMazeSource.Get());
    IgnoreNonBlockingShapes(MineSource.Get());

    // 1) Bake walkable floor geometry on-demand ONLY for currently Visited or Scouted rooms & their connecting tunnels.
    //    Only mark as baked once non-empty walkable cells are confirmed (auto-retries if async physics wasn't ready yet!).
    bool bNewlyBaked = false;
    for (const auto& Pair : RoomNodes)
    {
        const FColdSteelDungeonRoomNode& RN = Pair.Value;
        if (RN.Visibility == EDungeonMapNodeVisibility::Hidden) continue;
        if (!MineGrid.BakedRooms.Contains(RN.NodeId))
        {
            if (BakeMineRoomWalkable(World, RN, Query))
            {
                MineGrid.BakedRooms.Add(RN.NodeId);
                bNewlyBaked = true;
            }
        }
    }
    for (const FColdSteelDungeonTunnelPath& TP : TunnelPaths)
    {
        const EDungeonMapNodeVisibility VA = GetRoomVisibility(TP.FromNodeId);
        const EDungeonMapNodeVisibility VB = GetRoomVisibility(TP.ToNodeId);
        if (VA == EDungeonMapNodeVisibility::Hidden || VB == EDungeonMapNodeVisibility::Hidden) continue;
        if (!MineGrid.BakedTunnels.Contains(TP.TunnelId))
        {
            if (BakeMineTunnelWalkable(World, TP, Query))
            {
                MineGrid.BakedTunnels.Add(TP.TunnelId);
                bNewlyBaked = true;
            }
        }
    }

    // 2) Update monotonic player War Fog LOS onto the 35 cm walkable silhouette cells
    RevealMineCrumbs(World, Query, bNewlyBaked);

    const int32 FullW = MineGrid.W;
    const int32 FullH = MineGrid.H;
    const double Cell = MineGrid.CellSize;

    // 3) Compute tight visible crop bounding box in grid coordinates (saves ~75% texture RAM & keeps razor-sharp 17.5 cm/texel!)
    int32 MinC = FullW, MaxC = -1, MinR = FullH, MaxR = -1;
    FBox2D TightVisibleBounds(ForceInit);
    double ElevSum = 0.0;
    int32 ElevCount = 0;

    auto ClassifyCell = [&](int32 FullIdx, bool& bOutVisible, bool& bOutExplored, uint8& OutScoutKind)
    {
        bOutVisible = false;
        bOutExplored = false;
        OutScoutKind = 0;
        if (!MineGrid.Walkable[FullIdx]) return;
        const int16 CellOwner = MineGrid.OwnerNode[FullIdx];
        bOutExplored = (MineGrid.Revealed[FullIdx] != 0);

        if (CellOwner >= 0)
        {
            const int32 RoomId = int32(CellOwner);
            if (PrePulseMask && PrePulseMask->NewlyRevealedNodes.Contains(RoomId))
            {
                return; // Hide newly revealed chambers in pre-pulse snapshot until expanding ripple reaches them!
            }
            if (const auto* RN = RoomNodes.Find(RoomId))
            {
                if (RN->Visibility == EDungeonMapNodeVisibility::Visited)
                {
                    bOutVisible = true;
                    if (!bOutExplored && RN->bScoutedByEvent)
                    {
                        OutScoutKind = (RN->Role == TEXT("stage_boss")) ? 3 : 2;
                    }
                }
                else if (RN->Visibility == EDungeonMapNodeVisibility::Scouted)
                {
                    bOutVisible = true;
                    const bool bWasEventScouted = RN->bScoutedByEvent
                        && !(PrePulseMask && PrePulseMask->UpgradedFromAdjacentNodes.Contains(RoomId));
                    OutScoutKind = (RN->Role == TEXT("stage_boss")) ? 3 : (bWasEventScouted ? 2 : 1);
                }
            }
        }
        else if (CellOwner != MineSilhouetteInternal::OwnerUnset)
        {
            const int32 Tid = -(int32(CellOwner) + 1);
            if (TunnelPaths.IsValidIndex(Tid))
            {
                const auto& TP = TunnelPaths[Tid];
                if (PrePulseMask && (PrePulseMask->NewlyRevealedNodes.Contains(TP.FromNodeId)
                    || PrePulseMask->NewlyRevealedNodes.Contains(TP.ToNodeId)))
                {
                    return; // Hide newly revealed connecting tunnels until ripple sweeps along them!
                }
                const auto* RA = RoomNodes.Find(TP.FromNodeId);
                const auto* RB = RoomNodes.Find(TP.ToNodeId);
                if (RA && RB && RA->Visibility != EDungeonMapNodeVisibility::Hidden && RB->Visibility != EDungeonMapNodeVisibility::Hidden)
                {
                    bOutVisible = true;
                    const bool bBothVisited = (RA->Visibility == EDungeonMapNodeVisibility::Visited && RB->Visibility == EDungeonMapNodeVisibility::Visited);
                    if (!bBothVisited)
                    {
                        const bool bBossEdge = (RA->Role == TEXT("stage_boss") || RB->Role == TEXT("stage_boss"));
                        const bool bAGold = (RA->Visibility == EDungeonMapNodeVisibility::Scouted && RA->bScoutedByEvent
                            && !(PrePulseMask && PrePulseMask->UpgradedFromAdjacentNodes.Contains(RA->NodeId)));
                        const bool bBGold = (RB->Visibility == EDungeonMapNodeVisibility::Scouted && RB->bScoutedByEvent
                            && !(PrePulseMask && PrePulseMask->UpgradedFromAdjacentNodes.Contains(RB->NodeId)));
                        OutScoutKind = bBossEdge ? 3 : ((bAGold || bBGold) ? 2 : 1);
                    }
                }
            }
        }
    };

    for (int32 r = 0; r < FullH; ++r)
    {
        const int32 rb = r * FullW;
        for (int32 c = 0; c < FullW; ++c)
        {
            bool bVis = false, bExp = false;
            uint8 Sct = 0;
            ClassifyCell(rb + c, bVis, bExp, Sct);
            if (!bVis) continue;
            if (c < MinC) MinC = c;
            if (c > MaxC) MaxC = c;
            if (r < MinR) MinR = r;
            if (r > MaxR) MaxR = r;
            if (bExp || Sct != 0)
            {
                const FVector2D XY(MineGrid.Bounds.Max.X - (double(r) + 0.5) * Cell, MineGrid.Bounds.Min.Y + (double(c) + 0.5) * Cell);
                TightVisibleBounds += XY;
                ElevSum += double(MineGrid.FloorZ[rb + c]);
                ++ElevCount;
            }
        }
    }
    if (MaxC < MinC || MaxR < MinR) return false;

    if (!PrePulseMask && TightVisibleBounds.bIsValid)
    {
        auto& FloorLayer = Layers.FindOrAdd(0);
        FloorLayer.Bounds = TightVisibleBounds.ExpandBy(450.0);
    }

    constexpr int32 PadCells = 8;
    const int32 CropC0 = FMath::Max(0, MinC - PadCells);
    const int32 CropC1 = FMath::Min(FullW - 1, MaxC + PadCells);
    const int32 CropR0 = FMath::Max(0, MinR - PadCells);
    const int32 CropR1 = FMath::Min(FullH - 1, MaxR + PadCells);
    const int32 W = CropC1 - CropC0 + 1;
    const int32 H = CropR1 - CropR0 + 1;
    const int32 Total = W * H;

    const FBox2D CropBounds(
        FVector2D(MineGrid.Bounds.Max.X - double(CropR1 + 1) * Cell, MineGrid.Bounds.Min.Y + double(CropC0) * Cell),
        FVector2D(MineGrid.Bounds.Max.X - double(CropR0) * Cell,     MineGrid.Bounds.Min.Y + double(CropC1 + 1) * Cell));

    TArray<uint8> RawVis;
    RawVis.Init(0, Total);
    TArray<float> FogField;
    FogField.Init(0.f, Total);
    TArray<float> ScoutBlue;
    ScoutBlue.Init(0.f, Total);
    TArray<float> ScoutGold;
    ScoutGold.Init(0.f, Total);
    TArray<float> ScoutBoss;
    ScoutBoss.Init(0.f, Total);
    TArray<float> CropElev;
    CropElev.Init(0.f, Total);

    for (int32 r = 0; r < H; ++r)
    {
        const int32 FullRow = (CropR0 + r) * FullW;
        const int32 CropRow = r * W;
        for (int32 c = 0; c < W; ++c)
        {
            const int32 FullIdx = FullRow + (CropC0 + c);
            const int32 Idx = CropRow + c;
            bool bVis = false, bExp = false;
            uint8 Sct = 0;
            ClassifyCell(FullIdx, bVis, bExp, Sct);
            if (!bVis) continue;
            RawVis[Idx] = 1;
            CropElev[Idx] = MineGrid.FloorZ[FullIdx];
            if (bExp) FogField[Idx] = 1.f;
            if (Sct == 1) ScoutBlue[Idx] = 1.f;
            else if (Sct == 2) ScoutGold[Idx] = 1.f;
            else if (Sct == 3) ScoutBoss[Idx] = 1.f;
        }
    }

    // 4) 1-pass morphological despeckle: fill isolated 1-cell noise pinholes (>=6 walkable neighbors) & prune 1-cell stray specks
    TArray<uint8> CleanVis = RawVis;
    for (int32 r = 1; r + 1 < H; ++r)
    {
        const int32 RowBase = r * W;
        for (int32 c = 1; c + 1 < W; ++c)
        {
            const int32 Idx = RowBase + c;
            int32 N8 = 0;
            float NeighborFog = 0.f, NeighborBlue = 0.f, NeighborGold = 0.f, NeighborBoss = 0.f, NeighborZ = 0.f;
            for (int32 dr = -1; dr <= 1; ++dr)
            {
                for (int32 dc = -1; dc <= 1; ++dc)
                {
                    if (dr == 0 && dc == 0) continue;
                    const int32 ni = (r + dr) * W + (c + dc);
                    if (RawVis[ni])
                    {
                        ++N8;
                        NeighborFog += FogField[ni];
                        NeighborBlue += ScoutBlue[ni];
                        NeighborGold += ScoutGold[ni];
                        NeighborBoss += ScoutBoss[ni];
                        NeighborZ += CropElev[ni];
                    }
                }
            }
            if (!RawVis[Idx] && N8 >= 6)
            {
                CleanVis[Idx] = 1;
                const float Inv = 1.f / float(N8);
                FogField[Idx] = NeighborFog * Inv;
                ScoutBlue[Idx] = NeighborBlue * Inv;
                ScoutGold[Idx] = NeighborGold * Inv;
                ScoutBoss[Idx] = NeighborBoss * Inv;
                CropElev[Idx] = NeighborZ * Inv;
            }
            else if (RawVis[Idx] && N8 <= 1)
            {
                CleanVis[Idx] = 0;
                FogField[Idx] = 0.f;
                ScoutBlue[Idx] = 0.f;
                ScoutGold[Idx] = 0.f;
                ScoutBoss[Idx] = 0.f;
            }
        }
    }

    // 5) Compute 2-pass Chamfer Signed Distance Field + 2-pass Gaussian SDF curve smoothing (zero pixel staircases!)
    constexpr float InfD = 64.f;
    TArray<float> DistOut, DistIn;
    DistOut.SetNumUninitialized(Total);
    DistIn.SetNumUninitialized(Total);
    for (int32 i = 0; i < Total; ++i)
    {
        DistOut[i] = CleanVis[i] ? 0.f : InfD;
        DistIn[i]  = CleanVis[i] ? InfD : 0.f;
    }
    auto Chamfer2Pass = [&](TArray<float>& D)
    {
        for (int32 r = 0; r < H; ++r)
        {
            const int32 rb = r * W;
            for (int32 c = 0; c < W; ++c)
            {
                float v = D[rb + c];
                if (c > 0) v = FMath::Min(v, D[rb + c - 1] + 1.f);
                if (r > 0)
                {
                    const int32 prb = (r - 1) * W;
                    v = FMath::Min(v, D[prb + c] + 1.f);
                    if (c > 0) v = FMath::Min(v, D[prb + c - 1] + 1.41421356f);
                    if (c + 1 < W) v = FMath::Min(v, D[prb + c + 1] + 1.41421356f);
                }
                D[rb + c] = v;
            }
        }
        for (int32 r = H - 1; r >= 0; --r)
        {
            const int32 rb = r * W;
            for (int32 c = W - 1; c >= 0; --c)
            {
                float v = D[rb + c];
                if (c + 1 < W) v = FMath::Min(v, D[rb + c + 1] + 1.f);
                if (r + 1 < H)
                {
                    const int32 nrb = (r + 1) * W;
                    v = FMath::Min(v, D[nrb + c] + 1.f);
                    if (c + 1 < W) v = FMath::Min(v, D[nrb + c + 1] + 1.41421356f);
                    if (c > 0) v = FMath::Min(v, D[nrb + c - 1] + 1.41421356f);
                }
                D[rb + c] = v;
            }
        }
    };
    Chamfer2Pass(DistOut);
    Chamfer2Pass(DistIn);

    TArray<float> Sdf;
    Sdf.SetNumUninitialized(Total);
    for (int32 i = 0; i < Total; ++i)
    {
        Sdf[i] = CleanVis[i] ? -(DistIn[i] - 0.5f) : (DistOut[i] - 0.5f);
    }
    // Melt 90-degree raster staircases into organic cavern curves (MineCavern: 2 passes)
    // or crisp rectilinear botanical courtyard walls (HedgeMaze: 1 pass so rectangular rooms stay razor-sharp!).
    MineSilhouetteInternal::SmoothField3x3(Sdf, W, H, bHedgeMazeMode ? 1 : 2);

    // 6) Smooth War Fog & Scout fields strictly inside walkable topology (zero bleed across solid rock walls!)
    MineSilhouetteInternal::BlurWalkableField(FogField, CleanVis, W, H, 2);
    MineSilhouetteInternal::BlurWalkableField(ScoutBlue, CleanVis, W, H, 1);
    MineSilhouetteInternal::BlurWalkableField(ScoutGold, CleanVis, W, H, 1);
    MineSilhouetteInternal::BlurWalkableField(ScoutBoss, CleanVis, W, H, 1);

    // Propagate Fog / Scout / Elev 2 cells outward across the perimeter wall so the 2x crisp contour line
    // inherits the exact fog visibility and tint of its adjacent walkable floor!
    auto ExtrapolateWallRing = [&](TArray<float>& Field)
    {
        TArray<float> Next = Field;
        for (int32 Pass = 0; Pass < 2; ++Pass)
        {
            for (int32 r = 1; r + 1 < H; ++r)
            {
                for (int32 c = 1; c + 1 < W; ++c)
                {
                    const int32 Idx = r * W + c;
                    if (CleanVis[Idx]) continue;
                    float Best = Next[Idx];
                    for (int32 dr = -1; dr <= 1; ++dr)
                    {
                        for (int32 dc = -1; dc <= 1; ++dc)
                        {
                            Best = FMath::Max(Best, Field[(r + dr) * W + (c + dc)]);
                        }
                    }
                    Next[Idx] = Best;
                }
            }
            Field = Next;
        }
    };
    ExtrapolateWallRing(FogField);
    ExtrapolateWallRing(ScoutBlue);
    ExtrapolateWallRing(ScoutGold);
    ExtrapolateWallRing(ScoutBoss);

    // 7) 2x supersampled anti-aliased RGBA shading (~17.5 cm/texel on tight crop!)
    const int32 TexW = W * 2;
    const int32 TexH = H * 2;
    OutTexW = TexW;
    OutTexH = TexH;
    OutBounds = CropBounds;
    OutPixels.SetNumUninitialized(TexW * TexH);

    const float MeanElev = (ElevCount > 0) ? float(ElevSum / double(ElevCount)) : 0.f;

    for (int32 py = 0; py < TexH; ++py)
    {
        const float Gy = (float(py) + 0.5f) * 0.5f - 0.5f;
        const double Wx = CropBounds.Max.X - (double(py) + 0.5) * (Cell * 0.5);
        const int32 RowBase = py * TexW;

        for (int32 px = 0; px < TexW; ++px)
        {
            const float Gx = (float(px) + 0.5f) * 0.5f - 0.5f;
            const float S = MineSilhouetteInternal::SampleBilinear(Sdf, W, H, Gx, Gy);
            if (S > 1.35f)
            {
                OutPixels[RowBase + px] = FColor(0, 0, 0, 0);
                continue;
            }

            const float Fog = FMath::Clamp(MineSilhouetteInternal::SampleBilinear(FogField, W, H, Gx, Gy), 0.f, 1.f);
            const float SB = FMath::Clamp(MineSilhouetteInternal::SampleBilinear(ScoutBlue, W, H, Gx, Gy), 0.f, 1.f);
            const float SG = FMath::Clamp(MineSilhouetteInternal::SampleBilinear(ScoutGold, W, H, Gx, Gy), 0.f, 1.f);
            const float SR = FMath::Clamp(MineSilhouetteInternal::SampleBilinear(ScoutBoss, W, H, Gx, Gy), 0.f, 1.f);
            const float ScoutVis = FMath::Clamp(FMath::Max3(SB, SG, SR), 0.f, 1.f);

            if (Fog < 0.015f && ScoutVis < 0.015f)
            {
                OutPixels[RowBase + px] = FColor(0, 0, 0, 0);
                continue;
            }

            const float Inside = 1.f - FMath::SmoothStep(-0.18f, 0.18f, S);
            const float WallContour = 1.f - FMath::SmoothStep(0.06f, 0.44f, FMath::Abs(S + 0.03f));
            const float OuterHalo = (1.f - FMath::SmoothStep(0.04f, 1.05f, S)) * (1.f - Inside);
            const float InnerBevel = FMath::SmoothStep(-2.8f, -0.15f, S);

            // Subtle elevation lift (+warm/-cool) so stepped platforms & sloped ramps carry cartographic depth
            const float Elev = MineSilhouetteInternal::SampleBilinear(CropElev, W, H, Gx, Gy);
            const float ElevShift = FMath::Clamp((Elev - MeanElev) / 600.f, -1.f, 1.f) * 7.f;

            // --- Layer A: Explored Walkable Silhouette ---
            // MineCavern: carved cool slate floor + luminous gold-ivory cavern contour.
            // HedgeMaze:  moody dark moss-slate botanical floor + moonlit silver-jade crisp labyrinth wall contour!
            const float BaseFillR = bHedgeMazeMode ? (44.f + ElevShift * 0.4f) : (56.f + ElevShift * 0.7f);
            const float BaseFillG = bHedgeMazeMode ? (58.f + ElevShift * 0.5f) : (63.f + ElevShift * 0.6f);
            const float BaseFillB = bHedgeMazeMode ? (51.f + ElevShift * 0.4f) : (74.f + ElevShift * 0.3f);
            const float BevelR    = bHedgeMazeMode ? 24.f : 33.f;
            const float BevelG    = bHedgeMazeMode ? 36.f : 39.f;
            const float BevelB    = bHedgeMazeMode ? 32.f : 48.f;
            const float ExpFillR  = FMath::Lerp(BaseFillR, BevelR, InnerBevel * 0.58f);
            const float ExpFillG  = FMath::Lerp(BaseFillG, BevelG, InnerBevel * 0.58f);
            const float ExpFillB  = FMath::Lerp(BaseFillB, BevelB, InnerBevel * 0.58f);

            float ExpR = 8.f, ExpG = 10.f, ExpB = 13.f;
            float ExpA = OuterHalo * 0.76f;
            if (Inside > 0.001f)
            {
                ExpR = FMath::Lerp(ExpR, ExpFillR, Inside);
                ExpG = FMath::Lerp(ExpG, ExpFillG, Inside);
                ExpB = FMath::Lerp(ExpB, ExpFillB, Inside);
                ExpA = FMath::Max(ExpA, Inside * 0.94f);
            }
            if (WallContour > 0.001f)
            {
                const float ContR = bHedgeMazeMode ? 186.f : 218.f;
                const float ContG = bHedgeMazeMode ? 216.f : 202.f;
                const float ContB = bHedgeMazeMode ? 194.f : 162.f;
                ExpR = FMath::Lerp(ExpR, ContR, WallContour);
                ExpG = FMath::Lerp(ExpG, ContG, WallContour);
                ExpB = FMath::Lerp(ExpB, ContB, WallContour);
                ExpA = FMath::Max(ExpA, WallContour * 0.97f);
            }
            const float FogSmooth = FMath::SmoothStep(0.02f, 0.90f, Fog);
            ExpA *= FogSmooth;

            // --- Layer B: Scouted Walkable Silhouette (translucent real cavern silhouette + clean dashed perimeter contour!) ---
            float SctR = 0.f, SctG = 0.f, SctB = 0.f, SctA = 0.f;
            if (ScoutVis > 0.015f && FogSmooth < 0.98f)
            {
                const double Wy = CropBounds.Min.Y + (double(px) + 0.5) * (Cell * 0.5);
                const float DashWave = float(FMath::Sin((Wx + Wy) * 0.0185));
                const float DashMask = FMath::SmoothStep(-0.28f, 0.08f, DashWave);
                const float SctLine = WallContour * DashMask;

                float FillR = 44.f, FillG = 72.f, FillB = 106.f, FillAlpha = 0.35f;
                float RimR = 148.f, RimG = 204.f, RimB = 246.f, RimAlpha = 0.90f;
                if (SR >= SG && SR >= SB)
                {
                    FillR = 118.f; FillG = 38.f; FillB = 42.f; FillAlpha = 0.40f;
                    RimR = 248.f; RimG = 102.f; RimB = 92.f; RimAlpha = 0.95f;
                }
                else if (SG >= SB)
                {
                    FillR = 108.f; FillG = 86.f; FillB = 40.f; FillAlpha = 0.37f;
                    RimR = 240.f; RimG = 204.f; RimB = 126.f; RimAlpha = 0.93f;
                }

                SctR = FMath::Lerp(FillR, RimR, SctLine);
                SctG = FMath::Lerp(FillG, RimG, SctLine);
                SctB = FMath::Lerp(FillB, RimB, SctLine);
                SctA = FMath::Max(Inside * FillAlpha, SctLine * RimAlpha) * ScoutVis;
            }

            // Porter-Duff "Explored over Scouted" alpha composite
            const float OutA = ExpA + SctA * (1.f - ExpA);
            if (OutA <= 0.004f)
            {
                OutPixels[RowBase + px] = FColor(0, 0, 0, 0);
                continue;
            }
            const float InvOutA = 1.f / OutA;
            const float FinalR = (ExpR * ExpA + SctR * SctA * (1.f - ExpA)) * InvOutA;
            const float FinalG = (ExpG * ExpA + SctG * SctA * (1.f - ExpA)) * InvOutA;
            const float FinalB = (ExpB * ExpA + SctB * SctA * (1.f - ExpA)) * InvOutA;
            OutPixels[RowBase + px] = FColor(
                uint8(FMath::Clamp(FMath::RoundToInt(FinalR), 0, 255)),
                uint8(FMath::Clamp(FMath::RoundToInt(FinalG), 0, 255)),
                uint8(FMath::Clamp(FMath::RoundToInt(FinalB), 0, 255)),
                uint8(FMath::Clamp(FMath::RoundToInt(OutA * 255.f), 0, 255)));
        }
    }
    return true;
}

bool FColdSteelDungeonMap::BuildMineScoutPulseOverlay(
    UWorld* World,
    FBox2D& OutBounds,
    int32& OutTexW,
    int32& OutTexH,
    TArray<FColor>& OutContourPixels,
    TArray<FColor>& OutFillPixels,
    TArray<FMineScoutContourLoop>& OutLoops)
{
    OutBounds = FBox2D(ForceInit);
    OutTexW = 0;
    OutTexH = 0;
    OutContourPixels.Reset();
    OutFillPixels.Reset();
    OutLoops.Reset();

    if (!bMineCavernMode || !World || !MineGrid.bInitialized || ActiveScoutPulse.Serial == 0 || ActiveScoutPulse.NodeHops.IsEmpty())
    {
        return false;
    }

    const int32 FullW = MineGrid.W;
    const int32 FullH = MineGrid.H;
    const double Cell = MineGrid.CellSize;
    if (FullW <= 2 || FullH <= 2) return false;

    TSet<int32> HighlightTunnelSet;
    for (int32 Tid : ActiveScoutPulse.HighlightTunnels)
    {
        HighlightTunnelSet.Add(Tid);
    }

    auto IsPulseCell = [&](int32 FullIdx, int32& OutNodeId, int32& OutHop) -> bool
    {
        OutNodeId = INDEX_NONE;
        OutHop = 1;
        if (!MineGrid.Walkable[FullIdx]) return false;
        const int16 CellOwner = MineGrid.OwnerNode[FullIdx];
        if (CellOwner >= 0)
        {
            if (const int32* HopPtr = ActiveScoutPulse.NodeHops.Find(int32(CellOwner)))
            {
                OutNodeId = int32(CellOwner);
                OutHop = *HopPtr;
                return true;
            }
            return false;
        }
        if (CellOwner != MineSilhouetteInternal::OwnerUnset)
        {
            const int32 Tid = -(int32(CellOwner) + 1);
            if (HighlightTunnelSet.Contains(Tid) && TunnelPaths.IsValidIndex(Tid))
            {
                const auto& TP = TunnelPaths[Tid];
                const int32* HopA = ActiveScoutPulse.NodeHops.Find(TP.FromNodeId);
                const int32* HopB = ActiveScoutPulse.NodeHops.Find(TP.ToNodeId);
                OutNodeId = HopA ? TP.FromNodeId : (HopB ? TP.ToNodeId : INDEX_NONE);
                OutHop = (HopA && HopB) ? FMath::Min(*HopA, *HopB) : (HopA ? *HopA : (HopB ? *HopB : 1));
                return true;
            }
        }
        return false;
    };

    int32 MinC = FullW, MaxC = -1, MinR = FullH, MaxR = -1;
    TMap<int32, double> ExactMinDist;
    TMap<int32, double> ExactMaxDist;
    double ExactGlobalMaxDist = 1400.0;
    for (int32 r = 0; r < FullH; ++r)
    {
        const int32 rb = r * FullW;
        const double Wx = MineGrid.Bounds.Max.X - (double(r) + 0.5) * Cell;
        for (int32 c = 0; c < FullW; ++c)
        {
            int32 NodeId = INDEX_NONE, Hop = 1;
            if (!IsPulseCell(rb + c, NodeId, Hop)) continue;
            if (c < MinC) MinC = c;
            if (c > MaxC) MaxC = c;
            if (r < MinR) MinR = r;
            if (r > MaxR) MaxR = r;
            const double Wy = MineGrid.Bounds.Min.Y + (double(c) + 0.5) * Cell;
            const double DistCm = FVector2D::Distance(ActiveScoutPulse.OriginXY, FVector2D(Wx, Wy));
            if (DistCm > ExactGlobalMaxDist) ExactGlobalMaxDist = DistCm;
            if (NodeId != INDEX_NONE && MineGrid.OwnerNode[rb + c] >= 0)
            {
                if (double* Mn = ExactMinDist.Find(NodeId)) *Mn = FMath::Min(*Mn, DistCm);
                else ExactMinDist.Add(NodeId, DistCm);
                if (double* Mx = ExactMaxDist.Find(NodeId)) *Mx = FMath::Max(*Mx, DistCm);
                else ExactMaxDist.Add(NodeId, DistCm);
            }
        }
    }
    if (MaxC < MinC || MaxR < MinR) return false;

    // Refine exact walkable radial arrival distances so the circular wavefront & room labels lock 1:1 to real cavern geometry!
    for (const auto& Pair : ActiveScoutPulse.NodeHops)
    {
        const int32 NodeId = Pair.Key;
        FBox2D WB(ForceInit);
        FVector2D WC = FVector2D::ZeroVector;
        if (GetRoomWalkableBounds(NodeId, WB, WC))
        {
            ActiveScoutPulse.NodeCenterDistCm.Add(NodeId, FVector2D::Distance(ActiveScoutPulse.OriginXY, WC));
        }
        if (const double* Mn = ExactMinDist.Find(NodeId)) ActiveScoutPulse.NodeMinDistCm.Add(NodeId, *Mn);
        if (const double* Mx = ExactMaxDist.Find(NodeId)) ActiveScoutPulse.NodeMaxDistCm.Add(NodeId, *Mx);
    }
    ActiveScoutPulse.MaxWaveRadiusCm = FMath::Max(1600.0, ExactGlobalMaxDist + 420.0);

    constexpr int32 PadCells = 10;
    const int32 CropC0 = FMath::Max(0, MinC - PadCells);
    const int32 CropC1 = FMath::Min(FullW - 1, MaxC + PadCells);
    const int32 CropR0 = FMath::Max(0, MinR - PadCells);
    const int32 CropR1 = FMath::Min(FullH - 1, MaxR + PadCells);
    const int32 W = CropC1 - CropC0 + 1;
    const int32 H = CropR1 - CropR0 + 1;
    const int32 Total = W * H;

    const FBox2D CropBounds(
        FVector2D(MineGrid.Bounds.Max.X - double(CropR1 + 1) * Cell, MineGrid.Bounds.Min.Y + double(CropC0) * Cell),
        FVector2D(MineGrid.Bounds.Max.X - double(CropR0) * Cell,     MineGrid.Bounds.Min.Y + double(CropC1 + 1) * Cell));

    TArray<uint8> RawMask;
    RawMask.Init(0, Total);
    TArray<int32> CropNode;
    CropNode.Init(INDEX_NONE, Total);
    TArray<int32> CropHop;
    CropHop.Init(1, Total);

    for (int32 r = 0; r < H; ++r)
    {
        const int32 FullRow = (CropR0 + r) * FullW;
        const int32 CropRow = r * W;
        for (int32 c = 0; c < W; ++c)
        {
            int32 NodeId = INDEX_NONE, Hop = 1;
            if (IsPulseCell(FullRow + (CropC0 + c), NodeId, Hop))
            {
                const int32 Idx = CropRow + c;
                RawMask[Idx] = 1;
                CropNode[Idx] = NodeId;
                CropHop[Idx] = Hop;
            }
        }
    }

    // 1-pass despeckle matching BuildMineSilhouettePixels so contours sit flush on the cavern walls
    TArray<uint8> CleanMask = RawMask;
    for (int32 r = 1; r + 1 < H; ++r)
    {
        const int32 rb = r * W;
        for (int32 c = 1; c + 1 < W; ++c)
        {
            const int32 Idx = rb + c;
            int32 N8 = 0;
            int32 BestNode = CropNode[Idx];
            int32 BestHop = CropHop[Idx];
            for (int32 dr = -1; dr <= 1; ++dr)
            {
                for (int32 dc = -1; dc <= 1; ++dc)
                {
                    if (dr == 0 && dc == 0) continue;
                    const int32 ni = (r + dr) * W + (c + dc);
                    if (RawMask[ni])
                    {
                        ++N8;
                        if (BestNode == INDEX_NONE) { BestNode = CropNode[ni]; BestHop = CropHop[ni]; }
                    }
                }
            }
            if (!RawMask[Idx] && N8 >= 6)
            {
                CleanMask[Idx] = 1;
                CropNode[Idx] = BestNode;
                CropHop[Idx] = BestHop;
            }
            else if (RawMask[Idx] && N8 <= 1)
            {
                CleanMask[Idx] = 0;
            }
        }
    }

    // 2-pass Chamfer SDF + 2-pass curve smoothing (identical smooth walls as MineSilhouette!)
    constexpr float InfD = 64.f;
    TArray<float> DistOut, DistIn;
    DistOut.SetNumUninitialized(Total);
    DistIn.SetNumUninitialized(Total);
    for (int32 i = 0; i < Total; ++i)
    {
        DistOut[i] = CleanMask[i] ? 0.f : InfD;
        DistIn[i]  = CleanMask[i] ? InfD : 0.f;
    }
    auto Chamfer2Pass = [&](TArray<float>& D)
    {
        for (int32 r = 0; r < H; ++r)
        {
            const int32 rb = r * W;
            for (int32 c = 0; c < W; ++c)
            {
                float v = D[rb + c];
                if (c > 0) v = FMath::Min(v, D[rb + c - 1] + 1.f);
                if (r > 0)
                {
                    const int32 prb = (r - 1) * W;
                    v = FMath::Min(v, D[prb + c] + 1.f);
                    if (c > 0) v = FMath::Min(v, D[prb + c - 1] + 1.41421356f);
                    if (c + 1 < W) v = FMath::Min(v, D[prb + c + 1] + 1.41421356f);
                }
                D[rb + c] = v;
            }
        }
        for (int32 r = H - 1; r >= 0; --r)
        {
            const int32 rb = r * W;
            for (int32 c = W - 1; c >= 0; --c)
            {
                float v = D[rb + c];
                if (c + 1 < W) v = FMath::Min(v, D[rb + c + 1] + 1.f);
                if (r + 1 < H)
                {
                    const int32 nrb = (r + 1) * W;
                    v = FMath::Min(v, D[nrb + c] + 1.f);
                    if (c + 1 < W) v = FMath::Min(v, D[nrb + c + 1] + 1.41421356f);
                    if (c > 0) v = FMath::Min(v, D[nrb + c - 1] + 1.41421356f);
                }
                D[rb + c] = v;
            }
        }
    };
    Chamfer2Pass(DistOut);
    Chamfer2Pass(DistIn);

    TArray<float> Sdf;
    Sdf.SetNumUninitialized(Total);
    for (int32 i = 0; i < Total; ++i)
    {
        Sdf[i] = CleanMask[i] ? -(DistIn[i] - 0.5f) : (DistOut[i] - 0.5f);
    }
    MineSilhouetteInternal::SmoothField3x3(Sdf, W, H, 2);

    // 1) Rasterize 2x supersampled Bold Golden Contour & Interior Golden Pulse Wash textures!
    const int32 TexW = W * 2;
    const int32 TexH = H * 2;
    OutTexW = TexW;
    OutTexH = TexH;
    OutBounds = CropBounds;
    OutContourPixels.SetNumUninitialized(TexW * TexH);
    OutFillPixels.SetNumUninitialized(TexW * TexH);

    for (int32 py = 0; py < TexH; ++py)
    {
        const float Gy = (float(py) + 0.5f) * 0.5f - 0.5f;
        const int32 RowBase = py * TexW;
        for (int32 px = 0; px < TexW; ++px)
        {
            const float Gx = (float(px) + 0.5f) * 0.5f - 0.5f;
            const float S = MineSilhouetteInternal::SampleBilinear(Sdf, W, H, Gx, Gy);

            // Bold luminous golden room contour ribbon (wide amber bloom + crisp bright imperial gold + white-gold core)
            const float AbsS = FMath::Abs(S);
            if (AbsS > 3.2f)
            {
                OutContourPixels[RowBase + px] = FColor(0, 0, 0, 0);
            }
            else
            {
                const float WideGlow  = 1.f - FMath::SmoothStep(0.35f, 3.05f, AbsS);
                const float MidRibbon = 1.f - FMath::SmoothStep(0.18f, 1.05f, AbsS);
                const float HotCore   = 1.f - FMath::SmoothStep(0.04f, 0.42f, AbsS);

                const float R = FMath::Lerp(FMath::Lerp(255.f, 255.f, MidRibbon), 255.f, HotCore);
                const float G = FMath::Lerp(FMath::Lerp(166.f, 220.f, MidRibbon), 250.f, HotCore);
                const float B = FMath::Lerp(FMath::Lerp(34.f,  102.f, MidRibbon), 214.f, HotCore);
                const float A = FMath::Clamp(FMath::Max3(WideGlow * 0.62f, MidRibbon * 0.96f, HotCore), 0.f, 1.f);
                OutContourPixels[RowBase + px] = FColor(
                    uint8(FMath::Clamp(FMath::RoundToInt(R), 0, 255)),
                    uint8(FMath::Clamp(FMath::RoundToInt(G), 0, 255)),
                    uint8(FMath::Clamp(FMath::RoundToInt(B), 0, 255)),
                    uint8(FMath::Clamp(FMath::RoundToInt(A * 255.f), 0, 255)));
            }

            // Radiant golden room interior wash (brightest along the inner wall perimeter, luminous warm gold core)
            const float Inside = 1.f - FMath::SmoothStep(-0.15f, 0.15f, S);
            if (Inside <= 0.005f)
            {
                OutFillPixels[RowBase + px] = FColor(0, 0, 0, 0);
            }
            else
            {
                const float RimLift = FMath::SmoothStep(-5.0f, -0.15f, S);
                const float FillA = Inside * FMath::Lerp(0.36f, 0.86f, RimLift);
                const float R = FMath::Lerp(232.f, 255.f, RimLift);
                const float G = FMath::Lerp(172.f, 224.f, RimLift);
                const float B = FMath::Lerp(48.f,  112.f, RimLift);
                OutFillPixels[RowBase + px] = FColor(
                    uint8(FMath::Clamp(FMath::RoundToInt(R), 0, 255)),
                    uint8(FMath::Clamp(FMath::RoundToInt(G), 0, 255)),
                    uint8(FMath::Clamp(FMath::RoundToInt(B), 0, 255)),
                    uint8(FMath::Clamp(FMath::RoundToInt(FillA * 255.f), 0, 255)));
            }
        }
    }

    // 2) Extract exact Marching-Squares Iso-0.0 world-space contour loops for racing vector gold sparks!
    struct FMSeg
    {
        FVector2D A;
        FVector2D B;
        int32 NodeId;
        int32 Hop;
        bool bUsed;
    };
    TArray<FMSeg> Segs;
    Segs.Reserve(1024);

    auto GridToWorld = [&](double Gx, double Gy) -> FVector2D
    {
        return FVector2D(
            CropBounds.Max.X - (Gy + 0.5) * Cell,
            CropBounds.Min.Y + (Gx + 0.5) * Cell);
    };

    auto InterpEdge = [&](double x0, double y0, float v0, double x1, double y1, float v1) -> FVector2D
    {
        const float Den = v1 - v0;
        const float T = (FMath::Abs(Den) > 1e-5f) ? FMath::Clamp(-v0 / Den, 0.f, 1.f) : 0.5f;
        return GridToWorld(FMath::Lerp(x0, x1, double(T)), FMath::Lerp(y0, y1, double(T)));
    };

    // Standard 16-case Marching Squares table (edges: 0=Top(TL-TR), 1=Right(TR-BR), 2=Bottom(BR-BL), 3=Left(BL-TL))
    static constexpr int8 MsCases[16][5] = {
        { -1, -1, -1, -1, 0 }, // 0
        {  3,  2, -1, -1, 1 }, // 1: BL inside
        {  2,  1, -1, -1, 1 }, // 2: BR inside
        {  3,  1, -1, -1, 1 }, // 3: BL+BR
        {  1,  0, -1, -1, 1 }, // 4: TR inside
        {  3,  0,  1,  2, 2 }, // 5: BL+TR saddle
        {  2,  0, -1, -1, 1 }, // 6: BR+TR
        {  3,  0, -1, -1, 1 }, // 7: BL+BR+TR
        {  0,  3, -1, -1, 1 }, // 8: TL inside
        {  0,  2, -1, -1, 1 }, // 9: TL+BL
        {  0,  1,  2,  3, 2 }, // 10: TL+BR saddle
        {  0,  1, -1, -1, 1 }, // 11: TL+BL+BR
        {  1,  3, -1, -1, 1 }, // 12: TL+TR
        {  1,  2, -1, -1, 1 }, // 13: TL+TR+BL
        {  2,  3, -1, -1, 1 }, // 14: TL+TR+BR
        { -1, -1, -1, -1, 0 }, // 15: all inside
    };

    for (int32 r = 0; r + 1 < H; ++r)
    {
        for (int32 c = 0; c + 1 < W; ++c)
        {
            const int32 iTL = r * W + c;
            const int32 iTR = r * W + (c + 1);
            const int32 iBR = (r + 1) * W + (c + 1);
            const int32 iBL = (r + 1) * W + c;
            const float vTL = Sdf[iTL];
            const float vTR = Sdf[iTR];
            const float vBR = Sdf[iBR];
            const float vBL = Sdf[iBL];

            int32 Mask = 0;
            if (vBL < 0.f) Mask |= 1;
            if (vBR < 0.f) Mask |= 2;
            if (vTR < 0.f) Mask |= 4;
            if (vTL < 0.f) Mask |= 8;
            const int32 SegCount = MsCases[Mask][4];
            if (SegCount == 0) continue;

            int32 CellNode = CropNode[iTL];
            int32 CellHop = CropHop[iTL];
            if (CellNode == INDEX_NONE) { CellNode = CropNode[iTR]; CellHop = CropHop[iTR]; }
            if (CellNode == INDEX_NONE) { CellNode = CropNode[iBR]; CellHop = CropHop[iBR]; }
            if (CellNode == INDEX_NONE) { CellNode = CropNode[iBL]; CellHop = CropHop[iBL]; }

            auto EdgePt = [&](int32 EdgeId) -> FVector2D
            {
                switch (EdgeId)
                {
                case 0: return InterpEdge(c, r, vTL, c + 1, r, vTR);
                case 1: return InterpEdge(c + 1, r, vTR, c + 1, r + 1, vBR);
                case 2: return InterpEdge(c + 1, r + 1, vBR, c, r + 1, vBL);
                default: return InterpEdge(c, r + 1, vBL, c, r, vTL);
                }
            };

            for (int32 s = 0; s < SegCount; ++s)
            {
                const FVector2D PA = EdgePt(MsCases[Mask][s * 2]);
                const FVector2D PB = EdgePt(MsCases[Mask][s * 2 + 1]);
                if (FVector2D::DistSquared(PA, PB) > 4.0)
                {
                    Segs.Add({ PA, PB, CellNode, CellHop, false });
                }
            }
        }
    }

    // Stitch marching-squares segments into ordered smooth contour loops via spatial hash (O(N)!)
    auto PtKey = [](const FVector2D& P) -> FIntPoint
    {
        return FIntPoint(FMath::RoundToInt(P.X * 0.25), FMath::RoundToInt(P.Y * 0.25)); // 4 cm quantization
    };
    TMultiMap<FIntPoint, int32> EndpointMap;
    EndpointMap.Reserve(Segs.Num() * 2);
    for (int32 i = 0; i < Segs.Num(); ++i)
    {
        EndpointMap.Add(PtKey(Segs[i].A), i);
        EndpointMap.Add(PtKey(Segs[i].B), i);
    }

    auto FindNextSeg = [&](const FVector2D& CurPt, int32& OutSegIdx, FVector2D& OutNextPt) -> bool
    {
        const FIntPoint BaseK = PtKey(CurPt);
        double BestD2 = 225.0; // 15 cm snap tolerance
        OutSegIdx = INDEX_NONE;
        for (int32 dx = -1; dx <= 1; ++dx)
        {
            for (int32 dy = -1; dy <= 1; ++dy)
            {
                TArray<int32, TInlineAllocator<8>> Bucket;
                EndpointMap.MultiFind(FIntPoint(BaseK.X + dx, BaseK.Y + dy), Bucket);
                for (int32 Cand : Bucket)
                {
                    if (Segs[Cand].bUsed) continue;
                    const double dA = FVector2D::DistSquared(CurPt, Segs[Cand].A);
                    const double dB = FVector2D::DistSquared(CurPt, Segs[Cand].B);
                    if (dA < BestD2) { BestD2 = dA; OutSegIdx = Cand; OutNextPt = Segs[Cand].B; }
                    if (dB < BestD2) { BestD2 = dB; OutSegIdx = Cand; OutNextPt = Segs[Cand].A; }
                }
            }
        }
        return OutSegIdx != INDEX_NONE;
    };

    for (int32 StartIdx = 0; StartIdx < Segs.Num(); ++StartIdx)
    {
        if (Segs[StartIdx].bUsed) continue;
        Segs[StartIdx].bUsed = true;

        TArray<FVector2D> Chain;
        Chain.Reserve(128);
        Chain.Add(Segs[StartIdx].A);
        Chain.Add(Segs[StartIdx].B);
        int32 LoopNode = Segs[StartIdx].NodeId;
        int32 LoopHop = Segs[StartIdx].Hop;

        // Walk forward
        for (int32 Guard = 0; Guard < 4096; ++Guard)
        {
            int32 NextIdx = INDEX_NONE;
            FVector2D NextPt;
            if (!FindNextSeg(Chain.Last(), NextIdx, NextPt)) break;
            Segs[NextIdx].bUsed = true;
            Chain.Add(NextPt);
            if (FVector2D::DistSquared(Chain.Last(), Chain[0]) < 225.0 && Chain.Num() >= 8) break;
        }
        // Walk backward if not already closed
        bool bClosed = (Chain.Num() >= 8 && FVector2D::DistSquared(Chain.Last(), Chain[0]) < 400.0);
        if (!bClosed)
        {
            TArray<FVector2D> Prefix;
            for (int32 Guard = 0; Guard < 4096; ++Guard)
            {
                int32 PrevIdx = INDEX_NONE;
                FVector2D PrevPt;
                const FVector2D Head = Prefix.IsEmpty() ? Chain[0] : Prefix.Last();
                if (!FindNextSeg(Head, PrevIdx, PrevPt)) break;
                Segs[PrevIdx].bUsed = true;
                Prefix.Add(PrevPt);
            }
            if (!Prefix.IsEmpty())
            {
                Algo::Reverse(Prefix);
                Prefix.Append(Chain);
                Chain = MoveTemp(Prefix);
                bClosed = (Chain.Num() >= 8 && FVector2D::DistSquared(Chain.Last(), Chain[0]) < 400.0);
            }
        }

        if (Chain.Num() < 8) continue;

        // Decimate to ~75 cm vertex spacing for ultra-fast, smooth 60fps Slate rendering
        TArray<FVector2D> Compact;
        Compact.Reserve(Chain.Num() / 2 + 2);
        Compact.Add(Chain[0]);
        for (int32 i = 1; i + 1 < Chain.Num(); ++i)
        {
            if (FVector2D::DistSquared(Compact.Last(), Chain[i]) >= 5200.0)
            {
                Compact.Add(Chain[i]);
            }
        }
        if (bClosed)
        {
            if (FVector2D::DistSquared(Compact.Last(), Compact[0]) < 900.0 && Compact.Num() > 4)
            {
                Compact.Pop();
            }
        }
        else
        {
            Compact.Add(Chain.Last());
        }
        if (Compact.Num() < 5) continue;

        // 1-pass Laplacian curve smoothing so the golden ribbon glides smoothly along curved cavern walls
        TArray<FVector2D> Smooth = Compact;
        const int32 N = Compact.Num();
        for (int32 i = 0; i < N; ++i)
        {
            if (!bClosed && (i == 0 || i == N - 1)) continue;
            const FVector2D Prev = Compact[(i + N - 1) % N];
            const FVector2D Next = Compact[(i + 1) % N];
            Smooth[i] = Compact[i] * 0.56 + (Prev + Next) * 0.22;
        }
        if (bClosed)
        {
            const FVector2D ClosePt = Smooth[0];
            Smooth.Add(ClosePt);
        }

        FMineScoutContourLoop Loop;
        Loop.NodeId = LoopNode;
        Loop.Hop = LoopHop;
        Loop.bClosed = bClosed;
        Loop.WorldPoints = MoveTemp(Smooth);
        OutLoops.Add(MoveTemp(Loop));
    }

    return true;
}

void FColdSteelDungeonMap::DebugBindHedgeMazeAndReveal(AHedgeMazeDungeonGenerator& HedgeGen, bool bRevealAllRooms)
{
    BindHedgeMaze(HedgeGen);
    if (bRevealAllRooms)
    {
        for (auto& Pair : RoomNodes)
        {
            Pair.Value.Visibility = EDungeonMapNodeVisibility::Visited;
            MineVisitCrumbs.Add(Pair.Value.InteriorCenter);
            for (const FVector& Seed : Pair.Value.ExtraBakeSeeds)
            {
                MineVisitCrumbs.Add(Seed);
            }
        }
        for (const FColdSteelDungeonTunnelPath& TP : TunnelPaths)
        {
            for (int32 i = 0; i + 1 < TP.CenterlinePts.Num(); ++i)
            {
                for (double T : { 0.2, 0.5, 0.8 })
                {
                    MineVisitCrumbs.Add(FMath::Lerp(TP.CenterlinePts[i], TP.CenterlinePts[i + 1], T));
                }
            }
        }
    }
    else
    {
        // Simulate spawning at Entry Camp (Node 0) so Camp00 is Visited and HM_Warmup is Scouted!
        MarkRoomNodeVisited(0);
        MineVisitCrumbs.Add(FVector(-840.0, -40.0, 0.0));
        MineVisitCrumbs.Add(FVector(0.0, 0.0, 0.0));
    }
    ++Revision;
}
