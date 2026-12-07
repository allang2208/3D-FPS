#pragma once

#include "CoreMinimal.h"
#include "AI/Navigation/NavigationTypes.h"

class ACharacter;
struct FDevelopmentMonsterEntry;

// Species identity for spawning and restoration. Combat rank comes from the catalog character.
enum class EHillsRaidKind : uint8
{
    Nurse, Fat, Mantis, BlindSupplicant, Mutant3, LanternMiner, PoisonMaggot, Lurker, Slag, SpiralPillar,
    ForemanZombie, WitchRebuilt, FleshHand, HandBrain, VortexCofferM25, BoundCongregate, M10Mawcrawler,
    RootCrownRig, IncineratorBossM66Rig, HeQue,
    SpitterZombie, MinerZombie, FleshHandMinion, ZombieDog, InfectedDog,
    FacelessSecurity, FacelessReceptionist, FacelessResearcher, LivingStaffMale, LivingStaffFemaleA,
    LivingStaffFemaleB, EcologyGardener, CargoPorter, CargoTechnician, BellowSacLobber,
    UnknownMelee10, UnknownMelee20, UnknownMelee30, UnknownGun10, UnknownGun20, UnknownGun30,
    UnknownMagic10, UnknownMagic20, UnknownMagic30, UnknownBow10, UnknownBow20, UnknownBow30, Count
};

namespace HillsRaidRoster
{
    FName SaveName(EHillsRaidKind Kind);
    TOptional<EHillsRaidKind> FromSaveName(FName Name);
    const FDevelopmentMonsterEntry* CatalogEntry(EHillsRaidKind Kind);
    FSoftObjectPath ClassPath(EHillsRaidKind Kind);
    FNavAgentProperties NavAgent(const ACharacter& Defaults, EHillsRaidKind Kind);
}
