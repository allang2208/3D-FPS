#pragma once
#include "CoreMinimal.h"

class APawn;
class AController;
class UWorld;

namespace MonsterTargeting
{
    // Geometry and combat identity differ for a rider. Preserve non-pawn blockers.
    AActor* DamageRecipient(AActor* HitActor);
    const APawn* ContactBody(const APawn* Target);
    bool IsActiveArtisan(const APawn* Pawn);
    bool IsDownedArtisan(const APawn* Pawn);
    bool IsActivePlayerAlly(const APawn* Pawn);
    void RegisterPlayerAlly(APawn* Pawn);
    void UnregisterPlayerAlly(APawn* Pawn);
    void GatherActivePlayerAllies(UWorld* World, TArray<APawn*>& Out);
    void GatherNearbyHostiles(const APawn* Ally, float Radius, TArray<APawn*>& Out);
    bool IsOpponentPawn(const APawn* Pawn);
    bool IsLivingOpponent(const APawn* Pawn);
    // Acquisition only. An already fired projectile or AoE can still hit a hidden player.
    bool CanAcquireOpponent(const APawn* Pawn);
    APawn* DamageSourcePawn(AController* Controller, AActor* Causer);
    void GatherAreaOpponents(UWorld* World, const FVector& Origin, float Radius, TArray<APawn*>& Out);
}
