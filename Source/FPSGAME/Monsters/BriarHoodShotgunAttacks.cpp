#include "BriarHoodShotgunMonster.h"
#include "BriarHoodShotgunTiming.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterPursuitLimits.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "FPSCombatHealthComponent.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Movement/EntityBodyContact.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Weapons/OverUnder725Assets.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationData.h"
#include "NavigationSystem.h"

namespace
{
    bool CanSearchBriarCoverThisFrame()
    {
        static uint64 LastFrame = MAX_uint64;
        if (LastFrame == GFrameCounter) return false;
        LastFrame = GFrameCounter;
        return true;
    }

    bool AtFeetPoint(const FVector& Feet, const FVector& Goal, float Radius)
    {
        return FMath::Abs(Feet.Z - Goal.Z) <= 55.f && FVector::DistSquared2D(Feet, Goal) <= FMath::Square(Radius);
    }

    bool FitsCapsuleAt(const ACharacter& Pawn, const FVector& Feet)
    {
        const auto* Cap = Pawn.GetCapsuleComponent();
        if (!Cap || !Pawn.GetWorld()) return false;
        const auto Shape = FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(), Cap->GetScaledCapsuleHalfHeight());
        return !Pawn.GetWorld()->OverlapBlockingTestByChannel(
            Feet + FVector(0.f, 0.f, Shape.GetCapsuleHalfHeight() + 4.f),
            FQuat::Identity,
            Cap->GetCollisionObjectType(),
            Shape,
            FCollisionQueryParams(SCENE_QUERY_STAT(BriarShotgunFit), false, &Pawn),
            FCollisionResponseParams(Cap->GetCollisionResponseToChannels()));
    }

    /** Exact analytical ballistic + ground-friction/braking velocity solver (AshenHornbearerLord parity).
     *  Solves Vh * AirTime + Vh/F - (B/F^2)*ln(1 + F*Vh/B) = TargetDistCm so grounded players
     *  genuinely travel the requested knockback distance (e.g. 600 cm = 6.0 m) while still being
     *  stopped naturally by walls via native CharacterMovement swept collision. */
    void ApplyExactDistanceKnockback(APawn* Attacker, AActor* Victim, const FVector& PushDir2D, float TargetDistCm, float LiftSpeed)
    {
        if (!IsValid(Victim) || PushDir2D.IsNearlyZero() || TargetDistCm <= 1.f) return;
        const FVector Dir = PushDir2D.GetSafeNormal2D();
        if (Dir.IsNearlyZero()) return;

        if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
        {
            const float LaunchZ = FMath::Clamp(LiftSpeed, 220.f, 440.f);
            float EffGravity = 1999.2f; // AFPSGAMECharacter default: 980 * 2.04
            float Friction = 6.0f;
            float Braking = 5400.f;
            if (const UCharacterMovementComponent* VMove = VictimChar->GetCharacterMovement())
            {
                EffGravity = FMath::Max(400.f, FMath::Abs(VMove->GetGravityZ()));
                Friction = FMath::Max(0.5f, VMove->GroundFriction);
                Braking = FMath::Max(100.f, VMove->BrakingDecelerationWalking);
            }
            const float AirTime = (2.f * LaunchZ) / EffGravity;
            float Lo = 250.f;
            float Hi = 2400.f;
            const float BOverF2 = Braking / (Friction * Friction);
            for (int32 Iter = 0; Iter < 14; ++Iter)
            {
                const float Mid = 0.5f * (Lo + Hi);
                const float AirD = Mid * AirTime;
                const float SlideD = (Mid / Friction) - BOverF2 * FMath::Loge(1.f + (Friction * Mid) / Braking);
                if (AirD + SlideD < TargetDistCm) Lo = Mid;
                else Hi = Mid;
            }
            const float LaunchH = FMath::Clamp(0.5f * (Lo + Hi), 550.f, 2000.f);
            VictimChar->LaunchCharacter(Dir * LaunchH + FVector(0.f, 0.f, LaunchZ), true, true);

            if (UFPSPlayerBodyComponent* BodyComp = VictimChar->FindComponentByClass<UFPSPlayerBodyComponent>())
            {
                BodyComp->RecordKnockback(Dir, TargetDistCm, AirTime);
            }
            else if (UMonsterCombatComponent* VictimCombat = VictimChar->FindComponentByClass<UMonsterCombatComponent>())
            {
                VictimCombat->ReceiveDirectedKnockback(Attacker, Dir, TargetDistCm);
            }
        }
        else if (UMonsterCombatComponent* VictimCombat = Victim->FindComponentByClass<UMonsterCombatComponent>())
        {
            VictimCombat->ReceiveDirectedKnockback(Attacker, Dir, TargetDistCm);
        }
    }
}

bool ABriarHoodShotgunMonster::ClearSightFrom(const FVector& FeetOrigin, const AActor* Victim) const
{
    if (!IsValid(Victim) || !GetWorld()) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BriarShotgunSight), false, this);
    Query.AddIgnoredActor(Victim);
    if (const auto* Body = MonsterTargeting::ContactBody(Cast<APawn>(Victim)))
    {
        Query.AddIgnoredActor(Body);
    }
    Victim->ForEachAttachedActors([&Query](AActor* A) { if (A) Query.AddIgnoredActor(A); return true; });
    const FVector Aim = VillageDefenseCombat::Aim(Victim, FeetOrigin + FVector(0.f, 0.f, 96.f));
    for (float Height : {126.f, 152.f})
    {
        if (!RangedAttackQuery::LineTraceTest(GetWorld(), this, FeetOrigin + FVector(0.f, 0.f, Height), Aim, ECC_Visibility, Query))
        {
            return true;
        }
    }
    return false;
}

bool ABriarHoodShotgunMonster::ClearSight(const AActor* Victim) const
{
    return ClearSightFrom(GetNavAgentLocation(), Victim);
}

float ABriarHoodShotgunMonster::GetMonsterStopRange() const
{
    if (Target.IsValid() && !ClearSight(Target.Get()))
    {
        return 115.f;
    }
    if (AmmoInTube == 0)
    {
        return BriarShotgunTiming::ReloadStopRange;
    }
    return BriarShotgunTiming::PreferredStopRange;
}

void ABriarHoodShotgunMonster::ResetTactics(bool bMarkFailedCover)
{
    if (bMarkFailedCover && bHasCoverPair)
    {
        FailedCoverPoint = CoverPoint;
        AvoidCoverUntil = Clock() + 4.0;
    }
    TacticMode = EBriarShotgunTactic::Open;
    bHasCoverPair = false;
    bTargetFleeing = false;
    bWantsPostShotFlank = false;
    CoverPoint = FVector::ZeroVector;
    PeekPoint = FVector::ZeroVector;
    FlankPoint = FVector::ZeroVector;
    FlankStartedAt = 0.;
    FlankCommitUntil = 0.;
    NextFlankSearchAt = 0.;
    SmoothedDistGrowth = 0.f;
    ClosingStallTime = 0.f;
    BestChaseDist2D = 99999.f;
    LastMotionSampleAt = -100.;
    NextCoverSearchAt = Clock() + (bMarkFailedCover ? 0.55 : 0.35);
}

void ABriarHoodShotgunMonster::UpdateTargetMotionMetrics(APawn* Victim, float Dist2D, float Dt)
{
    if (!IsValid(Victim))
    {
        bTargetFleeing = false;
        SmoothedDistGrowth = 0.f;
        ClosingStallTime = 0.f;
        BestChaseDist2D = 99999.f;
        LastMotionSampleAt = -100.;
        return;
    }

    const double Now = Clock();
    const float SampleDt = (LastMotionSampleAt > 0.)
        ? FMath::Clamp(float(Now - LastMotionSampleAt), 0.01f, 0.5f)
        : FMath::Clamp(Dt, 0.01f, 0.2f);

    const FVector Feet = GetNavAgentLocation();
    const FVector TargetFeet = Victim->GetNavAgentLocation();
    const FVector AwayFromSelf = (TargetFeet - Feet).GetSafeNormal2D();
    const FVector TargetVel2D(Victim->GetVelocity().X, Victim->GetVelocity().Y, 0.f);
    const float TargetAwaySpeed = FVector::DotProduct(TargetVel2D, AwayFromSelf);

    if (LastMotionSampleAt > 0. && (Now - LastMotionSampleAt) <= 0.65)
    {
        const float InstantGrowth = (Dist2D - LastTargetDist2D) / SampleDt;
        const float Alpha = FMath::Clamp(SampleDt * 5.5f, 0.15f, 0.65f);
        SmoothedDistGrowth = FMath::Lerp(SmoothedDistGrowth, InstantGrowth, Alpha);
    }
    else
    {
        SmoothedDistGrowth = TargetAwaySpeed;
        BestChaseDist2D = Dist2D;
    }

    LastTargetDist2D = Dist2D;
    LastMotionSampleAt = Now;

    bTargetFleeing = (Dist2D > 400.f)
        && (TargetAwaySpeed > BriarShotgunTiming::TargetFleeSpeedThreshold
            || SmoothedDistGrowth > BriarShotgunTiming::TargetDistGrowthThreshold);

    // Track whether the hunter is genuinely closing distance when outside optimal 725 lethal range.
    if (Dist2D <= BriarShotgunTiming::IdealMaxRange)
    {
        BestChaseDist2D = Dist2D;
        ClosingStallTime = 0.f;
    }
    else if (Dist2D < BestChaseDist2D - 75.f)
    {
        BestChaseDist2D = Dist2D;
        ClosingStallTime = 0.f;
    }
    else
    {
        ClosingStallTime = FMath::Min(ClosingStallTime + SampleDt, 6.f);
    }
}

bool ABriarHoodShotgunMonster::FindTacticalCover(AMonsterAIController& AI, APawn* Victim, bool bUrgentCover)
{
    if (!IsValid(Victim) || !GetWorld()) return false;
    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    if (!Nav) return false;
    const FVector Feet = GetNavAgentLocation();
    const auto& AgentProps = AI.GetNavAgentPropertiesRef();
    const ANavigationData* NavData = Nav->GetNavDataForProps(AgentProps, Feet);
    if (!NavData) NavData = Nav->GetDefaultNavDataInstance();
    if (!NavData) return false;

    const FVector TargetFeet = Victim->GetNavAgentLocation();
    const FVector TargetEye = Victim->GetPawnViewLocation();
    const FVector Away = (Feet - TargetFeet).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
    const float HomeLimit = FMonsterPursuitLimits::CombatRadius(GetMonsterLeashRange()) - 80.f;
    const double Now = Clock();

    FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(BriarShotgunCoverWall), false, this);
    WallQuery.AddIgnoredActor(Victim);
    if (const auto* Body = MonsterTargeting::ContactBody(Victim)) WallQuery.AddIgnoredActor(Body);

    auto ProjectNav = [&](const FVector& Seed, FVector& OutPt) -> bool
    {
        FNavLocation Loc;
        if (!Nav->ProjectPointToNavigation(Seed, Loc, FVector(70.f, 70.f, 95.f), NavData)) return false;
        if (FMath::Abs(Loc.Location.Z - Feet.Z) > 130.f) return false;
        if (FVector::Dist2D(Loc.Location, Home) > HomeLimit) return false;
        OutPt = Loc.Location;
        return true;
    };

    auto HasSolidCoverAt = [&](const FVector& Site) -> bool
    {
        for (float H : {86.f, 142.f})
        {
            FHitResult Hit;
            const FVector From = Site + FVector(0.f, 0.f, H);
            if (!GetWorld()->LineTraceSingleByChannel(Hit, From, TargetEye, ECC_Visibility, WallQuery))
            {
                return false;
            }
            if (Cast<APawn>(Hit.GetActor()) != nullptr) return false;
            if (FVector::DistSquared(From, Hit.ImpactPoint) > FMath::Square(320.f)) return false;
        }
        return true;
    };

    auto PathLength = [&](const FVector& From, const FVector& To, float& OutLen) -> bool
    {
        OutLen = FVector::Distance(From, To);
        if (OutLen < 18.f) return true;
        FPathFindingQuery PathQ(&AI, *NavData, From, To, NavData->GetDefaultQueryFilter());
        PathQ.SetAllowPartialPaths(false);
        const FPathFindingResult Res = Nav->FindPathSync(AgentProps, PathQ);
        if (!Res.IsSuccessful() || !Res.Path.IsValid() || Res.Path->IsPartial()
            || Res.Path->GetPathPoints().IsEmpty()
            || !AtFeetPoint(Res.Path->GetEndLocation(), To, 48.f))
        {
            return false;
        }
        OutLen = FMath::Max(OutLen, float(Res.Path->GetLength()));
        return true;
    };

    struct FCoverPair
    {
        FVector Hide;
        FVector Peek;
        float Score;
    };
    TArray<FCoverPair, TInlineAllocator<24>> Candidates;

    auto EvalCoverSeed = [&](const FVector& Seed)
    {
        FVector Hide;
        if (!ProjectNav(Seed, Hide)) return;
        // Close-quarters shotgunner ONLY uses nearby cover that keeps pressure inside shotgun range!
        const float DistToTarget = FVector::Dist2D(Hide, TargetFeet);
        if (DistToTarget < 340.f || DistToTarget > 1080.f) return;
        if (FVector::Dist2D(Feet, Hide) > 580.f) return;
        if (Now < AvoidCoverUntil && AtFeetPoint(Hide, FailedCoverPoint, 170.f)) return;
        if (!HasSolidCoverAt(Hide)) return;

        const FVector ToEye = (TargetEye - Hide).GetSafeNormal2D();
        const FVector Side = FVector::CrossProduct(ToEye, FVector::UpVector).GetSafeNormal2D();
        for (float Offset : {-135.f, 135.f, -235.f, 235.f})
        {
            FVector Peek;
            if (!ProjectNav(Hide + Side * Offset, Peek)) continue;
            const float PeekRange = FVector::Dist2D(Peek, TargetFeet);
            if (PeekRange < 320.f || PeekRange > BriarShotgunTiming::SingleMaxRange) continue;
            if (!ClearSightFrom(Peek, Victim)) continue;
            if (Candidates.ContainsByPredicate([&](const FCoverPair& C) { return AtFeetPoint(C.Hide, Hide, 65.f); })) continue;

            const float TravelEst = FVector::Dist2D(Feet, Hide);
            const float IdealPenalty = FMath::Abs(PeekRange - BriarShotgunTiming::PreferredStopRange) * 0.70f;
            const float Score = IdealPenalty + TravelEst * 0.85f + FMath::Abs(Offset) * 0.25f;
            Candidates.Add({Hide, Peek, Score});
            break;
        }
    };

    const float Jitter = FMath::FRandRange(-15.f, 15.f);
    for (int32 Sector = 0; Sector < 8; ++Sector)
    {
        const FVector Ray = Away.RotateAngleAxis(Jitter + Sector * 45.f, FVector::UpVector);
        const FVector Start = Feet + FVector(0.f, 0.f, 118.f);
        FHitResult Wall;
        if (GetWorld()->LineTraceSingleByChannel(Wall, Start, Start + Ray * 520.f, ECC_Visibility, WallQuery)
            && Cast<APawn>(Wall.GetActor()) == nullptr
            && FMath::Abs(Wall.ImpactNormal.Z) < 0.65f)
        {
            const FVector WallFoot(Wall.ImpactPoint.X, Wall.ImpactPoint.Y, Feet.Z);
            EvalCoverSeed(WallFoot + Wall.ImpactNormal.GetSafeNormal2D() * 88.f);
        }
    }

    for (float Ring : {240.f, 440.f})
    {
        for (int32 Sector = 0; Sector < 8; ++Sector)
        {
            const FVector Dir = Away.RotateAngleAxis(Jitter + Sector * 45.f, FVector::UpVector);
            EvalCoverSeed(Feet + Dir * Ring);
        }
    }

    if (Candidates.IsEmpty()) return false;
    Candidates.Sort([](const FCoverPair& A, const FCoverPair& B) { return A.Score < B.Score; });

    int32 Checked = 0;
    for (const FCoverPair& C : Candidates)
    {
        if (Checked >= 4) break;
        ++Checked;
        if (!FitsCapsuleAt(*this, C.Hide) || !FitsCapsuleAt(*this, C.Peek)) continue;
        float ApproachLen = 0.f, PeekLen = 0.f;
        if (!PathLength(Feet, C.Hide, ApproachLen)) continue;
        if (ApproachLen > (bUrgentCover ? 680.f : 560.f)) continue;
        if (!PathLength(C.Hide, C.Peek, PeekLen) || PeekLen > FVector::Dist2D(C.Hide, C.Peek) * 1.65f + 60.f) continue;

        bHasCoverPair = true;
        CoverPoint = C.Hide;
        PeekPoint = C.Peek;
        PlannedTargetLoc = TargetFeet;
        TacticMode = EBriarShotgunTactic::SeekCover;
        CoverTransitStartedAt = Now;
        return true;
    }
    return false;
}

bool ABriarHoodShotgunMonster::FindAggressiveFlankPoint(AMonsterAIController& AI, APawn* Victim, bool bTooClose)
{
    if (!IsValid(Victim) || !GetWorld()) return false;
    auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    if (!Nav) return false;

    const FVector Feet = GetNavAgentLocation();
    const auto& AgentProps = AI.GetNavAgentPropertiesRef();
    const ANavigationData* NavData = Nav->GetNavDataForProps(AgentProps, Feet);
    if (!NavData) NavData = Nav->GetDefaultNavDataInstance();
    if (!NavData) return false;

    const FVector TargetFeet = Victim->GetNavAgentLocation();
    const FVector ToTarget = (TargetFeet - Feet).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
    const FVector Side = FVector::CrossProduct(FVector::UpVector, ToTarget).GetSafeNormal2D();
    const float Dist2D = FVector::Dist2D(Feet, TargetFeet);
    const float HomeLimit = FMonsterPursuitLimits::CombatRadius(GetMonsterLeashRange()) - 80.f;
    const double Now = Clock();

    struct FFlankCand
    {
        FVector Pt;
        float Score;
    };
    TArray<FFlankCand, TInlineAllocator<12>> Candidates;

    // UnknownHumanoid-inspired lateral left/right strafing while staying continuously aimed at the target:
    // predominantly perpendicular tangent steps (±2.4m–4.4m) with subtle radial range tuning toward 5.2m sweet spot!
    const float Sign = StrafeSign >= 0.f ? 1.f : -1.f;
    const float IdealDist = 520.f;
    const float BaseRadial = bTooClose
        ? -170.f
        : FMath::Clamp((Dist2D - IdealDist) * 0.45f, -95.f, 125.f);

    struct FStrafeSample { float Lat; float Rad; float Bias; };
    const FStrafeSample Samples[8] = {
        { Sign * 320.f, BaseRadial,          0.f  },
        { Sign * 420.f, BaseRadial * 0.7f,  15.f  },
        { Sign * 240.f, BaseRadial * 1.1f,  25.f  },
        { Sign * 340.f, BaseRadial + 75.f,  35.f  },
        {-Sign * 320.f, BaseRadial,         55.f  },
        {-Sign * 420.f, BaseRadial * 0.7f,  70.f  },
        {-Sign * 240.f, BaseRadial * 1.1f,  80.f  },
        { Sign * 300.f, BaseRadial - 90.f,  90.f  },
    };

    for (int32 I = 0; I < 8; ++I)
    {
        const FVector RawSeed = Feet + Side * Samples[I].Lat + ToTarget * Samples[I].Rad;
        FNavLocation NavLoc;
        if (!Nav->ProjectPointToNavigation(RawSeed, NavLoc, FVector(75.f, 75.f, 100.f), NavData)) continue;
        const FVector Pt = NavLoc.Location;
        if (FMath::Abs(Pt.Z - Feet.Z) > 130.f) continue;
        if (FVector::Dist2D(Pt, Home) > HomeLimit) continue;

        const float Travel = FVector::Dist2D(Feet, Pt);
        if (Travel < 190.f || Travel > 540.f) continue;
        const float NewRange = FVector::Dist2D(Pt, TargetFeet);
        if (NewRange < 320.f || NewRange > 740.f) continue;
        if (AI.ShouldAvoidNavigationGoal(Pt)) continue;
        if (!ClearSightFrom(Pt, Victim)) continue;

        // Reward pure lateral translation perpendicular to ToTarget!
        const FVector StepDir = (Pt - Feet).GetSafeNormal2D();
        const float LateralRatio = FMath::Abs(FVector::DotProduct(StepDir, Side));
        const float RangeErr = FMath::Abs(NewRange - IdealDist) * 0.65f;
        const float LateralPenalty = (1.f - LateralRatio) * 180.f;
        Candidates.Add({Pt, RangeErr + LateralPenalty + Samples[I].Bias});
    }

    if (Candidates.IsEmpty()) return false;
    Candidates.Sort([](const FFlankCand& A, const FFlankCand& B) { return A.Score < B.Score; });

    int32 Checked = 0;
    for (const FFlankCand& C : Candidates)
    {
        if (Checked >= 4) break;
        ++Checked;
        if (!FitsCapsuleAt(*this, C.Pt)) continue;

        FPathFindingQuery PathQ(&AI, *NavData, Feet, C.Pt, NavData->GetDefaultQueryFilter());
        PathQ.SetAllowPartialPaths(false);
        const FPathFindingResult Res = Nav->FindPathSync(AgentProps, PathQ);
        if (!Res.IsSuccessful() || !Res.Path.IsValid() || Res.Path->IsPartial()
            || Res.Path->GetPathPoints().IsEmpty()
            || !AtFeetPoint(Res.Path->GetEndLocation(), C.Pt, 48.f)
            || Res.Path->GetLength() > 640.f)
        {
            continue;
        }

        TacticMode = EBriarShotgunTactic::FlankMove;
        FlankPoint = C.Pt;
        FlankStartedAt = Now;
        FlankCommitUntil = Now + FMath::FRandRange(0.55f, 0.88f);
        bWantsPostShotFlank = false;
        return true;
    }
    return false;
}

FVector ABriarHoodShotgunMonster::ComputeInterceptDestination(
    AMonsterAIController& AI, APawn* Victim, const FVector& Feet, const FVector& TargetFeet, float Dist2D) const
{
    if (!IsValid(Victim) || !GetWorld()) return TargetFeet;

    const FVector TargetVel2D(Victim->GetVelocity().X, Victim->GetVelocity().Y, 0.f);
    FVector DesiredGoal = TargetFeet;

    if (bTargetFleeing && TargetVel2D.SizeSquared2D() > FMath::Square(90.f))
    {
        // Cut off a retreating target's escape path instead of trailing lazily behind!
        const float LeadSec = FMath::Clamp(Dist2D / 950.f, 0.16f, 0.50f);
        DesiredGoal = TargetFeet + TargetVel2D * LeadSec;
    }
    else if (Dist2D > 620.f && Dist2D < 1550.f)
    {
        // Subtle oblique angle when rushing in so he cuts corners dynamically instead of charging in a rigid line.
        const FVector ToTarget = (TargetFeet - Feet).GetSafeNormal2D();
        const FVector Side = FVector::CrossProduct(FVector::UpVector, ToTarget).GetSafeNormal2D();
        const float Offset = FMath::Clamp((Dist2D - 520.f) * 0.24f, 60.f, 180.f) * (StrafeSign >= 0.f ? 1.f : -1.f);
        DesiredGoal = TargetFeet + Side * Offset;
    }
    else
    {
        return TargetFeet;
    }

    const float HomeLimit = FMonsterPursuitLimits::CombatRadius(GetMonsterLeashRange()) - 60.f;
    if (FVector::Dist2D(DesiredGoal, Home) > HomeLimit)
    {
        return TargetFeet;
    }

    if (auto* Nav = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
    {
        const ANavigationData* NavData = Nav->GetNavDataForProps(AI.GetNavAgentPropertiesRef(), TargetFeet);
        if (!NavData) NavData = Nav->GetDefaultNavDataInstance();
        FNavLocation NavLoc;
        if (NavData && Nav->ProjectPointToNavigation(DesiredGoal, NavLoc, FVector(90.f, 90.f, 110.f), NavData)
            && FMath::Abs(NavLoc.Location.Z - TargetFeet.Z) <= 120.f)
        {
            return NavLoc.Location;
        }
    }
    return TargetFeet;
}

void ABriarHoodShotgunMonster::NavigateCombat(AMonsterAIController& AI, APawn* VisibleTarget, const FVector& LastKnown, float Dt)
{
    if (!HasAuthority() || IsMonsterBusy()) return;

    const double Now = Clock();
    const FVector Feet = GetNavAgentLocation();
    const bool bHasTarget = IsValid(VisibleTarget);
    const bool bReloadingNow = Cue.bReloading || (AmmoInTube == 0);
    const float ActiveChaseSpeed = bReloadingNow ? BriarShotgunTiming::ReloadRunSpeed : BriarShotgunTiming::RunSpeed;
    const float ActiveStrafeSpeed = bReloadingNow ? BriarShotgunTiming::ReloadStrafeSpeed : BriarShotgunTiming::LateralStrafeSpeed;

    // Kick off upper-body moving reload immediately whenever chambers are empty and grounded!
    if (AmmoInTube == 0 && !Cue.bReloading && GetCharacterMovement()->IsMovingOnGround())
    {
        StartReloadOverlay();
    }

    // 0. Target not currently visible: pursue LastKnown (orient to movement around blind maze walls until LOS returns).
    if (!bHasTarget)
    {
        const bool bRecentlySaw = (Now - LastTargetSeenAt) <= 2.5;
        SetCombatFacingState(bRecentlySaw);
        if (TacticMode != EBriarShotgunTactic::SeekCover || !bReloadingNow)
        {
            ResetTactics(false);
            GetCharacterMovement()->bOrientRotationToMovement = true;
            GetCharacterMovement()->MaxWalkSpeed = ActiveChaseSpeed;
            const bool bMoved = AI.NavigateTo(LastKnown, 55.f, 0.20f, Dt, nullptr);
            SetMonsterLocomotion(bMoved, false);
            return;
        }
    }

    const FVector TargetFeet = bHasTarget ? VisibleTarget->GetNavAgentLocation() : LastKnown;
    const float Dist2D = FVector::Dist2D(Feet, TargetFeet);
    const float VertDelta = FMath::Abs(TargetFeet.Z - Feet.Z);
    const bool bSight = bHasTarget && ClearSight(VisibleTarget);
    const bool VertOK = VertDelta <= GetMonsterVerticalTolerance();
    const bool bUnderPressure = (Now - LastIncomingHitAt) < 2.0 || (Health < MaxHealth * 0.40f);

    if (bHasTarget)
    {
        if (bSight) LastTargetSeenAt = Now;
        UpdateTargetMotionMetrics(VisibleTarget, Dist2D, Dt);
    }

    // Mirror UnknownHumanoid::UpdateCombatFocus: whenever target is visible (or just seen),
    // navigation owns translation while CombatFacing continuously keeps actor & 725 aimed straight at the target!
    const bool bLockFacing = bHasTarget && (bSight || (Now - LastTargetSeenAt) <= 1.2);
    SetCombatFacingState(bLockFacing);
    auto ApplyMoveFacing = [&]()
    {
        if (bLockFacing && bHasTarget)
        {
            GetCharacterMovement()->bOrientRotationToMovement = false;
            FaceMonsterCombatTarget(VisibleTarget, Dt);
        }
        else
        {
            GetCharacterMovement()->bOrientRotationToMovement = true;
        }
    };

    // 1. Emergency close-quarters 6m stock shove ALWAYS interrupts movement when player rushes into melee reach!
    if (bHasTarget && bSight && Dist2D <= BriarShotgunTiming::BashStart && VertDelta <= 145.f && Now >= NextBashAt)
    {
        AI.StopMovement();
        if (TryStartMonsterAttack(VisibleTarget)) return;
    }

    // 2. Drop stale or passive cover immediately if target fled, relocated, or moved outside close shotgun threat range!
    if (bHasCoverPair && bHasTarget)
    {
        const float TargetShift = FVector::Dist2D(PlannedTargetLoc, TargetFeet);
        const float CoverDist = FVector::Dist2D(CoverPoint, TargetFeet);
        const bool bAbandonToChase = bTargetFleeing || Dist2D > 960.f;
        if (bAbandonToChase || TargetShift > 360.f || CoverDist < 300.f || CoverDist > 1140.f)
        {
            ResetTactics(false);
        }
    }

    // 3. Opportunistic close-quarters cover weave ONLY when under heavy burst fire while holding close (never roots him in place!).
    if (!bHasCoverPair && bHasTarget && !bTargetFleeing
        && bUnderPressure && Dist2D <= 920.f && Now >= NextCoverSearchAt)
    {
        if (CanSearchBriarCoverThisFrame())
        {
            NextCoverSearchAt = Now + 2.6f;
            FindTacticalCover(AI, VisibleTarget, bReloadingNow);
        }
    }

    // 4. Close-Quarters Cover Weave / Quick Peek Cycle (100% natural Run locomotion — keeps moving even while reloading!).
    if (bHasCoverPair)
    {
        if (TacticMode == EBriarShotgunTactic::SeekCover)
        {
            if (AtFeetPoint(Feet, CoverPoint, 50.f))
            {
                AI.StopMovement();
                if (bHasTarget && ClearSight(VisibleTarget))
                {
                    ResetTactics(true);
                }
                else
                {
                    // Brief micro-pause behind cover (0.20–0.38s) to break incoming line of fire, then burst straight out!
                    TacticMode = EBriarShotgunTactic::Sheltered;
                    TacticHoldUntil = Now + FMath::FRandRange(0.20f, 0.38f);
                    if (Cue.Action != EBriarShotgunAction::Idle) Enter(EBriarShotgunAction::Idle);
                    return;
                }
            }
            else if (Now - CoverTransitStartedAt > 2.6 || AI.ShouldAvoidNavigationGoal(CoverPoint))
            {
                AI.StopMovement();
                ResetTactics(true);
            }
            else
            {
                ApplyMoveFacing();
                GetCharacterMovement()->MaxWalkSpeed = ActiveChaseSpeed;
                const bool bMoved = AI.NavigateTo(CoverPoint, 32.f, 0.18f, Dt, nullptr);
                if (!bMoved)
                {
                    ResetTactics(true);
                }
                else if (Cue.Action != EBriarShotgunAction::Run)
                {
                    Enter(EBriarShotgunAction::Run);
                }
                return;
            }
        }
        else if (TacticMode == EBriarShotgunTactic::Sheltered)
        {
            AI.StopMovement();
            if (bHasTarget) FaceMonsterCombatTarget(VisibleTarget, Dt);
            if (bHasTarget && ClearSight(VisibleTarget))
            {
                ResetTactics(true);
            }
            else if (Now >= TacticHoldUntil)
            {
                TacticMode = EBriarShotgunTactic::MoveToPeek;
                CoverTransitStartedAt = Now;
            }
            else
            {
                if (Cue.Action != EBriarShotgunAction::Idle) Enter(EBriarShotgunAction::Idle);
                return;
            }
        }
        else if (TacticMode == EBriarShotgunTactic::MoveToPeek)
        {
            if (AtFeetPoint(Feet, PeekPoint, 50.f) || (bHasTarget && bSight && FVector::Dist2D(Feet, PeekPoint) < 120.f))
            {
                AI.StopMovement();
                if (bReloadingNow)
                {
                    // Still reloading -> don't camp at peek edge, launch directly into open flanking!
                    ResetTactics(false);
                }
                else
                {
                    TacticMode = EBriarShotgunTactic::Peeking;
                    TacticHoldUntil = Now + FMath::FRandRange(0.45f, 0.75f);
                    if (bHasTarget && TryStartMonsterAttack(VisibleTarget)) return;
                }
            }
            else if (Now - CoverTransitStartedAt > 2.2 || AI.ShouldAvoidNavigationGoal(PeekPoint))
            {
                AI.StopMovement();
                ResetTactics(true);
            }
            else
            {
                // Step smoothly out around cover edge while staying aimed straight at the target!
                ApplyMoveFacing();
                GetCharacterMovement()->MaxWalkSpeed = ActiveStrafeSpeed;
                const bool bMoved = AI.NavigateTo(PeekPoint, 32.f, 0.18f, Dt, nullptr);
                if (!bMoved) ResetTactics(true);
                else if (Cue.Action != EBriarShotgunAction::Run) Enter(EBriarShotgunAction::Run);
                return;
            }
        }
        else if (TacticMode == EBriarShotgunTactic::Peeking)
        {
            if (bReloadingNow)
            {
                // Reloading happens on the move -> drop peek camp and flank dynamically!
                ResetTactics(false);
            }
            else if (bHasTarget && bSight && TryStartMonsterAttack(VisibleTarget))
            {
                AI.StopMovement();
                return;
            }
            else if (!bSight || Now >= TacticHoldUntil)
            {
                ResetTactics(false);
            }
            else if (bHasTarget)
            {
                AI.StopMovement();
                FaceMonsterCombatTarget(VisibleTarget, Dt);
                if (Cue.Action != EBriarShotgunAction::Idle) Enter(EBriarShotgunAction::Idle);
                return;
            }
        }
    }

    // 5. RELENTLESS PURSUIT & CLOSE-IN RUSH (works seamlessly BOTH loaded and while moving-reloading!):
    //    Whenever target is retreating/fleeing, beyond 7.4 m optimal range, or out of sight, keep advancing
    //    using natural Run on an angle-cutting intercept vector so he closes into lethal 725 range even while reloading!
    const bool bNeedCloseIn = !bSight || !VertOK || (Dist2D > BriarShotgunTiming::IdealMaxRange) || bTargetFleeing;
    if (bNeedCloseIn)
    {
        if (!bReloadingNow && bHasTarget && bSight && VertOK && Now >= NextActionAt && !bWantsPostShotFlank)
        {
            if (CanMonsterAttack(VisibleTarget))
            {
                AI.StopMovement();
                if (TryStartMonsterAttack(VisibleTarget)) return;
            }
        }

        TacticMode = EBriarShotgunTactic::PressChase;
        bWantsPostShotFlank = false;
        ApplyMoveFacing();
        GetCharacterMovement()->MaxWalkSpeed = ActiveChaseSpeed;

        const FVector ChaseGoal = (bHasTarget && bSight)
            ? ComputeInterceptDestination(AI, VisibleTarget, Feet, TargetFeet, Dist2D)
            : TargetFeet;
        const float ChaseStop = !bSight ? 45.f
            : (bReloadingNow ? 520.f
                : (bTargetFleeing ? 380.f : (AmmoInTube >= 2 ? 460.f : BriarShotgunTiming::PreferredStopRange)));
        const bool bMoved = AI.NavigateTo(ChaseGoal, ChaseStop, 0.16f, Dt, (bSight && !bTargetFleeing) ? VisibleTarget : nullptr);
        if (bMoved)
        {
            if (Cue.Action != EBriarShotgunAction::Run) Enter(EBriarShotgunAction::Run);
        }
        else if (bHasTarget)
        {
            ClosingStallTime = FMath::Min(ClosingStallTime + Dt * 2.5f, 6.f);
            if (!bReloadingNow && bSight && VertOK && Now >= NextActionAt && TryStartMonsterAttack(VisibleTarget)) return;
            FaceMonsterCombatTarget(VisibleTarget, Dt);
            if (Cue.Action != EBriarShotgunAction::Idle) Enter(EBriarShotgunAction::Idle);
        }
        return;
    }

    // 6. PRIMARY COMBAT MOVEMENT — CONTINUOUS LEFT/RIGHT LATERAL STRAFING FACING TARGET (UnknownHumanoid pattern):
    //    Actor yaw stays continuously locked onto target (ApplyMoveFacing), lower body orientation-warps original
    //    garden-shears Walk/Run legs cleanly along the lateral strafe vector, upper body stays aimed / reloading!
    const bool bTooClose = (Dist2D < BriarShotgunTiming::IdealMinRange);
    const bool bCanFireNow = !bReloadingNow && bHasTarget && Now >= NextActionAt && !bWantsPostShotFlank
        && (TacticMode != EBriarShotgunTactic::FlankMove || Now >= FlankCommitUntil);

    if (bCanFireNow && !bTooClose)
    {
        if (CanMonsterAttack(VisibleTarget))
        {
            AI.StopMovement();
            TacticMode = EBriarShotgunTactic::Open;
            if (TryStartMonsterAttack(VisibleTarget)) return;
        }
    }

    // Check if current lateral strafe leg finished, timed out, or got crowded too closely.
    if (TacticMode == EBriarShotgunTactic::FlankMove)
    {
        const bool bArrived = AtFeetPoint(Feet, FlankPoint, 56.f);
        const bool bTimedOut = (Now - FlankStartedAt) > 1.65;
        const bool bFlankTooClose = bTooClose && (FVector::Dist2D(FlankPoint, TargetFeet) < 340.f);
        if (bArrived || bTimedOut || bFlankTooClose || AI.ShouldAvoidNavigationGoal(FlankPoint))
        {
            TacticMode = EBriarShotgunTactic::Open;
            bWantsPostShotFlank = false;
            if (bArrived && !bReloadingNow && bHasTarget && Now >= NextActionAt && CanMonsterAttack(VisibleTarget))
            {
                AI.StopMovement();
                if (TryStartMonsterAttack(VisibleTarget)) return;
            }
        }
    }

    // Immediately plan the next left/right lateral strafe leg so movement stays fluid and continuous!
    if (TacticMode != EBriarShotgunTactic::FlankMove && bHasTarget && Now >= NextFlankSearchAt)
    {
        StrafeSign = -StrafeSign;
        if (!FindAggressiveFlankPoint(AI, VisibleTarget, bTooClose))
        {
            NextFlankSearchAt = Now + 0.45;
            bWantsPostShotFlank = false;
        }
    }

    if (TacticMode == EBriarShotgunTactic::FlankMove)
    {
        ApplyMoveFacing();
        GetCharacterMovement()->MaxWalkSpeed = ActiveStrafeSpeed;
        const bool bMoved = AI.NavigateTo(FlankPoint, 42.f, 0.16f, Dt, nullptr);
        if (bMoved)
        {
            if (Cue.Action != EBriarShotgunAction::Run) Enter(EBriarShotgunAction::Run);
            return;
        }
        TacticMode = EBriarShotgunTactic::Open;
        bWantsPostShotFlank = false;
    }

    // Boxed into a tight corner with zero flank path -> face target and fire as soon as ready!
    AI.StopMovement();
    if (bHasTarget)
    {
        if (!bReloadingNow && Now >= NextActionAt && TryStartMonsterAttack(VisibleTarget)) return;
        FaceMonsterCombatTarget(VisibleTarget, Dt);
    }
    if (Cue.Action != EBriarShotgunAction::Idle) Enter(EBriarShotgunAction::Idle);
}

bool ABriarHoodShotgunMonster::SelectAction(APawn* Victim, EBriarShotgunAction& OutAction) const
{
    if (!HasAuthority() || IsMonsterBusy() || !IsValid(Victim) || Clock() < NextActionAt
        || !GetCharacterMovement()->IsMovingOnGround())
    {
        return false;
    }

    const bool bStructure = VillageDefenseCombat::IsRaidTarget(this, Victim) || Victim->IsA<AVillageDefenseSection>();
    if (!bStructure && !MonsterTargeting::IsLivingOpponent(Victim))
    {
        return false;
    }

    const FVector Origin = GetActorLocation();
    const FVector Aim = VillageDefenseCombat::Aim(Victim, Origin);
    const FVector Delta = Aim - Origin;
    const float Range = Delta.Size2D();
    const double Now = Clock();

    // Blocking ice wall or village barricade: bash if right up against it (even interrupts reload!), else shoot if loaded.
    if (IceWallCombat::BlockingWall(this, Victim, BriarShotgunTiming::BashStart))
    {
        if (Now >= NextBashAt)
        {
            OutAction = EBriarShotgunAction::MeleeBash;
            return true;
        }
        if (AmmoInTube > 0 && !Cue.bReloading)
        {
            OutAction = EBriarShotgunAction::AimSingle;
            return true;
        }
        return false;
    }
    if (auto* Wall = VillageDefenseCombat::Blocking(this, Victim))
    {
        const FVector D = VillageDefenseCombat::Aim(Wall, Origin) - Origin;
        if (D.Size2D() <= BriarShotgunTiming::SuppressiveMaxRange && FMath::Abs(D.Z) <= GetMonsterVerticalTolerance() && ClearSight(Wall))
        {
            if (D.Size2D() <= BriarShotgunTiming::BashStart && Now >= NextBashAt)
            {
                OutAction = EBriarShotgunAction::MeleeBash;
                return true;
            }
            if (AmmoInTube > 0 && !Cue.bReloading)
            {
                OutAction = EBriarShotgunAction::AimSingle;
                return true;
            }
            return false;
        }
    }

    if (FMath::Abs(Delta.Z) > GetMonsterVerticalTolerance() || !ClearSight(Victim))
    {
        return false;
    }

    // Close-quarters 6m stock shove ALWAYS takes priority when player rushes into melee range (even interrupts moving reload!).
    if (Range <= BriarShotgunTiming::BashStart && FMath::Abs(Delta.Z) <= 145.f && Now >= NextBashAt)
    {
        OutAction = EBriarShotgunAction::MeleeBash;
        return true;
    }

    // Reloading runs in parallel on the upper-body overlay while legs keep moving — NEVER enter stationary ReloadEmpty!
    if (Cue.bReloading || AmmoInTube == 0)
    {
        return false;
    }

    // Never abort an active sprint to close cover mid-field!
    if (TacticMode == EBriarShotgunTactic::SeekCover && bHasCoverPair)
    {
        return false;
    }

    // Protect post-shot high-frequency flank momentum so BT selector doesn't immediately root him in place!
    if (!bStructure && (bWantsPostShotFlank || (TacticMode == EBriarShotgunTactic::FlankMove && Now < FlankCommitUntil)))
    {
        return false;
    }

    // When target is actively fleeing/kiting, do NOT freeze far away to waste weak scattered shots —
    // keep sprinting until inside 7.8 m lethal shotgun range (or 10.4 m if stalled matching speed)!
    const float EffectiveSingleMax = bStructure ? BriarShotgunTiming::SuppressiveMaxRange
        : (bTargetFleeing
            ? (ClosingStallTime >= 1.35f ? BriarShotgunTiming::ChaseStallShotRange : BriarShotgunTiming::ChaseSnapShotRange)
            : (ClosingStallTime >= 1.50f ? BriarShotgunTiming::SuppressiveMaxRange : BriarShotgunTiming::SingleMaxRange));

    // Close-range devastating 24-pellet double-barrel blast when both chambers are loaded.
    if (!bStructure && AmmoInTube >= 2 && Range >= BriarShotgunTiming::DoubleMinRange
        && Range <= BriarShotgunTiming::DoubleMaxRange && Now >= NextDoubleAt)
    {
        OutAction = EBriarShotgunAction::AimDouble;
        return true;
    }

    // Effective close-quarters 12G single-barrel shot.
    if (Range <= EffectiveSingleMax)
    {
        OutAction = EBriarShotgunAction::AimSingle;
        return true;
    }

    return false;
}

bool ABriarHoodShotgunMonster::CanMonsterAttack(APawn* Pawn) const
{
    EBriarShotgunAction Chosen;
    return SelectAction(Pawn, Chosen);
}

bool ABriarHoodShotgunMonster::TryStartMonsterAttack(APawn* Pawn)
{
    EBriarShotgunAction Chosen;
    if (!SelectAction(Pawn, Chosen)) return false;

    const double Now = Clock();
    GetCharacterMovement()->MaxWalkSpeed = BriarShotgunTiming::RunSpeed;

    if (Chosen == EBriarShotgunAction::AimDouble)
    {
        NextDoubleAt = Now + 5.6;
        NextActionAt = Now + 1.55;
    }
    else if (Chosen == EBriarShotgunAction::AimSingle)
    {
        // Tight cadence (1.15–1.55s including 0.64s recoil exit -> ~0.65–1.0s brisk Run flank/chase between shells!).
        NextActionAt = Now + (bTargetFleeing ? FMath::FRandRange(1.05f, 1.35f) : FMath::FRandRange(1.25f, 1.65f));
    }
    else if (Chosen == EBriarShotgunAction::MeleeBash)
    {
        NextBashAt = Now + 3.0;
        // Player just got blasted 6m straight into lethal shotgun sweet spot -> punish swiftly!
        NextActionAt = Now + 1.30;
    }
    else if (Chosen == EBriarShotgunAction::ReloadEmpty)
    {
        NextActionAt = Now + 3.75;
    }

    Target = Pawn;
    StrikeTarget = Pawn;
    Steering.Reset();
    Enter(Chosen);
    return true;
}

void ABriarHoodShotgunMonster::FaceMonsterCombatTarget(APawn* Pawn, float Dt)
{
    if (!HasAuthority() || IsMonsterControlled() || IsMonsterDead() || !IsValid(Pawn)) return;
    const FVector To = VillageDefenseCombat::Aim(Pawn, GetActorLocation()) - GetActorLocation();
    if (To.SizeSquared2D() < 4.f) return;
    // Crisp shoulder-square turn speed so snapping from natural Run flank into Aim feels responsive and never shoots sideways.
    const float Turn = (Cue.Action == EBriarShotgunAction::AimSingle || Cue.Action == EBriarShotgunAction::AimDouble)
        ? 560.f
        : (Attacking() ? 320.f : 540.f);
    SetActorRotation(FRotator(0, FMath::FixedTurn(GetActorRotation().Yaw, To.Rotation().Yaw, Turn * Dt), 0));
}

FVector ABriarHoodShotgunMonster::ComputeMuzzleLocation() const
{
    if (const USkeletalMeshComponent* SkMesh = GetMesh())
    {
        // Guard against Dedicated Server / offscreen empty bone cache returning feet-level mesh root!
        if (SkMesh->GetNumComponentSpaceTransforms() > 0 && SkMesh->DoesSocketExist(TEXT("WPN_SOCKET_Muzzle")))
        {
            const FVector SocketLoc = SkMesh->GetSocketLocation(TEXT("WPN_SOCKET_Muzzle"));
            if (!SocketLoc.ContainsNaN()
                && SocketLoc.Z > GetActorLocation().Z - 25.f
                && FVector::DistSquared(SocketLoc, GetActorLocation()) < FMath::Square(260.f))
            {
                return SocketLoc;
            }
        }
    }
    return GetActorLocation() + GetActorForwardVector() * 92.f + GetActorRightVector() * 14.f + FVector(0.f, 0.f, 44.f);
}

FVector ABriarHoodShotgunMonster::ComputeAimDirection(const AActor* Victim, const FVector& MuzzlePos, bool bUseLead) const
{
    const FVector Forward = GetActorForwardVector().GetSafeNormal();
    if (!IsValid(Victim)) return Forward;

    FVector TargetPoint = VillageDefenseCombat::Aim(Victim, MuzzlePos);
    if (bUseLead)
    {
        if (const APawn* TargetPawn = Cast<APawn>(Victim))
        {
            const FVector FullPred = MonsterSpellAim::PredictTargetPosition(this, TargetPawn, 0.14f, 220.f, 0.65f);
            const FVector FullAim(FullPred.X, FullPred.Y, TargetPoint.Z);
            if (MonsterSpellAim::ClearSegment(this, TargetPawn, MuzzlePos, FullAim))
            {
                TargetPoint = FullAim;
            }
            else
            {
                const FVector HalfAim = FMath::Lerp(TargetPoint, FullAim, 0.5f);
                if (MonsterSpellAim::ClearSegment(this, TargetPawn, MuzzlePos, HalfAim))
                {
                    TargetPoint = HalfAim;
                }
            }
        }
    }

    FVector Dir = (TargetPoint - MuzzlePos).GetSafeNormal();
    if (Dir.IsNearlyZero()) return Forward;

    const FRotator ActorRot = GetActorRotation();
    FRotator DeltaRot = (Dir.Rotation() - ActorRot).GetNormalized();
    DeltaRot.Yaw = FMath::Clamp(DeltaRot.Yaw, -32.f, 32.f);
    DeltaRot.Pitch = FMath::Clamp(DeltaRot.Pitch, -42.f, 42.f);
    DeltaRot.Roll = 0.f;
    return (ActorRot + DeltaRot).Vector().GetSafeNormal();
}

FVector ABriarHoodShotgunMonster::ComputeLowerMuzzleLocation(const FVector& UpperMuzzle, const FVector& AimDir) const
{
    if (const USkeletalMeshComponent* SkMesh = GetMesh())
    {
        if (SkMesh->GetNumComponentSpaceTransforms() > 0 && SkMesh->DoesSocketExist(TEXT("MuzzleLower")))
        {
            const FVector LowerLoc = SkMesh->GetSocketLocation(TEXT("MuzzleLower"));
            if (!LowerLoc.ContainsNaN()
                && LowerLoc.Z > GetActorLocation().Z - 25.f
                && FVector::DistSquared(LowerLoc, UpperMuzzle) < FMath::Square(32.f))
            {
                return LowerLoc;
            }
        }
    }
    const FVector Forward = AimDir.GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
    const FVector UpRef = (FMath::Abs(Forward.Z) < 0.95f) ? FVector::UpVector : FVector::RightVector;
    const FVector Right = FVector::CrossProduct(UpRef, Forward).GetSafeNormal();
    const FVector Up = FVector::CrossProduct(Forward, Right).GetSafeNormal();
    return UpperMuzzle - Up * 3.2f;
}

FVector ABriarHoodShotgunMonster::ComputePelletDirection(
    const FVector& AimDir, int32 PelletIndex, bool bDoubleBarrel, float PatternTwistRad, FRandomStream& Stream) const
{
    const FVector Center = AimDir.GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
    const FVector UpRef = (FMath::Abs(Center.Z) < 0.95f) ? FVector::UpVector : FVector::RightVector;
    const FVector Right = FVector::CrossProduct(UpRef, Center).GetSafeNormal();
    const FVector Up = FVector::CrossProduct(Center, Right).GetSafeNormal();

    const int32 PerShell = OverUnder725::PelletCount; // Authentic 725: 12 pellets per 12G shell
    const int32 ShellIdx = PelletIndex / PerShell;
    const int32 LocalIdx = PelletIndex % PerShell;

    FVector ShellCenter = Center;
    float HalfConeDeg = bDoubleBarrel ? DoubleSpreadHalfAngleDeg : SingleSpreadHalfAngleDeg;
    if (bDoubleBarrel)
    {
        if (ShellIdx == 0)
        {
            HalfConeDeg = FMath::Max(1.0f, DoubleSpreadHalfAngleDeg - 0.6f);
        }
        else
        {
            HalfConeDeg = DoubleSpreadHalfAngleDeg + 0.5f;
            const float PairedKickRad = FMath::DegreesToRadians(1.1f);
            ShellCenter = (Center + Up * FMath::Tan(PairedKickRad)).GetSafeNormal();
        }
    }
    const float MaxTan = FMath::Tan(FMath::DegreesToRadians(FMath::Max(0.25f, HalfConeDeg)));

    // Stratified 12-pellet buckshot distribution (4 inner-core + 8 outer-ring with deterministic jitter):
    // guarantees 12/12 tight convergence up close and realistic radial spread at mid/long range,
    // staying 1:1 synced between server hit traces and client ue_725 CapsuleTracer streaks.
    float Angle = PatternTwistRad + float(ShellIdx) * (PI / 8.f);
    float RadiusNorm = 0.f;
    if (LocalIdx < 4)
    {
        Angle += (2.f * PI * float(LocalIdx)) / 4.f + Stream.FRandRange(-0.44f, 0.44f);
        RadiusNorm = Stream.FRandRange(0.12f, 0.48f);
    }
    else
    {
        Angle += (2.f * PI * float(LocalIdx - 4)) / 8.f + (PI / 8.f) + Stream.FRandRange(-0.26f, 0.26f);
        RadiusNorm = Stream.FRandRange(0.54f, 1.00f);
    }

    const float RadialTan = MaxTan * RadiusNorm;
    return (ShellCenter + (Right * FMath::Cos(Angle) + Up * FMath::Sin(Angle)) * RadialTan).GetSafeNormal();
}

float ABriarHoodShotgunMonster::PelletProximityMultiplier(float DistanceCm) const
{
    using namespace BriarShotgunTiming;
    if (DistanceCm <= PointBlankRange)
    {
        return PointBlankDamageScale;
    }
    if (DistanceCm <= OptimalShortRange)
    {
        const float Alpha = (DistanceCm - PointBlankRange) / FMath::Max(1.f, OptimalShortRange - PointBlankRange);
        return FMath::Lerp(PointBlankDamageScale, 1.00f, Alpha);
    }
    if (DistanceCm <= MediumFalloffRange)
    {
        const float Alpha = (DistanceCm - OptimalShortRange) / FMath::Max(1.f, MediumFalloffRange - OptimalShortRange);
        return FMath::Lerp(1.00f, 0.55f, Alpha);
    }
    const float Alpha = FMath::Clamp(
        (DistanceCm - MediumFalloffRange) / FMath::Max(1.f, FarFalloffRange - MediumFalloffRange),
        0.f, 1.f);
    return FMath::Lerp(0.55f, 0.20f, Alpha);
}

void ABriarHoodShotgunMonster::ExecuteShotgunBurst(bool bDoubleBarrel)
{
    if (!HasAuthority() || !GetWorld() || IsMonsterDead()) return;

    const FVector RawUpperMuzzle = ComputeMuzzleLocation();
    const FVector AimDir = LockedAimDir.IsNearlyZero()
        ? ComputeAimDirection(StrikeTarget.Get(), RawUpperMuzzle, false)
        : LockedAimDir.GetSafeNormal();

    // Prevent barrel-poke-through-wall exploits when hugging plinths/corners: clamp trace origin
    // in front of any solid static cover blocking the line from chest to muzzle!
    FVector UpperMuzzle = RawUpperMuzzle;
    {
        const FVector ChestOrigin = GetActorLocation() + FVector(0.f, 0.f, 44.f);
        FCollisionQueryParams WallCheck(SCENE_QUERY_STAT(BriarShotgunMuzzleWall), false, this);
        if (AActor* ST = StrikeTarget.Get()) WallCheck.AddIgnoredActor(ST);
        FHitResult WallHit;
        if (GetWorld()->LineTraceSingleByChannel(WallHit, ChestOrigin, RawUpperMuzzle, ECC_Visibility, WallCheck)
            && Cast<APawn>(WallHit.GetActor()) == nullptr)
        {
            const FVector SegDir = (RawUpperMuzzle - ChestOrigin).GetSafeNormal();
            UpperMuzzle = WallHit.ImpactPoint - SegDir * 4.f;
        }
    }
    const FVector LowerMuzzle = bDoubleBarrel ? ComputeLowerMuzzleLocation(UpperMuzzle, AimDir) : UpperMuzzle;

    const int32 PelletCount = bDoubleBarrel ? FMath::Max(1, DoublePelletCount) : FMath::Max(1, SinglePelletCount);
    const float PerPelletBase = AttackDamage * (bDoubleBarrel ? DoublePelletDamageMultiplier : SinglePelletDamageMultiplier);
    const float MaxBurstCap = AttackDamage * (bDoubleBarrel ? DoubleMaxBurstMultiplier : SingleMaxBurstMultiplier);

    const uint16 Seed = uint16((uint32(Cue.Serial) * 2654435761u ^ uint32(GetUniqueID())) & 0xFFFFu);
    FRandomStream Stream(int32(Seed) + 725);
    const float PatternTwistRad = Stream.FRandRange(0.f, 2.f * PI);

    struct FVictimAccum
    {
        float Damage = 0.f;
        int32 Hits = 0;
        FHitResult FirstHit;
        FVector FirstDir = FVector::ForwardVector;
    };
    TMap<TWeakObjectPtr<AActor>, FVictimAccum> Struck;

    FCollisionQueryParams Query(SCENE_QUERY_STAT(BriarShotgunPellet), false, this);
    Query.bReturnPhysicalMaterial = false;

    for (int32 P = 0; P < PelletCount; ++P)
    {
        const FVector BarrelOrigin = (bDoubleBarrel && P >= OverUnder725::PelletCount) ? LowerMuzzle : UpperMuzzle;
        const FVector RayDir = ComputePelletDirection(AimDir, P, bDoubleBarrel, PatternTwistRad, Stream);
        const FVector TraceEnd = BarrelOrigin + RayDir * BriarShotgunTiming::MaxPelletTraceRange;

        FHitResult Hit;
        if (!RangedAttackQuery::TraceToPlayer(GetWorld(), this, Hit, BarrelOrigin, TraceEnd, 4.f, Query))
        {
            continue;
        }

        AActor* HitActor = Hit.GetActor();
        if (!IsValid(HitActor)) continue;

        const float Dist = FVector::Distance(BarrelOrigin, Hit.ImpactPoint);
        const float PelletDamage = PerPelletBase * PelletProximityMultiplier(Dist);

        AActor* Recipient = HitActor;
        if (APawn* HitPawn = Cast<APawn>(HitActor))
        {
            if (AActor* Resolved = MonsterTargeting::DamageRecipient(HitPawn))
            {
                Recipient = Resolved;
            }
            if (APawn* ResPawn = Cast<APawn>(Recipient))
            {
                const bool bStruct = VillageDefenseCombat::IsRaidTarget(this, ResPawn) || ResPawn->IsA<AVillageDefenseSection>();
                if (!bStruct && !MonsterTargeting::IsLivingOpponent(ResPawn))
                {
                    continue;
                }
            }
        }
        else if (!HitActor->IsA<AFPSIceWall>() && !HitActor->IsA<AVillageDefenseSection>()
            && !VillageDefenseCombat::IsRaidTarget(this, HitActor))
        {
            continue;
        }

        FVictimAccum& Entry = Struck.FindOrAdd(Recipient);
        if (Entry.Hits == 0)
        {
            Entry.FirstHit = Hit;
            Entry.FirstDir = RayDir;
        }
        Entry.Hits += 1;
        Entry.Damage = FMath::Min(MaxBurstCap, Entry.Damage + PelletDamage);
    }

    AmmoInTube = bDoubleBarrel ? 0 : uint8(FMath::Max(0, int32(AmmoInTube) - 1));
    Cue.AmmoInTube = AmmoInTube;

    // Flip strafe side after firing so open-field movement stays unpredictable!
    if (FMath::FRand() < 0.55f) StrafeSign = -StrafeSign;

    MulticastShotBurst(Cue.Serial, UpperMuzzle, AimDir, bDoubleBarrel, Seed);

    const uint16 Serial = Cue.Serial;
    for (auto& Pair : Struck)
    {
        AActor* Victim = Pair.Key.Get();
        if (!IsValid(Victim) || Pair.Value.Damage <= 0.f) continue;

        UGameplayStatics::ApplyPointDamage(
            Victim,
            Pair.Value.Damage,
            Pair.Value.FirstDir,
            Pair.Value.FirstHit,
            GetController(),
            this,
            UEnemyRangedDamage::StaticClass());

        if (!IsValid(this) || Cue.Serial != Serial || IsMonsterDead()) return;

        // Heavy close-mid double-barrel blasts punch living targets backward ~2.4m when >= 5 pellets connect.
        if (bDoubleBarrel && Pair.Value.Hits >= 5)
        {
            const FVector PushDir = (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
            ApplyExactDistanceKnockback(this, Victim, PushDir, 240.f, 240.f);
        }
    }
}

void ABriarHoodShotgunMonster::ExecuteMeleeBash()
{
    if (!HasAuthority() || !GetWorld() || !Attacking()) return;

    const uint16 Serial = Cue.Serial;
    const FVector Origin = GetActorLocation();
    const FVector Forward = GetActorForwardVector().GetSafeNormal2D();
    const float Reach = BriarShotgunTiming::BashReach;
    const float Damage = FMath::Max(0.f, AttackDamage * BashDamageMultiplier);
    const float PushDistCm = FMath::Max(100.f, BashKnockbackDistanceCm);

    APawn* Primary = StrikeTarget.Get();
    if (IsValid(Primary))
    {
        if (auto* Ice = IceWallCombat::BlockingWall(this, Primary, Reach, 0.42f))
        {
            IceWallCombat::ApplyMelee(this, Primary, Reach, Damage, 0.42f);
            MulticastBashContact(Serial, Ice->GetActorLocation());
            return;
        }
        AActor* Structure = VillageDefenseCombat::Blocking(this, Primary);
        if (!Structure && (Primary->IsA<AVillageDefenseSection>() || VillageDefenseCombat::IsRaidTarget(this, Primary)))
        {
            Structure = Primary;
        }
        if (IsValid(Structure))
        {
            const FVector Aim = VillageDefenseCombat::Aim(Structure, Origin);
            if (FVector::Dist2D(Origin, Aim) <= Reach && ClearSight(Structure))
            {
                UGameplayStatics::ApplyDamage(Structure, Damage, GetController(), this, UEnemyMeleeDamage::StaticClass());
                MulticastBashContact(Serial, Aim);
            }
            return;
        }
    }

    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), Origin, Reach + 130.f, Candidates);
    TSet<TWeakObjectPtr<AActor>> Seen;

    for (APawn* Candidate : Candidates)
    {
        APawn* Victim = Cast<APawn>(MonsterTargeting::DamageRecipient(Candidate));
        if (!MonsterTargeting::IsLivingOpponent(Victim) || Seen.Contains(Victim)) continue;

        const APawn* Body = MonsterTargeting::ContactBody(Victim);
        if (!IsValid(Body)) Body = Victim;
        const float Radius = FMath::Clamp(Body->GetSimpleCollisionRadius(), 0.f, 95.f);
        const FVector Aim = VillageDefenseCombat::Aim(Victim, Origin);
        const FVector Offset = Aim - Origin;

        if (FMath::Abs(Offset.Z) > 145.f) continue;
        float EffectiveReach = Reach + Radius;
        if (const auto* Contact = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
        {
            EffectiveReach = FMath::Max(EffectiveReach, Contact->ComputeEnvelopeAwareHitReach(this, Body, Reach, 6.f));
        }
        if (Offset.Size2D() > EffectiveReach) continue;
        if (!Offset.IsNearlyZero() && Offset.GetSafeNormal2D().Dot(Forward) < 0.36) continue;
        if (!ClearSight(Victim)) continue;

        Seen.Add(Victim);
        const FVector Dir = (Aim - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, Forward);
        const FVector Contact = Aim - Dir * Radius + FVector(0.f, 0.f, 18.f);
        FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), Contact, -Dir);
        Hit.TraceStart = Origin + FVector(0.f, 0.f, 40.f);
        Hit.TraceEnd = Contact;

        const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HealthBefore = Vitals ? Vitals->Health : 0.f;
        const float Applied = UGameplayStatics::ApplyPointDamage(
            Victim,
            Damage,
            Dir,
            Hit,
            GetController(),
            this,
            UEnemyMeleeDamage::StaticClass());

        if (!IsValid(this) || Cue.Serial != Serial || IsMonsterDead()) return;

        // Connected bash (not parried/evaded): blast target cleanly back 6.0 meters (600 cm)!
        if (IsValid(Victim) && Applied > 0.f && (!IsValid(Vitals) || Vitals->Health < HealthBefore))
        {
            MulticastBashContact(Serial, Contact);
            ApplyExactDistanceKnockback(this, Victim, Dir, PushDistCm, BriarShotgunTiming::BashKnockbackLiftSpeed);
        }
    }
}

void ABriarHoodShotgunMonster::StepAction(float From, float To, float Dt)
{
    using namespace BriarShotgunTiming;
    const float A = From * Hz;
    const float B = To * Hz;
    auto Crossed = [&](int32 Frame) { return A < Frame && B >= Frame; };

    switch (Cue.Action)
    {
        case EBriarShotgunAction::AimSingle:
        case EBriarShotgunAction::AimDouble:
        {
            const bool bDouble = (Cue.Action == EBriarShotgunAction::AimDouble);
            const float AimDuration = bDouble ? AimDoubleSeconds : (bTargetFleeing ? AimSingleChaseSeconds : AimSingleSeconds);
            APawn* Victim = StrikeTarget.Get();
            if (!IsValid(Victim) || (!VillageDefenseCombat::IsRaidTarget(this, Victim)
                && !Victim->IsA<AVillageDefenseSection>() && !MonsterTargeting::IsLivingOpponent(Victim)))
            {
                Enter(EBriarShotgunAction::Idle);
                return;
            }
            FaceMonsterCombatTarget(Victim, Dt);
            // If coming out of a perpendicular natural-Run flank, allow up to 0.18s extra turn so shoulders square onto target!
            const FVector ToAim = (VillageDefenseCombat::Aim(Victim, GetActorLocation()) - GetActorLocation()).GetSafeNormal2D();
            const float YawErr = ToAim.IsNearlyZero() ? 0.f
                : FMath::Abs(FRotator::NormalizeAxis(ToAim.Rotation().Yaw - GetActorRotation().Yaw));
            const bool bSquaredUp = (YawErr <= 28.f) || (To >= AimDuration + AimMaxTurnWaitSeconds);
            if (To >= AimDuration && bSquaredUp)
            {
                if (!ClearSight(Victim))
                {
                    NextActionAt = Clock() + 0.25;
                    Enter(EBriarShotgunAction::Idle);
                    return;
                }
                const FVector MuzzlePos = ComputeMuzzleLocation();
                LockedAimDir = ComputeAimDirection(Victim, MuzzlePos, true);
                Enter(bDouble ? EBriarShotgunAction::FireDouble : EBriarShotgunAction::FireSingle);
            }
            return;
        }

        case EBriarShotgunAction::FireSingle:
        case EBriarShotgunAction::FireDouble:
        {
            const bool bDouble = (Cue.Action == EBriarShotgunAction::FireDouble);
            if (!bActionTriggered && (Crossed(ShotReleaseFrame) || B >= float(ShotReleaseFrame)))
            {
                bActionTriggered = true;
                ExecuteShotgunBurst(bDouble);
                if (!IsValid(this) || IsMonsterDead()) return;
            }
            const int32 ClipIdx = ClipIndexFor(Cue.Action);
            const float ClipLen = (Clips.IsValidIndex(ClipIdx) && Clips[ClipIdx]) ? Clips[ClipIdx]->GetPlayLength() : 1.1f;
            // Exit smoothly once kick & barrel recovery settle so the hunter immediately launches into flank/chase!
            const float ExitAt = FMath::Min(ClipLen, bDouble ? FireDoubleMoveExitSeconds : FireSingleMoveExitSeconds);
            if (To >= ExitAt)
            {
                if (AmmoInTube == 0)
                {
                    // Immediately start upper-body moving reload while exiting into fluid flank/pursuit locomotion!
                    bWantsPostShotFlank = false;
                    if (TacticMode == EBriarShotgunTactic::Peeking)
                    {
                        ResetTactics(false);
                    }
                    Enter(EBriarShotgunAction::Idle);
                    if (GetCharacterMovement()->IsMovingOnGround())
                    {
                        StartReloadOverlay();
                    }
                }
                else
                {
                    // Immediately queue an aggressive natural-Run flank/press maneuver between shells!
                    bWantsPostShotFlank = (AmmoInTube > 0 && Target.IsValid());
                    Enter(EBriarShotgunAction::Idle);
                }
            }
            return;
        }

        case EBriarShotgunAction::ReloadEmpty:
        {
            if (Target.IsValid())
            {
                FaceMonsterCombatTarget(Target.Get(), Dt * 0.50f);
            }
            if (!bReloadRefilled && (Crossed(ReloadLatchFrame) || B >= float(ReloadLatchFrame)))
            {
                bReloadRefilled = true;
                AmmoInTube = 2;
                Cue.AmmoInTube = AmmoInTube;
                ForceNetUpdate();
            }
            const int32 ClipIdx = ClipIndexFor(EBriarShotgunAction::ReloadEmpty);
            const float Len = (Clips.IsValidIndex(ClipIdx) && Clips[ClipIdx]) ? Clips[ClipIdx]->GetPlayLength() : 3.62f;
            if (To >= Len)
            {
                if (!bReloadRefilled)
                {
                    AmmoInTube = 2;
                    Cue.AmmoInTube = AmmoInTube;
                }
                if (TacticMode == EBriarShotgunTactic::Sheltered && bHasCoverPair)
                {
                    TacticMode = EBriarShotgunTactic::MoveToPeek;
                    CoverTransitStartedAt = Clock();
                }
                bWantsPostShotFlank = false;
                NextActionAt = Clock() + 0.18;
                Enter(EBriarShotgunAction::Idle);
            }
            return;
        }

        case EBriarShotgunAction::MeleeBash:
        {
            if (B < float(BashImpactFrame - 3))
            {
                FaceMonsterCombatTarget(StrikeTarget.Get(), Dt);
            }
            MonsterMeleeSpacing::Beat(this, StrikeTarget.Get(), From, To, float(BashImpactFrame) / Hz, MonsterMeleeSpacing::EStep::Weapon);
            if (!bActionTriggered && Crossed(BashImpactFrame))
            {
                bActionTriggered = true;
                ExecuteMeleeBash();
                if (!IsValid(this) || IsMonsterDead()) return;
            }
            const int32 ClipIdx = ClipIndexFor(EBriarShotgunAction::MeleeBash);
            const float Len = (Clips.IsValidIndex(ClipIdx) && Clips[ClipIdx]) ? Clips[ClipIdx]->GetPlayLength() : 1.23f;
            if (To >= Len)
            {
                // Target was blasted 6m into ideal shotgun range -> immediately allow lethal follow-up or chase!
                bWantsPostShotFlank = false;
                NextActionAt = FMath::Min(NextActionAt, Clock() + 0.22);
                Enter(EBriarShotgunAction::Idle);
            }
            return;
        }

        default:
            return;
    }
}
