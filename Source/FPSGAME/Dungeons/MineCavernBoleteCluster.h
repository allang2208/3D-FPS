#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MineCavernBoleteCluster.generated.h"

class USphereComponent;
class UStaticMeshComponent;

/**
 * Extensible species pool for wild forageable cavern mushroom clusters.
 * Shared across all water-bearing cavern spawn slots (M3/M12/M16/M17/M20/M23/M25 + T2/T4/R11).
 */
UENUM(BlueprintType)
enum class EMineCavernMushroomSpecies : uint8
{
	Bolete = 0       UMETA(DisplayName = "牛肝菌 (Bolete)"),
	WhiteButton = 1  UMETA(DisplayName = "双孢菇 (White Button)"),
};

/**
 * White Cliffs Quarry Cavern — Wild Cavern Mushroom Forageable Cluster (牛肝菌 / 双孢菇 随机池).
 *
 * Design & Grounding Contract:
 * - Spawned ONLY in water-bearing transition rooms (M3/M12/M16/M17/M20/M23/M25)
 *   and water-bearing theme rooms (T2/T4/R11), strictly on DRY ground beside
 *   floor stalagmites or rock/boulder decorations (NEVER submerged in water).
 * - Uses a weighted random species pool (currently 50% Bolete 牛肝菌 + 50% WhiteButton 双孢菇)
 *   drawn deterministically per spawn slot so future cavern mushrooms plug in cleanly.
 * - NEVER spawns as a single mushroom: always builds a deterministic random clump
 *   of 4..7 mushrooms sampled across the chosen species' Quixel Megascans variants
 *   (SM_BoleteMushroom_V01..V08 or SM_WhiteButtonMushroom_V01..V06) with natural multi-tier sizing.
 * - Tree-style per-mushroom 5-point perimeter floor snap seats each mushroom's
 *   Z=0 groundline collar below the local LowZ by BurialCm (embedding its closed
 *   -5.2 cm subterranean mycelium root skirt) for 0% floating on sloped cave rock.
 * - Supports native green focus outline via UResidentHighlightSubsystem when aimed
 *   at by the player, and authoritative E-key multiplayer foraging yielding 1 item per cluster.
 */
UCLASS()
class FPSGAME_API AMineCavernBoleteCluster : public AActor
{
	GENERATED_BODY()

public:
	AMineCavernBoleteCluster();

	static constexpr float InteractReachCm = 290.f;
	static constexpr float ServerMaxReachCm = 390.f;

	/** Draw a mushroom species from the weighted cavern forageable random pool (Bolete + WhiteButton). */
	static EMineCavernMushroomSpecies RollRandomSpecies(FRandomStream& Rng);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Configured on authority / editor preview immediately after spawn at the dry ground cluster center. */
	void ConfigureCluster(
		FName InRoomCode,
		int32 InClusterSeed,
		uint8 InMushroomCount,
		uint8 InYieldCount,
		const FString& InAnchorKind,
		const FVector& InAnchorWorldPos,
		float InNearestWaterDistCm,
		bool bInEditorPreview,
		EMineCavernMushroomSpecies InSpecies = EMineCavernMushroomSpecies::Bolete);

	/** Re-run tree-style 5-point per-mushroom floor snap once room terrain has materialized (including clients). */
	void RebuildFloorSnapIfNeeded();

	bool CanHarvest() const { return !bHarvested; }
	int32 GetYieldCount() const { return 1; }
	int32 GetMushroomCount() const { return FMath::Clamp<int32>(MushroomCount, 4, 7); }
	EMineCavernMushroomSpecies GetSpecies() const { return Species; }
	FName GetSpeciesCode() const;
	FName GetHarvestItemId() const;
	FString GetDisplayName() const;
	FString GetClusterTitle() const;
	FString GetHarvestActionText() const;
	FString GetHarvestActionMeta() const;
	FString GetGridSizeDesc() const;
	FName GetRoomCode() const { return RoomCode; }
	const FString& GetAnchorKind() const { return AnchorKind; }
	float GetNearestWaterDistCm() const { return NearestWaterDistCm; }

	/** Called on authority after inventory successfully grants the harvested mushroom item. */
	void MarkHarvestedOnAuthority();

	/** Play subtle local foraging rustle/pluck sound cue on client (skipped on Dedicated Server). */
	static void PlayHarvestCue(const APlayerController* PC, const FVector& WorldLoc);

	/** Quantitative grounding & composition audit JSON for headless D3D12 QA. */
	UFUNCTION(BlueprintPure, Category = "CavernForage")
	FString GetClusterAuditJson() const;

	UPROPERTY(ReplicatedUsing = OnRep_ClusterConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernForage")
	FName RoomCode;

	UPROPERTY(ReplicatedUsing = OnRep_ClusterConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernForage")
	int32 ClusterSeed = 0;

	UPROPERTY(ReplicatedUsing = OnRep_ClusterConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernForage")
	EMineCavernMushroomSpecies Species = EMineCavernMushroomSpecies::Bolete;

	UPROPERTY(ReplicatedUsing = OnRep_ClusterConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernForage")
	uint8 MushroomCount = 5;

	UPROPERTY(ReplicatedUsing = OnRep_ClusterConfig, VisibleAnywhere, BlueprintReadOnly, Category = "CavernForage")
	uint8 YieldCount = 1;

	UPROPERTY(ReplicatedUsing = OnRep_Harvested, VisibleAnywhere, BlueprintReadOnly, Category = "CavernForage")
	bool bHarvested = false;

protected:
	virtual void BeginPlay() override;

private:
	struct FSpawnedMushroom
	{
		int32 VariantIndex = 0; // 0..N-1 within active species table
		FVector2D LocalOffsetXY = FVector2D::ZeroVector;
		float YawDeg = 0.f;
		float UniformScale = 1.f;
		float OutwardSplayDeg = 0.f;
		float StemProbeRadiusCm = 5.0f;
		float CapRadiusCm = 10.f;
		bool bIsBaby = false;
		bool bGroundSnapped = false;
		float MeasuredBurialCm = 0.f;
		float MeasuredReliefCm = 0.f;
		float MeasuredStemGapCm = 0.f;
	};

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> ClusterRoot;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USphereComponent> InteractTrigger;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> MushroomMeshes;

	TArray<FSpawnedMushroom> Mushrooms;
	FString AnchorKind = TEXT("Rock");
	FVector AnchorWorldPos = FVector::ZeroVector;
	float NearestWaterDistCm = -1.f;
	int32 BuiltSeed = 0;
	EMineCavernMushroomSpecies BuiltSpecies = EMineCavernMushroomSpecies::Bolete;
	bool bBuilt = false;
	bool bFloorSnapped = false;
	bool bEditorPreviewMode = false;

	UFUNCTION()
	void OnRep_ClusterConfig();

	UFUNCTION()
	void OnRep_Harvested();

	void BuildCluster();
	void SnapAllMushroomsToFloor();
	void ApplyHarvestedState();
};
