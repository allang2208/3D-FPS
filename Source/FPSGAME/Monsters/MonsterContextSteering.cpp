#include "MonsterContextSteering.h"
#include "MonsterCombatComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "NavigationData.h"
#include "NavigationSystem.h"

namespace MonsterContextSteering
{
namespace
{
constexpr int32 GroundSlotCount = 12;

FCollisionObjectQueryParams MakeWorldObstacleQuery()
{
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_WorldStatic);
    ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    return ObjParams;
}

/** Deterministic tie-breaker (+1 or -1) when two opposite detour sides score identically. */
float DeterministicSideSign(const AActor* Actor)
{
    return (Actor && (Actor->GetUniqueID() & 1u)) ? 1.f : -1.f;
}
}

FVector ComputeGroundSteeringDir(
    const ACharacter* Monster,
    const FVector& DesiredDir2D,
    const AActor* IgnoreTarget,
    FMonsterSteerMemory& Memory,
    double Now,
    float ProbeLengthCM,
    bool bCheckCliffs,
    bool bApplyCrowdSeparation)
{
    if (!Monster || !Monster->GetWorld()) return FVector::ZeroVector;
    const FVector BaseDir = DesiredDir2D.GetSafeNormal2D();
    if (BaseDir.IsNearlyZero()) return FVector::ZeroVector;

    UWorld* World = Monster->GetWorld();
    const UCapsuleComponent* Cap = Monster->GetCapsuleComponent();
    const UCharacterMovementComponent* Move = Monster->GetCharacterMovement();
    const float CapR = Cap ? Cap->GetScaledCapsuleRadius() : 34.f;
    const float CapH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 90.f;
    const float StepH = Move ? FMath::Clamp(Move->MaxStepHeight, 24.f, 50.f) : 40.f;

    const float ProbeLen = (ProbeLengthCM > 10.f)
        ? ProbeLengthCM
        : FMath::Clamp(CapR * 2.25f + 42.f, 95.f, 340.f);

    // Lifted probe capsule clears normal stair treads while faithfully catching walls, corners & props.
    const float ProbeRadius = FMath::Max(12.f, CapR * 0.90f);
    const float ProbeHalfH = FMath::Max(ProbeRadius, CapH - StepH * 0.60f);
    const FCollisionShape ProbeShape = FCollisionShape::MakeCapsule(ProbeRadius, ProbeHalfH);
    const float LiftZ = FMath::Max(12.f, (CapH - ProbeHalfH) + 4.f);
    const FVector Pos = Monster->GetActorLocation();
    const FVector SweepStart = Pos + FVector(0.f, 0.f, LiftZ);

    FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterContextSteer), false, Monster);
    if (IgnoreTarget) Query.AddIgnoredActor(IgnoreTarget);
    const FCollisionObjectQueryParams WorldObj = MakeWorldObstacleQuery();

    const FVector BaseRight = FVector::CrossProduct(FVector::UpVector, BaseDir).GetSafeNormal2D();
    const float DefaultSign = DeterministicSideSign(Monster);
    // Reuse staggered 0.11-0.14s cached direction when desired heading hasn't sharply reversed (saves ~10x physics traces!).
    if (Now < Memory.NextSteerEvalAt && !Memory.CachedSteerDir.IsNearlyZero()
        && FVector::DotProduct(Memory.CachedDesiredDir, BaseDir) > 0.72f)
    {
        return Memory.CachedSteerDir;
    }
    const bool bHasCommitted = (Now < Memory.CommitUntil) && (FMath::Abs(Memory.CommittedSide) > 0.5f);
    const float PreferredSide = bHasCommitted ? Memory.CommittedSide : DefaultSign;

    FVector SlotDirs[GroundSlotCount];
    float Interest[GroundSlotCount];
    float Danger[GroundSlotCount];
    float RawDanger[GroundSlotCount];

    for (int32 I = 0; I < GroundSlotCount; ++I)
    {
        // Slot 0 = straight ahead (0 deg), stepping every 30 deg around full 360 circle.
        const float AngleDeg = float(I) * 30.f;
        const FVector Dir = BaseDir.RotateAngleAxis(AngleDeg, FVector::UpVector).GetSafeNormal2D();
        SlotDirs[I] = Dir;

        // Interest: forward alignment (shifted slightly positive so side detours can still win when front is blocked).
        const float Align = float(FVector::DotProduct(Dir, BaseDir));
        float IntVal = FMath::Max(0.06f, (Align + 0.35f) / 1.35f);

        // Side-commitment hysteresis prevents concave-corner left/right ping-pong!
        const float SideProj = float(FVector::DotProduct(Dir, BaseRight));
        if (FMath::Abs(SideProj) > 0.22f)
        {
            const float SideMatch = (SideProj * PreferredSide > 0.f) ? 1.f : -1.f;
            IntVal += (bHasCommitted ? 0.34f : 0.04f) * SideMatch * FMath::Abs(SideProj);
        }

        // Gentle temporal continuity with prior chosen heading.
        if (!Memory.LastSteerDir.IsNearlyZero())
        {
            IntVal += 0.14f * FMath::Max(0.f, float(FVector::DotProduct(Dir, Memory.LastSteerDir)));
        }
        Interest[I] = FMath::Max(0.02f, IntVal);
        RawDanger[I] = 0.f;
        Danger[I] = 0.f;
    }

    // 1. Static/Dynamic world wall & corner sweep + cliff drop-off guard.
    for (int32 I = 0; I < GroundSlotCount; ++I)
    {
        const FVector& Dir = SlotDirs[I];
        FHitResult BlockHit;
        if (World->SweepSingleByObjectType(BlockHit, SweepStart, SweepStart + Dir * ProbeLen,
            FQuat::Identity, WorldObj, ProbeShape, Query))
        {
            const float Proximity = BlockHit.bStartPenetrating ? 1.0f : FMath::Clamp(1.f - BlockHit.Time, 0.12f, 1.0f);
            RawDanger[I] = FMath::Max(RawDanger[I], Proximity);
        }

        if (bCheckCliffs && RawDanger[I] < 0.90f)
        {
            const FVector StepAhead = Pos + Dir * FMath::Max(65.f, CapR + 38.f);
            FHitResult FloorHit;
            if (!World->LineTraceSingleByObjectType(FloorHit,
                StepAhead + FVector(0.f, 0.f, 75.f),
                StepAhead - FVector(0.f, 0.f, CapH + 140.f),
                WorldObj, Query) || FloorHit.ImpactNormal.Z < 0.52f)
            {
                RawDanger[I] = 1.0f;
            }
        }
    }

    // 2. Danger neighbor bleed (classic Andrew Fray Context Steering): smooth corner clearance!
    for (int32 I = 0; I < GroundSlotCount; ++I)
    {
        const int32 Prev = (I + GroundSlotCount - 1) % GroundSlotCount;
        const int32 Next = (I + 1) % GroundSlotCount;
        Danger[I] = FMath::Clamp(
            FMath::Max(RawDanger[I], 0.44f * FMath::Max(RawDanger[Prev], RawDanger[Next])),
            0.f, 1.f);
    }

    // 3. Lightweight ORCA/RVO-inspired ally crowd separation (capped at 6 nearest same-floor allies).
    if (bApplyCrowdSeparation)
    {
        const float SepRadius = FMath::Clamp(CapR * 3.6f + 75.f, 180.f, 460.f);
        TArray<FOverlapResult> PawnHits;
        FCollisionQueryParams PawnQuery(SCENE_QUERY_STAT(MonsterContextCrowd), false, Monster);
        if (IgnoreTarget) PawnQuery.AddIgnoredActor(IgnoreTarget);
        World->OverlapMultiByObjectType(PawnHits, Pos, FQuat::Identity,
            FCollisionObjectQueryParams(ECC_Pawn), FCollisionShape::MakeSphere(SepRadius), PawnQuery);

        const FVector MyVel2D = Monster->GetVelocity().GetSafeNormal2D() * Monster->GetVelocity().Size2D();
        int32 AlliesProcessed = 0;
        for (const FOverlapResult& Ov : PawnHits)
        {
            if (AlliesProcessed >= 6) break;
            const APawn* Other = Cast<APawn>(Ov.GetActor());
            if (!Other || Other == Monster || Other == IgnoreTarget) continue;
            if (Other->FindComponentByClass<UMonsterCombatComponent>() == nullptr) continue;

            const FVector ToOther = Other->GetActorLocation() - Pos;
            if (FMath::Abs(ToOther.Z) > CapH + 45.f) continue;
            const float Dist2D = ToOther.Size2D();
            const float OtherR = Other->GetSimpleCollisionRadius();
            const float MinClear = CapR + OtherR + 32.f;
            if (Dist2D < 1.f || Dist2D > SepRadius) continue;

            ++AlliesProcessed;
            const FVector DirToOther = ToOther.GetSafeNormal2D();
            // Weight more strongly when closing toward the ally (ORCA relative velocity principle).
            const FVector RelVel = MyVel2D - FVector(Other->GetVelocity().X, Other->GetVelocity().Y, 0.f);
            const float Closing = FMath::Max(0.f, float(FVector::DotProduct(RelVel, DirToOther)));
            const float CloseUrgency = FMath::Clamp(1.f - (Dist2D - MinClear * 0.5f) / FMath::Max(60.f, SepRadius - MinClear * 0.5f), 0.f, 1.f);
            const float Weight = FMath::Clamp(CloseUrgency * (0.65f + FMath::Min(0.45f, Closing / 350.f)), 0.f, 0.85f);

            // Deterministic right-hand / ID passing tangent encourages shoulder-to-shoulder slip past in doorways.
            const float PassSign = (Monster->GetUniqueID() < Other->GetUniqueID()) ? 1.f : -1.f;
            const FVector Tangent = FVector::CrossProduct(FVector::UpVector, DirToOther).GetSafeNormal2D() * PassSign;

            for (int32 I = 0; I < GroundSlotCount; ++I)
            {
                const float TowardAlly = FMath::Max(0.f, float(FVector::DotProduct(SlotDirs[I], DirToOther)));
                if (TowardAlly > 0.25f)
                {
                    Danger[I] = FMath::Clamp(Danger[I] + TowardAlly * Weight * 0.72f, 0.f, 0.96f);
                }
                const float AlongPass = FMath::Max(0.f, float(FVector::DotProduct(SlotDirs[I], Tangent)));
                if (AlongPass > 0.35f)
                {
                    Interest[I] += AlongPass * Weight * 0.22f;
                }
            }
        }
    }

    // 4. Solve Context Map: pick best non-blocked slot + lightly blend with adjacent safe neighbors for silky curves.
    int32 BestIdx = -1;
    float BestScore = -1.f;
    for (int32 I = 0; I < GroundSlotCount; ++I)
    {
        if (RawDanger[I] >= 0.88f) continue;
        const float Score = Interest[I] * (1.f - 0.75f * Danger[I]);
        if (Score > BestScore)
        {
            BestScore = Score;
            BestIdx = I;
        }
    }

    if (BestIdx < 0)
    {
        // All slots partially obstructed: pick the least dangerous slot so monster can still back out of a dead-end corner.
        float MinDanger = 2.f;
        for (int32 I = 0; I < GroundSlotCount; ++I)
        {
            if (RawDanger[I] < MinDanger)
            {
                MinDanger = RawDanger[I];
                BestIdx = I;
            }
        }
        if (BestIdx < 0 || MinDanger >= 0.99f)
        {
            return FVector::ZeroVector;
        }
    }

    FVector Chosen = SlotDirs[BestIdx] * FMath::Max(0.1f, BestScore);
    const int32 PrevIdx = (BestIdx + GroundSlotCount - 1) % GroundSlotCount;
    const int32 NextIdx = (BestIdx + 1) % GroundSlotCount;
    if (RawDanger[PrevIdx] < 0.72f)
    {
        const float S = Interest[PrevIdx] * (1.f - 0.75f * Danger[PrevIdx]);
        Chosen += SlotDirs[PrevIdx] * (S * 0.35f);
    }
    if (RawDanger[NextIdx] < 0.72f)
    {
        const float S = Interest[NextIdx] * (1.f - 0.75f * Danger[NextIdx]);
        Chosen += SlotDirs[NextIdx] * (S * 0.35f);
    }

    FVector OutDir = Chosen.GetSafeNormal2D();
    if (OutDir.IsNearlyZero()) OutDir = SlotDirs[BestIdx];

    // Update side-commitment memory whenever actively detouring off straight-ahead (> ~24 deg).
    const float ChosenSideProj = float(FVector::DotProduct(OutDir, BaseRight));
    if (FMath::Abs(ChosenSideProj) > 0.38f)
    {
        Memory.CommittedSide = (ChosenSideProj > 0.f) ? 1.f : -1.f;
        Memory.CommitUntil = Now + 1.45;
    }
    else if (RawDanger[0] < 0.15f && Now >= Memory.CommitUntil)
    {
        Memory.CommittedSide = 0.f;
    }

    if (!Memory.LastSteerDir.IsNearlyZero())
    {
        OutDir = (Memory.LastSteerDir * 0.25f + OutDir * 0.75f).GetSafeNormal2D();
        if (OutDir.IsNearlyZero()) OutDir = SlotDirs[BestIdx];
    }
    Memory.LastSteerDir = OutDir;
    Memory.CachedSteerDir = OutDir;
    Memory.CachedDesiredDir = BaseDir;
    const float Stagger = 0.03f * (float(GetTypeHash(Monster) & 255) / 255.f);
    Memory.NextSteerEvalAt = Now + 0.11 + Stagger;
    return OutDir;
}

bool FindLocalBypassWaypoint(
    const ACharacter* Monster,
    const AController* Controller,
    UNavigationSystemV1* Nav,
    const ANavigationData* Data,
    const FVector& Goal,
    const FVector& BlockedForward2D,
    FMonsterSteerMemory& Memory,
    double Now,
    FVector& OutWaypoint)
{
    if (!Monster || !Monster->GetWorld() || !Nav || !Data) return false;
    UWorld* World = Monster->GetWorld();
    const UCapsuleComponent* Cap = Monster->GetCapsuleComponent();
    const UCharacterMovementComponent* Move = Monster->GetCharacterMovement();
    if (!Cap) return false;

    const FVector Feet = Monster->GetNavAgentLocation();
    const FVector Forward = BlockedForward2D.IsNearlyZero()
        ? (Goal - Feet).GetSafeNormal2D()
        : BlockedForward2D.GetSafeNormal2D();
    if (Forward.IsNearlyZero()) return false;

    const float CapR = Cap->GetScaledCapsuleRadius();
    const float CapH = Cap->GetScaledCapsuleHalfHeight();
    const float StepH = Move ? FMath::Clamp(Move->MaxStepHeight, 24.f, 50.f) : 40.f;
    const float BypassDist = FMath::Clamp(CapR * 3.4f, 140.f, 310.f);
    const FCollisionShape TravelShape = FCollisionShape::MakeCapsule(
        FMath::Max(12.f, CapR * 0.90f),
        FMath::Max(14.f, CapH - StepH * 0.55f));
    const FVector Lift(0.f, 0.f, StepH + TravelShape.GetCapsuleHalfHeight() + 3.f);

    FCollisionQueryParams SweepQ(SCENE_QUERY_STAT(MonsterLocalBypass), false, Monster);
    const FCollisionObjectQueryParams WorldObj = MakeWorldObstacleQuery();

    const float PrefSide = (Now < Memory.CommitUntil && FMath::Abs(Memory.CommittedSide) > 0.5f)
        ? Memory.CommittedSide
        : DeterministicSideSign(Monster);
    static const float BaseAngles[] = { 55.f, -55.f, 90.f, -90.f, 125.f, -125.f, 155.f, -155.f };

    float BestScore = MAX_flt;
    bool bFound = false;
    FVector BestPt = FVector::ZeroVector;
    float BestSide = PrefSide;

    for (float BaseAng : BaseAngles)
    {
        const float Ang = BaseAng * PrefSide;
        const FVector Dir = Forward.RotateAngleAxis(Ang, FVector::UpVector).GetSafeNormal2D();
        const FVector Desired = Feet + Dir * BypassDist;

        FNavLocation OnNav;
        if (!Nav->ProjectPointToNavigation(Desired, OnNav, FVector(FMath::Max(55.f, CapR), FMath::Max(55.f, CapR), 110.f), Data))
            continue;
        if (FMath::Abs(OnNav.Location.Z - Feet.Z) > 95.f) continue;
        if (FVector::DistSquared2D(Feet, OnNav.Location) < FMath::Square(80.f)) continue;
        if (Now < Memory.AvoidLastBypassUntil && FVector::DistSquared2D(OnNav.Location, Memory.LastBypassPoint) < FMath::Square(100.f))
            continue;

        // Verify clear NavMesh corridor & physical capsule path (static/dynamic walls) to the bypass point!
        FVector HitEdge;
        if (Data->Raycast(Feet, OnNav.Location, HitEdge, Data->GetDefaultQueryFilter(), Controller))
            continue;
        if (World->SweepTestByObjectType(Feet + Lift, OnNav.Location + Lift, FQuat::Identity, WorldObj, TravelShape, SweepQ))
            continue;

        // Prefer points that stay closer to the goal while favoring committed detour side (anti-ping-pong).
        float Score = float(FVector::Dist2D(OnNav.Location, Goal));
        if (BaseAng < 0.f) Score += 85.f;
        if (FMath::Abs(BaseAng) > 120.f) Score += 120.f;
        if (Score < BestScore)
        {
            BestScore = Score;
            BestPt = OnNav.Location;
            BestSide = (Ang > 0.f) ? 1.f : -1.f;
            bFound = true;
        }
    }

    if (bFound)
    {
        OutWaypoint = BestPt;
        Memory.CommittedSide = BestSide;
        Memory.CommitUntil = Now + 1.8;
        Memory.LastBypassPoint = BestPt;
        Memory.AvoidLastBypassUntil = Now + 2.5;
    }
    return bFound;
}

FVector ComputeFlyingSteeringDir3D(
    const ACharacter* Flyer,
    const FVector& DesiredDir3D,
    const AActor* IgnoreTarget,
    FMonsterSteerMemory& Memory,
    double Now,
    float ProbeLengthCM)
{
    if (!Flyer || !Flyer->GetWorld()) return DesiredDir3D.GetSafeNormal();
    const FVector BaseDir = DesiredDir3D.GetSafeNormal();
    if (BaseDir.IsNearlyZero()) return FVector::ZeroVector;
    if (Now < Memory.NextSteerEvalAt && !Memory.CachedSteerDir.IsNearlyZero()
        && FVector::DotProduct(Memory.CachedDesiredDir, BaseDir) > 0.72f)
    {
        return Memory.CachedSteerDir;
    }

    UWorld* World = Flyer->GetWorld();
    const UCapsuleComponent* Cap = Flyer->GetCapsuleComponent();
    const float CapR = Cap ? Cap->GetScaledCapsuleRadius() : 40.f;
    const float ProbeLen = (ProbeLengthCM > 10.f)
        ? ProbeLengthCM
        : FMath::Clamp(CapR * 3.2f + 45.f, 135.f, 280.f);
    const FCollisionShape SphereShape = FCollisionShape::MakeSphere(FMath::Max(16.f, CapR * 0.90f));
    const FVector Pos = Flyer->GetActorLocation();

    FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterFlyContextSteer), false, Flyer);
    if (IgnoreTarget) Query.AddIgnoredActor(IgnoreTarget);
    const FCollisionObjectQueryParams WorldObj = MakeWorldObstacleQuery();

    // Fast path: if straight 3D corridor is completely clear, fly direct with minimal overhead!
    FHitResult DirectHit;
    if (!World->SweepSingleByObjectType(DirectHit, Pos, Pos + BaseDir * ProbeLen, FQuat::Identity, WorldObj, SphereShape, Query))
    {
        if (Now >= Memory.CommitUntil) Memory.CommittedSide = 0.f;
        Memory.LastSteerDir = BaseDir;
        Memory.CachedSteerDir = BaseDir;
        Memory.CachedDesiredDir = BaseDir;
        Memory.NextSteerEvalAt = Now + 0.08;
        return BaseDir;
    }

    const FVector Fwd2D = BaseDir.GetSafeNormal2D(UE_SMALL_NUMBER, Flyer->GetActorForwardVector().GetSafeNormal2D());
    const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Fwd2D).GetSafeNormal2D();
    const bool bHasCommitted = (Now < Memory.CommitUntil) && (FMath::Abs(Memory.CommittedSide) > 0.5f);
    const float PrefSide = bHasCommitted ? Memory.CommittedSide : DeterministicSideSign(Flyer);

    struct FSlot3D { float YawDeg; float PitchDeg; };
    static const FSlot3D Slots[] = {
        {   0.f,   0.f },
        {  35.f,   0.f }, { -35.f,   0.f },
        {  70.f,   0.f }, { -70.f,   0.f },
        { 105.f,   0.f }, { -105.f,  0.f },
        {   0.f,  32.f }, {   0.f, -24.f },
        {  45.f,  28.f }, { -45.f,  28.f },
    };

    FVector BestDir = FVector::ZeroVector;
    float BestScore = -1.f;
    float ChosenSide = 0.f;

    for (const FSlot3D& S : Slots)
    {
        FVector Dir = Fwd2D.RotateAngleAxis(S.YawDeg, FVector::UpVector);
        if (FMath::Abs(S.PitchDeg) > 1.f)
        {
            const FVector LocalRight = FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal2D();
            Dir = Dir.RotateAngleAxis(-S.PitchDeg, LocalRight);
        }
        Dir = Dir.GetSafeNormal();

        FHitResult Hit;
        float Clearance = 1.f;
        if (World->SweepSingleByObjectType(Hit, Pos, Pos + Dir * ProbeLen, FQuat::Identity, WorldObj, SphereShape, Query))
        {
            Clearance = Hit.bStartPenetrating ? 0.f : Hit.Time;
        }
        if (Clearance < 0.25f) continue;

        float Score = FMath::Max(0.05f, (float(FVector::DotProduct(Dir, BaseDir)) + 0.35f) / 1.35f) * Clearance;
        const float SideProj = float(FVector::DotProduct(Dir, Right2D));
        if (FMath::Abs(SideProj) > 0.20f)
        {
            const float Match = (SideProj * PrefSide > 0.f) ? 1.f : -1.f;
            Score += (bHasCommitted ? 0.28f : 0.04f) * Match * FMath::Abs(SideProj);
        }
        if (!Memory.LastSteerDir.IsNearlyZero())
        {
            Score += 0.14f * FMath::Max(0.f, float(FVector::DotProduct(Dir, Memory.LastSteerDir)));
        }

        if (Score > BestScore)
        {
            BestScore = Score;
            BestDir = Dir;
            ChosenSide = SideProj;
        }
    }

    if (BestDir.IsNearlyZero())
    {
        // Wall tangent slide fallback when completely boxed in close quarters.
        BestDir = FVector::VectorPlaneProject(BaseDir, DirectHit.ImpactNormal).GetSafeNormal();
        if (BestDir.IsNearlyZero()) BestDir = FVector::UpVector;
    }
    else if (FMath::Abs(ChosenSide) > 0.32f)
    {
        Memory.CommittedSide = (ChosenSide > 0.f) ? 1.f : -1.f;
        Memory.CommitUntil = Now + 1.35;
    }

    Memory.LastSteerDir = BestDir;
    Memory.CachedSteerDir = BestDir;
    Memory.CachedDesiredDir = BaseDir;
    const float FlyStagger = 0.03f * (float(GetTypeHash(Flyer) & 255) / 255.f);
    Memory.NextSteerEvalAt = Now + 0.10 + FlyStagger;
    return BestDir;
}
}
