#include "MonsterTargeting.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/VillageArtisanVitalsComponent.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"

namespace
{
TArray<TWeakObjectPtr<APawn>>& PlayerAllyRegistry()
{
    static TArray<TWeakObjectPtr<APawn>> Registry;
    return Registry;
}

const UVillageArtisanVitalsComponent* ArtisanVitals(const APawn* Pawn)
{
    if (!IsValid(Pawn) || !Pawn->ActorHasTag(TEXT("NPC"))) return nullptr;
    return Pawn->FindComponentByClass<UVillageArtisanVitalsComponent>();
}
}

AActor* MonsterTargeting::DamageRecipient(AActor* HitActor)
{
    if(const auto* Horse=Cast<AStableRidingHorse>(HitActor);Horse&&IsValid(Horse->GetRider()))
        return Horse->GetRider();
    return HitActor;
}

const APawn* MonsterTargeting::ContactBody(const APawn* Target)
{
    if(const auto* Mount=UHorseRiderComponent::MountOf(Target))return Mount;
    return Target;
}

bool MonsterTargeting::IsActiveArtisan(const APawn* Pawn)
{
    const auto* Vitals = ArtisanVitals(Pawn);
    return Vitals && !Vitals->IsDowned();
}

bool MonsterTargeting::IsDownedArtisan(const APawn* Pawn)
{
    const auto* Vitals = ArtisanVitals(Pawn);
    return Vitals && Vitals->IsDowned();
}

bool MonsterTargeting::IsActivePlayerAlly(const APawn* Pawn)
{
    if (!IsValid(Pawn) || !Pawn->HasActorBegunPlay() || !Pawn->ActorHasTag(TEXT("PlayerAlly"))) return false;
    if (const auto* MC = Pawn->FindComponentByClass<UMonsterCombatComponent>())
    {
        return !MC->IsDead();
    }
    return true;
}

void MonsterTargeting::RegisterPlayerAlly(APawn* Pawn)
{
    if (!IsValid(Pawn)) return;
    auto& Reg = PlayerAllyRegistry();
    Reg.RemoveAllSwap([](const TWeakObjectPtr<APawn>& W) { return !W.IsValid(); });
    for (const auto& W : Reg)
    {
        if (W.Get() == Pawn) return;
    }
    Reg.Add(Pawn);
}

void MonsterTargeting::UnregisterPlayerAlly(APawn* Pawn)
{
    auto& Reg = PlayerAllyRegistry();
    Reg.RemoveAllSwap([Pawn](const TWeakObjectPtr<APawn>& W) { return !W.IsValid() || W.Get() == Pawn; });
}

void MonsterTargeting::GatherActivePlayerAllies(UWorld* World, TArray<APawn*>& Out)
{
    if (!World) return;
    auto& Reg = PlayerAllyRegistry();
    for (int32 I = Reg.Num() - 1; I >= 0; --I)
    {
        APawn* P = Reg[I].Get();
        if (!IsValid(P))
        {
            Reg.RemoveAtSwap(I);
            continue;
        }
        if (P->GetWorld() == World && IsActivePlayerAlly(P))
        {
            Out.Add(P);
        }
    }
}

bool MonsterTargeting::IsOpponentPawn(const APawn* Pawn)
{
    return IsValid(Pawn) && (Pawn->IsPlayerControlled() || IsActiveArtisan(Pawn) || IsActivePlayerAlly(Pawn));
}

bool MonsterTargeting::IsLivingOpponent(const APawn* Pawn)
{
    if (!IsValid(Pawn) || !Pawn->HasActorBegunPlay()) return false;
    if (!Pawn->IsPlayerControlled()) return IsActiveArtisan(Pawn) || IsActivePlayerAlly(Pawn);
    if (!Pawn->GetController() || Pawn->GetController()->GetPawn() != Pawn) return false;
    const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
    return !Health || !Health->IsDead();
}

void MonsterTargeting::GatherAreaOpponents(UWorld* World, const FVector& Origin, float Radius, TArray<APawn*>& Out)
{
    // Keep player contacts even when their capsule temporarily uses a different
    // collision profile, while still bounding players to the requested sphere so
    // callers can never hit far-away players when blocked or out of range.
    // Artisans & player allies are ordinary Pawn query bodies.
    Out.Reset();
    if (!World) return;
    const float SearchRadius = FMath::Max(1.f, Radius);
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        if (const auto* PC = It->Get())
        {
            if (APawn* Player = PC->GetPawn())
            {
                const APawn* Body = ContactBody(Player);
                float BodyR = 0.f, BodyHalfH = 0.f;
                if (Body)
                {
                    Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
                }
                const FVector BodyLoc = Body ? Body->GetActorLocation() : Player->GetActorLocation();
                const float HalfAxis = FMath::Max(0.f, BodyHalfH - BodyR);
                const float ClampedZ = FMath::Clamp(float(Origin.Z), float(BodyLoc.Z) - HalfAxis, float(BodyLoc.Z) + HalfAxis);
                const FVector ClosestAxisPt(BodyLoc.X, BodyLoc.Y, ClampedZ);
                if (FVector::DistSquared(Origin, ClosestAxisPt) <= FMath::Square(SearchRadius + BodyR + 25.f))
                {
                    Out.Add(Player);
                }
            }
        }
    }
    TArray<FOverlapResult> Hits;
    World->OverlapMultiByObjectType(Hits, Origin, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
        FCollisionShape::MakeSphere(SearchRadius));
    for (const auto& Hit : Hits)
        if (auto* Pawn = Cast<APawn>(Hit.GetActor()); IsActiveArtisan(Pawn) || IsActivePlayerAlly(Pawn)) Out.AddUnique(Pawn);
}
