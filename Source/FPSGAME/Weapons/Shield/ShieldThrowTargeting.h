#pragma once

#include "CoreMinimal.h"

class AActor;
class AFPSGAMECharacter;
class UWorld;
struct FCollisionQueryParams;
struct FHitResult;

// The authority and the short, non-repeating preview use the same contact and sight rules.
namespace ShieldThrowTargeting
{
    using FVisited = TSet<TWeakObjectPtr<AActor>>;

    FVector Chest(const AActor* Target);
    float Radius(const AActor* Target);
    bool IsEnemy(AActor* Candidate, AFPSGAMECharacter* Pawn);
    bool CanBankOn(const FHitResult& Hit);
    FVector SafeLaunch(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& Eye, const FVector& Desired);
    void IgnoreFallen(FCollisionQueryParams& Query, const FVisited& Visited, const AActor* Lost = nullptr);
    AActor* FirstEnemy(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& Start, const FVector& End,
        const FHitResult* Wall, FHitResult& OutContact, FVector& OutPoint);
    AActor* NextEnemy(UWorld* World, AFPSGAMECharacter* Pawn, const FVector& Origin, float Range,
        const FVisited& Visited, bool bAllowRepeats, const AActor* Departing = nullptr,
        const AActor* Deferred = nullptr, const AActor* Lost = nullptr);
}
