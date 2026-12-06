#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "IronMineAditMistVFX.generated.h"

class UInstancedStaticMeshComponent;

/**
 * Looping dark subterranean mist & swirling black smoke surrounding the Redridge Iron Mine adit entrance.
 * Reuses Foreman Zombie's resident M_ForemanSummonBlackSmoke material (+0.00 MB extra Texture Pool)
 * via a single 30 Hz camera-facing InstancedStaticMeshComponent (client-only, zero Dedicated Server spawn).
 *
 * Actor forward (+X) points OUT of the mine mouth into the mine yard; +Y spans portal width; +Z is up.
 */
UCLASS(NotBlueprintable)
class FPSGAME_API AIronMineAditMistVFX : public AActor
{
	GENERATED_BODY()
public:
	AIronMineAditMistVFX();

	/** Initializes continuous looping portal mist at the mine adit mouth (client/listen-server only). */
	void InitializePortalMist(const FVector& PortalMouthWorldLoc, const FRotator& OutwardWorldRot, float PortalHalfWidthCm = 135.f, float PortalHeightCm = 275.f);

	/** Deterministic preview evaluator for headless D3D12 QA captures. */
	UFUNCTION(BlueprintCallable, Category = "IronMine|VFX")
	void SetPreviewAge(float InAgeSeconds, const FVector& CameraWorldLocation);

	virtual void Tick(float DeltaSeconds) override;

private:
	enum class EMistLayer : uint8
	{
		AbyssCurtain = 0,
		ArchSwirl = 1,
		RailDraft = 2,
	};

	struct FMistPuff
	{
		EMistLayer Layer = EMistLayer::ArchSwirl;
		float PhaseOffset = 0.f;
		float CyclePeriod = 4.5f;
		float BaseAngle = 0.f;
		float SwirlRate = 0.35f;
		float RadiusY = 120.f;
		float RadiusZ = 115.f;
		float DepthStart = -30.f;
		float DepthEnd = 90.f;
		float LateralBias = 0.f;
		float BaseZ = 120.f;
		float SizeStart = 90.f;
		float SizeEnd = 165.f;
		float PeakAlpha = 0.55f;
		float Seed = 0.5f;
	};

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UInstancedStaticMeshComponent> SmokeClouds;

	TArray<FMistPuff> Puffs;
	TArray<FTransform> PuffTransforms;
	float HalfWidthCm = 135.f;
	float HeightCm = 275.f;
	float ElapsedAge = 0.f;
	bool bPreviewLocked = false;
	bool bInitialized = false;
	bool bMaterialApplied = false;

	void BuildPuffSeeds(uint32 SeedVal);
	void EnsureMaterialApplied();
	FVector ResolveActiveCameraLocation() const;
	void EvaluateVisuals(float CurrentAge, const FVector& CameraWorldLocation);
};
