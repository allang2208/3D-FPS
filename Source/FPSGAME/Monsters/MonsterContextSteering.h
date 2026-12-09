#pragma once

#include "CoreMinimal.h"

class AActor;
class ACharacter;
class AController;
class ANavigationData;
class UNavigationSystemV1;

/**
 * Lightweight per-agent steering hysteresis memory (Andrew Fray Context Steering).
 * Prevents left/right oscillation when navigating concave corners, pillars, or doorways.
 */
struct FMonsterSteerMemory
{
    /** Committed detour side (+1 = right, -1 = left, 0 = uncommitted). */
    float CommittedSide = 0.f;
    /** World time until which CommittedSide receives a directional hysteresis bias. */
    double CommitUntil = 0.0;
    /** Previous chosen steering heading for smooth angular continuity. */
    FVector LastSteerDir = FVector::ZeroVector;
    /** Last locally chosen bypass point to avoid immediately re-picking a failed side-step. */
    FVector LastBypassPoint = FVector::ZeroVector;
    double AvoidLastBypassUntil = 0.0;
    /** Staggered trace-budget cache (0.10-0.14s) so active steering avoids 24 traces/frame at 60-120 Hz. */
    FVector CachedSteerDir = FVector::ZeroVector;
    FVector CachedDesiredDir = FVector::ZeroVector;
    double NextSteerEvalAt = -100.0;

    void Reset()
    {
        CommittedSide = 0.f;
        CommitUntil = 0.0;
        LastSteerDir = FVector::ZeroVector;
        LastBypassPoint = FVector::ZeroVector;
        AvoidLastBypassUntil = 0.0;
        CachedSteerDir = FVector::ZeroVector;
        CachedDesiredDir = FVector::ZeroVector;
        NextSteerEvalAt = -100.0;
    }
};

/**
 * Shared local obstacle avoidance, corner escape, and lightweight ORCA-style ally separation.
 * - Synthesizes Context Steering (Interest - Danger directional maps with neighbor danger-bleed
 *   and side-commitment hysteresis) with lightweight reciprocal ally repulsion.
 * - Zero heap allocations in hot paths; dedicated-server native and frame-budget friendly.
 */
namespace MonsterContextSteering
{
    /**
     * 12-direction 2D Context Steering for grounded characters.
     * Returns a unit 2D heading (Z=0) around walls/corners/allies, or ZeroVector if completely boxed in.
     */
    FPSGAME_API FVector ComputeGroundSteeringDir(
        const ACharacter* Monster,
        const FVector& DesiredDir2D,
        const AActor* IgnoreTarget,
        FMonsterSteerMemory& Memory,
        double Now,
        float ProbeLengthCM = 0.f,
        bool bCheckCliffs = true,
        bool bApplyCrowdSeparation = true);

    /**
     * Mid-corridor local corner unhook: probes lateral NavMesh points around the monster's OWN
     * blocked position (rather than around the distant target) and verifies capsule sweep clearance.
     */
    FPSGAME_API bool FindLocalBypassWaypoint(
        const ACharacter* Monster,
        const AController* Controller,
        UNavigationSystemV1* Nav,
        const ANavigationData* Data,
        const FVector& Goal,
        const FVector& BlockedForward2D,
        FMonsterSteerMemory& Memory,
        double Now,
        FVector& OutWaypoint);

    /**
     * 11-direction 3D Context Steering for floating/flying enemies (e.g. ABlueCrystalSeveredHand).
     * Smoothly arcs horizontally and vertically around cave pillars, doorways, and ceilings.
     */
    FPSGAME_API FVector ComputeFlyingSteeringDir3D(
        const ACharacter* Flyer,
        const FVector& DesiredDir3D,
        const AActor* IgnoreTarget,
        FMonsterSteerMemory& Memory,
        double Now,
        float ProbeLengthCM = 0.f);
}
