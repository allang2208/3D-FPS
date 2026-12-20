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
 * - After rescue: follows the study / dome schedule while visitors are present.
 *   Daily soul income runs independently of the AI in UObservatoryScientistQuestSubsystem.
 * - Dedicated-server safe: skips skeletal mesh & animation loading on NM_DedicatedServer.
 * - Zero ray-tracing cost (bVisibleInRayTracing = false), URO + OnlyTickPoseWhenRendered.
 * - Smoothly turns toward conversing player with planted-foot IK + FResidentGaze, then resumes work.
 */
UCLASS()
class FPSGAME_API AMountainObservatoryScientist : public AActor
{
    GENERATED_BODY()

public:
    AMountainObservatoryScientist();

    static constexpr float CapsuleHalfHeight = 89.f;
    static constexpr float CapsuleRadius = 30.f;

    virtual void OnRep_ReplicatedMovement() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    void SetRescued(bool bInRescued);
    bool IsRescued() const { return bRescued; }

    void SetStationedInStudy2F(bool bInStudy2F);
    bool IsStationedInStudy2F() const { return bStationedInStudy2F; }

    void SetResearchAnim(EScientistResearchAnim InAnim, bool bForceNextSeq = false);
    EScientistResearchAnim GetResearchAnim() const { return Playback.State(); }

    void ResumeResearchPose() { if(Playback.bSleeping) SetResearchAnim(Playback.Pose); }
    void SetConversationParticipant(APlayerController* PC, bool bTalking);
    bool HasConversation();
    void SetLocalConversation(APlayerController* Viewer);
    USkeletalMeshComponent* GetBodyMesh() const { return BodyMesh; }

private:
#if WITH_EDITOR
    friend struct FObservatoryRouteCheck;
#endif
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> VisualPivot;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Capsule;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> BodyMesh;

    UPROPERTY(Replicated) bool bRescued = false;
    UPROPERTY(Replicated) bool bStationedInStudy2F = false;
    UPROPERTY(ReplicatedUsing=OnRep_ResearchAnim) FObservatoryPlayback Playback;
    FTimerHandle SleepPoseTimer;
    void CommitSleepPose();

    UFUNCTION() void OnRep_ResearchAnim();

    TSet<TWeakObjectPtr<APlayerController>> Talkers;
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
