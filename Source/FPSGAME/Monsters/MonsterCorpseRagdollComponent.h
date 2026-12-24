#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Animation/PoseSnapshot.h"
#include "MonsterRagdollPhysics.h"
#include "MonsterCorpseRagdollComponent.generated.h"

class USkeletalMeshComponent;
class UM14SoftBodyDeathComponent;
DECLARE_MULTICAST_DELEGATE_TwoParams(FMonsterSoftBodyImpact, const FVector&, float);

UENUM(BlueprintType)
enum class EMonsterCorpseRig : uint8 { Canine, Maggot, HandBrain, FleshHand, Mawcrawler, HangingBell, SpiralPillar, M66, GantryJuggernaut, Humanoid };

/** Death-only physics; no living knockdown/get-up behavior and no idle tick. */
UCLASS(ClassGroup=AI)
class FPSGAME_API UMonsterCorpseRagdollComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UMonsterCorpseRagdollComponent();
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaSeconds, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Corpse") EMonsterCorpseRig Rig = EMonsterCorpseRig::Canine;
    /** Powered Ragdoll V3 active animation-driven SLERP muscle decay (enabled by default for all articulated rigs). */
    UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category="Corpse") bool bEnableMuscleDecay = true;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Corpse", meta=(ClampMin="0", Units="s")) float MinimumPhysicsSeconds = .75f;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Corpse", meta=(ClampMin=".1", Units="s")) float StableSeconds = .35f;
    /** Optional mass override (kg) for giant humanoid bosses (e.g. 165 kg SteleCantor); 0 uses rig default (85 kg). */
    UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category="Corpse", meta=(ClampMin="0")) float OverrideMassKg = 0.f;

    void PrepareDeath(USkeletalMeshComponent* Mesh);
    void SetDeathHitZone(EMonsterRagdollHitZone InHitZone) { PendingHitZone = InHitZone; }
    /** True ONLY for boneless/flesh rigs or hit-surface-only meshes (<8 constraints); articulated rigs use Powered Ragdoll V3. */
    bool ShouldUseSoftBodyDeath(const USkeletalMeshComponent* Mesh) const;
    bool TryStartSoftDeath(USkeletalMeshComponent* Mesh);
    bool HasSoftDeath() const;
    FMonsterSoftBodyImpact OnSoftBodyImpact;
    void RecordDeathPose(USkeletalMeshComponent* Mesh, float DeltaSeconds, bool bPoseAlreadyEvaluated = false);
    bool Start(USkeletalMeshComponent* Mesh, const FVector& ImpactVelocity = FVector::ZeroVector, bool bKeepCurrentPose = false);
    bool WasAttempted() const { return bAttempted; }
    bool IsFrozen() const { return bFrozen; }
    /** Opt-in local corpse visuals; never grants damage, loot or lifetime authority. */
    bool bAllowClientPresentation = false;
    void FreezeAnimatedPose(USkeletalMeshComponent* Mesh);
    int32 SimulatedBodyCount() const { return bSimulating ? PhysicsBodyCount : 0; }
    bool CanReleaseCorpseBudget() const;
    void FreezeForBudget();
private:
    FName SelectAnchor(USkeletalMeshComponent* Mesh) const;
    void AlignRootAndTune();
    void CaptureFloorGuard();
    void EnforceFloorAntiTunnelGuard();
    void FreezePose(bool bFromPhysics);
    void ReleaseBudget();

    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> BodyMesh;
    UPROPERTY(Transient) FPoseSnapshot FrozenPose;
    FName AnchorBone;
    FTransform PreviousAnchor = FTransform::Identity;
    FVector InheritedVelocity = FVector::ZeroVector;
    FVector PoseVelocity = FVector::ZeroVector;
    FVector PoseAngularVelocity = FVector::ZeroVector;
    FMonsterRagdollHandoff Handoff;
    FMonsterMuscleDecayState MuscleDecay;
    EMonsterRagdollHitZone PendingHitZone = EMonsterRagdollHitZone::Default;
    int32 PhysicsBodyCount = 0;
    float PhysicsAge = 0.f, ProbeAge = 0.f, StableAge = 0.f;
    float GuardFloorZ = 0.f;
    bool bHasFloorGuard = false;
    bool bHavePreviousPose = false, bAttempted = false, bSimulating = false;
    bool bFrozen = false, bGrounded = false, bBudgetOwned = false;
    UPROPERTY(Transient) TObjectPtr<UM14SoftBodyDeathComponent> SoftDeath;
};
