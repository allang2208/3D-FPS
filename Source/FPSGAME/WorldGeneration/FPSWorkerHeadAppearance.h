#pragma once

#include "CoreMinimal.h"
#include "UObject/SoftObjectPath.h"

class AActor;
class UGroomComponent;
class USkeletalMeshComponent;

namespace FPSWorkerHeadAppearance
{
	enum class EWorkerSite : uint8
	{
		LumberMill = 0,
		Quarry = 1,
		IronMine = 2,
		HunterLodge = 3,
	};

	/** Replaces a worker's HeadMesh with SKM_Jason_head_Customizable driven by UFPSPlayerHeadAnimInstance,
	 *  spawns calibrated HairStrands grooms (eyelashes, eyebrows, scalp hair, optional beard),
	 *  syncs skin tone onto exposed BodyMesh arms/hands, and applies MFC_WorkerCollarTuck=1.0
	 *  for 0.0 mm collar seam gaps and 0.0 mm clavicle clipping across all 3 worker outfits.
	 *  Safe no-op for visual grooms/MIDs on Dedicated Server. */
	void ApplyWorkerHead(
		AActor* Owner,
		USkeletalMeshComponent* BodyMesh,
		USkeletalMeshComponent* HeadMesh,
		TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
		EWorkerSite Site,
		uint8 RoleIndex,
		float MaxDrawDistCm);

	void ClearWorkerHeadGrooms(TArray<TObjectPtr<UGroomComponent>>& HeadGrooms);

	/** Fully releases customizable head SkeletalMesh, AnimInstance, SkinCache buffers, MID overrides, and all
	 *  HairStrands GroomComponents when an outpost worker/assistant is unloaded outside visual residency range. */
	void ReleaseWorkerHead(
		USkeletalMeshComponent* HeadMesh,
		TArray<TObjectPtr<UGroomComponent>>& HeadGrooms);

	enum class EOutpostVisualAction : uint8
	{
		KeepOrHydrate = 0, // Within show range (or forced/no-view capture): bind visuals once assets are ready
		PreloadOnly = 1,   // Within async prewarm ring: request async load without binding yet
		Hold = 2,          // Inside hysteresis/grace band: keep current loaded/unloaded state
		Release = 3,       // Beyond unload range past grace timer (or dormant): free meshes/grooms/anims/handles
	};

	/** Evaluates distance-gated visual residency with outer async prewarm ring, hysteresis, and grace period. */
	EOutpostVisualAction EvaluateOutpostResidency(
		double NowSec,
		double DistanceCm,
		bool bHasView,
		bool bCurrentlyLoaded,
		bool bForceKeep,
		bool bHiddenResting,
		double& InOutLastNeededAt);

	void SetWorkerHeadVisibility(
		USkeletalMeshComponent* HeadMesh,
		const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
		bool bVisible,
		bool bRTVisible);

	void SetWorkerHeadRayTracing(
		USkeletalMeshComponent* HeadMesh,
		const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
		bool bWantRT);

	/** Releases pinned LOD0 SkinCache buffers for distant workers while preserving LOD0 + all 40 facial/collar
	 *  morph targets and Groom alignment within close/medium view distance (default 33 m + 3 m hysteresis). */
	void UpdateWorkerHeadDetail(
		USkeletalMeshComponent* HeadMesh,
		const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
		float DistanceCm,
		bool bHasView,
		bool bActorVisible);

	/** Forces bound HairStrands GroomComponents to flush updated world transforms/dynamic data on the same frame
	 *  after an out-of-band teleport or snap (e.g., network correction or wagon dismount). */
	void NotifyWorkerHeadMoved(
		USkeletalMeshComponent* HeadMesh,
		const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms);

	/** Appends the customizable head mesh, face/eye/hair materials, and role-specific Groom + Binding assets
	 *  for a single worker role (avoids loading unused siblings' hair/beard grooms). */
	void GatherWorkerRoleHeadAssetPaths(EWorkerSite Site, uint8 RoleIndex, TArray<FSoftObjectPath>& Out);

	/** Appends the customizable head mesh, face/eye/hair materials, and site-specific Groom + Binding assets
	 *  so worker operations subsystems preload them asynchronously without PIE GroomBinding stalls. */
	void GatherWorkerHeadAssetPaths(EWorkerSite Site, TArray<FSoftObjectPath>& Out);

	/** Appends the customizable head mesh, materials, and Groom + Binding assets for a single Observatory Assistant. */
	void GatherObservatoryAssistantRoleHeadAssetPaths(bool bFemale, TArray<FSoftObjectPath>& Out);

	/** Appends the customizable Male & Female head meshes, materials, and all 7 Groom + Binding assets
	 *  used by Mountain Observatory Assistants (Male 3F swept_up + Female 2F bob_curly). */
	void GatherObservatoryAssistantHeadAssetPaths(TArray<FSoftObjectPath>& Out);
}
