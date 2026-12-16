#include "BlueCrystalResearcher.h"
#include "BlueCrystalResearcherAttacks.h"
#include "BlueCrystalShardProjectile.h"
#include "DemolisherBombProjectile.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSFrostSurfaceMesh.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Particles/ParticleSystem.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "CompGeom/ConvexHull3.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshModel.h"
#endif

namespace
{
constexpr TCHAR ResearcherMeshPath[]          = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Meshes/SK_BlueCrystalResearcher.SK_BlueCrystalResearcher");
constexpr TCHAR ResearcherSoftPhysMatPath[]   = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_SoftBody.PM_CrystalResearcher_SoftBody");
constexpr TCHAR ResearcherRigidPhysMatPath[]  = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_RigidCrystal.PM_CrystalResearcher_RigidCrystal");
constexpr TCHAR ResearcherNeedleMeshPath[]    = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_Needle.SM_CrystalResearcher_Needle");
constexpr TCHAR ResearcherVeinSpikeMeshPath[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_VeinSpike.SM_CrystalResearcher_VeinSpike");
constexpr TCHAR ResearcherHeadDebrisPath[]    = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_HeadDebris.SM_CrystalResearcher_HeadDebris");
constexpr TCHAR ResearcherIdleAnimPath[]      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_Idle.A_CrystalResearcher_Idle");
constexpr TCHAR ResearcherWalkAnimPath[]      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_Walk.A_CrystalResearcher_Walk");
constexpr TCHAR ResearcherNeedleAnimPath[]    = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_NeedleVolley.A_CrystalResearcher_NeedleVolley");
constexpr TCHAR ResearcherVeinAnimPath[]      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_VeinErupt.A_CrystalResearcher_VeinErupt");
constexpr TCHAR ResearcherPulseAnimPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_ResonancePulse.A_CrystalResearcher_ResonancePulse");
constexpr TCHAR ResearcherHitAnimPath[]       = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_Hit.A_CrystalResearcher_Hit");
constexpr TCHAR ResearcherStaggerAnimPath[]   = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_Stagger.A_CrystalResearcher_Stagger");
constexpr TCHAR ResearcherDeathAnimPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Animations/A_CrystalResearcher_Death.A_CrystalResearcher_Death");
constexpr TCHAR ResearcherChargeSfxPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_NeedleCharge.S_CrystalResearcher_NeedleCharge");
constexpr TCHAR ResearcherFireSfxPath[]       = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_NeedleFire.S_CrystalResearcher_NeedleFire");
constexpr TCHAR ResearcherVeinSfxPath[]       = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
constexpr TCHAR ResearcherPulseSfxPath[]      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
constexpr TCHAR ResearcherDeathSfxPath[]      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_DeathShatter.S_CrystalResearcher_DeathShatter");
constexpr TCHAR SharedIceImpactParticlePath[] = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
constexpr TCHAR SharedIceShardMeshPath[]      = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
constexpr TCHAR SharedIceHeartMatPath[]       = TEXT("/Game/Skills/IceSpike/FrostV2/M_IceSpikeHeartV3.M_IceSpikeHeartV3");
constexpr TCHAR SharedIceWallSlamNiagara[]    = TEXT("/Game/Skills/IceWall/SlamV3/NS_IceWallLanding.NS_IceWallLanding");

constexpr float NeedleFireTimes[3] = {0.72f, 0.92f, 1.12f};
} // namespace

ABlueCrystalResearcher::ABlueCrystalResearcher(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    // Scaled 1.12x lanky male youth silhouette (~198 cm tall) -> fits humanoid & QuarryCavern NavData cleanly!
    GetCapsuleComponent()->InitCapsuleSize(40.f, 96.f);
    BareSkullCapsuleRadius = 40.f;
    BareSkullCapsuleHalfHeight = 96.f;

    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("BlueCrystalResearcher"));
    Tags.Add(TEXT("KnockdownImmune"));

    // Lv6 Elite Caster stats (ranged sapphire crystal controller)
    Level = 6;
    Rank = EMonsterRank::Elite;
    MaxHealth = Health = 520.f;
    AttackDamage = 34.f;
    WalkSpeed = 205.f;
    // Exact match to fixed in-place A_CrystalResearcher_Walk measured stance speed (118.8 cm/s -> zero foot skating!)
    AnimationWalkSpeed = 119.f;
    AggroRadius = 2300.f;
    LeashRadius = 4200.f;
    AttackRange = PulseTriggerRange / MonsterCombatTuning::AttackDistanceScale;
    MeleeReachGraceCM = 20.f;
    ContactTime = PulseBurstTime;
    ContactEnd = PulseBurstTime + 0.14f;
    SwingSoundTime = 0.25f;
    RecoveryTime = 0.65f;
    CorpseSeconds = 15.f;
    ExperienceReward = 260;

    // Hybrid Post-Death Ragdoll: 21 soft-body humanoid limbs/coat tails + 19 unconstrained hard rigid-body crystal chunks!
    bHelmetBlocksFirstHeadshot = false;
    bDeathRagdoll = true;
    if (Knockdown) Knockdown->bEnabled = false;
    if (Combat) Combat->DizzyPlayRate = 1.0f;

    GetCharacterMovement()->RotationRate = FRotator(0.f, 540.f, 0.f);
    GetCharacterMovement()->MaxAcceleration = 850.f;
    GetCharacterMovement()->BrakingDecelerationWalking = 950.f;
    ArcPathing.ArcStrength = 0.14f;
    AnimationBlendSeconds = 0.28f;

    MinerBodyMaterial = nullptr;
    MinerHeadMaterial = nullptr;
    MinerHandMaterial = nullptr;
    EmergeClip = nullptr;
    AttackSound = nullptr;

    if (GetMesh()) GetMesh()->SetReceivesDecals(false);

    // Disable inherited bipedal miner props & lights (zero point/spot lights per ue5-lighting-workflow!)
    if (MinerHelmet)
    {
        MinerHelmet->SetStaticMesh(nullptr);
        MinerHelmet->bEnableHelmetHitbox = false;
        MinerHelmet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        MinerHelmet->SetVisibility(false);
        MinerHelmet->SetHiddenInGame(true);
    }
    if (HeadlampLight)
    {
        HeadlampLight->SetIntensity(0.f);
        HeadlampLight->SetVisibility(false);
        HeadlampLight->SetComponentTickEnabled(false);
    }
    if (PrimaryWeaponMesh)
    {
        PrimaryWeaponMesh->SetStaticMesh(nullptr);
        PrimaryWeaponMesh->SetVisibility(false);
        PrimaryWeaponMesh->SetHiddenInGame(true);
    }

    auto MakeHoverNeedle = [&](const TCHAR* CompName) -> UStaticMeshComponent*
    {
        auto* Comp = CreateDefaultSubobject<UStaticMeshComponent>(CompName);
        Comp->SetupAttachment(RootComponent);
        Comp->SetAbsolute(true, true, true);
        Comp->SetMobility(EComponentMobility::Movable);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetGenerateOverlapEvents(false);
        Comp->SetCanEverAffectNavigation(false);
        Comp->SetCastShadow(false);
        Comp->bReceivesDecals = false;
        Comp->SetVisibleInRayTracing(false);
        Comp->bAffectDistanceFieldLighting = false;
        Comp->SetCullDistance(5000.f);
        Comp->SetVisibility(false);
        return Comp;
    };
    HoverNeedle0 = MakeHoverNeedle(TEXT("HoverNeedle0"));
    HoverNeedle1 = MakeHoverNeedle(TEXT("HoverNeedle1"));
    HoverNeedle2 = MakeHoverNeedle(TEXT("HoverNeedle2"));

    // Ground warning ring for Resonance Pulse anti-melee radial burst (R=380 cm)
    PulseWarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("PulseWarningRing"));
    PulseWarningRing->SetupAttachment(RootComponent);
    PulseWarningRing->SetAbsolute(true, true, true);
    PulseWarningRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    PulseWarningRing->SetGenerateOverlapEvents(false);
    PulseWarningRing->SetCanEverAffectNavigation(false);
    PulseWarningRing->SetCastShadow(false);
    PulseWarningRing->bReceivesDecals = false;
    PulseWarningRing->SetVisibleInRayTracing(false);
    PulseWarningRing->bAffectDistanceFieldLighting = false;
    PulseWarningRing->SetCullDistance(5500.f);
    PulseWarningRing->SetVisibility(false);

    // Subtle cold mineral whisper & crisp boot stride cadence
    IdleVoiceVolume = 0.32f;
    IdleVoicePitchMin = 0.84f;
    IdleVoicePitchMax = 0.94f;
    IdleVoiceFalloffCM = 880.f;
    ChaseSoundCooldown = 11.0f;
    ChaseSoundVolume = 0.28f;
    ChaseSoundPitchMin = 0.82f;
    ChaseSoundPitchMax = 0.92f;
    StepStrideDistanceCM = 92.f;
    MinStepIntervalSeconds = 0.38f;
    StepSoundVolume = 0.26f;
    StepPitchMin = 0.88f;
    StepPitchMax = 1.02f;
    StepFalloffDistanceCM = 900.f;
    if (BodyVoice)
    {
        BodyVoice->VolumeMultiplier = IdleVoiceVolume;
        BodyVoice->AttenuationOverrides.AttenuationShapeExtents = FVector(120.f, 0.f, 0.f);
        BodyVoice->AttenuationOverrides.FalloffDistance = IdleVoiceFalloffCM;
    }
    if (StepVoice) StepVoice->AttenuationOverrides.FalloffDistance = StepFalloffDistanceCM;

    ConfigureEquipmentLights();
}

void ABlueCrystalResearcher::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
    Out.AddUnique(FSoftObjectPath(ResearcherMeshPath));
    Out.AddUnique(FSoftObjectPath(ResearcherSoftPhysMatPath));
    Out.AddUnique(FSoftObjectPath(ResearcherRigidPhysMatPath));
    Out.AddUnique(FSoftObjectPath(ResearcherIdleAnimPath));
    Out.AddUnique(FSoftObjectPath(ResearcherWalkAnimPath));
    Out.AddUnique(FSoftObjectPath(ResearcherNeedleAnimPath));
    Out.AddUnique(FSoftObjectPath(ResearcherVeinAnimPath));
    Out.AddUnique(FSoftObjectPath(ResearcherPulseAnimPath));
    Out.AddUnique(FSoftObjectPath(ResearcherHitAnimPath));
    Out.AddUnique(FSoftObjectPath(ResearcherStaggerAnimPath));
    Out.AddUnique(FSoftObjectPath(ResearcherDeathAnimPath));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(ResearcherNeedleMeshPath));
        Out.AddUnique(FSoftObjectPath(ResearcherVeinSpikeMeshPath));
        Out.AddUnique(FSoftObjectPath(ResearcherHeadDebrisPath));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_Crystal.MI_CrystalResearcher_Crystal")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_HostRock.MI_CrystalResearcher_HostRock")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_PropNeedle.MI_CrystalResearcher_PropNeedle")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_PropSpike.MI_CrystalResearcher_PropSpike")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_PropDebris.MI_CrystalResearcher_PropDebris")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_Skin.M_CrystalResearcher_Skin")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_Coat.M_CrystalResearcher_Coat")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_Shirt.M_CrystalResearcher_Shirt")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_Trousers.M_CrystalResearcher_Trousers")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_Leather.M_CrystalResearcher_Leather")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_BootUpper.M_CrystalResearcher_BootUpper")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_BootSole.M_CrystalResearcher_BootSole")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_Brass.M_CrystalResearcher_Brass")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/M_CrystalResearcher_VialGlass.M_CrystalResearcher_VialGlass")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal.M_BlueCrystalSpider_Crystal")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock.M_BlueCrystalSpider_HostRock")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave.M_BlueCrystalSpider_Shockwave")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Debris.SM_BlueCrystalSpider_Debris")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust.M_SupportBeam_SlamDust")));
        Out.AddUnique(FSoftObjectPath(ResearcherChargeSfxPath));
        Out.AddUnique(FSoftObjectPath(ResearcherFireSfxPath));
        Out.AddUnique(FSoftObjectPath(ResearcherVeinSfxPath));
        Out.AddUnique(FSoftObjectPath(ResearcherPulseSfxPath));
        Out.AddUnique(FSoftObjectPath(ResearcherDeathSfxPath));
        Out.AddUnique(FSoftObjectPath(SharedIceImpactParticlePath));
        Out.AddUnique(FSoftObjectPath(SharedIceShardMeshPath));
        Out.AddUnique(FSoftObjectPath(SharedIceHeartMatPath));
        Out.AddUnique(FSoftObjectPath(SharedIceWallSlamNiagara));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_01.SM_AZ_GlacierSpire_01")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_02.SM_AZ_GlacierSpire_02")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_03.SM_AZ_GlacierSpire_03")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/AbsoluteZero/SM_AZ_IceFangCluster.SM_AZ_IceFangCluster")));
        Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::SheetMaterialPath));
        Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::SigilMaterialPath));
        Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::InwardMistPath));
        Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::BurstWavePath));
        Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::ShockRingMaterialPath));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalImpact.S_OreSpider_CrystalImpact")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MineZombie_Idle.S_MineZombie_Idle")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")));
    }
}

const TCHAR* ABlueCrystalResearcher::GetResearcherMeshAssetPath() const   { return ResearcherMeshPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherIdleAnimPath() const    { return ResearcherIdleAnimPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherWalkAnimPath() const    { return ResearcherWalkAnimPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherNeedleAnimPath() const  { return ResearcherNeedleAnimPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherVeinAnimPath() const    { return ResearcherVeinAnimPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherPulseAnimPath() const   { return ResearcherPulseAnimPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherHitAnimPath() const     { return ResearcherHitAnimPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherStaggerAnimPath() const { return ResearcherStaggerAnimPath; }
const TCHAR* ABlueCrystalResearcher::GetResearcherDeathAnimPath() const   { return ResearcherDeathAnimPath; }

void ABlueCrystalResearcher::EnsureAssetsLoaded()
{
    if (bMinerAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bMinerAssetsLoaded = true;

    EnsureCommonMinerAudioAndAI();

    if (!VisualMesh) VisualMesh = LoadObject<USkeletalMesh>(nullptr, GetResearcherMeshAssetPath());
    if (!IdleClip) IdleClip = LoadObject<UAnimSequence>(nullptr, GetResearcherIdleAnimPath());
    if (!WalkClip) WalkClip = LoadObject<UAnimSequence>(nullptr, GetResearcherWalkAnimPath());
    if (!NeedleVolleyClip) NeedleVolleyClip = LoadObject<UAnimSequence>(nullptr, GetResearcherNeedleAnimPath());
    if (!VeinEruptClip) VeinEruptClip = LoadObject<UAnimSequence>(nullptr, GetResearcherVeinAnimPath());
    if (!ResonancePulseClip) ResonancePulseClip = LoadObject<UAnimSequence>(nullptr, GetResearcherPulseAnimPath());
    if (!HitReactionClip) HitReactionClip = LoadObject<UAnimSequence>(nullptr, GetResearcherHitAnimPath());
    if (!StaggerClip) StaggerClip = LoadObject<UAnimSequence>(nullptr, GetResearcherStaggerAnimPath());
    if (!DeathClip) DeathClip = LoadObject<UAnimSequence>(nullptr, GetResearcherDeathAnimPath());

    AttackClip = NeedleVolleyClip ? NeedleVolleyClip.Get() : (VeinEruptClip ? VeinEruptClip.Get() : ResonancePulseClip.Get());

    IdleVariants.Reset();    if (IdleClip) IdleVariants.Add(IdleClip);
    WalkVariants.Reset();    if (WalkClip) WalkVariants.Add(WalkClip);
    AttackVariants.Reset();
    HitVariants.Reset();     if (HitReactionClip) HitVariants.Add(HitReactionClip);
    StaggerVariants.Reset(); if (StaggerClip) StaggerVariants.Add(StaggerClip);
    DeathVariants.Reset();   if (DeathClip) DeathVariants.Add(DeathClip);

    // Pre-assign matching 70-bone hit/stun clips so UMonsterCombatComponent::LoadHumanoidStun NEVER loads mismatched nurse clips!
    if (Combat)
    {
        if (HitReactionClip) Combat->HitClip = HitReactionClip;
        if (StaggerClip) Combat->DizzyClip = StaggerClip;
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (UStaticMesh* NeedleAsset = LoadObject<UStaticMesh>(nullptr, ResearcherNeedleMeshPath))
        {
            for (int32 I = 0; I < 3; ++I)
            {
                if (auto* Comp = GetHoverNeedle(I); Comp && !Comp->GetStaticMesh())
                    Comp->SetStaticMesh(NeedleAsset);
            }
        }
        if (!PulseWarningRingMaterial)
            PulseWarningRingMaterial = ADemolisherBombProjectile::ResolveWarningZoneMaterial();
        if (PulseWarningRing && PulseWarningRingMaterial)
            PulseWarningRing->SetMaterial(0, PulseWarningRingMaterial);
        if (!NeedleChargeSound)
            NeedleChargeSound = LoadObject<USoundBase>(nullptr, ResearcherChargeSfxPath);
        if (!NeedleFireSound)
            NeedleFireSound = LoadObject<USoundBase>(nullptr, ResearcherFireSfxPath);
        if (!VeinEruptSound)
            VeinEruptSound = LoadObject<USoundBase>(nullptr, ResearcherVeinSfxPath);
        if (!ResonancePulseSound)
            ResonancePulseSound = LoadObject<USoundBase>(nullptr, ResearcherPulseSfxPath);
        if (!DeathShatterSound)
            DeathShatterSound = LoadObject<USoundBase>(nullptr, ResearcherDeathSfxPath);
        if (!StepSoundA)
        {
            if (USoundBase* WalkSfx = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")))
            {
                StepSoundA = WalkSfx;
                StepSoundB = WalkSfx;
            }
        }
        // Suppress generic humanoid death groan; DeathShatterSound plays inside PresentDeathShatter().
        NurseDeathSound = nullptr;
    }

    AlignVisual();
    AttachEquipment();
}

void ABlueCrystalResearcher::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalResearcher, AttackCue);
    DOREPLIFETIME(ABlueCrystalResearcher, DeathStartServerTime);
}

void ABlueCrystalResearcher::AlignVisual()
{
    // Do NOT call Super::AlignVisual() — SK_BlueCrystalResearcher owns 8 dedicated material slots on the mesh asset!
    if (!VisualMesh || !GetMesh()) return;
    GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    // Authored facing -Y Blender (+Y UE); -90 deg Yaw aligns crystal monolith & boots 0.00 deg with Actor +X.
    GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
    const FBoxSphereBounds Bounds = VisualMesh->GetBounds();
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() : 96.f;
    // Compensate CharacterMovementComponent MIN_FLOOR_DIST (~2 cm capsule hover) so boot soles sit flush on floor!
    GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -HalfH - (Bounds.Origin.Z - Bounds.BoxExtent.Z) - 1.8f));
}

void ABlueCrystalResearcher::AttachEquipment()
{
    // Bare-handed crystal symbiont: zero staff/weapon/helmet attachment.
    HideAllHoverNeedles();
}

void ABlueCrystalResearcher::ConfigureEquipmentLights()
{
    if (HeadlampLight)
    {
        HeadlampLight->SetIntensity(0.f);
        HeadlampLight->SetVisibility(false);
        HeadlampLight->SetComponentTickEnabled(false);
    }
}

void ABlueCrystalResearcher::UpdateEquipmentVisuals(float DeltaSeconds)
{
    // Zero headlamp/point lights on BlueCrystalResearcher.
}

void ABlueCrystalResearcher::ReleaseEquipmentOnDeath()
{
    bPrimaryWeaponDropped = true;
    HideAllHoverNeedles();
    HidePulseWarningRing();
}

void ABlueCrystalResearcher::BeginPlay()
{
    Super::BeginPlay();
    if (Knockdown) Knockdown->bEnabled = false;
    if (Combat)
    {
        if (HitReactionClip) Combat->HitClip = HitReactionClip;
        if (StaggerClip) Combat->DizzyClip = StaggerClip;
    }
    HideAllHoverNeedles();
    HidePulseWarningRing();

    if (State == ENurseState::Dead && DeathStartServerTime > 0.0)
    {
        PresentDeathShatter();
    }
}

void ABlueCrystalResearcher::EndPlay(const EEndPlayReason::Type Reason)
{
    if (GetWorld()) GetWorldTimerManager().ClearTimer(HybridRagdollTimer);
    ReleaseHybridRagdollBudget();
    HideAllHoverNeedles();
    HidePulseWarningRing();
    Super::EndPlay(Reason);
}

void ABlueCrystalResearcher::Tick(float DeltaSeconds)
{
    // Manage dead state cleanly: drive active Hybrid Ragdoll handoff speed clamping without AMinerZombie grounding conflict!
    if (State == ENurseState::Dead)
    {
        ANurseZombie::Tick(DeltaSeconds);
        if (HasAuthority() && DeathStartServerTime < 0.0)
        {
            StartDeathPresentation();
        }
        if (bHybridRagdollSimulating && GetMesh())
        {
            const float SafeDt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
            HybridPhysicsAge += SafeDt;
            auto* BodyMesh = GetMesh();
            MonsterRagdollPhysics::LimitHandoffSpeed(BodyMesh, HybridHandoff, SafeDt);
            if (HybridMuscleDecay.bEnabled)
            {
                MonsterRagdollPhysics::UpdateMuscleDecay(BodyMesh, HybridMuscleDecay, SafeDt);
            }

            float PelvisAboveFloor = 0.f;
            float HeadAboveFloor = 0.f;
            const float TorsoUpAbs = ComputeTorsoVerticality(PelvisAboveFloor, HeadAboveFloor);

            // 1) Active Anti-Vertical Topple Assist (0.20..2.60s):
            //    If the upper torso is still vertical/tilted (>25 deg off floor), nudge spine_03..head smoothly along
            //    DeathToppleDir so a corpse can NEVER balance perpendicular to the ground!
            const float ToppleAssistStart = HybridMuscleDecay.bEnabled ? 0.50f : 0.20f;
            if (HybridPhysicsAge >= ToppleAssistStart && HybridPhysicsAge <= 2.60f && TorsoUpAbs > 0.42f && SafeDt > 1e-4f)
            {
                const FVector ToppleDir = !DeathToppleDir.IsNearlyZero()
                    ? DeathToppleDir
                    : (-GetActorForwardVector()).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
                const FVector ToppleAxis = FVector::CrossProduct(FVector::UpVector, ToppleDir).GetSafeNormal();
                const float Urgency = FMath::Clamp((TorsoUpAbs - 0.35f) / 0.55f, 0.35f, 1.35f);
                static const TPair<const TCHAR*, float> ToppleBones[] = {
                    { TEXT("spine_03"), 0.55f },
                    { TEXT("spine_04"), 0.80f },
                    { TEXT("spine_05"), 1.00f },
                    { TEXT("neck_01"),  1.10f },
                    { TEXT("head"),     1.20f },
                };
                for (const auto& Entry : ToppleBones)
                {
                    if (FBodyInstance* Body = BodyMesh->GetBodyInstance(Entry.Key);
                        Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
                    {
                        Body->AddImpulse(ToppleDir * (240.f * Urgency * Entry.Value * SafeDt), true);
                        Body->AddAngularImpulseInRadians(ToppleAxis * (4.2f * Urgency * Entry.Value * SafeDt), true);
                    }
                }
            }

            // 2) Floor Anti-Tunnel Guard (0.04..3.20s):
            //    Prevent pelvis/thigh/calf/foot from ever sinking vertically beneath thin floor slabs!
            if (bHasDeathFloorZ && HybridPhysicsAge >= 0.04f && HybridPhysicsAge <= 3.20f)
            {
                static const TCHAR* LowerBones[] = {
                    TEXT("pelvis"), TEXT("thigh_l"), TEXT("thigh_r"),
                    TEXT("calf_l"), TEXT("calf_r"), TEXT("foot_l"), TEXT("foot_r")
                };
                for (const TCHAR* BoneName : LowerBones)
                {
                    if (FBodyInstance* Body = BodyMesh->GetBodyInstance(BoneName);
                        Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
                    {
                        const FVector Pos = Body->GetUnrealWorldTransform(false, true).GetLocation();
                        if (Pos.Z < DeathFloorZ - 10.f)
                        {
                            FVector Vel = Body->GetUnrealWorldVelocity();
                            if (Vel.Z < 90.f)
                            {
                                Vel.Z = 140.f;
                                Body->SetLinearVelocity(Vel, false);
                            }
                        }
                    }
                }
            }

            // 3) Verticality-Gated Humanoid Settle Damping + Progressive Rigid-Crystal Settle Brake:
            //    - Humanoid bodies stay ultra-supple until torso is genuinely horizontal (TorsoUpAbs < 0.42),
            //      preventing early damping from ever freezing a vertical upper body!
            //    - All 19 faceted rigid crystals progressively ramp damping after 0.55s and brake residual
            //      floor spin after 0.85s so shards make 1-2 crisp clatters and stop dead still (~1.3-1.8s)!
            const bool bAllowHumanoidRamp = (HybridPhysicsAge > 0.85f && TorsoUpAbs < 0.42f) || (HybridPhysicsAge > 2.85f);
            if (bAllowHumanoidRamp && HumanoidSettleRamp < 1.f)
            {
                HumanoidSettleRamp = FMath::Clamp(HumanoidSettleRamp + SafeDt / 0.85f, 0.f, 1.f);
            }
            const float CrystalRamp = FMath::Clamp((HybridPhysicsAge - 0.55f) / 1.10f, 0.f, 1.f);
            const float SoftLin = HybridMuscleDecay.bEnabled
                ? FMath::Lerp(0.62f, 1.15f, HumanoidSettleRamp)
                : FMath::Lerp(0.03f, 0.65f, HumanoidSettleRamp);
            const float SoftAng = HybridMuscleDecay.bEnabled
                ? FMath::Lerp(2.05f, 3.10f, HumanoidSettleRamp)
                : FMath::Lerp(0.06f, 1.65f, HumanoidSettleRamp);
            const float CoatLin = FMath::Lerp(0.28f, 1.05f, HumanoidSettleRamp);
            const float CoatAng = FMath::Lerp(0.65f, 2.30f, HumanoidSettleRamp);
            const float CrysLin = FMath::Lerp(0.16f, 1.85f, CrystalRamp);
            const float CrysAng = FMath::Lerp(0.42f, 5.60f, CrystalRamp);

            if (const UPhysicsAsset* PA = BodyMesh->GetPhysicsAsset())
            {
                for (const USkeletalBodySetup* Setup : PA->SkeletalBodySetups)
                {
                    if (!Setup || Setup->BoneName == TEXT("root")) continue;
                    FBodyInstance* Body = BodyMesh->GetBodyInstance(Setup->BoneName);
                    if (!Body || !Body->IsValidBodyInstance() || !Body->IsInstanceSimulatingPhysics()) continue;

                    if (IsRigidCrystalBone(Setup->BoneName))
                    {
                        if (CrystalRamp > 0.f)
                        {
                            Body->LinearDamping = CrysLin;
                            Body->AngularDamping = CrysAng;
                            Body->UpdateDampingProperties();
                        }
                        if (HybridPhysicsAge >= 0.85f && SafeDt > 1e-4f)
                        {
                            const FVector Pos = Body->GetUnrealWorldTransform(false, true).GetLocation();
                            const bool bNearFloor = !bHasDeathFloorZ || (Pos.Z <= DeathFloorZ + 52.f);
                            const FVector LinV = Body->GetUnrealWorldVelocity();
                            const FVector AngV = Body->GetUnrealWorldAngularVelocityInRadians();
                            const float LinSq = float(LinV.SizeSquared());
                            const float AngSq = float(AngV.SizeSquared());
                            if (bNearFloor && LinSq < FMath::Square(36.f) && AngSq < FMath::Square(3.6f))
                            {
                                if (HybridPhysicsAge >= 1.10f && LinSq < FMath::Square(10.f) && AngSq < FMath::Square(0.65f))
                                {
                                    Body->SetLinearVelocity(FVector::ZeroVector, false);
                                    Body->SetAngularVelocityInRadians(FVector::ZeroVector, false);
                                    Body->PutInstanceToSleep();
                                }
                                else
                                {
                                    const float LinDecay = FMath::Exp(-5.5f * SafeDt);
                                    const float AngDecay = FMath::Exp(-10.5f * SafeDt);
                                    Body->SetLinearVelocity(LinV * LinDecay, false);
                                    Body->SetAngularVelocityInRadians(AngV * AngDecay, false);
                                }
                            }
                        }
                    }
                    else if (HumanoidSettleRamp > 0.f)
                    {
                        const bool bCoat = IsSoftCoatBone(Setup->BoneName);
                        Body->LinearDamping = bCoat ? CoatLin : SoftLin;
                        Body->AngularDamping = bCoat ? CoatAng : SoftAng;
                        Body->UpdateDampingProperties();
                    }
                }
            }
        }
        return;
    }

    Super::Tick(DeltaSeconds);

    // ANurseZombie::Tick transitions Attack -> Recovery directly without SetState(Recovery),
    // and Combat::FinishReaction transitions Stagger -> Recovery; cleanly blend ANY combat/reaction clip back to Idle/Walk!
    if (State == ENurseState::Recovery)
    {
        HideAllHoverNeedles();
        HidePulseWarningRing();
        if (auto* Animation = GetBlendedAnimation(); Animation && IdleClip)
        {
            const bool bPlayingNonLoopAction = !Animation->bLooping
                || Animation->ActiveClip == NeedleVolleyClip
                || Animation->ActiveClip == VeinEruptClip
                || Animation->ActiveClip == ResonancePulseClip
                || Animation->ActiveClip == HitReactionClip
                || Animation->ActiveClip == StaggerClip;
            if (bPlayingNonLoopAction && Animation->ActiveClip != IdleClip)
            {
                FMonsterClipTransition Settings;
                Settings.InitialPlayRate = 1.f;
                const float Blend = ComputeTransitionBlendSeconds(Animation->ActiveClip, IdleClip, true);
                Animation->TransitionTo(IdleClip, true, false, Blend, Settings);
                Animation->SetLocomotionRate(1.f);
            }
        }
    }

    // Smooth Walk <-> Idle hysteresis using REAL ground displacement so wall/corner stalls NEVER moonwalk in place!
    UpdateResearcherLocomotionTransition(DeltaSeconds);

    // Remote client exact attack timeline sync using replicated StartServerTime (guards packet reorder & stale cues)
    if (!HasAuthority() && State == ENurseState::Attack && AttackCue.Serial != 0 && AttackCue.Serial == HandledCueSerial && AttackCue.StartServerTime > 0.0)
    {
        const double CueAge = CurrentSyncedServerTime() - AttackCue.StartServerTime;
        if (CueAge >= -0.15 && CueAge <= double(GetAttackDuration()) + 0.5)
        {
            const float SyncedElapsed = FMath::Clamp(float(CueAge), 0.f, GetAttackDuration());
            SetAttackAnimationTime(SyncedElapsed);
        }
    }

    if (HasAuthority() && State == ENurseState::Attack)
    {
        APawn* AimTarget = LockedTarget.IsValid() ? LockedTarget.Get() : CombatTarget();
        if (IsValid(AimTarget))
        {
            if (ActiveSkill == EResearcherSkillKind::NeedleVolley && !bNeedleFired[2])
            {
                const float DownGrav = GetWorld() ? (FMath::Abs(GetWorld()->GetGravityZ()) * 0.08f) : 78.4f;
                const FVector Origin = GetActorLocation() + FVector(0.f, 0.f, 44.f);
                const FVector BaseAim = VillageDefenseCombat::Aim(AimTarget, Origin);
                const FVector LeadPt = MonsterSpellAim::LaunchAim(this, AimTarget, Origin, BaseAim, NeedleSpeed, NeedleMaxRange + 400.f, DownGrav);
                FaceAimPoint(LeadPt, DeltaSeconds, 460.f);
            }
            else if (ActiveSkill == EResearcherSkillKind::VeinErupt && !bVeinSpawned && ActiveAttackTime < 0.82f)
            {
                const float LeadSec = FMath::Max(0.10f, VeinSlamTime - ActiveAttackTime) + 0.84f;
                const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, AimTarget, LeadSec, 400.f, 0.86f);
                FaceAimPoint(LeadPt, DeltaSeconds, 400.f);
            }
            else if (ActiveSkill == EResearcherSkillKind::ResonancePulse && !bPulseDetonated && ActiveAttackTime < 0.45f)
            {
                const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, AimTarget, FMath::Max(0.10f, PulseBurstTime - ActiveAttackTime), 160.f, 0.78f);
                FaceAimPoint(LeadPt, DeltaSeconds, 340.f);
            }
        }
    }
}

void ABlueCrystalResearcher::FaceAimPoint(const FVector& WorldPoint, float DeltaSeconds, float TurnRateDeg)
{
    if (!HasAuthority() || State == ENurseState::Dead || State == ENurseState::Stagger) return;
    const FVector ToTarget = WorldPoint - GetActorLocation();
    if (ToTarget.SizeSquared2D() < 16.f) return;
    const float DesiredYaw = ToTarget.Rotation().Yaw;
    const float CurrentYaw = GetActorRotation().Yaw;
    const float NextYaw = FMath::FixedTurn(CurrentYaw, DesiredYaw, FMath::Max(60.f, TurnRateDeg) * FMath::Max(0.f, DeltaSeconds));
    SetActorRotation(FRotator(0.f, NextYaw, 0.f));
}

UStaticMeshComponent* ABlueCrystalResearcher::GetHoverNeedle(int32 Index) const
{
    if (Index == 0) return HoverNeedle0.Get();
    if (Index == 1) return HoverNeedle1.Get();
    if (Index == 2) return HoverNeedle2.Get();
    return nullptr;
}

FVector ABlueCrystalResearcher::ComputeHoverNeedleWorldPos(int32 Index, float ElapsedSec) const
{
    const FVector Fwd = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
    const FVector Right = GetActorRightVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::RightVector);
    // Fan 3 floating needles in a menacing arc flanking the raised left sapphire crystal arm (-Right = character left!)
    const FVector BaseOrigin = GetActorLocation() + FVector(0.f, 0.f, 44.f);
    static const FVector LocalOffsets[3] = {
        FVector(58.f, -38.f,  26.f), // Upper-inner needle
        FVector(68.f, -60.f,   4.f), // Center-outer lead needle
        FVector(54.f, -44.f, -18.f), // Lower-inner needle
    };
    const int32 Clamped = FMath::Clamp(Index, 0, 2);
    const FVector O = LocalOffsets[Clamped];
    const float Bob = FMath::Sin(ElapsedSec * 7.5f + Clamped * 2.1f) * 3.8f;
    return BaseOrigin + Fwd * O.X + Right * O.Y + FVector(0.f, 0.f, O.Z + Bob);
}

void ABlueCrystalResearcher::UpdateHoverNeedles(float ElapsedSec)
{
    if (GetNetMode() == NM_DedicatedServer || State != ENurseState::Attack || ActiveSkill != EResearcherSkillKind::NeedleVolley)
    {
        HideAllHoverNeedles();
        return;
    }

    FVector AimDir = GetActorForwardVector().GetSafeNormal();
    if (APawn* T = LockedTarget.IsValid() ? LockedTarget.Get() : CombatTarget(); IsValid(T))
    {
        const FVector Origin = GetActorLocation() + FVector(0.f, 0.f, 44.f);
        const FVector BasePt = VillageDefenseCombat::Aim(T, Origin);
        const float DownGrav = GetWorld() ? (FMath::Abs(GetWorld()->GetGravityZ()) * 0.08f) : 78.4f;
        const FVector AimPt = MonsterSpellAim::LaunchAim(this, T, Origin, BasePt, NeedleSpeed, NeedleMaxRange + 400.f, DownGrav);
        AimDir = (AimPt - Origin).GetSafeNormal(UE_SMALL_NUMBER, AimDir);
    }
    const FRotator AimRot = AimDir.Rotation();

    for (int32 I = 0; I < 3; ++I)
    {
        auto* Comp = GetHoverNeedle(I);
        if (!Comp) continue;
        const float AppearAt = 0.14f + I * 0.08f;
        const bool bShow = (ElapsedSec >= AppearAt) && (ElapsedSec < NeedleFireTimes[I]) && !bNeedleFired[I];
        Comp->SetVisibility(bShow, false);
        if (bShow)
        {
            const float GrowU = FMath::Clamp((ElapsedSec - AppearAt) / 0.18f, 0.08f, 1.f);
            const float EaseScale = 1.f - FMath::Pow(1.f - GrowU, 2.5f);
            Comp->SetWorldLocationAndRotation(ComputeHoverNeedleWorldPos(I, ElapsedSec), AimRot);
            Comp->SetWorldScale3D(FVector(EaseScale * 0.92f));
        }
    }
}

void ABlueCrystalResearcher::HideAllHoverNeedles()
{
    for (int32 I = 0; I < 3; ++I)
    {
        if (auto* Comp = GetHoverNeedle(I)) Comp->SetVisibility(false, false);
    }
}

void ABlueCrystalResearcher::ShowPulseWarningRing(float RadiusCM, float Progress)
{
    if (GetNetMode() == NM_DedicatedServer || !PulseWarningRing || !PulseWarningRingMaterial) return;
    if (!bPulseWarningBuilt)
    {
        bPulseWarningBuilt = true;
        ADemolisherBombProjectile::BuildGroundWarningSurface(
            GetWorld(), this, GetActorLocation(), FVector::UpVector, false, RadiusCM, PulseWarningRing);
    }
    if (PulseWarningRing->IsVisible())
    {
        ADemolisherBombProjectile::UpdateGroundWarningMaterial(PulseWarningRing, Progress, 0.85f, RadiusCM);
    }

    // Inward cryo suction windup contrasting with the violent 360-deg outward shard detonation
    const FVector FocusPos = GetActorLocation() + FVector(0.f, 0.f, 28.f);
    if (!PulseInwardMist && GetWorld())
    {
        if (UNiagaraSystem* MistSys = LoadObject<UNiagaraSystem>(nullptr, FrostSurfaceMesh::InwardMistPath))
        {
            PulseInwardMist = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                GetWorld(), MistSys, FocusPos, FRotator::ZeroRotator, FVector::OneVector, false, false);
            if (PulseInwardMist)
            {
                PulseInwardMist->SetCastShadow(false);
                PulseInwardMist->SetVariablePosition(TEXT("User.Center"), FocusPos);
                PulseInwardMist->SetVariableFloat(TEXT("User.Progress"), Progress);
                PulseInwardMist->SetVariableFloat(TEXT("User.Strength"), 0.85f);
                PulseInwardMist->SetVariableFloat(TEXT("User.Radius"), FMath::Min(380.f, RadiusCM * 0.92f));
                PulseInwardMist->SetVariableFloat(TEXT("User.Synergy"), 1.f);
                PulseInwardMist->Activate(true);
            }
        }
    }
    if (PulseInwardMist)
    {
        PulseInwardMist->SetWorldLocation(FocusPos);
        PulseInwardMist->SetVariablePosition(TEXT("User.Center"), FocusPos);
        PulseInwardMist->SetVariableFloat(TEXT("User.Progress"), Progress);
        PulseInwardMist->SetVariableFloat(TEXT("User.Strength"), FMath::Lerp(0.85f, 1.45f, Progress));
    }
}

void ABlueCrystalResearcher::HidePulseWarningRing()
{
    bPulseWarningBuilt = false;
    if (PulseWarningRing) PulseWarningRing->SetVisibility(false);
    if (PulseInwardMist)
    {
        PulseInwardMist->SetVariableFloat(TEXT("User.Strength"), 0.f);
        PulseInwardMist->Deactivate();
        PulseInwardMist->DestroyComponent();
        PulseInwardMist = nullptr;
    }
}

bool ABlueCrystalResearcher::HasClearSight(const APawn* Victim) const
{
    if (!IsValid(Victim) || !GetWorld()) return false;
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(CrystalResearcherSight), false, this);
    Query.AddIgnoredActor(Victim);
    Query.AddIgnoredActor(MonsterTargeting::ContactBody(Victim));
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const bool bBlocked = RangedAttackQuery::LineTraceSingle(GetWorld(), this, Hit, GetActorLocation() + FVector(0.f, 0.f, 52.f), Aim, ECC_Visibility, Query);
    const auto* Wall = Cast<AFPSIceWall>(Hit.GetActor());
    return !bBlocked || (Wall && Wall->IsSolid());
}

bool ABlueCrystalResearcher::CanCastPulse(APawn* Victim) const
{
    if (!IsValid(Victim) || !ResonancePulseClip || !AttackCooldownReady()) return false;
    if (!GetWorld() || GetWorld()->GetTimeSeconds() < NextPulseAt) return false;
    if (IceWallCombat::BlockingWall(this, Victim, PulseTriggerRange)) return true;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    return D <= PulseTriggerRange && FMath::Abs(Aim.Z - GetActorLocation().Z) < 185.f && HasClearSight(Victim);
}

bool ABlueCrystalResearcher::CanCastVeinErupt(APawn* Victim) const
{
    if (!IsValid(Victim) || !VeinEruptClip || !AttackCooldownReady()) return false;
    if (!GetWorld() || GetWorld()->GetTimeSeconds() < NextVeinAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    const float EffMin = (GetWorld()->GetTimeSeconds() < NextPulseAt) ? 0.f : VeinMinRange;
    if (D < EffMin || D > VeinMaxRange || FMath::Abs(Aim.Z - GetActorLocation().Z) > 420.f) return false;
    return HasClearSight(Victim);
}

bool ABlueCrystalResearcher::CanCastNeedleVolley(APawn* Victim) const
{
    if (!IsValid(Victim) || !NeedleVolleyClip || !AttackCooldownReady()) return false;
    if (!GetWorld() || GetWorld()->GetTimeSeconds() < NextNeedleAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    // Allow point-blank needle cast down to 0 cm when anti-melee Pulse is on cooldown so researcher NEVER stalls!
    const float EffMin = (GetWorld()->GetTimeSeconds() < NextPulseAt) ? 0.f : NeedleMinRange;
    if (D < EffMin || D > NeedleMaxRange || FMath::Abs(Aim.Z - GetActorLocation().Z) > 440.f) return false;
    return HasClearSight(Victim);
}

bool ABlueCrystalResearcher::CanAttackTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack) return false;
    return CanCastPulse(Victim) || CanCastVeinErupt(Victim) || CanCastNeedleVolley(Victim);
}

float ABlueCrystalResearcher::CombatStoppingRange() const
{
    APawn* TargetPawn = CombatTarget();
    if (VillageDefenseCombat::IsRaidTarget(this, TargetPawn))
        return FMath::Max(160.f, PulseTriggerRange - 45.f);
    if (IsValid(TargetPawn) && !HasClearSight(TargetPawn))
        return 95.f;
    // Caster spacing: hold crisp mid-range firing band (~780..1080 cm) when ranged casts are available
    if (GetWorld() && (GetWorld()->GetTimeSeconds() >= NextNeedleAt || GetWorld()->GetTimeSeconds() >= NextVeinAt))
    {
        return 920.f;
    }
    return 640.f;
}

UAnimSequence* ABlueCrystalResearcher::ResolveSkillClip(EResearcherSkillKind Kind) const
{
    if (Kind == EResearcherSkillKind::VeinErupt && VeinEruptClip) return VeinEruptClip.Get();
    if (Kind == EResearcherSkillKind::ResonancePulse && ResonancePulseClip) return ResonancePulseClip.Get();
    if (NeedleVolleyClip) return NeedleVolleyClip.Get();
    return AttackClip.Get();
}

bool ABlueCrystalResearcher::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim) || !GetWorld()) return false;

    // Priority: 1) Anti-melee Resonance Pulse when closed on; 2) Vein Erupt at mid-range; 3) 3-shot Needle Volley!
    EResearcherSkillKind Chosen = EResearcherSkillKind::NeedleVolley;
    if (CanCastPulse(Victim))
    {
        Chosen = EResearcherSkillKind::ResonancePulse;
    }
    else if (CanCastVeinErupt(Victim) && (!CanCastNeedleVolley(Victim) || FMath::FRand() < 0.48f))
    {
        Chosen = EResearcherSkillKind::VeinErupt;
    }
    else if (CanCastNeedleVolley(Victim))
    {
        Chosen = EResearcherSkillKind::NeedleVolley;
    }
    else
    {
        return false;
    }

    ActiveSkill = Chosen;
    bChargeAudioPlayed = false;
    bNeedleFired[0] = bNeedleFired[1] = bNeedleFired[2] = false;
    bVeinSpawned = false;
    bPulseDetonated = false;
    LockedTarget = Victim;
    LockedAimLoc = VillageDefenseCombat::Aim(Victim, GetActorLocation());

    AttackClip = ResolveSkillClip(Chosen);
    SwingAttackSound = nullptr; // Dedicated crystal SFX driven at exact animation keyframes
    RecoveryTime = (Chosen == EResearcherSkillKind::ResonancePulse) ? 0.72f : 0.62f;

    const double Now = GetWorld()->GetTimeSeconds();
    if (Chosen == EResearcherSkillKind::ResonancePulse) NextPulseAt = Now + PulseCooldown;
    else if (Chosen == EResearcherSkillKind::VeinErupt) NextVeinAt = Now + VeinCooldown;
    else NextNeedleAt = Now + NeedleCooldown;

    AttackCue.Serial = static_cast<uint8>(AttackCue.Serial + 1);
    if (AttackCue.Serial == 0) AttackCue.Serial = 1;
    AttackCue.SkillKind = static_cast<uint8>(Chosen);
    AttackCue.StartServerTime = CurrentSyncedServerTime();
    HandledCueSerial = AttackCue.Serial;
    ForceNetUpdate();
    return true;
}

void ABlueCrystalResearcher::OnRep_AttackCue()
{
    if (HasAuthority() || AttackCue.Serial == 0 || AttackCue.Serial == HandledCueSerial) return;
    HandledCueSerial = AttackCue.Serial;
    ActiveSkill = static_cast<EResearcherSkillKind>(FMath::Clamp<uint8>(AttackCue.SkillKind, 0, 2));
    bChargeAudioPlayed = false;
    bNeedleFired[0] = bNeedleFired[1] = bNeedleFired[2] = false;
    bVeinSpawned = false;
    bPulseDetonated = false;
    AttackClip = ResolveSkillClip(ActiveSkill);
    if (State == ENurseState::Attack && AttackClip)
    {
        // Always restart cleanly even when Recovery was coalesced on a laggy client repeating the same skill!
        StartStateAnimation(AttackClip, false);
        if (AttackCue.StartServerTime > 0.0)
        {
            const float SyncedElapsed = FMath::Clamp(float(CurrentSyncedServerTime() - AttackCue.StartServerTime), 0.f, GetAttackDuration());
            SetAttackAnimationTime(SyncedElapsed);
        }
    }
}

float ABlueCrystalResearcher::GetAttackDuration() const
{
    if (UAnimSequence* Clip = ResolveSkillClip(ActiveSkill)) return Clip->GetPlayLength();
    return 1.60f;
}

float ABlueCrystalResearcher::ComputeTransitionBlendSeconds(const UAnimSequence* FromClip, const UAnimSequence* ToClip, bool bToLoop) const
{
    if (!FromClip || !ToClip || FromClip == ToClip) return 0.12f;

    const bool bFromWalk = (FromClip == WalkClip);
    const bool bFromIdle = (FromClip == IdleClip);
    const bool bFromAttack = (FromClip == NeedleVolleyClip || FromClip == VeinEruptClip || FromClip == ResonancePulseClip);
    const bool bFromReaction = (FromClip == HitReactionClip || FromClip == StaggerClip);

    const bool bToWalk = (ToClip == WalkClip);
    const bool bToIdle = (ToClip == IdleClip);
    const bool bToNeedle = (ToClip == NeedleVolleyClip);
    const bool bToVein = (ToClip == VeinEruptClip);
    const bool bToPulse = (ToClip == ResonancePulseClip);

    if (bFromWalk && bToIdle) return 0.34f;
    if (bFromIdle && bToWalk) return 0.30f;
    if (bFromWalk && (bToVein || bToNeedle)) return 0.26f;
    if (bFromWalk && bToPulse) return 0.22f;
    if (bFromIdle && bToNeedle) return 0.18f; // NeedleVolley has 0.0 deg Slerp seam to V7 Marionette Idle
    if (bFromIdle && (bToVein || bToPulse)) return 0.24f;
    if (bFromAttack && (bToWalk || bToIdle)) return 0.32f;
    if (bFromReaction && (bToWalk || bToIdle)) return 0.28f;
    if (ToClip == StaggerClip) return 0.14f;
    if (ToClip == HitReactionClip) return 0.10f;
    if (ToClip == DeathClip) return 0.12f;
    return bToLoop ? 0.30f : 0.22f;
}

void ABlueCrystalResearcher::UpdateResearcherLocomotionTransition(float DeltaSeconds)
{
    const FVector CurLoc = GetActorLocation();
    float ActualDispSpeed2D = 0.f;
    if (bHasPrevLocomotionLoc && DeltaSeconds > 1e-4f)
    {
        ActualDispSpeed2D = FVector::Dist2D(CurLoc, PrevLocomotionLoc) / DeltaSeconds;
    }
    PrevLocomotionLoc = CurLoc;
    bHasPrevLocomotionLoc = true;

    const FVector Vel2D(GetVelocity().X, GetVelocity().Y, 0.f);
    const float VelSpeed2D = Vel2D.Size();
    const float MeasuredSpeed2D = FMath::Min(VelSpeed2D, ActualDispSpeed2D * 1.15f);
    SmoothedMoveSpeed2D = FMath::FInterpTo(SmoothedMoveSpeed2D, MeasuredSpeed2D, DeltaSeconds, 12.f);

    if (State != ENurseState::Chase || (Knockdown && Knockdown->IsControlling()))
    {
        ResearcherLowSpeedSec = 0.f;
        return;
    }

    // Pivot briskly toward actual travel direction during sharp U-turns/bypasses so Researcher never slides backward!
    if (HasAuthority() && MeasuredSpeed2D > 24.f)
    {
        const FVector MoveDir = Vel2D.GetSafeNormal();
        const float AlignDot = FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), MoveDir);
        if (AlignDot < 0.45f)
        {
            const float DesiredYaw = MoveDir.Rotation().Yaw;
            const float NextYaw = FMath::FixedTurn(GetActorRotation().Yaw, DesiredYaw, 640.f * FMath::Max(0.f, DeltaSeconds));
            SetActorRotation(FRotator(0.f, NextYaw, 0.f));
        }
    }

    auto* Animation = GetBlendedAnimation();
    if (!Animation) return;

    // Pure visual Walk <-> Idle hysteresis driven by ACTUAL horizontal ground displacement (own timer, never cleared by AMinerZombie::Tick!).
    if (SmoothedMoveSpeed2D < 18.f)
    {
        ResearcherLowSpeedSec += DeltaSeconds;
        if (ResearcherLowSpeedSec >= 0.08f && IdleClip && Animation->ActiveClip != IdleClip)
        {
            FMonsterClipTransition Settings;
            Settings.bContinueOutgoingLoop = (Animation->ActiveClip == WalkClip);
            Settings.InitialPlayRate = 1.f;
            const float Blend = ComputeTransitionBlendSeconds(Animation->ActiveClip, IdleClip, true);
            Animation->TransitionTo(IdleClip, true, false, Blend, Settings);
            Animation->SetLocomotionRate(1.f);
        }
    }
    else
    {
        ResearcherLowSpeedSec = 0.f;
        if (SmoothedMoveSpeed2D >= 28.f && WalkClip && Animation->ActiveClip != WalkClip)
        {
            FMonsterClipTransition Settings;
            Settings.bContinueOutgoingLoop = (Animation->ActiveClip == IdleClip);
            Settings.InitialPlayRate = FMath::Clamp(SmoothedMoveSpeed2D / FMath::Max(1.f, AnimationWalkSpeed), 0.40f, 1.85f);
            const float Blend = ComputeTransitionBlendSeconds(Animation->ActiveClip, WalkClip, true);
            Animation->TransitionTo(WalkClip, true, false, Blend, Settings);
        }
    }
    SetWalkAnimationRate(SmoothedMoveSpeed2D / FMath::Max(1.f, AnimationWalkSpeed));
}

void ABlueCrystalResearcher::SetWalkAnimationRate(float Rate)
{
    auto* Animation = GetBlendedAnimation();
    if (!Animation) return;
    // Never throttle IdleClip down while decelerating or holding position!
    if (Animation->ActiveClip != WalkClip)
    {
        Animation->SetLocomotionRate(1.f);
        return;
    }
    const float SpeedRatio = SmoothedMoveSpeed2D / FMath::Max(1.f, AnimationWalkSpeed);
    Animation->SetLocomotionRate(FMath::Clamp(SpeedRatio, 0.35f, 1.85f));
}

void ABlueCrystalResearcher::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (bEmerging && State != ENurseState::Dead)
        return;

    if (State == ENurseState::Attack)
    {
        bMinerMeleeConsumed = true;
        bSwingSoundPlayed = false;
        ActiveAttackTime = 0.f;
        bChargeAudioPlayed = false;
        bNeedleFired[0] = bNeedleFired[1] = bNeedleFired[2] = false;
        bVeinSpawned = false;
        bPulseDetonated = false;
        HideAllHoverNeedles();
        HidePulseWarningRing();
        Clip = ResolveSkillClip(ActiveSkill);
        if (ActiveSkill == EResearcherSkillKind::ResonancePulse)
        {
            ShowPulseWarningRing(PulseRadius, 0.f);
        }
    }
    else
    {
        HideAllHoverNeedles();
        HidePulseWarningRing();
        if (State == ENurseState::Idle && IdleClip) Clip = IdleClip;
        else if (State == ENurseState::Recovery && IdleClip) Clip = IdleClip;
        else if (State == ENurseState::Chase)
        {
            // NEVER start WalkClip at 0.72x while stationary (caused in-place moonwalking on wall/corner stalls!).
            // Enter IdleClip first and let UpdateResearcherLocomotionTransition blend into Walk once real ground motion >= 28 cm/s!
            Clip = (SmoothedMoveSpeed2D >= 22.f && WalkClip) ? WalkClip.Get() : (IdleClip ? IdleClip.Get() : WalkClip.Get());
        }
        else if (State == ENurseState::Stagger && StaggerClip) Clip = StaggerClip;
    }

    if (auto* Animation = GetBlendedAnimation(); Animation && Clip)
    {
        const UAnimSequence* PrevClip = Animation->ActiveClip;
        // Skip redundant transition onto the same running locomotion loop
        if (bLoop && PrevClip == Clip && Animation->bLooping)
        {
            return;
        }
        FMonsterClipTransition Settings;
        // Keep outgoing Walk/Idle stepping smoothly during crossfade instead of freezing on a stiff snapshot!
        Settings.bContinueOutgoingLoop = (PrevClip == WalkClip || PrevClip == IdleClip);
        if (bLoop && Clip == WalkClip)
        {
            Settings.InitialPlayRate = FMath::Clamp(SmoothedMoveSpeed2D / FMath::Max(1.f, AnimationWalkSpeed), 0.40f, 1.85f);
        }
        else
        {
            Settings.InitialPlayRate = 1.f;
        }
        const float Blend = ComputeTransitionBlendSeconds(PrevClip, Clip, bLoop);
        Animation->TransitionTo(Clip, bLoop, !bLoop, Blend, Settings);
    }
}

void ABlueCrystalResearcher::SetAttackAnimationTime(float Seconds)
{
    Super::SetAttackAnimationTime(Seconds);
    if (State != ENurseState::Attack) return;

    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());

    // 1) Skill: Needle Volley (charge @ 0.12s, staggered fires @ 0.72s / 0.92s / 1.12s; suppress stale late-join cues!)
    if (ActiveSkill == EResearcherSkillKind::NeedleVolley)
    {
        if (!bChargeAudioPlayed && Seconds >= 0.12f)
        {
            bChargeAudioPlayed = true;
            const bool bFreshCue = HasAuthority() || ((Seconds - 0.12f) < 0.25f);
            if (!bIsDedicated && bFreshCue && NeedleChargeSound)
            {
                UGameplayStatics::PlaySoundAtLocation(this, NeedleChargeSound, GetActorLocation() + FVector(0.f, 0.f, 52.f), 0.88f, FMath::FRandRange(0.96f, 1.04f), 0.f, GetCachedSoundAttenuation(1600.f));
            }
        }
        for (int32 I = 0; I < 3; ++I)
        {
            if (!bNeedleFired[I] && Seconds >= NeedleFireTimes[I])
            {
                bNeedleFired[I] = true;
                const bool bFreshCue = HasAuthority() || ((Seconds - NeedleFireTimes[I]) < 0.25f);
                if (!bIsDedicated && bFreshCue)
                {
                    const FVector LaunchPos = ComputeHoverNeedleWorldPos(I, Seconds);
                    if (NeedleFireSound)
                    {
                        UGameplayStatics::PlaySoundAtLocation(this, NeedleFireSound, LaunchPos, 0.96f, FMath::FRandRange(0.95f, 1.03f) + I * 0.03f, 0.f, GetCachedSoundAttenuation(2000.f));
                    }
                    if (UWorld* World = GetWorld())
                    {
                        if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
                        {
                            Fluid->EmitColdImpact(LaunchPos, GetActorForwardVector());
                        }
                    }
                }
                if (HasAuthority())
                {
                    FireSingleCrystalNeedle(I);
                }
            }
        }
        if (!bIsDedicated)
        {
            UpdateHoverNeedles(Seconds);
        }
        return;
    }

    // 2) Skill: Vein Erupt (charge hum @ 0.16s, right-arm ground slam @ 0.90s -> 4 cascading floor crystal spikes)
    if (ActiveSkill == EResearcherSkillKind::VeinErupt)
    {
        if (!bChargeAudioPlayed && Seconds >= 0.16f)
        {
            bChargeAudioPlayed = true;
            const bool bFreshCue = HasAuthority() || ((Seconds - 0.16f) < 0.25f);
            if (!bIsDedicated && bFreshCue && NeedleChargeSound)
            {
                UGameplayStatics::PlaySoundAtLocation(this, NeedleChargeSound, GetActorLocation() + FVector(0.f, 0.f, 40.f), 0.76f, 0.78f, 0.f, GetCachedSoundAttenuation(1500.f));
            }
        }
        if (!bVeinSpawned && Seconds >= VeinSlamTime)
        {
            bVeinSpawned = true;
            const bool bFreshCue = HasAuthority() || ((Seconds - VeinSlamTime) < 0.25f);
            if (!bIsDedicated && bFreshCue)
            {
                const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 96.f;
                const FVector SlamLoc = GetActorLocation() + GetActorForwardVector() * 52.f - FVector(0.f, 0.f, HalfH);
                if (VeinEruptSound)
                {
                    UGameplayStatics::PlaySoundAtLocation(this, VeinEruptSound, SlamLoc, 1.02f, 0.78f, 0.f, GetCachedSoundAttenuation(2000.f));
                }
                if (UWorld* World = GetWorld())
                {
                    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
                    {
                        Fluid->EmitColdImpact(SlamLoc + FVector(0.f, 0.f, 16.f), FVector::UpVector);
                    }
                    if (UParticleSystem* ImpactPS = LoadObject<UParticleSystem>(nullptr, SharedIceImpactParticlePath))
                    {
                        UGameplayStatics::SpawnEmitterAtLocation(World, ImpactPS, SlamLoc + FVector(0.f, 0.f, 18.f), FRotator::ZeroRotator, FVector(1.32f), true, EPSCPoolMethod::AutoRelease);
                    }
                    if (UNiagaraSystem* SlamSys = LoadObject<UNiagaraSystem>(nullptr, SharedIceWallSlamNiagara))
                    {
                        if (UNiagaraComponent* SlamFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
                            this, SlamSys, SlamLoc + FVector(0.f, 0.f, 6.f), FRotator::ZeroRotator,
                            FVector(0.95f), true, true, ENCPoolMethod::AutoRelease))
                        {
                            SlamFX->SetCastShadow(false);
                            SlamFX->SetVariableVec3(TEXT("User.WallSize"), FVector(120.f, 220.f, 130.f));
                            SlamFX->SetVariableFloat(TEXT("User.DustCount"), 22.f);
                            SlamFX->SetVariableFloat(TEXT("User.MistCount"), 16.f);
                            SlamFX->SetVariableFloat(TEXT("User.DetailReduction"), 0.f);
                        }
                    }
                }
            }
            if (HasAuthority())
            {
                SpawnVeinEruptCascade();
            }
        }
        return;
    }

    // 3) Skill: Resonance Pulse (warning ring 0..0.70s -> radial sapphire shockwave @ 0.70s)
    if (!bPulseDetonated)
    {
        if (!bIsDedicated)
        {
            const float Progress = FMath::Clamp(Seconds / FMath::Max(0.1f, PulseBurstTime), 0.f, 1.f);
            ShowPulseWarningRing(PulseRadius, Progress);
        }
        if (Seconds >= PulseBurstTime)
        {
            bPulseDetonated = true;
            HidePulseWarningRing();
            if (HasAuthority())
            {
                ExecuteResonancePulseBurst();
            }
        }
    }
}

void ABlueCrystalResearcher::ProcessAttackContact(float Previous, float Current)
{
    // All attacks are authoritatively dispatched inside SetAttackAnimationTime.
}

void ABlueCrystalResearcher::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    bNeedleFired[0] = bNeedleFired[1] = bNeedleFired[2] = true;
    bVeinSpawned = true;
    bPulseDetonated = true;
    LockedTarget.Reset();
    HideAllHoverNeedles();
    HidePulseWarningRing();

    UAnimSequence* TargetClip = Clip ? Clip : HitReactionClip.Get();
    if (auto* Animation = GetBlendedAnimation(); Animation && TargetClip)
    {
        const bool bParry = Combat && Combat->IsParryReaction();
        const FVector Dir = bParry ? Combat->GetParryDirection() : IncomingHitDirection;
        const float Blend = (Animation->ActiveClip == TargetClip)
            ? 0.06f
            : ComputeTransitionBlendSeconds(Animation->ActiveClip, TargetClip, false);
        Animation->BeginHitReaction(TargetClip, Dir, bParry, Blend);
    }
}

void ABlueCrystalResearcher::FireSingleCrystalNeedle(int32 Index)
{
    if (!HasAuthority() || State != ENurseState::Attack || !GetWorld()) return;
    APawn* TargetPawn = LockedTarget.IsValid() ? LockedTarget.Get() : CombatTarget();
    const bool bLiveSight = IsValid(TargetPawn) && HasClearSight(TargetPawn);
    if (!bLiveSight && LockedAimLoc.IsNearlyZero()) return;

    const int32 ClampedIdx = FMath::Clamp(Index, 0, 2);
    const FVector StartLoc = ComputeHoverNeedleWorldPos(ClampedIdx, NeedleFireTimes[ClampedIdx]);
    const FVector BaseAimLoc = bLiveSight ? VillageDefenseCombat::Aim(TargetPawn, StartLoc) : LockedAimLoc;
    const float DownwardGrav = FMath::Abs(GetWorld()->GetGravityZ()) * 0.08f;

    FVector AimLoc = BaseAimLoc;
    if (bLiveSight && IsValid(TargetPawn))
    {
        // Shared MonsterSpellAim quadratic ballistic intercept + 0.08g drop + capsule wall clamp + 1.0x/0.5x/0.0x cover fallback!
        // Smart 3-shot burst lead bracket (94% / 100% / 86%) catches continuous strafers AND counter-strafing players!
        static constexpr float BurstLeadWeights[3] = {0.94f, 1.00f, 0.86f};
        const FVector FullLed = MonsterSpellAim::LaunchAim(
            this, TargetPawn, StartLoc, BaseAimLoc, NeedleSpeed, NeedleMaxRange + 400.f, DownwardGrav);
        const float W = BurstLeadWeights[ClampedIdx];
        AimLoc = FVector(
            FMath::Lerp(BaseAimLoc.X, FullLed.X, W),
            FMath::Lerp(BaseAimLoc.Y, FullLed.Y, W),
            FullLed.Z);
    }
    else
    {
        const float FlightSec = FMath::Clamp(FVector::Dist(StartLoc, AimLoc) / FMath::Max(600.f, NeedleSpeed), 0.08f, 1.25f);
        AimLoc.Z += 0.5f * DownwardGrav * FlightSec * FlightSec;
    }

    FVector Dir = (AimLoc - StartLoc).GetSafeNormal();
    if (Dir.IsNearlyZero()) Dir = GetActorForwardVector();
    const FVector LaunchVel = Dir * NeedleSpeed;

    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.Instigator = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Needle = GetWorld()->SpawnActor<ABlueCrystalNeedleProjectile>(StartLoc, LaunchVel.Rotation(), Params))
    {
        if (ActorHasTag(TEXT("DevelopmentSpawned"))) Needle->Tags.Add(TEXT("DevelopmentSpawned"));
        Needle->Launch(this, LaunchVel, AttackDamage * NeedleDamageMultiplier, 0.08f);
    }
}

void ABlueCrystalResearcher::SpawnVeinEruptCascade()
{
    if (!HasAuthority() || !GetWorld()) return;
    APawn* TargetPawn = LockedTarget.IsValid() ? LockedTarget.Get() : CombatTarget();
    FVector AimLoc = (IsValid(TargetPawn) && HasClearSight(TargetPawn))
        ? VillageDefenseCombat::Aim(TargetPawn, GetActorLocation())
        : LockedAimLoc;
    if (AimLoc.IsNearlyZero())
    {
        AimLoc = GetActorLocation() + GetActorForwardVector() * 650.f;
    }

    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 96.f;
    const FVector FeetLoc = GetActorLocation() - FVector(0.f, 0.f, HalfH);

    // Shared MonsterSpellAim lead prediction for Vein Erupt's 0.66..1.08s delayed ground spikes!
    // Predicts target position at mid-cascade eruption (~0.86s) with wall-sweep clamp & 1.0x/0.5x/0.0x cover check.
    FVector Vel2D = FVector::ZeroVector;
    if (IsValid(TargetPawn) && HasClearSight(TargetPawn))
    {
        const FVector BaseAim = VillageDefenseCombat::Aim(TargetPawn, GetActorLocation());
        const FVector FullPred = MonsterSpellAim::PredictTargetPosition(this, TargetPawn, 0.86f, 420.f, 0.88f);
        const FVector SafeLead(FullPred.X - BaseAim.X, FullPred.Y - BaseAim.Y, 0.f);
        AimLoc = BaseAim;
        if (!SafeLead.IsNearlyZero(1.f))
        {
            const FVector EyeStart = GetActorLocation() + FVector(0.f, 0.f, 52.f);
            for (int32 C = 0; C < 3; ++C)
            {
                const float Scale = 1.f - 0.5f * float(C);
                const FVector Cand = BaseAim + SafeLead * Scale;
                if (Scale <= 0.01f || MonsterSpellAim::ClearSegment(this, TargetPawn, EyeStart, Cand + FVector(0.f, 0.f, 45.f)))
                {
                    AimLoc = Cand;
                    break;
                }
            }
        }
        const FVector RawVel = TargetPawn->GetVelocity();
        Vel2D = FVector(RawVel.X, RawVel.Y, 0.f);
    }

    FVector Dir2D = (AimLoc - FeetLoc).GetSafeNormal2D();
    if (Dir2D.IsNearlyZero()) Dir2D = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
    const FVector Right2D = FVector::CrossProduct(FVector::UpVector, Dir2D).GetSafeNormal2D();
    const float LatSpeed = FVector::DotProduct(Vel2D, Right2D);
    const float TargetDist2D = FMath::Clamp(FVector::Dist2D(FeetLoc, AimLoc), 260.f, VeinMaxRange);

    constexpr int32 SpikeCount = 4;
    // Center spikes #2 & #3 right across the predicted intercept point so moving players must actively dodge!
    const float StartDist = FMath::Clamp(TargetDist2D - 340.f, 180.f, FMath::Max(180.f, VeinMaxRange - 540.f));
    const float EndDist = FMath::Min(VeinMaxRange, TargetDist2D + 185.f);
    const float StepDist = FMath::Clamp((EndDist - StartDist) / float(SpikeCount - 1), 165.f, 240.f);

    FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(CrystalVeinFloorProbe), false, this);
    if (IsValid(TargetPawn)) FloorParams.AddIgnoredActor(TargetPawn);
    FCollisionObjectQueryParams StaticObj(ECollisionChannel::ECC_WorldStatic);

    float LastFloorZ = FeetLoc.Z;
    for (int32 I = 0; I < SpikeCount; ++I)
    {
        const float DelaySec = 0.66f + I * 0.14f;
        // Subtle fissure curve tracking cross-strafing targets across the 0.66..1.08s eruption sequence (capped ±110 cm)
        const float DeltaT = DelaySec - 0.86f;
        const float LatShift = FMath::Clamp(LatSpeed * DeltaT * 0.65f, -110.f, 110.f);
        const FVector ProbeXY = FeetLoc + Dir2D * (StartDist + StepDist * I) + Right2D * LatShift;
        FHitResult FloorHit;
        const bool bFoundFloor = GetWorld()->LineTraceSingleByObjectType(
            FloorHit,
            FVector(ProbeXY.X, ProbeXY.Y, LastFloorZ + 180.f),
            FVector(ProbeXY.X, ProbeXY.Y, LastFloorZ - 260.f),
            StaticObj,
            FloorParams);
        if (!bFoundFloor || !FloorHit.bBlockingHit || FloorHit.ImpactNormal.Z < 0.55f)
            continue;
        if (FMath::Abs(FloorHit.ImpactPoint.Z - LastFloorZ) > 150.f)
            continue;

        LastFloorZ = FloorHit.ImpactPoint.Z;
        const FVector SpawnLoc = FloorHit.ImpactPoint;
        const FVector GroundNorm = FloorHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

        FActorSpawnParameters Params;
        Params.Owner = this;
        Params.Instigator = this;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (auto* Spike = GetWorld()->SpawnActor<ABlueCrystalVeinSpike>(SpawnLoc, FRotator::ZeroRotator, Params))
        {
            if (ActorHasTag(TEXT("DevelopmentSpawned"))) Spike->Tags.Add(TEXT("DevelopmentSpawned"));
            const float Scale = FMath::Lerp(0.84f, 1.06f, float(I) / float(SpikeCount - 1));
            Spike->ArmVeinSpike(this, GroundNorm, DelaySec, AttackDamage * VeinDamageMultiplier, VeinSpikeRadius, Scale);
        }
    }
}

void ABlueCrystalResearcher::ExecuteResonancePulseBurst()
{
    if (!HasAuthority() || !GetWorld()) return;

    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 96.f;
    FVector GroundOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
    FVector GroundNormal = FVector::UpVector;
    {
        FHitResult FloorHit;
        FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(CrystalPulseFloor), false, this);
        FCollisionObjectQueryParams StaticObj(ECollisionChannel::ECC_WorldStatic);
        if (GetWorld()->LineTraceSingleByObjectType(FloorHit, GroundOrigin + FVector(0.f, 0.f, 120.f), GroundOrigin - FVector(0.f, 0.f, 220.f), StaticObj, FloorParams)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.55f)
        {
            GroundOrigin = FloorHit.ImpactPoint;
            GroundNormal = FloorHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        }
    }

    // 1) Shatter overlapping player IceWalls cleanly inside PulseRadius
    {
        TArray<FOverlapResult> WallOverlaps;
        FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(CrystalPulseIceWalls), false, this);
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
        if (GetWorld()->OverlapMultiByObjectType(WallOverlaps, GroundOrigin + FVector(0.f, 0.f, 65.f), FQuat::Identity, WallObj, FCollisionShape::MakeSphere(PulseRadius), WallQuery))
        {
            for (const FOverlapResult& Ov : WallOverlaps)
            {
                if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
                {
                    HitWalls.Add(Wall);
                    const FVector Push = (Wall->GetActorLocation() - GroundOrigin).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
                    FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Push);
                    UGameplayStatics::ApplyPointDamage(Wall, AttackDamage * PulseDamageMultiplier * 1.4f, Push, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
                }
            }
        }
    }

    // 2) Hostile-only anti-melee shockwave (ZERO friendly fire; cover & IceWall occluded)
    TArray<APawn*> AreaOpponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), GroundOrigin, PulseRadius + 85.f, AreaOpponents);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(CrystalPulseOcclusion), false, this);
    for (APawn* Opp : AreaOpponents)
        if (IsValid(Opp)) OcclusionQuery.AddIgnoredActor(Opp);

    const float PulseDmg = AttackDamage * PulseDamageMultiplier;
    for (APawn* Candidate : AreaOpponents)
    {
        if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
        if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

        const APawn* Body = MonsterTargeting::ContactBody(Candidate);
        float BodyRadius = 0.f, BodyHalfH = 0.f;
        if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
        const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
        const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
        if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 190.f) continue;

        const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, GroundOrigin) - BodyRadius);
        if (Dist2D > PulseRadius) continue;

        const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 55.f);
        FHitResult BlockHit;
        if (MagicOcclusion::TraceBlocker(GetWorld(), GroundOrigin + GroundNormal * 60.f, ContactPt, OcclusionQuery, BlockHit, this))
            continue;

        FVector PushDir = (BodyLoc - GroundOrigin).GetSafeNormal2D();
        if (PushDir.IsNearlyZero()) PushDir = GetActorForwardVector().GetSafeNormal2D();

        const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HealthBefore = Vitals ? Vitals->Health : 0.f;
        FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -PushDir);
        Hit.TraceStart = GroundOrigin + FVector(0.f, 0.f, 70.f);
        Hit.TraceEnd = ContactPt;

        const float Applied = UGameplayStatics::ApplyPointDamage(
            Candidate, PulseDmg, PushDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
        const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
        if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
        {
            ++SuccessfulHits;
            if (auto* VictimChar = Cast<ACharacter>(Candidate))
            {
                VictimChar->LaunchCharacter(PushDir * 520.f + FVector(0.f, 0.f, 165.f), false, false);
            }
            if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
            {
                if (PulseSlowSeconds > 0.f)
                {
                    Status->AddSlow(PulseSlowSeconds, 0.40f);
                }
                if (PulseBleedStacks > 0)
                {
                    Status->AddBleedingHit(this, PulseBleedStacks, Hit);
                }
            }
        }
    }

    MulticastResonancePulseFX(GroundOrigin, PulseRadius);
}

void ABlueCrystalResearcher::MulticastResonancePulseFX_Implementation(FVector_NetQuantize Origin, float RadiusCM)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    const FVector Loc(Origin);

    if (ResonancePulseSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, ResonancePulseSound, Loc + FVector(0.f, 0.f, 120.f), 1.22f, FMath::FRandRange(0.96f, 1.04f), 0.f, GetCachedSoundAttenuation(2600.f));
    }
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* VFX = GetWorld()->SpawnActor<ABlueCrystalPulseBurstVFX>(Loc, FRotator::ZeroRotator, SP))
    {
        VFX->LaunchPulseBurst(Loc, RadiusCM, 1.18f);
    }
}

// ============================================================================
// Death Sequence: Hybrid Soft-Body Humanoid Ragdoll + 19 Rigid-Body Crystal Chunks!
//   - 0.00..0.42s: Dramatic overload convulsion & fracture animation (A_CrystalResearcher_Death)
//   - t = 0.42s  : Live Chaos Physics Handoff (skipped on NM_DedicatedServer & late-join stale!):
//                  * Main humanoid body + coat tails (21 bodies / 20 soft joints) -> Soft-Body Ragdoll
//                    (PM_CrystalResearcher_SoftBody, Restitution=0.02, high damping, drapes limp over terrain!)
//                  * 19 Crystal Shatter Chunks (head monolith+spires, left gauntlet+palm+5 fingers,
//                    sternum core, 3 dorsal wings, forearm splinters, 2 leg shards) -> Unconstrained Hard
//                    Rigid Bodies (PM_CrystalResearcher_RigidCrystal, Restitution=0.48, low damping,
//                    radial burst velocity + spin -> physically fly, bounce & clatter across cavern stone!)
//   - Settled    : Captures exact resting pose of BOTH draped soft corpse AND all 19 scattered crystals
//                  into UMonsterCorpsePoseAnimInstance and retires ticks (0.00 ms steady-state cost!).
// ============================================================================
bool ABlueCrystalResearcher::IsRigidCrystalBone(FName BoneName)
{
    static const TSet<FName> RigidBones = {
        TEXT("CrystalHead_Core"), TEXT("CrystalHead_SpireL"), TEXT("CrystalHead_SpireR"), TEXT("CrystalHead_CrownB"),
        TEXT("CrystalArm_Upper"), TEXT("CrystalArm_Lower"), TEXT("CrystalHand_Palm"),
        TEXT("thumb_01_l"), TEXT("index_01_l"), TEXT("middle_01_l"), TEXT("ring_01_l"), TEXT("pinky_01_l"),
        TEXT("CrystalChest_Core"), TEXT("CrystalBack_WingL"), TEXT("CrystalBack_WingR"), TEXT("CrystalBack_Spine"),
        TEXT("CrystalArmR_Splinters"), TEXT("CrystalLeg_ShardR"), TEXT("CrystalLeg_ShardL"),
    };
    return RigidBones.Contains(BoneName);
}

bool ABlueCrystalResearcher::IsSoftCoatBone(FName BoneName)
{
    return BoneName == TEXT("CoatTail_L") || BoneName == TEXT("CoatTail_R");
}

void ABlueCrystalResearcher::StartDeathPresentation()
{
    bEmerging = false;
    bNeedleFired[0] = bNeedleFired[1] = bNeedleFired[2] = true;
    bVeinSpawned = true;
    bPulseDetonated = true;
    HideAllHoverNeedles();
    HidePulseWarningRing();

    if (GetCapsuleComponent())
    {
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    if (GetCharacterMovement())
    {
        GetCharacterMovement()->StopMovementImmediately();
        GetCharacterMovement()->DisableMovement();
    }

    if (HasAuthority())
    {
        const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
        const FVector Hit2D = IncomingHitDirection.GetSafeNormal2D();
        const FVector BlendDir = (!Hit2D.IsNearlyZero() && FVector::DotProduct(BackDir, Hit2D) > -0.25f)
            ? (BackDir * 0.65f + Hit2D * 0.35f).GetSafeNormal2D()
            : (!Hit2D.IsNearlyZero() ? Hit2D : BackDir);
        ReplicatedDeathPushDir = BlendDir.IsNearlyZero() ? BackDir : BlendDir;
        DeathStartServerTime = CurrentSyncedServerTime();
        ForceNetUpdate();
    }

    PresentDeathShatter();
}

void ABlueCrystalResearcher::OnRep_DeathStart()
{
    if (HasAuthority() || DeathStartServerTime <= 0.0) return;
    PresentDeathShatter();
}

void ABlueCrystalResearcher::PresentDeathShatter()
{
    if (bDeathPresented) return;
    bDeathPresented = true;
    HideAllHoverNeedles();
    HidePulseWarningRing();

    if (GetCapsuleComponent())
    {
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    if (GetCharacterMovement())
    {
        GetCharacterMovement()->StopMovementImmediately();
        GetCharacterMovement()->DisableMovement();
    }

    // Dedicated server never runs visual ragdoll physics, VFX or audio!
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
    {
        if (GetMesh())
        {
            GetMesh()->SetSimulatePhysics(false);
            GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            GetMesh()->SetComponentTickEnabled(false);
        }
        return;
    }

    const double Now = CurrentSyncedServerTime();
    const bool bLateJoinStale = (DeathStartServerTime > 0.0) && ((Now - DeathStartServerTime) > 0.65);

    if (GetMesh())
    {
        GetMesh()->SetBoundsScale(2.8f);
    }

    if (DeathClip && GetMesh())
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            if (bLateJoinStale)
            {
                Animation->TransitionTo(DeathClip, false, true, 0.0f);
                Animation->SetCombatTime(DeathClip->GetPlayLength());
                MonsterRagdollPhysics::ForceEvaluatePose(GetMesh());
                FreezeHybridRagdollPose(false);
                return;
            }
            FMonsterClipTransition DeathSettings;
            DeathSettings.bContinueOutgoingLoop = (Animation->ActiveClip == WalkClip || Animation->ActiveClip == IdleClip);
            DeathSettings.InitialPlayRate = 1.f;
            Animation->TransitionTo(DeathClip, false, false, 0.12f, DeathSettings);
        }
    }

    if (bLateJoinStale || !GetWorld()) return;

    // Airborne kill check: if killed mid-air (>14 cm above floor), trigger Hybrid Soft-Body + Rigid-Crystal Ragdoll IMMEDIATELY!
    bool bAirborne = false;
    if (const UCapsuleComponent* Cap = GetCapsuleComponent())
    {
        const float CapBottomZ = GetActorLocation().Z - Cap->GetScaledCapsuleHalfHeight();
        FHitResult FloorHit;
        if (!TraceWalkableDeathFloor(GetActorLocation(), 40.f, 260.f, FloorHit) || (CapBottomZ - FloorHit.ImpactPoint.Z) > 14.f)
        {
            bAirborne = true;
        }
    }

    if (bAirborne || !DeathClip)
    {
        StartHybridDeathRagdoll();
    }
    else
    {
        // Play crisp 0.34s overload agony & initial fracture crack -> hand off cleanly into live Chaos Soft-Body + 19 Rigid Crystals!
        GetWorldTimerManager().SetTimer(HybridRagdollTimer, this, &ABlueCrystalResearcher::StartHybridDeathRagdoll, 0.34f, false);
    }
}

bool ABlueCrystalResearcher::TriggerHybridDeathRagdollImmediate()
{
    State = ENurseState::Dead;
    bDeathPresented = true;
    StartHybridDeathRagdoll();
    return bHybridRagdollSimulating;
}

void ABlueCrystalResearcher::StartHybridDeathRagdoll()
{
    if (bHybridRagdollSimulating || bHybridRagdollFrozen || !GetWorld()) return;
    GetWorldTimerManager().ClearTimer(HybridRagdollTimer);
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

    auto* BodyMesh = GetMesh();
    const UPhysicsAsset* Physics = BodyMesh ? BodyMesh->GetPhysicsAsset() : nullptr;
    if (!BodyMesh || !Physics || Physics->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE || Physics->ConstraintSetup.IsEmpty())
    {
        UE_LOG(LogTemp, Warning, TEXT("RESEARCHER_HYBRID_RAGDOLL_SKIPPED %s: missing prepared 40-body PhysicsAsset"), *GetName());
        return;
    }

    // Reserve shared ragdoll budget (gracefully fall back to authored 19-shard death animation if budget is saturated!)
    if (auto* Budget = GetWorld()->GetSubsystem<UHumanoidRagdollBudget>())
    {
        if (!Budget->Acquire(this, Physics->SkeletalBodySetups.Num(), true))
        {
            UE_LOG(LogTemp, Display, TEXT("RESEARCHER_HYBRID_RAGDOLL_BUDGET_FULL %s: keeping authored shatter clip"), *GetName());
            return;
        }
        bHybridBudgetOwned = true;
    }

    // Sample exact 0.34s overload fracture pose cleanly right before physics takeover (URO OFF so SpaceBases never stale!)
    MonsterRagdollPhysics::PrepareMeshForRagdoll(BodyMesh);
    if (DeathClip)
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->HoldClipAtTime(0.34f);
            MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
        }
    }
    else
    {
        BodyMesh->RefreshBoneTransforms();
    }

    // Ensure lowest foot/leg/pelvis never starts buried inside floor terrain (even if killed mid-VeinErupt deep squat!)
    bHasDeathFloorZ = false;
    DeathFloorZ = 0.f;
    const FVector PelvisLoc = BodyMesh->GetBoneLocation(TEXT("pelvis"));
    FHitResult FloorHit;
    if (TraceWalkableDeathFloor(PelvisLoc, 80.f, 280.f, FloorHit))
    {
        DeathFloorZ = float(FloorHit.ImpactPoint.Z);
        bHasDeathFloorZ = true;
        float LowestZ = float(BodyMesh->GetBoneLocation(TEXT("foot_l")).Z) - 5.f;
        LowestZ = FMath::Min(LowestZ, float(BodyMesh->GetBoneLocation(TEXT("foot_r")).Z) - 5.f);
        LowestZ = FMath::Min(LowestZ, float(BodyMesh->GetBoneLocation(TEXT("calf_l")).Z) - 8.f);
        LowestZ = FMath::Min(LowestZ, float(BodyMesh->GetBoneLocation(TEXT("calf_r")).Z) - 8.f);
        LowestZ = FMath::Min(LowestZ, float(PelvisLoc.Z) - 13.f);
        const float Gap = LowestZ - DeathFloorZ;
        if (Gap < 2.0f && Gap > -95.f)
        {
            BodyMesh->AddWorldOffset(FVector(0.f, 0.f, FMath::Clamp(2.5f - Gap, 0.f, 72.f)), false, nullptr, ETeleportType::TeleportPhysics);
            BodyMesh->RefreshBoneTransforms();
        }
    }

    // Play death shatter audio + complementary client fine-shard dust VFX right at detonation handoff!
    const FVector HeadLoc = (BodyMesh->GetBoneIndex(TEXT("head")) != INDEX_NONE)
        ? BodyMesh->GetBoneLocation(TEXT("head")) + FVector(0.f, 0.f, 16.f) : GetActorLocation() + FVector(0.f, 0.f, 78.f);
    const FVector HandLoc = (BodyMesh->GetBoneIndex(TEXT("hand_l")) != INDEX_NONE)
        ? BodyMesh->GetBoneLocation(TEXT("hand_l")) : GetActorLocation() + FVector(0.f, 0.f, 18.f);

    if (DeathShatterSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, DeathShatterSound, HeadLoc, 1.18f, FMath::FRandRange(0.94f, 1.04f), 0.f, GetCachedSoundAttenuation(2200.f));
    }
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* HeadVFX = GetWorld()->SpawnActor<ABlueCrystalImpactVFX>(HeadLoc, FRotator::ZeroRotator, SP))
    {
        HeadVFX->LaunchCrystalImpact(HeadLoc, FVector::UpVector, 200.f, 14, false, 0.50f);
    }
    if (HasLeftCrystalHandVFX())
    {
        if (auto* HandVFX = GetWorld()->SpawnActor<ABlueCrystalImpactVFX>(HandLoc, FRotator::ZeroRotator, SP))
        {
            HandVFX->LaunchCrystalImpact(HandLoc, GetActorRightVector() * -1.f + FVector(0.f, 0.f, 0.5f), 150.f, 10, false, 0.40f);
        }
    }

    // Engage Chaos Physics on SK_BlueCrystalResearcher cleanly
    BodyMesh->SetComponentTickEnabled(true);
    MonsterRagdollPhysics::PrepareMeshForRagdoll(BodyMesh);
    BodyMesh->SetForcedLOD(1);
    BodyMesh->SetBoundsScale(3.5f);
    BodyMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    BodyMesh->SetCollisionProfileName(TEXT("Ragdoll"));
    BodyMesh->SetCollisionObjectType(ECC_Pawn);
    BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    BodyMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    BodyMesh->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    BodyMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    BodyMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    BodyMesh->UpdateKinematicBonesToAnim(BodyMesh->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, false, EAllowKinematicDeferral::DisallowDeferral);

    MonsterRagdollPhysics::AlignContainerRoot(BodyMesh, TEXT("pelvis"));
    MonsterRagdollPhysics::RelaxJointDrives(BodyMesh);

    // Distinct per-body physics separation:
    //   1) 19 Unconstrained Crystal Chunks -> FACETED HARD RIGID BODIES (exact vertex convex hulls, quartz friction, realistic tumble!)
    //   2) 22 Constrained Humanoid + CoatTail Bodies -> SOFT BODY RAGDOLL (high depenetration, zero floor tunneling, guaranteed topple!)
    for (const USkeletalBodySetup* Setup : Physics->SkeletalBodySetups)
    {
        if (!Setup) continue;
        FBodyInstance* Body = BodyMesh->GetBodyInstance(Setup->BoneName);
        if (!Body || !Body->IsValidBodyInstance()) continue;

        if (Setup->BoneName == TEXT("root"))
        {
            // Keep container root strictly NoCollision without recreating skeletal physics state!
            const int32 ShapeCount = Setup->AggGeom.GetElementCount();
            for (int32 S = 0; S < ShapeCount; ++S)
                Body->SetShapeCollisionEnabled(S, ECollisionEnabled::NoCollision, false);
            Body->UpdatePhysicsFilterData();
            continue;
        }

        // Enable floor/wall physical collision on ALL simulating bodies (including living-NoCollision dorsal wings/fingers/coat tails!)
        const int32 ShapeCount = Setup->AggGeom.GetElementCount();
        for (int32 S = 0; S < ShapeCount; ++S)
            Body->SetShapeCollisionEnabled(S, ECollisionEnabled::QueryAndPhysics, false);
        Body->UpdatePhysicsFilterData();
        Body->SetUseCCD(true);

        if (IsRigidCrystalBone(Setup->BoneName))
        {
            // FACETED QUARTZ MINERAL CRYSTAL: crisp impact & 1-2 natural facet tumbles, then settles cleanly!
            Body->LinearDamping = 0.16f;
            Body->AngularDamping = 0.42f;
            Body->UpdateDampingProperties();
            Body->SetMaxAngularVelocityInRadians(11.f, false);
            Body->SetMaxDepenetrationVelocity(95.f);
            Body->SetPositionSolverIterationCount(12);
            Body->SetVelocitySolverIterationCount(6);
        }
        else if (IsSoftCoatBone(Setup->BoneName))
        {
            // SOFT DRAPING COAT TAILS: supple drape with clean floor depenetration
            Body->LinearDamping = MonsterRagdollPhysics::IsMuscleDecayEnabled() ? 0.28f : 0.08f;
            Body->AngularDamping = MonsterRagdollPhysics::IsMuscleDecayEnabled() ? 0.65f : 0.16f;
            Body->UpdateDampingProperties();
            Body->SetMaxAngularVelocityInRadians(10.f, false);
            Body->SetMaxDepenetrationVelocity(90.f);
            Body->SetPositionSolverIterationCount(12);
            Body->SetVelocitySolverIterationCount(6);
        }
        else
        {
            const bool bSchemeC = MonsterRagdollPhysics::IsMuscleDecayEnabled();
            const FString Lower = Setup->BoneName.ToString().ToLower();
            const bool bTorso = (Lower == TEXT("pelvis")) || Lower.Contains(TEXT("spine"));
            if (bSchemeC)
            {
                if (UPhysicalMaterial* DeadMat = MonsterRagdollPhysics::GetDeadWeightPhysicalMaterial())
                    Body->SetPhysMaterialOverride(DeadMat);
                Body->LinearDamping = 0.62f;
                Body->AngularDamping = bTorso ? 2.30f : 1.85f;
                Body->UpdateDampingProperties();
                Body->SetMaxAngularVelocityInRadians(7.5f, false);
                Body->SetMaxDepenetrationVelocity(85.f);
                Body->SetPositionSolverIterationCount(20);
                Body->SetVelocitySolverIterationCount(10);
            }
            else
            {
                Body->LinearDamping = 0.03f;
                Body->AngularDamping = 0.06f;
                Body->UpdateDampingProperties();
                Body->SetMaxAngularVelocityInRadians(18.f, false);
                Body->SetMaxDepenetrationVelocity(220.f);
                Body->SetPositionSolverIterationCount(18);
                Body->SetVelocitySolverIterationCount(10);
            }
        }
    }

    if (MonsterRagdollPhysics::IsMuscleDecayEnabled())
    {
        const FMonsterRagdollTuningProfile ResProfile = MonsterRagdollPhysics::MakeResearcherCorpseProfile();
        MonsterRagdollPhysics::ApplyJointMuscleDecayOnly(BodyMesh, TEXT("pelvis"), ResProfile, HybridMuscleDecay,
            /*bDisableLegLinearProjection=*/true,
            [&](FName ChildBone)
            {
                return !IsSoftCoatBone(ChildBone) && !IsBodyRigidCrystalBone(ChildBone);
            });
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(BodyMesh, HybridMuscleDecay);
    }
    else
    {
        HybridMuscleDecay = FMonsterMuscleDecayState{};
        for (FConstraintInstance* Joint : BodyMesh->Constraints)
        {
            if (!Joint) continue;
            Joint->DisableProjection();
            Joint->SetShockPropagationParams(false, 0.f);
        }
    }

    BodyMesh->SetEnableGravity(true);
    BodyMesh->bPauseAnims = true;
    BodyMesh->bUpdateJointsFromAnimation = false;
    BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    // Simulate pelvis + all 40 descendants (22 humanoid/coat + 19 rigid crystals) while leaving kinematic root out of the solver!
    BodyMesh->SetAllBodiesBelowSimulatePhysics(TEXT("pelvis"), true, true);
    BodyMesh->SetAllBodiesBelowPhysicsBlendWeight(TEXT("pelvis"), 1.0f, false, true);
    int32 SimCrystalCount = 0;
    for (const USkeletalBodySetup* Setup : Physics->SkeletalBodySetups)
    {
        if (!Setup || Setup->BoneName == TEXT("root")) continue;
        if (FBodyInstance* Body = BodyMesh->GetBodyInstance(Setup->BoneName); Body && Body->IsValidBodyInstance())
        {
            if (!Body->IsInstanceSimulatingPhysics())
                Body->SetInstanceSimulatePhysics(true);
            if (IsBodyRigidCrystalBone(Setup->BoneName) && Body->IsInstanceSimulatingPhysics())
                ++SimCrystalCount;
        }
    }
    if (HybridMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(BodyMesh, HybridMuscleDecay);
    }

    // 1) Monotonic Upper-Torso Topple Impulse (ZERO vertical standing / ZERO floor-piercing pelvis slam!):
    //    - Choose diagonal fall direction away from nearby walls so the corpse never props vertically against a wall.
    //    - Velocity increases monotonically from pelvis -> spine_01..05 -> head with aligned overturning angular speed,
    //      while boots keep slight upward clearance so legs fold ON TOP of the floor and torso ALWAYS collapses flat!
    const FVector Fwd = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
    const FVector Right = GetActorRightVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::RightVector);
    const FVector PushDir = !ReplicatedDeathPushDir.IsNearlyZero() ? FVector(ReplicatedDeathPushDir).GetSafeNormal2D(UE_SMALL_NUMBER, -Fwd) : -Fwd;
    const float SideSign = (FMath::FRand() < 0.5f) ? 1.f : -1.f;
    FVector ToppleDir = (PushDir * 0.88f + Right * (SideSign * 0.47f)).GetSafeNormal2D();
    {
        FHitResult WallHit;
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams WallQ(SCENE_QUERY_STAT(ResearcherDeathToppleWall), false, this);
        const FVector ChestProbe = BodyMesh->GetBoneLocation(TEXT("spine_03"));
        if (GetWorld()->LineTraceSingleByObjectType(WallHit, ChestProbe, ChestProbe + ToppleDir * 115.f, WallObj, WallQ))
        {
            // Wall right behind: slide topple direction tangentially along wall so torso collapses flat parallel to wall!
            const FVector WallTangent = FVector::CrossProduct(FVector::UpVector, WallHit.ImpactNormal).GetSafeNormal2D();
            if (!WallTangent.IsNearlyZero())
                ToppleDir = (WallTangent * SideSign).GetSafeNormal2D();
        }
    }
    DeathToppleDir = ToppleDir;
    const FVector ToppleRollAxis = FVector::CrossProduct(FVector::UpVector, ToppleDir).GetSafeNormal();
    const FVector BaseLinearVel = ToppleDir * 42.f + FVector(0.f, 0.f, -22.f);
    MonsterRagdollPhysics::BeginHandoff(BodyMesh, TEXT("pelvis"), BaseLinearVel, ToppleRollAxis * 1.4f, HybridHandoff);

    auto NudgeSoftBody = [&](const TCHAR* Bone, const FVector& AddLin, const FVector& AddAng)
    {
        if (FBodyInstance* Body = BodyMesh->GetBodyInstance(Bone); Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
        {
            Body->SetLinearVelocity(BaseLinearVel + AddLin, false);
            Body->SetAngularVelocityInRadians(AddAng, false);
        }
    };

    if (HybridMuscleDecay.bEnabled)
    {
        // Scheme C cohesive overturning momentum (eliminates opposing 4.8 rad/s limb whips that accordion-folded 5-spine torso).
        const FVector SchemeCLin = ToppleDir * 72.f + FVector(0.f, 0.f, -20.f);
        const FVector SchemeCAng = ToppleRollAxis * 1.65f + Fwd * (SideSign * 0.35f);
        MonsterRagdollPhysics::BeginHandoff(BodyMesh, TEXT("pelvis"), SchemeCLin, SchemeCAng, HybridHandoff);
        NudgeSoftBody(TEXT("spine_03"), ToppleDir * 42.f, ToppleRollAxis * 1.9f);
        NudgeSoftBody(TEXT("spine_05"), ToppleDir * 68.f, ToppleRollAxis * 2.1f);
        NudgeSoftBody(TEXT("head"),     ToppleDir * 86.f, ToppleRollAxis * 2.2f);
        NudgeSoftBody(TEXT("upperarm_l"), ToppleDir * 44.f - Right * 28.f, ToppleRollAxis * 1.7f);
        NudgeSoftBody(TEXT("upperarm_r"), ToppleDir * 44.f + Right * 28.f, ToppleRollAxis * 1.7f);
        NudgeSoftBody(TEXT("CoatTail_L"), ToppleDir * 35.f - Right * 24.f, ToppleRollAxis * 1.8f);
        NudgeSoftBody(TEXT("CoatTail_R"), ToppleDir * 35.f + Right * 24.f, ToppleRollAxis * 1.8f);
    }
    else
    {
        // Monotonic toppling gradient: pelvis drops gently, upper spine + head carry clean overturning momentum!
        NudgeSoftBody(TEXT("pelvis"),     ToppleDir *  12.f + FVector(0.f, 0.f, -34.f), ToppleRollAxis * 2.1f + Fwd * (SideSign * 0.6f));
        NudgeSoftBody(TEXT("spine_01"),   ToppleDir *  32.f + FVector(0.f, 0.f, -26.f), ToppleRollAxis * 2.7f + Fwd * (SideSign * 0.8f));
        NudgeSoftBody(TEXT("spine_02"),   ToppleDir *  56.f + FVector(0.f, 0.f, -20.f), ToppleRollAxis * 3.2f + Fwd * (SideSign * 1.0f));
        NudgeSoftBody(TEXT("spine_03"),   ToppleDir *  82.f + FVector(0.f, 0.f, -15.f), ToppleRollAxis * 3.6f + Fwd * (SideSign * 1.1f));
        NudgeSoftBody(TEXT("spine_04"),   ToppleDir * 108.f + FVector(0.f, 0.f, -12.f), ToppleRollAxis * 4.0f + Fwd * (SideSign * 1.2f));
        NudgeSoftBody(TEXT("spine_05"),   ToppleDir * 132.f + FVector(0.f, 0.f, -10.f), ToppleRollAxis * 4.3f + Fwd * (SideSign * 1.3f));
        NudgeSoftBody(TEXT("neck_01"),    ToppleDir * 144.f + FVector(0.f, 0.f,  -8.f), ToppleRollAxis * 4.5f + Fwd * (SideSign * 1.5f));
        NudgeSoftBody(TEXT("head"),       ToppleDir * 158.f + FVector(0.f, 0.f,  -6.f), ToppleRollAxis * 4.8f + Fwd * (SideSign * 1.8f));

        NudgeSoftBody(TEXT("thigh_l"),    -ToppleDir * 24.f - Right * 34.f + FVector(0.f, 0.f,  12.f), -ToppleRollAxis * 2.4f);
        NudgeSoftBody(TEXT("thigh_r"),    -ToppleDir * 22.f + Right * 36.f + FVector(0.f, 0.f,  12.f), -ToppleRollAxis * 2.2f);
        NudgeSoftBody(TEXT("calf_l"),     -ToppleDir * 14.f - Right * 16.f + FVector(0.f, 0.f,  16.f),  ToppleRollAxis * 2.6f);
        NudgeSoftBody(TEXT("calf_r"),     -ToppleDir * 12.f + Right * 18.f + FVector(0.f, 0.f,  16.f),  ToppleRollAxis * 2.4f);
        NudgeSoftBody(TEXT("foot_l"),     -ToppleDir * 20.f + FVector(0.f, 0.f,  26.f), FVector::ZeroVector);
        NudgeSoftBody(TEXT("foot_r"),     -ToppleDir * 20.f + FVector(0.f, 0.f,  26.f), FVector::ZeroVector);

        NudgeSoftBody(TEXT("upperarm_l"), ToppleDir * 55.f - Right * 62.f + FVector(0.f, 0.f, -20.f), ToppleRollAxis * 2.6f - Fwd * 2.0f);
        NudgeSoftBody(TEXT("lowerarm_l"), ToppleDir * 72.f - Right * 82.f + FVector(0.f, 0.f, -26.f), ToppleRollAxis * 3.2f - Fwd * 2.8f);
        NudgeSoftBody(TEXT("hand_l"),     ToppleDir * 85.f - Right * 92.f + FVector(0.f, 0.f, -30.f), ToppleRollAxis * 3.6f - Fwd * 3.2f);
        NudgeSoftBody(TEXT("upperarm_r"), ToppleDir * 55.f + Right * 66.f + FVector(0.f, 0.f, -20.f), ToppleRollAxis * 2.6f + Fwd * 2.2f);
        NudgeSoftBody(TEXT("lowerarm_r"), ToppleDir * 72.f + Right * 86.f + FVector(0.f, 0.f, -26.f), ToppleRollAxis * 3.2f + Fwd * 2.8f);
        NudgeSoftBody(TEXT("hand_r"),     ToppleDir * 85.f + Right * 96.f + FVector(0.f, 0.f, -30.f), ToppleRollAxis * 3.6f + Fwd * 3.2f);
        NudgeSoftBody(TEXT("CoatTail_L"), ToppleDir * 35.f - Right * 28.f + FVector(0.f, 0.f, -18.f), ToppleRollAxis * 2.2f);
        NudgeSoftBody(TEXT("CoatTail_R"), ToppleDir * 35.f + Right * 28.f + FVector(0.f, 0.f, -18.f), ToppleRollAxis * 2.2f);
    }

    // 2) Radial Hard Rigid-Body Crystal Shatter Detonation across ALL 19 unconstrained faceted crystal chunks!
    //    Weighted quartz burst speeds & realistic spin (2.6..5.8 rad/s) so every faceted prism pops off cleanly,
    //    impacts the floor with 1-2 heavy mineral clatters, and comes to a flat resting stop (~1.3-1.8s)!
    struct FCrystalBurstSpec
    {
        const TCHAR* Bone;
        float FwdSpd;   // +Forward / -Back (cm/s)
        float RightSpd; // +Right / -Left (cm/s)
        float UpSpd;    // +Up (cm/s)
        FVector SpinRad;
    };
    static const FCrystalBurstSpec BurstSpecs[] = {
        // 4-Piece Crystal Head -> heavy radial crown fracture
        { TEXT("CrystalHead_Core"),       95.f,   32.f, 155.f, FVector( 3.2f, -2.8f,  2.0f) },
        { TEXT("CrystalHead_SpireL"),     52.f, -140.f, 175.f, FVector(-3.0f,  4.0f, -2.8f) },
        { TEXT("CrystalHead_SpireR"),     42.f,  145.f, 170.f, FVector( 3.1f, -3.8f,  2.6f) },
        { TEXT("CrystalHead_CrownB"),   -130.f,  -28.f, 160.f, FVector(-3.5f,  2.6f,  2.8f) },
        // Left Crystal Gauntlet + Palm + ALL 5 Crystal Fingers -> natural forward-left scatter
        { TEXT("CrystalArm_Upper"),       65.f, -118.f, 125.f, FVector( 3.6f,  3.0f, -2.4f) },
        { TEXT("CrystalArm_Lower"),       92.f, -138.f, 138.f, FVector(-3.4f,  4.0f,  2.8f) },
        { TEXT("CrystalHand_Palm"),      112.f, -152.f, 148.f, FVector( 4.2f, -3.6f,  3.4f) },
        { TEXT("thumb_01_l"),            128.f, -104.f, 150.f, FVector( 5.2f,  3.8f, -4.0f) },
        { TEXT("index_01_l"),            142.f, -144.f, 162.f, FVector(-4.8f,  4.4f,  3.8f) },
        { TEXT("middle_01_l"),           118.f, -168.f, 166.f, FVector( 4.6f, -5.2f,  3.2f) },
        { TEXT("ring_01_l"),              84.f, -156.f, 146.f, FVector(-5.4f, -3.8f, -4.2f) },
        { TEXT("pinky_01_l"),             30.f, -138.f, 134.f, FVector( 5.0f,  4.0f, -3.6f) },
        // Chest Core, 3 Dorsal Wings, Right Forearm Splinters & 2 Leg Shards
        { TEXT("CrystalChest_Core"),     142.f,   20.f, 132.f, FVector( 4.0f, -2.5f,  2.2f) },
        { TEXT("CrystalBack_WingL"),    -118.f, -138.f, 148.f, FVector(-3.2f,  3.6f, -2.6f) },
        { TEXT("CrystalBack_WingR"),    -114.f,  138.f, 144.f, FVector( 3.3f, -3.5f,  2.5f) },
        { TEXT("CrystalBack_Spine"),    -150.f,  -20.f, 136.f, FVector(-3.8f,  2.2f,  2.8f) },
        { TEXT("CrystalArmR_Splinters"),  86.f,  138.f, 132.f, FVector( 4.6f, -4.0f, -3.2f) },
        { TEXT("CrystalLeg_ShardR"),      98.f,   88.f, 108.f, FVector(-4.4f,  3.4f,  2.6f) },
        { TEXT("CrystalLeg_ShardL"),      94.f,  -88.f, 104.f, FVector( 4.2f, -3.2f, -2.8f) },
    };

    for (const FCrystalBurstSpec& Spec : BurstSpecs)
    {
        if (FBodyInstance* Body = BodyMesh->GetBodyInstance(Spec.Bone); Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
        {
            const float Jitter = FMath::FRandRange(0.90f, 1.12f);
            const FVector Vel = (Fwd * Spec.FwdSpd + Right * Spec.RightSpd + FVector(0.f, 0.f, Spec.UpSpd)) * Jitter;
            Body->ClearForces();
            Body->ClearTorques();
            Body->SetLinearVelocity(Vel, false);
            Body->SetAngularVelocityInRadians(Spec.SpinRad * Jitter, false);
        }
    }
    // Allow rigid crystal burst arcs (up to ~340 cm/s) without clamping them down to soft-body walk speed!
    HybridHandoff.SpeedLimit = FMath::Max(HybridHandoff.SpeedLimit, 360.f);
    BodyMesh->WakeAllRigidBodies();

    bRagdollActive = true;
    bHybridRagdollSimulating = true;
    HybridPhysicsAge = 0.f;
    HumanoidSettleRamp = 0.f;
    HybridFreezeChecks = 0;

    UE_LOG(LogTemp, Display, TEXT("RESEARCHER_HYBRID_RAGDOLL_STARTED %s sim_crystals=%d floor_z=%.1f topple=(%.2f,%.2f)"),
        *GetName(), SimCrystalCount, DeathFloorZ, DeathToppleDir.X, DeathToppleDir.Y);

    // Poll settlement cleanly starting at 1.45s (Scheme C settles much faster while capturing all 19 crystals!)
    GetWorldTimerManager().SetTimer(HybridRagdollTimer, this, &ABlueCrystalResearcher::CheckFreezeHybridRagdoll,
        HybridMuscleDecay.bEnabled ? 1.45f : 1.8f, false);
}

float ABlueCrystalResearcher::ComputeTorsoVerticality(float& OutPelvisAboveFloor, float& OutHeadAboveFloor) const
{
    OutPelvisAboveFloor = 0.f;
    OutHeadAboveFloor = 0.f;
    const auto* BodyMesh = GetMesh();
    if (!BodyMesh) return 0.f;
    const FVector PelvisP = MonsterRagdollPhysics::BoneWorldTransform(BodyMesh, TEXT("pelvis")).GetLocation();
    const FVector Spine5P = MonsterRagdollPhysics::BoneWorldTransform(BodyMesh, TEXT("spine_05")).GetLocation();
    const FVector HeadP   = MonsterRagdollPhysics::BoneWorldTransform(BodyMesh, TEXT("head")).GetLocation();
    const float FloorRef = bHasDeathFloorZ ? DeathFloorZ : float(GetActorLocation().Z - 96.f);
    OutPelvisAboveFloor = float(PelvisP.Z) - FloorRef;
    OutHeadAboveFloor = float(HeadP.Z) - FloorRef;
    const FVector Axis = (Spine5P - PelvisP).GetSafeNormal();
    return Axis.IsNearlyZero() ? 0.f : FMath::Abs(float(Axis.Z));
}

void ABlueCrystalResearcher::CheckFreezeHybridRagdoll()
{
    if (!bHybridRagdollSimulating || bHybridRagdollFrozen || !GetWorld()) return;
    auto* BodyMesh = GetMesh();
    if (!BodyMesh) return;

    ++HybridFreezeChecks;
    FHitResult SupportHit;
    const bool bHasSupport = MonsterRagdollPhysics::FindSupport(BodyMesh, SupportHit);
    const bool bSettled = MonsterRagdollPhysics::IsSettled(BodyMesh, 12.f, 0.40f);
    float PelvisAbove = 0.f, HeadAbove = 0.f;
    const float TorsoUpAbs = ComputeTorsoVerticality(PelvisAbove, HeadAbove);
    const bool bCollapsedFlat = (TorsoUpAbs <= 0.45f) && (!bHasDeathFloorZ || HeadAbove <= 54.f);
    const bool bTimedOut = (HybridPhysicsAge >= 5.5f) || (HybridFreezeChecks >= 18);

    if (!bTimedOut && (!bHasSupport || !bSettled || !bCollapsedFlat))
    {
        GetWorldTimerManager().SetTimer(HybridRagdollTimer, this, &ABlueCrystalResearcher::CheckFreezeHybridRagdoll, 0.25f, false);
        return;
    }

    UE_LOG(LogTemp, Display, TEXT("RESEARCHER_HYBRID_RAGDOLL_FROZEN %s age=%.2f torso_up=%.2f pelvis_h=%.1f head_h=%.1f settled=%d support=%d timeout=%d"),
        *GetName(), HybridPhysicsAge, TorsoUpAbs, PelvisAbove, HeadAbove, bSettled ? 1 : 0, bHasSupport ? 1 : 0, bTimedOut ? 1 : 0);
    FreezeHybridRagdollPose(true);
}

void ABlueCrystalResearcher::FreezeHybridRagdollPose(bool bFromPhysics)
{
    auto* BodyMesh = GetMesh();
    if (!BodyMesh || bHybridRagdollFrozen) return;

    if (bFromPhysics)
        MonsterRagdollPhysics::CapturePose(BodyMesh, FrozenCorpsePose);
    else
        BodyMesh->SnapshotPose(FrozenCorpsePose);

    if (bFromPhysics)
    {
        BodyMesh->PutAllRigidBodiesToSleep();
        BodyMesh->SetSimulatePhysics(false);
        BodyMesh->SetAllBodiesSimulatePhysics(false);
        BodyMesh->SetAllBodiesPhysicsBlendWeight(0.f);
    }

    if (FrozenCorpsePose.bIsValid)
    {
        BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
        BodyMesh->bPauseAnims = false;
        BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
        BodyMesh->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
        if (auto* PoseInst = Cast<UMonsterCorpsePoseAnimInstance>(BodyMesh->GetAnimInstance()))
        {
            PoseInst->HoldPose(FrozenCorpsePose);
        }
        MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
    }

    BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    BodyMesh->SetCollisionObjectType(ECC_Pawn);
    BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    bHybridRagdollSimulating = false;
    bHybridRagdollFrozen = true;
    HybridHandoff.FramesRemaining = 0;
    HybridMuscleDecay = FMonsterMuscleDecayState{};
    ReleaseHybridRagdollBudget();
    MonsterRagdollPhysics::RetireCorpseTicks(BodyMesh);
}

void ABlueCrystalResearcher::ReleaseHybridRagdollBudget()
{
    if (!bHybridBudgetOwned) return;
    if (UWorld* World = GetWorld())
    {
        if (auto* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
            Budget->Release(this);
    }
    bHybridBudgetOwned = false;
}

int32 ABlueCrystalResearcher::SimulatedBodyCount() const
{
    const UPhysicsAsset* PA = GetMesh() ? GetMesh()->GetPhysicsAsset() : nullptr;
    return PA ? PA->SkeletalBodySetups.Num() : 42;
}

bool ABlueCrystalResearcher::CanReleaseCorpseBudget() const
{
    if (bHybridRagdollFrozen) return true;
    if (!bHybridRagdollSimulating || HybridPhysicsAge < 1.6f) return false;
    float PelvisAbove = 0.f, HeadAbove = 0.f;
    return ComputeTorsoVerticality(PelvisAbove, HeadAbove) <= 0.48f || HybridPhysicsAge >= 4.0f;
}

void ABlueCrystalResearcher::FreezeForBudget()
{
    FreezeHybridRagdollPose(bHybridRagdollSimulating);
}

// ============================================================================
// Editor Authoring: 40-Body Hybrid PhysicsAsset
//   - 21 Soft-Body Humanoid + CoatTail Bodies & 20 Anatomical Soft Joints (PM_CrystalResearcher_SoftBody)
//   - 19 Unconstrained Hard Rigid-Body Crystal Chunks (PM_CrystalResearcher_RigidCrystal)
// ============================================================================
bool ABlueCrystalResearcher::PrepareResearcherPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
    if (!InMesh || !InMesh->GetPhysicsAsset()) return false;
    UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
    const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
    UE_LOG(LogTemp, Display, TEXT("RESEARCHER_PHYSICS_BEFORE asset=%s bodies=%d constraints=%d"),
        *Asset->GetPathName(), Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
    if (!bApply) return true;
    if (Ref.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("head")) == INDEX_NONE) return false;

    // Create/Update dedicated Soft-Body (Restitution=0.02, high friction) & Hard Rigid-Crystal (Restitution=0.48, density=2.65) PhysicalMaterials!
    auto GetOrCreatePhysMat = [](const TCHAR* PkgPath, const TCHAR* AssetName, float Friction, float StaticFriction, float Restitution, float Density, EFrictionCombineMode::Type RestCombine) -> UPhysicalMaterial*
    {
        UPhysicalMaterial* PM = LoadObject<UPhysicalMaterial>(nullptr, *FString::Printf(TEXT("%s.%s"), PkgPath, AssetName));
        if (!PM)
        {
            UPackage* Pkg = CreatePackage(PkgPath);
            PM = NewObject<UPhysicalMaterial>(Pkg, AssetName, RF_Public | RF_Standalone | RF_Transactional);
            FAssetRegistryModule::AssetCreated(PM);
        }
        if (PM)
        {
            PM->Modify();
            PM->Friction = Friction;
            PM->StaticFriction = StaticFriction;
            PM->Restitution = Restitution;
            PM->Density = Density;
            PM->bOverrideRestitutionCombineMode = true;
            PM->RestitutionCombineMode = RestCombine;
            PM->MarkPackageDirty();
        }
        return PM;
    };

    UPhysicalMaterial* SoftPM = GetOrCreatePhysMat(
        TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_SoftBody"),
        TEXT("PM_CrystalResearcher_SoftBody"),
        0.92f, 0.96f, 0.02f, 1.0f, EFrictionCombineMode::Min);
    UPhysicalMaterial* RigidPM = GetOrCreatePhysMat(
        TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_RigidCrystal"),
        TEXT("PM_CrystalResearcher_RigidCrystal"),
        0.76f, 0.86f, 0.18f, 2.65f, EFrictionCombineMode::Average);

    TArray<FTransform> Frames = Ref.GetRefBonePose();
    for (int32 I = 0; I < Frames.Num(); ++I)
        if (Ref.GetParentIndex(I) >= 0) Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];

    Asset->Modify();
    Asset->SkeletalBodySetups.Reset();
    Asset->ConstraintSetup.Reset();
    Asset->CollisionDisableTable.Reset();

    auto FinalizeBody = [&](USkeletalBodySetup* Body, float MassKg, bool bRigidCrystal, bool bSoftCoat, bool bNoCollisionLiving, bool bForBounds)
    {
        const bool bIsRoot = (Body->BoneName == TEXT("root"));
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        // Keep root strictly Kinematic (matches BlueCrystalKnight -> ZERO locked-root torque fighting pelvis topple!)
        Body->PhysicsType = bIsRoot ? PhysType_Kinematic : PhysType_Default;
        Body->bConsiderForBounds = bForBounds;
        Body->PhysMaterial = bRigidCrystal ? RigidPM : SoftPM;
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, bNoCollisionLiving ? ECR_Ignore : ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Body->DefaultInstance.SetResponseToChannel(ECC_WorldStatic, ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, ECR_Block);
        // Keep DefaultInstance QueryAndPhysics on all physical bodies (except kinematic root) so
        // enabling Ragdoll on death ALWAYS collides cleanly with floors/walls for coat tails & all 19 crystals;
        // while living, Mesh itself is QueryOnly and bNoCollisionLiving bodies ignore ECC_Visibility!
        Body->DefaultInstance.SetCollisionEnabled(bIsRoot ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
        Body->DefaultInstance.SetMassOverride(MassKg, true);
        Body->DefaultInstance.bUseCCD = !bIsRoot;
        Body->DefaultInstance.LinearDamping = bRigidCrystal ? 0.16f : (bSoftCoat ? 0.08f : 0.03f);
        Body->DefaultInstance.AngularDamping = bRigidCrystal ? 0.42f : (bSoftCoat ? 0.16f : 0.06f);
        Body->DefaultInstance.PositionSolverIterationCount = bRigidCrystal ? 12 : 18;
        Body->DefaultInstance.VelocitySolverIterationCount = bRigidCrystal ? 6 : 10;
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
    };

    auto AddSphereBody = [&](const TCHAR* BoneName, float RadiusCm, const FVector& CompOffset, float MassKg, bool bRigid, bool bCoat, bool bNoColl, bool bForBounds)
    {
        const int32 Idx = Ref.FindBoneIndex(BoneName);
        if (Idx == INDEX_NONE) return;
        const FTransform& BoneT = Frames[Idx];
        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = BoneName;
        FKSphereElem Sph;
        Sph.Center = BoneT.InverseTransformPosition(BoneT.GetLocation() + CompOffset);
        Sph.Radius = RadiusCm / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
        Body->AggGeom.SphereElems.Add(Sph);
        FinalizeBody(Body, MassKg, bRigid, bCoat, bNoColl, bForBounds);
    };

    auto AddBoxBody = [&](const TCHAR* BoneName, const FVector& ExtentsCm, const FVector& CompOffset, float MassKg, bool bRigid, bool bCoat, bool bNoColl, bool bForBounds)
    {
        const int32 Idx = Ref.FindBoneIndex(BoneName);
        if (Idx == INDEX_NONE) return;
        const FTransform& BoneT = Frames[Idx];
        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = BoneName;
        const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
        const FTransform LocalT = FTransform(FQuat::Identity, BoneT.GetLocation() + CompOffset).GetRelativeTransform(BoneT);
        FKBoxElem Box;
        Box.Center = LocalT.GetLocation();
        Box.Rotation = LocalT.GetRotation().Rotator();
        Box.X = ExtentsCm.X * ScaleInv;
        Box.Y = ExtentsCm.Y * ScaleInv;
        Box.Z = ExtentsCm.Z * ScaleInv;
        Body->AggGeom.BoxElems.Add(Box);
        FinalizeBody(Body, MassKg, bRigid, bCoat, bNoColl, bForBounds);
    };

    auto AddCapsuleBody = [&](const TCHAR* StartBone, const TCHAR* EndBone, float RadiusCm, float MassKg, bool bRigid = false, bool bCoat = false, bool bNoColl = false)
    {
        const int32 SIdx = Ref.FindBoneIndex(StartBone);
        const int32 EIdx = Ref.FindBoneIndex(EndBone);
        if (SIdx == INDEX_NONE || EIdx == INDEX_NONE) return;
        const FTransform& BoneT = Frames[SIdx];
        const FVector A = BoneT.GetLocation();
        const FVector B = Frames[EIdx].GetLocation();
        const FVector Delta = B - A;
        const float Len = Delta.Size();

        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = StartBone;
        const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
        if (Len < 2.5f)
        {
            FKSphereElem Sph;
            Sph.Center = FVector::ZeroVector;
            Sph.Radius = RadiusCm * ScaleInv;
            Body->AggGeom.SphereElems.Add(Sph);
        }
        else
        {
            const FVector MidWorld = 0.5f * (A + B);
            const FQuat WorldRot = FRotationMatrix::MakeFromZ(Delta / Len).ToQuat();
            const FTransform LocalT = FTransform(WorldRot, MidWorld).GetRelativeTransform(BoneT);

            FKSphylElem Cap;
            Cap.Center = LocalT.GetLocation();
            Cap.Rotation = LocalT.GetRotation().Rotator();
            Cap.Radius = RadiusCm * ScaleInv;
            Cap.Length = FMath::Max(1.5f, Len - RadiusCm * 0.55f) * ScaleInv;
            Body->AggGeom.SphylElems.Add(Cap);
        }
        FinalizeBody(Body, MassKg, bRigid, bCoat, bNoColl, true);
    };

    auto AddDirCapsuleBody = [&](const TCHAR* BoneName, const FVector& CompOffset, const FVector& DirWorld, float RadiusCm, float LenCm, float MassKg, bool bRigid, bool bCoat, bool bNoColl, bool bForBounds)
    {
        const int32 Idx = Ref.FindBoneIndex(BoneName);
        if (Idx == INDEX_NONE) return;
        const FTransform& BoneT = Frames[Idx];
        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = BoneName;
        const FVector Axis = DirWorld.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        const FQuat WorldRot = FRotationMatrix::MakeFromZ(Axis).ToQuat();
        const FTransform LocalT = FTransform(WorldRot, BoneT.GetLocation() + CompOffset).GetRelativeTransform(BoneT);
        const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
        FKSphylElem Cap;
        Cap.Center = LocalT.GetLocation();
        Cap.Rotation = LocalT.GetRotation().Rotator();
        Cap.Radius = RadiusCm * ScaleInv;
        Cap.Length = LenCm * ScaleInv;
        Body->AggGeom.SphylElems.Add(Cap);
        FinalizeBody(Body, MassKg, bRigid, bCoat, bNoColl, bForBounds);
    };

    // =========================================================================
    // PART A: 23 SUPPLE SOFT-BODY HUMANOID & COAT-TAIL BODIES (5-Segment Flexible Spine!)
    // =========================================================================
    AddSphereBody(TEXT("root"), 2.f, FVector::ZeroVector, 1.f, false, false, true, false);
    AddSphereBody(TEXT("pelvis"), 12.0f, FVector(0.f, 0.f, 2.f), 16.f, false, false, false, true);
    AddCapsuleBody(TEXT("spine_01"), TEXT("spine_02"), 10.0f, 6.5f);
    AddCapsuleBody(TEXT("spine_02"), TEXT("spine_03"), 10.4f, 7.0f);
    AddCapsuleBody(TEXT("spine_03"), TEXT("spine_04"), 10.8f, 7.5f);
    AddCapsuleBody(TEXT("spine_04"), TEXT("spine_05"), 11.2f, 8.0f);
    AddCapsuleBody(TEXT("spine_05"), TEXT("neck_01"),  10.2f, 7.0f);
    AddCapsuleBody(TEXT("neck_01"),  TEXT("head"),      5.6f, 2.2f);
    AddSphereBody(TEXT("head"), 7.8f, FVector(0.f, 0.f, 5.f), 4.0f, false, false, false, true);

    AddCapsuleBody(TEXT("upperarm_l"), TEXT("lowerarm_l"), 6.2f, 4.0f);
    AddCapsuleBody(TEXT("lowerarm_l"), TEXT("hand_l"),     5.2f, 2.6f);
    AddSphereBody(TEXT("hand_l"), 4.6f, FVector::ZeroVector, 1.3f, false, false, false, true);

    AddCapsuleBody(TEXT("upperarm_r"), TEXT("lowerarm_r"), 6.2f, 4.0f);
    AddCapsuleBody(TEXT("lowerarm_r"), TEXT("hand_r"),     5.4f, 2.6f);
    AddSphereBody(TEXT("hand_r"), 5.2f, FVector::ZeroVector, 1.3f, false, false, false, true);

    AddCapsuleBody(TEXT("thigh_l"), TEXT("calf_l"), 8.8f, 9.2f);
    AddCapsuleBody(TEXT("calf_l"),  TEXT("foot_l"), 6.8f, 5.5f);
    AddBoxBody(TEXT("foot_l"), FVector(10.f, 21.f, 7.5f), FVector(0.f, 4.f, -3.f), 2.2f, false, false, false, true);

    AddCapsuleBody(TEXT("thigh_r"), TEXT("calf_r"), 8.8f, 9.2f);
    AddCapsuleBody(TEXT("calf_r"),  TEXT("foot_r"), 6.8f, 5.5f);
    AddBoxBody(TEXT("foot_r"), FVector(10.f, 21.f, 7.5f), FVector(0.f, 4.f, -3.f), 2.2f, false, false, false, true);

    // Floppy soft-draping coat tails (QueryAndPhysics on death, ignore ECC_Visibility while living!)
    AddDirCapsuleBody(TEXT("CoatTail_L"), FVector(0.f, -4.f, -18.f), FVector(0.f, -0.15f, -1.f), 4.5f, 22.f, 1.6f, false, true, true, false);
    AddDirCapsuleBody(TEXT("CoatTail_R"), FVector(0.f, -4.f, -18.f), FVector(0.f, -0.15f, -1.f), 4.5f, 22.f, 1.6f, false, true, true, false);

    // =========================================================================
    // PART B: 19 UNCONSTRAINED HARD RIGID-BODY CRYSTAL CHUNKS (0 Constraints!)
    //   Fitted directly from SK_BlueCrystalResearcher's actual UE5 LOD0 vertices as crisp faceted
    //   FKConvexElem hulls (ZERO floating 30-cm offset boxes, ZERO round rolling capsules!).
    //   Finger distal phalanges (_02_l / _03_l) aggregate onto their rigid _01_l root crystal body!
    // =========================================================================
    TMap<FName, TArray<FVector>> CrystalLocalVerts;
    if (const FSkeletalMeshModel* ImportedModel = InMesh->GetImportedModel();
        ImportedModel && !ImportedModel->LODModels.IsEmpty())
    {
        const FSkeletalMeshLODModel& LOD0 = ImportedModel->LODModels[0];
        TArray<FName> BoneToCrystalTarget;
        BoneToCrystalTarget.Init(NAME_None, Ref.GetNum());
        for (int32 BIdx = 0; BIdx < Ref.GetNum(); ++BIdx)
        {
            const FName BName = Ref.GetBoneName(BIdx);
            if (IsRigidCrystalBone(BName))
            {
                BoneToCrystalTarget[BIdx] = BName;
                continue;
            }
            // Aggregate distal crystal finger phalanges (_02_l / _03_l) onto their _01_l rigid crystal root!
            for (int32 Anc = Ref.GetParentIndex(BIdx); Anc >= 0; Anc = Ref.GetParentIndex(Anc))
            {
                const FName AncName = Ref.GetBoneName(Anc);
                if (IsRigidCrystalBone(AncName))
                {
                    BoneToCrystalTarget[BIdx] = AncName;
                    break;
                }
            }
        }

        for (const FSkelMeshSection& Section : LOD0.Sections)
        {
            if (Section.bDisabled) continue;
            for (const FSoftSkinVertex& V : Section.SoftVertices)
            {
                int32 BestBone = INDEX_NONE;
                uint16 BestWeight = 0;
                for (int32 W = 0; W < MAX_TOTAL_INFLUENCES; ++W)
                {
                    if (V.InfluenceWeights[W] > BestWeight && Section.BoneMap.IsValidIndex(V.InfluenceBones[W]))
                    {
                        BestWeight = V.InfluenceWeights[W];
                        BestBone = Section.BoneMap[V.InfluenceBones[W]];
                    }
                }
                if (BestBone == INDEX_NONE || !BoneToCrystalTarget.IsValidIndex(BestBone)) continue;
                const FName TargetCrystal = BoneToCrystalTarget[BestBone];
                if (TargetCrystal.IsNone()) continue;
                const int32 TargetIdx = Ref.FindBoneIndex(TargetCrystal);
                if (TargetIdx == INDEX_NONE) continue;
                const FVector LocalPos = Frames[TargetIdx].InverseTransformPosition(FVector(V.Position));
                CrystalLocalVerts.FindOrAdd(TargetCrystal).Add(LocalPos);
            }
        }
    }

    // 42 uniformly distributed support directions (6 axes + 12 edge diagonals + 8 corners + 16 Fibonacci sphere)
    // produce crisp 18..42-vertex faceted crystal convex polyhedra with exact geometric COM & flat faces!
    TArray<FVector> HullSampleDirs;
    HullSampleDirs.Reserve(42);
    for (int32 Axis = 0; Axis < 3; ++Axis)
    {
        for (float Sgn : { -1.f, 1.f })
        {
            FVector D = FVector::ZeroVector; D[Axis] = Sgn;
            HullSampleDirs.Add(D);
        }
    }
    for (float A : { -1.f, 1.f })
    {
        for (float B : { -1.f, 1.f })
        {
            HullSampleDirs.Add(FVector(A, B, 0.f).GetSafeNormal());
            HullSampleDirs.Add(FVector(A, 0.f, B).GetSafeNormal());
            HullSampleDirs.Add(FVector(0.f, A, B).GetSafeNormal());
            for (float C : { -1.f, 1.f })
                HullSampleDirs.Add(FVector(A, B, C).GetSafeNormal());
        }
    }
    constexpr int32 FibCount = 16;
    const float GoldenAngle = PI * (3.f - FMath::Sqrt(5.f));
    for (int32 K = 0; K < FibCount; ++K)
    {
        const float Y = 1.f - (2.f * (float(K) + 0.5f) / float(FibCount));
        const float Rad = FMath::Sqrt(FMath::Max(0.f, 1.f - Y * Y));
        const float Theta = GoldenAngle * float(K);
        HullSampleDirs.Add(FVector(FMath::Cos(Theta) * Rad, Y, FMath::Sin(Theta) * Rad).GetSafeNormal());
    }

    auto AddFittedCrystalBody = [&](const TCHAR* BoneName, float MassKg, bool bNoCollLiving, bool bForBounds, const FVector& FallbackExtentsCm)
    {
        const int32 Idx = Ref.FindBoneIndex(BoneName);
        if (Idx == INDEX_NONE) return;
        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = BoneName;

        const TArray<FVector>* LocalVerts = CrystalLocalVerts.Find(FName(BoneName));
        bool bBuiltConvex = false;
        FBox LocalBounds(ForceInit);
        if (LocalVerts && LocalVerts->Num() >= 8)
        {
            for (const FVector& P : *LocalVerts) LocalBounds += P;

            // Gather extremal support vertices along 42 directions (deduplicated within 0.35 cm)
            TArray<FVector> ExtremalPts;
            ExtremalPts.Reserve(HullSampleDirs.Num());
            for (const FVector& Dir : HullSampleDirs)
            {
                double BestDot = -DBL_MAX;
                FVector BestPt = FVector::ZeroVector;
                for (const FVector& P : *LocalVerts)
                {
                    const double D = FVector::DotProduct(P, Dir);
                    if (D > BestDot) { BestDot = D; BestPt = P; }
                }
                bool bDup = false;
                for (const FVector& E : ExtremalPts)
                {
                    if (FVector::DistSquared(E, BestPt) < FMath::Square(0.35f)) { bDup = true; break; }
                }
                if (!bDup) ExtremalPts.Add(BestPt);
            }

            UE::Geometry::FConvexHull3d Hull;
            if (ExtremalPts.Num() >= 4 && Hull.Solve(ExtremalPts.Num(), [&](int32 I) { return ExtremalPts[I]; }))
            {
                TSet<int32> UsedIdx;
                for (const UE::Geometry::FIndex3i& Tri : Hull.GetTriangles())
                {
                    UsedIdx.Add(Tri.A); UsedIdx.Add(Tri.B); UsedIdx.Add(Tri.C);
                }
                if (UsedIdx.Num() >= 4)
                {
                    FKConvexElem Convex;
                    Convex.VertexData.Reserve(UsedIdx.Num());
                    for (int32 VIdx : UsedIdx) Convex.VertexData.Add(ExtremalPts[VIdx]);
                    Convex.UpdateElemBox();
                    Convex.SetName(FName(*FString::Printf(TEXT("CrystalHull_%s"), BoneName)));
                    Convex.SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
                    Convex.SetContributeToMass(true);
                    Body->AggGeom.ConvexElems.Add(MoveTemp(Convex));
                    bBuiltConvex = true;
                }
            }
        }

        if (!bBuiltConvex)
        {
            FKBoxElem Box;
            if (LocalBounds.IsValid)
            {
                Box.Center = LocalBounds.GetCenter();
                Box.Rotation = FRotator::ZeroRotator;
                const FVector Sz = LocalBounds.GetSize();
                Box.X = FMath::Max(2.0f, float(Sz.X));
                Box.Y = FMath::Max(2.0f, float(Sz.Y));
                Box.Z = FMath::Max(2.0f, float(Sz.Z));
            }
            else
            {
                Box.Center = FVector::ZeroVector;
                Box.Rotation = FRotator::ZeroRotator;
                Box.X = FallbackExtentsCm.X;
                Box.Y = FallbackExtentsCm.Y;
                Box.Z = FallbackExtentsCm.Z;
            }
            Body->AggGeom.BoxElems.Add(Box);
        }

        FinalizeBody(Body, MassKg, true, false, bNoCollLiving, bForBounds);

        // Verify Chaos actually cooked a valid convex mesh; fall back to fitted AABB box if degenerate!
        if (bBuiltConvex && Body->AggGeom.ConvexElems.Num() > 0 && !Body->AggGeom.ConvexElems[0].GetChaosConvexMesh())
        {
            Body->AggGeom.ConvexElems.Reset();
            FKBoxElem Box;
            Box.Center = LocalBounds.IsValid ? LocalBounds.GetCenter() : FVector::ZeroVector;
            Box.Rotation = FRotator::ZeroRotator;
            const FVector Sz = LocalBounds.IsValid ? LocalBounds.GetSize() : FallbackExtentsCm;
            Box.X = FMath::Max(2.0f, float(Sz.X));
            Box.Y = FMath::Max(2.0f, float(Sz.Y));
            Box.Z = FMath::Max(2.0f, float(Sz.Z));
            Body->AggGeom.BoxElems.Add(Box);
            Body->InvalidatePhysicsData();
            Body->CreatePhysicsMeshes();
            bBuiltConvex = false;
        }

        const int32 HullPts = (bBuiltConvex && Body->AggGeom.ConvexElems.Num() > 0) ? Body->AggGeom.ConvexElems[0].VertexData.Num() : 0;
        const FVector LC = LocalBounds.IsValid ? LocalBounds.GetCenter() : FVector::ZeroVector;
        const FVector LS = LocalBounds.IsValid ? LocalBounds.GetSize() : FallbackExtentsCm;
        UE_LOG(LogTemp, Display, TEXT("RESEARCHER_CRYSTAL_HULL bone=%s verts=%d convex=%d hull_pts=%d local_center=(%.1f,%.1f,%.1f) local_size=(%.1f,%.1f,%.1f)"),
            BoneName, LocalVerts ? LocalVerts->Num() : 0, bBuiltConvex ? 1 : 0, HullPts,
            LC.X, LC.Y, LC.Z, LS.X, LS.Y, LS.Z);
    };

    AddFittedCrystalBody(TEXT("CrystalHead_Core"),      7.5f, false, true,  FVector(19.f, 40.f, 16.f));
    AddFittedCrystalBody(TEXT("CrystalHead_SpireL"),    3.4f, false, true,  FVector(11.f, 46.f, 13.f));
    AddFittedCrystalBody(TEXT("CrystalHead_SpireR"),    3.2f, false, true,  FVector(12.f, 44.f, 10.f));
    AddFittedCrystalBody(TEXT("CrystalHead_CrownB"),    3.2f, false, true,  FVector(18.f, 35.f, 11.f));

    AddFittedCrystalBody(TEXT("CrystalArm_Upper"),      2.6f, false, true,  FVector(12.f, 18.f, 11.f));
    AddFittedCrystalBody(TEXT("CrystalArm_Lower"),      2.4f, false, true,  FVector(10.f, 18.f, 10.f));
    AddFittedCrystalBody(TEXT("CrystalHand_Palm"),      2.0f, false, true,  FVector( 9.f, 14.f, 10.f));
    AddFittedCrystalBody(TEXT("CrystalChest_Core"),     2.2f, false, true,  FVector(12.f, 17.f, 10.f));

    AddFittedCrystalBody(TEXT("CrystalBack_WingL"),     4.0f, true,  false, FVector(18.f, 44.f, 20.f));
    AddFittedCrystalBody(TEXT("CrystalBack_WingR"),     4.0f, true,  false, FVector(16.f, 43.f, 18.f));
    AddFittedCrystalBody(TEXT("CrystalBack_Spine"),     3.8f, true,  false, FVector(37.f, 34.f, 23.f));
    AddFittedCrystalBody(TEXT("CrystalArmR_Splinters"), 1.0f, true,  false, FVector(18.f, 13.f,  7.f));
    AddFittedCrystalBody(TEXT("CrystalLeg_ShardR"),     0.75f, true, false, FVector( 4.f,  9.f,  3.f));
    AddFittedCrystalBody(TEXT("CrystalLeg_ShardL"),     0.75f, true, false, FVector( 3.f,  7.f,  3.f));

    // All 5 Left Crystal Finger chains (child phalanges _02_l/_03_l aggregated directly into _01_l convex hulls!)
    for (const TCHAR* FingerRoot : { TEXT("thumb_01_l"), TEXT("index_01_l"), TEXT("middle_01_l"), TEXT("ring_01_l"), TEXT("pinky_01_l") })
    {
        AddFittedCrystalBody(FingerRoot, 0.40f, true, false, FVector(3.5f, 11.5f, 3.0f));
    }

    Asset->UpdateBodySetupIndexMap();

    // =========================================================================
    // PART C: 22 ANATOMICALLY ALIGNED SOFT-BODY CONSTRAINTS (ONLY for Humanoid + CoatTail!)
    //   CRITICAL: UE5 FConstraintInstance uses Frame +X = Twist, +Z = Swing1, +Y = Swing2!
    //   SK_BlueCrystalResearcher bones use +Y along the limb, so we explicitly construct every
    //   joint's Frame1/Frame2 with X = true bone longitudinal axis and Z = true sagittal flexion
    //   axis (plus anatomical mid-bend offset on knees/elbows -> 0..115 deg supple fold, NEVER locked!).
    //   ZERO constraints are added for the 19 IsRigidCrystalBone() chunks so they fly free!
    // =========================================================================
    const auto BoneLoc = [&](const TCHAR* BName) -> FVector
    {
        const int32 BIdx = Ref.FindBoneIndex(BName);
        return (BIdx != INDEX_NONE) ? Frames[BIdx].GetLocation() : FVector::ZeroVector;
    };
    const FVector CharFwd  = (BoneLoc(TEXT("ball_l")) - BoneLoc(TEXT("foot_l"))).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::RightVector);
    const FVector CharLeft = (BoneLoc(TEXT("thigh_l")) - BoneLoc(TEXT("thigh_r"))).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
    const FVector CharUp   = FVector::UpVector;

    auto ChildDirForBone = [&](FName BoneName, int32 BoneIdx, int32 ParentIdx) -> FVector
    {
        static const TMap<FName, FName> PrimaryChild = {
            { TEXT("pelvis"),     TEXT("spine_01") },
            { TEXT("spine_01"),   TEXT("spine_02") },
            { TEXT("spine_02"),   TEXT("spine_03") },
            { TEXT("spine_03"),   TEXT("spine_04") },
            { TEXT("spine_04"),   TEXT("spine_05") },
            { TEXT("spine_05"),   TEXT("neck_01") },
            { TEXT("neck_01"),    TEXT("head") },
            { TEXT("thigh_l"),    TEXT("calf_l") },
            { TEXT("calf_l"),     TEXT("foot_l") },
            { TEXT("foot_l"),     TEXT("ball_l") },
            { TEXT("thigh_r"),    TEXT("calf_r") },
            { TEXT("calf_r"),     TEXT("foot_r") },
            { TEXT("foot_r"),     TEXT("ball_r") },
            { TEXT("upperarm_l"), TEXT("lowerarm_l") },
            { TEXT("lowerarm_l"), TEXT("hand_l") },
            { TEXT("upperarm_r"), TEXT("lowerarm_r") },
            { TEXT("lowerarm_r"), TEXT("hand_r") },
        };
        if (const FName* Ch = PrimaryChild.Find(BoneName))
        {
            const int32 CIdx = Ref.FindBoneIndex(*Ch);
            if (CIdx != INDEX_NONE)
            {
                const FVector D = Frames[CIdx].GetLocation() - Frames[BoneIdx].GetLocation();
                if (D.SizeSquared() > 1.f) return D.GetSafeNormal();
            }
        }
        if (BoneName == TEXT("head")) return CharUp;
        if (IsSoftCoatBone(BoneName)) return -CharUp;
        const FVector Fallback = Frames[BoneIdx].GetLocation() - Frames[ParentIdx].GetLocation();
        return Fallback.GetSafeNormal(UE_SMALL_NUMBER, CharUp);
    };

    for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        const FName Name = Asset->SkeletalBodySetups[I]->BoneName;
        // Skip kinematic root, free pelvis root of ragdoll, and all 19 unconstrained rigid crystal chunks!
        if (Name == TEXT("root") || Name == TEXT("pelvis") || IsRigidCrystalBone(Name)) continue;

        const int32 Bone = Ref.FindBoneIndex(Name);
        int32 Parent = Ref.GetParentIndex(Bone);
        while (Parent >= 0)
        {
            const FName Cand = Ref.GetBoneName(Parent);
            if (Cand != TEXT("root") && !IsRigidCrystalBone(Cand) && Asset->FindBodyIndex(Cand) != INDEX_NONE) break;
            Parent = Ref.GetParentIndex(Parent);
        }
        if (Parent < 0) continue;
        const FName ParentName = Ref.GetBoneName(Parent);

        auto* Joint = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
        auto& C = Joint->DefaultInstance;
        C.JointName = Name;
        C.ConstraintBone1 = Name;
        C.ConstraintBone2 = ParentName;

        const bool bRootJoint = (ParentName == TEXT("root"));
        const FVector LongAxis = ChildDirForBone(Name, Bone, Parent);
        // Align JointFrame: +X = LongAxis (Twist), +Z = primary flexion hinge (Swing1), +Y = lateral swing (Swing2)
        FVector HingeZ = CharLeft;
        if (FMath::Abs(FVector::DotProduct(LongAxis, HingeZ)) > 0.88f) HingeZ = CharUp;
        const FQuat JointWorldRot = FRotationMatrix::MakeFromXZ(LongAxis, HingeZ).ToQuat();
        FQuat ParentFrameRot = JointWorldRot;

        // Supple soft-body anatomical limits (Swing1=flexion around Z, Swing2=lateral around Y, Twist=axial around X)
        FVector Limits(46.f, 38.f, 32.f); // 5-segment supple spine -> 230 deg cumulative liquid drape!
        const FString N = Name.ToString();
        if (N.StartsWith(TEXT("CoatTail_")))
        {
            Limits = FVector(95.f, 78.f, 52.f);
        }
        else if (N.StartsWith(TEXT("thigh_")))
        {
            // Offset neutral cone forward (+24 deg) so legs fold deep forward & splay wide limp!
            const FVector BendAxis = JointWorldRot.GetAxisZ();
            const FQuat PosQ(BendAxis, FMath::DegreesToRadians(24.f));
            const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-24.f));
            const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), CharFwd)) ? PosQ : NegQ;
            ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
            Limits = FVector(88.f, 68.f, 48.f);
        }
        else if (N.StartsWith(TEXT("calf_")))
        {
            // Anatomical one-way knee hinge: offset ParentFrame 58 deg toward BACKWARD flexion (-CharFwd)
            // with Swing1=62 deg -> knees freely fold 0..120 deg backward and NEVER lock straight!
            const FVector BendAxis = JointWorldRot.GetAxisZ();
            const FQuat PosQ(BendAxis, FMath::DegreesToRadians(58.f));
            const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-58.f));
            const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), -CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), -CharFwd)) ? PosQ : NegQ;
            ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
            Limits = FVector(62.f, 18.f, 18.f);
        }
        else if (N.StartsWith(TEXT("foot_")))
        {
            Limits = FVector(55.f, 36.f, 30.f);
        }
        else if (N.StartsWith(TEXT("upperarm_")))
        {
            Limits = FVector(115.f, 95.f, 70.f);
        }
        else if (N.StartsWith(TEXT("lowerarm_")))
        {
            // Anatomical elbow hinge: offset 52 deg toward forward-inward bend (+CharFwd) -> 0..112 deg limp fold!
            const FVector BendAxis = JointWorldRot.GetAxisZ();
            const FQuat PosQ(BendAxis, FMath::DegreesToRadians(52.f));
            const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-52.f));
            const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), CharFwd)) ? PosQ : NegQ;
            ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
            Limits = FVector(60.f, 24.f, 34.f);
        }
        else if (N.StartsWith(TEXT("hand_")))
        {
            Limits = FVector(65.f, 48.f, 42.f);
        }
        else if (Name == TEXT("head") || Name == TEXT("neck_01"))
        {
            Limits = FVector(58.f, 52.f, 45.f);
        }

        const FTransform Anchor1(bRootJoint ? Frames[Bone].GetRotation() : JointWorldRot, Frames[Bone].GetLocation());
        const FTransform Anchor2(bRootJoint ? Frames[Bone].GetRotation() : ParentFrameRot, Frames[Bone].GetLocation());
        C.SetRefFrame(EConstraintFrame::Frame1, Anchor1.GetRelativeTransform(Frames[Bone]));
        C.SetRefFrame(EConstraintFrame::Frame2, Anchor2.GetRelativeTransform(Frames[Parent]));
        C.SetLinearXLimit(LCM_Locked, 0.f);
        C.SetLinearYLimit(LCM_Locked, 0.f);
        C.SetLinearZLimit(LCM_Locked, 0.f);

        C.SetAngularSwing1Limit(bRootJoint ? ACM_Locked : ACM_Limited, Limits.X);
        C.SetAngularSwing2Limit(bRootJoint ? ACM_Locked : ACM_Limited, Limits.Y);
        C.SetAngularTwistLimit(bRootJoint ? ACM_Locked : ACM_Limited, Limits.Z);
        if (!bRootJoint)
        {
            // Plush soft-constraint cushion at joint boundaries (eliminates stiff metallic clack!)
            C.ProfileInstance.ConeLimit.bSoftConstraint = true;
            C.ProfileInstance.ConeLimit.Stiffness = 65.f;
            C.ProfileInstance.ConeLimit.Damping = 10.f;
            C.ProfileInstance.TwistLimit.bSoftConstraint = true;
            C.ProfileInstance.TwistLimit.Stiffness = 55.f;
            C.ProfileInstance.TwistLimit.Damping = 9.f;
        }
        C.SetDisableCollision(true);

        Asset->ConstraintSetup.Add(Joint);
        Asset->DisableCollision(I, Asset->FindBodyIndex(ParentName));
    }

    // =========================================================================
    // PART D: Disable Ref-Pose Overlapping Pairs (ZERO initial Chaos depenetration pop!)
    //   Checks spheres, capsules AND boxes so neighboring crystal chunks & host limbs never
    //   explode on frame 0 while still colliding 100% cleanly with dungeon floors/walls/rocks!
    // =========================================================================
    auto ComputeBodyRefSphere = [&](const USkeletalBodySetup* B, FVector& OutCenter, float& OutRadius)
    {
        const int32 BIdx = Ref.FindBoneIndex(B->BoneName);
        const FTransform& T = Frames[BIdx];
        const float Sc = float(T.GetScale3D().GetAbsMax());
        FBox Box(ForceInit);
        for (const FKSphereElem& E : B->AggGeom.SphereElems)
        {
            const FVector C = T.TransformPosition(E.Center);
            const float R = E.Radius * Sc;
            Box += FBox(C - FVector(R), C + FVector(R));
        }
        for (const FKSphylElem& E : B->AggGeom.SphylElems)
        {
            const FVector C = T.TransformPosition(E.Center);
            const FVector D = T.TransformVectorNoScale(E.Rotation.Quaternion().GetAxisZ()) * (E.Length * Sc * 0.5f);
            const float R = E.Radius * Sc;
            Box += FBox(C - D - FVector(R), C - D + FVector(R));
            Box += FBox(C + D - FVector(R), C + D + FVector(R));
        }
        for (const FKBoxElem& E : B->AggGeom.BoxElems)
        {
            const FVector C = T.TransformPosition(E.Center);
            const float R = FVector(E.X, E.Y, E.Z).Size() * 0.5f * Sc;
            Box += FBox(C - FVector(R), C + FVector(R));
        }
        for (const FKConvexElem& E : B->AggGeom.ConvexElems)
        {
            for (const FVector& V : E.VertexData)
            {
                Box += T.TransformPosition(V);
            }
        }
        if (Box.IsValid)
        {
            OutCenter = Box.GetCenter();
            OutRadius = float(Box.GetExtent().Size());
        }
        else
        {
            OutCenter = T.GetLocation();
            OutRadius = 4.f;
        }
    };

    const int32 NumBodies = Asset->SkeletalBodySetups.Num();
    TArray<FVector> Centers; Centers.SetNum(NumBodies);
    TArray<float> Radii;     Radii.SetNum(NumBodies);
    for (int32 I = 0; I < NumBodies; ++I)
        ComputeBodyRefSphere(Asset->SkeletalBodySetups[I], Centers[I], Radii[I]);

    for (int32 I = 0; I < NumBodies; ++I)
    {
        for (int32 J = I + 1; J < NumBodies; ++J)
        {
            const FName NA = Asset->SkeletalBodySetups[I]->BoneName;
            const FName NB = Asset->SkeletalBodySetups[J]->BoneName;
            const bool bRootPair = (NA == TEXT("root") || NB == TEXT("root"));
            const bool bNear = FVector::DistSquared(Centers[I], Centers[J]) < FMath::Square(Radii[I] + Radii[J] + 3.5f);
            if (bRootPair || bNear)
            {
                Asset->DisableCollision(I, J);
            }
        }
    }

    Asset->UpdateBoundsBodiesArray();
    Asset->MarkPackageDirty();
    InMesh->SetEnablePerPolyCollision(false);
    InMesh->MarkPackageDirty();

    UE_LOG(LogTemp, Display, TEXT("RESEARCHER_PHYSICS_AFTER asset=%s bodies=%d constraints=%d soft_pm=%s rigid_pm=%s"),
        *Asset->GetPathName(), Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num(),
        SoftPM ? *SoftPM->GetPathName() : TEXT("null"),
        RigidPM ? *RigidPM->GetPathName() : TEXT("null"));
    return true;
#else
    return false;
#endif
}
