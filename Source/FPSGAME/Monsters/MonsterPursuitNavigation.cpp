#include "MonsterAIController.h"
#include "MonsterNavigationCache.h"
#include "MinerZombie.h"
#include "MonsterCombatComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/World.h"
#include "Navigation/PathFollowingComponent.h"
#include "NavigationSystem.h"
#include "NavigationData.h"
#include "CoreGlobals.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"

namespace
{
bool TakePursuitApproachBudget()
{
    static uint64 Frame=MAX_uint64;
    static uint8 Count=0;
    if(Frame!=GFrameCounter){Frame=GFrameCounter;Count=0;}
    if(Count>=2)return false;
    ++Count;return true;
}
}

bool AMonsterAIController::ShouldAvoidNavigationGoal(const FVector& Goal,float Radius) const
{
    return GetWorld()&&GetWorld()->GetTimeSeconds()<FailedPursuitUntil
        &&FMath::Abs(Goal.Z-FailedPursuitDestination.Z)<75.f
        &&FVector::DistSquared2D(Goal,FailedPursuitDestination)<FMath::Square(Radius);
}

void AMonsterAIController::RememberNavigationFailure(const FVector& Destination)
{
    bNavigationFailed=true;
    FailedPursuitDestination=Destination;
    FailedPursuitUntil=GetWorld()->GetTimeSeconds()+2.;
}

void AMonsterAIController::OnMoveCompleted(FAIRequestID RequestID,const FPathFollowingResult& Result)
{
    if(PursuitRequest.IsValid()&&RequestID==PursuitRequest)
    {
        PursuitRequest=FAIRequestID::InvalidRequest;
        if(Result.Code==EPathFollowingResult::Blocked||Result.Code==EPathFollowingResult::OffPath
            ||Result.Code==EPathFollowingResult::Invalid)RememberNavigationFailure(PursuitDestination);
        else if(Result.IsSuccess())bNavigationFailed=false;
        // Aborted includes attack/control stops and replacement requests, not failed routes.
    }
    Super::OnMoveCompleted(RequestID,Result);
}

void AMonsterAIController::NavigateTo(FVector Destination,float Acceptance,float RepathInterval)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_NavigateAttempt);
    auto* PawnCharacter=Cast<ACharacter>(GetPawn());
    if(!HasAuthority()||!PawnCharacter)return;
    NotePursuitAttempt();
    const float Now=GetWorld()->GetTimeSeconds();
    const bool Following=GetMoveStatus()==EPathFollowingStatus::Moving&&PursuitRequest.IsValid()
        &&PursuitRequest==GetCurrentMoveRequestID();
    const FVector Position=PawnCharacter->GetActorLocation();
    if(!Following||FVector::DistSquared2D(Position,PursuitProgressPosition)>FMath::Square(25.f))
    {PursuitProgressPosition=Position;PursuitProgressTime=Now;}
    const bool Stalled=bHillsPursuitRecovery&&Following&&Now-PursuitProgressTime>=3.;
    if(Now-LastMove<RepathInterval)return;
    Acceptance=FMath::Max(0.f,Acceptance);
    if(Following&&!Stalled
        &&FVector::DistSquared(Destination,LastDestination)<FMath::Square(45.f)
        &&FMath::IsNearlyEqual(Acceptance,LastPursuitAcceptance,5.f))return;
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_NavigateAdmitted);
    LastMove=Now;LastDestination=Destination;LastPursuitAcceptance=Acceptance;
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    const auto& Agent=GetNavAgentPropertiesRef();
    const FVector Feet=GetNavAgentLocation();
    const auto* Data=Nav?Nav->GetNavDataForProps(Agent,Feet):nullptr;
    auto* Cache=GetWorld()->GetSubsystem<UMonsterNavigationCache>();
    const auto StopFailedMove=[&]()
    {
        PursuitRequest=FAIRequestID::InvalidRequest;
        StopMovement();RememberNavigationFailure(Destination);
    };
    // Shared pursuit also drives shrine objectives (which are not player targets).
    // A valid request can be physically blocked by the exit crowd or a late prop.
    // Retire it and use the existing bounded alternate-approach search instead of
    // waiting forever merely because PathFollowing still reports Moving.
    if(Stalled)
    {
        StopFailedMove();PursuitProgressPosition=Position;PursuitProgressTime=Now;
    }
    if(!Data || (bHillsPursuitRecovery && (Data->GetConfig().AgentRadius+KINDA_SMALL_NUMBER<Agent.AgentRadius
        || Data->GetConfig().AgentHeight+KINDA_SMALL_NUMBER<Agent.AgentHeight)))
    {StopFailedMove();return;}
    const auto Submit=[&](const FVector& Goal,float Reach)
    {
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_MoveToLocation);
        // MoveTo may synchronously abort the old request. It must not overwrite this receipt.
        PursuitRequest=FAIRequestID::InvalidRequest;
        ++NavigationRequests;
        const auto Result=MoveToLocation(Goal,Reach,false,true,false,false,nullptr,false);
        if(Result==EPathFollowingRequestResult::RequestSuccessful)
        {
            PursuitRequest=GetCurrentMoveRequestID();PursuitDestination=Destination;
            bNavigationFailed=false;
        }
        return Result;
    };
    FNavLocation Goal;
    const float XY=FMath::Max(100.f,Agent.AgentRadius*2.f+30.f);
    const bool Projected=Cache->Project(Nav,Data,Destination,FVector(XY,XY,100),Goal);
    if(Projected&&!ShouldAvoidNavigationGoal(Destination))
    {
        // The triangle inequality keeps the final stop within the real target's range.
        // A wide-agent projection already displaced toward us cannot add its error to Reach.
        const float Reach=FMath::Max(0.f,Acceptance-float(FVector::Dist2D(Goal.Location,Destination)));
        const auto Result=Submit(Goal.Location,Reach);
        if(Result==EPathFollowingRequestResult::RequestSuccessful)return;
        if(Result==EPathFollowingRequestResult::AlreadyAtGoal
            &&FVector::Dist2D(Feet,Destination)<=Acceptance+5.f&&FMath::Abs(Feet.Z-Destination.Z)<=50.f)
        {bNavigationFailed=false;return;}
    }
    // A projected endpoint outside the real stop range, or an obstructed route,
    // needs another approach. Admit at most two batches/frame and two paths/batch.
    if(!TakePursuitApproachBudget())return;
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_AlternateApproach);
    FVector NearSide=(Feet-Destination).GetSafeNormal2D();
    if(NearSide.IsNearlyZero())NearSide=PawnCharacter->GetActorForwardVector().GetSafeNormal2D();
    const auto* Capsule=PawnCharacter->GetCapsuleComponent();
    const FVector CenterOffset=PawnCharacter->GetActorLocation()-Feet;
    const float Ring=FMath::Max(0.f,Acceptance-10.f);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterApproachSpace),false,PawnCharacter);
    const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
    const auto Shape=FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),Capsule->GetScaledCapsuleHalfHeight());
    int32 Paths=0;
    const uint8 Offset=ApproachSearchOffset;
    ApproachSearchOffset=(ApproachSearchOffset+2)%8;
    for(uint8 I=0;I<8&&Paths<2;++I)
    {
        const FVector Desired=Destination+NearSide.RotateAngleAxis(((Offset+I)%8)*45.f,FVector::UpVector)*Ring;
        FNavLocation Point;
        if(!Cache->Project(Nav,Data,Desired,FVector(FMath::Max(45.f,Agent.AgentRadius),FMath::Max(45.f,Agent.AgentRadius),60.f),Point)
            ||FMath::Abs(Point.Location.Z-Destination.Z)>50.f
            ||FVector::Dist2D(Point.Location,Destination)>FMath::Max(0.f,Acceptance-5.f))continue;
        if(GetWorld()->OverlapBlockingTestByChannel(Point.Location+CenterOffset+FVector(0,0,3.f),
            FQuat::Identity,Capsule->GetCollisionObjectType(),Shape,Query,Response))continue;
        ++Paths;
        const auto Result=Submit(Point.Location,FMath::Min(5.f,Acceptance));
        if(Result==EPathFollowingRequestResult::RequestSuccessful)return;
        if(Result==EPathFollowingRequestResult::AlreadyAtGoal
            &&FVector::Dist2D(Feet,Destination)<=Acceptance+5.f&&FMath::Abs(Feet.Z-Destination.Z)<=50.f)
        {bNavigationFailed=false;return;}
    }
    StopFailedMove();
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

    const double Now = GetWorld()->GetTimeSeconds();
    const FVector Position = Miner->GetActorLocation();
    const FVector Feet = Miner->GetNavAgentLocation();
    Acceptance = FMath::Max(15.f, Acceptance);

    // Track real world travel across ALL maps (dungeons, caves, hills, test arenas) with fast 0.75s stall detection!
    const bool bFollowing = (GetMoveStatus() == EPathFollowingStatus::Moving) && PursuitRequest.IsValid()
        && (PursuitRequest == GetCurrentMoveRequestID());
    if (MinerLastProgressTime <= 0. || FVector::DistSquared2D(Position, MinerLastProgressPos) > FMath::Square(18.f))
    {
        MinerLastProgressPos = Position;
        MinerLastProgressTime = Now;
    }
    const bool bStalled = (Now - MinerLastProgressTime) >= 0.75;

    // Helper: Tier-3 Direct Walkable-Ground Obstacle-Slide Steering (eliminates open-ground NavMesh seam/slope stalls!)
    auto TryDirectSteer = [&](bool bForceKeepWindow) -> bool
    {
        auto* Move = Miner->GetCharacterMovement();
        if (!Move || !Move->IsMovingOnGround()) return false;
        FVector BaseDir = (Destination - Feet).GetSafeNormal2D();
        if (BaseDir.IsNearlyZero()) return false;

        const auto* Cap = Miner->GetCapsuleComponent();
        const float CapR = Cap ? Cap->GetScaledCapsuleRadius() : 32.f;
        const float CapH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 90.f;
        const FCollisionShape ProbeShape = FCollisionShape::MakeCapsule(FMath::Max(12.f, CapR * 0.88f), FMath::Max(20.f, CapH - 18.f));
        FCollisionQueryParams SweepParams(SCENE_QUERY_STAT(MinerDirectSteer), false, Miner);
        if (IsValid(VisibleTarget)) SweepParams.AddIgnoredActor(VisibleTarget);
        FCollisionObjectQueryParams WorldStaticObj;
        WorldStaticObj.AddObjectTypesToQuery(ECC_WorldStatic);
        WorldStaticObj.AddObjectTypesToQuery(ECC_WorldDynamic);

        static const float AnglesDeg[] = { 0.f, 35.f, -35.f, 70.f, -70.f, 105.f, -105.f };
        for (float Ang : AnglesDeg)
        {
            const FVector Dir = BaseDir.RotateAngleAxis(Ang, FVector::UpVector).GetSafeNormal2D();
            // 1) Forward horizontal clearance check (ignores fellow monsters so crowds never freeze!)
            FHitResult BlockHit;
            const FVector Start = Position + FVector(0.f, 0.f, 16.f);
            const FVector End = Start + Dir * FMath::Max(55.f, CapR + 36.f);
            if (GetWorld()->SweepSingleByObjectType(BlockHit, Start, End, FQuat::Identity, WorldStaticObj, ProbeShape, SweepParams))
                continue;

            // 2) Cliff / hole guard: confirm walkable ground ahead within [-135, +75] cm Z
            FHitResult FloorHit;
            const FVector StepAhead = Position + Dir * FMath::Max(65.f, CapR + 40.f);
            if (!GetWorld()->LineTraceSingleByObjectType(FloorHit, StepAhead + FVector(0.f, 0.f, 75.f),
                StepAhead - FVector(0.f, 0.f, CapH + 135.f), WorldStaticObj, SweepParams) || FloorHit.ImpactNormal.Z < 0.55f)
                continue;

            if (bFollowing)
            {
                PursuitRequest = FAIRequestID::InvalidRequest;
                StopMovement();
            }
            Miner->AddMovementInput(Dir, 1.f);
            // Smooth facing along steering heading
            const float DesiredYaw = Dir.Rotation().Yaw;
            const float NextYaw = FMath::FixedTurn(Miner->GetActorRotation().Yaw, DesiredYaw, 420.f * FMath::Max(0.008f, DeltaSeconds));
            Miner->SetActorRotation(FRotator(0.f, NextYaw, 0.f));
            bNavigationFailed = false;
            if (bForceKeepWindow) MinerDirectSteerUntil = Now + 0.55;
            return true;
        }
        return false;
    };

    // If we are inside an active short direct-steer recovery burst, keep gliding smoothly around the seam/lip!
    if (Now < MinerDirectSteerUntil)
    {
        if (TryDirectSteer(false)) return true;
        MinerDirectSteerUntil = 0.;
    }

    // Keep an actively advancing NavMesh path uninterrupted unless target moved significantly or we stalled!
    if (bFollowing && !bStalled && (Now - LastMove) < 0.25f) return true;
    if (bFollowing && !bStalled
        && FVector::DistSquared(Destination, LastDestination) < FMath::Square(42.f)
        && FMath::IsNearlyEqual(Acceptance, LastPursuitAcceptance, 8.f))
    {
        return true;
    }

    LastMove = Now;
    LastDestination = Destination;
    LastPursuitAcceptance = Acceptance;

    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    const auto& Agent = GetNavAgentPropertiesRef();
    const ANavigationData* Data = Nav ? Nav->GetNavDataForProps(Agent, Feet) : nullptr;
    // Resilient fallback: if wide/tall Boss capsule (e.g. Foreman 40x236) has no dedicated RecastNavMesh
    // on a Hills tile or test map, fall back to DefaultNavData instead of freezing!
    if (!Data && Nav) Data = Nav->GetDefaultNavDataInstance();
    auto* Cache = GetWorld()->GetSubsystem<UMonsterNavigationCache>();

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
        FNavLocation Goal;
        const float XY = FMath::Max(120.f, Agent.AgentRadius * 2.5f + 40.f);
        // Widened Z=180 cm projection so gentle hills, ramps, and stairs NEVER drop out of NavMesh!
        const bool bProjected = Cache->Project(Nav, Data, Destination, FVector(XY, XY, 180.f), Goal);
        if (bProjected && !bStalled)
        {
            const float Reach = FMath::Max(10.f, Acceptance - float(FVector::Dist2D(Goal.Location, Destination)));
            // Tier 1: Complete NavMesh path
            auto Res = SubmitNav(Goal.Location, Reach, false);
            if (Res == EPathFollowingRequestResult::RequestSuccessful) return true;
            // Tier 2A: Partial NavMesh path (cleanly walks around real walls to closest navigable edge!)
            Res = SubmitNav(Goal.Location, FMath::Min(Reach, 20.f), true);
            if (Res == EPathFollowingRequestResult::RequestSuccessful) return true;
        }

        // Tier 2B: Swept 8-angle alternate approach ring around cover / stalled spot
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
            if (bStalled && FVector::DistSquared2D(Point.Location, Feet) < FMath::Square(40.f)) continue;
            ++Tried;
            const auto Res = SubmitNav(Point.Location, 15.f, true);
            if (Res == EPathFollowingRequestResult::RequestSuccessful) return true;
        }
    }

    // Tier 3: Direct Walkable-Ground Obstacle-Slide Steering (seamless chase over open ground, seams & slopes!)
    if (TryDirectSteer(true))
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
