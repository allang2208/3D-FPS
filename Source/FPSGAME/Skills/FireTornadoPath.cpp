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
// Core-height obstacle probe clears waist-high battlements/parapets/curbs (~100-120 cm)
// while stopping cleanly on full walls, pillars, trees, closed gates, and steep terrain rising into the column.
constexpr float CoreProbeHeightCM = 135.f;
// Low probe specifically catches IceWalls (including 100 cm Low IceWall).
constexpr float IceWallProbeHeightCM = 72.f;

bool IsLivingPawnOrMonster(const AActor* Actor)
{
    if (!Actor) return false;
    // Village defense walls & gates inherit APawn with BlockAll masonry; treat them as solid structures.
    if (Actor->ActorHasTag(TEXT("VillageDefense"))) return false;
    if (Actor->IsA<ACharacter>() || Actor->FindComponentByClass<UMonsterCombatComponent>() != nullptr) return true;
    if (Actor->IsA<APawn>())
    {
        if (const UPrimitiveComponent* RootPrim = Cast<UPrimitiveComponent>(Actor->GetRootComponent()))
            return RootPrim->GetCollisionObjectType() == ECC_Pawn;
        return true;
    }
    return false;
}

bool ShouldIgnoreHitForTornado(const FHitResult& Hit, const AActor* IgnoreA, const AActor* IgnoreB)
{
    AActor* Actor = Hit.GetActor();
    if (!Actor || Actor == IgnoreA || Actor == IgnoreB) return true;
    if (Cast<AFPSIceWall>(Actor)) return false;
    if (IsLivingPawnOrMonster(Actor)) return true;
    if (const UPrimitiveComponent* Comp = Hit.GetComponent())
    {
        if (MagicOcclusion::IsOpenBarrier(Comp)) return true;
        if (Comp->GetCollisionObjectType() == ECC_Pawn) return true;
    }
    return false;
}

bool SweepPlaneObstacle(UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB,
    const FVector& FromBase, const FVector& ToBase, float ProbeRadius,
    float& OutSafeDist, AActor** OutBlocker)
{
    const float TotalDist = FVector::Dist2D(FromBase, ToBase);
    OutSafeDist = TotalDist;
    if (OutBlocker) *OutBlocker = nullptr;
    if (!World || TotalDist <= 0.5f) return false;

    const FCollisionShape Shape = FCollisionShape::MakeSphere(ProbeRadius);
    bool bBlocked = false;
    float BestDist = TotalDist;
    AActor* BestBlocker = nullptr;

    // 1. Core-height sweep: blocks on full walls, pillars, closed gates, high IceWalls, and terrain rising above chest level.
    {
        FCollisionQueryParams Query(SCENE_QUERY_STAT(FireTornadoPlaneCore), false);
        if (IgnoreA) Query.AddIgnoredActor(IgnoreA);
        if (IgnoreB) Query.AddIgnoredActor(IgnoreB);
        const FVector Start = FromBase + FVector(0.f, 0.f, CoreProbeHeightCM);
        const FVector End = ToBase + FVector(0.f, 0.f, CoreProbeHeightCM);
        for (int32 Pass = 0; Pass < 10; ++Pass)
        {
            FHitResult Hit;
            if (!World->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, ECC_Visibility, Shape, Query)) break;
            if (ShouldIgnoreHitForTornado(Hit, IgnoreA, IgnoreB))
            {
                if (Hit.GetActor()) Query.AddIgnoredActor(Hit.GetActor());
                else if (Hit.GetComponent()) Query.AddIgnoredComponent(Hit.GetComponent());
                continue;
            }
            bBlocked = true;
            BestDist = Hit.bStartPenetrating ? 0.f : FMath::Min(BestDist, Hit.Distance);
            BestBlocker = Hit.GetActor();
            break;
        }
    }

    // 2. Low-height sweep strictly for AFPSIceWall (ensures 100 cm Low IceWall also stops & burns against the vortex).
    {
        FCollisionQueryParams Query(SCENE_QUERY_STAT(FireTornadoPlaneIceWall), false);
        if (IgnoreA) Query.AddIgnoredActor(IgnoreA);
        if (IgnoreB) Query.AddIgnoredActor(IgnoreB);
        const FVector Start = FromBase + FVector(0.f, 0.f, IceWallProbeHeightCM);
        const FVector End = ToBase + FVector(0.f, 0.f, IceWallProbeHeightCM);
        for (int32 Pass = 0; Pass < 10; ++Pass)
        {
            FHitResult Hit;
            if (!World->SweepSingleByChannel(Hit, Start, End, FQuat::Identity, ECC_Visibility, Shape, Query)) break;
            if (auto* IceWall = Cast<AFPSIceWall>(Hit.GetActor()))
            {
                const float WallDist = Hit.bStartPenetrating ? 0.f : Hit.Distance;
                if (!bBlocked || WallDist < BestDist)
                {
                    bBlocked = true;
                    BestDist = WallDist;
                    BestBlocker = IceWall;
                }
                break;
            }
            if (Hit.GetActor()) Query.AddIgnoredActor(Hit.GetActor());
            else if (Hit.GetComponent()) Query.AddIgnoredComponent(Hit.GetComponent());
            else break;
        }
    }

    if (bBlocked)
    {
        OutSafeDist = FMath::Max(0.f, BestDist - 6.f);
        if (OutBlocker) *OutBlocker = BestBlocker;
        return true;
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

    // Launch directly on the player's horizontal plane (no ground-hugging required).
    // If a full-height wall or IceWall stands right in front, pull spawn flush before it; reject only when zero clearance.
    float SafeDist = DesiredLead;
    if (SweepPlaneObstacle(Caster->GetWorld(), Caster, nullptr, CasterBase, CasterBase + Dir * DesiredLead, ProbeRadius, SafeDist, nullptr))
    {
        if (SafeDist < 38.f)
        {
            OutFailure = TEXT("前方空间受阻");
            return false;
        }
        OutOrigin = CasterBase + Dir * SafeDist;
        return true;
    }

    OutOrigin = CasterBase + Dir * DesiredLead;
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
    // Reject spoofed/stale origins too far from the caster's plane.
    if (FVector::Dist2D(CasterBase, InOutOrigin) > 220.f || FMath::Abs(CasterBase.Z - InOutOrigin.Z) > 85.f)
        return ResolveLaunchFrame(Caster, Radius, InOutOrigin, InOutForward, OutFailure);

    InOutOrigin.Z = FMath::Clamp<double>(InOutOrigin.Z, static_cast<double>(FeetZ) - 55.0, static_cast<double>(FeetZ) + 55.0);
    const float ProbeRadius = FMath::Clamp(Radius * 0.22f, 20.f, 36.f);
    const FVector PlaneFrom(CasterBase.X, CasterBase.Y, InOutOrigin.Z);
    float SafeDist = 0.f;
    if (SweepPlaneObstacle(Caster->GetWorld(), Caster, nullptr, PlaneFrom, InOutOrigin, ProbeRadius, SafeDist, nullptr))
    {
        if (SafeDist < 35.f)
        {
            OutFailure = TEXT("前方空间受阻");
            return false;
        }
        const FVector Toward = (InOutOrigin - PlaneFrom).GetSafeNormal2D(SMALL_NUMBER, InOutForward);
        InOutOrigin = PlaneFrom + Toward * SafeDist;
    }
    return true;
}

bool StepPlane(UWorld* World, const AActor* IgnoreA, const AActor* IgnoreB,
    const FVector& CurrentPos, const FVector& HorizontalForward, float StepDist, float Radius,
    FVector& OutNextPos, AActor** OutBlocker)
{
    if (OutBlocker) *OutBlocker = nullptr;
    if (!World || StepDist <= KINDA_SMALL_NUMBER)
    {
        OutNextPos = CurrentPos;
        return true;
    }
    FVector Fwd = HorizontalForward;
    Fwd.Z = 0.f;
    if (!Fwd.Normalize())
    {
        OutNextPos = CurrentPos;
        return false;
    }

    const float ProbeRadius = FMath::Clamp(Radius * 0.24f, 22.f, 40.f);
    const FVector Candidate = CurrentPos + Fwd * StepDist;
    float SafeDist = StepDist;
    if (SweepPlaneObstacle(World, IgnoreA, IgnoreB, CurrentPos, Candidate, ProbeRadius, SafeDist, OutBlocker))
    {
        OutNextPos = CurrentPos + Fwd * FMath::Clamp(SafeDist, 0.f, StepDist);
        return false;
    }

    OutNextPos = Candidate;
    return true;
}

float MeasureCorridorLength(UWorld* World, const AActor* IgnoreA,
    const FVector& Origin, const FVector& HorizontalForward, float MaxDistance, float Radius,
    bool* OutBlocked)
{
    if (OutBlocked) *OutBlocked = false;
    if (!World || MaxDistance <= 0.f) return 0.f;
    FVector Fwd = HorizontalForward;
    Fwd.Z = 0.f;
    if (!Fwd.Normalize()) return 0.f;

    const float ProbeRadius = FMath::Clamp(Radius * 0.24f, 22.f, 40.f);
    float SafeDist = MaxDistance;
    const bool bBlocked = SweepPlaneObstacle(World, IgnoreA, nullptr, Origin, Origin + Fwd * MaxDistance, ProbeRadius, SafeDist, nullptr);
    if (OutBlocked) *OutBlocked = bBlocked;
    return FMath::Clamp(SafeDist, 0.f, MaxDistance);
}
}
