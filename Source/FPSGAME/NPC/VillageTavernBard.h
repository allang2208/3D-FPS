#pragma once

#include "GameFramework/Actor.h"
#include "VillageTavernBard.generated.h"

class UGroomComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

/**
 * Stationary male tavern bard stationed beside the 1F bar counter when the tavern is repaired.
 * Reuses the 163.5 cm teenage male body proportions paired with the native MetaHuman
 * customizable face + HairStrands groom system and a rigid spine-anchored Renaissance lute
 * driven by a 60 fps non-linear performance loop. Audio-free by design; DS-safe.
 */
UCLASS()
class FPSGAME_API AVillageTavernBard : public AActor
{
	GENERATED_BODY()

public:
	AVillageTavernBard();

	/** Synchronously loads and applies body, MetaHuman face/Grooms, and spine-anchored lute for editor/QA preview. */
	UFUNCTION(BlueprintCallable, Category="TavernBard")
	void RefreshPreviewAppearance();

	/** Steps the lute-playing animation to an explicit timestamp (seconds) and refreshes coupled head/Grooms. */
	UFUNCTION(BlueprintCallable, Category="TavernBard")
	void SetPreviewAnimTime(float TimeSeconds);

	/** Client-only floor occlusion gate: suspends head/Groom rendering & skin-cache when viewer is upstairs or outside. */
	void SetPerformanceDetailActive(bool bActive);

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Body;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Head;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> Lute;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UGroomComponent>> HeadGrooms;

	bool bDetailActive = true;

	void ApplyAppearance();
	void ReleaseAppearance();
	void ClearHeadGrooms();
};
