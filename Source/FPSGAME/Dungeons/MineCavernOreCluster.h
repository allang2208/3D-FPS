#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MineCavernOreCluster.generated.h"

class UStaticMeshComponent;
struct FProductionResource;

/**
 * White Cliffs Quarry Cavern — Harvestable Ore & Magic Crystal Vein Cluster.
 *
 * Design contract (2026-12-20):
 * - Metal Ore Veins (R10 / R11 / R12, 15 dry-floor alcoves): spawns ONLY Iron (iron_ore),
 *   Copper (copper_ore), and very low probability Silver (silver_ore) using the 2K PBR Nanite
 *   outcrop pool (SM_LS_Rock_0{0..3}A_{Iron,Copper,Silver}). Strictly NO Platinum and NO Gold.
 * - Crystal Rooms (M18/M20/M22/M24/M26 & T1/T5): reachable floor/low-wall SM_CAV_OreSpiderCrystal_*
 *   outcrops (local Z <= 300 cm) promoted from decorative HISM into pickaxe-harvestable magic_crystal_ore
 *   veins with lightweight ISM crystal chip/shatter VFX & SFX (high ceiling crystals stay decorative HISM).
 * - Fresh on EVERY dungeon entry: runtime-only health & replicated 64-bit DepletedMask bitfield,
 *   ZERO writes to persistent profile RockHealth / RockDepletedDay.
 */
UCLASS()
class FPSGAME_API AMineCavernOreCluster : public AActor
{
    GENERATED_BODY()

public:
    AMineCavernOreCluster();

    /** Shared filter contract between MineCavernDungeonGenerator HISM skipping and OreCluster crystal spawning. */
    static constexpr double MaxHarvestableCrystalLocalZ = 300.0;
    static bool IsHarvestableCrystalMeshPath(const FString& MeshPath);
    static bool RoomHasHarvestableCrystals(FName InRoomCode);
    static bool RoomHasMetalOres(FName InRoomCode);
    static bool RoomHasAnyOres(FName InRoomCode);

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

    /** Called on non-lethal pickaxe strikes to trigger crystal chip sparks & chime on magic_crystal_ore nodes. */
    void NotifyNodeStruck(int32 NodeIndex, const FVector& ImpactPoint);

    /** Called by authority/standalone when a node is mined to 0 HP: hides mesh, disables collision, triggers burst VFX. */
    void DepleteNode(int32 NodeIndex, const FVector& ImpactPoint, uint32 ImpactSeed);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastCrystalStruck(FVector_NetQuantize ImpactPoint, uint32 ImpactSeed);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastNodeBroken(int32 NodeIndex, FVector_NetQuantize ImpactPoint, uint32 ImpactSeed, bool bIsCrystal);

    UPROPERTY(ReplicatedUsing = OnRep_RoomConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernOre")
    FName RoomCode;

    UPROPERTY(ReplicatedUsing = OnRep_RoomConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernOre")
    int32 ClusterSeed = 0;

    UPROPERTY(ReplicatedUsing = OnRep_DepletedMask, VisibleAnywhere, Category = "CavernOre")
    uint64 DepletedMask = 0;

    /** Read-only summary JSON of spawned node world positions & mineral types (for headless QA & inspection). */
    UFUNCTION(BlueprintPure, Category = "CavernOre")
    FString GetPlacementManifestJson() const;

protected:
    virtual void BeginPlay() override;

private:
    struct FRuntimeNode
    {
        int32 Index = 0;
        FString OreDefinition; // iron_ore / copper_ore / silver_ore / magic_crystal_ore
        FSoftObjectPath MeshPath;
        FVector LocalPos = FVector::ZeroVector;
        float LocalYawDeg = 0.f;
        float Scale = 1.f;
        uint32 Seed = 0;
        FString ZoneLabel;
        float HealthRatio = 1.f;
        float FootprintReliefCm = 0.f;
        float BuriedRootCm = 0.f;
        bool bIsCrystalVein = false;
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
