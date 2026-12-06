#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "WitchHutResearcherAnimInstance.h"
#include "../WorldGeneration/WagonTransferMotion.h"
#include "WitchHutResearcher.generated.h"

class UCapsuleComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class ALumberMillTimberWagon;
class APlayerController;
class ATemperateHillsWorld;
struct FStreamableHandle;

UENUM()
enum class EResearcherProp : uint8
{
    None = 0,
    HerbBundle,
    AlchemyFlask,
    FieldScroll,
};

/**
 * Replicated friendly Female Field Researcher NPC stationed at the occupied Witch's Hut Research Outpost.
 *  - Dedicated 8-state UResearcherAnimInstance (Idle, Stride-Synced Walk, BrewCauldron, SortSpecimens,
 *    StudyScroll, CheckHerbRack, RideWagon, SitTavern).
 *  - Player-proximity render & animation gating (CVar fps.Hills.ResearcherRenderDistCm, default 45 m on foot,
 *    widened automatically to 90 m while riding Timber Wagon): pauses skeletal pose evaluation, hides mesh/props,
 *    and disables ray tracing when no player is nearby; snaps cleanly to current pose on wakeup (zero T-pose pop).
 *  - Supports standard [E] Cold Steel NPC conversation at any stop.
 */
UCLASS()
class FPSGAME_API AWitchHutResearcher : public AActor
{
    GENERATED_BODY()

public:
    AWitchHutResearcher();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void OnRep_ReplicatedMovement() override;

    void SetServerPresentation(EResearcherAnimState InAnim, EResearcherProp InProp, float InSpeedCmPerSec,
        ALumberMillTimberWagon* InMountedWagon,
        EWagonTransferMode InTransferMode = EWagonTransferMode::Seated,
        float InTransferStartServerTime = -1.f);
    void SetWorkTempoScale(float InTempo)
    {
        if (HasAuthority()) ReplicatedWorkTempo = FMath::Clamp(InTempo, 0.85f, 1.35f);
    }
    void SetLocalConversation(APlayerController* Viewer);
    bool IsRidingWagon() const { return MountedWagon.IsValid(); }
    bool IsProximityRenderActive() const { return bProximityRenderActive; }
    USkeletalMeshComponent* GetBodyMesh() const { return BodyMesh; }

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Capsule;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> BodyMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> HeadMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> WorkwearMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> HandPropMesh;

    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedAnimState = 0;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedProp = 0;
    UPROPERTY(Replicated) float ReplicatedMoveSpeed = 0.f;
    UPROPERTY(Replicated) float ReplicatedWorkTempo = 1.f;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) TWeakObjectPtr<ALumberMillTimberWagon> MountedWagon;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedTransferMode = 0;
    UPROPERTY(Replicated) float ReplicatedTransferStartTime = -1.f;

    UFUNCTION() void OnRep_WorkState();

    TWeakObjectPtr<ALumberMillTimberWagon> TickPrereqWagon;
    TWeakObjectPtr<ATemperateHillsWorld> CachedHills;
    TWeakObjectPtr<APlayerController> LocalConversationViewer;
    TSharedPtr<FStreamableHandle> VisualLoadHandle;
    float ActiveTransferElapsedSec = -1.f;
    FVector ClientRepTargetLoc = FVector::ZeroVector;
    FRotator ClientRepTargetRot = FRotator::ZeroRotator;
    bool bHasClientRepTarget = false;
    bool bWasMountedOnClient = false;
    bool bAppearanceApplied = false;
    bool bProximityRenderActive = false;
    bool bProximityInitialized = false;
    bool bRTVisible = false;
    double NextProximityCheckAt = -1.0;
    double NextRTCheckAt = -1.0;
    double LastVisualNeededAt = -1.0;

    EResearcherAnimState ResolveEffectiveAnimState() const;
    void EnsureVisualPreload();
    void ApplyAppearanceAndAnims();
    void ReleaseAppearanceAndAnims();
    void ApplyPropAndVisibility();
    void UpdateMountedSeatTransform();
    void UpdateProximityPresentation(bool bForce = false);
    void UpdateRayTracingVisibility(bool bForce = false);
};
