#include "ExplosiveWarningSubsystem.h"
#include "BellowSacProjectile.h"
#include "DemolisherBombProjectile.h"
#include "DemolisherMinerZombie.h"
#include "../Weapons/Throwables/XM108FragProjectile.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"

bool UExplosiveWarningSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{ return Type == EWorldType::Game || Type == EWorldType::PIE; }

void UExplosiveWarningSubsystem::Register(ABellowSacProjectile* Projectile)
{
    if (GetWorld()->GetNetMode() == NM_DedicatedServer) return;
    Projectiles.AddUnique(Projectile); UntilRefresh = 0.f;
}
void UExplosiveWarningSubsystem::Unregister(ABellowSacProjectile* Projectile)
{
    Projectiles.Remove(Projectile); UntilRefresh = 0.f;
    if (Projectiles.IsEmpty() && Threats.IsEmpty()) Views.Reset();
}
void UExplosiveWarningSubsystem::RegisterThreat(AActor* ThreatActor)
{
    if (!ThreatActor || GetWorld()->GetNetMode() == NM_DedicatedServer) return;
    Threats.AddUnique(ThreatActor); UntilRefresh = 0.f;
}
void UExplosiveWarningSubsystem::UnregisterThreat(AActor* ThreatActor)
{
    Threats.Remove(ThreatActor); UntilRefresh = 0.f;
    if (Projectiles.IsEmpty() && Threats.IsEmpty()) Views.Reset();
}
const TArray<FExplosiveWarning>& UExplosiveWarningSubsystem::ForPlayer(const APlayerController* Player) const
{
    static const TArray<FExplosiveWarning> Empty;
    const auto* Found = Views.Find(TWeakObjectPtr<const APlayerController>(Player));
    return Found ? *Found : Empty;
}
void UExplosiveWarningSubsystem::Tick(float DeltaTime)
{
    UntilRefresh -= DeltaTime;
    const bool bRefreshSight = UntilRefresh <= 0.f;
    if (bRefreshSight) UntilRefresh = .10f;

    Projectiles.RemoveAll([](const auto& P) { return !P.IsValid(); });
    Threats.RemoveAll([](const auto& T) { return !T.IsValid(); });
    for (auto It = Views.CreateIterator(); It; ++It)
        if (!It.Key().IsValid()) It.RemoveCurrent();

    for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
    {
        auto* PC = It->Get();
        if (!PC || !PC->IsLocalController()) continue;
        auto& Warnings = Views.FindOrAdd(PC);
        APawn* Player = PC->GetPawn();
        if (!Player) { Warnings.Reset(); continue; }

        // Between 10 Hz sightline refreshes, keep countdown progress, remaining seconds, and world positions 120fps-smooth!
        if (!bRefreshSight)
        {
            const FVector PlayerPos = Player->GetActorLocation();
            for (int32 I = Warnings.Num() - 1; I >= 0; --I)
            {
                FExplosiveWarning& W = Warnings[I];
                AActor* Actor = W.ThreatActor.Get();
                if (!Actor) { Warnings.RemoveAtSwap(I); continue; }
                if (const auto* Sac = Cast<ABellowSacProjectile>(Actor))
                {
                    if (Sac->IsSpent()) { Warnings.RemoveAtSwap(I); continue; }
                    W.WorldLocation = Sac->GetActorLocation();
                    W.FuseRemaining = Sac->FuseRemaining();
                    W.FuseProgress = Sac->FuseProgress();
                    W.bArmed = Sac->IsArmed();
                    W.Distance = FVector::Dist(W.WorldLocation, PlayerPos);
                }
                else if (const auto* Bomb = Cast<ADemolisherBombProjectile>(Actor))
                {
                    if (Bomb->IsSpent()) { Warnings.RemoveAtSwap(I); continue; }
                    W.WorldLocation = Bomb->GetActorLocation();
                    W.FuseRemaining = Bomb->FuseRemaining();
                    W.FuseProgress = Bomb->FuseProgress();
                    W.bArmed = Bomb->IsArmed();
                    W.Distance = FVector::Dist(W.WorldLocation, PlayerPos);
                }
                else if (const auto* Frag = Cast<AXM108FragProjectile>(Actor))
                {
                    if (Frag->IsSpent()) { Warnings.RemoveAtSwap(I); continue; }
                    W.WorldLocation = Frag->GetActorLocation();
                    W.FuseRemaining = Frag->FuseRemaining();
                    W.FuseProgress = Frag->FuseProgress();
                    W.bArmed = Frag->IsArmed();
                    W.Distance = FVector::Dist(W.WorldLocation, PlayerPos);
                }
                else if (const auto* Demolisher = Cast<ADemolisherMinerZombie>(Actor))
                {
                    if (!Demolisher->IsSelfDestructCountingDown()) { Warnings.RemoveAtSwap(I); continue; }
                    W.WorldLocation = Demolisher->GetActorLocation() + FVector(0.f, 0.f, 36.f);
                    W.FuseRemaining = Demolisher->SelfDestructRemaining();
                    W.FuseProgress = Demolisher->SelfDestructProgress();
                    W.bArmed = true;
                    W.Distance = FVector::Dist(W.WorldLocation, PlayerPos);
                }
            }
            continue;
        }

        Warnings.Reset();
        for (const auto& Weak : Projectiles)
        {
            auto* Projectile = Weak.Get();
            if (!Projectile || Projectile->IsSpent() ||
                FVector::DistSquared(Player->GetActorLocation(), Projectile->GetActorLocation()) > FMath::Square(750.f)) continue;
            float Distance = 0.f;
            const bool Exposed = Projectile->ExposureTo(Player, Distance);
            if (Distance <= 600.f)
            {
                FExplosiveWarning Entry;
                Entry.ThreatActor = Projectile;
                Entry.Projectile = Projectile;
                Entry.Kind = EExplosiveThreatKind::Sac;
                Entry.WorldLocation = Projectile->GetActorLocation();
                Entry.BlastRadius = Projectile->GetBlastRadius();
                Entry.FuseRemaining = Projectile->FuseRemaining();
                Entry.FuseProgress = Projectile->FuseProgress();
                Entry.Distance = Distance;
                Entry.bArmed = Projectile->IsArmed();
                Entry.bExposed = Exposed;
                Warnings.Add(Entry);
            }
        }

        for (const auto& Weak : Threats)
        {
            AActor* Actor = Weak.Get();
            if (!Actor) continue;
            if (const auto* Bomb = Cast<ADemolisherBombProjectile>(Actor))
            {
                if (Bomb->IsSpent() ||
                    FVector::DistSquared(Player->GetActorLocation(), Bomb->GetActorLocation()) > FMath::Square(1050.f)) continue;
                float Distance = 0.f;
                const bool Exposed = Bomb->ExposureTo(Player, Distance);
                if (Distance <= 900.f)
                {
                    FExplosiveWarning Entry;
                    Entry.ThreatActor = Actor;
                    Entry.Kind = EExplosiveThreatKind::Bomb;
                    Entry.WorldLocation = Bomb->GetActorLocation();
                    Entry.BlastRadius = Bomb->GetBlastRadius();
                    Entry.FuseRemaining = Bomb->FuseRemaining();
                    Entry.FuseProgress = Bomb->FuseProgress();
                    Entry.Distance = Distance;
                    Entry.bArmed = Bomb->IsArmed();
                    Entry.bExposed = Exposed;
                    Warnings.Add(Entry);
                }
            }
            else if (const auto* Frag = Cast<AXM108FragProjectile>(Actor))
            {
                if (Frag->IsSpent() ||
                    FVector::DistSquared(Player->GetActorLocation(), Frag->GetActorLocation()) > FMath::Square(1100.f)) continue;
                float Distance = 0.f;
                const bool Exposed = Frag->ExposureTo(Player, Distance);
                if (Distance <= 950.f)
                {
                    FExplosiveWarning Entry;
                    Entry.ThreatActor = Actor;
                    Entry.Kind = EExplosiveThreatKind::Bomb;
                    Entry.WorldLocation = Frag->GetActorLocation();
                    Entry.BlastRadius = Frag->GetBlastRadius();
                    Entry.FuseRemaining = Frag->FuseRemaining();
                    Entry.FuseProgress = Frag->FuseProgress();
                    Entry.Distance = Distance;
                    Entry.bArmed = Frag->IsArmed();
                    Entry.bExposed = Exposed;
                    Entry.bHighUrgency = Entry.FuseRemaining <= 1.25f;
                    Warnings.Add(Entry);
                }
            }
            else if (const auto* Demolisher = Cast<ADemolisherMinerZombie>(Actor))
            {
                if (!Demolisher->IsSelfDestructCountingDown() ||
                    FVector::DistSquared(Player->GetActorLocation(), Demolisher->GetActorLocation()) > FMath::Square(1250.f)) continue;
                float Distance = 0.f;
                const bool Exposed = Demolisher->SelfDestructExposureTo(Player, Distance);
                if (Distance <= 1100.f)
                {
                    FExplosiveWarning Entry;
                    Entry.ThreatActor = Actor;
                    Entry.Kind = EExplosiveThreatKind::SelfDestruct;
                    Entry.WorldLocation = Demolisher->GetActorLocation() + FVector(0.f, 0.f, 36.f);
                    Entry.BlastRadius = Demolisher->SelfDestructBlastRadius();
                    Entry.FuseRemaining = Demolisher->SelfDestructRemaining();
                    Entry.FuseProgress = Demolisher->SelfDestructProgress();
                    Entry.Distance = Distance;
                    Entry.bArmed = true;
                    Entry.bExposed = Exposed;
                    Entry.bHighUrgency = true;
                    Warnings.Add(Entry);
                }
            }
        }

        Warnings.Sort([](const FExplosiveWarning& A, const FExplosiveWarning& B)
        {
            const bool DA = A.bExposed && A.Distance <= A.BlastRadius;
            const bool DB = B.bExposed && B.Distance <= B.BlastRadius;
            if (DA != DB) return DA;
            const float TA = A.bArmed ? A.FuseRemaining : 10.f;
            const float TB = B.bArmed ? B.FuseRemaining : 10.f;
            return FMath::IsNearlyEqual(TA, TB) ? A.Distance < B.Distance : TA < TB;
        });
    }
}
TStatId UExplosiveWarningSubsystem::GetStatId() const
{ RETURN_QUICK_DECLARE_CYCLE_STAT(UExplosiveWarningSubsystem, STATGROUP_Tickables); }
void UExplosiveWarningSubsystem::Deinitialize()
{ Projectiles.Reset(); Threats.Reset(); Views.Reset(); Super::Deinitialize(); }
