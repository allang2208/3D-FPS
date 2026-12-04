#pragma once

#include "GameFramework/Actor.h"
#include "VillageTavernKeeper.generated.h"

class APlayerController;
class USkeletalMeshComponent;
class UTavernKeeperAnimInstance;

/** Stationary resident. The actor origin is the standing point on the tavern floor. */
UCLASS()
class FPSGAME_API AVillageTavernKeeper : public AActor
{
	GENERATED_BODY()

public:
	AVillageTavernKeeper();
	bool CanServe(const APawn* Pawn) const;
	bool GetCounterTalkPoint(const APawn& Guest, FVector& Point) const;
	void SetLocalConversation(APlayerController* Player);

	/** Toggles 1F skeletal animation tick & rendering when the local player is upstairs or outside. */
	void SetPerformanceDetailActive(bool bActive);

	/** Editor / headless QA helpers (read-only preview, never called during dedicated-server runtime). */
	UFUNCTION(BlueprintCallable, Category = "TavernKeeper|QA")
	void RefreshPreviewAppearance();

	UFUNCTION(BlueprintCallable, Category = "TavernKeeper|QA")
	void SetPreviewPose(int32 ClipIndex, float TimeSeconds);

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Body;

	TWeakObjectPtr<APlayerController> LocalConversationPlayer;
	TWeakObjectPtr<UTavernKeeperAnimInstance> KeeperAnim;
	bool bDetailActive = true;

	void ApplyAppearance();
	void ReleaseAppearance();
};
