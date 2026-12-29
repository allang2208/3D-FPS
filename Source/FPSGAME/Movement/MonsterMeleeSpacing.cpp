#include "../Monsters/MonsterMeleeSpacing.h"
#include "EntityBodyContact.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"

float UEntityContactSubsystem::ClampMonsterStepToPlayers(const ACharacter* Attacker, const FVector& Direction,
    float Distance, float Skin, const AActor* AlreadyHandled, bool GuardFlight, float DeltaZ) const
{
    if (!IsValid(Attacker) || !Attacker->HasAuthority() || Distance<=0.f || GetContactGovernanceScope()<=0)
        return Distance;
    const auto* Self=FindEntity(Attacker);
    UWorld* World=GetWorld();
    if (!Self || !Self->Profile.bEnabled || !World) return Distance;
    const FVector Dir=Direction.GetSafeNormal2D();
    if (Dir.IsNearlyZero()) return Distance;
    const FVector Start=Attacker->GetActorLocation();
    float Allowed=Distance;
    // Bounded by the party size, independent of monster count. No overlaps,
    // visibility queries or extra navmesh requests inside attack substeps.
    for (auto It=World->GetPlayerControllerIterator();It;++It)
    {
        const auto* PC=It->Get();
        const auto* Player=PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
        if (!IsValid(Player) || Player==AlreadyHandled || Player==Attacker) continue;
        const FVector At=Player->GetActorLocation();
        const auto* Cap=Player->GetCapsuleComponent();
        if (!Cap || !Cap->IsQueryCollisionEnabled()) continue;
        const float Radius=Cap->GetScaledCapsuleRadius();
        const float Broad=Self->Profile.BroadphaseRadiusCm+Radius+Skin+Allowed;
        if (FVector::DistSquared2D(Start,At)>FMath::Square(Broad)) continue;
        const auto* Other=FindEntity(Player);
        if (!Other || !Other->Profile.bIsPlayer || !Other->Profile.bEnabled) continue;
        const bool PlayerPassing=Other->bPendingPawnRestore || !Other->PassthroughLeases.IsEmpty();
        if ((!GuardFlight || PlayerPassing) &&
            AreMutuallyPassthroughEntries(Self,Other,World->GetTimeSeconds())) continue;
        const float HH=Cap->GetScaledCapsuleHalfHeight();
        for (const auto& Node:Self->Profile.Nodes)
        {
            if (Start.Z+FMath::Max(0.f,DeltaZ)+Node.TopOffsetCm<At.Z-HH+4. ||
                Start.Z+FMath::Min(0.f,DeltaZ)+Node.BottomOffsetCm>At.Z+HH-4.) continue;
            const FVector To=At-ComputeNodeWorldCenter(Attacker,Node);
            const double Along=FVector::DotProduct(To,Dir);
            if (Along<=0.) continue; // already separating
            const double Width=Radius+Node.RadiusCm+Skin;
            const double LateralSq=FMath::Max(0.,To.SizeSquared2D()-Along*Along);
            if (LateralSq>=Width*Width) continue;
            Allowed=FMath::Min(Allowed,float(FMath::Max(0.,Along-FMath::Sqrt(Width*Width-LateralSq))));
            if (Allowed<=.01f) return 0.f;
        }
    }
    return Allowed;
}

FVector UEntityContactSubsystem::LimitAttackStep(const ACharacter* Attacker, const FVector& Delta, float Skin) const
{
    const float Travel = float(Delta.Size2D());
    if (Travel < .001f) return Delta;
    const float Allowed = ClampMonsterStepToPlayers(Attacker, Delta, Travel, Skin, nullptr, true, float(Delta.Z));
    if (Allowed >= Travel) return Delta;
    const float Fraction = Allowed / Travel;
    return FVector(Delta.X * Fraction, Delta.Y * Fraction, Delta.Z);
}
