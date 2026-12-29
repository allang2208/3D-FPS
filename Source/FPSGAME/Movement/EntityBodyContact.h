#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "EntityBodyContact.generated.h"

class AActor;
class ACharacter;
class UCapsuleComponent;
class UCharacterMovementComponent;
struct FCollisionQueryParams;

/** Relative physical mass tier controlling mutual soft-separation & tangential glide. */
enum class EEntityContactWeight : uint8
{
    Teammate  = 0, // Player <-> Player gentle slide-past (never blocks doorways or gunlines)
    Light     = 1, // Small agile creatures / minions (mass 0.35)
    Normal    = 2, // Standard humanoids & canines (mass 0.85)
    Player    = 3, // Living player character (mass 1.00)
    Heavy     = 4, // Heavy elites / brutes (mass 2.60)
    Immovable = 5, // Giant Lords & Bosses (infinite mass: player glides around smoothly)
};

/** Single cylindrical horizontal exclusion node in actor-local space (rotated by actor Yaw). */
struct FEntityEnvelopeNode
{
    float ForwardOffsetCm = 0.f;
    float LateralOffsetCm = 0.f;
    float RadiusCm        = 40.f;
    float BottomOffsetCm  = -90.f;
    float TopOffsetCm     = 90.f;
};

/** Decoupled entity-vs-entity body envelope (never enlarges NavMesh root capsule!). */
struct FEntityBodyProfile
{
    bool bEnabled = false;
    bool bIsPlayer = false;
    bool bHasCameraShield = false;
    EEntityContactWeight Weight = EEntityContactWeight::Normal;
    /** 1-3 longitudinal beads covering humanoid torso or elongated quadruped/boss bodies. */
    TArray<FEntityEnvelopeNode, TInlineAllocator<3>> Nodes;
    /** Cached maximum planar reach from actor origin (cm) for fast broadphase culling. */
    float BroadphaseRadiusCm = 45.f;

    void RecomputeBroadphase();
};

/** Active named reference-counted passthrough lease (prevents leaked ECC_Pawn ignores). */
struct FPawnPassthroughLeaseEntry
{
    FName Tag = NAME_None;
    double ExpiresAt = 0.0;
    bool bIgnoreAllPawns = true;
    TWeakObjectPtr<AActor> SpecificTarget;
};

/** Runtime registration record held by UEntityContactSubsystem. */
struct FRegisteredContactEntity
{
    TWeakObjectPtr<ACharacter> Character;
    /** Raw pointer key mirroring Character so RemoveEntityAtSwap always erases from EntityIndexMap even after GC. */
    const AActor* RawActorKey = nullptr;
    FEntityBodyProfile Profile;
    /** Client-only QueryOnly ECC_Camera shield primitives (NEVER created on Dedicated Server, NEVER block Visibility). */
    TArray<TWeakObjectPtr<UCapsuleComponent>, TInlineAllocator<4>> CameraShields;
    bool bBoneShieldsResolved = false;
    /** Active named passthrough leases preventing concurrent skills from clobbering SavedPawnResponse. */
    TArray<FPawnPassthroughLeaseEntry, TInlineAllocator<4>> PassthroughLeases;
    bool bHasSavedPawnResponse = false;
    ECollisionResponse SavedPawnResponse = ECR_Block;
    bool bPendingPawnRestore = false;
    float PendingRestoreAge = 0.f;
    float WallPinTimer = 0.f;
    bool bPinnedAgainstWall = false;
};

/**
 * Unified Player <-> Monster Anti-Interpenetration & Contact Governance Subsystem.
 *
 * Architecture:
 *  - Decouples slim NavMesh/doorway root capsules from realistic 3D body envelopes.
 *  - Provides Layer 1 capsule discipline (CanCharacterStepUpOn=ECB_No, no wild native physics shoves).
 *  - Provides Layer 2 mass-tiered soft blocking, tangential glide, wall/ledge-guarded swept depenetration,
 *    and lightweight monster-vs-monster crowd anti-stacking.
 *  - Provides Layer 3 universal client-only ECC_Camera shields (zero dedicated-server cost, zero Visibility occlusion).
 *  - Provides Layer 4 reference-counted FPawnPassthroughLease tokens (zero leaked ECC_Pawn ignores).
 */
UCLASS()
class FPSGAME_API UEntityContactSubsystem : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual bool ShouldCreateSubsystem(UObject* Outer) const override;

    /** Global scope CVar: 0=Off, 1=Phase1Pilots, 2=AllMonsters (default — Phase 2 full rollout). */
    static int32 GetContactGovernanceScope();

    /** Apply Layer 1 baseline capsule discipline (no step-up onto living capsules, no wild physics shoves). */
    static void ApplyLayer1CapsuleDiscipline(ACharacter* Character);

    /** Build anatomically grounded body-envelope profile for a character (player or monster). */
    static FEntityBodyProfile BuildDefaultProfile(const ACharacter* Character);

    /** Register / update a living character in the contact governance registry (also creates client-only ECC_Camera shields if profiled). */
    void RegisterEntity(ACharacter* Character, const FEntityBodyProfile& Profile);

    /** Immediately disable shields, release any active passthrough leases, and unregister (call on Death / EndPlay). */
    void UnregisterEntity(ACharacter* Character);

    /** True if the actor is currently registered and active in the contact governance registry. */
    bool IsEntityRegistered(const AActor* Actor) const;

    /** True if the actor currently has an active QueryOnly camera shield owned by this subsystem. */
    bool HasActiveCameraShield(const AActor* Actor) const;

    /** Append actors currently covered by an active passthrough lease with Viewer to a camera query. */
    void AppendPassthroughIgnoredActors(const AActor* Viewer, FCollisionQueryParams& Query) const;

    /**
     * Layer 4: Acquire a reference-counted passthrough lease (hard surfaces remain 100% blocking!).
     * Safe under concurrent skills (e.g. Leap + Pounce + Grab) and auto-expires on timeout/death.
     */
    void AcquirePassthroughLease(ACharacter* Owner, FName Tag, float MaxDurationSeconds,
        bool bIgnoreAllPawns = true, AActor* SpecificTarget = nullptr);

    /** Release a named passthrough lease; restores ECC_Pawn once all leases clear and capsules separate safely. */
    void ReleasePassthroughLease(ACharacter* Owner, FName Tag);

    /** True if either entity currently holds an active passthrough lease permitting overlap with the other. */
    bool AreMutuallyPassthrough(const AActor* A, const AActor* B) const;

    /**
     * Layer 2 (Player side — called inside UFPSCharacterMovementComponent::PerformMovement on BOTH
     * AutonomousProxy client prediction and Authority server move execution for zero rubber-banding):
     *  - Phase A (Pre-Move): smoothly strips inward velocity into monster envelopes while preserving tangential glide.
     */
    void ApplyPlayerApproachBarrier(ACharacter* Player, UCharacterMovementComponent* Move, float DeltaSeconds);

    /**
     * Layer 2 (Player side — Post-Move inside PerformMovement):
     *  - Gently separates any residual penetration via wall- & cliff-guarded swept displacement.
     */
    void ApplyPlayerPostMoveSeparation(ACharacter* Player, UCharacterMovementComponent* Move, float DeltaSeconds);

    /**
     * Layer 2 & 4 (Monster side — called from UMonsterCombatComponent::TickComponent):
     *  - Ticks lease timeouts & deferred safe ECC_Pawn restore (both server & simulated clients).
     *  - On Authority: applies bounded swept separation against overlapping players & nearby fellow monsters.
     */
    void TickMonsterContact(ACharacter* Monster, float DeltaSeconds);

    /**
     * Layer 4 Helper: Clamp a monster's forward melee lunge delta so its front envelope node
     * stops cleanly outside the target's body + extra camera clearance.
     */
    float ClampMeleeLungeDelta(const ACharacter* Attacker, const AActor* Target,
        const FVector& ForwardDir2D, float DesiredDeltaCm, float ExtraClearanceCm = 14.f) const;

    /** Swept contact against live players, including a teammate crossing a strike.
     *  An attack's flight lease can waive pawn blocking without waiving eye clearance. */
    float ClampMonsterStepToPlayers(const ACharacter* Attacker, const FVector& Direction,
        float Distance, float Skin, const AActor* AlreadyHandled = nullptr, bool GuardFlight = false,
        float DeltaZ = 0.f) const;
    FVector LimitAttackStep(const ACharacter* Attacker, const FVector& Delta, float Skin = 14.f) const;

    /**
     * Layer 2 Helper: Clamp a player's forward melee lunge step against all non-passthrough living
     * monster/mount envelopes via exact 2D ray-circle intersection (respects crouch height & passthrough leases).
     */
    float ClampPlayerLungeDistance(const ACharacter* Player, const FVector& ForwardDir2D,
        float DesiredDeltaCm, float ExtraClearanceCm = 6.f) const;

    /**
     * Envelope-Aware Combat Reach Helpers (prevents melee/spin-kick/sweep whiffs after body-envelope rollout!):
     *  - GetEnvelopeExtentAlongDir: distance from monster origin to outer edge of its body envelope along WorldDir2D.
     *  - ComputeEnvelopeSurfaceGap: actual surface-to-surface gap (cm) between monster envelope edge & target capsule.
     *  - ComputeEnvelopeAwareHitReach: returns max(BaseCenterReachCm, EnvelopeEdge + TargetR + MinSurfaceSwingCm).
     *  - ComputeMinCombatStopRange: safe AI stop-range floor strictly outside front envelope + player radius + margin.
     */
    float GetEnvelopeExtentAlongDir(const ACharacter* Monster, const FVector& WorldDir2D) const;
    float ComputeEnvelopeSurfaceGap(const ACharacter* Monster, const AActor* Target,
        float* OutMonsterExtent = nullptr, float* OutTargetRadius = nullptr) const;
    float ComputeEnvelopeAwareHitReach(const ACharacter* Monster, const AActor* Target,
        float BaseCenterReachCm, float MinSurfaceSwingCm) const;
    float ComputeMinCombatStopRange(const ACharacter* Monster, float ExtraMarginCm = 14.f) const;

    /**
     * Phase 3 Teleport Safety: if DesiredLoc overlaps a living player/monster envelope, nudge laterally
     * onto a clear walkable position (never teleports a boss directly inside a player's body or a wall).
     */
    FVector FindSafeNonOverlappingSpot(const ACharacter* Mover, const FVector& DesiredLoc) const;

    /** Query helper for diagnostics / automated commandlets. */
    bool ComputeDeepestNodeOverlap(const ACharacter* A, const ACharacter* B,
        float& OutPenetrationCm, FVector& OutNormalAFromB) const;

    int32 GetRegisteredEntityCount() const { return Entities.Num(); }

private:
    FRegisteredContactEntity* FindEntity(const AActor* Actor);
    const FRegisteredContactEntity* FindEntity(const AActor* Actor) const;
    void RemoveEntityAtSwap(int32 Index);
    void EnsureCameraShields(FRegisteredContactEntity& Entry);
    void DestroyCameraShields(FRegisteredContactEntity& Entry);
    void PruneDeadOrInvalidEntities();
    void RefreshPassthroughCollisionState(FRegisteredContactEntity& Entry, float DeltaSeconds);
    void PruneExpiredLeases(FRegisteredContactEntity& Entry, double Now);
    bool ComputeDeepestNodeOverlapEntry(const FRegisteredContactEntity& EA, const FRegisteredContactEntity& EB,
        float& OutPenetrationCm, FVector& OutNormalAFromB) const;
    bool AreMutuallyPassthroughEntries(const FRegisteredContactEntity* EA, const FRegisteredContactEntity* EB, double Now) const;
    void DrawDebugOverlays();
    bool IsCapsuleOverlappingBlockingPawn(const ACharacter* Character) const;
    bool SafeSweptHorizontalNudge(ACharacter* Character, UCharacterMovementComponent* Move,
        const FVector& Delta2D, bool bRequireWalkableFloor, bool& OutBlockedByWall) const;
    static float WeightToMass(EEntityContactWeight Weight);
    static FVector ComputeNodeWorldCenter(const ACharacter* Character, const FEntityEnvelopeNode& Node);

    TArray<FRegisteredContactEntity> Entities;
    /** O(1) Actor -> Entities index lookup kept strictly in sync with RemoveAtSwap. */
    TMap<const AActor*, int32> EntityIndexMap;
    uint64 LastPrunedFrame = MAX_uint64;
    uint64 LastDebugDrawFrame = MAX_uint64;
};
