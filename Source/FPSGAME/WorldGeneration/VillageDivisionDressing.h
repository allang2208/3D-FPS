#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "VillageDivisionDressing.generated.h"

class ATemperateHillsWorld;
struct FTemperateVillageSite;
class AFPSWeatherManager;
class UDecalComponent;
class UHierarchicalInstancedStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;

/**
 * VillageLayoutV2-R1 ("The Division" grounded spatial & storytelling pass for the Normandy village):
 *   - 7 conflict-free curated zones (V2-A East Street wall-huggers & shoulder cover, V2-B West Gate
 *     garrison checkpoint, V2-C East Gate tight flank checkpoint, V2-D1 Tailor Lane oak archway +
 *     stepping stones, V2-D2 Gunshop target & ammo wayfinding, V2-E1 NW cart-repair & firewood shed,
 *     V2-E2 SW carpenter timber & supply annex).
 *   - Built-in Hard Keep-Out Safety Guard strictly protects High-Energy Crystal (R=5.5m), Tavern
 *     3-wagon forecourt, East/West wagon corridors, Stable Yard/CartLane, all 14 buildings, widened
 *     high-wall ramparts, and stone yard walls.
 *   - Multiplayer & DedicatedServer safe: solid tactical cover ISMs (BlockAll + NavMesh) build
 *     deterministically on BOTH Server and Clients; decals, ivy, stepping stones, VergeR58 pebbles/
 *     weeds, and the 3 compliant dusk/night hanging lanterns + fake volumetric cones run client-side only.
 *   - Reversible at runtime via CVar `fps.Hills.VillageDivisionV2 0/1`.
 */
UCLASS()
class FPSGAME_API UVillageDivisionDressing : public USceneComponent
{
    GENERATED_BODY()
public:
    UVillageDivisionDressing();

    /** Preload blocking cover meshes on BOTH Server and Client during Ring-0 settlement I/O. */
    static void AddBlockingAssetPaths(TArray<FSoftObjectPath>& Paths);

    /** Preload client-only visual accents, decals, and lantern IES/cone assets. */
    static void AddVisualAssetPaths(TArray<FSoftObjectPath>& Paths);

    void InitializeForWorld(ATemperateHillsWorld& InWorld);
    void Refresh();
    void ClearAll();

    /** Editor/QA helper: runs the exact same C++ layout + FHardKeepoutGuard inside L_AbandonedVillage. */
    UFUNCTION(BlueprintCallable, Category="Hills|Village")
    static UVillageDivisionDressing* BuildPreviewInLevel(AActor* HostActor, float GroundZ = -3.0f);

    /** Editor/QA helper: drives the 3 checkpoint/archway lanterns & cones for Sunny/Rainy/Night D3D12 QA. */
    UFUNCTION(BlueprintCallable, Category="Hills|Village")
    void SetPreviewLightingState(float NightFactor, float Wetness);

protected:
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    struct FCheckpointLantern
    {
        TWeakObjectPtr<UPointLightComponent> Light;
        float BaseIntensity = 2.65f;
        float IgniteHour = 16.95f;
        float ExtinguishHour = 5.85f;
        float LastAppliedIntensity = -1.0f;
        float LastAppliedSpecular = -1.0f;
    };

    void BuildLayoutForSite(const FTemperateVillageSite& Site, TFunctionRef<double(double, double)> SampleZ, bool bDedicated, bool bBuildSolid, bool bWantVisual);
    void ApplyLanternState(float Hour, float Wetness, float Rain, bool bForce, float OverrideIgnition = -1.0f);
    void UpdateLanternLighting(bool bForce);
    AFPSWeatherManager* ResolveWeatherManager();

    TWeakObjectPtr<ATemperateHillsWorld> HillsWorld;
    TWeakObjectPtr<AFPSWeatherManager> CachedWeather;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UInstancedStaticMeshComponent>> SolidCoverGroups;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UInstancedStaticMeshComponent>> VisualGroups;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UDecalComponent>> GroundDecals;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UPointLightComponent>> LanternLights;

    UPROPERTY(Transient)
    TObjectPtr<UHierarchicalInstancedStaticMeshComponent> VolumetricConeISM;

    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> VolumetricConeMID;

    TArray<FCheckpointLantern> LanternStates;
    float LastConeFogFactor = -1.0f;

    uint32 LastSolidHash = 0;
    bool bHasBuiltSolid = false;
    bool bHasBuiltVisual = false;
    int32 LastCvarEnabled = -1;
};
