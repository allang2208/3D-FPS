#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "PostProcessShaderGuardSubsystem.generated.h"

class FSceneView;
class UCameraComponent;
class UMaterialInterface;
class UWorld;

/**
 * Prevents UE's /Engine/EngineMaterials/DefaultPostProcessMaterial fallback
 * (the tiled yellow-brown border around screen edges) from flashing whenever
 * any MD_PostProcess material is active on a PostProcessVolume,
 * PostProcessComponent (including UDS/UDW), or CameraComponent while its
 * shaders are still compiling asynchronously.
 */
UCLASS()
class FPSGAME_API UFPSPostProcessShaderGuardSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override;
	virtual TStatId GetStatId() const override;

	/**
	 * Returns true iff Material has a valid shader map ready to render without
	 * falling back to DefaultPostProcessMaterial. In editor builds, promotes
	 * incomplete shader maps to High priority without blocking the game thread.
	 */
	static bool IsMaterialReady(const UWorld* World, UMaterialInterface* Material);

	/**
	 * Guarded replacement for Camera->AddOrUpdateBlendable(Material, Weight).
	 * If Weight > 0 and Material's shaders are still compiling, mounts at
	 * weight 0 and automatically restores Weight as soon as shaders finish.
	 */
	static void SetCameraBlendable(const UWorld* World, UCameraComponent* Camera, UMaterialInterface* Material, float Weight);

	/** Guarded replacement for Camera->RemoveBlendable(Material). */
	static void RemoveCameraBlendable(const UWorld* World, UCameraComponent* Camera, UMaterialInterface* Material);

	/** Clears all camera blendables and forgets any pending suppressed entries for Camera. */
	static void ClearCameraBlendables(const UWorld* World, UCameraComponent* Camera);

private:
	struct FSuppressedEntry
	{
		TWeakObjectPtr<UObject> Owner;
		TWeakObjectPtr<UMaterialInterface> Material;
		float SavedWeight = 1.f;
	};

	void FilterWorldPostProcessVolumes(FVector ViewLocation, FSceneView* SceneView);
	void GuardBlendableArray(UObject* Owner, TArray<FWeightedBlendable>& Blendables, TArray<FSuppressedEntry>& Tracked);
	void TrackSuppressedCameraBlendable(UCameraComponent* Camera, UMaterialInterface* Material, float DesiredWeight);
	void UntrackCameraBlendable(UCameraComponent* Camera, UMaterialInterface* Material);
	void UntrackCamera(UCameraComponent* Camera);

	FDelegateHandle PostProcessDelegateHandle;
	TArray<FSuppressedEntry> SuppressedVolumeEntries;
	TArray<FSuppressedEntry> SuppressedCameraEntries;
	TSet<TWeakObjectPtr<UMaterialInterface>> LoggedSuppressedMaterials;
	uint64 LastFilteredFrame = MAX_uint64;
};
