#include "HillsRaidRoster.h"
#include "../Development/DevelopmentSpawnComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace HillsRaidRoster
{
    struct FSpecies
    {
        FName SaveId;
        FName CatalogId;
    };

    // Outdoor invasion adapters. HangingBellM09 is a ceiling encounter and cannot enter from these ground portals.
    static const FSpecies Species[] = {
        {TEXT("nurse"), TEXT("NurseZombie")}, {TEXT("fat"), TEXT("FatZombie")},
        {TEXT("mantis_m27"), TEXT("MantisM27")}, {TEXT("blind_supplicant_m07"), TEXT("BlindSupplicantM07")},
        {TEXT("mutant3"), TEXT("Mutant3")}, {TEXT("lantern_miner"), TEXT("LanternMinerZombie")},
        {TEXT("poison_maggot"), TEXT("PoisonMaggot")}, {TEXT("lurker_m08"), TEXT("LurkerM08")},
        {TEXT("hundred_eyed_slag"), TEXT("HundredEyedSlag")}, {TEXT("spiral_pillar_m14"), TEXT("SpiralPillarM14")},
        {TEXT("foreman_zombie"), TEXT("ForemanZombie")}, {TEXT("witch_rebuilt"), TEXT("WitchRebuilt")},
        {TEXT("flesh_hand"), TEXT("FleshHand")}, {TEXT("hand_brain"), TEXT("HandBrain")},
        {TEXT("vortex_coffer_m25"), TEXT("VortexCofferM25")}, {TEXT("bound_congregate"), TEXT("BoundCongregate")},
        {TEXT("m10_mawcrawler"), TEXT("M10Mawcrawler")}, {TEXT("root_crown"), TEXT("RootCrownRig")},
        {TEXT("m66_incinerator"), TEXT("IncineratorBossM66Rig")}, {TEXT("he_que"), TEXT("HeQue")},
        {TEXT("spitter_zombie"), TEXT("SpitterZombie")}, {TEXT("miner_zombie"), TEXT("MinerZombie")},
        {TEXT("flesh_hand_minion"), TEXT("FleshHandMinion")},
        {TEXT("zombie_dog"), TEXT("ZombieDog")}, {TEXT("infected_dog"), TEXT("InfectedDog")},
        {TEXT("faceless_security"), TEXT("FacelessSecurity")}, {TEXT("faceless_receptionist"), TEXT("FacelessReceptionist")},
        {TEXT("faceless_researcher"), TEXT("FacelessResearcher")}, {TEXT("living_staff_male"), TEXT("LivingStaffMale")},
        {TEXT("living_staff_female_a"), TEXT("LivingStaffFemaleA")}, {TEXT("living_staff_female_b"), TEXT("LivingStaffFemaleB")},
        {TEXT("ecology_gardener"), TEXT("EcologyGardener")}, {TEXT("cargo_porter"), TEXT("CargoPorter")},
        {TEXT("cargo_technician"), TEXT("CargoTechnician")}, {TEXT("bellow_sac_lobber"), TEXT("BellowSacLobber")},
        {TEXT("unknown_melee_10"), TEXT("UnknownMelee10")}, {TEXT("unknown_melee_20"), TEXT("UnknownMelee20")},
        {TEXT("unknown_melee_30"), TEXT("UnknownMelee30")}, {TEXT("unknown_gun_10"), TEXT("UnknownGun10")},
        {TEXT("unknown_gun_20"), TEXT("UnknownGun20")}, {TEXT("unknown_gun_30"), TEXT("UnknownGun30")},
        {TEXT("unknown_magic_10"), TEXT("UnknownMagic10")}, {TEXT("unknown_magic_20"), TEXT("UnknownMagic20")},
        {TEXT("unknown_magic_30"), TEXT("UnknownMagic30")}, {TEXT("unknown_bow_10"), TEXT("UnknownBow10")},
        {TEXT("unknown_bow_20"), TEXT("UnknownBow20")}, {TEXT("unknown_bow_30"), TEXT("UnknownBow30")}
    };
    static_assert(UE_ARRAY_COUNT(Species) == int32(EHillsRaidKind::Count));

    FName SaveName(EHillsRaidKind Kind)
    {
        const int32 Index = int32(Kind);
        return Index < UE_ARRAY_COUNT(Species) ? Species[Index].SaveId : NAME_None;
    }

    TOptional<EHillsRaidKind> FromSaveName(FName Name)
    {
        for (int32 Index = 0; Index < UE_ARRAY_COUNT(Species); ++Index)
            if (Species[Index].SaveId == Name) return static_cast<EHillsRaidKind>(Index);
        return {};
    }

    const FDevelopmentMonsterEntry* CatalogEntry(EHillsRaidKind Kind)
    {
        const int32 Index = int32(Kind);
        if (Index >= UE_ARRAY_COUNT(Species)) return nullptr;
        const FName CatalogId = Species[Index].CatalogId;
        const auto& Catalog = GetDefault<UDevelopmentSpawnComponent>()->GetMonsters();
        return Catalog.FindByPredicate([CatalogId](const FDevelopmentMonsterEntry& E){ return E.Id == CatalogId; });
    }

    FSoftObjectPath ClassPath(EHillsRaidKind Kind)
    {
        const auto* Entry = CatalogEntry(Kind);
        return Entry ? Entry->CharacterClass.ToSoftObjectPath() : FSoftObjectPath();
    }

    FNavAgentProperties NavAgent(const ACharacter& Defaults, EHillsRaidKind Kind)
    {
        FNavAgentProperties Agent = Defaults.GetNavAgentPropertiesRef();
        if (Kind == EHillsRaidKind::Fat)
        {
            Agent.AgentRadius = 62.f;
            Agent.AgentHeight = 204.f;
        }
        else if (Kind == EHillsRaidKind::ForemanZombie)
        {
            // The foreman's 40 x 236 cm body cannot use its miner parent's 34 x 184 profile.
            Agent.AgentRadius = 50.f;
            Agent.AgentHeight = 312.f;
        }
        else if (Kind == EHillsRaidKind::VortexCofferM25 || Kind == EHillsRaidKind::BoundCongregate ||
            Kind == EHillsRaidKind::M10Mawcrawler || Kind == EHillsRaidKind::RootCrownRig ||
            Kind == EHillsRaidKind::IncineratorBossM66Rig || Kind == EHillsRaidKind::HeQue)
        {
            // The existing M10 profile fits all six giant bodies. Birth overlap still uses each real capsule.
            Agent.AgentRadius = 225.f;
            Agent.AgentHeight = 450.f;
        }
        else if (Defaults.GetCharacterMovement()->ShouldUpdateNavAgentWithOwnersCollision())
        {
            Agent.AgentRadius = Defaults.GetCapsuleComponent()->GetScaledCapsuleRadius();
            Agent.AgentHeight = Defaults.GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 2.f;
        }
        // Several families specify their own clearance (including M14's 125 x 300 and M31's 50 x 312).
        return Agent;
    }
}
