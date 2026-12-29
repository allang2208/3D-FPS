#include "ShieldThrowTargeting.h"
#include "../FPSMeleeLightningComponent.h"
#include "../../FPSGAMECharacter.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Movement/HorseRiderComponent.h"
#include "../../Movement/StableRidingHorse.h"
#include "../../Skills/MagicOcclusion.h"
#include "../../Skills/ShieldThrowTypes.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"

namespace ShieldThrowTargeting
{
constexpr float MaxBodyRadius = 220.f;

FVector Chest(const AActor* Target)
{
    if (!IsValid(Target)) return FVector::ZeroVector;
    const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>();
    return Target->GetActorLocation() + FVector::UpVector * (Cap ? Cap->GetScaledCapsuleHalfHeight() * 0.22f : 35.f);
}

float Radius(const AActor* Target)
{
    const auto* Cap = Target ? Target->FindComponentByClass<UCapsuleComponent>() : nullptr;
    return Cap ? FMath::Clamp(Cap->GetScaledCapsuleRadius(), 24.f, MaxBodyRadius) : 36.f;
}

bool IsEnemy(AActor* Candidate, AFPSGAMECharacter* Pawn)
{
    return IsValid(Pawn) && UFPSMeleeLightningComponent::IsEnemy(Candidate, Pawn);
}

bool CanBankOn(const FHitResult& Hit)
{
    const AActor* Actor = Hit.GetActor();
    const UPrimitiveComponent* Component = Hit.GetComponent();
    if (!IsValid(Actor) || !IsValid(Component) || Component->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block)
        return false;
    // Losing target eligibility (death, temporary invulnerability) does not turn a body into a wall.
    return !Actor->IsA<APawn>() && !Actor->ActorHasTag(TEXT("Friendly"))
        && !Actor->FindComponentByClass<UMonsterCombatComponent>();
}

FVector SafeLaunch(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& Eye, const FVector& Desired)
{
    if (!World || !Pawn || Desired.ContainsNaN()) return Eye;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ShieldThrowLaunchClearance), true, Pawn);
    if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn)) Query.AddIgnoredActor(Mount);
    FCollisionObjectQueryParams Objects(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    TArray<FHitResult> Hits;
    World->SweepMultiByObjectType(Hits, Eye, Desired, FQuat::Identity, Objects,
        FCollisionShape::MakeSphere(8.f), Query);
    for (const auto& Hit : Hits)
    {
        if (!CanBankOn(Hit)) continue;
        if (Hit.bStartPenetrating || Hit.ImpactPoint.IsNearlyZero()) return Eye;
        return FVector(Hit.ImpactPoint) + Hit.ImpactNormal * 14.f;
    }
    return Desired;
}

void IgnoreFallen(FCollisionQueryParams& Query, const FVisited& Visited, const AActor* Lost)
{
    // A ragdoll may still block Visibility. Only ignore defeated combatants from this flight.
    auto IgnoreIfDead = [&Query](const AActor* Actor)
    {
        if (!IsValid(Actor)) return;
        const auto* Combat = Actor->FindComponentByClass<UMonsterCombatComponent>();
        if (Combat && Combat->IsDead()) Query.AddIgnoredActor(Actor);
    };
    for (const auto& Prior : Visited) IgnoreIfDead(Prior.Get());
    IgnoreIfDead(Lost);
}

static FCollisionObjectQueryParams EnemyObjects()
{
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_Pawn);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
    return Objects;
}

AActor* FirstEnemy(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& Start, const FVector& End,
    const FHitResult* Wall, FHitResult& OutContact, FVector& OutPoint)
{
    if (!World || !IsValid(Pawn)) return nullptr;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ShieldThrowEnemy), false, Pawn);
    if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn)) Query.AddIgnoredActor(Mount);
    TArray<FHitResult> Hits;
    World->SweepMultiByObjectType(Hits, Start, End, FQuat::Identity, EnemyObjects(),
        FCollisionShape::MakeSphere(ShieldThrow::ProjectileSweepRadiusCM), Query);

    // ImpactPoint lies on the body, up to one sweep radius beyond the end of a short frame.
    // Compare sweep times, and keep the separate, smaller wall sweep authoritative for cover.
    AActor* Best = nullptr;
    float FirstTime = Wall ? Wall->Time : 1.f;
    for (const FHitResult& Hit : Hits)
    {
        if (Hit.Time > FirstTime || (Best && Hit.Time == FirstTime)) continue;
        AActor* Candidate = Hit.GetActor();
        if (!IsEnemy(Candidate, Pawn)) continue;
        const FVector Point = (Hit.bStartPenetrating || Hit.ImpactPoint.IsNearlyZero())
            ? Chest(Candidate) : FVector(Hit.ImpactPoint);
        if (Wall && FVector::DotProduct(Point - FVector(Wall->ImpactPoint), End - Start) > 0.) continue;
        if (!Wall && FVector::DotProduct(Point - End, End - Start) > 0.)
        {
            // The larger enemy sweep can reach past this frame's wall sweep. Don't let
            // accepting the leading edge of the disc pull the first hit through a thin wall.
            FCollisionQueryParams EdgeQuery = Query;
            EdgeQuery.AddIgnoredActor(Candidate);
            FHitResult Block;
            if (MagicOcclusion::TraceBlocker(World, Start, Point, EdgeQuery, Block, Pawn)) continue;
        }
        Best = Candidate;
        FirstTime = Hit.Time;
        OutContact = Hit;
        OutPoint = Point;
    }
    return Best;
}

AActor* NextEnemy(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& Origin, float Range,
    const FVisited& Visited, bool bAllowRepeats, const AActor* Departing, const AActor* Deferred, const AActor* Lost)
{
    if (!World || !IsValid(Pawn) || Range <= 10.f) return nullptr;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(ShieldThrowRicochet), false, Pawn);
    if (IsValid(Departing)) Query.AddIgnoredActor(Departing);
    if (const AActor* Mount = UHorseRiderComponent::MountOf(Pawn)) Query.AddIgnoredActor(Mount);
    IgnoreFallen(Query, Visited, Lost);

    TArray<FOverlapResult> Overlaps;
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, EnemyObjects(),
        FCollisionShape::MakeSphere(Range + MaxBodyRadius), Query);

    // HasExposure ignores the destination. The same query must also ignore the body we
    // are leaving, since the impact point is usually inside its mesh, even on a lethal hit.
    AActor* Best = nullptr;
    int32 BestPriority = 3;
    double BestDistSq = TNumericLimits<double>::Max();
    auto Consider = [&](AActor* Candidate, int32 Priority)
    {
        if (!Candidate || Candidate == Departing || Priority > BestPriority || !IsEnemy(Candidate, Pawn)) return;
        if (!Candidate->GetActorEnableCollision()) return;
        const double DistSq = FVector::DistSquared(Origin, Chest(Candidate));
        if (Priority == BestPriority && DistSq >= BestDistSq) return;
        if (DistSq > FMath::Square(Range + Radius(Candidate))) return;
        if (!MagicOcclusion::HasExposure(World, Candidate, Origin, Query, Pawn)) return;
        BestPriority = Priority;
        BestDistSq = DistSq;
        Best = Candidate;
    };

    TSet<AActor*> Checked;
    for (const FOverlapResult& Overlap : Overlaps)
    {
        AActor* Candidate = Overlap.GetActor();
        if (!Candidate || Checked.Contains(Candidate)) continue;
        Checked.Add(Candidate);
        if (!Visited.Contains(Candidate)) Consider(Candidate, 0);
    }
    if (!Best && bAllowRepeats)
    {
        // A -> B (lethal) -> A must not depend on A's capsule still overlapping during a
        // hit reaction. Re-evaluate this throw's known survivors using live range and sight.
        for (const auto& Prior : Visited)
        {
            AActor* Candidate = Prior.Get();
            Consider(Candidate, Candidate == Deferred ? 2 : 1);
        }
    }
    return Best;
}
}
