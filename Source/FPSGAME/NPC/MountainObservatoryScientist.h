#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ObservatoryScientistAnimInstance.h"
#include "MountainObservatoryScientist.generated.h"

class APlayerController;
class UCapsuleComponent;
class USkeletalMeshComponent;
struct FStreamableHandle;

/**
 * Replicated Astronomer / Scientist NPC at the Mountain-Top Observatory
 * (SK_Obs_Scientist + UObservatoryScientistAnimInstance):
 *
 * - Before rescue: trapped inside the 3F Glass-Dome Telescope Chamber behind the locked 3F door.
 * - After rescue: permanently stationed in the 2F Astronomer's Study day & night (never commutes to
 *   the village at dusk), randomly cycling calm scholarly research animations and passively yielding
 *   daily souls via UObservatoryScientistQuestSubsystem.
 * - Dedicated-server safe: skips skeletal mesh & animation loading on NM_DedicatedServer.
 * - Zero ray-tracing cost (bVisibleInRayTracing = false), URO + OnlyTickPoseWhenRendered.
 * - Smoothly turns toward conversing player with planted-foot IK + FResidentGaze, then returns to 2F study.
 */
UCLASS()
class FPSGAME_API AMountainObservatoryScientist : public AActor
{
    GENERATED_BODY()

public:
    AMountainObservatoryScientist();

    static constexpr float CapsuleHalfHeight = 89.f;
    static constexpr float CapsuleRadius = 30.f;

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void SetRescued(bool bInRescued);
    bool IsRescued() const { return bRescued; }

    void SetStationedInStudy2F(bool bInStudy2F);
    bool IsStationedInStudy2F() const { return bStationedInStudy2F; }

    void SetResearchAnim(EScientistResearchAnim InAnim, bool bForceNextSeq = false);
    EScientistResearchAnim GetResearchAnim() const { return static_cast<EScientistResearchAnim>(ReplicatedResearchAnim); }

    void SetLocalConversation(APlayerController* Viewer);
    USkeletalMeshComponent* GetBodyMesh() const { return BodyMesh; }

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Capsule;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> BodyMesh;

    UPROPERTY(Replicated) bool bRescued = false;
    UPROPERTY(Replicated) bool bStationedInStudy2F = false;
    UPROPERTY(ReplicatedUsing=OnRep_ResearchAnim) uint8 ReplicatedResearchAnim = 0;
    UPROPERTY(ReplicatedUsing=OnRep_ResearchAnim) uint8 ReplicatedAnimSeq = 0;

    UFUNCTION() void OnRep_ResearchAnim();

    TWeakObjectPtr<APlayerController> LocalConversationViewer;
    TWeakObjectPtr<UObservatoryScientistAnimInstance> ScientistAnim;
    TSharedPtr<FStreamableHandle> VisualLoadHandle;
    FTimerHandle ResidencyTimer;
    bool bAppearanceApplied = false;
    double LastVisualNeededAt = -1.0;

    void EnsureVisualPreload();
    void ApplyAppearance();
    void ReleaseAppearance();
    void UpdateVisualResidency();
    void PushAnimState(bool bSnapImmediate);
};
