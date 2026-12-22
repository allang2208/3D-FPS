#include "BlueCrystalOreSpider.h"
#include "BlueCrystalShardProjectile.h"
#include "DemolisherBombProjectile.h"
#include "FatZombieAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidKnockdownComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "SecurityHatComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Movement/EntityBodyContact.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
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
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace
{
constexpr TCHAR SpiderMeshPath[]         = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Meshes/SK_BlueCrystalOreSpider.SK_BlueCrystalOreSpider");
constexpr TCHAR SpiderShardPath[]        = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Shard.SM_BlueCrystalSpider_Shard");
constexpr TCHAR SpiderDebrisPath[]       = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Debris.SM_BlueCrystalSpider_Debris");
constexpr TCHAR SpiderIdleAnimPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Idle.A_OreSpider_Idle");
constexpr TCHAR SpiderWalkAnimPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Walk.A_OreSpider_Walk");
constexpr TCHAR SpiderEmergeAnimPath[]   = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Emerge.A_OreSpider_Emerge");
constexpr TCHAR SpiderThrowAnimPath[]    = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Throw.A_OreSpider_Throw");
constexpr TCHAR SpiderSlamAnimPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Slam.A_OreSpider_Slam");
constexpr TCHAR SpiderHitAnimPath[]      = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Hit.A_OreSpider_Hit");
constexpr TCHAR SpiderStaggerAnimPath[]  = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_Stagger.A_OreSpider_Stagger");
constexpr TCHAR SpiderDeathSlamPath[]    = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_DeathSlam.A_OreSpider_DeathSlam");
constexpr TCHAR SpiderDeathShatterPath[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Animations/A_OreSpider_DeathShatter.A_OreSpider_DeathShatter");
constexpr TCHAR SpiderRipAudioPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalRip.S_OreSpider_CrystalRip");
constexpr TCHAR SpiderImpactAudioPath[]  = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_CrystalImpact.S_OreSpider_CrystalImpact");
constexpr TCHAR SpiderShatterAudioPath[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Audio/S_OreSpider_DeathShatter.S_OreSpider_DeathShatter");
constexpr TCHAR SpiderShockwaveMatPath[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave.M_BlueCrystalSpider_Shockwave");
constexpr TCHAR SpiderCrystalMatPath[]   = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Crystal.M_BlueCrystalSpider_Crystal");
} // namespace

ABlueCrystalOreSpider::ABlueCrystalOreSpider(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
    // 164 cm tall × ~180 cm wide 8-limbed crystal-rock cluster -> fits existing HandBrain (62 x 204) NavData cleanly!
    GetCapsuleComponent()->InitCapsuleSize(60.f, 80.f);
    BareSkullCapsuleRadius = 60.f;
    BareSkullCapsuleHalfHeight = 80.f;

    Tags.Remove(TEXT("MinerZombie"));
    Tags.Add(TEXT("BlueCrystalOreSpider"));
    Tags.Add(TEXT("KnockdownImmune"));

    // Lv6 Elite stats derived from legacy oreSpider (HP 650, speed 225, Str55/Dex35/Con20/Int15/Wis15/Luck20)
    Level = 6;
    Rank = EMonsterRank::Elite;
    MaxHealth = Health = 650.f;
    AttackDamage = 44.f; // Throw 1.25x = 55; Slam Inner 2.0x = 88 + 2s Stun; Slam Outer 1.0x = 44
    WalkSpeed = 225.f;
    // V9.0 metachronal arachnid walk: 40 cm unified 8-leg stride / (0.40s * 0.65 stance) = 153.85 cm/s @ 1.0x
    // -> ~1.46x at 225 cm/s (calm, weighty predatory scuttle with 0.0 cm/s foot skating!)
    // V11.0 Bilibili Alternating Tetrapod + High-Arch Spider Walk: 50cm unified stride / (0.40s * 0.58 stance) = 215.52 cm/s -> 1.04x real-time @ 225 cm/s with 0.0 cm/s foot skating!
    AnimationWalkSpeed = 215.52f;
    AggroRadius = 2200.f;
    LeashRadius = 4200.f;
    AttackRange = SlamOuterRadius / MonsterCombatTuning::AttackDistanceScale;
    MeleeReachGraceCM = 20.f;
    ContactTime = SlamImpactTime;
    ContactEnd = SlamImpactTime + 0.14f;
    SwingSoundTime = ThrowReleaseTime - 0.12f;
    RecoveryTime = 0.72f;
    CorpseSeconds = 15.f;
    ExperienceReward = 260;

    // Non-humanoid crystal-rock organism: helmet is fused into carapace, death shatters into crystal rubble (no ragdoll/knockdown)
    bHelmetBlocksFirstHeadshot = false;
    bDeathRagdoll = false;
    if (Knockdown) Knockdown->bEnabled = false;
    if (Combat) Combat->DizzyPlayRate = 1.0f;

    GetCharacterMovement()->RotationRate = FRotator(0.f, 360.f, 0.f);
    ArcPathing.ArcStrength = 0.16f;
    AnimationBlendSeconds = 0.16f;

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

    // Held sapphire crystal shard snapped to CrystalSocket_R during Crystal Throw windup (0.38s .. 1.12s)
    HeldCrystalMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HeldCrystalMesh"));
    HeldCrystalMesh->SetupAttachment(GetMesh(), TEXT("CrystalSocket_R"));
    HeldCrystalMesh->SetMobility(EComponentMobility::Movable);
    HeldCrystalMesh->BodyInstance.bAutoWeld = false;
    HeldCrystalMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HeldCrystalMesh->SetGenerateOverlapEvents(false);
    HeldCrystalMesh->SetCanEverAffectNavigation(false);
    HeldCrystalMesh->SetCastShadow(false);
    HeldCrystalMesh->bReceivesDecals = false;
    HeldCrystalMesh->SetVisibleInRayTracing(false);
    HeldCrystalMesh->bAffectDistanceFieldLighting = false;
    HeldCrystalMesh->SetCullDistance(5000.f);
    HeldCrystalMesh->SetVisibility(false);

    // Terrain-conforming ground warning ring for Leap Slam & Death Slam (R=350 cm)
    SlamWarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("SlamWarningRing"));
    SlamWarningRing->SetupAttachment(RootComponent);
    SlamWarningRing->SetAbsolute(true, true, true);
    SlamWarningRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SlamWarningRing->SetGenerateOverlapEvents(false);
    SlamWarningRing->SetCanEverAffectNavigation(false);
    SlamWarningRing->SetCastShadow(false);
    SlamWarningRing->bReceivesDecals = false;
    SlamWarningRing->SetVisibleInRayTracing(false);
    SlamWarningRing->bAffectDistanceFieldLighting = false;
    SlamWarningRing->SetCullDistance(5500.f);
    SlamWarningRing->SetVisibility(false);

    // Deep mineral-groan & skittering heavy footstep audio cadence
    IdleVoiceVolume = 0.42f;
    IdleVoicePitchMin = 0.72f;
    IdleVoicePitchMax = 0.80f;
    IdleVoiceFalloffCM = 920.f;
    ChaseSoundCooldown = 10.0f;
    ChaseSoundVolume = 0.34f;
    ChaseSoundPitchMin = 0.68f;
    ChaseSoundPitchMax = 0.76f;
    StepStrideDistanceCM = 82.f;
    MinStepIntervalSeconds = 0.34f;
    StepSoundVolume = 0.30f;
    StepPitchMin = 0.82f;
    StepPitchMax = 0.96f;
    StepFalloffDistanceCM = 960.f;
    if (BodyVoice)
    {
        BodyVoice->VolumeMultiplier = IdleVoiceVolume;
        BodyVoice->AttenuationOverrides.AttenuationShapeExtents = FVector(140.f, 0.f, 0.f);
        BodyVoice->AttenuationOverrides.FalloffDistance = IdleVoiceFalloffCM;
    }
    if (StepVoice) StepVoice->AttenuationOverrides.FalloffDistance = StepFalloffDistanceCM;

    ConfigureEquipmentLights();
}

void ABlueCrystalOreSpider::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
    Out.AddUnique(FSoftObjectPath(SpiderMeshPath));
    Out.AddUnique(FSoftObjectPath(SpiderIdleAnimPath));
    Out.AddUnique(FSoftObjectPath(SpiderWalkAnimPath));
    Out.AddUnique(FSoftObjectPath(SpiderEmergeAnimPath));
    Out.AddUnique(FSoftObjectPath(SpiderThrowAnimPath));
    Out.AddUnique(FSoftObjectPath(SpiderSlamAnimPath));
    Out.AddUnique(FSoftObjectPath(SpiderHitAnimPath));
    Out.AddUnique(FSoftObjectPath(SpiderStaggerAnimPath));
    Out.AddUnique(FSoftObjectPath(SpiderDeathSlamPath));
    Out.AddUnique(FSoftObjectPath(SpiderDeathShatterPath));
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(SpiderShardPath));
        Out.AddUnique(FSoftObjectPath(SpiderDebrisPath));
        Out.AddUnique(FSoftObjectPath(SpiderCrystalMatPath));
        Out.AddUnique(FSoftObjectPath(SpiderShockwaveMatPath));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock.M_BlueCrystalSpider_HostRock")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Boot.M_BlueCrystalSpider_Boot")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Seam.M_BlueCrystalSpider_Seam")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Eye.M_BlueCrystalSpider_Eye")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Helmet.M_BlueCrystalSpider_Helmet")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_Fracture.T_OreSpider_Crystal_Fracture")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_N.T_OreSpider_Crystal_N")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_B.T_cavern_dark_cliff_B")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_N.T_cavern_dark_cliff_N")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_ORM.T_cavern_dark_cliff_ORM")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N.T_cavern_rock_raw_N")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body.M_MinerZombie_Body")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head.M_MinerZombie_Head")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand.M_MinerZombie_Hand")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust.M_SupportBeam_SlamDust")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonFissure.M_ForemanSummonFissure")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonBlackSmoke.M_ForemanSummonBlackSmoke")));
        Out.AddUnique(FSoftObjectPath(SpiderRipAudioPath));
        Out.AddUnique(FSoftObjectPath(SpiderImpactAudioPath));
        Out.AddUnique(FSoftObjectPath(SpiderShatterAudioPath));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/SupportBeamBrute/Audio/S_SupportBeam_FistSlam.S_SupportBeam_FistSlam")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceWall/SlamV3/NS_IceWallLanding.NS_IceWallLanding")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MineZombie_Idle.S_MineZombie_Idle")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw.S_LanternMiner_Throw")));
    }
}

void ABlueCrystalOreSpider::EnsureAssetsLoaded()
{
    if (bMinerAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
    bMinerAssetsLoaded = true;

    EnsureCommonMinerAudioAndAI();

    if (!VisualMesh) VisualMesh = LoadObject<USkeletalMesh>(nullptr, SpiderMeshPath);
    if (!IdleClip) IdleClip = LoadObject<UAnimSequence>(nullptr, SpiderIdleAnimPath);
    if (!WalkClip) WalkClip = LoadObject<UAnimSequence>(nullptr, SpiderWalkAnimPath);
    if (!EmergeClip) EmergeClip = LoadObject<UAnimSequence>(nullptr, SpiderEmergeAnimPath);
    if (!ThrowClip) ThrowClip = LoadObject<UAnimSequence>(nullptr, SpiderThrowAnimPath);
    if (!SlamClip) SlamClip = LoadObject<UAnimSequence>(nullptr, SpiderSlamAnimPath);
    if (!HitReactionClip) HitReactionClip = LoadObject<UAnimSequence>(nullptr, SpiderHitAnimPath);
    if (!StaggerClip) StaggerClip = LoadObject<UAnimSequence>(nullptr, SpiderStaggerAnimPath);
    if (!DeathSlamClip) DeathSlamClip = LoadObject<UAnimSequence>(nullptr, SpiderDeathSlamPath);
    if (!DeathShatterClip) DeathShatterClip = LoadObject<UAnimSequence>(nullptr, SpiderDeathShatterPath);

    AttackClip = SlamClip ? SlamClip.Get() : ThrowClip.Get();
    DeathClip = DeathSlamClip ? DeathSlamClip.Get() : DeathShatterClip.Get();

    IdleVariants.Reset();   if (IdleClip) IdleVariants.Add(IdleClip);
    WalkVariants.Reset();   if (WalkClip) WalkVariants.Add(WalkClip);
    AttackVariants.Reset();
    HitVariants.Reset();    if (HitReactionClip) HitVariants.Add(HitReactionClip);
    StaggerVariants.Reset(); if (StaggerClip) StaggerVariants.Add(StaggerClip);
    DeathVariants.Reset();  if (DeathClip) DeathVariants.Add(DeathClip);

    // Pre-assign matching 50-bone hit/stun clips so UMonsterCombatComponent::LoadHumanoidStun NEVER loads humanoid A_Nurse_Dizzy!
    if (Combat)
    {
        if (HitReactionClip) Combat->HitClip = HitReactionClip;
        if (StaggerClip) Combat->DizzyClip = StaggerClip;
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        if (HeldCrystalMesh && !HeldCrystalMesh->GetStaticMesh())
        {
            if (UStaticMesh* ShardAsset = LoadObject<UStaticMesh>(nullptr, SpiderShardPath))
                HeldCrystalMesh->SetStaticMesh(ShardAsset);
        }
        if (!SlamWarningRingMaterial)
            SlamWarningRingMaterial = ADemolisherBombProjectile::ResolveWarningZoneMaterial();
        if (SlamWarningRing && SlamWarningRingMaterial)
            SlamWarningRing->SetMaterial(0, SlamWarningRingMaterial);
        if (!CrystalRipSound)
            CrystalRipSound = LoadObject<USoundBase>(nullptr, SpiderRipAudioPath);
        if (!CrystalImpactSound)
            CrystalImpactSound = LoadObject<USoundBase>(nullptr, SpiderImpactAudioPath);
        if (!DeathShatterSound)
            DeathShatterSound = LoadObject<USoundBase>(nullptr, SpiderShatterAudioPath);
        if (!ThrowSound)
            ThrowSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_LanternMiner_Throw.S_LanternMiner_Throw"));
        if (!StepSoundA)
        {
            if (USoundBase* WalkSfx = LoadObject<USoundBase>(nullptr, TEXT("/Game/Monsters/MineZombies/Audio/S_MinerZombie_Walk.S_MinerZombie_Walk")))
            {
                StepSoundA = WalkSfx;
                StepSoundB = WalkSfx;
            }
        }
        // Keep NurseDeathSound null: DeathShatterSound MUST fire ONLY inside PresentDeathShatter() after the 1.55s Final Leap Slam,
        // NOT prematurely at t=0.00s when ANurseZombie::SetState(Dead) runs!
        NurseDeathSound = nullptr;
    }

    AlignVisual();
    AttachEquipment();
}

void ABlueCrystalOreSpider::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalOreSpider, AttackCue);
    DOREPLIFETIME(ABlueCrystalOreSpider, DeathSlamStartServerTime);
    DOREPLIFETIME(ABlueCrystalOreSpider, DeathSlamHitServerTime);
    DOREPLIFETIME(ABlueCrystalOreSpider, DeathShatterServerTime);
    DOREPLIFETIME(ABlueCrystalOreSpider, bDeathSlamHitDone);
    DOREPLIFETIME(ABlueCrystalOreSpider, bDeathShattered);
}

void ABlueCrystalOreSpider::AlignVisual()
{
    // Do NOT call Super::AlignVisual() — SK_BlueCrystalOreSpider owns 9 dedicated material slots on the mesh asset!
    if (!VisualMesh || !GetMesh()) return;
    GetMesh()->SetSkeletalMeshAsset(VisualMesh);
    // Authored facing -Y Blender (+Y UE); -90 deg Yaw aligns embedded head & front legs 0.00 deg with Actor +X.
    GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
    const FBoxSphereBounds Bounds = VisualMesh->GetBounds();
    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() : 80.f;
    // Compensate CharacterMovementComponent MIN_FLOOR_DIST (~2 cm capsule floor hover) so boots/palms sit flush on ground!
    GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -HalfH - (Bounds.Origin.Z - Bounds.BoxExtent.Z) - 1.8f));
}

void ABlueCrystalOreSpider::AttachEquipment()
{
    // Do NOT call Super::AttachEquipment() — MinerHelmet & PrimaryWeaponMesh are disabled on this non-humanoid carapace.
    if (HeldCrystalMesh && GetMesh())
    {
        HeldCrystalMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("CrystalSocket_R"));
        HeldCrystalMesh->SetRelativeLocation(FVector::ZeroVector);
        HeldCrystalMesh->SetRelativeRotation(FRotator::ZeroRotator);
        HeldCrystalMesh->SetRelativeScale3D(FVector(1.f));
    }
}

void ABlueCrystalOreSpider::ConfigureEquipmentLights()
{
    if (HeadlampLight)
    {
        HeadlampLight->SetIntensity(0.f);
        HeadlampLight->SetVisibility(false);
        HeadlampLight->SetComponentTickEnabled(false);
    }
}

void ABlueCrystalOreSpider::UpdateEquipmentVisuals(float DeltaSeconds)
{
    // Intentionally empty: zero headlamp lights on BlueCrystalOreSpider.
}

void ABlueCrystalOreSpider::ReleaseEquipmentOnDeath()
{
    bPrimaryWeaponDropped = true;
    SetHeldCrystalVisible(false);
}

void ABlueCrystalOreSpider::BeginPlay()
{
    Super::BeginPlay();
    if (Knockdown) Knockdown->bEnabled = false;
    if (Combat)
    {
        if (HitReactionClip) Combat->HitClip = HitReactionClip;
        if (StaggerClip) Combat->DizzyClip = StaggerClip;
    }
    SetHeldCrystalVisible(false);
    HideSlamWarningRing();

    // Late-join client state sync if spawning into relevancy while dead / shattering
    if (State == ENurseState::Dead)
    {
        if (bDeathShattered)
        {
            PresentDeathShatter();
        }
        else if (bDeathSlamHitDone)
        {
            BeginDeathSlamVisuals();
            PresentDeathSlamImpact();
        }
        else if (DeathSlamStartServerTime > 0.0)
        {
            BeginDeathSlamVisuals();
        }
    }
}

void ABlueCrystalOreSpider::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(DeathSlamImpactTimer);
    GetWorldTimerManager().ClearTimer(DeathShatterTimer);
    HideSlamWarningRing();
    SetHeldCrystalVisible(false);
    Super::EndPlay(Reason);
}

void ABlueCrystalOreSpider::Tick(float DeltaSeconds)
{
    // CRITICAL: Bypass AMinerZombie::Tick's humanoid UpdatePreRagdollDeathGrounding when Dead!
    // (SK_BlueCrystalOreSpider has an embedded Head bone at Z=78cm and no humanoid feet/hips bones.)
    if (State == ENurseState::Dead)
    {
        ANurseZombie::Tick(DeltaSeconds);

        // Defensive authority guard if death entered without StartDeathPresentation
        if (HasAuthority() && DeathSlamStartServerTime < 0.0 && !bDeathShattered)
        {
            StartDeathPresentation();
        }

        // Update DeathSlam ground warning ring progress until impact frame
        if (GetNetMode() != NM_DedicatedServer && DeathSlamStartServerTime > 0.0 && !bDeathSlamHitDone && !bDeathShattered)
        {
            const float Elapsed = FMath::Max(0.f, float(CurrentSyncedServerTime() - DeathSlamStartServerTime));
            const float Progress = FMath::Clamp(Elapsed / FMath::Max(0.1f, DeathSlamImpactTime), 0.f, 1.f);
            ShowSlamWarningRing(SlamOuterRadius, Progress, 1.0f);
        }
        return;
    }

    Super::Tick(DeltaSeconds);

    // ANurseZombie::Tick transitions Attack -> Recovery directly without calling SetState(Recovery);
    // blend smoothly back to IdleClip instead of freezing on the final Throw/Slam frame!
    if (State == ENurseState::Recovery)
    {
        SetHeldCrystalVisible(false);
        HideSlamWarningRing();
        if (auto* Animation = GetBlendedAnimation(); Animation && IdleClip && (Animation->ActiveClip == SlamClip || Animation->ActiveClip == ThrowClip))
        {
            Animation->TransitionTo(IdleClip, true, false, AnimationBlendSeconds);
            Animation->SetLocomotionRate(1.f);
        }
        return;
    }

    // Remote client exact attack timeline sync using replicated server StartServerTime (guards packet reorder / clock drift)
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
        if (!bActiveAttackIsSlam && !bThrowShardReleased)
        {
            // Track predicted target position during crystal throw windup so the lob anticipates strafing players!
            if (APawn* AimTarget = LockedThrowTarget.IsValid() ? LockedThrowTarget.Get() : CombatTarget())
            {
                const float LeadSec = FMath::Max(0.18f, ThrowReleaseTime - ActiveAttackTime) + 0.48f;
                const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, AimTarget, LeadSec, 380.f, 0.84f);
                FaceAimPoint(LeadPt, DeltaSeconds, 360.f);
            }
        }
        else if (bActiveAttackIsSlam && !bSlamImpactDone)
        {
            APawn* AimTarget = CombatTarget();
            if (ActiveAttackTime < 0.42f && IsValid(AimTarget))
            {
                // Predict where the strafing target will be at slam impact during early leap crouch!
                const float Remain = FMath::Max(0.12f, SlamImpactTime - ActiveAttackTime);
                const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, AimTarget, Remain, 300.f, 0.85f);
                FaceAimPoint(LeadPt, DeltaSeconds, 300.f);
            }
            // Controlled airborne pursuit hop (0.38s..0.92s): locks predicted intercept at takeoff so Leap Slam
            // closes onto moving targets instead of slamming empty air behind them (wall-swept & capped <= 175 cm).
            if (ActiveAttackTime >= 0.38f && ActiveAttackTime <= 0.92f)
            {
                if (!bSlamLungeLocked)
                {
                    bSlamLungeLocked = true;
                    ActiveSlamLungeAppliedCM = 0.f;
                    ActiveSlamTargetLungeCM = 0.f;
                    LockedSlamDir = GetActorForwardVector().GetSafeNormal2D();
                    if (IsValid(AimTarget))
                    {
                        const float Remain = FMath::Max(0.12f, SlamImpactTime - ActiveAttackTime);
                        const FVector Intercept = MonsterSpellAim::InterceptPoint2D(
                            this, AimTarget, GetActorLocation(), 340.f, Remain * 0.45f, 260.f, 260.f, 0.85f);
                        const FVector ToPred = Intercept - GetActorLocation();
                        const float Dist2D = ToPred.Size2D();
                        if (Dist2D > 105.f)
                        {
                            LockedSlamDir = ToPred.GetSafeNormal2D();
                            ActiveSlamTargetLungeCM = FMath::Clamp(Dist2D - 95.f, 0.f, 175.f);
                        }
                    }
                }
                if (ActiveSlamTargetLungeCM > 1.f && !LockedSlamDir.IsNearlyZero())
                {
                    const float Alpha = FMath::Clamp((ActiveAttackTime - 0.38f) / 0.54f, 0.f, 1.f);
                    const float Smooth = Alpha * Alpha * (3.f - 2.f * Alpha);
                    const float Desired = ActiveSlamTargetLungeCM * Smooth;
                    float Step = Desired - ActiveSlamLungeAppliedCM;
                    if (const auto* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
                    {
                        Step = ContactSub->ClampMeleeLungeDelta(this, CombatTarget(), LockedSlamDir, Step, 8.f);
                    }
                    if (Step > 0.25f)
                    {
                        FHitResult SweepHit;
                        AddActorWorldOffset(LockedSlamDir * Step, true, &SweepHit);
                        ActiveSlamLungeAppliedCM = Desired;
                    }
                }
            }
        }
    }
}

void ABlueCrystalOreSpider::FaceAimPoint(const FVector& WorldPoint, float DeltaSeconds, float TurnRateDeg)
{
    if (!HasAuthority() || State == ENurseState::Dead || State == ENurseState::Stagger) return;
    const FVector ToTarget = WorldPoint - GetActorLocation();
    if (ToTarget.SizeSquared2D() < 16.f) return;
    const float DesiredYaw = ToTarget.Rotation().Yaw;
    const float CurrentYaw = GetActorRotation().Yaw;
    const float NextYaw = FMath::FixedTurn(CurrentYaw, DesiredYaw, FMath::Max(60.f, TurnRateDeg) * FMath::Max(0.f, DeltaSeconds));
    SetActorRotation(FRotator(0.f, NextYaw, 0.f));
}

void ABlueCrystalOreSpider::SetHeldCrystalVisible(bool bVisible)
{
    if (State == ENurseState::Dead) bVisible = false;
    if (HeldCrystalMesh) HeldCrystalMesh->SetVisibility(bVisible);
}

void ABlueCrystalOreSpider::ShowSlamWarningRing(float RadiusCM, float Progress, float UrgencyTier)
{
    if (GetNetMode() == NM_DedicatedServer || !SlamWarningRing || !SlamWarningRingMaterial) return;
    const FVector CurLoc = GetActorLocation();
    // Rebuild warning surface only on initial build or >= 65 cm displacement (avoids 14x 384-trace rebuild hitches during Slam hop!).
    if (!bSlamWarningBuilt || FVector::DistSquared2D(LastWarningRingLoc, CurLoc) > FMath::Square(65.f))
    {
        bSlamWarningBuilt = true;
        LastWarningRingLoc = CurLoc;
        ADemolisherBombProjectile::BuildGroundWarningSurface(
            GetWorld(), this, CurLoc, FVector::UpVector, false, RadiusCM, SlamWarningRing);
    }
    if (SlamWarningRing->IsVisible())
    {
        ADemolisherBombProjectile::UpdateGroundWarningMaterial(SlamWarningRing, Progress, UrgencyTier, RadiusCM);
    }
}

void ABlueCrystalOreSpider::HideSlamWarningRing()
{
    bSlamWarningBuilt = false;
    if (SlamWarningRing) SlamWarningRing->SetVisibility(false);
}

bool ABlueCrystalOreSpider::HasThrowSight(const APawn* Victim) const
{
    if (!IsValid(Victim) || !GetWorld()) return false;
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(OreSpiderThrowSight), false, this);
    Query.AddIgnoredActor(Victim);
    Query.AddIgnoredActor(MonsterTargeting::ContactBody(Victim));
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const bool bBlocked = RangedAttackQuery::LineTraceSingle(GetWorld(), this, Hit, GetActorLocation() + FVector(0.f, 0.f, 95.f), Aim, ECC_Visibility, Query);
    const auto* Wall = Cast<AFPSIceWall>(Hit.GetActor());
    return !bBlocked || (Wall && Wall->IsSolid());
}

bool ABlueCrystalOreSpider::CanSlamTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || !SlamClip || !AttackCooldownReady()) return false;
    if (!GetWorld() || GetWorld()->GetTimeSeconds() < NextSlamAt) return false;
    if (IceWallCombat::BlockingWall(this, Victim, SlamOuterRadius)) return true;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    return D <= SlamOuterRadius && FMath::Abs(Aim.Z - GetActorLocation().Z) < 180.f && HasThrowSight(Victim);
}

bool ABlueCrystalOreSpider::CanThrowAt(APawn* Victim) const
{
    if (!IsValid(Victim) || !ThrowClip || !AttackCooldownReady()) return false;
    if (!GetWorld() || GetWorld()->GetTimeSeconds() < NextThrowAt) return false;
    const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
    const float D = FVector::Dist2D(Aim, GetActorLocation());
    // Allow point-blank throw down to 0 cm whenever Slam is on cooldown so the spider NEVER stalls in melee!
    const float EffectiveMinRange = (GetWorld()->GetTimeSeconds() < NextSlamAt) ? 0.f : ThrowMinRange;
    if (D < EffectiveMinRange || D > ThrowMaxRange || FMath::Abs(Aim.Z - GetActorLocation().Z) > 460.f) return false;
    return HasThrowSight(Victim);
}

bool ABlueCrystalOreSpider::CanAttackTarget(APawn* Victim) const
{
    if (!IsValid(Victim) || IsEmerging() || State == ENurseState::Dead || State == ENurseState::Stagger || State == ENurseState::Attack) return false;
    return CanSlamTarget(Victim) || CanThrowAt(Victim);
}

float ABlueCrystalOreSpider::CombatStoppingRange() const
{
    APawn* TargetPawn = CombatTarget();
    if (VillageDefenseCombat::IsRaidTarget(this, TargetPawn))
        return FMath::Max(110.f, SlamInnerRadius - 35.f);
    if (IsValid(TargetPawn) && !HasThrowSight(TargetPawn))
        return 145.f; // Sight blocked by pillar/corner — keep advancing cleanly outside 3-bead body envelope
    if (GetWorld() && GetWorld()->GetTimeSeconds() >= NextThrowAt)
    {
        // Hold at comfortable throw band while throw is ready; if Slam is also ready and target closes inside 350 cm, Slam wins!
        if (IsValid(TargetPawn) && FVector::Dist2D(TargetPawn->GetActorLocation(), GetActorLocation()) <= SlamOuterRadius + 120.f
            && GetWorld()->GetTimeSeconds() >= NextSlamAt)
            return SlamInnerRadius * 0.85f;
        return FMath::Clamp(ThrowMaxRange * 0.65f, ThrowMinRange + 140.f, 980.f);
    }
    // While Throw cools down, close toward Slam range to threaten the heavy leap slam!
    return FMath::Max(120.f, SlamOuterRadius - 65.f);
}

bool ABlueCrystalOreSpider::PrepareAttack(APawn* Victim)
{
    if (!HasAuthority() || !IsValid(Victim) || !GetWorld()) return false;
    const bool bDoSlam = CanSlamTarget(Victim);
    const bool bDoThrow = !bDoSlam && CanThrowAt(Victim);
    if (!bDoSlam && !bDoThrow) return false;

    bActiveAttackIsSlam = bDoSlam;
    bSlamLungeLocked = false;
    ActiveSlamLungeAppliedCM = 0.f;
    ActiveSlamTargetLungeCM = 0.f;
    LockedSlamDir = FVector::ZeroVector;
    bCrystalRipPlayed = false;
    bThrowShardReleased = false;
    bSlamImpactDone = false;
    LockedThrowTarget = bDoThrow ? Victim : nullptr;
    LockedThrowAimLoc = bDoThrow ? VillageDefenseCombat::Aim(Victim, GetActorLocation()) : FVector::ZeroVector;

    AttackClip = bDoSlam ? SlamClip.Get() : ThrowClip.Get();
    SwingAttackSound = nullptr; // Audio triggered cleanly on exact rip / release / slam keyframes
    RecoveryTime = bDoSlam ? 0.85f : 0.65f;
    const double Now = GetWorld()->GetTimeSeconds();
    if (bDoSlam) NextSlamAt = Now + SlamCooldown;
    else NextThrowAt = Now + ThrowCooldown;

    AttackCue.Serial = static_cast<uint8>(AttackCue.Serial + 1);
    if (AttackCue.Serial == 0) AttackCue.Serial = 1;
    AttackCue.bIsSlam = bDoSlam;
    AttackCue.StartServerTime = CurrentSyncedServerTime();
    HandledCueSerial = AttackCue.Serial;
    ForceNetUpdate();
    return true;
}

void ABlueCrystalOreSpider::OnRep_AttackCue()
{
    if (HasAuthority() || AttackCue.Serial == 0 || AttackCue.Serial == HandledCueSerial) return;
    HandledCueSerial = AttackCue.Serial;
    bActiveAttackIsSlam = AttackCue.bIsSlam;
    bCrystalRipPlayed = false;
    bThrowShardReleased = false;
    bSlamImpactDone = false;
    AttackClip = bActiveAttackIsSlam ? SlamClip.Get() : ThrowClip.Get();
    if (State == ENurseState::Attack && AttackClip)
    {
        StartStateAnimation(AttackClip, false);
        if (AttackCue.StartServerTime > 0.0)
        {
            const float SyncedElapsed = FMath::Clamp(float(CurrentSyncedServerTime() - AttackCue.StartServerTime), 0.f, GetAttackDuration());
            SetAttackAnimationTime(SyncedElapsed);
        }
    }
}

float ABlueCrystalOreSpider::GetAttackDuration() const
{
    if (bActiveAttackIsSlam && SlamClip) return SlamClip->GetPlayLength();
    if (!bActiveAttackIsSlam && ThrowClip) return ThrowClip->GetPlayLength();
    return AttackClip ? AttackClip->GetPlayLength() : 1.50f;
}

void ABlueCrystalOreSpider::StartStateAnimation(UAnimSequence* Clip, bool bLoop)
{
    if (State == ENurseState::Attack)
    {
        bCrystalRipPlayed = false;
        bThrowShardReleased = false;
        bSlamImpactDone = false;
        SetHeldCrystalVisible(false);
        HideSlamWarningRing();
        Clip = bActiveAttackIsSlam ? SlamClip.Get() : ThrowClip.Get();
        if (bActiveAttackIsSlam)
        {
            ShowSlamWarningRing(SlamOuterRadius, 0.f, 0.72f);
        }
    }
    else
    {
        SetHeldCrystalVisible(false);
        if (State != ENurseState::Dead) HideSlamWarningRing();
    }
    Super::StartStateAnimation(Clip, bLoop);
    // Prevent AMinerZombie::Tick from double-calling FaceCombatTarget or spinning mid-leap during Slam!
    if (State == ENurseState::Attack)
    {
        bMinerMeleeConsumed = true;
    }
}

void ABlueCrystalOreSpider::SetAttackAnimationTime(float Seconds)
{
    Super::SetAttackAnimationTime(Seconds);
    if (State != ENurseState::Attack) return;

    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());

    if (bActiveAttackIsSlam)
    {
        if (!bSlamImpactDone)
        {
            if (!bIsDedicated)
            {
                const float Progress = FMath::Clamp(Seconds / FMath::Max(0.1f, SlamImpactTime), 0.f, 1.f);
                ShowSlamWarningRing(SlamOuterRadius, Progress, 0.78f);
            }
            if (Seconds >= SlamImpactTime)
            {
                bSlamImpactDone = true;
                HideSlamWarningRing();
                if (HasAuthority())
                {
                    const FVector FloorOrigin = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 80.f);
                    ExecuteTieredSlamDamage(FloorOrigin);
                    MulticastSlamImpactFX(FloorOrigin, FVector::UpVector, SlamOuterRadius);
                }
            }
        }
        return;
    }

    // Crystal Throw timeline: Rip @ 0.38s -> Release @ 1.12s (suppress stale past cues on late-join!)
    if (!bCrystalRipPlayed && Seconds >= ThrowRipTime)
    {
        bCrystalRipPlayed = true;
        const bool bFreshCue = HasAuthority() || ((Seconds - ThrowRipTime) < 0.25f);
        SetHeldCrystalVisible(Seconds < ThrowReleaseTime);
        if (!bIsDedicated && bFreshCue && CrystalRipSound)
        {
            const FVector SoundLoc = HeldCrystalMesh ? HeldCrystalMesh->GetComponentLocation() : (GetActorLocation() + FVector(0.f, 0.f, 95.f));
            UGameplayStatics::PlaySoundAtLocation(this, CrystalRipSound, SoundLoc, 0.95f, FMath::FRandRange(0.95f, 1.05f), 0.f, GetCachedSoundAttenuation(1600.f));
        }
    }
    if (!bThrowShardReleased && Seconds >= ThrowReleaseTime)
    {
        bThrowShardReleased = true;
        SetHeldCrystalVisible(false);
        const bool bFreshCue = HasAuthority() || ((Seconds - ThrowReleaseTime) < 0.25f);
        if (!bIsDedicated && bFreshCue && ThrowSound)
        {
            UGameplayStatics::PlaySoundAtLocation(this, ThrowSound, GetActorLocation() + FVector(0.f, 0.f, 100.f), 0.90f, FMath::FRandRange(0.86f, 0.96f), 0.f, GetCachedSoundAttenuation(1500.f));
        }
        if (HasAuthority())
        {
            ReleaseCrystalShardProjectile();
        }
    }
}

void ABlueCrystalOreSpider::ProcessAttackContact(float Previous, float Current)
{
    // All damage is authoritatively resolved inside SetAttackAnimationTime (Leap Slam AoE & Crystal Throw Projectile);
    // never fall through to AMinerZombie's bipedal pickaxe swing!
}

void ABlueCrystalOreSpider::StartHitPresentation(UAnimSequence* Clip, float Duration)
{
    // Stun / hit interrupts active windup cleanly; already-thrown shards survive independently!
    bThrowShardReleased = true;
    bSlamImpactDone = true;
    LockedThrowTarget.Reset();
    SetHeldCrystalVisible(false);
    HideSlamWarningRing();
    Super::StartHitPresentation(Clip ? Clip : HitReactionClip.Get(), Duration);
}

void ABlueCrystalOreSpider::ReleaseCrystalShardProjectile()
{
    if (!HasAuthority() || State != ENurseState::Attack || !GetWorld()) return;
    APawn* TargetPawn = LockedThrowTarget.IsValid() ? LockedThrowTarget.Get() : CombatTarget();
    const bool bLiveSight = IsValid(TargetPawn) && HasThrowSight(TargetPawn);
    if (!bLiveSight && LockedThrowAimLoc.IsNearlyZero()) return;

    GetMesh()->TickAnimation(0.f, false);
    GetMesh()->RefreshBoneTransforms();
    FVector StartLoc = GetActorLocation() + GetActorForwardVector() * 55.f + FVector(0.f, 0.f, 118.f);
    if (GetMesh()->DoesSocketExist(TEXT("CrystalSocket_R")))
    {
        StartLoc = GetMesh()->GetSocketLocation(TEXT("CrystalSocket_R"));
    }

    FVector BaseAimLoc = bLiveSight ? VillageDefenseCombat::Aim(TargetPawn, StartLoc) : LockedThrowAimLoc;
    FVector AimLoc = BaseAimLoc;
    float FlightSec = FMath::Clamp(0.56f + FVector::Dist2D(StartLoc, BaseAimLoc) / 2200.f, 0.62f, 1.15f);
    if (bLiveSight && IsValid(TargetPawn))
    {
        // Shared MonsterSpellAim lead prediction: 2-pass flight time refinement + capsule wall sweep + 1.0x/0.5x/0.0x cover fallback!
        const FVector PredPass1 = MonsterSpellAim::PredictTargetPosition(this, TargetPawn, FlightSec, 440.f, 0.88f);
        FlightSec = FMath::Clamp(0.56f + FVector::Dist2D(StartLoc, PredPass1) / 2200.f, 0.62f, 1.15f);
        const FVector FullPred = MonsterSpellAim::PredictTargetPosition(this, TargetPawn, FlightSec, 440.f, 0.88f);
        const FVector SafeLead(FullPred.X - BaseAimLoc.X, FullPred.Y - BaseAimLoc.Y, 0.f);
        if (!SafeLead.IsNearlyZero(1.f))
        {
            for (int32 C = 0; C < 3; ++C)
            {
                const float Scale = 1.f - 0.5f * float(C);
                const FVector Cand = BaseAimLoc + SafeLead * Scale;
                if (Scale <= 0.01f || MonsterSpellAim::ClearSegment(this, TargetPawn, StartLoc, Cand + FVector(0.f, 0.f, 36.f)))
                {
                    AimLoc = Cand;
                    FlightSec = FMath::Clamp(0.56f + FVector::Dist2D(StartLoc, AimLoc) / 2200.f, 0.62f, 1.15f);
                    break;
                }
            }
        }
    }

    const FVector Offset2D(AimLoc.X - StartLoc.X, AimLoc.Y - StartLoc.Y, 0.f);
    if (Offset2D.Size() > ThrowMaxRange)
    {
        const FVector Clamped = Offset2D.GetSafeNormal() * ThrowMaxRange;
        AimLoc.X = StartLoc.X + Clamped.X;
        AimLoc.Y = StartLoc.Y + Clamped.Y;
    }

    // Project predicted landing onto walkable floor for accurate ground warning ring placement
    FVector PredictedFloor = AimLoc;
    {
        FHitResult FloorHit;
        FCollisionQueryParams QParams(SCENE_QUERY_STAT(OreSpiderShardLandingProbe), false, this);
        if (IsValid(TargetPawn)) QParams.AddIgnoredActor(TargetPawn);
        FCollisionObjectQueryParams StaticObj(ECollisionChannel::ECC_WorldStatic);
        if (GetWorld()->LineTraceSingleByObjectType(FloorHit, AimLoc + FVector(0.f, 0.f, 120.f), AimLoc - FVector(0.f, 0.f, 320.f), StaticObj, QParams)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.55f)
        {
            PredictedFloor = FloorHit.ImpactPoint;
        }
    }

    const float GravZ = GetWorld()->GetGravityZ();
    const FVector Delta = PredictedFloor - StartLoc;
    const FVector LaunchVel(
        Delta.X / FlightSec,
        Delta.Y / FlightSec,
        (Delta.Z - 0.5f * GravZ * FlightSec * FlightSec) / FlightSec);

    FActorSpawnParameters Params;
    Params.Owner = this;
    Params.Instigator = this;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* Shard = GetWorld()->SpawnActor<ABlueCrystalShardProjectile>(StartLoc, GetActorRotation(), Params))
    {
        if (ActorHasTag(TEXT("DevelopmentSpawned"))) Shard->Tags.Add(TEXT("DevelopmentSpawned"));
        Shard->Launch(this, LaunchVel, PredictedFloor, FlightSec, AttackDamage * ThrowDamageMultiplier, ThrowImpactRadius);
    }
}

void ABlueCrystalOreSpider::ExecuteTieredSlamDamage(const FVector& SlamOrigin)
{
    if (!HasAuthority() || !GetWorld()) return;

    // Resolve true static floor beneath the spider for accurate AoE origin & cover line-of-sight
    FVector GroundOrigin = SlamOrigin;
    FVector GroundNormal = FVector::UpVector;
    {
        FHitResult FloorHit;
        FCollisionQueryParams FloorParams(SCENE_QUERY_STAT(OreSpiderSlamFloor), false, this);
        FCollisionObjectQueryParams StaticObj(ECollisionChannel::ECC_WorldStatic);
        if (GetWorld()->LineTraceSingleByObjectType(FloorHit, SlamOrigin + FVector(0.f, 0.f, 120.f), SlamOrigin - FVector(0.f, 0.f, 240.f), StaticObj, FloorParams)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.55f)
        {
            GroundOrigin = FloorHit.ImpactPoint;
            GroundNormal = FloorHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
        }
    }

    // 1) Shatter overlapping player IceWalls cleanly inside SlamOuterRadius
    {
        TArray<FOverlapResult> WallOverlaps;
        FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(OreSpiderSlamIceWalls), false, this);
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
        if (GetWorld()->OverlapMultiByObjectType(WallOverlaps, GroundOrigin + FVector(0.f, 0.f, 40.f), FQuat::Identity, WallObj, FCollisionShape::MakeSphere(SlamOuterRadius), WallQuery))
        {
            for (const FOverlapResult& Ov : WallOverlaps)
            {
                if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
                {
                    HitWalls.Add(Wall);
                    const FVector Push = (Wall->GetActorLocation() - GroundOrigin).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
                    FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Push);
                    UGameplayStatics::ApplyPointDamage(Wall, AttackDamage * SlamInnerDamageMultiplier, Push, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
                }
            }
        }
    }

    // 2) Hostile-only tiered AoE damage (ZERO friendly fire on other monsters; non-overlapping Inner vs Outer bands)
    TArray<APawn*> AreaOpponents;
    MonsterTargeting::GatherAreaOpponents(GetWorld(), GroundOrigin, SlamOuterRadius + 90.f, AreaOpponents);

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(OreSpiderSlamOcclusion), false, this);
    for (APawn* Opp : AreaOpponents)
        if (IsValid(Opp)) OcclusionQuery.AddIgnoredActor(Opp);

    for (APawn* Candidate : AreaOpponents)
    {
        if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
        if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

        const APawn* Body = MonsterTargeting::ContactBody(Candidate);
        float BodyRadius = 0.f, BodyHalfH = 0.f;
        if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
        const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
        const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
        if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 180.f) continue;

        const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, GroundOrigin) - BodyRadius);
        if (Dist2D > SlamOuterRadius) continue;

        const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 48.f);
        FHitResult BlockHit;
        if (MagicOcclusion::TraceBlocker(GetWorld(), GroundOrigin + GroundNormal * 24.f, ContactPt, OcclusionQuery, BlockHit, this))
            continue;

        const bool bInnerZone = (Dist2D <= SlamInnerRadius);
        const float SlamDmg = AttackDamage * (bInnerZone ? SlamInnerDamageMultiplier : SlamOuterDamageMultiplier);
        FVector PushDir = (BodyLoc - GroundOrigin).GetSafeNormal2D();
        if (PushDir.IsNearlyZero()) PushDir = GetActorForwardVector().GetSafeNormal2D();

        const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
        const float HealthBefore = Vitals ? Vitals->Health : 0.f;
        FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -PushDir);
        Hit.TraceStart = GroundOrigin + FVector(0.f, 0.f, 45.f);
        Hit.TraceEnd = ContactPt;

        const float Applied = UGameplayStatics::ApplyPointDamage(
            Candidate, SlamDmg, PushDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

        const bool bDamageLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
        if (IsValid(Candidate) && bDamageLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
        {
            ++SuccessfulHits;
            if (auto* VictimChar = Cast<ACharacter>(Candidate))
            {
                const float KbSpd = bInnerZone ? 480.f : 280.f;
                const float KbLift = bInnerZone ? 180.f : 100.f;
                VictimChar->LaunchCharacter(PushDir * KbSpd + FVector(0.f, 0.f, KbLift), false, false);
            }
            if (bInnerZone && SlamInnerStunSeconds > 0.f)
            {
                if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
                    Status->AddStun(SlamInnerStunSeconds);
            }
        }
    }
}

void ABlueCrystalOreSpider::MulticastSlamImpactFX_Implementation(FVector_NetQuantize SlamOrigin, FVector_NetQuantizeNormal SlamNormal, float RadiusCM)
{
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    const FVector Origin(SlamOrigin);
    const FVector Normal = FVector(SlamNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

    if (CrystalImpactSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, CrystalImpactSound, Origin, 1.18f, FMath::FRandRange(0.92f, 1.04f), 0.f, GetCachedSoundAttenuation(2400.f));
    }
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* VFX = GetWorld()->SpawnActor<ABlueCrystalImpactVFX>(Origin, FRotator::ZeroRotator, SP))
    {
        VFX->LaunchCrystalImpact(Origin, Normal, RadiusCM, 24, true, 1.05f);
    }
}

// ============================================================================
// Death Sequence: Final Leap Slam (1.55s, hit @ 1.10s) -> Crystal Rubble Shatter (1.25s)
// ============================================================================

void ABlueCrystalOreSpider::StartDeathPresentation()
{
    bEmerging = false;
    bSlamImpactDone = true;
    bThrowShardReleased = true;
    SetHeldCrystalVisible(false);
    HideSlamWarningRing();
    if (GetMesh())
    {
        GetMesh()->SetBoundsScale(1.25f);
        GetMesh()->SetSimulatePhysics(false);
        GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }

    if (HasAuthority())
    {
        DeathSlamStartServerTime = CurrentSyncedServerTime();
        DeathSlamHitServerTime = -1.0;
        DeathShatterServerTime = -1.0;
        bDeathSlamHitDone = false;
        bDeathShattered = false;
        ForceNetUpdate();

        GetWorldTimerManager().SetTimer(DeathSlamImpactTimer, this, &ABlueCrystalOreSpider::ExecuteDeathSlamImpact, FMath::Max(0.25f, DeathSlamImpactTime), false);
        GetWorldTimerManager().SetTimer(DeathShatterTimer, this, &ABlueCrystalOreSpider::ExecuteDeathShatter, FMath::Max(DeathSlamImpactTime + 0.15f, DeathShatterStartTime), false);
    }

    BeginDeathSlamVisuals();
}

void ABlueCrystalOreSpider::BeginDeathSlamVisuals()
{
    if (bDeathSlamPresented || bDeathShattered) return;
    bDeathSlamPresented = true;

    if (DeathSlamClip && GetMesh())
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            Animation->TransitionTo(DeathSlamClip, false, false, 0.08f);
            if (!HasAuthority() && DeathSlamStartServerTime > 0.0)
            {
                const float SeekSec = FMath::Clamp(float(CurrentSyncedServerTime() - DeathSlamStartServerTime), 0.f, DeathSlamClip->GetPlayLength());
                if (SeekSec > 0.05f) Animation->SetCombatTime(SeekSec);
            }
        }
    }
    if (GetNetMode() != NM_DedicatedServer && !bDeathSlamHitDone)
    {
        ShowSlamWarningRing(SlamOuterRadius, 0.f, 1.0f);
    }
}

void ABlueCrystalOreSpider::ExecuteDeathSlamImpact()
{
    if (!HasAuthority() || bDeathSlamHitDone) return;
    bDeathSlamHitDone = true;
    DeathSlamHitServerTime = CurrentSyncedServerTime();
    ForceNetUpdate();

    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 80.f;
    const FVector FloorOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
    ExecuteTieredSlamDamage(FloorOrigin);
    PresentDeathSlamImpact();
}

void ABlueCrystalOreSpider::PresentDeathSlamImpact()
{
    if (bDeathSlamHitPresented) return;
    bDeathSlamHitPresented = true;
    HideSlamWarningRing();

    if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    // Late-join client guard: never replay slam VFX/audio older than 0.45 s!
    const bool bFresh = (DeathSlamHitServerTime <= 0.0) || ((CurrentSyncedServerTime() - DeathSlamHitServerTime) < 0.45);
    if (!bFresh) return;

    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 80.f;
    const FVector FloorOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
    if (CrystalImpactSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, CrystalImpactSound, FloorOrigin, 1.24f, FMath::FRandRange(0.90f, 1.02f), 0.f, GetCachedSoundAttenuation(2600.f));
    }
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* VFX = GetWorld()->SpawnActor<ABlueCrystalImpactVFX>(FloorOrigin, FRotator::ZeroRotator, SP))
    {
        VFX->LaunchCrystalImpact(FloorOrigin, FVector::UpVector, SlamOuterRadius, 26, true, 1.15f);
    }
}

void ABlueCrystalOreSpider::ExecuteDeathShatter()
{
    if (!HasAuthority() || bDeathShattered) return;
    bDeathShattered = true;
    DeathShatterServerTime = CurrentSyncedServerTime();
    ForceNetUpdate();
    PresentDeathShatter();
}

void ABlueCrystalOreSpider::PresentDeathShatter()
{
    if (bDeathShatterPresented) return;
    bDeathShatterPresented = true;
    HideSlamWarningRing();
    SetHeldCrystalVisible(false);

    if (GetNetMode() == NM_DedicatedServer && GetMesh())
    {
        GetMesh()->SetComponentTickEnabled(false);
    }

    const double Now = CurrentSyncedServerTime();
    const bool bLateJoinStale = (DeathShatterServerTime > 0.0)
        ? ((Now - DeathShatterServerTime) > 0.45)
        : ((DeathSlamHitServerTime > 0.0) && ((Now - DeathSlamHitServerTime) > 1.25));

    if (DeathShatterClip && GetMesh())
    {
        if (auto* Animation = GetBlendedAnimation())
        {
            if (bLateJoinStale)
            {
                // Late-join client snaps straight to final grounded blue crystal rubble pile frame!
                Animation->TransitionTo(DeathShatterClip, false, true, 0.0f);
                Animation->SetCombatTime(DeathShatterClip->GetPlayLength());
            }
            else
            {
                Animation->TransitionTo(DeathShatterClip, false, false, 0.06f);
            }
        }
    }

    if (bLateJoinStale || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;

    const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 80.f;
    const FVector FloorOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
    if (DeathShatterSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, DeathShatterSound, FloorOrigin + FVector(0.f, 0.f, 45.f), 1.18f, FMath::FRandRange(0.94f, 1.04f), 0.f, GetCachedSoundAttenuation(2400.f));
    }
    FActorSpawnParameters SP;
    SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (auto* VFX = GetWorld()->SpawnActor<ABlueCrystalImpactVFX>(FloorOrigin + FVector(0.f, 0.f, 18.f), FRotator::ZeroRotator, SP))
    {
        VFX->LaunchCrystalImpact(FloorOrigin + FVector(0.f, 0.f, 18.f), FVector::UpVector, 260.f, 28, true, 0.60f);
    }
}

void ABlueCrystalOreSpider::OnRep_DeathSequenceState()
{
    if (HasAuthority()) return;
    if (bDeathShattered)
    {
        PresentDeathShatter();
    }
    else if (bDeathSlamHitDone)
    {
        PresentDeathSlamImpact();
    }
    else if (DeathSlamStartServerTime > 0.0 && State == ENurseState::Dead)
    {
        BeginDeathSlamVisuals();
    }
}

// ============================================================================
// Editor Authoring: Crisp Combat Hitbox PhysicsAsset (CTF_UseSimpleAsComplex)
// ============================================================================
bool ABlueCrystalOreSpider::PrepareOreSpiderPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
    if (!InMesh || !InMesh->GetPhysicsAsset()) return false;
    UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
    const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
    UE_LOG(LogTemp, Display, TEXT("ORESPIDER_PHYSICS_BEFORE asset=%s bodies=%d constraints=%d"),
        *Asset->GetPathName(), Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
    if (!bApply) return true;
    if (Ref.FindBoneIndex(TEXT("Body_Core")) == INDEX_NONE) return false;

    TArray<FTransform> Frames = Ref.GetRefBonePose();
    for (int32 I = 0; I < Frames.Num(); ++I)
        if (Ref.GetParentIndex(I) >= 0) Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];

    Asset->Modify();
    Asset->SkeletalBodySetups.Reset();
    Asset->ConstraintSetup.Reset();
    Asset->CollisionDisableTable.Reset();

    auto AddSphereBody = [&](const TCHAR* BoneName, float RadiusCm, const FVector& CompOffset, bool bNoCollision, bool bForBounds)
    {
        const int32 Idx = Ref.FindBoneIndex(BoneName);
        if (Idx == INDEX_NONE) return;
        const FTransform& BoneT = Frames[Idx];
        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = BoneName;
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->PhysicsType = PhysType_Default;
        Body->bConsiderForBounds = bForBounds;
        FKSphereElem Sph;
        Sph.Center = BoneT.InverseTransformPosition(BoneT.GetLocation() + CompOffset);
        Sph.Radius = RadiusCm / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
        Body->AggGeom.SphereElems.Add(Sph);
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Body->DefaultInstance.SetCollisionEnabled(bNoCollision ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
    };

    auto AddCapsuleBody = [&](const TCHAR* StartBone, const TCHAR* EndBone, float RadiusCm)
    {
        const int32 SIdx = Ref.FindBoneIndex(StartBone);
        const int32 EIdx = Ref.FindBoneIndex(EndBone);
        if (SIdx == INDEX_NONE || EIdx == INDEX_NONE) return;
        const FTransform& BoneT = Frames[SIdx];
        const FVector A = BoneT.GetLocation();
        const FVector B = Frames[EIdx].GetLocation();
        const FVector Delta = B - A;
        const float Len = Delta.Size();
        if (Len < 4.f) return;

        auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
        Body->BoneName = StartBone;
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->PhysicsType = PhysType_Default;
        Body->bConsiderForBounds = true;

        const FVector MidWorld = 0.5f * (A + B);
        const FQuat WorldRot = FRotationMatrix::MakeFromZ(Delta / Len).ToQuat();
        const FTransform LocalT = FTransform(WorldRot, MidWorld).GetRelativeTransform(BoneT);
        const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));

        FKSphylElem Cap;
        Cap.Center = LocalT.GetLocation();
        Cap.Rotation = LocalT.GetRotation().Rotator();
        Cap.Radius = RadiusCm * ScaleInv;
        Cap.Length = FMath::Max(4.f, Len - RadiusCm * 0.6f) * ScaleInv;
        Body->AggGeom.SphylElems.Add(Cap);
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
    };

    // 1) Root container (NoCollision)
    AddSphereBody(TEXT("Root"), 2.f, FVector::ZeroVector, true, false);
    // 2) Massive host-rock & crystal core body
    AddSphereBody(TEXT("Body_Core"), 48.f, FVector(0.f, 0.f, 8.f), false, true);
    // 3) 6 surrounding crystal cluster chunks
    AddSphereBody(TEXT("ClusterChunk_01"), 27.f, FVector(0.f, 0.f, 12.f), false, true);
    AddSphereBody(TEXT("ClusterChunk_02"), 25.f, FVector(0.f, 0.f, 10.f), false, true);
    AddSphereBody(TEXT("ClusterChunk_03"), 25.f, FVector(0.f, 0.f, 10.f), false, true);
    AddSphereBody(TEXT("ClusterChunk_04"), 24.f, FVector(0.f, 0.f, 10.f), false, true);
    AddSphereBody(TEXT("ClusterChunk_05"), 24.f, FVector(0.f, 0.f, 10.f), false, true);
    AddSphereBody(TEXT("ClusterChunk_06"), 26.f, FVector(0.f, 0.f, 12.f), false, true);
    // 4) Embedded miner head weakspot (accurate headshot hit registration!)
    AddSphereBody(TEXT("Head"), 14.5f, FVector(0.f, 0.f, 3.f), false, true);
    // 5) 8 articulated spider limbs (thigh + shin capsules)
    const TCHAR* Legs[8][3] = {
        {TEXT("Leg_L1_Hip"), TEXT("Leg_L1_Knee"), TEXT("Leg_L1_Foot")},
        {TEXT("Leg_L2_Hip"), TEXT("Leg_L2_Knee"), TEXT("Leg_L2_Foot")},
        {TEXT("Leg_L3_Hip"), TEXT("Leg_L3_Knee"), TEXT("Leg_L3_Foot")},
        {TEXT("Leg_L4_Hip"), TEXT("Leg_L4_Knee"), TEXT("Leg_L4_Foot")},
        {TEXT("Leg_R1_Hip"), TEXT("Leg_R1_Knee"), TEXT("Leg_R1_Foot")},
        {TEXT("Leg_R2_Hip"), TEXT("Leg_R2_Knee"), TEXT("Leg_R2_Foot")},
        {TEXT("Leg_R3_Hip"), TEXT("Leg_R3_Knee"), TEXT("Leg_R3_Foot")},
        {TEXT("Leg_R4_Hip"), TEXT("Leg_R4_Knee"), TEXT("Leg_R4_Foot")},
    };
    for (int32 L = 0; L < 8; ++L)
    {
        AddCapsuleBody(Legs[L][0], Legs[L][1], 9.0f);
        AddCapsuleBody(Legs[L][1], Legs[L][2], 8.0f);
    }
    // 6) 2 throwing arms
    AddCapsuleBody(TEXT("ThrowArm_L_Shoulder"), TEXT("ThrowArm_L_Elbow"), 7.5f);
    AddCapsuleBody(TEXT("ThrowArm_L_Elbow"),    TEXT("ThrowArm_L_Hand"),  6.5f);
    AddCapsuleBody(TEXT("ThrowArm_R_Shoulder"), TEXT("ThrowArm_R_Elbow"), 7.5f);
    AddCapsuleBody(TEXT("ThrowArm_R_Elbow"),    TEXT("ThrowArm_R_Hand"),  6.5f);

    Asset->UpdateBodySetupIndexMap();
    Asset->UpdateBoundsBodiesArray();
    Asset->MarkPackageDirty();
    InMesh->SetEnablePerPolyCollision(false);
    InMesh->MarkPackageDirty();

    UE_LOG(LogTemp, Display, TEXT("ORESPIDER_PHYSICS_AFTER asset=%s bodies=%d"), *Asset->GetPathName(), Asset->SkeletalBodySetups.Num());
    return true;
#else
    return false;
#endif
}
