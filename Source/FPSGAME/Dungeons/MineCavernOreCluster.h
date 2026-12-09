#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MineCavernOreCluster.generated.h"

class UStaticMeshComponent;
struct FProductionResource;

/**
 * White Cliffs Quarry Cavern — Large-Room Ore Vein Cluster (R10 / R11 / R12 ONLY).
 *
 * Design contract:
 * - Spawned ONLY inside the 3 Large Rooms (R10 Turntable Hall, R11 Gantry Hall, R12 Boss Cathedral);
 *   ZERO nodes are ever spawned in small transition rooms (M1..M8) or curved tunnels (T01..T10).
 * - Every node sits in a physics-verified perimeter alcove strictly off main & flank navigation lanes
 *   and outside combat/pillar/event/water keepout zones.
 * - Fresh on EVERY dungeon entry: runtime-only health & replicated DepletedMask bitfield, ZERO writes
 *   to persistent profile RockHealth / RockDepletedDay.
 * - Uses V2 3D embedded-ore meshes with MI_OreHost_Cavern override on Slot 0 (zero surface soil blend).
 */
UCLASS()
class FPSGAME_API AMineCavernOreCluster : public AActor
{
    GENERATED_BODY()

public:
    AMineCavernOreCluster();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    /** Configured by AMineCavernDungeonGenerator immediately after spawn at the room's WorldTf. */
    void ConfigureRoom(FName InRoomCode, int32 InSeed, bool bEditorPreview);

    /** Re-run perimeter floor snap on non-authority clients once room terrain has materialized. */
    void RebuildFloorSnapIfNeeded();

    /** Resolve a pickaxe hit on one of this cluster's StaticMeshComponents into an FProductionResource. */
    bool ResolveNodeHit(const UPrimitiveComponent* HitComponent, FProductionResource& OutResource, FString& OutReason) const;

    /** Runtime-only remaining health ratio [0..1] for NodeIndex (resets every dungeon run). */
    float GetNodeHealthRatio(int32 NodeIndex) const;
    void SetNodeHealthRatio(int32 NodeIndex, float NewRatio);
    bool IsNodeDepleted(int32 NodeIndex) const;

    /** Called by authority/standalone when a node is mined to 0 HP: hides mesh, disables collision, triggers burst VFX. */
    void DepleteNode(int32 NodeIndex, const FVector& ImpactPoint, uint32 ImpactSeed);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastNodeBroken(int32 NodeIndex, FVector_NetQuantize ImpactPoint, uint32 ImpactSeed);

    UPROPERTY(ReplicatedUsing = OnRep_RoomConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernOre")
    FName RoomCode;

    UPROPERTY(ReplicatedUsing = OnRep_RoomConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernOre")
    int32 ClusterSeed = 0;

    UPROPERTY(ReplicatedUsing = OnRep_DepletedMask, VisibleAnywhere, Category = "CavernOre")
    uint32 DepletedMask = 0;

    /** Read-only summary JSON of spawned node world positions & mineral types (for headless QA & inspection). */
    UFUNCTION(BlueprintPure, Category = "CavernOre")
    FString GetPlacementManifestJson() const;

protected:
    virtual void BeginPlay() override;

private:
    struct FRuntimeNode
    {
        int32 Index = 0;
        FString OreDefinition; // copper_ore / silver_ore / gold_ore (iron_ore is exclusive to Redridge Iron Mine)
        FSoftObjectPath MeshPath;
        FVector LocalPos = FVector::ZeroVector;
        float LocalYawDeg = 0.f;
        float Scale = 1.f;
        uint32 Seed = 0;
        FString ZoneLabel;
        float HealthRatio = 1.f;
        float FootprintReliefCm = 0.f;
        float BuriedRootCm = 0.f;
    };

    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMeshComponent>> NodeMeshes;

    TArray<FRuntimeNode> Nodes;
    bool bBuilt = false;
    bool bFloorSnapped = false;
    bool bEditorPreviewMode = false;

    UFUNCTION()
    void OnRep_RoomConfig();

    UFUNCTION()
    void OnRep_DepletedMask();

    void BuildNodes();
    void ApplyDepletedVisibility();
};
