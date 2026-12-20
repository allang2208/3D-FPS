#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ForestAquaticEcosystem.generated.h"

class AForestVillageRegion;
class UAnimSequence;
class USkeletalMesh;
class USkeletalMeshComponent;

/**
 * Client-side Emerald Lake & East Stream aquatic ecosystem & 3D fish-schooling AI.
 *
 * Synthesizes proven open-source Boids & Fish-Schooling architectures:
 *   - EncodedWorlds/Boids       : UE C++ flock manager, per-habitat school presets, soft home containment
 *   - SebLague/Boids            : perception vs separation radii, SteerTowards clamping, multi-whisker avoidance
 *   - sarckk/boids & Boids3D    : zero-allocation intrusive 3D Spatial Hash Grid (O(N) neighbor lookup)
 *   - OpenSteer / FlockAI       : smooth forage wander, player/wade spook & panic cascade, velocity banking
 *   - FPSGAME Hydrology Layer   : direct 1 m RiverLake bathymetry & FlowDir Rheotaxis station-holding
 *
 * Multiplayer & Performance:
 *   - Never spawned on NM_DedicatedServer (pure client-side ambient wildlife, 0 replication bandwidth).
 *   - Distance-culled at 135 m (zero tick & zero visible meshes when player is in Village / Quarry / Mine).
 *   - Zero per-frame heap allocations; uses 4-LOD SK_FC_RiverTrout with shadow/RT/DF/decal disabled.
 */
UCLASS(ClassGroup=(WorldGeneration), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UForestAquaticEcosystemComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UForestAquaticEcosystemComponent();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;

    /** Editor/Commandlet QA helper: initializes schools and steps simulation around FocusWorldLocation for live capture. */
    int32 RunDeterministicQAPreview(const FVector& FocusWorldLocation, float SimSeconds = 1.5f);

    /** Returns summary counts by ecological stratum (PierShallows, MidLake, DeepLake, EastStream). */
    void GetZonePopulationCounts(int32& OutPierShallows, int32& OutMidLake, int32& OutDeepLake, int32& OutEastStream) const;

    /** Claims the closest free swimming trout near BobberWorldPos for seamless fishing interaction (returns AgentIndex or INDEX_NONE). */
    int32 EngageNearestFishForBobber(const FVector& BobberWorldPos, float SearchRadiusCm, FVector& OutFishStartPos, float& OutFishScale);

    /** Releases a previously claimed trout back into its school (fleeing if escaped, or respawning at school home if caught). */
    void ReleaseEngagedFish(int32 AgentIndex, bool bWasCaught, const FVector& ReleasePos);

private:
    enum class EHabitatZone : uint8
    {
        PierAndShallows = 0, // Emerald Lake sunlit pier pilings & rocky shallows (52..155 cm depth)
        MidLakeShelf    = 1, // Emerald Lake open mid-shelf roaming schools (155..325 cm depth)
        DeepLakeCore    = 2, // Emerald Lake deep basin sparse trophy trout (> 325 cm depth)
        EastStreamPools = 3, // East Stream stratified deeper creek pools (>= 34 cm, upstream Rheotaxis)
    };

    struct FSchoolConfig
    {
        EHabitatZone Zone = EHabitatZone::MidLakeShelf;
        FVector2D HomeXY = FVector2D::ZeroVector;
        FVector2D ForageTargetXY = FVector2D::ZeroVector;
        float HomeRadiusCm = 1400.f;
        float MinSafeDepthCm = 46.f;
        float CruiseSpeedCmS = 78.f;
        float MaxBurstSpeedCmS = 245.f;
        float PerceptionRadiusCm = 240.f;
        float SeparationRadiusCm = 66.f;
        float NextTargetTimer = 0.f;
        bool bIsStream = false;
    };

    struct FFishAgent
    {
        int32 SchoolIndex = 0;
        EHabitatZone Zone = EHabitatZone::MidLakeShelf;
        FVector Position = FVector::ZeroVector;
        FVector Velocity = FVector::ForwardVector;
        FVector Forward = FVector::ForwardVector;
        float Scale = 1.f;
        float PreferredDepthFrac = 0.48f; // Depth band below WaterZ (0.25=upper, 0.72=lower)
        float WanderPhase = 0.f;
        float SpookLevel = 0.f;           // [0..1] predator/player flee intensity
        float BankRollDeg = 0.f;
        float PitchDeg = 0.f;
        float AnimPhaseOffset = 0.f;
        bool bUsingFastAnim = false;
        bool bActiveVisible = false;
        bool bEngagedByAngler = false;
        TWeakObjectPtr<USkeletalMeshComponent> MeshComp;
    };

    void InitializeEcosystem(bool bForceAllVisible = false);
    void ShutdownEcosystem();
    void StepSimulation(float DeltaTime, const FVector& ViewerLoc, const FVector& SpookOrigin, float SpookSpeedCmS, bool bHasSpookSource, bool bForceActiveNearViewer);
    void RebuildSpatialHash();
    void UpdateFishComponentPose(FFishAgent& Fish, bool bShouldBeVisible, float SwimSpeedCmS, float StreamSpeedCmS);
    void RefreshSchoolForageTargets(float DeltaTime);
    bool ResolveViewerAndPlayer(FVector& OutViewerLoc, FVector& OutPlayerLoc, float& OutPlayerSpeedCmS, bool& OutHasPlayer) const;

    // Intrusive zero-allocation Spatial Hash Grid (256 buckets, 220 cm cell size)
    static constexpr int32 HashBucketCount = 256;
    static constexpr float HashCellSizeCm = 220.f;
    static FORCEINLINE int32 ComputeCellBucket(const FVector& Pos)
    {
        const int32 CX = FMath::FloorToInt(Pos.X / HashCellSizeCm);
        const int32 CY = FMath::FloorToInt(Pos.Y / HashCellSizeCm);
        const uint32 H = (uint32(CX) * 73856093u) ^ (uint32(CY) * 19349663u);
        return int32(H & (HashBucketCount - 1));
    }

    TWeakObjectPtr<AForestVillageRegion> OwnerRegion;
    UPROPERTY(Transient) TObjectPtr<USkeletalMesh> FishMesh = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimSwimIdle = nullptr;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> AnimSwimFast = nullptr;
    UPROPERTY(Transient) TArray<TObjectPtr<USkeletalMeshComponent>> FishMeshComponents;

    TArray<FSchoolConfig> Schools;
    TArray<FFishAgent> FishAgents;
    int32 SpatialBucketHead[HashBucketCount];
    TArray<int32> SpatialNextAgent;

    FRandomStream SimRng;
    FVector2D AquaticBoundsMinXY = FVector2D::ZeroVector;
    FVector2D AquaticBoundsMaxXY = FVector2D::ZeroVector;
    bool bHasAquaticBounds = false;
    bool bAnyFishActive = false;
    bool bInitialized = false;
    bool bEditorQAPreviewMode = false;
    float DebugLogAccum = 0.f;
};
