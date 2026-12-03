#include "RedRidgeFireball.h"
#include "FPSFireballProjectile.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/World.h"

void RedRidgeFireball::ExplodeAtDeath(AFPSGAMECharacter& Shooter, const FVector& Location, AActor* Victim)
{
    if (!Shooter.HasAuthority() || !Shooter.IsPlayerControlled()) return;
    auto* Model = ColdSteelAuthority::ForPawn(&Shooter);
    auto* World = Shooter.GetWorld();
    if (!Model || !World) return;

    ColdSteelAuthority::FScope ProfileScope(Model);
    FFireballCast Spell = Model->FireballStats();
    Spell.BlastOriginActor = Victim;
    FActorSpawnParameters Spawn;
    Spawn.Owner = &Shooter;
    Spawn.Instigator = &Shooter;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Burst = World->SpawnActor<AFPSFireballProjectile>(Location, FRotator::ZeroRotator, Spawn))
        Burst->DetonateAtRest(&Shooter, Spell);
}
