#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterContextSteering.h"
#include "Mutant3.h"
#include "MantisM27Monster.h"
#include "WolfMonster.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Navigation/PathFollowingComponent.h"
#include "NavigationData.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"

bool AMonsterAIController::NavigateFeralTo(FVector Destination, float Acceptance, APawn* VisibleTarget)
{
    auto* Mutant = Cast<AMutant3>(GetPawn());
    auto* Canine = Cast<AWolfMonster>(GetPawn());
    auto* Mantis = Cast<AMantisM27Monster>(GetPawn());
    auto* Hunter = Cast<ACharacter>(GetPawn());
    if (!Hunter || (!Mutant && !Mantis && (!Canine || !Canine->bUsePredictiveHunting))) return false;
    NotePursuitAttempt();
    const bool LiveMantisPursuit = Mantis && IsValid(VisibleTarget);
    const bool LiveForestWolfPursuit = Canine && Canine->ActorHasTag(TEXT("ForestWolf")) && IsValid(VisibleTarget);
    // The knowledge service retains evidence, not a fresh moving goal. Follow
    // the current feet position and keep the existing nav projection/obstacle
    // handling; never let a visible runner drag us towards an old stop point.
    if (LiveMantisPursuit || LiveForestWolfPursuit) Destination = VisibleTarget->GetNavAgentLocation();
    const float AttackRange = Mutant ? Mutant->GetClawStartDistance() : Mantis ? Mantis->MeleeStartDistance(VisibleTarget) : Canine->BiteTriggerRange;
    const auto CanReach = [&](const FVector& From, float Range)
    {
        return Mutant ? Mutant->CanClawFrom(VisibleTarget, From, Range)
            : Mantis ? Mantis->CanMeleeFrom(VisibleTarget, From, Range)
            : Canine->CanBiteFrom(VisibleTarget, From, Range);
    };
    const bool Moving = GetMoveStatus() == EPathFollowingStatus::Moving;
    const double Now = GetWorld()->GetTimeSeconds();
    auto* Move = Hunter->GetCharacterMovement();
    if (auto* Movement=Cast<UMonsterCharacterMovementComponent>(Move))
        Movement->SetPursuitStop(VisibleTarget,Acceptance);

    // Active Context-Steering unstick window for Feral hunters caught on wall corners / pillars!
    if (Now < PursuitDirectSteerUntil)
    {
        const FVector Desired2D = (Destination - Hunter->GetNavAgentLocation()).GetSafeNormal2D();
        const FVector SteerDir = MonsterContextSteering::ComputeGroundSteeringDir(
            Hunter, Desired2D, VisibleTarget, SteerMemory, Now, 0.f, true, true);
        if (!SteerDir.IsNearlyZero() && Move && Move->IsMovingOnGround())
        {
            ApplyTempLedgeOverride(Move, true);
            Hunter->AddMovementInput(SteerDir, 1.f);
            bNavigationFailed = false;
            return true;
        }
        PursuitDirectSteerUntil = 0.;
        RestoreLedgeOverride();
    }
    else
    {
        RestoreLedgeOverride();
    }

    // Active Local Bypass waypoint around a mid-corridor corner
    if (Now < LocalBypassUntil)
    {
        if (FVector::DistSquared2D(Hunter->GetNavAgentLocation(), LocalBypassPoint) <= FMath::Square(42.f))
        {
            LocalBypassUntil = 0.;
            LastMove = -100.f;
        }
        else if (Moving && Hunter->GetVelocity().Size2D() >= 25.f)
        {
            return true;
        }
        else
        {
            LocalBypassUntil = 0.;
        }
    }

    if (Now - LastMove < (LiveMantisPursuit ? .12 : LiveForestWolfPursuit ? .18 : Mantis ? .35 : .65)) return Moving;
    const bool Blocked = Moving && Hunter->GetVelocity().Size2D() < 25.f;
    if (Moving && !Blocked && FVector::DistSquared(Destination, LastDestination) < FMath::Square((LiveMantisPursuit || LiveForestWolfPursuit) ? 20.f : 45.f))
        return true;

    LastMove = float(Now);
    LastDestination = Destination;
    ++NavigationRequests;
    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    const auto& Agent = GetNavAgentPropertiesRef();
    const FVector Feet = Hunter->GetNavAgentLocation();
    const ANavigationData* Data = Nav ? Nav->GetNavDataForProps(Agent, Feet) : nullptr;
    if (!Data && Nav && !bHillsPursuitRecovery) Data = Nav->GetDefaultNavDataInstance();
    if (!Data)
    {
        StopMovement();
        bNavigationFailed = true;
        return false;
    }

    // When physically blocked mid-corridor (e.g. corner snag or unseen obstacle), FIRST unhook around OUR OWN position!
    if (Blocked)
    {
        const FVector NextPt = GetImmediateMoveDestination();
        const FVector BlockedFwd = (FVector::DistSquared2D(NextPt, Feet) > 100.f)
            ? (NextPt - Feet).GetSafeNormal2D()
            : (Destination - Feet).GetSafeNormal2D();
        FVector BypassPt;
        if (MonsterContextSteering::FindLocalBypassWaypoint(
            Hunter, this, Nav, Data, Destination, BlockedFwd, SteerMemory, Now, BypassPt))
        {
            const auto BypassRes = MoveToLocation(BypassPt, 20.f, false, true, false, false, nullptr, true);
            if (BypassRes == EPathFollowingRequestResult::RequestSuccessful)
            {
                LocalBypassPoint = BypassPt;
                LocalBypassUntil = Now + 1.45;
                bNavigationFailed = false;
                return true;
            }
        }
    }

    const FVector CenterOffset = Hunter->GetActorLocation() - Feet;
    FNavLocation Goal;
    const bool Projected = Nav->ProjectPointToNavigation(Destination, Goal, FVector(120, 120, 150), Data);
    // Keep a still-advancing path. Retry a stalled one after the normal request
    // interval, even if the target has not moved (the old shortcut held forever).
    if ((!Blocked || !VisibleTarget) && Projected)
    {
        // Acceptance is measured against the real target, not a nav projection
        // that may already be up to 120 cm closer to the approaching monster.
        float Reach = FMath::Max(16.f, Acceptance - FVector::Dist2D(Goal.Location, Destination));
        if (VisibleTarget && !CanReach(Goal.Location + CenterOffset, AttackRange)) Reach = 16.f;
        auto Result = MoveToLocation(Goal.Location, Reach, false, true, false, false, nullptr, false);
        if (Result == EPathFollowingRequestResult::RequestSuccessful)
        {
            bNavigationFailed = false;
            return true;
        }
        if (Result == EPathFollowingRequestResult::AlreadyAtGoal &&
            (!VisibleTarget || CanReach(Hunter->GetActorLocation(), AttackRange)))
        {
            bNavigationFailed = false;
            return false;
        }
        // Partial path fallback when target perches on a rock/crate/rail!
        Result = MoveToLocation(Goal.Location, FMath::Min(Reach, 25.f), false, true, false, false, nullptr, true);
        if (Result == EPathFollowingRequestResult::RequestSuccessful)
        {
            bNavigationFailed = false;
            return true;
        }
    }

    // A blocked approach or unusable projected goal needs an actual attack
    // position. Only accept complete paths on this agent's navmesh, at a height
    // and distance that can hit the target with a clear line of sight.
    bool Found = false;
    FVector BestGoal = FVector::ZeroVector;
    double BestCost = TNumericLimits<double>::Max();
    if (IsValid(VisibleTarget))
    {
        FVector Away = (Feet-Destination).GetSafeNormal2D();
        if (Away.IsNearlyZero()) Away = -Hunter->GetActorForwardVector();
        const float RingRadius = FMath::Max(65.f, AttackRange-(Mantis ? 30.f : 40.f));
        const auto* Capsule = Hunter->GetCapsuleComponent();
        FCollisionQueryParams Params(SCENE_QUERY_STAT(Mutant3Approach), false, Hunter);
        Params.AddIgnoredActor(VisibleTarget);
        const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
        const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),
            Capsule->GetScaledCapsuleHalfHeight()-2.f);
        FVector OldGoal = FVector::ZeroVector;
        const auto OldPath = GetPathFollowingComponent()->GetPath();
        const bool HadPath = OldPath.IsValid() && !OldPath->GetPathPoints().IsEmpty();
        if (HadPath) OldGoal = OldPath->GetPathPoints().Last().Location;
        for (float Angle : {0.f, 45.f, -45.f, 90.f, -90.f, 135.f, -135.f, 180.f})
        {
            const FVector Candidate = Destination+Away.RotateAngleAxis(Angle, FVector::UpVector)*RingRadius;
            FNavLocation Point;
            if (!Nav->ProjectPointToNavigation(Candidate, Point, FVector(65,65,60), Data) ||
                !CanReach(Point.Location+CenterOffset, AttackRange-10.f)) continue;
            FPathFindingQuery Query(this, *Data, Feet, Point.Location, Data->GetDefaultQueryFilter());
            Query.SetAllowPartialPaths(false);
            const FPathFindingResult Path = Nav->FindPathSync(Agent, Query);
            if (!Path.IsSuccessful() || !Path.Path.IsValid() || Path.Path->IsPartial()) continue;
            // Navmesh paths alone do not account for every blocking pawn or
            // newly closed obstacle. Reject a first step the capsule cannot take.
            const auto& Points = Path.Path->GetPathPoints();
            FVector Next = Point.Location;
            for (const auto& Step : Points)
                if (FVector::Dist2D(Step.Location, Feet) > 5.f) { Next = Step.Location; break; }
            const FVector Step = (Next-Feet).GetClampedToMaxSize(90.f);
            FHitResult Hit;
            if (GetWorld()->SweepSingleByChannel(Hit, Hunter->GetActorLocation(),
                Hunter->GetActorLocation()+Step, FQuat::Identity, Capsule->GetCollisionObjectType(), Shape, Params, Response)) continue;
            double Cost = Path.Path->GetLength();
            if (Blocked && HadPath && FVector::Dist2D(Point.Location, OldGoal) < 65.f) Cost += 300.f;
            if (Cost < BestCost) { BestCost = Cost; BestGoal = Point.Location; Found = true; }
        }
    }
    if (Found)
    {
        const auto Result = MoveToLocation(BestGoal, 16.f, false, true, false, false, nullptr, true);
        if (Result != EPathFollowingRequestResult::Failed)
        {
            bNavigationFailed = false;
            return Result == EPathFollowingRequestResult::RequestSuccessful;
        }
    }
    // Final Context-Steering obstacle slide fallback before giving up!
    if (Move && Move->IsMovingOnGround())
    {
        const FVector Desired2D = (Destination - Feet).GetSafeNormal2D();
        const FVector SteerDir = MonsterContextSteering::ComputeGroundSteeringDir(
            Hunter, Desired2D, VisibleTarget, SteerMemory, Now, 0.f, true, true);
        if (!SteerDir.IsNearlyZero())
        {
            StopMovement();
            ApplyTempLedgeOverride(Move, true);
            Hunter->AddMovementInput(SteerDir, 1.f);
            PursuitDirectSteerUntil = Now + 0.65;
            bNavigationFailed = false;
            return true;
        }
    }
    StopMovement();
    bNavigationFailed = true;
    return false;
}
