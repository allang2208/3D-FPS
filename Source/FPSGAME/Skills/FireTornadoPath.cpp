#include "FireTornadoPath.h"
#include "MagicOcclusion.h"
#include "FPSIceWall.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"

namespace FireTornadoPath
{
namespace
{
bool ShouldIgnoreHitForTornado(const FHitResult& Hit, const AActor* IgnoreA, const AActor* IgnoreB)
{
    AActor* Actor = Hit.GetActor();
    if (!Actor || Actor == IgnoreA || Actor == IgnoreB) return true;
    if (Actor->IsA<APawn>() || Actor->FindComponentByClass<UMonsterCombatComponent>()) return true;
    if (const UPrimitiveComponent* Comp = Hit.GetComponent())
    {
        if (MagicOcclusion::IsOpenBarrier(Comp)) return true;
        if (Comp->GetCollisionObjectType() == ECC_Pawn) return true;
    }
    return false;
}

bool TraceFloorAt(UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB,
    const FVector& ProbeXY, float RefZ, float UpReach, float DownReach,
    FVector& OutPoint, FVector& OutNormal)
{
    if (!World) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(FireTornadoFloor), false);
    if (IgnoreA) Query.AddIgnoredActor(IgnoreA);
    if (IgnoreB) Query.AddIgnoredActor(IgnoreB);
    const FVector Start(ProbeXY.X, ProbeXY.Y, RefZ + UpReach);
    const FVector End(ProbeXY.X, ProbeXY.Y, RefZ - DownReach);
    for (int32 Pass = 0; Pass < 6; ++Pass)
    {
        FHitResult Hit;
        if (!World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Query)) return false;
        if (ShouldIgnoreHitForTornado(Hit, IgnoreA, IgnoreB) && !Cast<AFPSIceWall>(Hit.GetActor()))
        {
            if (Hit.GetActor()) Query.AddIgnoredActor(Hit.GetActor());
            continue;
        }
        OutPoint = Hit.ImpactPoint;
        OutNormal = Hit.ImpactNormal;
        return true;
    }
    return false;
}

bool SweepWallBlocked(UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB,
    const FVector& From, const FVector& To, float ProbeRadius, AActor** OutBlocker)
{
    if (OutBlocker) *OutBlocker = nullptr;
    if (!World || FVector::DistSquared(From, To) <= 1.f) return false;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(FireTornadoWall), false);
    if (IgnoreA) Query.AddIgnoredActor(IgnoreA);
    if (IgnoreB) Query.AddIgnoredActor(IgnoreB);
    const FCollisionShape Shape = FCollisionShape::MakeSphere(ProbeRadius);
    for (int32 Pass = 0; Pass < 8; ++Pass)
    {
        FHitResult Hit;
        if (!World->SweepSingleByChannel(Hit, From, To, FQuat::Identity, ECC_Visibility, Shape, Query)) return false;
        if (ShouldIgnoreHitForTornado(Hit, IgnoreA, IgnoreB))
        {
            if (Hit.GetActor()) Query.AddIgnoredActor(Hit.GetActor());
            continue;
        }
        // Steep surface (> ~58 deg) or IceWall stops the advancing vortex.
        if (Cast<AFPSIceWall>(Hit.GetActor()) || Hit.ImpactNormal.Z < 0.52f)
        {
            if (OutBlocker) *OutBlocker = Hit.GetActor();
            return true;
        }
        // Walkable ramp face encountered mid-sweep: ignore and let floor trace climb smoothly.
        if (Hit.GetActor()) Query.AddIgnoredActor(Hit.GetActor());
    }
    return false;
}

float CasterFeetZ(const APawn* Caster)
{
    if (const auto* Char = Cast<ACharacter>(Caster))
        if (const auto* Cap = Char->GetCapsuleComponent())
            return Char->GetActorLocation().Z - Cap->GetScaledCapsuleHalfHeight();
    return Caster ? Caster->GetActorLocation().Z - 88.f : 0.f;
}
}

bool ResolveLaunchFrame(const APawn* Caster, float Radius, FVector& OutOrigin, FVector& OutForward, FString& OutFailure)
{
    if (!Caster || !Caster->GetWorld()) { OutFailure = TEXT("当前无法施法"); return false; }
    const auto* Camera = Caster->FindComponentByClass<UCameraComponent>();
    FVector Dir = Camera ? Camera->GetForwardVector() : Caster->GetViewRotation().Vector();
    Dir.Z = 0.f;
    if (!Dir.Normalize())
    {
        Dir = Caster->GetActorForwardVector();
        Dir.Z = 0.f;
        if (!Dir.Normalize()) Dir = FVector::ForwardVector;
    }
    OutForward = Dir;

    const float FeetZ = CasterFeetZ(Caster);
    const FVector CasterBase(Caster->GetActorLocation().X, Caster->GetActorLocation().Y, FeetZ);
    const float DesiredLead = 125.f;
    const float ProbeRadius = FMath::Clamp(Radius * 0.22f, 20.f, 36.f);

    // Ensure there isn't a solid wall immediately in front of the caster's face.
    FVector ChestStart = CasterBase + FVector(0, 0, 75.f);
    FVector ChestEnd = ChestStart + Dir * DesiredLead;
    if (SweepWallBlocked(Caster->GetWorld(), Caster, nullptr, ChestStart, ChestEnd, ProbeRadius, nullptr))
    {
        // Try a slightly closer launch point (65 cm) before rejecting.
        const float ShortLead = 65.f;
        if (SweepWallBlocked(Caster->GetWorld(), Caster, nullptr, ChestStart, ChestStart + Dir * ShortLead, ProbeRadius * 0.75f, nullptr))
        {
            OutFailure = TEXT("前方空间受阻");
            return false;
        }
        FVector GroundPt, GroundN;
        if (!TraceFloorAt(Caster->GetWorld(), Caster, nullptr, CasterBase + Dir * ShortLead, FeetZ, 90.f, 220.f, GroundPt, GroundN) || GroundN.Z < 0.45f)
        {
            OutFailure = TEXT("前方无立足地面");
            return false;
        }
        OutOrigin = GroundPt;
        return true;
    }

    FVector GroundPt, GroundN;
    if (!TraceFloorAt(Caster->GetWorld(), Caster, nullptr, CasterBase + Dir * DesiredLead, FeetZ, 100.f, 240.f, GroundPt, GroundN) || GroundN.Z < 0.45f)
    {
        // Fall back to ground right beneath the caster if standing at a ledge edge.
        if (!TraceFloorAt(Caster->GetWorld(), Caster, nullptr, CasterBase + Dir * 55.f, FeetZ, 90.f, 220.f, GroundPt, GroundN) || GroundN.Z < 0.45f)
        {
            OutFailure = TEXT("前方无立足地面");
            return false;
        }
    }
    OutOrigin = GroundPt;
    return true;
}

bool ValidateLaunchFrame(const APawn* Caster, float Radius, FVector& InOutOrigin, FVector& InOutForward, FString& OutFailure)
{
    if (!Caster || !Caster->GetWorld()) { OutFailure = TEXT("当前无法施法"); return false; }
    InOutForward.Z = 0.f;
    if (!InOutForward.Normalize())
    {
        OutFailure = TEXT("方向无效");
        return false;
    }
    const float FeetZ = CasterFeetZ(Caster);
    const FVector CasterBase(Caster->GetActorLocation().X, Caster->GetActorLocation().Y, FeetZ);
    // Reject spoofed/stale origins too far from the caster (> 260 cm horizontally or > 260 cm vertically).
    if (FVector::Dist2D(CasterBase, InOutOrigin) > 260.f || FMath::Abs(CasterBase.Z - InOutOrigin.Z) > 260.f)
        return ResolveLaunchFrame(Caster, Radius, InOutOrigin, InOutForward, OutFailure);

    FVector GroundPt, GroundN;
    if (!TraceFloorAt(Caster->GetWorld(), Caster, nullptr, InOutOrigin, InOutOrigin.Z, 110.f, 220.f, GroundPt, GroundN) || GroundN.Z < 0.45f)
    {
        OutFailure = TEXT("前方无立足地面");
        return false;
    }
    InOutOrigin = GroundPt;
    return true;
}

bool StepGround(UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB,
    const FVector& CurrentPos, const FVector& HorizontalForward, float StepDist, float Radius,
    FVector& OutNextPos, FVector& OutGroundNormal, AActor** OutBlocker)
{
    if (OutBlocker) *OutBlocker = nullptr;
    if (!World || StepDist <= KINDA_SMALL_NUMBER)
    {
        OutNextPos = CurrentPos;
        OutGroundNormal = FVector::UpVector;
        return true;
    }
    FVector Fwd = HorizontalForward;
    Fwd.Z = 0.f;
    if (!Fwd.Normalize()) return false;

    const float ProbeRadius = FMath::Clamp(Radius * 0.24f, 22.f, 40.f);
    const FVector CandidateXY = CurrentPos + Fwd * StepDist;

    // 1. Waist-height solid wall / pillar / IceWall sweep (open railings pass through).
    const FVector LowFrom = CurrentPos + FVector(0, 0, 72.f);
    const FVector LowTo = CandidateXY + FVector(0, 0, 72.f);
    if (SweepWallBlocked(World, IgnoreA, IgnoreB, LowFrom, LowTo, ProbeRadius, OutBlocker))
        return false;

    // 2. Ground-hugging floor probe; climb gentle slopes & stairs, stop at sheer cliffs/drops.
    FVector GroundPt, GroundN;
    const float MaxClimb = FMath::Max(65.f, StepDist * 1.15f);
    const float MaxDrop = FMath::Max(85.f, StepDist * 1.35f);
    if (!TraceFloorAt(World, IgnoreA, IgnoreB, CandidateXY, CurrentPos.Z, MaxClimb, MaxDrop, GroundPt, GroundN))
        return false;
    if (GroundN.Z < 0.45f)
        return false;

    // Verify no solid wall blocks the climbed height transition either.
    if (FMath::Abs(GroundPt.Z - CurrentPos.Z) > 25.f)
    {
        const FVector HighFrom = CurrentPos + FVector(0, 0, FMath::Max(72.f, GroundPt.Z - CurrentPos.Z + 50.f));
        const FVector HighTo = GroundPt + FVector(0, 0, 68.f);
        if (SweepWallBlocked(World, IgnoreA, IgnoreB, HighFrom, HighTo, ProbeRadius * 0.85f, OutBlocker))
            return false;
    }

    OutNextPos = GroundPt;
    OutGroundNormal = GroundN;
    return true;
}

float MeasureCorridorLength(UWorld* World, const AActor* IgnoreA,
    const FVector& Origin, const FVector& HorizontalForward, float MaxDistance, float Radius)
{
    if (!World || MaxDistance <= 0.f) return 0.f;
    constexpr float CoarseStep = 80.f;
    FVector Pos = Origin;
    FVector Normal = FVector::UpVector;
    float Travelled = 0.f;
    while (Travelled < MaxDistance - 1.f)
    {
        const float Step = FMath::Min(CoarseStep, MaxDistance - Travelled);
        FVector NextPos;
        if (!StepGround(World, IgnoreA, nullptr, Pos, HorizontalForward, Step, Radius, NextPos, Normal))
            break;
        Travelled += Step;
        Pos = NextPos;
    }
    return Travelled;
}
}
