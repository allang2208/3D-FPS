#include "MonsterSpellAim.h"
#include "../Combat/RangedAttackQuery.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"

namespace
{
    // M-07 intercept: solve |R + V*t| = speed*t for the first positive time in range.
    double InterceptTime(const FVector& Offset, const FVector& Velocity, double Speed, double MaxTime)
    {
        const double VelocitySquared = Velocity.SizeSquared();
        const double A = VelocitySquared - Speed * Speed;
        const double B = 2. * FVector::DotProduct(Offset, Velocity);
        const double C = Offset.SizeSquared();
        if (C <= UE_DOUBLE_SMALL_NUMBER) return 0.;

        double Time = MaxTime + 1.;
        const auto Consider = [&](double Root)
        {
            if (Root > 0. && Root <= MaxTime && Root < Time) Time = Root;
        };
        if (FMath::Abs(A) <= 1.e-6 * FMath::Max(VelocitySquared, Speed * Speed))
        {
            if (FMath::Abs(B) > UE_DOUBLE_SMALL_NUMBER) Consider(-C / B);
        }
        else
        {
            const double Discriminant = B * B - 4. * A * C;
            if (Discriminant >= 0.)
            {
                const double Root = FMath::Sqrt(Discriminant);
                const double Q = -.5 * (B + (B >= 0. ? Root : -Root));
                if (FMath::Abs(Q) > UE_DOUBLE_SMALL_NUMBER)
                {
                    Consider(Q / A);
                    Consider(C / Q);
                }
            }
        }
        return Time;
    }

    // Sweep target's predicted displacement using its real capsule (Wolf/FleshHand pattern) so
    // predicted positions stop cleanly at walls/pillars instead of clipping behind cover.
    FVector ClampLeadAgainstWorld(const APawn* Caster, const AActor* Target, const FVector& BaseLoc, const FVector& Lead)
    {
        if (!Target || Lead.IsNearlyZero(1.f)) return Lead;
        UWorld* World = Target->GetWorld();
        if (!World) return Lead;

        FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterLeadSweep), false, Caster);
        Query.AddIgnoredActor(Target);

        FHitResult Hit;
        FCollisionShape Shape = FCollisionShape::MakeSphere(24.f);
        FVector TraceStart = BaseLoc + FVector(0.f, 0.f, 40.f);
        if (const ACharacter* TargetChar = Cast<ACharacter>(Target))
        {
            if (const UCapsuleComponent* Cap = TargetChar->GetCapsuleComponent())
            {
                Shape = Cap->GetCollisionShape(-2.f);
                TraceStart = TargetChar->GetActorLocation();
            }
        }
        const FVector TraceEnd = TraceStart + Lead;
        if (World->SweepSingleByChannel(Hit, TraceStart, TraceEnd, FQuat::Identity, ECC_WorldStatic, Shape, Query))
        {
            return Lead * FMath::Max(0.f, Hit.Time - 0.03f);
        }
        return Lead;
    }
}

bool MonsterSpellAim::ClearSegment(const APawn* Caster, const APawn* Target, const FVector& Start, const FVector& End)
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterSpellSight), true, Caster);
    Query.AddIgnoredActor(Target);
    return !RangedAttackQuery::LineTraceTest(Caster->GetWorld(), Caster, Start, End, ECC_Visibility, Query);
}

FVector MonsterSpellAim::LaunchAim(const APawn* Caster, const APawn* Target, const FVector& Origin,
    const FVector& TargetPoint, float Speed, float Range, float DownwardGravity)
{
    if (!Caster || !Target || Speed <= 0.f || Range <= 0.f) return TargetPoint;
    const double MaxTime = double(Range) / Speed;
    // Dampen vertical jump spikes so ranged spells track horizontal strafing reliably instead of overshooting skyward.
    const FVector RawVel = Target->GetVelocity();
    const FVector Velocity(RawVel.X, RawVel.Y, RawVel.Z * 0.25);
    const FVector Offset = TargetPoint - Origin;
    double Time = InterceptTime(Offset, Velocity, Speed, MaxTime);
    const FVector HalfGravity(0., 0., .5 * DownwardGravity);
    // Raising the launch direction also changes flight time. Refine the low arc
    // with the same moving-target solver, then clamp target travel against walls and test cover (1.0x -> 0.5x -> 0.0x).
    if (DownwardGravity > 0.f)
        for (int32 Step = 0; Step < 5 && Time <= MaxTime; ++Step)
        {
            const double Next = InterceptTime(Offset + HalfGravity * Time * Time, Velocity, Speed, MaxTime);
            const bool Converged = FMath::Abs(Next - Time) < .0001;
            Time = Next;
            if (Converged) break;
        }
    if (Time <= MaxTime)
    {
        const FVector RawLead = Velocity * Time;
        const FVector SafeLead = ClampLeadAgainstWorld(Caster, Target, TargetPoint, RawLead);
        const int32 Candidates = SafeLead.IsNearlyZero(1.f) ? 1 : 3;
        for (int32 C = 0; C < Candidates; ++C)
        {
            const float Scale = 1.f - 0.5f * float(C); // 1.0 -> 0.5 -> 0.0 fallback around cover
            const FVector CandidatePt = TargetPoint + SafeLead * Scale;
            if (Scale <= 0.01f || ClearSegment(Caster, Target, Origin, CandidatePt))
            {
                const double AdjTime = FMath::Min((CandidatePt - Origin).Size() / Speed, MaxTime);
                const double GravTime = (C == 0) ? Time : AdjTime;
                return CandidatePt + HalfGravity * GravTime * GravTime;
            }
        }
    }

    const double DirectTime = FMath::Min(Offset.Size() / Speed, MaxTime);
    return TargetPoint + HalfGravity * DirectTime * DirectTime;
}

FVector MonsterSpellAim::PredictTargetPosition(const APawn* Caster, const AActor* Target, float LeadSeconds,
    float MaxLeadDistance, float LeadStrength)
{
    if (!Target) return FVector::ZeroVector;
    const FVector BaseLoc = Target->GetActorLocation();
    if (LeadSeconds <= 0.005f || MaxLeadDistance <= 1.f || LeadStrength <= 0.f) return BaseLoc;

    // Horizontal velocity only so jumping players don't pull melee/lunge aim into the sky.
    const FVector Vel = Target->GetVelocity();
    const FVector Vel2D(Vel.X, Vel.Y, 0.f);
    if (Vel2D.SizeSquared() < 100.f) return BaseLoc;

    FVector Lead2D = Vel2D * (LeadSeconds * FMath::Clamp(LeadStrength, 0.f, 1.f));
    Lead2D = Lead2D.GetClampedToMaxSize(MaxLeadDistance);
    Lead2D = ClampLeadAgainstWorld(Caster, Target, BaseLoc, Lead2D);
    return BaseLoc + Lead2D;
}

FVector MonsterSpellAim::InterceptPoint2D(const APawn* Caster, const AActor* Target, const FVector& Origin,
    float DashSpeed, float WindupSeconds, float MaxRange, float MaxLeadDistance, float LeadStrength)
{
    if (!Target) return Origin;
    const FVector TargetLoc = Target->GetActorLocation();
    const FVector Vel = Target->GetVelocity();
    const FVector Vel2D(Vel.X, Vel.Y, 0.f);
    const FVector Offset2D(TargetLoc.X - Origin.X, TargetLoc.Y - Origin.Y, 0.f);

    const float EffectiveWindup = FMath::Max(0.f, WindupSeconds);
    double FlightTime = 0.0;
    if (DashSpeed > 1.f && MaxRange > 1.f)
    {
        const double MaxTime = double(MaxRange) / double(DashSpeed);
        const FVector PostWindupOffset = Offset2D + Vel2D * EffectiveWindup;
        FlightTime = InterceptTime(PostWindupOffset, Vel2D, double(DashSpeed), MaxTime);
        if (FlightTime > MaxTime)
        {
            FlightTime = FMath::Min(PostWindupOffset.Size() / double(DashSpeed), MaxTime);
        }
    }

    const FVector FullPredicted = PredictTargetPosition(Caster, Target, EffectiveWindup + float(FlightTime), MaxLeadDistance, LeadStrength);
    const FVector SafeLead = FullPredicted - TargetLoc;
    if (Caster && !SafeLead.IsNearlyZero(1.f))
    {
        // Try 1.0x -> 0.5x -> 0.0x lead candidates against Caster->Aim line of sight (FleshHand/Wolf pattern)
        const APawn* TargetPawn = Cast<APawn>(Target);
        const FVector EyeStart = Origin + FVector(0.f, 0.f, 60.f);
        for (int32 C = 0; C < 3; ++C)
        {
            const float Scale = 1.f - 0.5f * float(C);
            const FVector Aim = TargetLoc + SafeLead * Scale;
            if (Scale <= 0.01f || ClearSegment(Caster, TargetPawn, EyeStart, Aim + FVector(0.f, 0.f, 60.f)))
            {
                return Aim;
            }
        }
    }
    return FullPredicted;
}
