#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterContextSteering.h"
#include "MonsterNavigationCache.h"
#include "MinerZombie.h"
#include "PriestessGuardLord.h"
#include "MonsterCombatComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/World.h"
#include "Navigation/PathFollowingComponent.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "NavigationData.h"
#include "CoreGlobals.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"

namespace
{
bool TakePursuitApproachBudget()
{
    static uint64 Frame = MAX_uint64;
    static uint8 Count = 0;
    if (Frame != GFrameCounter) { Frame = GFrameCounter; Count = 0; }
    if (Count >= 3) return false;
    ++Count;
    return true;
}

float SampleRemainingCorridorLength(const AMonsterAIController* AI, const FVector& Feet)
{
    const UPathFollowingComponent* Follow = AI ? AI->GetPathFollowingComponent() : nullptr;
    const FNavPathSharedPtr Path = Follow ? Follow->GetPath() : nullptr;
    if (Path.IsValid() && Path->GetPathPoints().IsValidIndex(Follow->GetNextPathIndex()))
    {
        return float(Path->GetLengthFromPosition(Feet, Follow->GetNextPathIndex()));
    }
    return MAX_flt;
}
}

void AMonsterAIController::ApplyTempLedgeOverride(UCharacterMovementComponent* Move, bool bAllowSafeStep)
{
    if (!Move) return;
    if (bAllowSafeStep)
    {
        if (!bSavedLedgeOverride)
        {
            bOriginalCanWalkOffLedges = Move->bCanWalkOffLedges;
            bSavedLedgeOverride = true;
        }
        Move->bCanWalkOffLedges = true;
    }
    else
    {
        RestoreLedgeOverride();
    }
}

void AMonsterAIController::RestoreLedgeOverride()
{
    if (!bSavedLedgeOverride) return;
    bSavedLedgeOverride = false;
    if (auto* Char = Cast<ACharacter>(GetPawn()))
    {
        if (auto* Move = Char->GetCharacterMovement())
        {
            Move->bCanWalkOffLedges = bOriginalCanWalkOffLedges;
        }
    }
}

void AMonsterAIController::ResetPursuitMovement()
{
    if (auto* Movement = Cast<UMonsterCharacterMovementComponent>(GetPawn()->GetMovementComponent()))
        Movement->SetPursuitStop(nullptr,0.f);
    // Invalidate the receipt before aborting so the old destination cannot
    // poison the next route. Clear detours and repath throttles on both solvers.
    PursuitRequest = FAIRequestID::InvalidRequest;
    StopMovement();
    RestoreLedgeOverride();
    SteerMemory.Reset();
    ProgressTarget.Reset();
    PursuitDirectSteerUntil = MinerDirectSteerUntil = LocalBypassUntil = 0.;
    FailedPursuitUntil = 0.;
    LastMove = -100.f;
    LastNavigateMinerAt = -100.;
    LastPursuitAcceptance = -1.f;
    ApproachSearchOffset = 0;
    bNavigationFailed = false;
    PursuitRemainingLength = MAX_flt;
    PursuitProgressPosition = MinerLastProgressPos = GetPawn()->GetActorLocation();
    PursuitProgressTime = MinerLastProgressTime = GetWorld()->GetTimeSeconds();
}

bool AMonsterAIController::IsActivelySteering() const
{
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    return Now < PursuitDirectSteerUntil || Now < MinerDirectSteerUntil || Now < LocalBypassUntil;
}

bool AMonsterAIController::ShouldAvoidNavigationGoal(const FVector& Goal, float Radius) const
{
    return GetWorld() && GetWorld()->GetTimeSeconds() < FailedPursuitUntil
        && FMath::Abs(Goal.Z - FailedPursuitDestination.Z) < 75.f
        && FVector::DistSquared2D(Goal, FailedPursuitDestination) < FMath::Square(Radius);
}

void AMonsterAIController::RememberNavigationFailure(const FVector& Destination)
{
    bNavigationFailed = true;
    FailedPursuitDestination = Destination;
    FailedPursuitUntil = GetWorld()->GetTimeSeconds() + 1.5;
}

void AMonsterAIController::OnMoveCompleted(FAIRequestID RequestID, const FPathFollowingResult& Result)
{
    if (PursuitRequest.IsValid() && RequestID == PursuitRequest)
    {
        PursuitRequest = FAIRequestID::InvalidRequest;
        PursuitRemainingLength = MAX_flt;
        if (Result.Code == EPathFollowingResult::Blocked || Result.Code == EPathFollowingResult::OffPath
            || Result.Code == EPathFollowingResult::Invalid)
        {
            RememberNavigationFailure(PursuitDestination);
        }
        else if (Result.IsSuccess())
        {
            bNavigationFailed = false;
        }
        // Aborted includes attack/control stops and replacement requests, not failed routes.
    }
    Super::OnMoveCompleted(RequestID, Result);
}

bool AMonsterAIController::NavigateTo(FVector Destination, float Acceptance, float RepathInterval, float DeltaSeconds, APawn* VisibleTarget)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_NavigateAttempt);
    auto* PawnCharacter = Cast<ACharacter>(GetPawn());
    if (!HasAuthority() || !PawnCharacter) return false;
    NotePursuitAttempt();

    UWorld* World = GetWorld();
    const double Now = World->GetTimeSeconds();
    auto* Move = PawnCharacter->GetCharacterMovement();
    if (auto* Movement=Cast<UMonsterCharacterMovementComponent>(Move))
        Movement->SetPursuitStop(VisibleTarget,Acceptance);
    const FVector Position = PawnCharacter->GetActorLocation();
    const FVector Feet = GetNavAgentLocation();
    const UCapsuleComponent* Capsule = PawnCharacter->GetCapsuleComponent();
    const float CapR = Capsule ? Capsule->GetScaledCapsuleRadius() : 34.f;
    Acceptance = FMath::Max(0.f, Acceptance);

    const bool bFollowing = GetMoveStatus() == EPathFollowingStatus::Moving && PursuitRequest.IsValid()
        && PursuitRequest == GetCurrentMoveRequestID();

    // A guard on clear ground should face the live target before advancing.
    // Do this before reusing a cached detour or an alternate goal on the ring.
    if (auto* Guard = Cast<APriestessGuardLord>(PawnCharacter);
        Guard && IsValid(VisibleTarget) && Guard->HasStraightApproach(VisibleTarget,Acceptance))
    {
        RestoreLedgeOverride();
        PursuitDirectSteerUntil = LocalBypassUntil = FailedPursuitUntil = 0.;
        SteerMemory.Reset();
        ApproachSearchOffset = 0;
        bNavigationFailed = false;
        if (GetMoveStatus() != EPathFollowingStatus::Idle)
        {
            PursuitRequest = FAIRequestID::InvalidRequest;
            StopMovement();
        }
        const FVector Direction = (VisibleTarget->GetNavAgentLocation()-Feet).GetSafeNormal2D();
        Guard->ConsumeMovementInputVector();
        if ((Guard->GetActorForwardVector() | Direction) < .96)
        {
            // The BT's stationary branch turns toward the target this tick.
            Move->StopMovementImmediately();
            return false;
        }
        Guard->AddMovementInput(Direction,1.f);
        return true;
    }

    // Helper: Tier-4 Context Steering + ORCA-style ally separation + safe ledge-lip release!
    auto TryContextSteer = [&](const FVector& SteerGoal, bool bStartBurst) -> bool
    {
        if (!Move || !Move->IsMovingOnGround()) return false;
        // Respect colossal boss pivot-lock (GetMaxSpeed == 0 while turning in place).
        if (Move->GetMaxSpeed() <= 15.f) return true;

        const FVector Desired2D = (SteerGoal - Feet).GetSafeNormal2D();
        if (Desired2D.IsNearlyZero()) return false;

        const FVector SteerDir = MonsterContextSteering::ComputeGroundSteeringDir(
            PawnCharacter, Desired2D, VisibleTarget, SteerMemory, Now, 0.f, true, true);
        if (SteerDir.IsNearlyZero())
        {
            RestoreLedgeOverride();
            return false;
        }

        if (bFollowing)
        {
            PursuitRequest = FAIRequestID::InvalidRequest;
            StopMovement();
        }
        // Cliff-verified steering direction safely steps across tiny 40cm terrain/stair seam lips without cliff-diving!
        ApplyTempLedgeOverride(Move, true);
        PawnCharacter->AddMovementInput(SteerDir, 1.f);
        if (!Move->bOrientRotationToMovement)
        {
            const float TurnRate = FMath::Clamp(float(Move->RotationRate.Yaw), 180.f, 540.f);
            const float NextYaw = FMath::FixedTurn(
                PawnCharacter->GetActorRotation().Yaw, SteerDir.Rotation().Yaw, TurnRate * FMath::Max(0.008f, DeltaSeconds));
            PawnCharacter->SetActorRotation(FRotator(0.f, NextYaw, 0.f));
        }
        bNavigationFailed = false;
        if (bStartBurst)
        {
            PursuitDirectSteerUntil = Now + 0.72;
            PursuitProgressPosition = Position;
            PursuitProgressTime = Now;
        }
        return true;
    };

    // 0A. Active short Context-Steering escape window: glide cleanly off the snagged corner before resuming NavMesh!
    if (Now < PursuitDirectSteerUntil)
    {
        if (TryContextSteer(Destination, false)) return true;
        PursuitDirectSteerUntil = 0.;
        RestoreLedgeOverride();
    }
    else
    {
        RestoreLedgeOverride();
    }

    // 0B. Active Local Bypass waypoint around a mid-corridor corner/prop: finish clearing the corner before replanning!
    if (Now < LocalBypassUntil)
    {
        if (FVector::DistSquared2D(Feet, LocalBypassPoint) <= FMath::Square(FMath::Max(38.f, CapR * 0.85f)))
        {
            LocalBypassUntil = 0.;
            PursuitProgressPosition = Position;
            PursuitProgressTime = Now;
            PursuitRemainingLength = MAX_flt;
            LastMove = -100.f; // Immediately resume main path toward Destination!
        }
        else if (bFollowing && (Now - PursuitProgressTime) < 0.80)
        {
            if (FVector::DistSquared2D(Position, PursuitProgressPosition) > FMath::Square(20.f))
            {
                PursuitProgressPosition = Position;
                PursuitProgressTime = Now;
            }
            return true;
        }
        else
        {
            // Local bypass itself stalled -> fall through immediately into Context Steering!
            LocalBypassUntil = 0.;
        }
    }

    // 1. Universal Stall Detection across ALL maps (dungeons, caves, village, hills, arenas)!
    //    Tracks BOTH real 2D displacement AND remaining NavMesh corridor length (Detour corridor progress).
    //    Pivot-locked colossal bosses (MaxSpeed == 0 while rotating) are never misflagged as stalled!
    const bool bBossPivoting = Move && (Move->GetMaxSpeed() <= 15.f);
    if (!bFollowing || bBossPivoting)
    {
        PursuitProgressPosition = Position;
        PursuitProgressTime = Now;
        PursuitRemainingLength = MAX_flt;
    }
    else
    {
        const float CurLeft = SampleRemainingCorridorLength(this, Feet);
        const bool bMoved2D = FVector::DistSquared2D(Position, PursuitProgressPosition) > FMath::Square(22.f);
        const bool bAdvancedCorridor = (PursuitRemainingLength == MAX_flt)
            || (CurLeft == MAX_flt)
            || (CurLeft < PursuitRemainingLength - 20.f);
        if (bMoved2D && bAdvancedCorridor)
        {
            PursuitProgressPosition = Position;
            PursuitProgressTime = Now;
            PursuitRemainingLength = CurLeft;
        }
        else if (PursuitRemainingLength == MAX_flt && CurLeft < MAX_flt)
        {
            PursuitRemainingLength = CurLeft;
        }
    }

    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
    const auto& Agent = GetNavAgentPropertiesRef();
    const ANavigationData* Data = Nav ? Nav->GetNavDataForProps(Agent, Feet) : nullptr;
    // On non-Hills maps, gracefully fall back to DefaultNavData if a wide monster's dedicated profile isn't baked
    // in this level, and tighten stall sensitivity so Context Steering clears tight corners!
    if (!Data && Nav && !bHillsPursuitRecovery)
    {
        Data = Nav->GetDefaultNavDataInstance();
    }
    const bool bCapsuleOverhangsNav = Data && (CapR > Data->GetConfig().AgentRadius + 2.5f);
    const double StallSeconds = bCapsuleOverhangsNav ? 0.65 : 0.95;
    const bool bStalled = bFollowing && !bBossPivoting && (Now - PursuitProgressTime) >= StallSeconds;

    if (!bStalled && (Now - LastMove) < RepathInterval) return bFollowing;
    if (bFollowing && !bStalled
        && FVector::DistSquared(Destination, LastDestination) < FMath::Square(45.f)
        && FMath::IsNearlyEqual(Acceptance, LastPursuitAcceptance, 5.f))
    {
        return true;
    }

    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_NavigateAdmitted);
    LastMove = float(Now);
    LastDestination = Destination;
    LastPursuitAcceptance = Acceptance;

    auto* Cache = World->GetSubsystem<UMonsterNavigationCache>();
    const auto StopFailedMove = [&]() -> bool
    {
        PursuitRequest = FAIRequestID::InvalidRequest;
        PursuitRemainingLength = MAX_flt;
        StopMovement();
        RememberNavigationFailure(Destination);
        return false;
    };

    const bool bHillsProfileMissing = bHillsPursuitRecovery && (!Data
        || Data->GetConfig().AgentRadius + KINDA_SMALL_NUMBER < Agent.AgentRadius
        || Data->GetConfig().AgentHeight + KINDA_SMALL_NUMBER < Agent.AgentHeight);
    if (!Data || bHillsProfileMissing)
    {
        // Even if NavData isn't ready yet on non-Hills maps, try safe ground Context Steering instead of freezing!
        if (!bHillsProfileMissing && TryContextSteer(Destination, true)) return true;
        return StopFailedMove();
    }

    const auto Submit = [&](const FVector& Goal, float Reach, bool bAllowPartial) -> EPathFollowingRequestResult::Type
    {
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_MoveToLocation);
        PursuitRequest = FAIRequestID::InvalidRequest;
        PursuitRemainingLength = MAX_flt;
        ++NavigationRequests;
        const auto Result = MoveToLocation(Goal, Reach, false, true, false, false, nullptr, bAllowPartial);
        if (Result == EPathFollowingRequestResult::RequestSuccessful)
        {
            PursuitRequest = GetCurrentMoveRequestID();
            PursuitDestination = Destination;
            bNavigationFailed = false;
            PursuitProgressPosition = Position;
            PursuitProgressTime = Now;
            PursuitRemainingLength = SampleRemainingCorridorLength(this, Feet);
        }
        return Result;
    };

    // Safe non-zero arrival floor so Recast edge projection never collapses Reach to 0 cm and pins the capsule!
    const float SafeMinReach = FMath::Min(Acceptance, FMath::Max(18.f, CapR * 0.42f));

    // 2. If STALLED mid-corridor (caught on a corner, pillar, doorway, or crowd):
    //    FIRST try Local Corner Bypass around OUR OWN position, then Context Steering slide!
    if (bStalled)
    {
        const FVector ImmediateNext = GetImmediateMoveDestination();
        const FVector BlockedFwd = (FVector::DistSquared2D(ImmediateNext, Feet) > 100.f)
            ? (ImmediateNext - Feet).GetSafeNormal2D()
            : (Destination - Feet).GetSafeNormal2D();
        FVector BypassPt;
        if (MonsterContextSteering::FindLocalBypassWaypoint(
            PawnCharacter, this, Nav, Data, Destination, BlockedFwd, SteerMemory, Now, BypassPt))
        {
            const auto BypassRes = Submit(BypassPt, FMath::Max(20.f, CapR * 0.45f), true);
            if (BypassRes == EPathFollowingRequestResult::RequestSuccessful)
            {
                LocalBypassPoint = BypassPt;
                LocalBypassUntil = Now + 1.65;
                return true;
            }
        }
        // Direct Context Steering wall-slide + ally separation escape around the corner!
        if (TryContextSteer(ImmediateNext.IsNearlyZero() ? Destination : ImmediateNext, true))
        {
            return true;
        }
        PursuitRequest = FAIRequestID::InvalidRequest;
        StopMovement();
        PursuitProgressPosition = Position;
        PursuitProgressTime = Now;
    }

    // 3. Tier 1 (Complete NavMesh path) & Tier 2 (Partial NavMesh path fallback for elevated/perched/walled targets)
    FNavLocation Goal;
    const float XY = FMath::Max(110.f, Agent.AgentRadius * 2.2f + 35.f);
    const bool bProjected = Cache && Cache->Project(Nav, Data, Destination, FVector(XY, XY, 150.f), Goal);
    if (bProjected && !bStalled && !ShouldAvoidNavigationGoal(Destination))
    {
        const float ProjDist = float(FVector::Dist2D(Goal.Location, Destination));
        const float Reach = FMath::Max(SafeMinReach, Acceptance - ProjDist);

        // Tier 1: Complete path
        auto Result = Submit(Goal.Location, Reach, false);
        if (Result == EPathFollowingRequestResult::RequestSuccessful) return true;
        if (Result == EPathFollowingRequestResult::AlreadyAtGoal
            && FVector::Dist2D(Feet, Destination) <= Acceptance + 10.f && FMath::Abs(Feet.Z - Destination.Z) <= 65.f)
        {
            bNavigationFailed = false;
            return false;
        }

        // Tier 2: Partial path (walks around walls/obstacles to the closest reachable edge instead of freezing!)
        Result = Submit(Goal.Location, FMath::Max(16.f, FMath::Min(Reach, 35.f)), true);
        if (Result == EPathFollowingRequestResult::RequestSuccessful) return true;
    }

    // 4. Tier 3: Bounded alternate approach ring around Destination (supports partial path fallback)
    if (Cache && TakePursuitApproachBudget())
    {
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_AlternateApproach);
        FVector NearSide = (Feet - Destination).GetSafeNormal2D();
        if (NearSide.IsNearlyZero()) NearSide = PawnCharacter->GetActorForwardVector().GetSafeNormal2D();
        const FVector CenterOffset = Position - Feet;
        const float Ring = FMath::Max(35.f, Acceptance - 10.f);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterApproachSpace), false, PawnCharacter);
        const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
        const auto Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), Capsule->GetScaledCapsuleHalfHeight());
        int32 Paths = 0;
        const uint8 Offset = ApproachSearchOffset;
        ApproachSearchOffset = (ApproachSearchOffset + 2) % 8;
        for (uint8 I = 0; I < 8 && Paths < 2; ++I)
        {
            const FVector Desired = Destination + NearSide.RotateAngleAxis(((Offset + I) % 8) * 45.f, FVector::UpVector) * Ring;
            FNavLocation Point;
            if (!Cache->Project(Nav, Data, Desired, FVector(FMath::Max(55.f, Agent.AgentRadius), FMath::Max(55.f, Agent.AgentRadius), 110.f), Point)
                || FMath::Abs(Point.Location.Z - Destination.Z) > 75.f
                || FVector::Dist2D(Point.Location, Destination) > FMath::Max(25.f, Acceptance))
            {
                continue;
            }
            if (bStalled && FVector::DistSquared2D(Point.Location, Feet) < FMath::Square(45.f)) continue;
            if (World->OverlapBlockingTestByChannel(Point.Location + CenterOffset + FVector(0, 0, 3.f),
                FQuat::Identity, Capsule->GetCollisionObjectType(), Shape, Query, Response))
            {
                continue;
            }
            ++Paths;
            const auto Result = Submit(Point.Location, FMath::Max(16.f, FMath::Min(25.f, Acceptance)), true);
            if (Result == EPathFollowingRequestResult::RequestSuccessful) return true;
            if (Result == EPathFollowingRequestResult::AlreadyAtGoal
                && FVector::Dist2D(Feet, Destination) <= Acceptance + 10.f && FMath::Abs(Feet.Z - Destination.Z) <= 65.f)
            {
                bNavigationFailed = false;
                return false;
            }
        }
    }

    // 5. Tier 4: Final Context-Steering obstacle slide before giving up!
    if (TryContextSteer(Destination, true)) return true;

    return StopFailedMove();
}

bool AMonsterAIController::NavigateMinerTo(FVector Destination, float Acceptance, APawn* VisibleTarget, float DeltaSeconds)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_NavigateMinerTo);
    auto* Miner = Cast<AMinerZombie>(GetPawn());
    if (!HasAuthority() || !Miner) return false;
    NotePursuitAttempt();

    // Always pursue live target position when visible (eliminates 0.1s Blackboard LastKnown lag!).
    if (IsValid(VisibleTarget))
        Destination = VisibleTarget->GetNavAgentLocation();

    UWorld* World = GetWorld();
    const double Now = World->GetTimeSeconds();
    const FVector Position = Miner->GetActorLocation();
    const FVector Feet = Miner->GetNavAgentLocation();
    const UCapsuleComponent* Cap = Miner->GetCapsuleComponent();
    const float CapR = Cap ? Cap->GetScaledCapsuleRadius() : 32.f;
    auto* Move = Miner->GetCharacterMovement();
    if (auto* Movement=Cast<UMonsterCharacterMovementComponent>(Move))
        Movement->SetPursuitStop(VisibleTarget,Acceptance);
    Acceptance = FMath::Max(18.f, Acceptance);

    // Track real world travel & corridor progress across ALL maps with fast 0.72s stall detection!
    const bool bFreshPursuit = (Now - LastNavigateMinerAt) > 0.35;
    LastNavigateMinerAt = Now;
    const bool bFollowing = (GetMoveStatus() == EPathFollowingStatus::Moving) && PursuitRequest.IsValid()
        && (PursuitRequest == GetCurrentMoveRequestID());
    if (bFreshPursuit || !bFollowing || MinerLastProgressTime <= 0. || FVector::DistSquared2D(Position, MinerLastProgressPos) > FMath::Square(18.f))
    {
        MinerLastProgressPos = Position;
        MinerLastProgressTime = Now;
    }
    const bool bStalled = !bFreshPursuit && bFollowing && ((Now - MinerLastProgressTime) >= 0.72);

    // Helper: Upgraded Tier-3 Context Steering + side-commitment hysteresis + ORCA ally separation!
    auto TryDirectSteer = [&](const FVector& SteerGoal, bool bForceKeepWindow) -> bool
    {
        if (!Move || !Move->IsMovingOnGround()) return false;
        const FVector BaseDir = (SteerGoal - Feet).GetSafeNormal2D();
        if (BaseDir.IsNearlyZero()) return false;

        const FVector Dir = MonsterContextSteering::ComputeGroundSteeringDir(
            Miner, BaseDir, VisibleTarget, SteerMemory, Now, 0.f, true, true);
        if (Dir.IsNearlyZero())
        {
            RestoreLedgeOverride();
            return false;
        }

        if (bFollowing)
        {
            PursuitRequest = FAIRequestID::InvalidRequest;
            StopMovement();
        }
        ApplyTempLedgeOverride(Move, true);
        Miner->AddMovementInput(Dir, 1.f);
        const float DesiredYaw = Dir.Rotation().Yaw;
        const float NextYaw = FMath::FixedTurn(Miner->GetActorRotation().Yaw, DesiredYaw, 440.f * FMath::Max(0.008f, DeltaSeconds));
        Miner->SetActorRotation(FRotator(0.f, NextYaw, 0.f));
        bNavigationFailed = false;
        if (bForceKeepWindow) MinerDirectSteerUntil = Now + 0.70;
        return true;
    };

    // Active Context-Steering recovery burst: glide cleanly off the corner/pillar without oscillating!
    if (Now < MinerDirectSteerUntil)
    {
        if (TryDirectSteer(Destination, false)) return true;
        MinerDirectSteerUntil = 0.;
        RestoreLedgeOverride();
    }
    else
    {
        RestoreLedgeOverride();
    }

    // Active Local Bypass waypoint around a mid-corridor corner/pillar
    if (Now < LocalBypassUntil)
    {
        if (FVector::DistSquared2D(Feet, LocalBypassPoint) <= FMath::Square(FMath::Max(38.f, CapR * 0.90f)))
        {
            LocalBypassUntil = 0.;
            MinerLastProgressPos = Position;
            MinerLastProgressTime = Now;
            LastMove = -100.f;
        }
        else if (bFollowing && !bStalled)
        {
            return true;
        }
        else
        {
            LocalBypassUntil = 0.;
        }
    }

    // Keep an actively advancing NavMesh path uninterrupted unless target moved significantly or we stalled!
    if (bFollowing && !bStalled && (Now - LastMove) < 0.25f) return true;
    if (bFollowing && !bStalled
        && FVector::DistSquared(Destination, LastDestination) < FMath::Square(42.f)
        && FMath::IsNearlyEqual(Acceptance, LastPursuitAcceptance, 8.f))
    {
        return true;
    }

    LastMove = float(Now);
    LastDestination = Destination;
    LastPursuitAcceptance = Acceptance;

    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
    const auto& Agent = GetNavAgentPropertiesRef();
    const ANavigationData* Data = Nav ? Nav->GetNavDataForProps(Agent, Feet) : nullptr;
    if (!Data && Nav) Data = Nav->GetDefaultNavDataInstance();
    auto* Cache = World->GetSubsystem<UMonsterNavigationCache>();

    auto SubmitNav = [&](const FVector& GoalLoc, float Reach, bool bAllowPartial) -> EPathFollowingRequestResult::Type
    {
        PursuitRequest = FAIRequestID::InvalidRequest;
        ++NavigationRequests;
        const auto Result = MoveToLocation(GoalLoc, Reach, false, true, false, false, nullptr, bAllowPartial);
        if (Result == EPathFollowingRequestResult::RequestSuccessful)
        {
            PursuitRequest = GetCurrentMoveRequestID();
            PursuitDestination = Destination;
            bNavigationFailed = false;
            if (bStalled) { MinerLastProgressPos = Position; MinerLastProgressTime = Now; }
        }
        return Result;
    };

    if (Data && Cache)
    {
        // When stalled mid-corridor, FIRST unhook from the local corner around OUR OWN position!
        if (bStalled)
        {
            const FVector NextDest = GetImmediateMoveDestination();
            const FVector BlockedFwd = (FVector::DistSquared2D(NextDest, Feet) > 100.f)
                ? (NextDest - Feet).GetSafeNormal2D()
                : (Destination - Feet).GetSafeNormal2D();
            FVector BypassPt;
            if (MonsterContextSteering::FindLocalBypassWaypoint(
                Miner, this, Nav, Data, Destination, BlockedFwd, SteerMemory, Now, BypassPt))
            {
                const auto Res = SubmitNav(BypassPt, FMath::Max(20.f, CapR * 0.45f), true);
                if (Res == EPathFollowingRequestResult::RequestSuccessful)
                {
                    LocalBypassPoint = BypassPt;
                    LocalBypassUntil = Now + 1.55;
                    return true;
                }
            }
            if (TryDirectSteer(NextDest.IsNearlyZero() ? Destination : NextDest, true))
            {
                MinerLastProgressPos = Position;
                MinerLastProgressTime = Now;
                return true;
            }
        }

        FNavLocation Goal;
        const float XY = FMath::Max(120.f, Agent.AgentRadius * 2.5f + 40.f);
        const bool bProjected = Cache->Project(Nav, Data, Destination, FVector(XY, XY, 180.f), Goal);
        if (bProjected && !bStalled)
        {
            const float SafeMinReach = FMath::Min(Acceptance, FMath::Max(18.f, CapR * 0.42f));
            const float Reach = FMath::Max(SafeMinReach, Acceptance - float(FVector::Dist2D(Goal.Location, Destination)));
            // Tier 1: Complete NavMesh path
            auto Res = SubmitNav(Goal.Location, Reach, false);
            if (Res == EPathFollowingRequestResult::RequestSuccessful) return true;
            // Tier 2A: Partial NavMesh path
            Res = SubmitNav(Goal.Location, FMath::Max(18.f, FMath::Min(Reach, 30.f)), true);
            if (Res == EPathFollowingRequestResult::RequestSuccessful) return true;
        }

        // Tier 2B: Swept 8-angle alternate approach ring around cover / stalled destination
        FVector NearSide = (Feet - Destination).GetSafeNormal2D();
        if (NearSide.IsNearlyZero()) NearSide = -Miner->GetActorForwardVector().GetSafeNormal2D();
        const float Ring = FMath::Clamp(Acceptance * 0.72f, 45.f, 220.f);
        const uint8 Offset = ApproachSearchOffset;
        ApproachSearchOffset = (ApproachSearchOffset + 2) % 8;
        int32 Tried = 0;
        for (uint8 I = 0; I < 8 && Tried < 3; ++I)
        {
            const float Ang = ((Offset + I) % 8) * 45.f;
            const FVector Desired = Destination + NearSide.RotateAngleAxis(Ang, FVector::UpVector) * Ring;
            FNavLocation Point;
            if (!Cache->Project(Nav, Data, Desired, FVector(80.f, 80.f, 150.f), Point)) continue;
            if (bStalled && FVector::DistSquared2D(Point.Location, Feet) < FMath::Square(45.f)) continue;
            ++Tried;
            const auto Res = SubmitNav(Point.Location, 20.f, true);
            if (Res == EPathFollowingRequestResult::RequestSuccessful) return true;
        }
    }

    // Tier 3: Context-Steering obstacle slide (12-ray danger-bleed + side-commitment + ORCA ally slip!)
    if (TryDirectSteer(Destination, true))
    {
        if (bStalled) { MinerLastProgressPos = Position; MinerLastProgressTime = Now; }
        return true;
    }

    // Genuinely blocked on all sides: stop cleanly so caller enters Idle instead of freezing mid-stride!
    PursuitRequest = FAIRequestID::InvalidRequest;
    StopMovement();
    bNavigationFailed = true;
    return false;
}
