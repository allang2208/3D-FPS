#pragma once

#include "CoreMinimal.h"

class UAnimSequence;
class UPhysicalMaterial;
class USkeletalMeshComponent;
struct FPoseSnapshot;
struct FHitResult;

/** Coarse anatomical hit region for localized death momentum (1-byte net-replicated). */
enum class EMonsterRagdollHitZone : uint8
{
    Default = 0,
    Head = 1,
    LeftFlank = 2,
    RightFlank = 3,
    LowerBody = 4
};

/** Short handoff window; owned by the existing monster control component/actor. */
struct FMonsterRagdollHandoff
{
    int32 FramesRemaining = 0;
    float SpeedLimit = 200.f;
    float ElapsedSeconds = 0.f;
};

/**
 * Scheme C — Native Chaos Decaying SLERP Muscle-Tone Tuning Profile.
 * Reusable across all Miner variants, humanoids, and opt-in custom rigs.
 * Uses Chaos acceleration-mode drives so stiffness/damping stay mass-invariant
 * from 62 kg Nurses to 200 kg Foremen/FatZombies.
 */
struct FMonsterRagdollTuningProfile
{
    bool bEnableMuscleDecay = true;
    bool bMinerAnatomicalLimits = false;
    bool bWitchRobeLimits = false;
    bool bCanineAnatomicalLimits = false;
    float TotalMassKg = 72.f;
    float LinearDamping = 0.72f;
    float TorsoAngularDamping = 2.6f;
    float LimbAngularDamping = 2.0f;
    float MaxAngularVelocityRad = 7.5f;
    float MaxDepenetrationVelocity = 58.f;
    uint8 PositionSolverIterations = 20;
    uint8 VelocitySolverIterations = 10;
    float MuscleDecaySeconds = 0.48f;
    float PassiveDampFadeStart = 0.60f;
    float PassiveDampFadeEnd = 1.35f;
    // Acceleration-mode SLERP drive strengths (rad/s^2 per rad, 1/s damping).
    float CoreStiffness = 115.f;
    float CoreDamping = 23.f;
    float ProximalStiffness = 68.f;
    float ProximalDamping = 16.f;
    float DistalStiffness = 40.f;
    float DistalDamping = 12.f;
    float PassiveTendonDamping = 6.5f;
    float ResidualFloorDamping = 2.2f;
    float LinearProjectionAlpha = 0.25f;
    float AngularProjectionAlpha = 0.22f;
    float LinearProjectionToleranceCm = 1.8f;
    float AngularProjectionToleranceDeg = 10.f;
    // Powered Ragdoll V3 (Active Animation-Driven SLERP + Staged Biological Decay + Hit-Zone Trauma):
    bool bPoweredAnimationDrive = false;
    float CoreFadeStartRatio = 0.42f;
    float ProximalDecayRatio = 0.84f;
    float DistalDecayRatio = 0.60f;
    float HitZoneTraumaScale = 0.18f;
    float GroundedDecayBoost = 2.4f;
};

/** Lightweight per-corpse state ticking SLERP muscle decay -> passive tendon friction -> 0 cost at freeze. */
struct FMonsterMuscleDecayState
{
    float ElapsedSeconds = 0.f;
    float DecaySeconds = 0.48f;
    float PassiveFadeStart = 0.60f;
    float PassiveFadeEnd = 1.35f;
    float CoreStiffness = 115.f;
    float CoreDamping = 23.f;
    float ProximalStiffness = 68.f;
    float ProximalDamping = 16.f;
    float DistalStiffness = 40.f;
    float DistalDamping = 12.f;
    float PassiveTendonDamping = 6.5f;
    float ResidualFloorDamping = 2.2f;
    float CoreFadeStartRatio = 0.f;
    float ProximalDecayRatio = 1.f;
    float DistalDecayRatio = 1.f;
    float HitZoneTraumaScale = 1.f;
    float GroundedDecayBoost = 1.f;
    EMonsterRagdollHitZone HitZone = EMonsterRagdollHitZone::Default;
    FName ContainerBone = NAME_None;
    bool bEnabled = false;
    bool bPoweredAnimationDrive = false;
    bool bTorsoGrounded = false;
    bool bOrientationDisabled = false;
    bool bDecayComplete = false;
};

struct FMonsterRagdollBodyState
{
    FTransform WorldTransform = FTransform::Identity;
    FVector LinearVelocity = FVector::ZeroVector;
    FVector AngularVelocity = FVector::ZeroVector;
};

/** Shared physical handoff for humanoids and custom rigs; gameplay owns all phases. */
namespace MonsterRagdollPhysics
{
    // ALS-Refactored-inspired body reads and initial speed limiting. MIT notice:
    // Docs/ThirdParty/ALS-Refactored-LICENSE.md. No ALS character/animation dependency.
    bool IsMuscleDecayEnabled();
    EMonsterRagdollHitZone ClassifyHitZone(FName HitBoneName);
    FMonsterRagdollTuningProfile MakeMinerCorpseProfile(float TotalMassKg = 72.f);
    FMonsterRagdollTuningProfile MakeHumanoidCorpseProfile(float TotalMassKg = 65.f, bool bWitchRobe = false);
    FMonsterRagdollTuningProfile MakeResearcherCorpseProfile();
    FMonsterRagdollTuningProfile MakeKnightCorpseProfile();
    FMonsterRagdollTuningProfile MakeJuggernautCorpseProfile();
    FMonsterRagdollTuningProfile MakeQuadrupedLordCorpseProfile(float TotalMassKg = 240.f);
    FMonsterRagdollTuningProfile MakeCanineCorpseProfile(float TotalMassKg = 52.f);
    UPhysicalMaterial* GetDeadWeightPhysicalMaterial();

    bool ReadBody(const USkeletalMeshComponent* Mesh, FName Bone, FMonsterRagdollBodyState& Out);
    FTransform BoneWorldTransform(const USkeletalMeshComponent* Mesh, FName Bone);
    FName ContainerRoot(const USkeletalMeshComponent* Mesh, FName AnchorBone);
    void AlignContainerRoot(USkeletalMeshComponent* Mesh, FName AnchorBone);
    void ApplyCorpsePhysicsTuning(USkeletalMeshComponent* Mesh, FName AnchorBone,
        const FMonsterRagdollTuningProfile& Profile, FMonsterMuscleDecayState& OutDecayState);
    /**
     * Joint-only Scheme C decaying SLERP muscle-tone setup for hybrid/specialized rigs
     * (e.g. Researcher with 19 exploding crystal shards, Knight with severed P2 arm, Juggernaut 500kg iron).
     * Preserves caller-authored body masses/crystal shards while upgrading anatomical joints to decaying SLERP
     * + ClampExact + bidirectional projection (optionally keeping leg linear projection off for thin floors).
     */
    void ApplyJointMuscleDecayOnly(USkeletalMeshComponent* Mesh, FName AnchorBone,
        const FMonsterRagdollTuningProfile& Profile, FMonsterMuscleDecayState& OutDecayState,
        bool bDisableLegLinearProjection, TFunctionRef<bool(FName)> ShouldDriveChildBone);
    void CaptureHandoffDriveTargets(USkeletalMeshComponent* Mesh, const FMonsterMuscleDecayState& DecayState);
    /** Returns true when Mesh's AnimInstance is actively driving a non-looping Death animation (never an Idle loop!). */
    bool HasLiveDeathAnimation(const USkeletalMeshComponent* Mesh);
    /** Configures live animation-driven Chaos SLERP motors when a non-looping death clip is active; safe fallback otherwise. */
    bool EnablePoweredRagdollDrive(USkeletalMeshComponent* Mesh, const FMonsterMuscleDecayState& DecayState,
        bool bKeepAnimsUnpausedForAttachments = false);
    /** Advances manual-clock death AnimInstances (Quadruped / FatZombie) while Powered Ragdoll V3 orientation drive is active. */
    void AdvancePoweredDeathAnim(USkeletalMeshComponent* Mesh, const FMonsterMuscleDecayState& DecayState, float DeltaSeconds);
    /** Lightweight torso ground-impact probe triggering Powered V3 2.4x GroundedDecayBoost on floor contact. */
    bool IsTorsoGroundedForDecay(const USkeletalMeshComponent* Mesh, FName AnchorBone,
        const FMonsterMuscleDecayState& DecayState, float MaxClearanceCm = 28.f);
    void UpdateMuscleDecay(USkeletalMeshComponent* Mesh, FMonsterMuscleDecayState& DecayState, float DeltaSeconds, bool bTorsoGrounded = false);
    void BeginHandoff(USkeletalMeshComponent* Mesh, FName AnchorBone, const FVector& LinearVelocity,
        const FVector& AngularVelocity, FMonsterRagdollHandoff& Handoff);
    void BeginPerBoneHandoff(USkeletalMeshComponent* Mesh, FName AnchorBone, UAnimSequence* Clip, float ClipTime,
        const FVector& AnchorLinearVelocity, const FVector& AnchorAngularVelocity,
        EMonsterRagdollHitZone HitZone, FMonsterRagdollHandoff& Handoff);
    void LimitHandoffSpeed(USkeletalMeshComponent* Mesh, FMonsterRagdollHandoff& Handoff, float DeltaSeconds);
    bool IsSettled(const USkeletalMeshComponent* Mesh, float LinearSpeed, float AngularSpeed);
    /**
     * Traces for a genuine physical blocking floor surface (WorldStatic / WorldDynamic),
     * skipping QueryOnly PostProcess/trigger volumes (such as HedgeMaze GardenGrade BoxComponent)
     * and rejecting start-penetrating hits.
     */
    bool TraceBlockingFloor(const UWorld* World, const FVector& Start, const FVector& End,
        const AActor* IgnoreActor, FHitResult& Out, float MinNormalZ = 0.35f);
    bool FindGround(const USkeletalMeshComponent* Mesh, FName AnchorBone, FHitResult& Out);
    // Physical support requires contact at an anatomical collision volume,
    // rather than merely finding a floor below a bone pivot.
    bool FindSupport(const USkeletalMeshComponent* Mesh, FHitResult& Out);
    void RelaxJointDrives(USkeletalMeshComponent* Mesh);
    // Whole-body height adjustment only for the non-physical animation fallback.
    void GroundAnimatedPose(USkeletalMeshComponent* Mesh);
    // Death-only retirement; status/FX timers and corpse lifespan stay owned
    // by their original systems. Living knockdown never calls this.
    // Set bLockClothLOD=true when preserving a suspended Chaos Cloth drape at LOD0.
    void RetireCorpseTicks(USkeletalMeshComponent* Mesh, bool bLockClothLOD = false);
    // Disables URO and offscreen tick culling so Chaos BlendInPhysics and
    // handoff pose sampling always update rendered ComponentSpaceTransforms.
    void PrepareMeshForRagdoll(USkeletalMeshComponent* Mesh);
    // Guarantees a synchronous animation/snapshot evaluation writes into
    // ComponentSpaceTransforms even if URO or offscreen culling was active.
    void ForceEvaluatePose(USkeletalMeshComponent* Mesh);
    void CapturePose(USkeletalMeshComponent* Mesh, FPoseSnapshot& Out);
    void RebasePose(FPoseSnapshot& Pose, const FTransform& OldMeshWorld, const FTransform& NewMeshWorld);
}
