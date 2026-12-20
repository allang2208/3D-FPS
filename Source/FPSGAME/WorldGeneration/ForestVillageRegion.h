#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TemperateForestWater.h"
#include "ForestVillageRegion.generated.h"

class ALandscapeProxy;
class UInstancedStaticMeshComponent;
class UMaterialFunction;
class UMaterialInterface;
class UMaterial;
class UMaterialExpression;
class AForestGrassCell;
class AForestPlainsGrassCell;
struct FPCGContext;
class UPCGGraph;
class UStaticMesh;

class UDynamicMeshComponent;
class UAudioComponent;

USTRUCT()
struct FForestRiverLakeSample
{
    GENERATED_BODY()
    bool bWet = false;
    bool bIsLake = false;
    bool bDeepBarrier = false;
    double WaterZCm = 0.;
    double DepthCm = 0.;
    FVector2D FlowDir = FVector2D(1., 0.);
    float SpeedCmS = 0.f;
};

USTRUCT()
struct FForestVillagePoolSite
{
    GENERATED_BODY()
    UPROPERTY() FIntPoint OriginM = FIntPoint::ZeroValue;
    UPROPERTY() double WaterZ = 0.;
    UPROPERTY() TArray<FIntPoint> Cells;
};

// Authoring sites in world cm: X, Y, yaw in degrees, scale. Height is fitted at each bake.
USTRUCT()
struct FForestTalusVariant
{
    GENERATED_BODY()
    UPROPERTY() TObjectPtr<UStaticMesh> Mesh;
    UPROPERTY() TArray<FVector4f> Hills;
    UPROPERTY() TArray<FVector4f> Road;
};

// The PCG spawn point is the origin of its hydrology tile, in world centimetres.
UCLASS()
class FPSGAME_API AForestVillagePoolSurface : public AActor
{
    GENERATED_BODY()
public:
    AForestVillagePoolSurface();
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void BeginPlay() override;
    void UseWaterMaterial(UMaterialInterface* Material);
private:
    void BuildSurface();
    UPROPERTY() TObjectPtr<UDynamicMeshComponent> Water;
};

// The sample is indexed in absolute map coordinates. The original Landscape and the
// village platform stay in their own owners; this actor contains the surrounding ground.
UCLASS()
class FPSGAME_API AForestVillageRegion : public AActor
{
    GENERATED_BODY()
public:
    AForestVillageRegion();
    UPROPERTY(EditAnywhere, Category="Forest village|Surface") TObjectPtr<UMaterialInterface> VillageLoessDetail;
    UPROPERTY(EditAnywhere, Category="Forest village|Surface") TObjectPtr<UMaterialInterface> VillageStableEntryWear;
    UPROPERTY(EditAnywhere, Category="Forest village|Quarry") TSoftObjectPtr<UWorld> QuarryLevel;
    UPROPERTY(EditAnywhere, Category="Forest village|Quarry") FVector QuarryOrigin=FVector::ZeroVector;
    UPROPERTY(EditAnywhere, Category="Forest village|FishingCabin") TSoftObjectPtr<UWorld> FishingCabinLevel;
    UPROPERTY(EditAnywhere, Category="Forest village|FishingCabin") FVector FishingCabinOrigin=FVector(-29600.0,50200.0,-615.0);
    ULevel* GetVisibleFishingCabinLevel() const;
    bool IsFishingCabinRestored() const { return GetVisibleFishingCabinLevel()!=nullptr; }
    double GroundHeight(double X, double Y) const;
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallCliffExposure(const FString& Directory, UStaticMesh* Ledge, UStaticMesh* Shelf);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallCliffTalus(const FString& SitesFile, UStaticMesh* Fine, UStaticMesh* Fragment);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    static bool WriteCliffLandscapeLayer(class ALandscape* Landscape, const FString& DeltaFile);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    static bool BuildSceneryNaniteMesh(UStaticMesh* Mesh, UMaterialInterface* PackedTerrainMaterial);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    static bool BuildReferenceLandscapeNanite(ALandscapeProxy* Landscape);
    UFUNCTION(BlueprintPure, Category="Forest village|Authoring")
    FTransform FitFloorDecal(double X, double Y, double YawDegrees, double Scale) const;
    bool HasGround() const;
    double MapRoadWeight(double X,double Y) const;
    FVector2f ReferencePaintAt(int32 I,int32 J) const;
    UMaterialInterface* GetReferenceSurface() const { return ReferenceSurface; }
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool BakeReferenceSurface(const FString& Directory,UMaterialInterface* Material);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool BakeMapRoads(const FString& Directory);
    bool HasSitedHill() const { return SettlementOffsets.Num()!=0; }
    FIntPoint GetSettlementMinM() const { return SettlementMinM; }
    double GetSettlementDatumCm() const { return SettlementDatumCm; }
    double DressingOffsetCm(double X,double Y) const;
    int32 SettlementOffsetCm(int32 I,int32 J) const;
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallHillSite(const FString& Directory,FIntPoint MinM,double DatumCm);
#if WITH_EDITOR
    static UMaterialInterface* HillsGrassMaterial(UStaticMesh* Mesh);
#endif
    const FVector4f* HarvestTreeSite(FIntPoint Cell) const { return HarvestTreeSites.Find(Cell); }
    bool ReplacesStudyRock(const FVector& Pos) const { return ReplacedStudyRocks.Contains(FIntPoint(FMath::RoundToInt32(Pos.X),FMath::RoundToInt32(Pos.Y))); }
    bool ReplacesStudyTree(const FVector& Pos) const;
    UMaterialInterface* GetGateSurface() const { return GateSurface; }
    FVector2f GetGatePaint(int32 Column, int32 Row) const;
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    static bool BuildSurfaceFunction(UMaterialInterface* Palette, UMaterialFunction* Function);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    static bool CopyGateMaterialInputs(UMaterial* Original, UMaterialExpression* Attributes);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool ApplySurfaceSample(const FString& Directory, UMaterialInterface* Surface,
        UMaterialInterface* Transition, UMaterialInterface* Gate);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    static bool ExportForestSurface(ALandscapeProxy* Landscape, const FString& Filename);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool BakeGround(const FString& Directory);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool BakeVegetation(const FString& PointsFile, const TArray<UInstancedStaticMeshComponent*>& StudyMeshes, FName OnlyTheme=NAME_None);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallGrassCover(const FString& MaskFile, bool bMaskOnly=false);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool BakeWoodlandPools(const FString& Directory,int32 Seed);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    void SetRiverSurface(UMaterialInterface* Material);
    UMaterialInterface* GetRiverSurface() const { return RiverSurface; }
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallRiverLake(const FString& Directory, UMaterialInterface* WaterMaterial);
    bool HasRiverLake() const { return RiverLakeSize.X > 1 && RiverLakeSize.Y > 1 && RiverLakeDepthCm.Num() == RiverLakeSize.X * RiverLakeSize.Y; }
    bool SampleRiverLake(double X, double Y, FForestRiverLakeSample& Out) const;
    bool IsRiverLakeWet(double X, double Y) const;
    bool IntersectRiverLakeSegment(const FVector& Start, const FVector& End, FVector& OutPos, FVector& OutNormal) const;
    void ApplyRiverLakeWaterMaterial(UMaterialInterface* Material);
    FIntPoint GetRiverLakeOriginM() const { return RiverLakeOriginM; }
    FIntPoint GetRiverLakeSize() const { return RiverLakeSize; }
    float GetRiverLakeWaterZCm() const { return RiverLakeWaterZCm; }
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    int32 SpawnAquaticEcosystemPreview(FVector FocusWorldLocation, float SimSeconds = 1.5f);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    int32 RunHangingFishSwayPreview(float SimRainIntensity, float SimulatedPlayerSpeedCmS, float SimSeconds, float& OutMaxDeflectionDeg);
    FVector2D GetRiverLabelXYCm() const { return RiverLabelXYCm; }
    FVector2D GetLakeLabelXYCm() const { return LakeLabelXYCm; }
    // Eastern High-Grassland Plains Expansion (Plains-R1/R3, Y in [704..1728] m + Swale Meadow Ponds)
    FBox2D GetWorldBounds() const;
    bool HasPlains() const { return PlainsSizeM.X > 0 && PlainsSizeM.Y > 0 && PlainsGridW > 1 && PlainsGridH > 1 && PlainsHeightCm.Num() == PlainsGridW * PlainsGridH; }
    bool HasPlainsPonds() const { return HasPlains() && PlainsPondDepthCm.Num() == PlainsGridW * PlainsGridH && PlainsPondWaterZCm.Num() == PlainsGridW * PlainsGridH; }
    bool SamplePlainsPond(double X, double Y, FForestRiverLakeSample& Out) const;
    double PlainsOpenWeight(double X, double Y) const;
    FVector2D GetPlainsLabelXYCm() const { return PlainsLabelXYCm; }
    FVector2D GetPlainsPondLabelXYCm() const { return PlainsPondLabelXYCm; }
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallPlainsTerrain(const FString& Directory, UMaterialInterface* Material);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallPlainsPonds(const FString& Directory, UMaterialInterface* WaterMaterial);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    bool InstallPlainsGrassCover(const FString& MaskFile, const TArray<UStaticMesh*>& Meshes,
        const TArray<UMaterialInterface*>& Materials, int32 OriginXM, int32 OriginYM, int32 TilesX, int32 TilesY);
    UFUNCTION(BlueprintCallable, Category="Forest village|Authoring")
    int32 WarmPlainsGrassAt(FVector Location, float RadiusCm = 8600.f);
    void BuildPlainsGrassPoints(FIntPoint Cell, FPCGContext& Context) const;
    TemperateForestWater::FPlanPtr GetWoodlandWater() const;
    void BuildNearGrassPoints(FIntPoint Cell,FPCGContext& Context) const;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
#if WITH_EDITOR
    virtual bool ShouldTickIfViewportsOnly() const override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void Destroyed() override;
#endif
private:
#if WITH_EDITORONLY_DATA
    UPROPERTY() TObjectPtr<UStaticMesh> CliffLedgeMesh;
    UPROPERTY() TArray<FTransform> CliffHillLedges;
    UPROPERTY() TArray<FTransform> CliffRoadLedges;
    UPROPERTY() TObjectPtr<UStaticMesh> CliffShelfMesh;
    UPROPERTY() TArray<FTransform> CliffHillShelves;
    UPROPERTY() TArray<FTransform> CliffRoadShelves;
    UPROPERTY() TArray<uint8> CliffExposureMask;
    UPROPERTY() TArray<FForestTalusVariant> TalusVariants;
    void FitTalusSites(const TArray<FVector4f>& Sites,UStaticMesh* Mesh,TArray<FTransform>& Out) const;
#endif
    void UpdateQuarryStreaming();
    void UpdateFishingCabinStreaming();
    FTimerHandle QuarryTimer;
    UPROPERTY(Transient) TObjectPtr<class ULevelStreamingDynamic> QuarryStreaming;
    FTimerHandle FishingCabinTimer;
    UPROPERTY(Transient) TObjectPtr<class ULevelStreamingDynamic> FishingCabinStreaming;
    void UpdateGrassCells();
    void ReleaseGrassCells();
    FTimerHandle GrassTimer;
    TWeakObjectPtr<class ATemperateHillsWorld> GrassSettlement;
    TArray<FVector2D,TInlineAllocator<2>> SettledGrassViews;
    TMap<FIntPoint,TWeakObjectPtr<AForestGrassCell>> GrassCells;
    UPROPERTY() TObjectPtr<UPCGGraph> NearGrassGraph;
    UPROPERTY() TArray<uint8> NearGrassMask;
    UPROPERTY() TArray<uint8> OccupiedGrassTiles;
    UPROPERTY() TArray<FVector2f> GrassRestZ;
    UPROPERTY() TArray<FForestVillagePoolSite> WoodlandPools;
    mutable TemperateForestWater::FPlanPtr WoodlandWater;
    UPROPERTY() TArray<int16> HeightCm;
    // One authored root per selected 12 m harvest cell: world XY, ground Z, yaw.
    UPROPERTY() TMap<FIntPoint,FVector4f> HarvestTreeSites;
    UPROPERTY() TSet<FIntPoint> ReplacedStudyRocks;
    UPROPERTY() TArray<uint8> MapRoadPaint;
    UPROPERTY() TObjectPtr<UMaterialInterface> ReferenceSurface;
    UPROPERTY() TArray<uint8> SettlementPaint;
    UPROPERTY() FIntPoint SettlementMinM=FIntPoint(-172,252);
    UPROPERTY() double SettlementDatumCm=0.;
    UPROPERTY() TArray<int16> SettlementOffsets;
    UPROPERTY() TArray<uint8> GatePaint;
    UPROPERTY() TObjectPtr<UMaterialInterface> GateSurface;
    UPROPERTY() TObjectPtr<UMaterialInterface> RiverSurface;
    // Serialized RiverLake-R1 1m hydrology grid (Y in [320..704]m) + ambient audio anchors
    UPROPERTY() FIntPoint RiverLakeOriginM = FIntPoint(-624, 320);
    UPROPERTY() FIntPoint RiverLakeSize = FIntPoint::ZeroValue;
    UPROPERTY() float RiverLakeWaterZCm = -760.f;
    UPROPERTY() TArray<int16> RiverLakeWaterZGrid;
    UPROPERTY() TArray<int16> RiverLakeDepthCm;
    UPROPERTY() TArray<int8> RiverLakeFlowX;
    UPROPERTY() TArray<int8> RiverLakeFlowY;
    UPROPERTY() TArray<uint8> RiverLakeSpeedCmS;
    UPROPERTY() TArray<uint8> RiverLakeFlags;
    UPROPERTY() TArray<FVector3f> RiverAudioPoints;
    UPROPERTY() TArray<FVector3f> LakeAudioPoints;
    UPROPERTY() FVector2D RiverLabelXYCm = FVector2D(2500., 57900.);
    UPROPERTY() FVector2D LakeLabelXYCm = FVector2D(-44500., 51500.);
    FTimerHandle RiverLakeAudioTimer;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> RiverAudioComp;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> LakeAudioComp;
    void StartRiverLakeAudio();
    void UpdateRiverLakeAudio();
    void StopRiverLakeAudio();
    // Serialized Plains-R1 east expansion heightfield, biome mask & streaming high-grassland PCG
    UPROPERTY() FIntPoint PlainsOriginM = FIntPoint(-624, 704);
    UPROPERTY() FIntPoint PlainsSizeM = FIntPoint::ZeroValue;
    UPROPERTY() int32 PlainsStepM = 2;
    UPROPERTY() int32 PlainsGridW = 0;
    UPROPERTY() int32 PlainsGridH = 0;
    UPROPERTY() TArray<int16> PlainsHeightCm;
    UPROPERTY() TArray<uint8> PlainsRoadPaint;
    UPROPERTY() TArray<uint8> PlainsOpenMask;
    UPROPERTY() TObjectPtr<UMaterialInterface> PlainsSurface;
    UPROPERTY() FVector2D PlainsLabelXYCm = FVector2D(-4000., 116000.);
    UPROPERTY() FVector2D PlainsPondLabelXYCm = FVector2D(11000., 87500.);
    UPROPERTY() TArray<int16> PlainsPondWaterZCm;
    UPROPERTY() TArray<int16> PlainsPondDepthCm;
    UPROPERTY() TArray<uint8> PlainsPondFlags;
    UPROPERTY() TArray<FVector3f> PlainsPondAudioPoints;
    UPROPERTY() TObjectPtr<UPCGGraph> PlainsGrassGraph;
    UPROPERTY() FIntPoint PlainsGrassOriginM = FIntPoint(-624, 592);
    UPROPERTY() FIntPoint PlainsGrassTiles = FIntPoint::ZeroValue;
    UPROPERTY() TArray<uint8> PlainsGrassMask;
    UPROPERTY() TArray<uint8> OccupiedPlainsGrassTiles;
    UPROPERTY() TArray<FVector2f> PlainsGrassRestZ;
    FTimerHandle PlainsGrassTimer;
    TArray<FVector2D,TInlineAllocator<2>> SettledPlainsGrassViews;
    TMap<FIntPoint,TWeakObjectPtr<AForestPlainsGrassCell>> PlainsGrassCells;
    void UpdatePlainsGrassCells();
    void ReleasePlainsGrassCells();
};
