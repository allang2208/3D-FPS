#pragma once

#include "GameFramework/Actor.h"
#include "VillageTavernChef.generated.h"

class AHillsTavernCookingStation;
class APlayerController;
class USkeletalMeshComponent;
class UTavernChefAnimInstance;

/** 1F Kitchen resident for the repaired Village Tavern (主厨巴纳比).
 * Actor origin is grounded at the standing soles on the tavern kitchen floor (+X faces forward).
 * Runs a deterministic ServerWorldTimeSeconds-synced 3-station inspection circuit across the
 * post-refit 1F East Kitchen (zero RPCs, zero foot slide) with ArmsCrossedLook, ApproveNod,
 * KitchenStroll, and smooth foot-planted conversation pauses. */
UCLASS()
class FPSGAME_API AVillageTavernChef : public AActor
{
	GENERATED_BODY()

public:
	AVillageTavernChef();

	/** Returns the authored world standing transform beside the 1F Kitchen Cooking Workbench. */
	static FTransform GetStandingTransform(const AActor& TavernShell);

	bool CanServe(const APawn* Pawn) const;
	void SetLocalConversation(APlayerController* Player);
	void SetConversationParticipant(APlayerController* Player, bool bTalking);
	bool HasActiveAuthorityTalker() const;

	/** Toggles 1F skeletal animation tick, patrol tick & visibility when the local player is upstairs or outside. */
	void SetPerformanceDetailActive(bool bActive);

	/** Finds the repaired Tavern 1F kitchen cooking workbench near this chef (for dialogue shortcut). */
	AHillsTavernCookingStation* FindNearbyCookingStation() const;

	/** Editor / headless QA helpers (never called on dedicated server). */
	UFUNCTION(BlueprintCallable, Category = "TavernChef|QA")
	void RefreshPreviewAppearance();

	/** Deterministically poses Chef Barnaby for headless D3D12 verification:
	 *  ClipIndex: -1 = Idle, 0 = ArmsCrossedLook, 1 = ApproveNod, 2 = KitchenStroll. */
	UFUNCTION(BlueprintCallable, Category = "TavernChef|QA")
	void SetPreviewPose(int32 ClipIndex, float TimeSeconds);

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Body;

	TWeakObjectPtr<UTavernChefAnimInstance> ChefAnim;
	TWeakObjectPtr<APlayerController> LocalConversationPlayer;
	TSet<TWeakObjectPtr<APlayerController>> AuthorityTalkers;

	// Tavern shell binding for deterministic 1F East Kitchen patrol (resolved identically on Server & Clients).
	bool bShellChecked = false;
	bool bPatrolEnabled = false;
	int32 ShellBindRetries = 0;
	float ShellBindCooldown = 0.5f;
	FTransform TavernShellTransform = FTransform::Identity;
	bool bDetailActive = true;
	bool bCatchingUpToPatrol = false;
	float PostConversationDelaySec = 0.f;

	void TryBindTavernShell();
	void SnapToLivePatrolSchedule();
	void ApplyAppearance();
	void ReleaseAppearance();
};
