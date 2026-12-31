#include "EntityBodyContact.h"

#include "../FPSGAMECharacter.h"
#include "../Monsters/AbyssalChoirMatriarch.h"
#include "../Monsters/AshenHornbearerLord.h"
#include "../Monsters/BelltailSerpentLord.h"
#include "../Monsters/BriarHoodShotgunMonster.h"
#include "../Monsters/CrimsonAntlerMoth.h"
#include "../Monsters/SteleCantorLord.h"
#include "../Monsters/PriestessGuardLord.h"
#include "../Monsters/BellowSacLobber.h"
#include "../Monsters/BlueCrystalOreSpider.h"
#include "../Monsters/BlueCrystalSeveredHand.h"
#include "../Monsters/BoundCongregate.h"
#include "../Monsters/ChestSerpentElite.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/ForestWolfMonster.h"
#include "../Monsters/GrizzlyBearMonster.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/HangingBellM09.h"
#include "../Monsters/HeQueMonster.h"
#include "../Monsters/LurkerM08Monster.h"
#include "../Monsters/M10Mawcrawler.h"
#include "../Monsters/MinerZombie.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterMeleeSpacing.h"
#include "../Monsters/NurseZombie.h"
#include "../Monsters/RootCrownRigPreview.h"
#include "../Monsters/SpiralPillarM14.h"
#include "../Monsters/VortexCofferM25.h"
#include "../Monsters/WildlifeAnimal.h"
#include "../Monsters/WolfMonster.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Movement/StableRidingHorse.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "UObject/UObjectGlobals.h"

namespace EntityContactTuning
{
    // 0 = disabled, 1 = Phase 1 pilots only, 2 = full Phase 2+3 rollout across ALL 50+ monsters (default)
    static TAutoConsoleVariable<int32> CVarBodyContactScope(
        TEXT("fps.Combat.BodyContactScope"), 2,
        TEXT("Player-Monster anti-clipping body contact governance scope: 0=Off, 1=Phase1Pilots, 2=AllMonsters (default)."),
        ECVF_Default);

    // Non-shipping live debug visualization: 0=Off, 1=Draw envelopes (green), HeadCamShields (yellow), leases/wall-pin (cyan)
    static TAutoConsoleVariable<int32> CVarBodyContactDebug(
        TEXT("fps.Combat.BodyContactDebug"), 0,
        TEXT("Live debug visualization for UEntityContactSubsystem: 0=Off, 1=Envelopes+CamShields+Leases."),
        ECVF_Default);

    // Distance beyond exact envelope touch where inward velocity smoothly damps into tangential glide.
    constexpr float ApproachCushionCm          = 10.f;
    // Small skin margin preventing floating-point boundary chatter.
    constexpr float ContactSkinCm              = 2.f;
    // Bounded smooth separation speeds (cm/s) — eliminates teleport popping & net rubber-banding.
    constexpr float MaxPlayerSeparationSpeed   = 320.f;
    constexpr float MaxMonsterSeparationSpeed  = 280.f;
    constexpr float MaxMonsterCrowdSpeed       = 135.f;
    constexpr float MaxTeammateSeparationSpeed = 140.f;
    // Per-step hard cap (cm) so long frames or replay bursts never snap violently.
    constexpr float MaxSingleStepNudgeCm       = 12.f;
    // Broadphase cutoff distance (cm) for entity pair checks.
    constexpr float BroadphaseMaxDistCm        = 600.f;
    // Narrow corridor anti-softlock: seconds pinned before tangential escape boost kicks in.
    constexpr float SoftlockPinSeconds         = 0.35f;
    // Maximum wait before force-restoring deferred ECC_Pawn collision after a passthrough lease ends.
    constexpr float MaxDeferredRestoreWaitSec  = 0.90f;
}

namespace
{
bool IsContactEntityAlive(const ACharacter* Char)
{
    if (!IsValid(Char)) return false;
    if (const auto* Horse = Cast<AStableRidingHorse>(Char))
    {
        return !Horse->IsMarketShowcase() && !Horse->IsRetreating() && Horse->Visit() == EStableHorseVisit::Present;
    }
    if (const auto* Combat = Char->FindComponentByClass<UMonsterCombatComponent>())
    {
        return !Combat->IsDead();
    }
    if (const auto* Health = Char->FindComponentByClass<UFPSCombatHealthComponent>())
    {
        return !Health->IsDead();
    }
    return true;
}
}

void FEntityBodyProfile::RecomputeBroadphase()
{
    float MaxReach = 40.f;
    for (const FEntityEnvelopeNode& Node : Nodes)
    {
        const float Dist = FMath::Sqrt(Node.ForwardOffsetCm * Node.ForwardOffsetCm
            + Node.LateralOffsetCm * Node.LateralOffsetCm) + Node.RadiusCm;
        MaxReach = FMath::Max(MaxReach, Dist);
    }
    BroadphaseRadiusCm = MaxReach;
}

int32 UEntityContactSubsystem::GetContactGovernanceScope()
{
    return FMath::Clamp(EntityContactTuning::CVarBodyContactScope.GetValueOnAnyThread(), 0, 2);
}

bool UEntityContactSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
    const UWorld* World = Cast<UWorld>(Outer);
    return World && World->IsGameWorld();
}

void UEntityContactSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Entities.Reserve(48);
    EntityIndexMap.Reserve(64);
    LastPrunedFrame = MAX_uint64;
    LastDebugDrawFrame = MAX_uint64;
}

void UEntityContactSubsystem::Deinitialize()
{
    for (FRegisteredContactEntity& Entry : Entities)
    {
        DestroyCameraShields(Entry);
    }
    Entities.Reset();
    EntityIndexMap.Reset();
    Super::Deinitialize();
}

void UEntityContactSubsystem::ApplyLayer1CapsuleDiscipline(ACharacter* Character)
{
    if (!IsValid(Character)) return;
    if (UCapsuleComponent* Cap = Character->GetCapsuleComponent())
    {
        // Never allow players or monsters to step up / stand on top of another living character's capsule!
        Cap->CanCharacterStepUpOn = ECB_No;
    }
    if (UCharacterMovementComponent* Move = Character->GetCharacterMovement())
    {
        // Disable UE's uncontrolled physics-interaction impulses on pawn contact; Layer 2 owns clean separation.
        Move->bEnablePhysicsInteraction = false;
    }
}

FEntityBodyProfile UEntityContactSubsystem::BuildDefaultProfile(const ACharacter* Character)
{
    FEntityBodyProfile Profile;
    const int32 Scope = GetContactGovernanceScope();
    if (!IsValid(Character) || Scope <= 0) return Profile;

    const UCapsuleComponent* Cap = Character->GetCapsuleComponent();
    const float RootR  = Cap ? Cap->GetScaledCapsuleRadius()     : 34.f;
    const float RootHH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 90.f;

    // 1) Player character
    if (Character->IsA<AFPSGAMECharacter>())
    {
        Profile.bEnabled = true;
        Profile.bIsPlayer = true;
        Profile.bHasCameraShield = false;
        Profile.Weight = EEntityContactWeight::Player;
        Profile.Nodes.Add({ 0.f, 0.f, FMath::Max(38.f, RootR), -RootHH, RootHH });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 1B) Mounted / Stable Riding Horse (owns bespoke Neck/HeadCameraCollision already; registers 3-bead Heavy hull so
    //     monsters & unmounted players glide cleanly around the horse's barrel instead of clipping through flanks!)
    if (const auto* Horse = Cast<AStableRidingHorse>(Character))
    {
        if (Horse->IsMarketShowcase()) return Profile;
        Profile.bEnabled = true;
        Profile.bIsPlayer = false;
        Profile.bHasCameraShield = false; // Horse already owns bone-fitted NeckCameraCollision/HeadCameraCollision
        Profile.Weight = EEntityContactWeight::Heavy;
        Profile.Nodes.Add({ +56.f, 0.f, 36.f, -RootHH, +76.f });
        Profile.Nodes.Add({   0.f, 0.f, FMath::Max(42.f, RootR), -RootHH, +80.f });
        Profile.Nodes.Add({ -54.f, 0.f, 36.f, -RootHH, +72.f });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // Guard: keep the humanoid navigation capsule slim. Armor participates in player separation
    // and camera blocking, while the long pole is exclusively a timed damage volume.
    if (Scope >= 2 && Character->IsA<APriestessGuardLord>())
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Heavy;
        Profile.Nodes.Add({ 0.f, 0.f, FMath::Max(RootR, 40.f), -RootHH, RootHH });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 2) Family 2A: Quadruped Canines (ForestWolf, legacy Wolf, InfectedDog) & BellowSacLobber
    if (Character->IsA<ABellowSacLobber>())
    {
        if (Scope < 2) return Profile;
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Heavy;
        Profile.Nodes.Add({ +46.f, 0.f, 44.f, -RootHH, +72.f });
        Profile.Nodes.Add({   0.f, 0.f, 46.f, -RootHH, +72.f });
        Profile.Nodes.Add({ -44.f, 0.f, 42.f, -RootHH, +66.f });
        Profile.RecomputeBroadphase();
        return Profile;
    }
    if (Character->IsA<ALurkerM08Monster>())
    {
        if (Scope < 2) return Profile;
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Normal;
        Profile.Nodes.Add({ +30.f, 0.f, 56.f, -RootHH, RootHH });
        Profile.Nodes.Add({ -30.f, 0.f, 52.f, -RootHH, RootHH });
        Profile.RecomputeBroadphase();
        return Profile;
    }
    if (Character->IsA<AGrizzlyBearMonster>())
    {
        // Physical snout clearance is distinct from the bear's longer approach brake.
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Heavy;
        Profile.Nodes.Add({GrizzlyTuning::BodyOffset,0.f,GrizzlyTuning::SnoutRadius,-RootHH,150.f});
        Profile.Nodes.Add({0.f,0.f,124.f,-RootHH,139.f});
        Profile.Nodes.Add({-138.f,0.f,100.f,-RootHH,110.f});
        Profile.RecomputeBroadphase();
        return Profile;
    }
    if (Character->IsA<AForestWolfMonster>() || (Scope >= 2 && Character->IsA<AWolfMonster>()))
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Normal;
        // 3-bead longitudinal envelope covering forebody/chest/snout, mid-barrel, and hindquarters
        // while keeping the slim 34 cm root capsule untouched for doorways, stairs & NavMesh!
        Profile.Nodes.Add({ MonsterMeleeSpacing::CanineFront-36.f, 0.f, 36.f, -RootHH, +58.f });
        Profile.Nodes.Add({   0.f, 0.f, 35.f, -RootHH, +52.f });
        Profile.Nodes.Add({ -42.f, 0.f, 34.f, -RootHH, +48.f });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 3) Family 2B: Giant Quadruped Boss (AshenHornbearerLord) & Colossal Monolith Lord (SteleCantorLord)
    if (Character->IsA<AAshenHornbearerLord>())
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Immovable;
        Profile.Nodes.Add({ +68.f, 0.f, 64.f, -RootHH, +145.f });
        Profile.Nodes.Add({   0.f, 0.f, 68.f, -RootHH, +135.f });
        Profile.Nodes.Add({ -66.f, 0.f, 60.f, -RootHH, +125.f });
        Profile.RecomputeBroadphase();
        return Profile;
    }
    if (Character->IsA<ASteleCantorLord>())
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Immovable;
        // Decoupled 2-bead monolith hull covering the 340 cm veiled marble torso & flared ribcage
        // while keeping the slim 46x124 cm NavMesh root capsule unobstructed in HedgeMaze corridors!
        Profile.Nodes.Add({  +8.f, 0.f, 58.f, -RootHH, +185.f });
        Profile.Nodes.Add({ +32.f, 0.f, 44.f, -RootHH + 40.f, +175.f });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 3B) Hovering Giant Winged Moth Elite (CrimsonAntlerMoth R8 3x scale: 62x148 capsule + 3-bead giant thorax/wing-shoulder hull + 3x bone HeadCamShield)
    if (Scope >= 2 && Character->IsA<ACrimsonAntlerMoth>())
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Heavy;
        Profile.Nodes.Add({ +18.f,   0.f, 92.f, -RootHH, +165.f });
        Profile.Nodes.Add({ -18.f, -86.f, 68.f, -90.f,   +160.f });
        Profile.Nodes.Add({ -18.f, +86.f, 68.f, -90.f,   +160.f });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 4) Family 2C: Arachnids & Coiled Serpents (BlueCrystalOreSpider, ChestSerpentElite)
    if (Scope >= 2 && Character->IsA<ABlueCrystalOreSpider>())
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Heavy;
        Profile.Nodes.Add({ +42.f, 0.f, 54.f, -RootHH, RootHH });
        Profile.Nodes.Add({   0.f, 0.f, 62.f, -RootHH, RootHH });
        Profile.Nodes.Add({ -42.f, 0.f, 50.f, -RootHH, RootHH });
        Profile.RecomputeBroadphase();
        return Profile;
    }
    if (Scope >= 2 && Character->IsA<AChestSerpentElite>())
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        Profile.Weight = EEntityContactWeight::Heavy;
        Profile.Nodes.Add({ +42.f, 0.f, 56.f, -RootHH, RootHH });
        Profile.Nodes.Add({ -22.f, 0.f, 60.f, -RootHH, RootHH });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 5) Family 1A: MinerZombie family (slim R=29 cm root capsule -> realistic torso/pickaxe envelope)
    if (Character->IsA<AMinerZombie>())
    {
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        const bool bHeavyMiner = Character->ActorHasTag(TEXT("SupportBeamBrute"))
            || Character->ActorHasTag(TEXT("ForemanZombie"))
            || Character->ActorHasTag(TEXT("CrystalCorruptedMiner"))
            || RootR >= 40.f;
        Profile.Weight = bHeavyMiner ? EEntityContactWeight::Heavy : EEntityContactWeight::Normal;
        const float EnvR = FMath::Max(46.f, RootR + 14.f);
        Profile.Nodes.Add({ +10.f, 0.f, EnvR, -RootHH, RootHH });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // Stolen Choir. The rigid leaves are overhead; only the tail occupies the floor behind the caster.
    if (Character->ActorHasTag(TEXT("DarkHighPriest")))
    {
        Profile.bEnabled=true;
        Profile.bHasCameraShield=true;
        Profile.Weight=EEntityContactWeight::Heavy;
        Profile.Nodes.Add({4.f,0.f,72.f,-RootHH,RootHH});
        Profile.Nodes.Add({-48.f,-71.f,40.f,48.f,211.f});
        Profile.Nodes.Add({-48.f,71.f,40.f,48.f,211.f});
        Profile.Nodes.Add({-66.f,0.f,49.f,-RootHH,-68.f});
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 6) Family 1B: NurseZombie & all humanoid subclasses (M-01 staff, FatZombie, Witch, Mutant3, Mantis, Mimic, BlindSupplicant, ShadowWidow)
    if (Character->IsA<ANurseZombie>())
    {
        if (Scope < 2 && Character->ActorHasTag(TEXT("ShadowWidow"))) return Profile;
        Profile.bEnabled = true;
        Profile.bHasCameraShield = true;
        const bool bHeavyHumanoid = Character->ActorHasTag(TEXT("ShadowWidow"))
            || Character->ActorHasTag(TEXT("FatZombie"))
            || RootR >= 44.f;
        Profile.Weight = bHeavyHumanoid ? EEntityContactWeight::Heavy : EEntityContactWeight::Normal;
        const float EnvR = FMath::Max(46.f, RootR + 12.f);
        Profile.Nodes.Add({ +10.f, 0.f, EnvR, -RootHH, RootHH });
        Profile.RecomputeBroadphase();
        return Profile;
    }

    // 7) Full Phase 2 Rollout (Scope >= 2): Small agile creatures, Wildlife, Mid-Lords & Colossal Bosses!
    if (Scope >= 2)
    {
        // A narrow pathing capsule with a raised bowl and trailing skirt. Keep empty
        // space below the bowl clear for leg-height movement and camera queries.
        if (Character->ActorHasTag(TEXT("DrownedNun")))
        {
            Profile.bEnabled = true;
            Profile.bHasCameraShield = true;
            Profile.Weight = EEntityContactWeight::Heavy;
            Profile.Nodes.Add({ 0.f, 0.f, 39.f, -RootHH, RootHH });
            Profile.Nodes.Add({ 37.f, 0.f, 23.f, -11.f, 65.f });
            Profile.Nodes.Add({ -23.f, 0.f, 35.f, -RootHH, -23.f });
            Profile.RecomputeBroadphase();
            return Profile;
        }

        // Wildlife: large deer/boar get clean soft body envelopes; tiny crows/foxes stay non-tripping.
        if (Character->IsA<AColdSteelAnimal>())
        {
            if (RootR < 36.f) return Profile;
            Profile.bEnabled = true;
            Profile.bHasCameraShield = true;
            Profile.Weight = EEntityContactWeight::Normal;
            Profile.Nodes.Add({ +28.f, 0.f, RootR, -RootHH, RootHH });
            Profile.Nodes.Add({ -28.f, 0.f, FMath::Max(28.f, RootR - 4.f), -RootHH, RootHH });
            Profile.RecomputeBroadphase();
            return Profile;
        }

        // Small low minions (FleshHandMinion / BlueCrystalSeveredHand): Light weight so player glides cleanly past without stepping inside!
        if (const auto* FH = Cast<AFleshHandMonster>(Character); FH && FH->bMinion)
        {
            Profile.bEnabled = true;
            Profile.bHasCameraShield = false;
            Profile.Weight = EEntityContactWeight::Light;
            Profile.Nodes.Add({ 0.f, 0.f, FMath::Max(32.f, RootR + 6.f), -RootHH, RootHH });
            Profile.RecomputeBroadphase();
            return Profile;
        }
        if (Character->IsA<ABlueCrystalSeveredHand>())
        {
            Profile.bEnabled = true;
            Profile.bHasCameraShield = true;
            Profile.Weight = EEntityContactWeight::Light;
            Profile.Nodes.Add({ 0.f, 0.f, FMath::Max(28.f, RootR + 8.f), -RootHH, RootHH });
            Profile.RecomputeBroadphase();
            return Profile;
        }

        // Ceiling-suspended HangingBellM09: vertical Z check naturally exempts grounded players underneath.
        if (Character->IsA<AHangingBellM09>())
        {
            Profile.bEnabled = true;
            Profile.bHasCameraShield = true;
            Profile.Weight = EEntityContactWeight::Immovable;
            Profile.Nodes.Add({ 0.f, 0.f, RootR + 6.f, -RootHH, RootHH });
            Profile.RecomputeBroadphase();
            return Profile;
        }

        // Colossal Room Bosses (RootR >= 165 cm: BoundCongregate, M10Mawcrawler, HeQue, VortexCoffer, AbyssalChoir, RootCrown):
        // Tight +4 cm skin so their huge capsules never over-inflate past existing melee triggers!
        if (RootR >= 165.f
            || Character->IsA<ABoundCongregate>()
            || Character->IsA<AM10Mawcrawler>()
            || Character->IsA<AHeQueMonster>()
            || Character->IsA<AVortexCofferM25>()
            || Character->IsA<AAbyssalChoirMatriarch>()
            || Character->IsA<ARootCrownRigPreview>())
        {
            Profile.bEnabled = true;
            Profile.bHasCameraShield = true;
            Profile.Weight = EEntityContactWeight::Immovable;
            Profile.Nodes.Add({ 0.f, 0.f, RootR + 4.f, -RootHH, RootHH });
            Profile.RecomputeBroadphase();
            return Profile;
        }

        if (Character->IsA<ABriarHoodShotgunMonster>())
        {
            Profile.bEnabled = true;
            Profile.bHasCameraShield = true;
            Profile.Weight = EEntityContactWeight::Heavy;
            Profile.Nodes.Add({ +8.f, 0.f, 46.f, -RootHH, RootHH });
            Profile.RecomputeBroadphase();
            return Profile;
        }

        // All remaining monsters with UMonsterCombatComponent (BlueCrystalKnight, Loadbearer, SymbioticHeart,
        // GantryWinchJuggernaut, MagicCrystalConstruct, Obelisk, RootseerLord, SpiralPillarM14, M66Incinerator,
        // LanternHusk, CandleHusk, BriarHood, NightWarden, UnknownHumanoid, ScorchedFireMage,
        // HandBrain, PoisonMaggot, HundredEyedSlag, FleshHand Giant, ChainWatcher, etc.)
        if (Character->FindComponentByClass<UMonsterCombatComponent>() != nullptr)
        {
            Profile.bEnabled = true;
            Profile.bHasCameraShield = true;
            if (RootR >= 70.f)
            {
                Profile.Weight = EEntityContactWeight::Immovable;
                Profile.Nodes.Add({ 0.f, 0.f, RootR + 8.f, -RootHH, RootHH });
            }
            else if (RootR >= 44.f)
            {
                Profile.Weight = EEntityContactWeight::Heavy;
                Profile.Nodes.Add({ +8.f, 0.f, RootR + 12.f, -RootHH, RootHH });
            }
            else
            {
                Profile.Weight = EEntityContactWeight::Normal;
                Profile.Nodes.Add({ +8.f, 0.f, FMath::Max(44.f, RootR + 10.f), -RootHH, RootHH });
            }
            Profile.RecomputeBroadphase();
        }
    }
    return Profile;
}

FRegisteredContactEntity* UEntityContactSubsystem::FindEntity(const AActor* Actor)
{
    if (!Actor) return nullptr;
    if (const int32* Idx = EntityIndexMap.Find(Actor))
    {
        if (Entities.IsValidIndex(*Idx) && Entities[*Idx].RawActorKey == Actor)
        {
            return &Entities[*Idx];
        }
    }
    return nullptr;
}

const FRegisteredContactEntity* UEntityContactSubsystem::FindEntity(const AActor* Actor) const
{
    if (!Actor) return nullptr;
    if (const int32* Idx = EntityIndexMap.Find(Actor))
    {
        if (Entities.IsValidIndex(*Idx) && Entities[*Idx].RawActorKey == Actor)
        {
            return &Entities[*Idx];
        }
    }
    return nullptr;
}

void UEntityContactSubsystem::RemoveEntityAtSwap(int32 Index)
{
    if (!Entities.IsValidIndex(Index)) return;
    DestroyCameraShields(Entities[Index]);
    Entities[Index].PassthroughLeases.Reset();
    Entities[Index].bPendingPawnRestore = false;
    if (Entities[Index].RawActorKey)
    {
        EntityIndexMap.Remove(Entities[Index].RawActorKey);
    }
    Entities.RemoveAtSwap(Index);
    if (Entities.IsValidIndex(Index) && Entities[Index].RawActorKey)
    {
        EntityIndexMap.Add(Entities[Index].RawActorKey, Index);
    }
}

void UEntityContactSubsystem::RegisterEntity(ACharacter* Character, const FEntityBodyProfile& Profile)
{
    if (!IsValid(Character)) return;
    ApplyLayer1CapsuleDiscipline(Character);
    if (!Profile.bEnabled || Profile.Nodes.IsEmpty()) return;

    FRegisteredContactEntity* Existing = FindEntity(Character);
    if (!Existing)
    {
        const int32 NewIdx = Entities.Num();
        FRegisteredContactEntity& Added = Entities.AddDefaulted_GetRef();
        Added.Character = Character;
        Added.RawActorKey = Character;
        EntityIndexMap.Add(Character, NewIdx);
        Existing = &Added;
    }
    Existing->Profile = Profile;
    Existing->Profile.RecomputeBroadphase();
    if (const UCapsuleComponent* Cap = Character->GetCapsuleComponent())
    {
        if (!Existing->bHasSavedPawnResponse)
        {
            Existing->SavedPawnResponse = Cap->GetCollisionResponseToChannel(ECC_Pawn);
            Existing->bHasSavedPawnResponse = true;
        }
    }
    EnsureCameraShields(*Existing);
}

void UEntityContactSubsystem::UnregisterEntity(ACharacter* Character)
{
    if (!Character) return;
    if (const int32* Idx = EntityIndexMap.Find(Character))
    {
        const int32 FoundIdx = *Idx;
        if (Entities.IsValidIndex(FoundIdx) && Entities[FoundIdx].RawActorKey == Character)
        {
            RemoveEntityAtSwap(FoundIdx);
            return;
        }
        EntityIndexMap.Remove(Character);
    }
    for (int32 I = Entities.Num() - 1; I >= 0; --I)
    {
        if (!Entities[I].Character.IsValid() || Entities[I].Character.Get() == Character)
        {
            RemoveEntityAtSwap(I);
        }
    }
}

bool UEntityContactSubsystem::IsEntityRegistered(const AActor* Actor) const
{
    const FRegisteredContactEntity* Entry = FindEntity(Actor);
    return Entry && Entry->Profile.bEnabled && IsContactEntityAlive(Entry->Character.Get());
}

void UEntityContactSubsystem::PruneDeadOrInvalidEntities()
{
    if (LastPrunedFrame == GFrameCounter) return;
    LastPrunedFrame = GFrameCounter;
    for (int32 I = Entities.Num() - 1; I >= 0; --I)
    {
        const ACharacter* Char = Entities[I].Character.Get();
        if (!IsValid(Char) || !IsContactEntityAlive(Char))
        {
            RemoveEntityAtSwap(I);
        }
    }
}

bool UEntityContactSubsystem::HasActiveCameraShield(const AActor* Actor) const
{
    const FRegisteredContactEntity* Entry = FindEntity(Actor);
    if (!Entry || !Entry->Profile.bEnabled || !Entry->Profile.bHasCameraShield || Entry->CameraShields.IsEmpty())
        return false;
    const ACharacter* Char = Entry->Character.Get();
    if (!IsContactEntityAlive(Char)) return false;
    const UCapsuleComponent* Cap = Char->GetCapsuleComponent();
    return Cap && Cap->GetCollisionEnabled() != ECollisionEnabled::NoCollision;
}

void UEntityContactSubsystem::EnsureCameraShields(FRegisteredContactEntity& Entry)
{
    ACharacter* Char = Entry.Character.Get();
    if (!IsValid(Char) || !Entry.Profile.bHasCameraShield) return;

    // Dedicated servers (including PIE dedicated-server instances) never render a 1P camera -> zero shield cost!
    const UWorld* World = GetWorld();
    const bool bDedicated = IsRunningDedicatedServer()
        || (World && World->GetNetMode() == NM_DedicatedServer)
        || (World && World->GetGameInstance() && World->GetGameInstance()->IsDedicatedServerInstance());
    if (bDedicated)
    {
        return;
    }
    if (Entry.bBoneShieldsResolved) return;

    USceneComponent* RootCap = Char->GetCapsuleComponent();
    if (!RootCap) return;

    // Dimensions here are world centimetres. Follow the socket's location
    // and rotation, but never its import or animated scale (e.g. 100x Head).
    auto MakeShieldCapsule = [&](const FName Name, USceneComponent* Parent, FName SocketName,
        float Radius, float HalfHeight, const FVector& RelLoc)
    {
        // A component name is unique within the actor, even across component classes.
        // Never let a transient shield replace an unrelated subobject or a retired shield.
        const FName FreeName = StaticFindObjectFast(UObject::StaticClass(), Char, Name)
            ? MakeUniqueObjectName(Char, UCapsuleComponent::StaticClass(), Name) : Name;
        UCapsuleComponent* Shield = NewObject<UCapsuleComponent>(Char, FreeName, RF_Transient);
        if (!Shield) return;
        Shield->SetUsingAbsoluteScale(true);
        Radius=FMath::Max(6.f,Radius);
        Shield->InitCapsuleSize(Radius, FMath::Max(Radius, HalfHeight));
        Shield->SetCollisionObjectType(ECC_WorldDynamic);
        Shield->ComponentTags.AddUnique(TEXT("MonsterCameraGuard"));
        Shield->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        // STRICT contract: ONLY block ECC_Camera! Never touch ECC_Visibility (bullets/weakpoints) or ECC_Pawn!
        Shield->SetCollisionResponseToAllChannels(ECR_Ignore);
        Shield->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
        Shield->SetCanEverAffectNavigation(false);
        Shield->SetGenerateOverlapEvents(false);
        Shield->CanCharacterStepUpOn = ECB_No;
        Shield->bApplyImpulseOnDamage = false;
        Shield->SetHiddenInGame(true);
        Shield->SetupAttachment(Parent, SocketName);
        Shield->SetRelativeLocation(RelLoc);
        Shield->RegisterComponent();
        Entry.CameraShields.Add(Shield);
    };

    // 1) Body-envelope camera capsules derived directly from the entity's anatomical nodes.
    if (Entry.CameraShields.IsEmpty())
    for (int32 Idx = 0; Idx < Entry.Profile.Nodes.Num(); ++Idx)
    {
        const FEntityEnvelopeNode& Node = Entry.Profile.Nodes[Idx];
        const float CamR  = FMath::Max(12.f, Node.RadiusCm - 4.f);
        const float CamHH = FMath::Max(CamR, (Node.TopOffsetCm - Node.BottomOffsetCm) * 0.5f);
        const float MidZ  = (Node.TopOffsetCm + Node.BottomOffsetCm) * 0.5f;
        const FName ShieldName(*FString::Printf(TEXT("BodyCamShield_%d"), Idx));
        const FVector Offset(Node.ForwardOffsetCm, Node.LateralOffsetCm, MidZ);
        MakeShieldCapsule(ShieldName, RootCap, NAME_None, CamR, CamHH,
            Offset * FTransform::GetSafeScaleReciprocal(RootCap->GetComponentScale()));
    }

    // 2) For elongated quadrupeds (ForestWolf/Wolf/InfectedDog / AshenHornbearer), attach bone-centered spheres onto
    //    animated head/neck/snout bones (rotation-axis-invariant across Rigify/UE skeletons!).
    if (USkeletalMeshComponent* Mesh = Char->GetMesh(); Mesh && Mesh->GetSkeletalMeshAsset())
    {
        Entry.bBoneShieldsResolved=true;
        auto AttachFirst=[&](FName Name,TArrayView<const FName> Candidates,float WorldRadius)
        {
            for (FName Bone:Candidates)
            {
                if (Mesh->GetBoneIndex(Bone)==INDEX_NONE) continue;
                MakeShieldCapsule(Name,Mesh,Bone,WorldRadius,WorldRadius,FVector::ZeroVector);
                break;
            }
        };
        // Species-specific sizes below are authored in mesh space. Bake only
        // the character's intentional visual scale once, before socket attachment.
        const float VisualScale=float(Mesh->GetComponentTransform().GetMinimumAxisScale());
        auto AttachSized=[&](FName Name,FName Bone,float Radius,float HalfHeight)
        {
            MakeShieldCapsule(Name,Mesh,Bone,Radius*VisualScale,HalfHeight*VisualScale,FVector::ZeroVector);
        };
        const bool bIsCanine = Char->IsA<AWolfMonster>() && !Char->IsA<ALurkerM08Monster>() && !Char->IsA<ABellowSacLobber>();
        const bool bIsAshen  = Char->IsA<AAshenHornbearerLord>();
        if (bIsCanine)
        {
            static const FName Heads[]={TEXT("head"),TEXT("Wolf_-Head")};
            static const FName Necks[]={TEXT("neck_02"),TEXT("Wolf_-Neck2"),TEXT("Wolf_-Neck1")};
            static const FName Jaws[]={TEXT("jaw"),TEXT("Wolf_-Ponytail1")};
            AttachFirst(TEXT("HeadCamShield"),Heads,25.f);
            AttachFirst(TEXT("NeckCamShield"),Necks,21.f);
            AttachFirst(TEXT("JawCamShield"),Jaws,19.f);
        }
        else if (Char->IsA<AGrizzlyBearMonster>())
        {
            // AttachSized applies the bear's 2x mesh transform once.
            for (const auto& Shield : {TPair<FName,float>(TEXT("head"),27.f),
                TPair<FName,float>(TEXT("head_03"),18.f),TPair<FName,float>(TEXT("neck1"),26.f),TPair<FName,float>(TEXT("chest"),38.f),
                TPair<FName,float>(TEXT("frontHorselink_L"),14.f),TPair<FName,float>(TEXT("frontHorselink_R"),14.f)})
            {
                if (Mesh->GetBoneIndex(Shield.Key)!=INDEX_NONE)
                    AttachSized(FName(*(Shield.Key.ToString()+TEXT("CamShield"))),Shield.Key,Shield.Value,Shield.Value);
            }
        }
        else if (bIsAshen)
        {
            if (Mesh->GetBoneIndex(TEXT("head")) != INDEX_NONE)
                AttachSized(TEXT("HeadCamShield"), TEXT("head"), 34.f, 34.f);
            if (Mesh->GetBoneIndex(TEXT("snout")) != INDEX_NONE)
                AttachSized(TEXT("SnoutCamShield"), TEXT("snout"), 22.f, 22.f);
            if (Mesh->GetBoneIndex(TEXT("neck_02")) != INDEX_NONE)
                AttachSized(TEXT("NeckCamShield"), TEXT("neck_02"), 28.f, 28.f);
        }
        else if (Char->IsA<ABelltailSerpentLord>())
        {
            // Single owner, including death cleanup. Radius == half-height keeps the
            // original spherical guards at the throat and collar, not the generic head.
            static const FName Throat[]={TEXT("throat_core"), TEXT("head")};
            static const FName Collar[]={TEXT("neck_collar")};
            AttachFirst(TEXT("HeadCamShield"),Throat,36.f);
            AttachFirst(TEXT("NeckCamShield"),Collar,33.f);
        }
        else if (Char->IsA<AChestSerpentElite>())
        {
            if (Mesh->GetBoneIndex(TEXT("chest_lower")) != INDEX_NONE)
                AttachSized(TEXT("HeadCamShield"), TEXT("chest_lower"), 32.f, 32.f);
            if (Mesh->GetBoneIndex(TEXT("tongue_01")) != INDEX_NONE)
                AttachSized(TEXT("MawCamShield"), TEXT("tongue_01"), 20.f, 20.f);
        }
        else if (Char->IsA<ASpiralPillarM14>())
        {
            if (Mesh->GetBoneIndex(TEXT("mouth_socket")) != INDEX_NONE)
                AttachSized(TEXT("HeadCamShield"), TEXT("mouth_socket"), 34.f, 34.f);
            else if (Mesh->GetBoneIndex(TEXT("maw")) != INDEX_NONE)
                AttachSized(TEXT("HeadCamShield"), TEXT("maw"), 34.f, 34.f);
            if (Mesh->GetBoneIndex(TEXT("spine_01")) != INDEX_NONE)
                AttachSized(TEXT("TorsoCamShield"), TEXT("spine_01"), 38.f, 38.f);
        }
        else if (Char->IsA<ABlueCrystalOreSpider>())
        {
            if (Mesh->GetBoneIndex(TEXT("Head")) != INDEX_NONE)
                AttachSized(TEXT("HeadCamShield"), TEXT("Head"), 26.f, 26.f);
            if (Mesh->GetBoneIndex(TEXT("Body_Core")) != INDEX_NONE)
                AttachSized(TEXT("CoreCamShield"), TEXT("Body_Core"), 36.f, 36.f);
        }
        else if (Char->IsA<ASteleCantorLord>())
        {
            if (Mesh->GetBoneIndex(TEXT("head")) != INDEX_NONE)
                AttachSized(TEXT("HeadCamShield"), TEXT("head"), 28.f, 28.f);
            if (Mesh->GetBoneIndex(TEXT("spine_03")) != INDEX_NONE)
                AttachSized(TEXT("TorsoCamShield"), TEXT("spine_03"), 42.f, 42.f);
        }
        else if(Char->ActorHasTag(TEXT("DarkHighPriest")))
        {
            // The authored visual scale is 1.58.
            for(const FName Socket:{FName(TEXT("mixamorig_Head")),FName(TEXT("mixamorig:Head")),FName(TEXT("headfront"))})
                if(Mesh->GetBoneIndex(Socket)!=INDEX_NONE)
                {
                    AttachSized(TEXT("HeadCamShield"),Socket,18.f,19.f);
                    break;
                }
        }
        else if (Char->IsA<ACrimsonAntlerMoth>())
        {
            // Mesh scale is 3.0 (22 -> 66 cm head, 30 -> 90 cm thorax).
            if (Mesh->GetBoneIndex(TEXT("head")) != INDEX_NONE)
                AttachSized(TEXT("HeadCamShield"), TEXT("head"), 22.f, 22.f);
            if (Mesh->GetBoneIndex(TEXT("thorax")) != INDEX_NONE)
                AttachSized(TEXT("TorsoCamShield"), TEXT("thorax"), 30.f, 30.f);
        }
        else
        {
            static const FName Heads[]={TEXT("head"),TEXT("mixamorig_Head"),TEXT("mixamorig:Head"),TEXT("cranium")};
            AttachFirst(TEXT("HeadCamShield"),Heads,20.f);
        }
    }
}

void UEntityContactSubsystem::DestroyCameraShields(FRegisteredContactEntity& Entry)
{
    for (const TWeakObjectPtr<UCapsuleComponent>& WeakShield : Entry.CameraShields)
    {
        if (UCapsuleComponent* Shield = WeakShield.Get())
        {
            Shield->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Shield->DestroyComponent();
        }
    }
    Entry.CameraShields.Reset();
    Entry.bBoneShieldsResolved=false;
}

void UEntityContactSubsystem::PruneExpiredLeases(FRegisteredContactEntity& Entry, double Now)
{
    for (int32 I = Entry.PassthroughLeases.Num() - 1; I >= 0; --I)
    {
        const FPawnPassthroughLeaseEntry& L = Entry.PassthroughLeases[I];
        if ((L.ExpiresAt > 0.0 && Now >= L.ExpiresAt) || (!L.bIgnoreAllPawns && !L.SpecificTarget.IsValid()))
        {
            Entry.PassthroughLeases.RemoveAtSwap(I);
        }
    }
}

void UEntityContactSubsystem::AcquirePassthroughLease(ACharacter* Owner, FName Tag,
    float MaxDurationSeconds, bool bIgnoreAllPawns, AActor* SpecificTarget)
{
    if (!IsValid(Owner) || Tag.IsNone()) return;
    FRegisteredContactEntity* Entry = FindEntity(Owner);
    if (!Entry)
    {
        const int32 NewIdx = Entities.Num();
        FRegisteredContactEntity& Added = Entities.AddDefaulted_GetRef();
        Added.Character = Owner;
        Added.RawActorKey = Owner;
        Added.Profile = BuildDefaultProfile(Owner);
        if (const UCapsuleComponent* Cap = Owner->GetCapsuleComponent())
        {
            Added.SavedPawnResponse = Cap->GetCollisionResponseToChannel(ECC_Pawn);
            Added.bHasSavedPawnResponse = true;
        }
        EntityIndexMap.Add(Owner, NewIdx);
        Entry = &Added;
    }

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    const double Expire = (MaxDurationSeconds > 0.f) ? (Now + MaxDurationSeconds) : 0.0;
    bool bUpdated = false;
    for (FPawnPassthroughLeaseEntry& L : Entry->PassthroughLeases)
    {
        if (L.Tag == Tag)
        {
            L.ExpiresAt = Expire;
            L.bIgnoreAllPawns = bIgnoreAllPawns;
            L.SpecificTarget = SpecificTarget;
            bUpdated = true;
            break;
        }
    }
    if (!bUpdated)
    {
        Entry->PassthroughLeases.Add({ Tag, Expire, bIgnoreAllPawns, SpecificTarget });
    }
    Entry->bPendingPawnRestore = false;
    Entry->PendingRestoreAge = 0.f;
    RefreshPassthroughCollisionState(*Entry, 0.f);
}

void UEntityContactSubsystem::ReleasePassthroughLease(ACharacter* Owner, FName Tag)
{
    FRegisteredContactEntity* Entry = FindEntity(Owner);
    if (!Entry) return;
    for (int32 I = Entry->PassthroughLeases.Num() - 1; I >= 0; --I)
    {
        if (Entry->PassthroughLeases[I].Tag == Tag)
        {
            Entry->PassthroughLeases.RemoveAtSwap(I);
        }
    }
    RefreshPassthroughCollisionState(*Entry, 0.f);
}

bool UEntityContactSubsystem::AreMutuallyPassthroughEntries(const FRegisteredContactEntity* EA, const FRegisteredContactEntity* EB, double Now) const
{
    const AActor* A = EA ? EA->Character.Get() : nullptr;
    const AActor* B = EB ? EB->Character.Get() : nullptr;
    if (!A || !B) return false;
    // Rider and their own active mount must never repel or block one another!
    if ((EA->Profile.bIsPlayer && UHorseRiderComponent::MountOf(A) == B)
        || (EB->Profile.bIsPlayer && UHorseRiderComponent::MountOf(B) == A))
    {
        return true;
    }
    auto HasLeaseFor = [Now](const FRegisteredContactEntity* E, const AActor* Other) -> bool
    {
        if (!E) return false;
        if (E->bPendingPawnRestore) return true;
        for (const FPawnPassthroughLeaseEntry& L : E->PassthroughLeases)
        {
            if (L.ExpiresAt > 0.0 && Now >= L.ExpiresAt) continue;
            if (L.bIgnoreAllPawns || L.SpecificTarget.Get() == Other) return true;
        }
        return false;
    };
    return HasLeaseFor(EA, B) || HasLeaseFor(EB, A);
}

bool UEntityContactSubsystem::AreMutuallyPassthrough(const AActor* A, const AActor* B) const
{
    if (!A || !B) return false;
    if (UHorseRiderComponent::MountOf(A) == B || UHorseRiderComponent::MountOf(B) == A) return true;
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    return AreMutuallyPassthroughEntries(FindEntity(A), FindEntity(B), Now);
}

void UEntityContactSubsystem::AppendPassthroughIgnoredActors(const AActor* Viewer, FCollisionQueryParams& Query) const
{
    if (!Viewer) return;
    const FRegisteredContactEntity* ViewerEntry = FindEntity(Viewer);
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    for (const FRegisteredContactEntity& Entry : Entities)
    {
        const ACharacter* Other = Entry.Character.Get();
        if (!Other || Other == Viewer) continue;
        if (ViewerEntry && ViewerEntry->PassthroughLeases.IsEmpty() && !ViewerEntry->bPendingPawnRestore &&
            Entry.PassthroughLeases.IsEmpty() && !Entry.bPendingPawnRestore && !Other->IsA<AStableRidingHorse>()) continue;
        // Flight can waive pawn blocking. Keep camera guards live until a
        // successful capture switches to a victim-specific pin lease.
        if (ViewerEntry && ViewerEntry->PassthroughLeases.IsEmpty() && !ViewerEntry->bPendingPawnRestore &&
            (Other->IsA<AForestWolfMonster>() || Entry.PassthroughLeases.ContainsByPredicate(
                [](const FPawnPassthroughLeaseEntry& L){return L.Tag==TEXT("SteleCantorFlight");}))) continue;
        if (AreMutuallyPassthroughEntries(ViewerEntry, &Entry, Now))
        {
            Query.AddIgnoredActor(Other);
        }
    }
}

bool UEntityContactSubsystem::IsCapsuleOverlappingBlockingPawn(const ACharacter* Character) const
{
    const UCapsuleComponent* Cap = Character ? Character->GetCapsuleComponent() : nullptr;
    const UWorld* World = GetWorld();
    if (!Cap || !World || Cap->GetCollisionEnabled() == ECollisionEnabled::NoCollision) return false;

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams Params(SCENE_QUERY_STAT(EntityContactLeaseOverlap), false, Character);
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(
        Cap->GetScaledCapsuleRadius() + 2.f,
        FMath::Max(Cap->GetScaledCapsuleRadius(), Cap->GetScaledCapsuleHalfHeight() - 2.f));
    if (!World->OverlapMultiByObjectType(Overlaps, Cap->GetComponentLocation(), FQuat::Identity,
        FCollisionObjectQueryParams(ECC_Pawn), Shape, Params))
    {
        return false;
    }
    for (const FOverlapResult& O : Overlaps)
    {
        const AActor* Other = O.GetActor();
        if (!IsValid(Other) || Other == Character || !Other->IsA<APawn>()) continue;
        if (const UPrimitiveComponent* Prim = O.GetComponent())
        {
            if (Prim->GetCollisionEnabled() != ECollisionEnabled::NoCollision
                && Prim->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block)
            {
                return true;
            }
        }
    }
    return false;
}

void UEntityContactSubsystem::RefreshPassthroughCollisionState(FRegisteredContactEntity& Entry, float DeltaSeconds)
{
    ACharacter* Char = Entry.Character.Get();
    UCapsuleComponent* Cap = Char ? Char->GetCapsuleComponent() : nullptr;
    if (!Cap || Cap->GetCollisionEnabled() == ECollisionEnabled::NoCollision) return;

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    PruneExpiredLeases(Entry, Now);

    bool bWantIgnoreAllPawns = false;
    for (const FPawnPassthroughLeaseEntry& L : Entry.PassthroughLeases)
    {
        if (L.bIgnoreAllPawns)
        {
            bWantIgnoreAllPawns = true;
            break;
        }
    }

    if (bWantIgnoreAllPawns)
    {
        if (!Entry.bHasSavedPawnResponse)
        {
            Entry.SavedPawnResponse = Cap->GetCollisionResponseToChannel(ECC_Pawn);
            Entry.bHasSavedPawnResponse = true;
        }
        if (Cap->GetCollisionResponseToChannel(ECC_Pawn) != ECR_Ignore)
        {
            // Strictly toggle ONLY ECC_Pawn — WorldStatic/WorldDynamic/PhysicsBody/Destructible stay 100% blocking!
            Cap->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
        }
        Entry.bPendingPawnRestore = false;
        Entry.PendingRestoreAge = 0.f;
        return;
    }

    // No active IgnoreAllPawns leases remain: restore baseline response safely without welding overlapping pawns!
    const ECollisionResponse Baseline = Entry.bHasSavedPawnResponse ? Entry.SavedPawnResponse : ECR_Block;
    if (Cap->GetCollisionResponseToChannel(ECC_Pawn) != Baseline)
    {
        Entry.PendingRestoreAge += FMath::Max(0.f, DeltaSeconds);
        if (!IsCapsuleOverlappingBlockingPawn(Char) || Entry.PendingRestoreAge >= EntityContactTuning::MaxDeferredRestoreWaitSec)
        {
            Cap->SetCollisionResponseToChannel(ECC_Pawn, Baseline);
            Entry.bPendingPawnRestore = false;
            Entry.PendingRestoreAge = 0.f;
        }
        else
        {
            Entry.bPendingPawnRestore = true;
        }
    }
    else
    {
        Entry.bPendingPawnRestore = false;
        Entry.PendingRestoreAge = 0.f;
    }
}

float UEntityContactSubsystem::WeightToMass(EEntityContactWeight Weight)
{
    switch (Weight)
    {
    case EEntityContactWeight::Teammate:  return 1.0f;
    case EEntityContactWeight::Light:     return 0.35f;
    case EEntityContactWeight::Normal:    return 0.85f;
    case EEntityContactWeight::Player:    return 1.00f;
    case EEntityContactWeight::Heavy:     return 2.60f;
    case EEntityContactWeight::Immovable: return 1.0e6f;
    default:                              return 1.0f;
    }
}

FVector UEntityContactSubsystem::ComputeNodeWorldCenter(const ACharacter* Character, const FEntityEnvelopeNode& Node)
{
    const FVector Origin = Character->GetActorLocation();
    if (FMath::IsNearlyZero(Node.ForwardOffsetCm) && FMath::IsNearlyZero(Node.LateralOffsetCm))
    {
        return Origin;
    }
    const FRotator YawRot(0.f, Character->GetActorRotation().Yaw, 0.f);
    const FVector Fwd = YawRot.Vector();
    const FVector Right = FRotationMatrix(YawRot).GetScaledAxis(EAxis::Y);
    return Origin + Fwd * Node.ForwardOffsetCm + Right * Node.LateralOffsetCm;
}

bool UEntityContactSubsystem::ComputeDeepestNodeOverlapEntry(const FRegisteredContactEntity& EA, const FRegisteredContactEntity& EB,
    float& OutPenetrationCm, FVector& OutNormalAFromB) const
{
    OutPenetrationCm = -1.0e6f;
    OutNormalAFromB = FVector::ZeroVector;
    const ACharacter* A = EA.Character.Get();
    const ACharacter* B = EB.Character.Get();
    if (!EA.Profile.bEnabled || !EB.Profile.bEnabled || !A || !B) return false;

    const bool bTeammatePair = EA.Profile.bIsPlayer && EB.Profile.bIsPlayer;
    const float RadiusScale  = bTeammatePair ? 0.80f : 1.0f;
    const float Skin         = bTeammatePair ? 0.f : EntityContactTuning::ContactSkinCm;
    const FVector LocA = A->GetActorLocation();
    const FVector LocB = B->GetActorLocation();
    const float Broad = EA.Profile.BroadphaseRadiusCm + EB.Profile.BroadphaseRadiusCm + EntityContactTuning::ApproachCushionCm + 16.f;
    if (FVector::DistSquared2D(LocA, LocB) > Broad * Broad) return false;
    if (!IsContactEntityAlive(A) || !IsContactEntityAlive(B)) return false;

    // Dynamically track live player crouch/standing capsule half-height so crouching clears low hovering enemies!
    const float LivePlayerHHA = (EA.Profile.bIsPlayer && A->GetCapsuleComponent()) ? A->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : -1.f;
    const float LivePlayerHHB = (EB.Profile.bIsPlayer && B->GetCapsuleComponent()) ? B->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : -1.f;

    bool bFound = false;
    for (const FEntityEnvelopeNode& NA : EA.Profile.Nodes)
    {
        const FVector WA = ComputeNodeWorldCenter(A, NA);
        const float AMinZ = LocA.Z + (LivePlayerHHA > 0.f ? -LivePlayerHHA : NA.BottomOffsetCm);
        const float AMaxZ = LocA.Z + (LivePlayerHHA > 0.f ? +LivePlayerHHA : NA.TopOffsetCm);
        const float RA = NA.RadiusCm * RadiusScale;
        for (const FEntityEnvelopeNode& NB : EB.Profile.Nodes)
        {
            const float BMinZ = LocB.Z + (LivePlayerHHB > 0.f ? -LivePlayerHHB : NB.BottomOffsetCm);
            const float BMaxZ = LocB.Z + (LivePlayerHHB > 0.f ? +LivePlayerHHB : NB.TopOffsetCm);
            if (AMaxZ < BMinZ + 4.f || BMaxZ < AMinZ + 4.f) continue;

            const FVector WB = ComputeNodeWorldCenter(B, NB);
            const FVector Diff(WA.X - WB.X, WA.Y - WB.Y, 0.f);
            const float Dist = Diff.Size2D();
            const float MinDist = RA + NB.RadiusCm * RadiusScale + Skin;
            const float Pen = MinDist - Dist;
            if (Pen > OutPenetrationCm)
            {
                OutPenetrationCm = Pen;
                if (Dist > 0.5f)
                {
                    OutNormalAFromB = Diff / Dist;
                }
                else
                {
                    FVector Fallback = (LocA - LocB).GetSafeNormal2D();
                    if (Fallback.IsNearlyZero()) Fallback = -A->GetActorForwardVector().GetSafeNormal2D();
                    OutNormalAFromB = Fallback.IsNearlyZero() ? FVector::ForwardVector : Fallback;
                }
                bFound = true;
            }
        }
    }
    return bFound;
}

bool UEntityContactSubsystem::ComputeDeepestNodeOverlap(const ACharacter* A, const ACharacter* B,
    float& OutPenetrationCm, FVector& OutNormalAFromB) const
{
    OutPenetrationCm = -1.0e6f;
    OutNormalAFromB = FVector::ZeroVector;
    const FRegisteredContactEntity* EA = FindEntity(A);
    const FRegisteredContactEntity* EB = FindEntity(B);
    if (!EA || !EB) return false;
    return ComputeDeepestNodeOverlapEntry(*EA, *EB, OutPenetrationCm, OutNormalAFromB);
}

bool UEntityContactSubsystem::SafeSweptHorizontalNudge(ACharacter* Character, UCharacterMovementComponent* Move,
    const FVector& Delta2D, bool bRequireWalkableFloor, bool& OutBlockedByWall) const
{
    OutBlockedByWall = false;
    if (!IsValid(Character) || !Move || !Move->UpdatedComponent || Delta2D.SizeSquared2D() <= 0.01f)
    {
        return false;
    }

    const FVector Clamped = Delta2D.GetClampedToMaxSize2D(EntityContactTuning::MaxSingleStepNudgeCm);
    const UWorld* World = GetWorld();
    if (bRequireWalkableFloor && Move->IsMovingOnGround() && World)
    {
        const UCapsuleComponent* Cap = Character->GetCapsuleComponent();
        const float HalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 88.f;
        FHitResult Floor;
        FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(EntityContactFloorGuard), false, Character);
        const FVector Probe = Character->GetActorLocation() + Clamped + FVector(0.f, 0.f, 35.f);
        // Camera-only shields also have WorldDynamic object type. They must
        // never count as terrain or invalidate a safe sidestep.
        if (!Cap) { OutBlockedByWall=true; return false; }
        FCollisionResponseParams FloorMask(Cap->GetCollisionResponseToChannels());
        FloorMask.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
        if (!World->LineTraceSingleByChannel(Floor, Probe, Probe - FVector(0.f, 0.f, HalfH + 72.f),
            Cap->GetCollisionObjectType(),FloorParams,FloorMask)
            || !Move->IsWalkable(Floor))
        {
            OutBlockedByWall = true; // Cliff / ledge edge -> refuse to shove entity off!
            return false;
        }
    }

    FVector MoveStep = Clamped;
    if (Move->IsMovingOnGround() && Move->CurrentFloor.IsWalkableFloor())
    {
        const FVector N = Move->CurrentFloor.HitResult.ImpactNormal;
        if (N.Z > 0.25f && N.Z < 0.9995f)
        {
            const float SlopeZ = -(Clamped.X * N.X + Clamped.Y * N.Y) / N.Z;
            if (SlopeZ > 0.f)
            {
                MoveStep.Z = FMath::Min(SlopeZ, 12.f);
            }
        }
    }

    FHitResult Hit;
    const FVector Start = Move->UpdatedComponent->GetComponentLocation();
    Move->SafeMoveUpdatedComponent(MoveStep, Character->GetActorQuat(), /*bSweep=*/true, Hit);
    if (Hit.bBlockingHit)
    {
        const bool bHitHardWorld = !Hit.GetActor() || !Hit.GetActor()->IsA<APawn>();
        if (bHitHardWorld && Hit.Time < 0.35f)
        {
            OutBlockedByWall = true;
        }
        // Slide cleanly along walls instead of dead-stopping when oblique!
        if (Hit.Time < 0.98f)
        {
            FVector Slide = FVector::VectorPlaneProject(Clamped * (1.f - Hit.Time), Hit.Normal);
            Slide.Z = 0.f;
            if (Slide.SizeSquared2D() > 0.04f)
            {
                FHitResult SlideHit;
                Move->SafeMoveUpdatedComponent(Slide, Character->GetActorQuat(), true, SlideHit);
            }
        }
    }
    Move->bForceNextFloorCheck = true;
    return FVector::DistSquared2D(Start, Move->UpdatedComponent->GetComponentLocation()) > 0.01f;
}

void UEntityContactSubsystem::ApplyPlayerApproachBarrier(ACharacter* Player, UCharacterMovementComponent* Move, float DeltaSeconds)
{
    if (GetContactGovernanceScope() <= 0 || !IsValid(Player) || !Move || Move->MovementMode == MOVE_None || !IsContactEntityAlive(Player)) return;
    const bool bReplay = Player->bClientUpdating;
    if (!bReplay)
    {
        PruneDeadOrInvalidEntities();
        DrawDebugOverlays();
    }
    if (UHorseRiderComponent::IsRiding(Player) || UPlayerKnockdownComponent::IsKnockedDown(Player)) return;
    if (const auto* FPSMove = Cast<UFPSCharacterMovementComponent>(Move); FPSMove && FPSMove->IsLeapMonsterPassthroughActive())
        return;

    FRegisteredContactEntity* Self = FindEntity(Player);
    if (!Self || !Self->Profile.bEnabled) return;
    if (!bReplay)
    {
        RefreshPassthroughCollisionState(*Self, DeltaSeconds);
    }

    FVector Vel2D(Move->Velocity.X, Move->Velocity.Y, 0.f);
    if (Vel2D.SizeSquared2D() <= 4.f) return;

    int32 BlockingMonsters = 0;
    const bool bInSoftlockEscape = (Self->WallPinTimer >= EntityContactTuning::SoftlockPinSeconds);
    const bool bDodging = Cast<UFPSCharacterMovementComponent>(Move) && Cast<UFPSCharacterMovementComponent>(Move)->IsDodging();
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;

    for (const FRegisteredContactEntity& OtherEntry : Entities)
    {
        const ACharacter* Other = OtherEntry.Character.Get();
        if (!IsValid(Other) || Other == Player || !OtherEntry.Profile.bEnabled) continue;
        if (OtherEntry.Profile.bIsPlayer) continue; // Teammates never hard-damp velocity in doorways!
        if (AreMutuallyPassthroughEntries(Self, &OtherEntry, Now)) continue;

        float Pen = -1.0e6f;
        FVector Normal = FVector::ZeroVector;
        if (!ComputeDeepestNodeOverlapEntry(*Self, OtherEntry, Pen, Normal)) continue;

        // Cushion zone: Pen in [-ApproachCushionCm, +inf)
        if (Pen <= -EntityContactTuning::ApproachCushionCm) continue;
        ++BlockingMonsters;

        // If wedged in a corridor and actively dodging out, soften approach barrier for anti-softlock escape.
        if (bInSoftlockEscape && bDodging) continue;

        const float RawAlpha = FMath::Clamp((Pen + EntityContactTuning::ApproachCushionCm) / EntityContactTuning::ApproachCushionCm, 0.f, 1.f);
        const float SmoothAlpha = RawAlpha * RawAlpha * (3.f - 2.f * RawAlpha);

        const float InwardSpeed = FVector::DotProduct(Vel2D, -Normal);
        if (InwardSpeed > 0.f)
        {
            // Strip inward penetration velocity while 100% preserving tangential glide around the monster's body!
            const float DampStrength = bInSoftlockEscape ? (SmoothAlpha * 0.65f) : SmoothAlpha;
            Vel2D += Normal * (InwardSpeed * DampStrength);

            // Subtle tangent glide nudge if player pushes nearly dead-center onto a boss/monster
            // so walking into them smoothly curves left/right instead of feeling sticky.
            const FVector Tangent(-Normal.Y, Normal.X, 0.f);
            const float TangSpeed = FVector::DotProduct(Vel2D, Tangent);
            if (FMath::Abs(TangSpeed) < 35.f && InwardSpeed > 40.f)
            {
                const float SideSign = (FVector::DotProduct(Player->GetActorRightVector().GetSafeNormal2D(), Tangent) >= 0.f) ? 1.f : -1.f;
                Vel2D += Tangent * (SideSign * InwardSpeed * 0.22f * SmoothAlpha);
            }
        }
    }

    if (!bReplay)
    {
        if (BlockingMonsters >= 2 && Vel2D.SizeSquared2D() < 900.f)
        {
            Self->WallPinTimer = FMath::Min(2.f, Self->WallPinTimer + FMath::Max(0.f, DeltaSeconds));
        }
        else if (BlockingMonsters == 0)
        {
            Self->WallPinTimer = FMath::Max(0.f, Self->WallPinTimer - FMath::Max(0.f, DeltaSeconds) * 2.f);
        }
    }

    Move->Velocity.X = Vel2D.X;
    Move->Velocity.Y = Vel2D.Y;
}

void UEntityContactSubsystem::ApplyPlayerPostMoveSeparation(ACharacter* Player, UCharacterMovementComponent* Move, float DeltaSeconds)
{
    if (GetContactGovernanceScope() <= 0 || !IsValid(Player) || !Move || Move->MovementMode == MOVE_None || !IsContactEntityAlive(Player)) return;
    const bool bReplay = Player->bClientUpdating;
    if (!bReplay)
    {
        PruneDeadOrInvalidEntities();
    }
    if (DeltaSeconds <= UE_SMALL_NUMBER || UHorseRiderComponent::IsRiding(Player) || UPlayerKnockdownComponent::IsKnockedDown(Player))
        return;
    if (const auto* FPSMove = Cast<UFPSCharacterMovementComponent>(Move); FPSMove && FPSMove->IsLeapMonsterPassthroughActive())
        return;

    FRegisteredContactEntity* Self = FindEntity(Player);
    if (!Self || !Self->Profile.bEnabled) return;

    const float SafeDt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    const float SelfMass = WeightToMass(Self->Profile.Weight);
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    FVector TotalPush = FVector::ZeroVector;
    bool bAnyMonsterOverlap = false;

    for (const FRegisteredContactEntity& OtherEntry : Entities)
    {
        const ACharacter* Other = OtherEntry.Character.Get();
        if (!IsValid(Other) || Other == Player || !OtherEntry.Profile.bEnabled) continue;
        if (AreMutuallyPassthroughEntries(Self, &OtherEntry, Now)) continue;

        float Pen = -1.0e6f;
        FVector Normal = FVector::ZeroVector;
        if (!ComputeDeepestNodeOverlapEntry(*Self, OtherEntry, Pen, Normal) || Pen <= 0.35f) continue;

        const bool bTeammate = OtherEntry.Profile.bIsPlayer;
        if (!bTeammate) bAnyMonsterOverlap = true;
        const float OtherMass = WeightToMass(OtherEntry.Profile.Weight);
        const float Share = bTeammate ? 0.5f
            : (OtherEntry.Profile.Weight == EEntityContactWeight::Immovable ? 1.0f : (OtherMass / (SelfMass + OtherMass)));
        const float MaxSpeed = bTeammate ? EntityContactTuning::MaxTeammateSeparationSpeed
            : EntityContactTuning::MaxPlayerSeparationSpeed;
        const float PushMag = FMath::Min(Pen * Share, MaxSpeed * SafeDt);
        TotalPush += Normal * PushMag;
    }

    if (!bReplay)
    {
        Self->bPinnedAgainstWall = false;
    }
    if (TotalPush.SizeSquared2D() > 0.01f)
    {
        bool bBlockedByWall = false;
        SafeSweptHorizontalNudge(Player, Move, TotalPush, Move->IsMovingOnGround(), bBlockedByWall);
        if (!bReplay)
        {
            Self->bPinnedAgainstWall = bBlockedByWall && bAnyMonsterOverlap;
            if (Self->bPinnedAgainstWall)
            {
                Self->WallPinTimer = FMath::Min(2.f, Self->WallPinTimer + SafeDt);
            }
        }
    }
}

void UEntityContactSubsystem::TickMonsterContact(ACharacter* Monster, float DeltaSeconds)
{
    if (!IsValid(Monster)) return;
    FRegisteredContactEntity* Self = FindEntity(Monster);
    if (!Self) return;

    if (!IsContactEntityAlive(Monster))
    {
        UnregisterEntity(Monster);
        return;
    }
    PruneDeadOrInvalidEntities();
    Self = FindEntity(Monster);
    if (!Self) return;

    // Component BeginPlay may precede a streamed skeletal mesh assignment.
    // Dedicated servers never built body shields, so never enter this branch.
    if (!Self->bBoneShieldsResolved && !Self->CameraShields.IsEmpty() &&
        Monster->GetMesh() && Monster->GetMesh()->GetSkeletalMeshAsset()) EnsureCameraShields(*Self);
    // 1) Always tick lease expiration & safe deferred ECC_Pawn restoration on every peer!
    RefreshPassthroughCollisionState(*Self, DeltaSeconds);

    // 2) Separation movement is strictly server-authoritative for monsters/mounts (skip while knocked down/ragdolled).
    if (const auto* Combat = Monster->FindComponentByClass<UMonsterCombatComponent>(); Combat && Combat->IsKnockedDown())
        return;
    if (GetContactGovernanceScope() <= 0 || !Monster->HasAuthority() || !Self->Profile.bEnabled) return;
    UCharacterMovementComponent* Move = Monster->GetCharacterMovement();
    if (!Move || Move->MovementMode == MOVE_None || !Move->IsMovingOnGround()) return;

    const float SafeDt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
    if (SafeDt <= UE_SMALL_NUMBER) return;

    // Immovable bosses/lords never get shoved around by players or mobs.
    if (Self->Profile.Weight == EEntityContactWeight::Immovable) return;

    const float SelfMass = WeightToMass(Self->Profile.Weight);
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    FVector TotalPush = FVector::ZeroVector;
    FVector CrowdPush = FVector::ZeroVector;
    const FVector Here = Monster->GetActorLocation();

    for (const FRegisteredContactEntity& OtherEntry : Entities)
    {
        const ACharacter* Other = OtherEntry.Character.Get();
        if (!IsValid(Other) || Other == Monster || !OtherEntry.Profile.bEnabled) continue;
        const double Nearby=Self->Profile.BroadphaseRadiusCm+OtherEntry.Profile.BroadphaseRadiusCm+24.;
        if (FVector::DistSquared2D(Here,Other->GetActorLocation())>Nearby*Nearby) continue;
        if (AreMutuallyPassthroughEntries(Self, &OtherEntry, Now)) continue;

        float Pen = -1.0e6f;
        FVector Normal = FVector::ZeroVector;
        if (!ComputeDeepestNodeOverlapEntry(*Self, OtherEntry, Pen, Normal) || Pen <= 0.5f) continue;

        const bool bOtherPlayer = OtherEntry.Profile.bIsPlayer;
        float Share = 0.5f;
        if (bOtherPlayer)
        {
            // If player is backed up against a solid wall/cliff, the monster yields 100% so it NEVER crushes player into wall!
            const float OtherMass = WeightToMass(OtherEntry.Profile.Weight);
            Share = OtherEntry.bPinnedAgainstWall ? 1.0f : (OtherMass / (SelfMass + OtherMass));
        }
        else
        {
            // Lightweight Monster <-> Monster crowd separation prevents stacking/pushing each other into the player!
            const float OtherMass = WeightToMass(OtherEntry.Profile.Weight);
            Share = (OtherEntry.Profile.Weight == EEntityContactWeight::Immovable) ? 1.0f : (OtherMass / (SelfMass + OtherMass));
        }

        const float MaxSpeed = bOtherPlayer ? EntityContactTuning::MaxMonsterSeparationSpeed
            : EntityContactTuning::MaxMonsterCrowdSpeed;
        const float PushMag = FMath::Min(Pen * Share, MaxSpeed * SafeDt);
        if (bOtherPlayer) TotalPush += Normal * PushMag;
        else CrowdPush += Normal * PushMag;
    }

    if (CrowdPush.SizeSquared2D()>.02)
    {
        const FVector Dir=CrowdPush.GetSafeNormal2D();
        TotalPush+=Dir*ClampMonsterStepToPlayers(Monster,Dir,float(CrowdPush.Size2D()),MonsterMeleeSpacing::BystanderSkin);
    }
    if (TotalPush.SizeSquared2D() > 0.02f)
    {
        bool bBlocked = false;
        SafeSweptHorizontalNudge(Monster, Move, TotalPush, /*bRequireWalkableFloor=*/true, bBlocked);
    }
}

float UEntityContactSubsystem::ClampPlayerLungeDistance(const ACharacter* Player, const FVector& ForwardDir2D,
    float DesiredDeltaCm, float ExtraClearanceCm) const
{
    if (GetContactGovernanceScope() <= 0 || DesiredDeltaCm <= 0.f || !IsValid(Player))
        return DesiredDeltaCm;
    const FVector Fwd = ForwardDir2D.GetSafeNormal2D();
    if (Fwd.IsNearlyZero()) return DesiredDeltaCm;
    if (UHorseRiderComponent::IsRiding(Player) || UPlayerKnockdownComponent::IsKnockedDown(Player))
        return DesiredDeltaCm;
    if (const auto* FPSMove = Cast<UFPSCharacterMovementComponent>(Player->GetCharacterMovement());
        FPSMove && FPSMove->IsLeapMonsterPassthroughActive())
        return DesiredDeltaCm;

    const FRegisteredContactEntity* Self = FindEntity(Player);
    const UCapsuleComponent* Cap = Player->GetCapsuleComponent();
    const float SelfR  = (Self && !Self->Profile.Nodes.IsEmpty()) ? Self->Profile.Nodes[0].RadiusCm
        : (Cap ? Cap->GetScaledCapsuleRadius() : 42.f);
    const float SelfHH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 88.f;
    const FVector LocP = Player->GetActorLocation();
    const float PMinZ  = LocP.Z - SelfHH;
    const float PMaxZ  = LocP.Z + SelfHH;
    const double Now   = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    const float Pad    = FMath::Max(0.f, ExtraClearanceCm);

    float BestAllowed = DesiredDeltaCm;
    for (const FRegisteredContactEntity& OtherEntry : Entities)
    {
        const ACharacter* Other = OtherEntry.Character.Get();
        if (!IsValid(Other) || Other == Player || !OtherEntry.Profile.bEnabled || OtherEntry.Profile.bIsPlayer)
            continue;
        if (!IsContactEntityAlive(Other)) continue;
        if (Self && AreMutuallyPassthroughEntries(Self, &OtherEntry, Now)) continue;

        const FVector LocB = Other->GetActorLocation();
        const float Broad = SelfR + OtherEntry.Profile.BroadphaseRadiusCm + BestAllowed + Pad + 16.f;
        if (FVector::DistSquared2D(LocP, LocB) > Broad * Broad) continue;

        for (const FEntityEnvelopeNode& NB : OtherEntry.Profile.Nodes)
        {
            const float BMinZ = LocB.Z + NB.BottomOffsetCm;
            const float BMaxZ = LocB.Z + NB.TopOffsetCm;
            if (PMaxZ < BMinZ + 4.f || BMaxZ < PMinZ + 4.f) continue;

            const FVector WB = ComputeNodeWorldCenter(Other, NB);
            const FVector ToNode(WB.X - LocP.X, WB.Y - LocP.Y, 0.f);
            const float Proj = float(FVector::DotProduct(ToNode, Fwd));
            if (Proj <= 0.f) continue;
            const float DistSq = float(ToNode.SizeSquared2D());
            const float LatSq = FMath::Max(0.f, DistSq - Proj * Proj);
            const float MinDist = SelfR + NB.RadiusCm + Pad;
            const float MinDistSq = MinDist * MinDist;
            if (LatSq >= MinDistSq) continue;

            const float Allowed = FMath::Max(0.f, Proj - FMath::Sqrt(MinDistSq - LatSq));
            BestAllowed = FMath::Min(BestAllowed, Allowed);
            if (BestAllowed <= 0.01f) return 0.f;
        }
    }
    return BestAllowed;
}

void UEntityContactSubsystem::DrawDebugOverlays()
{
#if !UE_BUILD_SHIPPING
    if (EntityContactTuning::CVarBodyContactDebug.GetValueOnAnyThread() <= 0) return;
    UWorld* World = GetWorld();
    if (!World || IsRunningDedicatedServer() || World->GetNetMode() == NM_DedicatedServer
        || (World->GetGameInstance() && World->GetGameInstance()->IsDedicatedServerInstance())) return;
    if (LastDebugDrawFrame == GFrameCounter) return;
    LastDebugDrawFrame = GFrameCounter;

    const double Now = World->GetTimeSeconds();
    for (const FRegisteredContactEntity& E : Entities)
    {
        const ACharacter* Char = E.Character.Get();
        if (!IsValid(Char) || !E.Profile.bEnabled || !IsContactEntityAlive(Char)) continue;

        const bool bHasLease = E.bPendingPawnRestore || !E.PassthroughLeases.IsEmpty();
        const FColor EnvColor = bHasLease ? FColor::Cyan
            : (E.bPinnedAgainstWall ? FColor::Orange
            : (E.Profile.bIsPlayer ? FColor(90, 210, 255) : FColor::Green));
        const FVector Loc = Char->GetActorLocation();
        const float LivePlayerHH = (E.Profile.bIsPlayer && Char->GetCapsuleComponent())
            ? Char->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : -1.f;

        for (const FEntityEnvelopeNode& Node : E.Profile.Nodes)
        {
            const FVector WCenter = ComputeNodeWorldCenter(Char, Node);
            const float Bot = LivePlayerHH > 0.f ? -LivePlayerHH : Node.BottomOffsetCm;
            const float Top = LivePlayerHH > 0.f ? +LivePlayerHH : Node.TopOffsetCm;
            const float HalfH = FMath::Max(Node.RadiusCm, (Top - Bot) * 0.5f);
            const float MidZ  = Loc.Z + (Top + Bot) * 0.5f;
            DrawDebugCapsule(World, FVector(WCenter.X, WCenter.Y, MidZ), HalfH, Node.RadiusCm,
                FQuat::Identity, EnvColor, false, -1.f, 0, 1.4f);
        }

        for (const TWeakObjectPtr<UCapsuleComponent>& WeakShield : E.CameraShields)
        {
            if (const UCapsuleComponent* Shield = WeakShield.Get())
            {
                DrawDebugCapsule(World, Shield->GetComponentLocation(),
                    Shield->GetScaledCapsuleHalfHeight(), Shield->GetScaledCapsuleRadius(),
                    Shield->GetComponentQuat(), FColor::Yellow, false, -1.f, 0, 1.0f);
            }
        }

        if (bHasLease || E.bPinnedAgainstWall)
        {
            FString TagStr;
            if (E.bPinnedAgainstWall) TagStr += TEXT("[WALL_PIN] ");
            if (E.bPendingPawnRestore) TagStr += TEXT("[PENDING_RESTORE] ");
            for (const FPawnPassthroughLeaseEntry& L : E.PassthroughLeases)
            {
                if (L.ExpiresAt <= 0.0 || Now < L.ExpiresAt)
                {
                    TagStr += FString::Printf(TEXT("[%s] "), *L.Tag.ToString());
                }
            }
            if (!TagStr.IsEmpty())
            {
                DrawDebugString(World, Loc + FVector(0.f, 0.f, 115.f), TagStr, nullptr, FColor::Cyan, 0.f, true);
            }
        }
    }
#endif
}

float UEntityContactSubsystem::ClampMeleeLungeDelta(const ACharacter* Attacker, const AActor* Target,
    const FVector& ForwardDir2D, float DesiredDeltaCm, float ExtraClearanceCm) const
{
    if (DesiredDeltaCm <= 0.f || !IsValid(Attacker) || ForwardDir2D.IsNearlyZero())
        return DesiredDeltaCm;
    // A committed strike can outlive its primary target. An invalid weak
    // pointer does not grant permission to pass through the rest of the party.
    if (!IsValid(Target))
        return ClampMonsterStepToPlayers(Attacker,ForwardDir2D,DesiredDeltaCm,MonsterMeleeSpacing::BystanderSkin);

    const FRegisteredContactEntity* EA = FindEntity(Attacker);
    const FRegisteredContactEntity* ET = FindEntity(Target);
    const float SelfFrontReach = EA ? EA->Profile.BroadphaseRadiusCm
        : (Attacker->GetCapsuleComponent() ? Attacker->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f);
    const float TargetRadius = ET ? ET->Profile.BroadphaseRadiusCm
        : (Target->FindComponentByClass<UCapsuleComponent>() ? Target->FindComponentByClass<UCapsuleComponent>()->GetScaledCapsuleRadius() : 42.f);

    const FVector ToTarget = Target->GetActorLocation() - Attacker->GetActorLocation();
    const float ProjDist = FVector::DotProduct(FVector(ToTarget.X, ToTarget.Y, 0.f), ForwardDir2D.GetSafeNormal2D());
    // Short humanoid attacks can spend their authored step without bringing
    // the chest to the lens. Keep grab, scripted leap and siege distances.
    const float Padding=(ET && ET->Profile.bIsPlayer && Attacker->IsA<ANurseZombie>())
        ? FMath::Max(ExtraClearanceCm,MonsterMeleeSpacing::HumanoidLungeGap) : FMath::Max(0.f,ExtraClearanceCm);
    const float MinCenterDist = SelfFrontReach + TargetRadius + Padding;
    const float Allowed = ProjDist>0.f ? FMath::Clamp(ProjDist-MinCenterDist,0.f,DesiredDeltaCm) : DesiredDeltaCm;
    // Grizzly already resolves all players against its wider, turn-safe circle.
    if (Allowed<=0.f || Attacker->IsA<AGrizzlyBearMonster>()) return Allowed;
    return ClampMonsterStepToPlayers(Attacker,ForwardDir2D,Allowed,MonsterMeleeSpacing::BystanderSkin,Target);
}

float UEntityContactSubsystem::GetEnvelopeExtentAlongDir(const ACharacter* Monster, const FVector& WorldDir2D) const
{
    if (!IsValid(Monster)) return 34.f;
    const float RootR = Monster->GetCapsuleComponent() ? Monster->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
    const FRegisteredContactEntity* Entry = FindEntity(Monster);
    if (!Entry || !Entry->Profile.bEnabled || Entry->Profile.Nodes.IsEmpty())
    {
        return RootR;
    }
    const FVector Dir = WorldDir2D.GetSafeNormal2D();
    if (Dir.IsNearlyZero()) return Entry->Profile.BroadphaseRadiusCm;

    const FRotator YawRot(0.f, Monster->GetActorRotation().Yaw, 0.f);
    const FVector Fwd = YawRot.Vector();
    const FVector Right = FRotationMatrix(YawRot).GetScaledAxis(EAxis::Y);
    float MaxExtent = RootR;
    for (const FEntityEnvelopeNode& Node : Entry->Profile.Nodes)
    {
        const FVector LocalVec = Fwd * Node.ForwardOffsetCm + Right * Node.LateralOffsetCm;
        const float Proj = float(FVector::DotProduct(LocalVec, Dir)) + Node.RadiusCm;
        MaxExtent = FMath::Max(MaxExtent, Proj);
    }
    return MaxExtent;
}

float UEntityContactSubsystem::ComputeEnvelopeSurfaceGap(const ACharacter* Monster, const AActor* Target,
    float* OutMonsterExtent, float* OutTargetRadius) const
{
    float MonsterExt = 34.f;
    float TargetR = 42.f;
    if (!IsValid(Monster) || !IsValid(Target))
    {
        if (OutMonsterExtent) *OutMonsterExtent = MonsterExt;
        if (OutTargetRadius) *OutTargetRadius = TargetR;
        return 0.f;
    }
    const FVector Diff = Target->GetActorLocation() - Monster->GetActorLocation();
    const float CenterDist2D = float(Diff.Size2D());
    const FVector Dir2D = Diff.GetSafeNormal2D();
    MonsterExt = GetEnvelopeExtentAlongDir(Monster, Dir2D.IsNearlyZero() ? Monster->GetActorForwardVector().GetSafeNormal2D() : Dir2D);
    if (const UCapsuleComponent* TCap = Target->FindComponentByClass<UCapsuleComponent>())
    {
        TargetR = TCap->GetScaledCapsuleRadius();
    }
    else
    {
        float DummyHH = 0.f;
        Target->GetSimpleCollisionCylinder(TargetR, DummyHH);
    }
    if (OutMonsterExtent) *OutMonsterExtent = MonsterExt;
    if (OutTargetRadius) *OutTargetRadius = TargetR;
    return FMath::Max(0.f, CenterDist2D - MonsterExt - TargetR);
}

float UEntityContactSubsystem::ComputeEnvelopeAwareHitReach(const ACharacter* Monster, const AActor* Target,
    float BaseCenterReachCm, float MinSurfaceSwingCm) const
{
    if (!IsValid(Monster) || !IsValid(Target)) return BaseCenterReachCm;
    float MonsterExt = 0.f, TargetR = 0.f;
    ComputeEnvelopeSurfaceGap(Monster, Target, &MonsterExt, &TargetR);
    return FMath::Max(BaseCenterReachCm, MonsterExt + TargetR + FMath::Max(0.f, MinSurfaceSwingCm));
}

float UEntityContactSubsystem::ComputeMinCombatStopRange(const ACharacter* Monster, float ExtraMarginCm) const
{
    if (!IsValid(Monster)) return 95.f;
    const float FrontExt = GetEnvelopeExtentAlongDir(Monster, Monster->GetActorForwardVector().GetSafeNormal2D());
    // Player standing capsule radius = 42 cm + skin 2 cm + requested combat readability margin
    return FrontExt + 44.f + FMath::Max(0.f, ExtraMarginCm);
}

FVector UEntityContactSubsystem::FindSafeNonOverlappingSpot(const ACharacter* Mover, const FVector& DesiredLoc) const
{
    const UWorld* World = GetWorld();
    const UCapsuleComponent* Cap = IsValid(Mover) ? Mover->GetCapsuleComponent() : nullptr;
    if (!World || !Cap) return DesiredLoc;

    const float SelfR = Cap->GetScaledCapsuleRadius();
    const float HalfH = Cap->GetScaledCapsuleHalfHeight();
    const FRegisteredContactEntity* SelfEntry = FindEntity(Mover);
    const float SelfBroad = SelfEntry ? SelfEntry->Profile.BroadphaseRadiusCm : SelfR;

    auto OverlapsLivingEntity = [&](const FVector& Pos) -> bool
    {
        for (const FRegisteredContactEntity& E : Entities)
        {
            const ACharacter* Other = E.Character.Get();
            if (!IsValid(Other) || Other == Mover || !E.Profile.bEnabled || !IsContactEntityAlive(Other)) continue;
            if (FMath::Abs(Other->GetActorLocation().Z - Pos.Z) > HalfH + 95.f) continue;
            const float MinDist = SelfBroad + E.Profile.BroadphaseRadiusCm - 8.f;
            if (FVector::DistSquared2D(Pos, Other->GetActorLocation()) < MinDist * MinDist)
            {
                return true;
            }
        }
        return false;
    };

    if (!OverlapsLivingEntity(DesiredLoc)) return DesiredLoc;

    // Sample 8-direction ring offsets around DesiredLoc to find a wall-free, non-overlapping floor spot.
    FCollisionResponseContainer HardOnly = Cap->GetCollisionResponseToChannels();
    HardOnly.SetResponse(ECC_Pawn, ECR_Ignore);
    const FCollisionResponseParams HardResp(HardOnly);
    const FCollisionShape Shape = FCollisionShape::MakeCapsule(SelfR, FMath::Max(SelfR, HalfH - 2.f));
    FCollisionQueryParams Q(SCENE_QUERY_STAT(EntityContactSafeTeleport), false, Mover);

    const float TryRadii[] = { SelfBroad + 58.f, SelfBroad + 95.f, SelfBroad + 135.f };
    for (const float R : TryRadii)
    {
        for (int32 DirIdx = 0; DirIdx < 8; ++DirIdx)
        {
            const float Ang = DirIdx * (PI * 0.25f);
            const FVector Cand = DesiredLoc + FVector(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R, 0.f);
            if (OverlapsLivingEntity(Cand)) continue;
            if (World->OverlapBlockingTestByChannel(Cand, FQuat::Identity, Cap->GetCollisionObjectType(), Shape, Q, HardResp))
                continue;
            return Cand;
        }
    }
    return DesiredLoc;
}
