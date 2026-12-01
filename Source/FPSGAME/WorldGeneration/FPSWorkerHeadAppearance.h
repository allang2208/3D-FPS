#pragma once

#include "CoreMinimal.h"

class AActor;
class UGroomComponent;
class USkeletalMeshComponent;

namespace FPSWorkerHeadAppearance
{
	enum class EWorkerSite : uint8
	{
		LumberMill = 0,
		Quarry = 1,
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

	void SetWorkerHeadVisibility(
		USkeletalMeshComponent* HeadMesh,
		const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
		bool bVisible,
		bool bRTVisible);

	void SetWorkerHeadRayTracing(
		USkeletalMeshComponent* HeadMesh,
		const TArray<TObjectPtr<UGroomComponent>>& HeadGrooms,
		bool bWantRT);
}
