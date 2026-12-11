#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "EerieMirrorReflection.generated.h"

class APawn;
class UFPSPlayerBodyComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneCaptureComponent2D;
class UStaticMeshComponent;
class UTextureRenderTarget2D;
class UWorld;

/**
 * Ultra-lightweight proximity-gated planar silhouette reflection driver for the
 * Universal Dungeon Random Event "Eerie Floor Mirror" (eerieMirror).
 *
 * Performance & Multiplayer Architecture:
 *  - Dedicated Server (NM_DedicatedServer): zero Tick, zero RT, zero SceneCapture, zero MID.
 *  - PRM_UseShowOnlyList + SCS_SceneDepth on a tiny 160x256 RTF_R16f render target (~80 KB VRAM):
 *    captures ONLY nearby players' 3P body/head/hair/outfit/held-weapon depth silhouettes.
 *    ZERO dungeon geometry, ZERO lighting, ZERO shadows, ZERO Lumen, ZERO post-process.
 *  - Strictly gated by distance (<=400 cm), front-facing half-space, viewer facing dot (>=0.20),
 *    WasRecentlyRendered, and ECC_Visibility line-of-sight at ~12 Hz (subtle lag heightens eerie mood).
 *  - Releases RT and destroys CaptureComp automatically after 15s idle or immediately on shatter/EndPlay.
 */
UCLASS(ClassGroup = (Dungeons))
class FPSGAME_API UEerieMirrorReflectionComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UEerieMirrorReflectionComponent();

	/** Binds the planar mirror glass mesh and exact local reflective plane coordinates (cm). */
	void ConfigureMirrorGlass(
		UStaticMeshComponent* InGlassMesh,
		const FVector& InLocalCenter,
		const FVector& InLocalNormal,
		float InWidthCm,
		float InHeightCm);

	/** Enables or immediately disables reflection (e.g., when mirror is shattered in Option 2). */
	void SetMirrorEnabled(bool bInEnabled);

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;

private:
	bool EnsureCaptureResources();
	void ReleaseCaptureResources();
	void DeactivateLiveView();
	void SetActiveMirrorBody(UFPSPlayerBodyComponent* Body);
	void CollectPlayerSilhouettePrimitives(UWorld* World, APawn* LocalPawn, const FVector& MirrorCenter);

	UPROPERTY(Transient)
	TWeakObjectPtr<UStaticMeshComponent> GlassMesh;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> RestingGlassMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> LiveGlassMID;

	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> SilhouetteRT;

	UPROPERTY(Transient)
	TObjectPtr<USceneCaptureComponent2D> CaptureComp;

	TWeakObjectPtr<UFPSPlayerBodyComponent> ActiveMirrorBody;

	FVector LocalCenter = FVector(1.15, 0.0, 116.25);
	FVector LocalNormal = FVector(1.0, 0.0, 0.0);
	float WidthCm = 62.4f;
	float HeightCm = 161.5f;

	FTransform LastGlassTransform = FTransform::Identity;
	double LastActiveTimeSec = -1000.0;
	bool bMirrorEnabled = false;
	bool bLiveActive = false;
};
