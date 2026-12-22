#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HedgeMazeSpringIris.generated.h"

class UCapsuleComponent;
class UStaticMeshComponent;

/**
 * Hedge Maze T3 (沉陷圣泉迷苑 / HM_Theme_SunkenFountain) — Harvestable White Flag Iris Stalk (圣泉白鸢尾).
 *
 * Mirrors AMineCavernBoleteCluster's authoritative multiplayer foraging contract:
 * - Each of the 8 authored white flag iris stalks around the sunken fountain pool is spawned as an
 *   independent replicated actor at its exact PlanA39/PlanA40 pool-shelf coordinates (leaving all
 *   423 green sedges/sword-grass blades intact in SM_HM_A40_Bank).
 * - Shares M_HM_A41_Tideline / M_CW2_Stone (+0 MB extra texture VRAM) with identical room-space Z
 *   so wet waterline shading matches the surrounding pool stonework to the millimeter.
 * - Supports native green focus outline via UResidentHighlightSubsystem when aimed at, and
 *   authoritative E-key multiplayer foraging yielding 1 「圣泉白鸢尾」(sunken_spring_iris, 1×2, maxStack 10) per stalk.
 */
UCLASS()
class FPSGAME_API AHedgeMazeSpringIris : public AActor
{
	GENERATED_BODY()

public:
	AHedgeMazeSpringIris();

	static constexpr int32 TotalStalkVariants = 8;
	static constexpr float InteractReachCm = 300.f;
	static constexpr float ServerMaxReachCm = 410.f;

	/** Room-relative UE spawn offset (cm) for authored stalk index 0..7 in HM_Theme_SunkenFountain. */
	static FVector GetAuthoredRootOffsetCm(int32 InStalkIndex);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Configured on authority immediately after spawn at RoomCenter + GetAuthoredRootOffsetCm(InStalkIndex). */
	void ConfigureStalk(uint8 InStalkIndex, bool bInEditorPreview = false);

	bool CanHarvest() const { return !bHarvested; }
	int32 GetYieldCount() const { return 1; }
	uint8 GetStalkIndex() const { return StalkIndex; }
	FName GetHarvestItemId() const { return FName(TEXT("sunken_spring_iris")); }
	FString GetDisplayName() const { return TEXT("圣泉白鸢尾"); }
	FString GetClusterTitle() const { return TEXT("圣泉白鸢尾"); }
	FString GetHarvestActionText() const { return TEXT("采集圣泉白鸢尾"); }
	FString GetHarvestActionMeta() const { return TEXT("圣泉白鸢尾 ×1 · 1×2"); }
	FString GetGridSizeDesc() const { return TEXT("默认竖直 1×2"); }

	/** Called on authority AFTER atomic inventory grant succeeds. */
	void MarkHarvestedOnAuthority();

	/** Play subtle botanical pluck SFX on local client (no-op on Dedicated Server). */
	static void PlayHarvestCue(const APlayerController* PC, const FVector& WorldLoc);

	UPROPERTY(ReplicatedUsing = OnRep_IrisConfig, VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMazeForage")
	uint8 StalkIndex = 0;

	UPROPERTY(ReplicatedUsing = OnRep_Harvested, VisibleAnywhere, BlueprintReadOnly, Category = "HedgeMazeForage")
	bool bHarvested = false;

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> StalkRoot;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UCapsuleComponent> InteractTrigger;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> IrisMesh;

	uint8 BuiltStalkIndex = 255;
	bool bBuilt = false;
	bool bEditorPreviewMode = false;

	UFUNCTION()
	void OnRep_IrisConfig();

	UFUNCTION()
	void OnRep_Harvested();

	void BuildVisuals();
	void ApplyHarvestedState();
};
