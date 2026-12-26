#include "PriestessGuardLord.h"
#include "MonsterTargeting.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

bool APriestessGuardLord::HasStraightApproach(APawn* Target, float StopDistance)
{
    // Called only by the common pursuit task for a visible opponent. Keep
    // investigation, ledges, stairs and obstructed routes on the normal path.
    const auto* Move = GetCharacterMovement();
    if (!HasAuthority() || !IsValid(Target) || IsMonsterBusy() || !Move->IsMovingOnGround()
        || !MonsterTargeting::IsLivingOpponent(Target)) return false;

    const FVector Start = GetActorLocation();
    const FVector Feet = GetNavAgentLocation();
    const FVector Delta = Target->GetNavAgentLocation() - Feet;
    const double Range = Delta.Size2D();
    if (Range <= StopDistance || FMath::Abs(Delta.Z) > Move->MaxStepHeight) return false;
    const FVector End = Start + Delta * (1. - StopDistance / Range);
    const double Now = GetWorld()->GetTimeSeconds();
    if (ApproachTarget.Get() == Target && Now < NextApproachProbe
        && FVector::DistSquared(Start,ApproachFrom) < FMath::Square(60.f)
        && FVector::DistSquared(End,ApproachTo) < FMath::Square(24.f))
        return bStraightApproach;

    ApproachTarget = Target;
    ApproachFrom = Start;
    ApproachTo = End;
    NextApproachProbe = Now + .095;
    bStraightApproach = false;
    if (!HasMonsterCloseSight(Target)) return false;

    // A line of sight over a railing is insufficient. Sweep to the actual
    // stopping point with the guard's width, including blocking allies.
    const UCapsuleComponent* Cap = GetCapsuleComponent();
    const float Radius = Cap->GetScaledCapsuleRadius();
    const float HalfHeight = Cap->GetScaledCapsuleHalfHeight();
    FCollisionQueryParams Q(SCENE_QUERY_STAT(PriestessStraightApproach),false,this);
    Q.AddIgnoredActor(Target);
    if (const APawn* Body = MonsterTargeting::ContactBody(Target); Body != Target) Q.AddIgnoredActor(Body);
    const auto Channel = Cap->GetCollisionObjectType();
    const FCollisionResponseParams Response(Cap->GetCollisionResponseToChannels());
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius,FMath::Max(Radius,HalfHeight-3.f));
    if (GetWorld()->SweepTestByChannel(Start,End,FQuat::Identity,Channel,Shape,Q,Response)) return false;

    // Flat, continuously supported travel only. Drop back to NavigateTo's
    // normal path as soon as a foothold, doorway or crowd blocks this lane.
    const int32 Samples = FMath::Max(1,FMath::CeilToInt((Range-StopDistance)/(Radius*1.8)));
    if (Samples > 56) return false;
    const float Step = Move->MaxStepHeight;
    double LastZ = Feet.Z;
    for (int32 I=1; I<=Samples; ++I)
    {
        const FVector P = FMath::Lerp(Start,End,double(I)/Samples) - FVector(0,0,HalfHeight);
        const FVector Up(0,0,Step+4.f);
        FHitResult Ground;
        if (!GetWorld()->LineTraceSingleByChannel(Ground,P+Up,P-Up,Channel,Q,Response)
            || Ground.bStartPenetrating || !Move->IsWalkable(Ground)
            || FMath::Abs(Ground.ImpactPoint.Z-LastZ) > Step) return false;
        LastZ = Ground.ImpactPoint.Z;
    }
    bStraightApproach = true;
    return true;
}
