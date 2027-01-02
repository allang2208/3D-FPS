#include "BlueCrystalKnight.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "MonsterMeleeFootwork.h"
#include "BlueCrystalKnightAnimInstance.h"
#include "BlueCrystalKnightAttacks.h"
#include "BlueCrystalResearcherAttacks.h"
#include "BlueCrystalSeveredHand.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterSpellAim.h"
#include "MagicCrystalConstructBoss.h"
#include "MonsterTargeting.h"
#include "../Combat/ArcaneGlassShieldComponent.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Movement/EntityBodyContact.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../FPSGAMECharacter.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Dungeons/DungeonRandomEventNode.h"
#include "../NPC/ElfRescueFade.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceSpikeVolley.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/MagicOcclusion.h"
#include "Engine/DamageEvents.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../Weapons/BeiweiSwordTrailComponent.h"
#include "../Weapons/HighlandOathRune.h"
#include "../Weapons/MeleeRuneVisual.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/OathJudgmentVisualComponent.h"
#include "Animation/AnimSequence.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "HAL/IConsoleManager.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace BlueCrystalKnightAssets
{
    const TCHAR* MeshPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Meshes/SK_BlueCrystalKnight.SK_BlueCrystalKnight");
    const TCHAR* SeveredHandMeshPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Meshes/SK_BlueCrystalSeveredHand.SK_BlueCrystalSeveredHand");
    const TCHAR* LeftArmStumpPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Props/SM_Anna_LeftArmStump.SM_Anna_LeftArmStump");
    const TCHAR* SwordCorruptionPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Props/SM_Anna_SwordCrystalCorruption.SM_Anna_SwordCrystalCorruption");
    const TCHAR* DeathChunkPaths[3] = {
        TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Props/SM_Anna_CrystalChunk_01.SM_Anna_CrystalChunk_01"),
        TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Props/SM_Anna_CrystalChunk_02.SM_Anna_CrystalChunk_02"),
        TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Props/SM_Anna_CrystalChunk_03.SM_Anna_CrystalChunk_03"),
    };
    const TCHAR* CrystalMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal.M_BlueCrystalKnight_Crystal");
    const TCHAR* PassiveShieldMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/MI_BlueCrystalKnight_PassiveShield.MI_BlueCrystalKnight_PassiveShield");
    const TCHAR* AuraMoteMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_AuraMote.M_BlueCrystalKnight_AuraMote");
    const TCHAR* HiddenMaskMatPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_HiddenMask.M_BlueCrystalKnight_HiddenMask");
    const TCHAR* BeiweiGoldTrailMatPath = TEXT("/Game/Weapons/Zhanmadao20261018/BeiweiRuneV1/Materials/M_BeiweiSwordTrail.M_BeiweiSwordTrail");
    const TCHAR* OathLightMatPath = TEXT("/Game/Weapons/HighlandClaymore20260922/OathRune20261106/M_OathLight.M_OathLight");
    const TCHAR* OathWakeMatPath = TEXT("/Game/Weapons/HighlandClaymore20260922/OathRune20261106/M_OathJudgmentWake.M_OathJudgmentWake");

    // Exact 6-Mod Highland Greatsword Parts
    const TCHAR* HighlandBladePath = TEXT("/Game/Weapons/HighlandClaymore20260922/RidgePiercer20260927/SM_Highland_Blade_RidgePiercer_V1.SM_Highland_Blade_RidgePiercer_V1");
    const TCHAR* HighlandGuardPath = TEXT("/Game/Weapons/HighlandClaymore20260922/GaleFeather20261107/Meshes/SM_GaleFeather_Ridge.SM_GaleFeather_Ridge");
    const TCHAR* HighlandGripPath = TEXT("/Game/Weapons/HighlandClaymore20260922/Meshes/SM_Highland_Grip_long_twohand.SM_Highland_Grip_long_twohand");
    const TCHAR* HighlandPommelPath = TEXT("/Game/Weapons/HighlandClaymore20260922/GaleOath20261106/SurfaceR2/Meshes/SM_Highland_Pommel_GaleOath_R2.SM_Highland_Pommel_GaleOath_R2");

    // Reused Player Kaitlin Native Animations (SK_Kaitlin_Base_Skeleton!)
    const TCHAR* IdleAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_4c666df5bb_J_A_Kevin_CombatIdle2H01.K_4c666df5bb_J_A_Kevin_CombatIdle2H01");
    const TCHAR* WalkAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_9ba69c6234_J_MF_Unarmed_Walk_Fwd.K_9ba69c6234_J_MF_Unarmed_Walk_Fwd");
    const TCHAR* SprintAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_56354b1277_J_MF_Unarmed_Jog_Fwd.K_56354b1277_J_MF_Unarmed_Jog_Fwd");
    const TCHAR* BasicSlashAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_6b923a7754_J_A_Kevin_Attack2H01.K_6b923a7754_J_A_Kevin_Attack2H01");
    // Colab HY-Motion primary slot + native Highland Ridge Thrust fallback until Colab selection is baked
    const TCHAR* JudgmentColabAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Animations/A_Anna_JudgmentThrust.A_Anna_JudgmentThrust");
    const TCHAR* JudgmentFallbackAnimPath = TEXT("/Game/Weapons/HighlandClaymore20260922/ThirdPerson20261106/A_Highland3P_Kaitlin_LongGrip_RidgeThrust.A_Highland3P_Kaitlin_LongGrip_RidgeThrust");
    const TCHAR* SpellGatherAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_a7b9ba55a7_J_KayKit_Staff_FullBody_CastGather.K_a7b9ba55a7_J_KayKit_Staff_FullBody_CastGather");
    const TCHAR* SpellReleaseAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_f22eba91f8_J_KayKit_Staff_FullBody_CastRelease.K_f22eba91f8_J_KayKit_Staff_FullBody_CastRelease");
    const TCHAR* WhirlwindStartAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/WeaponContacts20261024/Animations/KGrip_2fd227f690f9db9a_Melee_FullBody_Whirlwind_Start.KGrip_2fd227f690f9db9a_Melee_FullBody_Whirlwind_Start");
    const TCHAR* WhirlwindLoopAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/WeaponContacts20261024/Animations/KGrip_1f30fab7f4612ac7_Melee_FullBody_Whirlwind_Loop.KGrip_1f30fab7f4612ac7_Melee_FullBody_Whirlwind_Loop");
    const TCHAR* WhirlwindEndAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/WeaponContacts20261024/Animations/KGrip_dfaef8521a4ab366_Melee_FullBody_Whirlwind_End.KGrip_dfaef8521a4ab366_Melee_FullBody_Whirlwind_End");
    const TCHAR* Phase2ArmRipAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Animations/A_Anna_P2_RipLeftArm.A_Anna_P2_RipLeftArm");
    const TCHAR* HitAnimPath = TEXT("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_61e54e4729_J_SK_KayKit_Medium_Anim_Melee_Block_Hit.K_61e54e4729_J_SK_KayKit_Medium_Anim_Melee_Block_Hit");
    const TCHAR* DeathAnimPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Animations/A_Anna_Death.A_Anna_Death");

    // Audio (Exact Player Two-Handed Greatsword audio + User's CrystalVolley cast audio + Oath/Shield/Death)
    const TCHAR* SwordSwingSoundPath = TEXT("/Game/Weapons/AzureRunesword20260913/Sword_Swing.Sword_Swing");
    const TCHAR* SwordAttackLayerSoundPath = TEXT("/Game/Audio/SwordAttack20260914/S_Sword_Attack.S_Sword_Attack");
    const TCHAR* SwordHitSoundPath = TEXT("/Game/Weapons/AzureRunesword20260913/Sword_Hit.Sword_Hit");
    const TCHAR* CrystalVolleyCastSoundPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/S_Anna_CrystalVolleyCast.S_Anna_CrystalVolleyCast");
    const TCHAR* CrystalVolleyLaunchSoundPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_NeedleFire.S_CrystalResearcher_NeedleFire");
    const TCHAR* CrystalVolleyAttenPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_CrystalSpell_3D.ATT_Anna_CrystalSpell_3D");
    const TCHAR* OathReadySoundPath = TEXT("/Game/Weapons/HighlandClaymore20260922/OathRune20261106/S_OathReady.S_OathReady");
    const TCHAR* OathImpactSoundPath = TEXT("/Game/Weapons/HighlandClaymore20260922/OathRune20261106/S_OathImpact.S_OathImpact");
    const TCHAR* ShieldBreakSoundPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
    const TCHAR* IceImpactSoundPath = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
    const TCHAR* DeathShatterSoundPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_DeathShatter.S_CrystalResearcher_DeathShatter");
    const TCHAR* ShardMeshPath = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
}

static TAutoConsoleVariable<int32> CVarKnightCrystalAuraVFX(
    TEXT("fps.BlueCrystalKnight.CrystalAuraVFX"),
    1,
    TEXT("Enable ethereal blue crystal glow PointLight + rising arcane crystal motes on Boss Anna & Severed Hand (1=On, 0=Off)."),
    ECVF_Default);

static FArcaneGlassShieldConfig MakeKnightPassiveShieldConfig()
{
    FArcaneGlassShieldConfig Cfg;
    // Sized for Anna's 1.40x towering armored silhouette (~235 cm tall, capsule R=55 / HH=102 cm).
    Cfg.EllipsoidAxesCM = FVector(108.f, 108.f, 134.f);
    Cfg.RelativeOffsetCM = FVector(0.f, 0.f, 14.f);
    Cfg.ShieldMaterialPath = FSoftObjectPath(BlueCrystalKnightAssets::PassiveShieldMatPath);
    Cfg.ShardMeshPath = FSoftObjectPath(BlueCrystalKnightAssets::ShardMeshPath);
    Cfg.ShardMaterialPath = FSoftObjectPath(BlueCrystalKnightAssets::CrystalMatPath);
    Cfg.ImpactSoundPath = FSoftObjectPath(BlueCrystalKnightAssets::IceImpactSoundPath);
    Cfg.CullDistanceCM = 4800.f;
    Cfg.TranslucentSortPriority = 2;
    return Cfg;
}

ABlueCrystalKnight::ABlueCrystalKnight(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    SetNetUpdateFrequency(40.f);
    SetMinNetUpdateFrequency(4.f);
    SetNetCullDistanceSquared(FMath::Square(8000.f));
    AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    static ConstructorHelpers::FClassFinder<AAIController> AI(TEXT("/Game/Monsters/AI/BP_MonsterAIController"));
    AIControllerClass = AI.Succeeded() ? AI.Class.Get() : AMonsterAIController::StaticClass();
    bUseControllerRotationYaw = false;
    Tags.AddUnique(TEXT("BlueCrystalKnight"));

    // Towering Boss silhouette (+25% scale: 1.40x Kaitlin height = ~235 cm armored knight; capsule H=204cm matches HandBrain NavMesh!)
    GetCapsuleComponent()->InitCapsuleSize(55.f, 102.f);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);

    if (auto* Move = Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement()))
    {
        // Lock onto HandBrain (R=62, H=204) NavMesh profile (+7 cm corner margin for R=55 capsule) with smooth stair checks!
        Move->ConfigureWideBodyStairs(62.f, 204.f);
        Move->bOrientRotationToMovement = true;
        Move->GetNavMovementProperties()->bUseAccelerationForPaths = true;
        Move->RotationRate = FRotator(0.f, 440.f, 0.f);
        Move->MaxWalkSpeed = WalkSpeed;
        Move->MaxAcceleration = 1350.f;
        Move->BrakingDecelerationWalking = 1350.f;
    }

    if (auto* M = GetMesh())
    {
        M->SetRelativeLocation(FVector(0.f, 0.f, -102.f));
        M->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
        M->SetRelativeScale3D(FVector(1.40f));
        M->SetCollisionProfileName(TEXT("CharacterMesh"));
        M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
        M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        M->SetDisablePostProcessBlueprint(true);
        M->SetBoundsScale(1.8f);
        M->bEnableUpdateRateOptimizations = true;
        M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
        M->SetAnimInstanceClass(UBlueCrystalKnightAnimInstance::StaticClass());
    }

    Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("Combat"));
    CreateDefaultSubobject<UCombatStatusFormula>(TEXT("CombatStatus"));
    CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

    // 6-Mod Corrupted Highland Greatsword modular assembly (attached to hand_r in BeginPlay)
    auto MakePart = [this](const TCHAR* Name, USceneComponent* Parent) -> UStaticMeshComponent*
    {
        auto* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
        C->SetupAttachment(Parent);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCanEverAffectNavigation(false);
        C->SetCastShadow(true);
        C->SetVisibleInRayTracing(false);
        C->bAffectDistanceFieldLighting = false;
        C->bReceivesDecals = false;
        C->SetCullDistance(5200.f);
        return C;
    };
    SwordBladeMesh = MakePart(TEXT("SwordBlade"), GetMesh());
    SwordGuardMesh = MakePart(TEXT("SwordGuard"), SwordBladeMesh);
    SwordGripMesh = MakePart(TEXT("SwordGrip"), SwordBladeMesh);
    SwordPommelMesh = MakePart(TEXT("SwordPommel"), SwordBladeMesh);
    SwordCorruptionMesh = MakePart(TEXT("SwordCorruption"), SwordBladeMesh);
    SwordCorruptionMesh->SetCastShadow(false);

    LeftArmStumpMesh = MakePart(TEXT("LeftArmStump"), GetMesh());
    LeftArmStumpMesh->SetCastShadow(false);
    LeftArmStumpMesh->SetVisibility(false, true);

    // Visual-only severed left arm clutched in Anna's right hand between ArmSever (2.15s) and Sky-Throw Release (2.95s)!
    CarriedSeveredArmMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("CarriedSeveredArm"));
    CarriedSeveredArmMesh->SetupAttachment(GetMesh());
    CarriedSeveredArmMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CarriedSeveredArmMesh->SetCanEverAffectNavigation(false);
    CarriedSeveredArmMesh->SetCastShadow(false);
    CarriedSeveredArmMesh->SetVisibleInRayTracing(false);
    CarriedSeveredArmMesh->bAffectDistanceFieldLighting = false;
    CarriedSeveredArmMesh->bReceivesDecals = false;
    CarriedSeveredArmMesh->bEnableUpdateRateOptimizations = true;
    CarriedSeveredArmMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    CarriedSeveredArmMesh->SetCullDistance(5200.f);
    CarriedSeveredArmMesh->SetVisibility(false, true);

    SwordTrail = CreateDefaultSubobject<UBeiweiSwordTrailComponent>(TEXT("SwordTrail"));
    // Restored iconic golden Beiwei sword trail spanning Anna's full 455 cm Great Whirlwind reach (~285 deg crescent, zero seam overlap!)
    SwordTrail->ConfigureSingleMaterial(FSoftObjectPath(BlueCrystalKnightAssets::BeiweiGoldTrailMatPath), 0.28f);

    WhirlwindOuterTrail = CreateDefaultSubobject<UBeiweiSwordTrailComponent>(TEXT("WhirlwindOuterTrail"));
    // Elevated outer golden Oath-Wake crest rim fused seamlessly with SwordTrail right along WhirlwindRadius (455 cm)!
    WhirlwindOuterTrail->ConfigureSingleMaterial(FSoftObjectPath(BlueCrystalKnightAssets::OathWakeMatPath), 0.30f);

    // FPSGAME Lighting-Workflow Compliant Ethereal Blue Crystal Aura Light (k=7.0, NoShadow, InvExp=0.76, tight R=420cm!)
    CrystalAuraLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("CrystalAuraLight"));
    CrystalAuraLight->SetupAttachment(GetMesh());
    CrystalAuraLight->SetRelativeLocation(FVector(14.f, 8.f, 128.f));
    CrystalAuraLight->SetUseInverseSquaredFalloff(false);
    CrystalAuraLight->SetIntensityUnits(ELightUnits::Unitless);
    CrystalAuraLight->SetLightFalloffExponent(7.0f);
    CrystalAuraLight->SetAttenuationRadius(500.f);
    CrystalAuraLight->SetIntensity(1.75f);
    CrystalAuraLight->SetLightColor(FLinearColor(0.14f, 0.56f, 1.0f));
    CrystalAuraLight->SetSourceRadius(32.f);
    CrystalAuraLight->SetSoftSourceRadius(60.f);
    CrystalAuraLight->SetSpecularScale(0.22f);
    CrystalAuraLight->SetInverseExposureBlend(0.76f);
    CrystalAuraLight->SetCastShadows(false);
    CrystalAuraLight->SetCastVolumetricShadow(false);
    CrystalAuraLight->SetVolumetricScatteringIntensity(0.f);
    CrystalAuraLight->MaxDrawDistance = 3600.f;
    CrystalAuraLight->MaxDistanceFadeRange = 700.f;

    // 1-Draw-Call Ethereal Rising Sapphire Crystal Motes ISM (skipped completely on DedicatedServer!)
    CrystalMotesISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("CrystalMotesISM"));
    CrystalMotesISM->SetupAttachment(RootComponent);
    CrystalMotesISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    CrystalMotesISM->SetCanEverAffectNavigation(false);
    CrystalMotesISM->SetCastShadow(false);
    CrystalMotesISM->SetVisibleInRayTracing(false);
    CrystalMotesISM->bAffectDynamicIndirectLighting = false;
    CrystalMotesISM->bAffectDistanceFieldLighting = false;
    CrystalMotesISM->bReceivesDecals = false;
    CrystalMotesISM->SetCullDistances(2400, 3400);

    // Reusable Arcane Glass Shield pilot VFX (zero Dedicated Server cost)
    PassiveShieldFX = CreateDefaultSubobject<UArcaneGlassShieldComponent>(TEXT("PassiveShieldFX"));
    PassiveShieldFX->Configure(MakeKnightPassiveShieldConfig());
}

void ABlueCrystalKnight::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::MeshPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::IdleAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::WalkAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::SprintAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::BasicSlashAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::JudgmentColabAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::JudgmentFallbackAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::SpellGatherAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::SpellReleaseAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::WhirlwindStartAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::WhirlwindLoopAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::WhirlwindEndAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::Phase2ArmRipAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::HitAnimPath));
    Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::DeathAnimPath));
    ABlueCrystalSeveredHand::GatherAssetPaths(Out, bIncludeVisuals);
    if (bIncludeVisuals)
    {
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::HighlandBladePath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::HighlandGuardPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::HighlandGripPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::HighlandPommelPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::SwordCorruptionPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::LeftArmStumpPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::CrystalMatPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::AuraMoteMatPath));
        UArcaneGlassShieldComponent::GatherAssetPaths(Out, MakeKnightPassiveShieldConfig());
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::BeiweiGoldTrailMatPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::HiddenMaskMatPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::OathLightMatPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::OathWakeMatPath));
        for (const TCHAR* P : BlueCrystalKnightAssets::DeathChunkPaths) Out.AddUnique(FSoftObjectPath(P));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::SwordSwingSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::SwordAttackLayerSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::SwordHitSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::CrystalVolleyCastSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::CrystalVolleyLaunchSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::CrystalVolleyAttenPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::OathReadySoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::OathImpactSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::ShieldBreakSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::IceImpactSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::DeathShatterSoundPath));
        Out.AddUnique(FSoftObjectPath(BlueCrystalKnightAssets::ShardMeshPath));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_01.SM_IceSpike_01")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_02.SM_IceSpike_02")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_03.SM_IceSpike_03")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_RigidCrystal.PM_CrystalResearcher_RigidCrystal")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_Needle.SM_CrystalResearcher_Needle")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave.M_BlueCrystalSpider_Shockwave")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact")));
        Out.AddUnique(FSoftObjectPath(TEXT("/Game/Skills/IceWall/SlamV3/NS_IceWallLanding.NS_IceWallLanding")));
    }
}

void ABlueCrystalKnight::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ABlueCrystalKnight, Health);
    DOREPLIFETIME(ABlueCrystalKnight, CurrentShield);
    DOREPLIFETIME(ABlueCrystalKnight, bPhase2);
    DOREPLIFETIME(ABlueCrystalKnight, State);
    DOREPLIFETIME(ABlueCrystalKnight, NetActionCue);
    DOREPLIFETIME(ABlueCrystalKnight, bPlayerAlly);
    DOREPLIFETIME(ABlueCrystalKnight, bArcaneFadingOut);
    DOREPLIFETIME(ABlueCrystalKnight, ArcaneFadeStartedAt);
    DOREPLIFETIME(ABlueCrystalKnight, ArcaneFadeDuration);
}

void ABlueCrystalKnight::EnsureAssetsLoaded()
{
    if (!KnightMeshAsset) KnightMeshAsset = LoadObject<USkeletalMesh>(nullptr, BlueCrystalKnightAssets::MeshPath);
    if (!IdleClip) IdleClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::IdleAnimPath);
    if (!WalkClip) WalkClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::WalkAnimPath);
    if (!SprintClip) SprintClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::SprintAnimPath);
    if (!BasicSlashClip) BasicSlashClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::BasicSlashAnimPath);
    if (!JudgmentThrustClip)
    {
        JudgmentThrustClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::JudgmentColabAnimPath);
        if (!JudgmentThrustClip)
            JudgmentThrustClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::JudgmentFallbackAnimPath);
    }
    if (!SpellGatherClip) SpellGatherClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::SpellGatherAnimPath);
    if (!SpellReleaseClip) SpellReleaseClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::SpellReleaseAnimPath);
    if (!WhirlwindStartClip) WhirlwindStartClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::WhirlwindStartAnimPath);
    if (!WhirlwindLoopClip) WhirlwindLoopClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::WhirlwindLoopAnimPath);
    if (!WhirlwindEndClip) WhirlwindEndClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::WhirlwindEndAnimPath);
    if (!Phase2ArmRipClip) Phase2ArmRipClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::Phase2ArmRipAnimPath);
    if (!HitClip) HitClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::HitAnimPath);
    if (!DeathClip) DeathClip = LoadObject<UAnimSequence>(nullptr, BlueCrystalKnightAssets::DeathAnimPath);

    if (auto* M = GetMesh(); M && KnightMeshAsset && M->GetSkeletalMeshAsset() != KnightMeshAsset)
    {
        M->SetSkeletalMeshAsset(KnightMeshAsset);
        M->SetDisablePostProcessBlueprint(true);
        M->SetAnimInstanceClass(UBlueCrystalKnightAnimInstance::StaticClass());
        M->ClothBlendWeight = 0.f;
        M->SuspendClothingSimulation();
        if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        {
            M->bDisableClothSimulation = true;
        }
    }
    if (GetNetMode() != NM_DedicatedServer)
    {
        // Preload death shatter chunks & HiddenMask at spawn so death triggers with ZERO frame-0 async-compile stall!
        if (!HiddenMaskMaterial)
        {
            HiddenMaskMaterial = LoadObject<UMaterialInterface>(nullptr, BlueCrystalKnightAssets::HiddenMaskMatPath);
        }
        for (const TCHAR* P : BlueCrystalKnightAssets::DeathChunkPaths)
        {
            LoadObject<UStaticMesh>(nullptr, P);
        }
        if (!SwordSwingSound) SwordSwingSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::SwordSwingSoundPath);
        if (!SwordAttackLayerSound) SwordAttackLayerSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::SwordAttackLayerSoundPath);
        if (!SwordHitSound) SwordHitSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::SwordHitSoundPath);
        if (!CrystalVolleyCastSound) CrystalVolleyCastSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::CrystalVolleyCastSoundPath);
        if (!OathReadySound) OathReadySound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::OathReadySoundPath);
        if (!OathImpactSound) OathImpactSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::OathImpactSoundPath);
        if (!ShieldBreakSound) ShieldBreakSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::ShieldBreakSoundPath);
        if (!IceImpactSound) IceImpactSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::IceImpactSoundPath);
        if (!DeathShatterSound) DeathShatterSound = LoadObject<USoundBase>(nullptr, BlueCrystalKnightAssets::DeathShatterSoundPath);
    }
    bAssetsLoaded = true;
}

void ABlueCrystalKnight::AttachCorruptedHighlandSword()
{
    if (GetNetMode() == NM_DedicatedServer || !GetMesh() || !SwordBladeMesh) return;

    auto* BladeSM = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::HighlandBladePath);
    auto* GuardSM = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::HighlandGuardPath);
    auto* GripSM = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::HighlandGripPath);
    auto* PommelSM = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::HighlandPommelPath);
    auto* CorruptSM = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::SwordCorruptionPath);
    auto* StumpSM = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::LeftArmStumpPath);

    if (BladeSM) SwordBladeMesh->SetStaticMesh(BladeSM);
    if (GuardSM && SwordGuardMesh) SwordGuardMesh->SetStaticMesh(GuardSM);
    if (GripSM && SwordGripMesh) SwordGripMesh->SetStaticMesh(GripSM);
    if (PommelSM && SwordPommelMesh) SwordPommelMesh->SetStaticMesh(PommelSM);
    if (CorruptSM && SwordCorruptionMesh) SwordCorruptionMesh->SetStaticMesh(CorruptSM);
    if (StumpSM && LeftArmStumpMesh) LeftArmStumpMesh->SetStaticMesh(StumpSM);

    // Exact 6-Mod Highland Greatsword relative offsets (from highland-claymore-modules.json!)
    if (SwordGuardMesh) SwordGuardMesh->SetRelativeLocation(FVector::ZeroVector);
    if (SwordGripMesh) SwordGripMesh->SetRelativeLocation(FVector(0.f, 0.f, -5.0f));
    if (SwordPommelMesh) SwordPommelMesh->SetRelativeLocation(FVector(0.f, 0.f, -25.5f));
    if (SwordCorruptionMesh) SwordCorruptionMesh->SetRelativeLocation(FVector::ZeroVector);

    // Apply exact Damascus Steel (BladeFinishMode=4) + Oath Rune (NativeOath=1.0 + triple golden sigils!)
    ColdSteelMeleeRune::Apply(SwordBladeMesh, TEXT("highland_oath_rune"), TEXT("ue_highland_claymore"));
    ColdSteelModularSword::ApplyBladeFinish(SwordBladeMesh, 4, false, 20261208u);
    for (int32 Slot = 0; Slot < SwordBladeMesh->GetNumMaterials(); ++Slot)
    {
        if (auto* M = Cast<UMaterialInstanceDynamic>(SwordBladeMesh->GetOverlayMaterial(true, Slot)))
        {
            M->SetVectorParameterValue(TEXT("Dimensions"), FLinearColor(6.4f, 12.0f, 90.3f, 0.f));
        }
    }

    // Exact Kaitlin hand_r mount (from SourceAssets/HighlandBroadbladeSweep20261104/Kaitlin-mount.json!)
    FMatrix MountM = FMatrix::Identity;
    MountM.M[0][0] = -0.960115; MountM.M[1][0] =  0.268182; MountM.M[2][0] = -0.079107;
    MountM.M[0][1] = -0.256159; MountM.M[1][1] = -0.957075; MountM.M[2][1] = -0.135609;
    MountM.M[0][2] = -0.112079; MountM.M[1][2] = -0.109936; MountM.M[2][2] =  0.987599;
    SavedSwordRelTransform = FTransform(MountM.ToQuat().GetNormalized(), FVector(-6.20f, 1.55f, 9.59f), FVector(1.04f));
    bHasSavedSwordAttach = true;
    ApplySwordHandTransform();

    // Keep legacy elbow stump hidden — Phase 2 now cleanly strips the ENTIRE left arm right at the shoulder socket!
    if (LeftArmStumpMesh)
    {
        LeftArmStumpMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("clavicle_l"));
        LeftArmStumpMesh->SetVisibility(false, true);
    }

    // Attach hidden carried severed arm to right hand (`hand_r`) for the 2.15..2.95s tear-to-sky-throw beat!
    if (CarriedSeveredArmMesh)
    {
        if (auto* HandSK = LoadObject<USkeletalMesh>(nullptr, BlueCrystalKnightAssets::SeveredHandMeshPath))
        {
            CarriedSeveredArmMesh->SetSkeletalMeshAsset(HandSK);
        }
        CarriedSeveredArmMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("hand_r"));
        // Align forearm shaft (+X) along Anna's clenched right fist axis (+Z of sword mount), crystal claw outward-up!
        const FTransform CarriedInMount(FRotator(90.f, 0.f, 0.f), FVector(0.f, 0.f, -2.f), FVector(1.0f));
        CarriedSeveredArmMesh->SetRelativeTransform(CarriedInMount * SavedSwordRelTransform);
        CarriedSeveredArmMesh->SetVisibility(false, true);
    }

    // Exact player Highland Oath Judgment golden VFX component (charge blade glow, golden rings, golden wake ribbon, 12-ray impact burst!)
    if (!OathJudgmentFX && GetWorld() && GetWorld()->IsGameWorld())
    {
        OathJudgmentFX = UOathJudgmentVisualComponent::CreateFor(this, false);
    }
}

void ABlueCrystalKnight::ApplySwordHandTransform()
{
    if (!SwordBladeMesh || !GetMesh()) return;
    bSwordPlanted = false;
    SwordBladeMesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("hand_r"));
    if (bHasSavedSwordAttach)
    {
        SwordBladeMesh->SetRelativeTransform(SavedSwordRelTransform);
    }
}

void ABlueCrystalKnight::PlantSwordInGround(bool bPlant)
{
    if (!SwordBladeMesh || bSwordPlanted == bPlant) return;
    if (bPlant)
    {
        bSwordPlanted = true;
        SwordBladeMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
        // Exact mesh-space W_planted matching A_Anna_P2_RipLeftArm @ 0.85s (SwordPlant) & 3.72s (SwordRegrab) -> 0.0 cm teleport!
        FVector PlantLoc = GetActorLocation() + GetActorForwardVector() * 57.4f + GetActorRightVector() * 4.2f - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - 110.6f);
        FRotator PlantRot(180.f, GetActorRotation().Yaw - 32.f, 0.f);
        if (const USkeletalMeshComponent* M = GetMesh())
        {
            constexpr float Cos58 = 0.52991926f;
            constexpr float Sin58 = 0.84804810f;
            const FVector XAxis(Cos58, Sin58, 0.f);
            const FVector YAxis(Sin58, -Cos58, 0.f);
            const FVector ZAxis(0.f, 0.f, -1.f);
            const FVector Origin(-3.f, 41.f, 79.f);
            FMatrix LocalPlantM = FMatrix::Identity;
            LocalPlantM.SetAxes(&XAxis, &YAxis, &ZAxis, &Origin);
            const FTransform PlantWorld = FTransform(LocalPlantM) * M->GetComponentTransform();
            PlantLoc = PlantWorld.GetLocation();
            PlantRot = PlantWorld.GetRotation().Rotator();
        }
        SwordBladeMesh->SetWorldLocationAndRotation(PlantLoc, PlantRot, false, nullptr, ETeleportType::TeleportPhysics);
        if (GetNetMode() != NM_DedicatedServer && IceImpactSound)
        {
            ColdSteelSpatialAudio::PlayAtLocation(this, IceImpactSound, PlantLoc - FVector(0, 0, 75.f), EColdSteelAudioTier::SkillAndMagic, 0.95f, 0.72f);
        }
    }
    else
    {
        ApplySwordHandTransform();
    }
}

void ABlueCrystalKnight::PlantSwordBesideKneel(bool bPlant)
{
    if (!SwordBladeMesh || bSwordPlanted == bPlant) return;
    if (bPlant)
    {
        bSwordPlanted = true;
        SwordBladeMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
        // Upright greatsword planted cleanly into stone right beside Anna's kneeling right thigh/shoulder (0.0 cm arm clip!)
        FVector PlantLoc = GetActorLocation() + GetActorForwardVector() * 44.f + GetActorRightVector() * 48.f
            - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - 96.f);
        FRotator PlantRot(176.f, GetActorRotation().Yaw - 18.f, 4.f);
        if (const USkeletalMeshComponent* M = GetMesh())
        {
            const FVector XAxis(0.82f, 0.57f, 0.f);
            const FVector YAxis(0.57f, -0.82f, 0.f);
            const FVector ZAxis(0.f, 0.f, -1.f);
            const FVector Origin(34.f, 32.f, 68.f);
            FMatrix LocalPlantM = FMatrix::Identity;
            LocalPlantM.SetAxes(&XAxis, &YAxis, &ZAxis, &Origin);
            const FTransform PlantWorld = FTransform(LocalPlantM) * M->GetComponentTransform();
            PlantLoc = PlantWorld.GetLocation();
            PlantRot = PlantWorld.GetRotation().Rotator();
        }
        SwordBladeMesh->SetWorldLocationAndRotation(PlantLoc, PlantRot, false, nullptr, ETeleportType::TeleportPhysics);
        if (GetNetMode() != NM_DedicatedServer && IceImpactSound)
        {
            ColdSteelSpatialAudio::PlayAtLocation(this, IceImpactSound, PlantLoc - FVector(0, 0, 68.f), EColdSteelAudioTier::SkillAndMagic, 0.85f, 0.78f);
        }
    }
    else
    {
        ApplySwordHandTransform();
    }
}

void ABlueCrystalKnight::ConfigureForBrokenDaggerTrial(ADungeonRandomEventNode* InSourceNode)
{
    bBrokenDaggerTrialMode = true;
    bTrialSurrenderTriggered = false;
    TrialDialogueDelayRemaining = -1.f;
    SourceDaggerEventNode = InSourceNode;
    Tags.AddUnique(TEXT("BrokenDaggerTrialKnight"));
}

void ABlueCrystalKnight::ConfigureAsPlayerAlly(APawn* InitialBossTarget)
{
    bPlayerAlly = true;
    bBrokenDaggerTrialMode = false;
    bTrialSurrenderTriggered = false;
    Tags.AddUnique(TEXT("Friendly"));
    Tags.AddUnique(TEXT("PlayerAlly"));
    MonsterTargeting::RegisterPlayerAlly(this);
    if (IsValid(InitialBossTarget))
    {
        AllyBossTarget = InitialBossTarget;
        CombatTarget = InitialBossTarget;
        if (auto* AI = Cast<AMonsterAIController>(GetController()))
        {
            if (!AI->bDecisionEnabled) AI->SetDecisionEnabled(true);
            AI->SetEncounterTarget(InitialBossTarget);
        }
    }
    if (HasAuthority() && HasActorBegunPlay())
    {
        ForceNetUpdate();
    }
}

bool ABlueCrystalKnight::IsHostileTarget(const AActor* Candidate) const
{
    if (!IsValid(Candidate) || Candidate == this || Candidate == SpawnedLeftHand.Get()) return false;
    if (bPlayerAlly)
    {
        if (Candidate->ActorHasTag(TEXT("Friendly"))) return false;
        const auto* MC = Candidate->FindComponentByClass<UMonsterCombatComponent>();
        return MC && !MC->IsDead();
    }
    // Hostile Knight targets players, active artisans, solid ice walls, and friendly allies — never fellow hostile monsters
    if (Candidate->FindComponentByClass<UMonsterCombatComponent>() != nullptr && !Candidate->ActorHasTag(TEXT("Friendly")))
        return false;
    return true;
}

void ABlueCrystalKnight::EnterTrialKneelSurrender()
{
    if (!HasAuthority() || bTrialSurrenderTriggered) return;
    bTrialSurrenderTriggered = true;
    State = EBlueCrystalKnightState::KneelSurrender;
    ActionElapsed = 0.f;
    ++NetActionCue.Serial;
    NetActionCue.ActionState = static_cast<uint8>(State);
    NetActionCue.StartServerTime = KeepsakeClock();
    LastSeenActionSerial = NetActionCue.Serial;
    CurrentShield = 0.f;
    Health = FMath::Max(Health, MaxHealth * 0.50f);
    SetPhase2TransitionImmunity(true);
    Tags.AddUnique(TEXT("Friendly"));

    // Cancel any active volley, stop AI and halt movement immediately so she exits combat cleanly!
    if (ActiveVolleyAttack.IsValid())
    {
        ActiveVolleyAttack->Destroy();
        ActiveVolleyAttack.Reset();
    }
    CombatTarget.Reset();
    if (auto* AI = Cast<AMonsterAIController>(GetController()))
    {
        AI->SetDecisionEnabled(false);
        AI->StopMovement();
    }
    if (auto* Move = GetCharacterMovement())
    {
        Move->StopMovementImmediately();
        Move->DisableMovement();
    }
    ClearWhirlwindTrailsLocal();
    if (OathJudgmentFX) OathJudgmentFX->Hide(true);
    if (PassiveShieldFX) PassiveShieldFX->ClearImmediately();

    // Face the nearest living player so her kneeling silhouette & visor look directly at the hero!
    if (UWorld* World = GetWorld())
    {
        APawn* NearestPlayer = nullptr;
        float BestDistSq = MAX_flt;
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            APawn* P = It->Get() ? It->Get()->GetPawn() : nullptr;
            if (!IsValid(P)) continue;
            const float D2 = FVector::DistSquared(GetActorLocation(), P->GetActorLocation());
            if (D2 < BestDistSq)
            {
                BestDistSq = D2;
                NearestPlayer = P;
            }
        }
        if (NearestPlayer)
        {
            const FVector ToP = (NearestPlayer->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
            if (!ToP.IsNearlyZero())
            {
                SetActorRotation(FRotator(0.f, ToP.Rotation().Yaw, 0.f));
            }
        }
    }

    PlantSwordBesideKneel(true);
    // Allow 1.15 s for her single-knee kneel animation to settle visibly before opening forced dialogue!
    TrialDialogueDelayRemaining = 1.15f;
    ForceNetUpdate();
}

void ABlueCrystalKnight::TriggerTrialKneelImmediate()
{
    EnsureAssetsLoaded();
    AttachCorruptedHighlandSword();
    if (HasAuthority())
    {
        bBrokenDaggerTrialMode = true;
        bTrialSurrenderTriggered = false;
        EnterTrialKneelSurrender();
        TrialDialogueDelayRemaining = -1.f; // QA pose inspection does not auto-open dialogue
    }
    else
    {
        State = EBlueCrystalKnightState::KneelSurrender;
        ActionElapsed = 0.8f;
        PlantSwordBesideKneel(true);
    }
}

void ABlueCrystalKnight::StepQuestVisualsForQA(float ElapsedSec)
{
    EnsureAssetsLoaded();
    AttachCorruptedHighlandSword();
    if (State == EBlueCrystalKnightState::KneelSurrender)
    {
        PlantSwordBesideKneel(true);
    }
    if (USkeletalMeshComponent* M = GetMesh())
    {
        // Enable editor anim evaluation BEFORE InitAnim so UBlueCrystalKnightAnimInstance instantiates in headless QA!
        M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        M->SetUpdateAnimationInEditor(true);
        if (!M->GetAnimInstance())
        {
            M->InitAnim(/*bForceReinit=*/true);
        }
        const float Step = FMath::Max(0.05f, ElapsedSec);
        const int32 SubSteps = FMath::Clamp(FMath::CeilToInt(Step / 0.08f), 2, 20);
        const float Dt = Step / float(SubSteps);
        for (int32 I = 0; I < SubSteps; ++I)
        {
            ActionElapsed += Dt;
            TickPresentation(Dt);
            M->TickAnimation(Dt, false);
            M->RefreshBoneTransforms();
        }
        M->RefreshFollowerComponents();
        M->UpdateComponentToWorld();
        M->MarkRenderDynamicDataDirty();
    }
    if (bArcaneFadingOut)
    {
        TickArcaneFadeVisuals(ElapsedSec);
    }
}

double ABlueCrystalKnight::KeepsakeClock() const
{
    const UWorld* World = GetWorld();
    const auto* GS = World ? World->GetGameState() : nullptr;
    return GS ? GS->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.);
}

void ABlueCrystalKnight::BeginArcaneFadeOut(float DurationSec)
{
    if (!HasAuthority() || bArcaneFadingOut || IsDead()) return;
    ArcaneFadeStartedAt = KeepsakeClock();
    SetActorEnableCollision(false);
    bArcaneFadingOut = true;
    AllyBossTarget.Reset();
    CombatTarget.Reset();
    Tags.Remove(TEXT("PlayerAlly"));
    MonsterTargeting::UnregisterPlayerAlly(this);
    ArcaneFadeDuration = FMath::Max(0.45f, DurationSec);
    ArcaneFadeElapsed = 0.f;
    TrialDialogueDelayRemaining = -1.f;
    Tags.AddUnique(TEXT("Friendly"));

    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (auto* AI = Cast<AMonsterAIController>(GetController()))
    {
        AI->SetDecisionEnabled(false);
        AI->StopMovement();
    }
    if (auto* Move = GetCharacterMovement())
    {
        Move->StopMovementImmediately();
        Move->DisableMovement();
    }
    if (ActiveVolleyAttack.IsValid())
    {
        ActiveVolleyAttack->Destroy();
        ActiveVolleyAttack.Reset();
    }
    ClearWhirlwindTrailsLocal();
    if (OathJudgmentFX) OathJudgmentFX->Hide(true);

    if (GetNetMode() != NM_DedicatedServer)
    {
        StartArcaneFadeVisualsLocal(ArcaneFadeDuration);
    }

    if (HasAuthority())
    {
        if (SpawnedLeftHand.IsValid())
        {
            SpawnedLeftHand->ShatterWithOwner();
        }
        ForceNetUpdate();
        SetLifeSpan(ArcaneFadeDuration + 0.35f);
    }
}

void ABlueCrystalKnight::StartArcaneFadeVisualsLocal(float DurationSec)
{
    if (bFadeVisualsStarted || GetNetMode() == NM_DedicatedServer) return;
    bFadeVisualsStarted = true;
    DisableSkirtClothImmediately();
    ArcaneFadeDuration = FMath::Max(0.45f, DurationSec);
    ArcaneFadeMIDs.Reset();

    UMaterialInterface* DissolveMaster = LoadObject<UMaterialInterface>(nullptr, FElfRescueFadeController::DissolveMasterPath);
    auto BindMeshFade = [&](UMeshComponent* Comp)
    {
        if (!IsValid(Comp)) return;
        const int32 NumMats = Comp->GetNumMaterials();
        for (int32 Idx = 0; Idx < NumMats; ++Idx)
        {
            UMaterialInterface* OrigMat = Comp->GetMaterial(Idx);
            if (!OrigMat) continue;
            // Skip HiddenMask slot on severed arm
            if (OrigMat->GetName().Contains(TEXT("HiddenMask"))) continue;
            UMaterialInstanceDynamic* MID = nullptr;
            if (DissolveMaster)
            {
                MID = UMaterialInstanceDynamic::Create(DissolveMaster, this);
                if (MID)
                {
                    UTexture* BaseTex = nullptr;
                    if (OrigMat->GetTextureParameterValue(FHashedMaterialParameterInfo(TEXT("BaseColorTex")), BaseTex) && BaseTex)
                    {
                        MID->SetTextureParameterValue(TEXT("BaseColorTex"), BaseTex);
                        MID->SetScalarParameterValue(TEXT("UseBaseTex"), 1.f);
                    }
                    else if (OrigMat->GetTextureParameterValue(FHashedMaterialParameterInfo(TEXT("BaseColor")), BaseTex) && BaseTex)
                    {
                        MID->SetTextureParameterValue(TEXT("BaseColorTex"), BaseTex);
                        MID->SetScalarParameterValue(TEXT("UseBaseTex"), 1.f);
                    }
                    else
                    {
                        MID->SetScalarParameterValue(TEXT("UseBaseTex"), 0.f);
                    }
                    Comp->SetMaterial(Idx, MID);
                }
            }
            else
            {
                MID = Comp->CreateAndSetMaterialInstanceDynamic(Idx);
            }
            if (MID)
            {
                MID->SetScalarParameterValue(TEXT("RescueFade"), 0.f);
                ArcaneFadeMIDs.Add(MID);
            }
        }
    };

    BindMeshFade(GetMesh());
    BindMeshFade(SwordBladeMesh);
    BindMeshFade(SwordGuardMesh);
    BindMeshFade(SwordGripMesh);
    BindMeshFade(SwordPommelMesh);
    BindMeshFade(SwordCorruptionMesh);
    BindMeshFade(LeftArmStumpMesh);
    BindMeshFade(CarriedSeveredArmMesh);

    if (!ArcaneFadeLight && GetRootComponent())
    {
        ArcaneFadeLight = NewObject<UPointLightComponent>(this, TEXT("KnightArcaneFadeLight"));
        if (ArcaneFadeLight)
        {
            ArcaneFadeLight->SetupAttachment(GetRootComponent());
            ArcaneFadeLight->SetRelativeLocation(FVector(0.f, 0.f, 75.f));
            ArcaneFadeLight->SetMobility(EComponentMobility::Movable);
            ArcaneFadeLight->SetIntensityUnits(ELightUnits::Unitless);
            ArcaneFadeLight->SetUseInverseSquaredFalloff(false);
            ArcaneFadeLight->SetLightFalloffExponent(7.0f);
            ArcaneFadeLight->SetIntensity(0.f);
            ArcaneFadeLight->SetLightColor(FLinearColor(0.32f, 0.68f, 1.0f, 1.f));
            ArcaneFadeLight->SetAttenuationRadius(420.f);
            ArcaneFadeLight->SetCastShadows(false);
            ArcaneFadeLight->SetCastVolumetricShadow(false);
            ArcaneFadeLight->SetVolumetricScatteringIntensity(0.f);
            ArcaneFadeLight->MaxDrawDistance = 3200.f;
            ArcaneFadeLight->MaxDistanceFadeRange = 600.f;
            ArcaneFadeLight->RegisterComponent();
        }
    }
}

void ABlueCrystalKnight::TickArcaneFadeVisuals(float DeltaSeconds)
{
    if (!bArcaneFadingOut) return;
    if (GetNetMode()==NM_DedicatedServer || !bAssetsLoaded) return;
    if (ArcaneFadeStartedAt>=0. && GetWorld() && GetWorld()->IsGameWorld())
        ArcaneFadeElapsed = FMath::Max(0.f,float(KeepsakeClock()-ArcaneFadeStartedAt));
    else
        ArcaneFadeElapsed += FMath::Max(0.f, DeltaSeconds);
    const float RawT = FMath::Clamp(ArcaneFadeElapsed / FMath::Max(0.45f, ArcaneFadeDuration), 0.f, 1.f);
    const float Alpha = FMath::SmoothStep(0.f, 1.f, RawT);

    if (!bFadeVisualsStarted)
    {
        StartArcaneFadeVisualsLocal(ArcaneFadeDuration);
    }

    for (const TWeakObjectPtr<UMaterialInstanceDynamic>& WeakMID : ArcaneFadeMIDs)
    {
        if (UMaterialInstanceDynamic* MID = WeakMID.Get())
        {
            MID->SetScalarParameterValue(TEXT("RescueFade"), Alpha);
        }
    }
    if (Alpha >= 0.50f)
    {
        if (GetMesh() && GetMesh()->CastShadow) GetMesh()->SetCastShadow(false);
        if (SwordBladeMesh && SwordBladeMesh->CastShadow) SwordBladeMesh->SetCastShadow(false);
    }
    if (CrystalAuraLight)
    {
        CrystalAuraLight->SetIntensity(1.65f * (1.f - Alpha));
    }
    if (PassiveShieldFX)
    {
        PassiveShieldFX->SetArcaneFadeAlpha(Alpha);
    }
    if (ArcaneFadeLight)
    {
        const float Pulse = FMath::Sin(Alpha * PI);
        ArcaneFadeLight->SetIntensity(3.4f * Pulse * Pulse);
    }
    if (RawT >= 0.99f)
    {
        if (GetMesh()) GetMesh()->SetVisibility(false, true);
        if (SwordBladeMesh) SwordBladeMesh->SetVisibility(false, true);
        if (LeftArmStumpMesh) LeftArmStumpMesh->SetVisibility(false, true);
        if (CrystalMotesISM) CrystalMotesISM->SetVisibility(false, true);
        if (CrystalAuraLight) CrystalAuraLight->SetVisibility(false, true);
        if (ArcaneFadeLight) ArcaneFadeLight->SetVisibility(false, true);
        if (PassiveShieldFX) PassiveShieldFX->ClearImmediately();
    }
}

void ABlueCrystalKnight::OnRep_PlayerAlly()
{
    if (bPlayerAlly && !bArcaneFadingOut && !IsDead())
    {
        Tags.AddUnique(TEXT("Friendly"));
        Tags.AddUnique(TEXT("PlayerAlly"));
        MonsterTargeting::RegisterPlayerAlly(this);
    }
}

void ABlueCrystalKnight::OnRep_ArcaneFadingOut()
{
    if (bArcaneFadingOut)
    {
        Tags.Remove(TEXT("PlayerAlly"));
        MonsterTargeting::UnregisterPlayerAlly(this);
        SetActorEnableCollision(false);
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (GetNetMode() != NM_DedicatedServer && bAssetsLoaded)
        {
            StartArcaneFadeVisualsLocal(ArcaneFadeDuration);
        }
    }
}

void ABlueCrystalKnight::ReconcileReplicatedStateOnBeginPlay()
{
    OnRep_PlayerAlly();
    if (bPhase2 && !bLeftArmSeveredVisual)
    {
        ApplyPhase2VisualSever();
    }
    if (State == EBlueCrystalKnightState::Dead)
    {
        DisableSkirtClothImmediately();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (auto* Move = GetCharacterMovement())
        {
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
        PlantSwordInGround(false);
        if (CarriedSeveredArmMesh) { CarriedSeveredArmMesh->SetVisibility(false, true); }
        if (SwordTrail) SwordTrail->Clear();
        if (OathJudgmentFX) OathJudgmentFX->Hide(true);
        if (PassiveShieldFX) PassiveShieldFX->ClearImmediately();
        if (GetNetMode() != NM_DedicatedServer && !bDeathPresentationStarted)
        {
            BeginDeathPresentationLocal();
        }
        else if (GetNetMode() == NM_DedicatedServer && GetMesh())
        {
            GetMesh()->SetComponentTickEnabled(false);
        }
    }
    else if (State == EBlueCrystalKnightState::KneelSurrender)
    {
        Tags.AddUnique(TEXT("Friendly"));
        if (PassiveShieldFX) PassiveShieldFX->ClearImmediately();
        if (auto* Move = GetCharacterMovement())
        {
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
        PlantSwordBesideKneel(true);
    }
    if (bArcaneFadingOut && GetNetMode() != NM_DedicatedServer && !bFadeVisualsStarted)
    {
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        StartArcaneFadeVisualsLocal(ArcaneFadeDuration);
    }
    if (!HasAuthority() && NetActionCue.Serial != 0 && NetActionCue.StartServerTime > 0.0
        && NetActionCue.ActionState == static_cast<uint8>(State))
    {
        const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
        const double ServerNow = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
        ActionElapsed = FMath::Max(0.f, float(ServerNow - NetActionCue.StartServerTime));
        LastSeenActionSerial = NetActionCue.Serial;
        if (ActionElapsed > 0.25f)
        {
            bLocalSwingAudioPlayed = true;
            bLocalSecondSwingAudioPlayed = (ActionElapsed > 0.90f);
            bOathChimeFired = true;
        }
    }
}

void ABlueCrystalKnight::BeginPlay()
{
    Super::BeginPlay();
    if (auto* Move = Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement()))
    {
        Move->ConfigureWideBodyStairs(62.f, 204.f);
        Move->GetNavMovementProperties()->bUseAccelerationForPaths = true;
    }
    HomeLocation = GetActorLocation();
    EnsureAssetsLoaded();
    if (auto* M = GetMesh())
    {
        // Living boss mesh MUST block ECC_Visibility so firearm ballistics/hitscans hit PA_BlueCrystalKnight bones;
        // on authoritative servers (including Dedicated Server), keep bone poses ticking when unrendered.
        M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
        if (HasAuthority())
        {
            M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        }
    }
    AttachCorruptedHighlandSword();
    InitCrystalAuraVFXLocal();
    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
    if (bIsDedicated)
    {
        DisableSkirtClothImmediately();
    }
    else
    {
        UpdateSkirtClothBudget(0.f, true);
    }

    MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
    if (HasAuthority())
    {
        Health = MaxHealth;
        CurrentShield = MaxShield;
    }

    if (Combat)
    {
        Combat->RegisterInterruptHandler([this](float Seconds) { InterruptCurrentAttack(Seconds); });
    }
    ReconcileReplicatedStateOnBeginPlay();
    if (PassiveShieldFX)
    {
        const bool bShieldOwnerActive = !IsDead() && State != EBlueCrystalKnightState::KneelSurrender && !bArcaneFadingOut;
        PassiveShieldFX->SetShieldState(CurrentShield, MaxShield, bShieldOwnerActive);
    }
    UpdateMovementSpeed();
}

void ABlueCrystalKnight::SetPhase2TransitionImmunity(bool bActive)
{
    if (!HasAuthority() || bPhase2TransitionImmune == bActive) return;
    bPhase2TransitionImmune = bActive;
    if (bActive)
    {
        Tags.AddUnique(TEXT("ControlImmune"));
        Tags.AddUnique(TEXT("KnockbackImmune"));
        Tags.AddUnique(TEXT("ParryImmune"));
        if (auto* Status = UCombatStatusFormula::GetOrAdd(this))
        {
            Status->ClearAllDebuffs();
            Status->SetStatusImmune(true);
        }
        if (Combat)
        {
            Combat->ForceClearAllReactions();
        }
    }
    else
    {
        Tags.Remove(TEXT("ControlImmune"));
        Tags.Remove(TEXT("KnockbackImmune"));
        Tags.Remove(TEXT("ParryImmune"));
        if (auto* Status = FindComponentByClass<UCombatStatusFormula>())
        {
            Status->SetStatusImmune(false);
        }
    }
}

void ABlueCrystalKnight::EndPlay(const EEndPlayReason::Type Reason)
{
    MonsterTargeting::UnregisterPlayerAlly(this);
    SetPhase2TransitionImmunity(false);
    if (GetWorld())
    {
        GetWorldTimerManager().ClearTimer(HybridRagdollTimer);
    }
    ReleaseHybridRagdollBudget();
    if (HasAuthority() && SpawnedLeftHand.IsValid())
    {
        SpawnedLeftHand->ShatterWithOwner();
    }
    Super::EndPlay(Reason);
}

bool ABlueCrystalKnight::IsBusy() const
{
    return State == EBlueCrystalKnightState::BasicSlash
        || State == EBlueCrystalKnightState::JudgmentCharge
        || State == EBlueCrystalKnightState::JudgmentThrust
        || State == EBlueCrystalKnightState::CrystalVolley
        || State == EBlueCrystalKnightState::GreatWhirlwind
        || State == EBlueCrystalKnightState::Phase2ArmRip
        || State == EBlueCrystalKnightState::HitReaction
        || State == EBlueCrystalKnightState::KneelSurrender
        || State == EBlueCrystalKnightState::Dead
        || bArcaneFadingOut;
}

EBlueCrystalKnightState ABlueCrystalKnight::SelectReadyAttack(APawn* Victim) const
{
    using EState = EBlueCrystalKnightState;
    if (IsDead() || IsBusy() || !IsValid(Victim) || Victim->IsActorBeingDestroyed()) return EState::Idle;
    if (bPlayerAlly)
    {
        if (Victim != AllyBossTarget.Get() || !IsHostileTarget(Victim)) return EState::Idle;
        if (const auto* Boss = Cast<AMagicCrystalConstructBoss>(Victim);
            Boss && Boss->Phase == ECrystalConstructPhase::PhaseTransition) return EState::Idle;
    }
    // The BT and execution must agree even when one of the overlapping skills
    // is cooling down. Account for the enlarged 1.25x Phase 1 Crystal Mound outer radius (+65 cm)
    // so Allied Anna triggers melee/whirlwind cleanly at her wider stand-off distance.
    const auto* ConstructVictim = Cast<AMagicCrystalConstructBoss>(Victim);
    const float ExtraTargetR = (ConstructVictim && ConstructVictim->IsPhase1Immovable()) ? 65.f : 0.f;
    const float Dist = FMath::Max(0.f, FVector::Dist2D(GetActorLocation(), Victim->GetActorLocation()) - ExtraTargetR);
    const float DeltaZ = FMath::Abs(Victim->GetActorLocation().Z - GetActorLocation().Z);
    // Evaluate pure numeric range & cooldown gates FIRST so 60 Hz pursuit never fires complex mesh raycasts when out of range/on CD!
    EState Chosen = EState::Idle;
    if (DeltaZ <= 165.f && Dist <= WhirlwindRadius * 1.08f && WhirlwindCooldownRemaining <= 0.f) Chosen = EState::GreatWhirlwind;
    else if (DeltaZ <= 165.f && Dist >= 375.f && Dist <= JudgmentTriggerMaxRange && JudgmentCooldownRemaining <= 0.f) Chosen = EState::JudgmentCharge;
    else if (DeltaZ <= 420.f && Dist >= 450.f && Dist <= 2000.f && CrystalVolleyCooldownRemaining <= 0.f) Chosen = EState::CrystalVolley;
    else if (DeltaZ <= 165.f && Dist <= BasicSlashRange && BasicSlashCooldownRemaining <= 0.f) Chosen = EState::BasicSlash;
    if (Chosen == EState::Idle) return EState::Idle;
    if (UWorld* World = GetWorld())
    {
        FCollisionQueryParams LosQ(SCENE_QUERY_STAT(BlueCrystalKnightSelectLOS), false, this);
        LosQ.AddIgnoredActor(Victim);
        FHitResult BlockHit;
        if (MagicOcclusion::TraceBlocker(World, GetActorLocation() + FVector(0.f, 0.f, 80.f), Victim->GetActorLocation() + FVector(0.f, 0.f, 35.f), LosQ, BlockHit, this))
        {
            const auto* IceWall = Cast<AFPSIceWall>(BlockHit.GetActor());
            if (!(IceWall && IceWall->IsSolid() && BlockHit.Distance <= BasicSlashHitReach))
            {
                return EState::Idle;
            }
        }
    }
    return Chosen;
}

bool ABlueCrystalKnight::CanAttackTarget(APawn* Victim) const
{
    return SelectReadyAttack(Victim) != EBlueCrystalKnightState::Idle;
}

bool ABlueCrystalKnight::TryStartAttack(APawn* Victim)
{
    if (!HasAuthority()) return false;
    const EBlueCrystalKnightState Skill = SelectReadyAttack(Victim);
    if (Skill == EBlueCrystalKnightState::Idle) return false;
    CombatTarget = Victim;
    if (bPlayerAlly)
    {
        const FVector ToBoss = (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
        if (!ToBoss.IsNearlyZero()) SetActorRotation(ToBoss.Rotation());
    }
    StartSkill(Skill);
    return true;
}

void ABlueCrystalKnight::StartSkill(EBlueCrystalKnightState NewSkill)
{
    State = NewSkill;
    ActionElapsed = 0.f;
    bSkillImpactFired = false;
    bSkillSecondImpactFired = false;
    bOathChimeFired = false;
    bArmThrowLaunched = false;
    bSwordPullOutFXFired = false;
    bBasicSlashLungeLocked = false;
    BasicSlashLungeAppliedCM = 0.f;
    BasicSlashLungeTargetCM = 0.f;
    bLocalSwingAudioPlayed = false;
    bLocalSecondSwingAudioPlayed = false;
    ActiveSkillHitActors.Reset();

    if (NewSkill != EBlueCrystalKnightState::Phase2ArmRip && bSwordPlanted)
    {
        PlantSwordInGround(false);
    }

    if (NewSkill == EBlueCrystalKnightState::Phase2ArmRip)
    {
        SetPhase2TransitionImmunity(true);
    }

    if (NewSkill == EBlueCrystalKnightState::GreatWhirlwind)
    {
        WhirlwindBaseYaw = GetActorRotation().Yaw;
        WhirlwindCooldownRemaining = WhirlwindCooldown;
    }
    else if (NewSkill == EBlueCrystalKnightState::JudgmentCharge)
    {
        JudgmentCooldownRemaining = JudgmentCooldown;
    }
    else if (NewSkill == EBlueCrystalKnightState::JudgmentThrust)
    {
        // Lock 2D intercept heading onto predicted target trajectory for the 1.5x extended Judgment lunge!
        FVector Dir = GetActorForwardVector().GetSafeNormal2D();
        if (const APawn* Target = CombatTarget.Get())
        {
            const FVector Intercept = MonsterSpellAim::InterceptPoint2D(
                this, Target, GetActorLocation(), JudgmentLungeSpeed, 0.14f, 960.f, 460.f, 0.85f);
            const FVector ToIntercept = (Intercept - GetActorLocation()).GetSafeNormal2D();
            if (!ToIntercept.IsNearlyZero())
            {
                Dir = ToIntercept;
            }
        }
        JudgmentLungeDir = Dir.IsNearlyZero() ? FVector::ForwardVector : Dir;
        bJudgmentLungeBlocked = false;
    }
    else if (NewSkill == EBlueCrystalKnightState::CrystalVolley)
    {
        CrystalVolleyCooldownRemaining = CrystalVolleyCooldown;
        if (HasAuthority())
        {
            if (auto* Volley = GetWorld()->SpawnActor<ABlueCrystalVolleyAttack>(GetActorLocation(), GetActorRotation()))
            {
                ActiveVolleyAttack = Volley;
                const int32 Count = bPhase2 ? 9 : 7;
                const float Dmg = CrystalVolleyDamage * (bPhase2 ? Phase2AttackMultiplier : 1.f);
                // 0.92s gather aligns 1:1 with user's mastered S_Anna_CrystalVolleyCast climax launch burst!
                Volley->ConfigureAndStart(this, CombatTarget.Get(), Count, Dmg, 0.92f, 2250.f);
            }
        }
    }
    else if (NewSkill == EBlueCrystalKnightState::BasicSlash)
    {
        BasicSlashCooldownRemaining = 1.65f;
    }

    ++NetActionCue.Serial;
    NetActionCue.ActionState = static_cast<uint8>(NewSkill);
    const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
    NetActionCue.StartServerTime = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
    LastSeenActionSerial = NetActionCue.Serial;

    UpdateMovementSpeed();
    if (HasAuthority()) ForceNetUpdate();
}

void ABlueCrystalKnight::SetLocomotion(bool bMoving, bool bReturning)
{
    if (IsDead()) return;
    if (State == EBlueCrystalKnightState::JudgmentCharge)
    {
        // Skill 2 rule: CAN move during charge, strictly WALK speed only!
        UpdateMovementSpeed();
        return;
    }
    if (IsBusy()) return;
    const EBlueCrystalKnightState Next = bMoving
        ? (bReturning ? EBlueCrystalKnightState::Returning : EBlueCrystalKnightState::Chase)
        : EBlueCrystalKnightState::Idle;
    if (State != Next)
    {
        State = Next;
        UpdateMovementSpeed();
        if (HasAuthority()) ForceNetUpdate();
    }
}

void ABlueCrystalKnight::ReachedHome()
{
    if (!IsBusy())
    {
        State = EBlueCrystalKnightState::Idle;
        UpdateMovementSpeed();
    }
}

void ABlueCrystalKnight::InterruptCurrentAttack(float StunSeconds)
{
    if (IsDead() || State == EBlueCrystalKnightState::Phase2ArmRip || State == EBlueCrystalKnightState::KneelSurrender || bArcaneFadingOut) return;
    if (HasAuthority() && ActiveVolleyAttack.IsValid())
    {
        ActiveVolleyAttack->Destroy();
        ActiveVolleyAttack.Reset();
    }
    PlantSwordInGround(false);
    if (CarriedSeveredArmMesh) { CarriedSeveredArmMesh->SetVisibility(false, true); }
    ClearWhirlwindTrailsLocal();
    if (OathJudgmentFX) OathJudgmentFX->Hide(true);
    State = EBlueCrystalKnightState::HitReaction;
    HitReactionRemaining = FMath::Max(0.35f, StunSeconds);
    ActionElapsed = 0.f;
    if (HasAuthority())
    {
        ++NetActionCue.Serial;
        NetActionCue.ActionState = static_cast<uint8>(State);
        const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
        NetActionCue.StartServerTime = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
        LastSeenActionSerial = NetActionCue.Serial;
    }
    if (auto* Move = GetCharacterMovement()) Move->StopMovementImmediately();
    if (HasAuthority()) ForceNetUpdate();
}

void ABlueCrystalKnight::PlayHitReaction(float Duration)
{
    InterruptCurrentAttack(Duration);
}

void ABlueCrystalKnight::UpdateMovementSpeed(float DeltaSeconds)
{
    auto* Move = GetCharacterMovement();
    if (!Move) return;
    const float PhaseMult = bPhase2 ? Phase2SpeedMultiplier : 1.f;
    const float Now = GetWorld() ? float(GetWorld()->GetTimeSeconds()) : 0.f;
    const float GaleMult = (Now < GaleSwiftUntil) ? 1.25f : 1.f; // Highland Gale Wing Swiftness!

    float DesiredSpeed = WalkSpeed * PhaseMult * GaleMult;
    if (State == EBlueCrystalKnightState::JudgmentCharge)
    {
        // Strictly WALK speed only while charging 裁决重击!
        bWantsSprint = false;
        DesiredSpeed = WalkSpeed * PhaseMult;
    }
    else if (State == EBlueCrystalKnightState::GreatWhirlwind)
    {
        bWantsSprint = false;
        DesiredSpeed = WalkSpeed * 1.10f * PhaseMult;
    }
    else if (State == EBlueCrystalKnightState::Chase && CombatTarget.IsValid())
    {
        const float Dist = FVector::Dist2D(GetActorLocation(), CombatTarget->GetActorLocation());
        // Distance hysteresis prevents rapid Walk <-> Sprint oscillation around threshold!
        const float EnterSprintDist = SprintDistanceThreshold + 60.f;
        const float ExitSprintDist = FMath::Max(StopRange + 60.f, SprintDistanceThreshold - 100.f);
        if (!bWantsSprint && Dist > EnterSprintDist) bWantsSprint = true;
        else if (bWantsSprint && Dist < ExitSprintDist) bWantsSprint = false;
        DesiredSpeed = (bWantsSprint ? SprintSpeed : WalkSpeed) * PhaseMult * GaleMult;
    }
    else
    {
        bWantsSprint = false;
    }

    if (DeltaSeconds > 0.f)
    {
        Move->MaxWalkSpeed = FMath::FInterpTo(Move->MaxWalkSpeed, DesiredSpeed, DeltaSeconds, 5.5f);
    }
    else
    {
        Move->MaxWalkSpeed = DesiredSpeed;
    }
}

float ABlueCrystalKnight::ComputeModifiedSwordDamage(float BaseMult, bool bJudgmentThrust, bool& OutCrit) const
{
    // Apply exact 6-mod Highland Greatsword combat stat profile:
    // - highland_ridge_piercer: Base physical -10% (0.90) + 10% armor pen (and +80% extra pen on Judgment Thrust!)
    // - long_twohand:           Base physical +4%  (1.04)
    // - damascus_steel:         +10% Crit Chance, +20% Crit Damage (1.5 -> 1.7x)
    // - highland_oath_rune:     +15% Heavy damage (1.15) × +35% 裁决时刻 Judgment Moment (1.35)
    // - Phase 2 buff:           +25% Attack!
    float Dmg = BaseAttackDamage * BaseMult * 0.90f * 1.04f;
    if (bJudgmentThrust)
    {
        Dmg *= 1.15f * 1.35f; // Oath Heavy + 裁决加成!
    }
    if (bPhase2)
    {
        Dmg *= Phase2AttackMultiplier;
    }
    OutCrit = (FMath::FRand() < 0.10f); // Damascus +10% crit!
    if (OutCrit)
    {
        Dmg *= 1.70f; // Base 1.5x + Damascus +20% crit damage!
    }
    return FMath::RoundToFloat(Dmg);
}

void ABlueCrystalKnight::PerformSwordArcSweep(
    float RadiusCM, float HalfAngleDeg, float DamageMult, bool bJudgmentThrust, bool bApplyWhirlwindKnockdown)
{
    if (!HasAuthority()) return;
    UWorld* World = GetWorld();
    if (!World) return;

    const FVector Origin = GetActorLocation();
    const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
    const float CosLimit = FMath::Cos(FMath::DegreesToRadians(HalfAngleDeg));

    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(BlueCrystalKnightSweep), false, this);
    FCollisionObjectQueryParams ObjParams;
    ObjParams.AddObjectTypesToQuery(ECC_Pawn);
    ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
    World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(RadiusCM), Query);

    bool bHitAny = false;
    FVector FirstHitPos = Origin + Fwd * (RadiusCM * 0.65f);

    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Victim = Ov.GetActor();
        if (!Victim || ActiveSkillHitActors.Contains(Victim)) continue;
        if (!IsHostileTarget(Victim)) continue;

        auto* IceWall = Cast<AFPSIceWall>(Victim);
        const bool bIsPawn = Victim->IsA<APawn>();
        if (!bIsPawn && (!IceWall || !IceWall->IsSolid())) continue;

        const FVector ToVictim = (Victim->GetActorLocation() - Origin);
        if (FMath::Abs(ToVictim.Z) > 205.f) continue;

        const FVector Dir2D = FVector(ToVictim.X, ToVictim.Y, 0.f).GetSafeNormal();
        if (HalfAngleDeg < 179.f && !Dir2D.IsNearlyZero() && FVector::DotProduct(Fwd, Dir2D) < CosLimit)
            continue;

        if (bIsPawn)
        {
            FCollisionQueryParams OccQ(SCENE_QUERY_STAT(BlueCrystalKnightSweepOcc), false, this);
            OccQ.AddIgnoredActor(Victim);
            FHitResult BlockHit;
            if (MagicOcclusion::TraceBlocker(World, Origin + FVector(0.f, 0.f, 75.f), Victim->GetActorLocation() + FVector(0.f, 0.f, 35.f), OccQ, BlockHit, this))
                continue;
        }

        ActiveSkillHitActors.Add(Victim);
        if (!bHitAny)
        {
            bHitAny = true;
            FirstHitPos = Victim->GetActorLocation() + FVector(0.f, 0.f, 45.f);
        }

        bool bCrit = false;
        const float RawDmg = ComputeModifiedSwordDamage(DamageMult, bJudgmentThrust, bCrit);

        // Ridge Piercer +10% armor pen (裁决重击: primary UEnemyMeleeDamage respects dodge/parry/block cleanly,
        // then applies armor-piercing Judgment follow-up ONLY when the melee strike actually connects!)
        float Applied = 0.f;
        if (bJudgmentThrust)
        {
            const float MeleeApplied = UGameplayStatics::ApplyDamage(Victim, RawDmg * 0.25f, GetController(), this, UEnemyMeleeDamage::StaticClass());
            Applied += MeleeApplied;
            if (MeleeApplied > 0.f)
            {
                Applied += UGameplayStatics::ApplyDamage(Victim, RawDmg * 0.75f, GetController(), this, UCombatDirectDamage::StaticClass());
                MulticastOathChime(true, Victim->GetActorLocation() + FVector(0, 0, 50.f));
            }
        }
        else
        {
            Applied = UGameplayStatics::ApplyDamage(Victim, RawDmg, GetController(), this, UEnemyMeleeDamage::StaticClass());
        }

        if (!bIsPawn || Applied <= 0.f) continue;

        // Highland Gale Wing passive: downing/killing a target grants +25% move speed for 3.0s!
        if (const auto* VictimHP = Victim->FindComponentByClass<UFPSCombatHealthComponent>(); VictimHP && VictimHP->IsDead())
        {
            GaleSwiftUntil = float(World->GetTimeSeconds()) + 3.0f;
        }

        // Skill 5 (大旋风): 2.0s Knockdown (1P/3P UPlayerKnockdownComponent on players, MonsterCombatComponent on monsters) + Knockback!
        if (bApplyWhirlwindKnockdown)
        {
            const FVector Away = Dir2D.IsNearlyZero() ? Fwd : Dir2D;
            if (AFPSGAMECharacter* PlayerChar = Cast<AFPSGAMECharacter>(Victim))
            {
                PlayerChar->LaunchCharacter(Away * 540.f + FVector(0.f, 0.f, 175.f), true, true);
                if (auto* PlayerKD = UPlayerKnockdownComponent::GetOrCreate(PlayerChar))
                {
                    PlayerKD->Apply();
                }
            }
            else if (auto* VictimCombat = Victim->FindComponentByClass<UMonsterCombatComponent>())
            {
                VictimCombat->ReceiveKnockdown(this, Away * 540.f + FVector(0.f, 0.f, 220.f), WhirlwindKnockdownSeconds);
            }
        }
        else if (bJudgmentThrust)
        {
            // Heavy Judgment knockback + guard break poise pressure!
            const FVector Away = Dir2D.IsNearlyZero() ? Fwd : Dir2D;
            if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
            {
                VictimChar->LaunchCharacter(Away * 420.f + FVector(0.f, 0.f, 110.f), true, false);
            }
        }
    }

    if (bHitAny)
    {
        MulticastSwordHitAudio(FirstHitPos, bJudgmentThrust || bApplyWhirlwindKnockdown);
    }
}

float ABlueCrystalKnight::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer)
{
    if (!HasAuthority() || IsDead() || Damage <= 0.f || bTrialSurrenderTriggered || bArcaneFadingOut || State == EBlueCrystalKnightState::KneelSurrender)
        return 0.f;

    APawn* Attacker = InstigatorCtrl ? InstigatorCtrl->GetPawn().Get() : Cast<APawn>(Causer);
    if (bPlayerAlly)
    {
        // Player Ally Knight takes ZERO friendly fire from players or friendly units, but takes full damage from hostile Boss/enemies!
        if ((Attacker && Attacker->IsPlayerControlled()) || (Causer && Causer->ActorHasTag(TEXT("Friendly"))) || Causer == SpawnedLeftHand.Get())
            return 0.f;
    }
    else
    {
        if (Causer && Causer->FindComponentByClass<UMonsterCombatComponent>() != nullptr && !Causer->ActorHasTag(TEXT("Friendly")))
            return 0.f;
    }

    TimeSinceLastDamaged = 0.f;
    if (Attacker && IsHostileTarget(Attacker) && !CombatTarget.IsValid()) CombatTarget = Attacker;

    // Route through standard monster defense/mdef/crit-res/vulnerability & dev one-hit-kill pipeline!
    float Remaining = Damage;
    if (UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorCtrl, Causer))
    {
        Remaining = Health + CurrentShield + 10.f;
    }
    else
    {
        Remaining = CombatFormulaRuntime::MitigateMonster(
            this, Damage, Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr, Causer);
    }
    if (Remaining <= 0.f) return 0.f;

    if (State == EBlueCrystalKnightState::Phase2ArmRip)
    {
        // Phase 2 Arm-Rip + Sky-Throw + Ground Sword Pull-Up: -90% incoming damage (10% taken) & full status immunity!
        Remaining *= 0.10f;
    }
    float TotalAccepted = 0.f;

    // Skill 4: Magic Crystal Shield absorbs incoming damage FIRST!
    if (CurrentShield > 0.f)
    {
        const float Absorbed = FMath::Min(CurrentShield, Remaining);
        CurrentShield = FMath::Max(0.f, CurrentShield - Absorbed);
        Remaining -= Absorbed;
        TotalAccepted += Absorbed;

        // Resolve directional hit point for refractive shield ripple & localized glass fracture bloom
        if (Absorbed > 0.f && PassiveShieldFX)
        {
            FVector HitWorld = PassiveShieldFX->GetShieldWorldCenter() + GetActorForwardVector() * 100.f;
            if (Event.IsOfType(FPointDamageEvent::ClassID))
            {
                const FPointDamageEvent& PtEv = static_cast<const FPointDamageEvent&>(Event);
                if (!PtEv.HitInfo.ImpactPoint.IsNearlyZero())
                {
                    HitWorld = PtEv.HitInfo.ImpactPoint;
                }
                else if (!PtEv.ShotDirection.IsNearlyZero())
                {
                    HitWorld = PassiveShieldFX->GetShieldWorldCenter() - PtEv.ShotDirection.GetSafeNormal() * 110.f;
                }
            }
            else if (Event.IsOfType(FRadialDamageEvent::ClassID))
            {
                HitWorld = static_cast<const FRadialDamageEvent&>(Event).Origin;
            }
            else if (IsValid(Attacker))
            {
                HitWorld = Attacker->GetActorLocation() + FVector(0.f, 0.f, 55.f);
            }
            else if (IsValid(Causer))
            {
                HitWorld = Causer->GetActorLocation();
            }

            LastShieldHitLocalDir = PassiveShieldFX->ComputeImpactLocalUnitDir(HitWorld);
            const double NowRpc = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
            const bool bWillBreak = (CurrentShield <= 0.01f);
            if (bWillBreak || (NowRpc - LastShieldHitRpcTime >= 0.045))
            {
                LastShieldHitRpcTime = NowRpc;
                const float HitIntensity = FMath::Clamp(Absorbed / FMath::Max(1.f, MaxShield * 0.12f), 0.55f, 1.45f);
                MulticastShieldHitFX(LastShieldHitLocalDir, bWillBreak ? 1.45f : HitIntensity);
            }
        }

        if (CurrentShield <= 0.01f)
        {
            CurrentShield = 0.f;
            ShieldBreakCooldownRemaining = ShieldBreakRebuildDelay;
            TriggerShieldBreakExplosion();
        }
    }

    // Overflow damage applies to Health
    if (Remaining > 0.f)
    {
        // Broken Dagger Trial Mode clamps HP at 50% so Anna stops attacking and kneels instead of entering Phase 2 or dying!
        const float MinHP = bBrokenDaggerTrialMode
            ? (MaxHealth * 0.50f)
            : ((State == EBlueCrystalKnightState::Phase2ArmRip) ? 1.f : 0.f);
        const float AppliedHP = FMath::Min(FMath::Max(0.f, Health - MinHP), Remaining);
        Health = FMath::Max(MinHP, Health - AppliedHP);
        TotalAccepted += AppliedHP;
    }

    if (Combat && State != EBlueCrystalKnightState::Phase2ArmRip)
    {
        Combat->ReceiveHit(TotalAccepted, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
    }

    // Broken Dagger Trial Mode: at 50% HP, STOP combat and drop into single-knee surrender + forced dialogue!
    if (bBrokenDaggerTrialMode && !bTrialSurrenderTriggered && Health <= MaxHealth * 0.50f + 0.5f)
    {
        EnterTrialKneelSurrender();
        return TotalAccepted;
    }

    // Skill 6: Trigger 50% HP Phase 2 transformation (works for BOTH Boss mode AND Player-Ally mode)!
    if (!bPhase2 && Health > 0.f && Health <= MaxHealth * 0.50f && State != EBlueCrystalKnightState::Phase2ArmRip)
    {
        StartSkill(EBlueCrystalKnightState::Phase2ArmRip);
    }
    else if (Health <= 0.f)
    {
        EnterDeath();
        if (!bPlayerAlly)
        {
            ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorCtrl, this);
            ColdSteelSkills::AwardKillByOwner(GetGameInstance(), InstigatorCtrl, this, ExperienceReward);
        }
    }

    ForceNetUpdate();
    return TotalAccepted;
}

void ABlueCrystalKnight::TriggerShieldBreakExplosion()
{
    if (!HasAuthority()) return;
    UWorld* World = GetWorld();
    if (!World) return;
    const FVector Origin = GetActorLocation();

    // 360° Magic AoE explosion + 5.0s Slow debuff (zero friendly fire!)
    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(KnightShieldBreak), false, this);
    World->OverlapMultiByChannel(Overlaps, Origin, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(ShieldBreakRadius), Query);
    const float Dmg = ShieldBreakDamage * (bPhase2 ? Phase2AttackMultiplier : 1.f);

    TSet<AActor*> SeenVictims;
    for (const FOverlapResult& Ov : Overlaps)
    {
        AActor* Victim = Ov.GetActor();
        if (!Victim || SeenVictims.Contains(Victim) || !IsHostileTarget(Victim)) continue;
        SeenVictims.Add(Victim);

        if (FMath::Abs(Victim->GetActorLocation().Z - Origin.Z) > 220.f) continue;
        {
            FCollisionQueryParams OccQ(SCENE_QUERY_STAT(KnightShieldBreakOcc), false, this);
            OccQ.AddIgnoredActor(Victim);
            FHitResult BlockHit;
            if (MagicOcclusion::TraceBlocker(World, Origin + FVector(0.f, 0.f, 75.f), Victim->GetActorLocation() + FVector(0.f, 0.f, 35.f), OccQ, BlockHit, this))
                continue;
        }

        // UStatusMagicDamage already applies target's MagicVulnerabilityMultiplier() downstream (avoid double-squaring!).
        const float Applied = UGameplayStatics::ApplyDamage(Victim, Dmg, GetController(), this, UStatusMagicDamage::StaticClass());
        if (Applied <= 0.f) continue;

        if (auto* Status = UCombatStatusFormula::GetOrAdd(Victim))
        {
            Status->AddSlow(ShieldBreakSlowSeconds, 0.40f);
        }
        if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
        {
            const FVector Away = (VictimChar->GetActorLocation() - Origin).GetSafeNormal2D();
            VictimChar->LaunchCharacter((Away.IsNearlyZero() ? FVector::ForwardVector : Away) * 480.f + FVector(0.f, 0.f, 160.f), true, false);
        }
    }

    MulticastShieldBreakFX(Origin, LastShieldHitLocalDir);
}

void ABlueCrystalKnight::MulticastShieldHitFX_Implementation(FVector_NetQuantizeNormal LocalImpactDir, float Intensity)
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || IsDead()) return;
    LastShieldHitLocalDir = FVector(LocalImpactDir);
    if (PassiveShieldFX)
    {
        PassiveShieldFX->NotifyShieldImpact(LastShieldHitLocalDir, Intensity);
    }
}

void ABlueCrystalKnight::MulticastShieldBreakFX_Implementation(FVector_NetQuantize Origin, FVector_NetQuantizeNormal BreakDir)
{
    if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    LastShieldHitLocalDir = FVector(BreakDir).GetSafeNormal(UE_SMALL_NUMBER, LastShieldHitLocalDir);
    if (PassiveShieldFX)
    {
        PassiveShieldFX->NotifyShieldBreak(LastShieldHitLocalDir);
    }
    UWorld* World = GetWorld();
    if (!World) return;
    // Reuse Researcher's exact ResonancePulse 360° flying-shard crystal burst VFX!
    if (auto* Burst = World->SpawnActor<ABlueCrystalPulseBurstVFX>(Origin, FRotator::ZeroRotator))
    {
        Burst->LaunchPulseBurst(Origin, ShieldBreakRadius, 1.35f);
    }
    if (ShieldBreakSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, ShieldBreakSound, Origin, 1.05f, 0.94f, 0.f, GetSwordAttenuation());
    }
}

void ABlueCrystalKnight::MulticastPhase2ArmRipFX_Implementation(FVector_NetQuantize TearPos)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    ApplyPhase2VisualSever();
    UWorld* World = GetWorld();
    if (!World) return;
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(TearPos, FVector::UpVector);
    }
    if (auto* ShardMesh = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::ShardMeshPath))
    {
        if (auto* Mat = LoadObject<UMaterialInterface>(nullptr, BlueCrystalKnightAssets::CrystalMatPath))
        {
            if (auto* Frags = World->SpawnActor<AFPSIceSpikeFragments>(TearPos, FRotator::ZeroRotator))
            {
                Frags->Setup(ShardMesh, Mat, FVector::UpVector);
            }
        }
    }
    if (IceImpactSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, IceImpactSound, TearPos, EColdSteelAudioTier::SkillAndMagic, 1.05f, 0.78f);
    }
}

void ABlueCrystalKnight::MulticastArmThrowReleaseFX_Implementation(FVector_NetQuantize ReleasePos, FVector_NetQuantizeNormal TossDir)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (CarriedSeveredArmMesh)
    {
        CarriedSeveredArmMesh->SetVisibility(false, true);
    }
    UWorld* World = GetWorld();
    if (!World) return;
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(ReleasePos, TossDir);
    }
    if (OathReadySound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, OathReadySound, ReleasePos, EColdSteelAudioTier::SkillAndMagic, 0.92f, 1.18f);
    }
}

void ABlueCrystalKnight::MulticastSwordPullOutFX_Implementation(FVector_NetQuantize GroundPos)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    UWorld* World = GetWorld();
    if (!World) return;
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(GroundPos, FVector::UpVector);
    }
    if (OathImpactSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, OathImpactSound, GroundPos, EColdSteelAudioTier::SkillAndMagic, 0.96f, 0.88f);
    }
    if (IceImpactSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(this, IceImpactSound, GroundPos, EColdSteelAudioTier::SkillAndMagic, 0.82f, 1.12f);
    }
}

void ABlueCrystalKnight::MulticastOathChime_Implementation(bool bImpact, FVector_NetQuantize Pos)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    if (bImpact && GetWorld())
    {
        // Trigger exact player UOathJudgmentVisualComponent 12-ray golden starburst impact burst!
        OathImpactLocal = GetWorld()->GetTimeSeconds();
        OathImpactPointLocal = Pos;
    }
    USoundBase* Sfx = bImpact ? OathImpactSound.Get() : OathReadySound.Get();
    if (Sfx)
    {
        UGameplayStatics::PlaySoundAtLocation(this, Sfx, Pos, bImpact ? 1.0f : 0.85f, 1.0f, 0.f, GetSwordAttenuation());
    }
}

USoundAttenuation* ABlueCrystalKnight::GetSwordAttenuation()
{
    if (GetNetMode() == NM_DedicatedServer) return nullptr;
    if (!SwordAudioAttenuation)
    {
        SwordAudioAttenuation = NewObject<USoundAttenuation>(this, TEXT("AnnaSwordAudioAtten"));
        if (SwordAudioAttenuation)
        {
            SwordAudioAttenuation->Attenuation.bAttenuate = true;
            SwordAudioAttenuation->Attenuation.bSpatialize = true;
            SwordAudioAttenuation->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
            SwordAudioAttenuation->Attenuation.AttenuationShapeExtents = FVector(200.f, 0.f, 0.f);
            SwordAudioAttenuation->Attenuation.FalloffDistance = 2400.f;
        }
    }
    return SwordAudioAttenuation.Get();
}

void ABlueCrystalKnight::PlayPlayerGreatswordSwingAudioLocal(bool bHeavyThrust, float VolumeScale, float PitchScale)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    const FVector SoundLoc = GetActorLocation() + GetActorForwardVector() * 55.f + FVector(0.f, 0.f, 75.f);
    USoundAttenuation* Atten = GetSwordAttenuation();
    // Exact player Highland Claymore / RuneSword layered attack audio (S_Sword_Attack + Sword_Swing)!
    if (SwordAttackLayerSound)
    {
        const float LayerVol = (bHeavyThrust ? 1.06f : 0.98f) * VolumeScale;
        const float LayerPitch = (bHeavyThrust ? 0.90f : FMath::FRandRange(0.95f, 1.02f)) * PitchScale;
        UGameplayStatics::PlaySoundAtLocation(this, SwordAttackLayerSound, SoundLoc, LayerVol, LayerPitch, 0.f, Atten);
    }
    if (SwordSwingSound)
    {
        const float SwingVol = (bHeavyThrust ? 1.02f : 0.86f) * VolumeScale;
        const float SwingPitch = (bHeavyThrust ? 0.88f : FMath::FRandRange(0.96f, 1.04f)) * PitchScale;
        UGameplayStatics::PlaySoundAtLocation(this, SwordSwingSound, SoundLoc, SwingVol, SwingPitch, 0.f, Atten);
    }
}

void ABlueCrystalKnight::MulticastSwordHitAudio_Implementation(FVector_NetQuantize Pos, bool bHeavy)
{
    if (GetNetMode() == NM_DedicatedServer || !SwordHitSound) return;
    const float Vol = bHeavy ? 1.08f : 0.96f;
    const float Pitch = bHeavy ? FMath::FRandRange(0.86f, 0.94f) : FMath::FRandRange(0.94f, 1.03f);
    UGameplayStatics::PlaySoundAtLocation(this, SwordHitSound, FVector(Pos), Vol, Pitch, 0.f, GetSwordAttenuation());
}

void ABlueCrystalKnight::ClearWhirlwindTrailsLocal()
{
    if (SwordTrail) SwordTrail->Clear();
    if (WhirlwindOuterTrail) WhirlwindOuterTrail->Clear();
    bHadWhirlwindTrailSample = false;
}

void ABlueCrystalKnight::ApplyPhase2VisualSever()
{
    if (bLeftArmSeveredVisual) return;
    bLeftArmSeveredVisual = true;
    if (auto* M = GetMesh())
    {
        // Cleanly strip the ENTIRE left arm right from under the left crystal pauldron:
        // hide `upperarm_l` AND EVERY SINGLE descendant bone on metahuman_base_skel (upperarm_twist*,
        // upperarm_bicep*, lowerarm_l, lowerarm_twist*, wrist*, hand_l & all 5 fingers).
        // SK_BlueCrystalKnight strictly partitions Left Pauldron -> clavicle_l (0% upperarm_l+ weight)
        // and Entire Left Arm -> upperarm_l+ (100% upperarm_l+ weight) so ZERO stump or stray tris remain!
        if (const USkeletalMesh* SK = M->GetSkeletalMeshAsset())
        {
            const FReferenceSkeleton& Ref = SK->GetRefSkeleton();
            const int32 UpperArmIdx = Ref.FindBoneIndex(TEXT("upperarm_l"));
            if (UpperArmIdx != INDEX_NONE)
            {
                for (int32 BoneIdx = UpperArmIdx; BoneIdx < Ref.GetNum(); ++BoneIdx)
                {
                    int32 P = BoneIdx;
                    while (P != INDEX_NONE)
                    {
                        if (P == UpperArmIdx)
                        {
                            M->HideBoneByName(Ref.GetBoneName(BoneIdx), PBO_None);
                            break;
                        }
                        P = Ref.GetParentIndex(P);
                    }
                }
            }
        }
        else
        {
            M->HideBoneByName(TEXT("upperarm_l"), PBO_None);
            M->HideBoneByName(TEXT("lowerarm_l"), PBO_None);
            M->HideBoneByName(TEXT("hand_l"), PBO_None);
        }
        if (GetNetMode() != NM_DedicatedServer)
        {
            if (!HiddenMaskMaterial)
            {
                HiddenMaskMaterial = LoadObject<UMaterialInterface>(nullptr, BlueCrystalKnightAssets::HiddenMaskMatPath);
            }
            if (HiddenMaskMaterial)
            {
                const int32 ArmCrystalIdx = M->GetMaterialIndex(TEXT("Anna_LeftArmCrystal"));
                if (ArmCrystalIdx != INDEX_NONE) M->SetMaterial(ArmCrystalIdx, HiddenMaskMaterial);
                const int32 ArmRockIdx = M->GetMaterialIndex(TEXT("Anna_LeftArmHostRock"));
                if (ArmRockIdx != INDEX_NONE) M->SetMaterial(ArmRockIdx, HiddenMaskMaterial);
            }
        }
    }
    if (LeftArmStumpMesh)
    {
        LeftArmStumpMesh->SetVisibility(false, true);
    }
}

void ABlueCrystalKnight::SpawnSeveredLeftHandServer()
{
    if (!HasAuthority() || SpawnedLeftHand.IsValid()) return;
    UWorld* World = GetWorld();
    if (!World) return;
    // Launch directly from Anna's raised throwing right hand (`hand_r`) on a dramatic upward-forward sky arc!
    const FVector ReleaseWorld = (GetMesh() && GetMesh()->DoesSocketExist(TEXT("hand_r")))
        ? GetMesh()->GetSocketLocation(TEXT("hand_r"))
        : (GetActorLocation() + GetActorForwardVector() * 55.f + FVector(0.f, 0.f, 102.f));
    const FVector SpawnLoc = ReleaseWorld + GetActorForwardVector() * 18.f + FVector(0.f, 0.f, 15.f);
    const FRotator LaunchRot = GetActorRotation() + FRotator(42.f, 0.f, -20.f);
    FActorSpawnParameters Params;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
    if (auto* Hand = World->SpawnActor<ABlueCrystalSeveredHand>(SpawnLoc, LaunchRot, Params))
    {
        Hand->InitializeFromKnight(this, CombatTarget.Get());
        const FVector TossVel = GetActorForwardVector() * 260.f + GetActorRightVector() * -50.f + FVector(0.f, 0.f, 380.f);
        Hand->LaunchFromSkyThrow(TossVel, 0.72f);
        SpawnedLeftHand = Hand;
    }
}

void ABlueCrystalKnight::TriggerPhase2ArmRipImmediate()
{
    if (IsDead() || State == EBlueCrystalKnightState::Phase2ArmRip) return;
    StartSkill(EBlueCrystalKnightState::Phase2ArmRip);
}

void ABlueCrystalKnight::TriggerGreatWhirlwindImmediate()
{
    if (IsDead() || State == EBlueCrystalKnightState::GreatWhirlwind) return;
    StartSkill(EBlueCrystalKnightState::GreatWhirlwind);
}

void ABlueCrystalKnight::TickShieldRegeneration(float DeltaSeconds)
{
    if (!HasAuthority() || IsDead()) return;
    TimeSinceLastDamaged += DeltaSeconds;
    if (ShieldBreakCooldownRemaining > 0.f)
    {
        ShieldBreakCooldownRemaining = FMath::Max(0.f, ShieldBreakCooldownRemaining - DeltaSeconds);
        return;
    }
    // Natural regeneration after non-damaged window
    if (CurrentShield < MaxShield && TimeSinceLastDamaged >= ShieldRegenDelay)
    {
        CurrentShield = FMath::Min(MaxShield, CurrentShield + ShieldRegenPerSecond * DeltaSeconds);
    }
}

void ABlueCrystalKnight::FacePointSmooth(const FVector& WorldTarget, float DeltaSeconds, float MaxYawDegPerSec)
{
    const FVector ToTarget = (WorldTarget - GetActorLocation()).GetSafeNormal2D();
    if (ToTarget.IsNearlyZero()) return;
    const float TargetYaw = ToTarget.Rotation().Yaw;
    const float CurYaw = GetActorRotation().Yaw;
    const float DeltaYaw = FMath::FindDeltaAngleDegrees(CurYaw, TargetYaw);
    const float Step = FMath::Clamp(DeltaYaw, -MaxYawDegPerSec * DeltaSeconds, MaxYawDegPerSec * DeltaSeconds);
    SetActorRotation(FRotator(0.f, CurYaw + Step, 0.f));
}

void ABlueCrystalKnight::FaceTargetSmooth(float DeltaSeconds, float MaxYawDegPerSec)
{
    const APawn* Target = CombatTarget.Get();
    if (!Target) return;
    FacePointSmooth(Target->GetActorLocation(), DeltaSeconds, MaxYawDegPerSec);
}

void ABlueCrystalKnight::TickActiveSkill(float DeltaSeconds)
{
    ActionElapsed += DeltaSeconds;

    switch (State)
    {
    case EBlueCrystalKnightState::BasicSlash:
    {
        // Single greatsword strike (NO combo chain!) matching Miner combat reach standard scaled for
        // Anna's 1.12x stature + 140 cm Highland Greatsword: lead tracking + swept step-in + 0.20s active arc!
        if (ActionElapsed < 0.36f && CombatTarget.IsValid())
        {
            const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(
                this, CombatTarget.Get(), FMath::Max(0.06f, 0.44f - ActionElapsed), 220.f, 0.86f);
            FacePointSmooth(LeadPt, DeltaSeconds, 480.f);
        }
        // Smoothstep forward commitment step-in during downswing windup (0.16..0.44s, <= 90 cm, wall-swept)
        // mirroring AHammerMinerZombie so backpedaling players cannot passively kite out of greatsword reach!
        MonsterMeleeSpacing::Beat(this, CombatTarget.Get(), ActionElapsed-DeltaSeconds, ActionElapsed, .44f, MonsterMeleeSpacing::EStep::Assist);
        if (HasAuthority() && ActionElapsed >= 0.16f && ActionElapsed <= 0.44f)
        {
            if (!bBasicSlashLungeLocked)
            {
                bBasicSlashLungeLocked = true;
                BasicSlashLungeAppliedCM = 0.f;
                BasicSlashLungeTargetCM = 0.f;
                BasicSlashLungeDir = GetActorForwardVector().GetSafeNormal2D();
                if (const APawn* Target = CombatTarget.Get())
                {
                    const FVector Pred = MonsterSpellAim::PredictTargetPosition(this, Target, 0.28f, 220.f, 0.86f);
                    const FVector ToPred = Pred - GetActorLocation();
                    const float Dist2D = ToPred.Size2D();
                    if (Dist2D > 195.f)
                    {
                        BasicSlashLungeDir = ToPred.GetSafeNormal2D();
                        BasicSlashLungeTargetCM = FMath::Clamp(Dist2D - 180.f, 0.f, 112.f);
                    }
                }
            }
            if (BasicSlashLungeTargetCM > 1.f && !BasicSlashLungeDir.IsNearlyZero())
            {
                const float Alpha = FMath::Clamp((ActionElapsed - 0.16f) / 0.28f, 0.f, 1.f);
                const float Smooth = Alpha * Alpha * (3.f - 2.f * Alpha);
                const float Desired = BasicSlashLungeTargetCM * Smooth;
                const float Step = Desired - BasicSlashLungeAppliedCM;
                if (Step > 0.25f)
                {
                    float ClampedStep = Step;
                    if (GetWorld())
                    {
                        if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                        {
                            ClampedStep = ContactSub->ClampMeleeLungeDelta(this, CombatTarget.Get(), BasicSlashLungeDir, Step, 14.f);
                        }
                    }
                    if (ClampedStep > 0.1f)
                    {
                        FHitResult SweepHit;
                        AddActorWorldOffset(BasicSlashLungeDir * ClampedStep, true, &SweepHit);
                    }
                    BasicSlashLungeAppliedCM = Desired;
                }
            }
        }
        // Continuous active greatsword blade-arc contact window (0.36..0.56s, 390 cm reach, 92 deg half-angle)
        if (HasAuthority() && ActionElapsed >= 0.36f && ActionElapsed <= 0.56f)
        {
            bSkillImpactFired = true;
            PerformSwordArcSweep(BasicSlashHitReach, 92.f, 1.0f, false, false);
        }
        const float Dur = BasicSlashClip ? FMath::Clamp(BasicSlashClip->GetPlayLength() * 0.92f, 0.85f, 1.35f) : 1.05f;
        if (HasAuthority() && ActionElapsed >= Dur)
        {
            State = EBlueCrystalKnightState::Idle;
            UpdateMovementSpeed();
            ForceNetUpdate();
        }
        break;
    }

    case EBlueCrystalKnightState::JudgmentCharge:
    {
        // Skill 2 (裁决重击): CAN move while charging, strictly WALK speed only, steering onto predicted intercept!
        // Highland Gale Oath (+20% charge speed) + Claymore base trait (+25%) -> crisp ~0.88s charge!
        const float EffectiveCharge = JudgmentChargeSeconds / 1.20f;
        if (CombatTarget.IsValid())
        {
            const float Remain = FMath::Max(0.05f, EffectiveCharge - ActionElapsed);
            const FVector LeadPt = MonsterSpellAim::InterceptPoint2D(
                this, CombatTarget.Get(), GetActorLocation(), JudgmentLungeSpeed, Remain + 0.14f, 1150.f, 460.f, 0.85f);
            FacePointSmooth(LeadPt, DeltaSeconds, 360.f);
            if (HasAuthority())
            {
                const FVector ToLead = (LeadPt - GetActorLocation()).GetSafeNormal2D();
                if (!ToLead.IsNearlyZero() && FVector::Dist2D(GetActorLocation(), CombatTarget->GetActorLocation()) > 300.f)
                {
                    UMonsterCharacterMovementComponent::GuardTravel(this, .16f);
                    AddMovementInput(ToLead, 1.0f);
                }
            }
        }
        if (HasAuthority() && !bOathChimeFired && ActionElapsed >= EffectiveCharge * 0.82f)
        {
            bOathChimeFired = true;
            MulticastOathChime(false, GetActorLocation() + FVector(0, 0, 80.f));
        }
        if (HasAuthority() && ActionElapsed >= EffectiveCharge)
        {
            // A transformation or kill can occur between wind-up and thrust.
            // Don't launch the ally into the last position of a vanished target.
            if (bPlayerAlly)
            {
                auto* Boss = Cast<AMagicCrystalConstructBoss>(AllyBossTarget.Get());
                if (!IsValid(Boss) || Boss->IsDead() || CombatTarget.Get() != Boss ||
                    Boss->Phase == ECrystalConstructPhase::PhaseTransition)
                {
                    State = EBlueCrystalKnightState::Idle;
                    ActionElapsed = 0.f;
                    UpdateMovementSpeed();
                    ForceNetUpdate();
                    break;
                }
            }
            StartSkill(EBlueCrystalKnightState::JudgmentThrust);
        }
        break;
    }

    case EBlueCrystalKnightState::JudgmentThrust:
    {
        // Explosive 1.5x extended forward lunge (~762 cm = 7.6 m!) along predicted target intercept!
        if (ActionElapsed < 0.12f && CombatTarget.IsValid())
        {
            const FVector Intercept = MonsterSpellAim::InterceptPoint2D(
                this, CombatTarget.Get(), GetActorLocation(), JudgmentLungeSpeed, FMath::Max(0.f, 0.12f - ActionElapsed), 960.f, 460.f, 0.85f);
            FacePointSmooth(Intercept, DeltaSeconds, 620.f);
            const FVector ToIntercept = (Intercept - GetActorLocation()).GetSafeNormal2D();
            if (!ToIntercept.IsNearlyZero())
            {
                JudgmentLungeDir = ToIntercept;
            }
        }
        if (HasAuthority() && !bJudgmentLungeBlocked && ActionElapsed >= 0.10f && ActionElapsed <= 0.48f)
        {
            const float LungeAlpha = FMath::Sin(FMath::Clamp((ActionElapsed - 0.10f) / 0.38f, 0.f, 1.f) * PI);
            const FVector LungeAxis = JudgmentLungeDir.IsNearlyZero() ? GetActorForwardVector().GetSafeNormal2D() : JudgmentLungeDir;
            float StepDist = JudgmentLungeSpeed * (0.45f + 0.85f * LungeAlpha) * DeltaSeconds;
            if (GetWorld())
            {
                if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                {
                    StepDist = ContactSub->ClampMeleeLungeDelta(this, CombatTarget.Get(), LungeAxis, StepDist, 16.f);
                }
            }
            if (StepDist > 0.05f)
            {
                FHitResult LungeHit;
                AddActorWorldOffset(LungeAxis * StepDist, true, &LungeHit);
                if (LungeHit.bBlockingHit && LungeHit.ImpactNormal.Z < 0.65f)
                {
                    AActor* Blocker = LungeHit.GetActor();
                    if (!Blocker || (!Blocker->IsA<APawn>() && !Blocker->IsA<AFPSIceWall>()))
                    {
                        bJudgmentLungeBlocked = true;
                    }
                }
            }
        }
        if (HasAuthority() && !bJudgmentLungeBlocked && ActionElapsed >= 0.14f && ActionElapsed <= 0.56f)
        {
            // Ridge Piercer +25% + Long Grip +10% extended piercing thrust corridor (scaled +25% to 490 cm / 54 deg)!
            PerformSwordArcSweep(490.f, 54.f, 1.45f, true, false);
        }
        if (HasAuthority() && ActionElapsed >= 1.15f)
        {
            State = EBlueCrystalKnightState::Idle;
            UpdateMovementSpeed();
            ForceNetUpdate();
        }
        break;
    }

    case EBlueCrystalKnightState::CrystalVolley:
    {
        // Skill 3 (魔晶锥): Player spell-cast gather (0..0.92s synced with S_Anna_CrystalVolleyCast climax!) -> release (0.92..1.52s)
        if (ActionElapsed < 0.95f && CombatTarget.IsValid())
        {
            const float LeadSec = FMath::Max(0.25f, (0.92f - ActionElapsed) + 0.45f);
            const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, CombatTarget.Get(), LeadSec, 380.f, 0.82f);
            FacePointSmooth(LeadPt, DeltaSeconds, 420.f);
        }
        if (HasAuthority() && ActionElapsed >= 1.54f)
        {
            State = EBlueCrystalKnightState::Idle;
            UpdateMovementSpeed();
            ForceNetUpdate();
        }
        break;
    }

    case EBlueCrystalKnightState::GreatWhirlwind:
    {
        // Skill 5 (大旋风): Start (0..0.34s) -> 720° Spin Loop (0.34..1.44s) -> End (1.44..1.90s)
        if (ActionElapsed < 0.34f)
        {
            if (CombatTarget.IsValid())
            {
                const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, CombatTarget.Get(), 0.34f, 200.f, 0.80f);
                FacePointSmooth(LeadPt, DeltaSeconds, 440.f);
            }
            WhirlwindBaseYaw = GetActorRotation().Yaw;
        }
        else if (ActionElapsed <= 1.44f)
        {
            const float SpinT = FMath::Clamp((ActionElapsed - 0.34f) / 1.10f, 0.f, 1.f);
            SetActorRotation(FRotator(0.f, WhirlwindBaseYaw + SpinT * 720.f, 0.f));

            // Advance menacingly along predicted target trajectory during spin to cut off strafing players!
            if (HasAuthority() && CombatTarget.IsValid())
            {
                const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, CombatTarget.Get(), 0.36f, 240.f, 0.82f);
                const FVector Dir = (LeadPt - GetActorLocation()).GetSafeNormal2D();
                if (!Dir.IsNearlyZero() && FVector::Dist2D(GetActorLocation(), LeadPt) > 110.f)
                {
                    float SpinStep = 295.f * (bPhase2 ? Phase2SpeedMultiplier : 1.f) * DeltaSeconds;
                    if (GetWorld())
                    {
                        if (const auto* ContactSub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                        {
                            SpinStep = ContactSub->ClampMeleeLungeDelta(this, CombatTarget.Get(), Dir, SpinStep, 16.f);
                        }
                    }
                    if (SpinStep > 0.05f)
                    {
                        AddActorWorldOffset(Dir * SpinStep, true);
                    }
                }
            }
            // Two full 360° AoE sweep checks (at 1st revolution & 2nd revolution) — both apply 2.0s Knockdown + Knockback!
            if (HasAuthority() && !bSkillImpactFired && ActionElapsed >= 0.56f)
            {
                bSkillImpactFired = true;
                PerformSwordArcSweep(WhirlwindRadius, 180.f, 0.92f, false, true);
            }
            if (HasAuthority() && !bSkillSecondImpactFired && ActionElapsed >= 1.08f)
            {
                bSkillSecondImpactFired = true;
                ActiveSkillHitActors.Reset();
                PerformSwordArcSweep(WhirlwindRadius, 180.f, 0.92f, false, true);
            }
        }
        if (HasAuthority() && ActionElapsed >= 1.92f)
        {
            State = EBlueCrystalKnightState::Idle;
            UpdateMovementSpeed();
            ForceNetUpdate();
        }
        break;
    }

    case EBlueCrystalKnightState::Phase2ArmRip:
    {
        // Skill 6 (50% HP Phase 2 — Colab #2 + Sky-Throw + Weighty Sword Pull-Up, 5.00s @ 60fps):
        //   Entire 5.00s transformation grants -90% incoming damage & full debuff/status/CC immunity!
        //   0.85s: Plunge & plant 6-mod greatsword vertically into stone floor (0.01 cm seam)
        //   2.15s: Violently rip off corrupted left arm -> show LeftArmStump + clutch CarriedSeveredArm in right hand!
        //   2.95s: Explosive overhead SKY-THROW -> hide CarriedSeveredArm + launch ABlueCrystalSeveredHand skyward!
        //   3.72s: Deep crouch & re-grab planted greatsword hilt seamlessly (0.00 cm seam!)
        //   4.12s: Heavy vertical draw rips blade tip clear of stone floor -> sparks & metallic unsheathing FX!
        //   5.00s: 1H flourish settles into Phase 2 stance (+25% ATK, +15% MoveSpeed) & releases transition immunity!
        if (auto* Move = GetCharacterMovement()) Move->StopMovementImmediately();
        if (ActionElapsed >= 0.85f && ActionElapsed < 3.72f && !bSwordPlanted)
        {
            PlantSwordInGround(true);
        }
        if (!bSkillImpactFired && ActionElapsed >= 2.15f)
        {
            bSkillImpactFired = true;
            ApplyPhase2VisualSever();
            if (CarriedSeveredArmMesh && GetNetMode() != NM_DedicatedServer)
            {
                CarriedSeveredArmMesh->SetVisibility(true, true);
            }
            if (HasAuthority())
            {
                const FVector TearPos = (GetMesh() && GetMesh()->DoesSocketExist(TEXT("upperarm_l")))
                    ? GetMesh()->GetSocketLocation(TEXT("upperarm_l"))
                    : (GetActorLocation() + FVector(0.f, 0.f, 65.f));
                MulticastPhase2ArmRipFX(TearPos);
                ForceNetUpdate();
            }
        }
        if (!bArmThrowLaunched && ActionElapsed >= 2.95f)
        {
            bArmThrowLaunched = true;
            if (CarriedSeveredArmMesh)
            {
                CarriedSeveredArmMesh->SetVisibility(false, true);
            }
            if (HasAuthority())
            {
                bPhase2 = true;
                SpawnSeveredLeftHandServer();
                const FVector ReleasePos = (GetMesh() && GetMesh()->DoesSocketExist(TEXT("hand_r")))
                    ? GetMesh()->GetSocketLocation(TEXT("hand_r"))
                    : (GetActorLocation() + GetActorForwardVector() * 44.f + FVector(0.f, 0.f, 82.f));
                const FVector TossDir = (GetActorForwardVector() * 0.56f + FVector(0.f, 0.f, 0.83f)).GetSafeNormal();
                MulticastArmThrowReleaseFX(ReleasePos, TossDir);
                ForceNetUpdate();
            }
        }
        if (ActionElapsed >= 3.72f && bSwordPlanted)
        {
            PlantSwordInGround(false);
        }
        if (!bSwordPullOutFXFired && ActionElapsed >= 4.12f)
        {
            bSwordPullOutFXFired = true;
            if (HasAuthority())
            {
                const FVector FloorPullPos = GetActorLocation() + GetActorForwardVector() * 57.5f - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - 15.f);
                MulticastSwordPullOutFX(FloorPullPos);
            }
        }
        if (HasAuthority() && ActionElapsed >= 5.00f)
        {
            SetPhase2TransitionImmunity(false);
            State = EBlueCrystalKnightState::Idle;
            UpdateMovementSpeed();
            ForceNetUpdate();
        }
        break;
    }

    case EBlueCrystalKnightState::HitReaction:
    {
        HitReactionRemaining -= DeltaSeconds;
        if (HasAuthority() && HitReactionRemaining <= 0.f)
        {
            const auto* Status = FindComponentByClass<UCombatStatusFormula>();
            if ((Combat && Combat->StunSecondsRemaining() > 0.f) ||
                (Status && (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()))) break;
            State = EBlueCrystalKnightState::Idle;
            if (Combat) Combat->FinishReaction();
            UpdateMovementSpeed();
            ForceNetUpdate();
        }
        break;
    }

    default:
        break;
    }
}

void ABlueCrystalKnight::TickPresentation(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer || State == EBlueCrystalKnightState::Dead) return;
    auto* Anim = GetMesh() ? Cast<UBlueCrystalKnightAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr;
    if (!Anim) return;

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
    if (State != LastPresentedState)
    {
        bLocalSwingAudioPlayed = false;
        bLocalSecondSwingAudioPlayed = false;
        if (State == EBlueCrystalKnightState::JudgmentCharge)
        {
            OathChargeStartLocal = Now;
        }
        else if (State == EBlueCrystalKnightState::JudgmentThrust)
        {
            OathReleaseLocal = Now;
        }
        LastPresentedState = State;
    }

    // Client-local synced player Two-Handed Greatsword swing audio (zero extra RPCs, zero dedicated-server cost!)
    if (State == EBlueCrystalKnightState::BasicSlash && !bLocalSwingAudioPlayed && ActionElapsed >= 0.30f)
    {
        bLocalSwingAudioPlayed = true;
        PlayPlayerGreatswordSwingAudioLocal(false, 1.0f, 1.0f);
    }
    else if (State == EBlueCrystalKnightState::JudgmentThrust && !bLocalSwingAudioPlayed && ActionElapsed >= 0.08f)
    {
        bLocalSwingAudioPlayed = true;
        PlayPlayerGreatswordSwingAudioLocal(true, 1.08f, 0.96f);
    }
    else if (State == EBlueCrystalKnightState::GreatWhirlwind)
    {
        if (!bLocalSwingAudioPlayed && ActionElapsed >= 0.42f)
        {
            bLocalSwingAudioPlayed = true;
            PlayPlayerGreatswordSwingAudioLocal(true, 0.96f, 0.94f);
        }
        if (!bLocalSecondSwingAudioPlayed && ActionElapsed >= 0.98f)
        {
            bLocalSecondSwingAudioPlayed = true;
            PlayPlayerGreatswordSwingAudioLocal(false, 0.90f, 1.08f);
        }
    }

    // Measure ACTUAL horizontal ground displacement so collision/turn stalls NEVER cause in-place moonwalking!
    const FVector CurLoc = GetActorLocation();
    float ActualDispSpeed2D = 0.f;
    if (bHasPrevTickLocation && DeltaSeconds > 1e-4f)
    {
        ActualDispSpeed2D = FVector::Dist2D(CurLoc, PrevTickLocation) / DeltaSeconds;
    }
    PrevTickLocation = CurLoc;
    bHasPrevTickLocation = true;

    const float VelSpeed2D = GetVelocity().Size2D();
    const float MeasuredSpeed2D = FMath::Min(VelSpeed2D, ActualDispSpeed2D * 1.15f);
    SmoothedGroundSpeed = FMath::FInterpTo(SmoothedGroundSpeed, MeasuredSpeed2D, DeltaSeconds, 12.f);

    const float PhaseMult = bPhase2 ? Phase2SpeedMultiplier : 1.f;
    const float EffWalkSpeed = WalkSpeed * PhaseMult;
    const float EffSprintSpeed = SprintSpeed * PhaseMult;

    const bool bAllowLocomotion = !IsBusy() || State == EBlueCrystalKnightState::JudgmentCharge;
    const float TargetMoveAlpha = bAllowLocomotion
        ? FMath::Clamp((SmoothedGroundSpeed - 18.f) / 135.f, 0.f, 1.f)
        : 0.f;
    const float TargetSprintAlpha = (bAllowLocomotion && State != EBlueCrystalKnightState::JudgmentCharge)
        ? FMath::Clamp((SmoothedGroundSpeed - EffWalkSpeed * 1.04f) / FMath::Max(60.f, EffSprintSpeed - EffWalkSpeed * 1.04f), 0.f, 1.f)
        : 0.f;

    SmoothedMoveAlpha = FMath::FInterpTo(SmoothedMoveAlpha, TargetMoveAlpha, DeltaSeconds, 10.f);
    SmoothedSprintAlpha = FMath::FInterpTo(SmoothedSprintAlpha, TargetSprintAlpha, DeltaSeconds, 7.5f);

    // Phase-locked stride clock modulo 6.0 cycles (= LCM of 2-cycle Walk & 3-cycle Jog clips!),
    // scaled 1.25x to match Anna's 1.40x leg length -> exact 1:1 ground travel with ZERO foot skating!
    const float StrideDistPerCycle = FMath::Lerp(165.f, 400.f, SmoothedSprintAlpha);
    if (SmoothedMoveAlpha > 0.01f && StrideDistPerCycle > 1.f)
    {
        StridePhase = FMath::Fmod(StridePhase + (SmoothedGroundSpeed * DeltaSeconds) / StrideDistPerCycle, 6.0f);
    }

    const float IdleLen = IdleClip ? FMath::Max(0.1f, IdleClip->GetPlayLength()) : 1.3333f;
    const float WalkLen = WalkClip ? FMath::Max(0.1f, WalkClip->GetPlayLength()) : 1.5000f;
    const float SprintLen = SprintClip ? FMath::Max(0.1f, SprintClip->GetPlayLength()) : 1.7667f;
    const float IdleT = FMath::Fmod(float(Now), IdleLen);
    const float WalkT = (FMath::Fmod(StridePhase, 2.0f) / 2.0f) * WalkLen;
    // +0.067 cycle phase offset aligns Jog's left/right footfall peaks 1:1 with Walk during cross-blend!
    const float SprintT = (FMath::Fmod(StridePhase + 0.067f, 3.0f) / 3.0f) * SprintLen;

    EBlueCrystalKnightAnimState AnimState = EBlueCrystalKnightAnimState::Idle;
    UAnimSequence* Primary = IdleClip.Get();
    float PrimaryT = IdleT;
    float UpperWeight = 0.f;
    float BlendSec = 0.22f;

    switch (State)
    {
    case EBlueCrystalKnightState::BasicSlash:
        AnimState = EBlueCrystalKnightAnimState::BasicSlash;
        Primary = BasicSlashClip.Get();
        PrimaryT = ActionElapsed;
        BlendSec = 0.16f;
        break;
    case EBlueCrystalKnightState::JudgmentCharge:
    {
        AnimState = EBlueCrystalKnightAnimState::JudgmentCharge;
        Primary = JudgmentThrustClip.Get();
        // Smoothly map entire JudgmentCharge duration onto clip [0 .. 24.074%] (exact seam frame 26 @ 0.433s!)
        const float EffectiveCharge = FMath::Max(0.25f, JudgmentChargeSeconds / 1.20f);
        const float ChargeFrac = FMath::Clamp(ActionElapsed / EffectiveCharge, 0.f, 1.f);
        PrimaryT = Primary ? (ChargeFrac * Primary->GetPlayLength() * 0.24074f) : 0.f;
        UpperWeight = 1.0f;
        BlendSec = 0.18f;
        break;
    }
    case EBlueCrystalKnightState::JudgmentThrust:
    {
        AnimState = EBlueCrystalKnightAnimState::JudgmentThrust;
        Primary = JudgmentThrustClip.Get();
        // Starts at exact charge seam (24.074% = 0.433s), hits full pierce @ 0.18s (f=39), finishes cleanly @ 1.15s (f=108)!
        PrimaryT = Primary ? FMath::Min(Primary->GetPlayLength(), Primary->GetPlayLength() * 0.24074f + ActionElapsed * 1.189f) : ActionElapsed;
        BlendSec = 0.06f;
        break;
    }
    case EBlueCrystalKnightState::CrystalVolley:
        AnimState = EBlueCrystalKnightAnimState::CrystalVolley;
        if (ActionElapsed < 0.92f)
        {
            Primary = SpellGatherClip.Get();
            PrimaryT = Primary ? FMath::Min(ActionElapsed, Primary->GetPlayLength()) : ActionElapsed;
        }
        else
        {
            Primary = SpellReleaseClip.Get();
            PrimaryT = ActionElapsed - 0.92f;
        }
        BlendSec = 0.20f;
        break;
    case EBlueCrystalKnightState::GreatWhirlwind:
        AnimState = EBlueCrystalKnightAnimState::Whirlwind;
        if (ActionElapsed < 0.34f)
        {
            Primary = WhirlwindStartClip.Get();
            PrimaryT = ActionElapsed;
        }
        else if (ActionElapsed <= 1.44f)
        {
            Primary = WhirlwindLoopClip.Get();
            PrimaryT = Primary ? FMath::Fmod(ActionElapsed - 0.34f, FMath::Max(0.1f, Primary->GetPlayLength())) : 0.f;
        }
        else
        {
            Primary = WhirlwindEndClip.Get();
            PrimaryT = ActionElapsed - 1.44f;
        }
        BlendSec = 0.14f;
        break;
    case EBlueCrystalKnightState::Phase2ArmRip:
        AnimState = EBlueCrystalKnightAnimState::Phase2ArmRip;
        Primary = Phase2ArmRipClip.Get();
        PrimaryT = ActionElapsed;
        BlendSec = 0.20f;
        break;
    case EBlueCrystalKnightState::HitReaction:
        AnimState = EBlueCrystalKnightAnimState::Hit;
        Primary = HitClip.Get();
        PrimaryT = ActionElapsed;
        BlendSec = 0.10f;
        break;
    case EBlueCrystalKnightState::KneelSurrender:
        AnimState = EBlueCrystalKnightAnimState::Kneel;
        Primary = IdleClip.Get();
        PrimaryT = IdleT;
        UpperWeight = 0.f;
        BlendSec = 0.24f;
        break;
    default:
        if (SmoothedMoveAlpha > 0.04f)
        {
            AnimState = (SmoothedSprintAlpha >= 0.45f) ? EBlueCrystalKnightAnimState::Sprint : EBlueCrystalKnightAnimState::Walk;
            Primary = IdleClip.Get();
            PrimaryT = IdleT;
            UpperWeight = 0.92f * SmoothedMoveAlpha; // Smoothly fades in greatsword upper-body carry with stride!
        }
        else
        {
            AnimState = EBlueCrystalKnightAnimState::Idle;
            Primary = IdleClip.Get();
            PrimaryT = IdleT;
            UpperWeight = 0.f;
        }
        BlendSec = 0.22f;
        break;
    }

    Anim->SetAnimInputs(
        AnimState, Primary, PrimaryT,
        IdleClip.Get(), IdleT,
        WalkClip.Get(), WalkT,
        SprintClip.Get(), SprintT,
        SmoothedMoveAlpha, SmoothedSprintAlpha,
        UpperWeight, bPhase2, BlendSec,
        (State == EBlueCrystalKnightState::KneelSurrender) ? ActionElapsed : 0.f);

    if (CarriedSeveredArmMesh)
    {
        const bool bShowCarriedArm = (State == EBlueCrystalKnightState::Phase2ArmRip && ActionElapsed >= 2.15f && ActionElapsed < 2.95f);
        if (CarriedSeveredArmMesh->IsVisible() != bShowCarriedArm)
        {
            CarriedSeveredArmMesh->SetVisibility(bShowCarriedArm, true);
        }
    }

    const bool bHasSwordMesh = (SwordBladeMesh && SwordBladeMesh->GetStaticMesh() != nullptr);
    const FTransform BladeX = bHasSwordMesh ? SwordBladeMesh->GetComponentTransform() : GetActorTransform();
    const FVector BladeBase = BladeX.TransformPosition(FVector(0.f, 0.f, 12.f));
    const FVector BladeTip = BladeX.TransformPosition(FVector(0.f, 0.f, 108.f));

    // Restored & Elevated Dual-Layer Golden Whirlwind Sword-Qi Vortex expanded 1:1 to WhirlwindRadius (455 cm)!
    //   Layer 1 (SwordTrail / M_BeiweiSwordTrail): blazing golden core slash hugging & extending the greatsword (~92..355 cm)
    //   Layer 2 (WhirlwindOuterTrail / M_OathJudgmentWake): sweeping golden crescent wave reaching full WhirlwindRadius (455 cm)
    if (bHasSwordMesh && (SwordTrail || WhirlwindOuterTrail))
    {
        const bool bEmitWhirlwindTrail = (State == EBlueCrystalKnightState::GreatWhirlwind && ActionElapsed >= 0.32f && ActionElapsed <= 1.48f);
        if (bEmitWhirlwindTrail)
        {
            const FVector Center = GetActorLocation();
            FVector BladeDir2D = (BladeTip - Center).GetSafeNormal2D();
            if (BladeDir2D.IsNearlyZero()) BladeDir2D = GetActorForwardVector().GetSafeNormal2D();
            const float CurYawDeg = FMath::RadiansToDegrees(FMath::Atan2(BladeDir2D.Y, BladeDir2D.X));
            const float SlashZ = FMath::Lerp(BladeBase.Z, BladeTip.Z, 0.55f);
            // Smooth swell from blade tip out to full 455 cm AoE perimeter over 0.32..0.44s, graceful taper 1.36..1.48s
            const float SwellIn = FMath::SmoothStep(0.32f, 0.44f, ActionElapsed);
            const float TaperOut = 1.f - 0.18f * FMath::SmoothStep(1.36f, 1.48f, ActionElapsed);
            const float ExpandAlpha = SwellIn * TaperOut;

            const float InnerR0 = 100.f;
            const float InnerR1 = FMath::Lerp(255.f, WhirlwindRadius, ExpandAlpha);
            const float OuterR0 = FMath::Lerp(195.f, WhirlwindRadius * 0.66f, ExpandAlpha);
            const float OuterR1 = FMath::Lerp(275.f, WhirlwindRadius * 1.02f, ExpandAlpha);

            auto EmitGoldenVortexSlice = [&](const FVector& SliceCenter, float YawDeg, float SliceZ, double Age)
            {
                const float Rad = FMath::DegreesToRadians(YawDeg);
                const FVector Radial(FMath::Cos(Rad), FMath::Sin(Rad), 0.f);
                if (SwordTrail)
                {
                    const FVector CoreBase = FVector(SliceCenter.X, SliceCenter.Y, SliceZ - 10.f) + Radial * InnerR0;
                    const FVector CoreTip  = FVector(SliceCenter.X, SliceCenter.Y, SliceZ +  6.f) + Radial * InnerR1;
                    SwordTrail->Feed(CoreBase, CoreTip, true, ESwordTrailPalette::Gold, Age);
                }
                if (WhirlwindOuterTrail)
                {
                    const FVector WaveBase = FVector(SliceCenter.X, SliceCenter.Y, SliceZ +  2.f) + Radial * OuterR0;
                    const FVector WaveTip  = FVector(SliceCenter.X, SliceCenter.Y, SliceZ + 22.f) + Radial * OuterR1;
                    WhirlwindOuterTrail->Feed(WaveBase, WaveTip, true, ESwordTrailPalette::Gold, Age);
                }
            };

            const double DtSample = Now - PrevWhirlwindSampleTime;
            if (bHadWhirlwindTrailSample && DtSample > 0.0005 && DtSample < 0.20)
            {
                const float DeltaYaw = FMath::FindDeltaAngleDegrees(PrevWhirlwindSpinYaw, CurYawDeg);
                // Silky circular sub-stepping (<= 4.5 deg per slice, up to 8 steps -> 80 smooth arcs/revolution, zero polygon facets!)
                const int32 SubSteps = FMath::Clamp(FMath::CeilToInt(FMath::Abs(DeltaYaw) / 4.5f), 1, 8);
                for (int32 S = 1; S <= SubSteps; ++S)
                {
                    const float Frac = float(S) / float(SubSteps);
                    const float StepYaw = PrevWhirlwindSpinYaw + DeltaYaw * Frac;
                    const FVector StepCenter = FMath::Lerp(PrevWhirlwindCenter, Center, Frac);
                    const float StepZ = FMath::Lerp(PrevWhirlwindBladeZ, SlashZ, Frac);
                    const double Age = FMath::Max(0.0, (1.0 - double(Frac)) * DtSample);
                    EmitGoldenVortexSlice(StepCenter, StepYaw, StepZ, Age);
                }
            }
            else
            {
                EmitGoldenVortexSlice(Center, CurYawDeg, SlashZ, 0.0);
            }

            bHadWhirlwindTrailSample = true;
            PrevWhirlwindSpinYaw = CurYawDeg;
            PrevWhirlwindCenter = Center;
            PrevWhirlwindBladeZ = SlashZ;
            PrevWhirlwindSampleTime = Now;
        }
        else
        {
            if (SwordTrail) SwordTrail->Feed(BladeBase, BladeTip, false, ESwordTrailPalette::Gold);
            if (WhirlwindOuterTrail) WhirlwindOuterTrail->Feed(BladeBase, BladeTip, false, ESwordTrailPalette::Gold);
            bHadWhirlwindTrailSample = false;
        }
    }

    // Exact Player Oath-Judgment Golden VFX (裁决同款金色特效) on JudgmentCharge & JudgmentThrust,
    // plus molten golden Damascus Oath-Rune blade shimmer unifying GreatWhirlwind's golden sword-qi vortex!
    if (OathJudgmentFX && bHasSwordMesh)
    {
        FHighlandOathPresentation OathState;
        EOathStroke OathStroke = EOathStroke::None;
        const float EffectiveCharge = FMath::Max(0.25f, JudgmentChargeSeconds / 1.20f);
        const bool bInReleaseTail = (Now - OathReleaseLocal) >= 0.0 && (Now - OathReleaseLocal) < 0.72;
        const bool bInImpactTail = (Now - OathImpactLocal) >= 0.0 && (Now - OathImpactLocal) < 0.45;

        if (State == EBlueCrystalKnightState::JudgmentCharge)
        {
            OathState.Phase = 1;
            OathState.Duration = EffectiveCharge * 0.82f;
            OathState.FullAt = OathChargeStartLocal + double(EffectiveCharge * 0.82f);
        }
        else if (State == EBlueCrystalKnightState::JudgmentThrust || bInReleaseTail)
        {
            OathState.Phase = 2;
            OathState.ReleaseAt = OathReleaseLocal;
            OathState.FullAt = OathReleaseLocal;
            if (State == EBlueCrystalKnightState::JudgmentThrust && ActionElapsed >= 0.06f && ActionElapsed <= 0.56f)
            {
                OathStroke = EOathStroke::Thrust;
            }
        }
        else if (State == EBlueCrystalKnightState::GreatWhirlwind && ActionElapsed >= 0.30f && ActionElapsed <= 1.50f)
        {
            OathState.Phase = 1;
            OathState.Duration = 0.50f;
            OathState.FullAt = Now + 0.06;
        }

        if (OathState.Phase != 0 || bInImpactTail)
        {
            OathJudgmentFX->Present(SwordBladeMesh, BladeBase, BladeTip, OathState, Now, OathImpactLocal, OathImpactPointLocal, OathStroke);
        }
        else
        {
            // Reset blade overlay parameters cleanly to 0 when returning to idle/other skills
            OathJudgmentFX->Present(SwordBladeMesh, BladeBase, BladeTip, OathState, Now, -100.0, FVector::ZeroVector, EOathStroke::None);
        }
    }

    TickCrystalAuraVFXLocal(DeltaSeconds);
    if (PassiveShieldFX)
    {
        const bool bShieldOwnerActive = (State != EBlueCrystalKnightState::Dead)
            && (State != EBlueCrystalKnightState::KneelSurrender)
            && !bArcaneFadingOut;
        PassiveShieldFX->SetPhaseBoost(bPhase2 ? 1.15f : 1.0f);
        PassiveShieldFX->SetShieldState(CurrentShield, MaxShield, bShieldOwnerActive);
    }
    UpdateSkirtClothBudget(DeltaSeconds, false);
}

void ABlueCrystalKnight::DisableSkirtClothImmediately()
{
    bSkirtClothActive = false;
    bSkirtClothPermanentlyDisabled = true;
    if (auto* M = GetMesh())
    {
        M->ClothBlendWeight = 0.f;
        if (!M->IsClothingSimulationSuspended())
        {
            M->SuspendClothingSimulation();
        }
        M->bDisableClothSimulation = true;
        if (State != EBlueCrystalKnightState::Dead && !bPreRagdollDeathAnimActive && !bDeathRagdollActive && !bDeathRagdollFrozen)
        {
            M->bEnableUpdateRateOptimizations = true;
        }
        if (M->GetForcedLOD() == 1 && !bDeathRagdollActive)
        {
            M->SetForcedLOD(0);
        }
    }
}

void ABlueCrystalKnight::UpdateSkirtClothBudget(float DeltaSeconds, bool bForce)
{
    auto* M = GetMesh();
    UWorld* World = GetWorld();
    if (!M || !World) return;

    const bool bIsDedicated = (GetNetMode() == NM_DedicatedServer)
        || IsRunningDedicatedServer()
        || (World->GetGameInstance() && World->GetGameInstance()->IsDedicatedServerInstance());
    if (bIsDedicated || bSkirtClothPermanentlyDisabled
        || State == EBlueCrystalKnightState::Dead || bArcaneFadingOut || bDeathRagdollActive)
    {
        if (M->ClothBlendWeight > 0.f || !M->IsClothingSimulationSuspended() || !M->bDisableClothSimulation)
        {
            M->ClothBlendWeight = 0.f;
            if (!M->IsClothingSimulationSuspended()) M->SuspendClothingSimulation();
            M->bDisableClothSimulation = true;
        }
        bSkirtClothActive = false;
        return;
    }

    const USkeletalMesh* SK = M->GetSkeletalMeshAsset();
    if (!SK || SK->GetMeshClothingAssets().IsEmpty())
    {
        bSkirtClothActive = false;
        return;
    }

    const float Now = static_cast<float>(World->GetTimeSeconds());
    bool bWantCloth = bSkirtClothActive;
    if (bForce || Now >= NextSkirtClothCheckAt)
    {
        NextSkirtClothCheckAt = Now + 0.25f;
        const APlayerController* LocalPC = nullptr;
        for (auto It = World->GetPlayerControllerIterator(); It; ++It)
        {
            if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
            {
                LocalPC = PC;
                break;
            }
        }
        const float HysteresisRadius = bSkirtClothActive ? 2200.f : 1800.f;
        bool bInRange = true;
        if (LocalPC)
        {
            const FVector ViewLoc = LocalPC->PlayerCameraManager
                ? LocalPC->PlayerCameraManager->GetCameraLocation()
                : (LocalPC->GetPawn() ? LocalPC->GetPawn()->GetActorLocation() : GetActorLocation());
            bInRange = FVector::DistSquared(GetActorLocation(), ViewLoc) <= FMath::Square(HysteresisRadius);
        }
        const bool bVisible = M->IsVisible() && !M->bHiddenInGame && (bForce || M->WasRecentlyRendered(bSkirtClothActive ? 1.5f : 0.75f));
        bWantCloth = bInRange && bVisible;
    }

    if (bWantCloth)
    {
        if (!bSkirtClothActive)
        {
            M->bDisableClothSimulation = false;
            M->bEnableUpdateRateOptimizations = false;
            if (M->GetForcedLOD() != 1) M->SetForcedLOD(1);
            if (M->IsClothingSimulationSuspended())
            {
                M->ForceClothNextUpdateTeleportAndReset();
                M->ResumeClothingSimulation();
            }
            bSkirtClothActive = true;
        }
        else if (M->GetForcedLOD() != 1)
        {
            M->SetForcedLOD(1);
        }
        M->ClothBlendWeight = (DeltaSeconds > 0.f)
            ? FMath::FInterpConstantTo(M->ClothBlendWeight, 1.f, DeltaSeconds, 4.5f)
            : 1.f;
    }
    else
    {
        M->ClothBlendWeight = (DeltaSeconds > 0.f)
            ? FMath::FInterpConstantTo(M->ClothBlendWeight, 0.f, DeltaSeconds, 4.5f)
            : 0.f;
        if (M->ClothBlendWeight <= 0.f)
        {
            if (!M->IsClothingSimulationSuspended())
            {
                M->SuspendClothingSimulation();
            }
            if (bSkirtClothActive)
            {
                bSkirtClothActive = false;
                if (State != EBlueCrystalKnightState::Dead && !bPreRagdollDeathAnimActive && !bDeathRagdollActive && !bDeathRagdollFrozen)
                {
                    M->bEnableUpdateRateOptimizations = true;
                }
                if (!bDeathRagdollActive && M->GetForcedLOD() == 1)
                {
                    M->SetForcedLOD(0);
                }
            }
        }
    }
}

void ABlueCrystalKnight::InitCrystalAuraVFXLocal()
{
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (CrystalAuraLight) { CrystalAuraLight->SetVisibility(false, true); CrystalAuraLight->SetIntensity(0.f); }
        if (CrystalMotesISM) { CrystalMotesISM->SetVisibility(false, true); }
        return;
    }
    if (bAuraVFXInitialized) return;
    bAuraVFXInitialized = true;

    if (CrystalAuraLight && GetMesh() && GetMesh()->DoesSocketExist(TEXT("spine_03")))
    {
        CrystalAuraLight->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("spine_03"));
        CrystalAuraLight->SetRelativeLocation(FVector(16.f, 8.f, 12.f));
    }

    // Bind dynamic GlowBoost MIDs on body crystals, sword corruption & stump (preserving M_BlueCrystalKnight_Crystal!)
    CrystalGlowMIDs.Reset();
    auto BindGlowMIDs = [this](UPrimitiveComponent* Comp)
    {
        if (!Comp) return;
        const int32 Num = Comp->GetNumMaterials();
        for (int32 i = 0; i < Num; ++i)
        {
            UMaterialInterface* Mat = Comp->GetMaterial(i);
            if (Mat && Mat->GetName().Contains(TEXT("Crystal")))
            {
                if (UMaterialInstanceDynamic* MID = Comp->CreateDynamicMaterialInstance(i, Mat))
                {
                    MID->SetScalarParameterValue(TEXT("GlowBoost"), 1.0f);
                    CrystalGlowMIDs.Add(MID);
                }
            }
        }
    };
    BindGlowMIDs(GetMesh());
    BindGlowMIDs(SwordCorruptionMesh);
    BindGlowMIDs(LeftArmStumpMesh);
    BindGlowMIDs(CarriedSeveredArmMesh);

    if (CrystalMotesISM)
    {
        if (UStaticMesh* ShardSM = LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::ShardMeshPath))
        {
            CrystalMotesISM->SetStaticMesh(ShardSM);
        }
        if (UMaterialInterface* MoteMat = LoadObject<UMaterialInterface>(nullptr, BlueCrystalKnightAssets::AuraMoteMatPath))
        {
            CrystalMotesISM->SetMaterial(0, MoteMat);
        }
        CrystalMotesISM->ClearInstances();
        constexpr int32 MoteCount = 28;
        for (int32 i = 0; i < MoteCount; ++i)
        {
            CrystalMotesISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(0.01f)), false);
        }
    }
}

void ABlueCrystalKnight::TickCrystalAuraVFXLocal(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    AuraClock += DeltaSeconds;

    const bool bEnable = (CVarKnightCrystalAuraVFX.GetValueOnGameThread() != 0) && (State != EBlueCrystalKnightState::Dead);
    if (!bEnable)
    {
        if (CrystalAuraLight && CrystalAuraLight->IsVisible())
        {
            CrystalAuraLight->SetVisibility(false, true);
        }
        if (CrystalMotesISM && CrystalMotesISM->IsVisible())
        {
            CrystalMotesISM->SetVisibility(false, true);
        }
        return;
    }

    if (CrystalAuraLight && !CrystalAuraLight->IsVisible()) CrystalAuraLight->SetVisibility(true, true);
    if (CrystalMotesISM && !CrystalMotesISM->IsVisible()) CrystalMotesISM->SetVisibility(true, true);

    // Gentle ethereal breathing aura ("悠悠蓝光"), surging cleanly on charge/cast/Phase 2!
    const float Breath = 0.84f + 0.16f * FMath::Sin(AuraClock * 1.95f);
    float StateBoost = bPhase2 ? 1.24f : 1.0f;
    if (State == EBlueCrystalKnightState::JudgmentCharge || State == EBlueCrystalKnightState::CrystalVolley || State == EBlueCrystalKnightState::Phase2ArmRip)
    {
        StateBoost = 1.48f;
    }
    else if (State == EBlueCrystalKnightState::JudgmentThrust || State == EBlueCrystalKnightState::GreatWhirlwind)
    {
        StateBoost = 1.32f;
    }

    if (CrystalAuraLight)
    {
        CrystalAuraLight->SetIntensity(1.65f * Breath * StateBoost);
    }
    for (const TWeakObjectPtr<UMaterialInstanceDynamic>& WeakMID : CrystalGlowMIDs)
    {
        if (UMaterialInstanceDynamic* MID = WeakMID.Get())
        {
            MID->SetScalarParameterValue(TEXT("GlowBoost"), StateBoost);
        }
    }

    // Update 28 rising sapphire crystal motes around left shoulder crown, left arm/stump, back spines & sword!
    if (CrystalMotesISM && GetMesh() && GetMesh()->WasRecentlyRendered(0.25f))
    {
        const int32 Count = CrystalMotesISM->GetInstanceCount();
        if (Count <= 0) return;

        const FVector ActorLoc = GetActorLocation();
        const FVector ShoulderL = GetMesh()->DoesSocketExist(TEXT("clavicle_l"))
            ? GetMesh()->GetSocketLocation(TEXT("clavicle_l")) : (ActorLoc + FVector(0, 0, 52.f));
        const FVector ArmL = (!bLeftArmSeveredVisual && GetMesh()->DoesSocketExist(TEXT("lowerarm_l")))
            ? GetMesh()->GetSocketLocation(TEXT("lowerarm_l")) : (ShoulderL + FVector(0, 0, -6.f));
        const FVector Chest = GetMesh()->DoesSocketExist(TEXT("spine_03"))
            ? GetMesh()->GetSocketLocation(TEXT("spine_03")) : (ActorLoc + FVector(0, 0, 32.f));
        const FVector SwordMid = SwordBladeMesh
            ? SwordBladeMesh->GetComponentTransform().TransformPosition(FVector(0.f, 0.f, 44.f)) : Chest;

        const float SwirlRate = (StateBoost > 1.3f) ? 1.55f : 1.0f;
        for (int32 i = 0; i < Count; ++i)
        {
            const float Seed = float(i) * 1.6180339f;
            const float Cycle = 2.4f + FMath::Fmod(Seed * 0.73f, 1.8f);
            const float Life = FMath::Fmod(AuraClock * SwirlRate / Cycle + FMath::Frac(Seed * 3.17f), 1.0f);

            // Distribute anchors across: 0..9 left shoulder crystal crown, 10..17 left crystal arm/stump, 18..22 back/chest spines, 23..27 sword corruption!
            FVector Anchor = ShoulderL;
            float OrbitR = 20.f;
            float RiseH = 55.f;
            if (i < 10)      { Anchor = ShoulderL + FVector(0, 0, 10.f); OrbitR = 22.f; RiseH = 60.f; }
            else if (i < 18) { Anchor = ArmL;                            OrbitR = 18.f; RiseH = 48.f; }
            else if (i < 23) { Anchor = Chest - GetActorForwardVector() * 18.f; OrbitR = 30.f; RiseH = 68.f; }
            else             { Anchor = SwordMid;                        OrbitR = 14.f; RiseH = 42.f; }

            const float Ang = Seed * 6.28318f + Life * 2.6f * ((i & 1) ? 1.f : -1.f);
            const float Rad = OrbitR * (0.45f + 0.55f * FMath::Sin(Seed * 4.1f + Life * 2.0f));
            const FVector WorldPos = Anchor + FVector(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, Life * RiseH - 7.5f);

            // Smooth bell-curve scale envelope (scaled +20% for towering 1.40x Boss silhouette!)
            const float Env = FMath::Sin(Life * PI);
            const float BaseS = (0.082f + 0.068f * FMath::Frac(Seed * 2.31f)) * (0.85f + 0.25f * StateBoost);
            const float S = FMath::Max(0.001f, BaseS * Env);
            const FRotator Rot(Life * 140.f + Seed * 57.f, Ang * 57.2958f, Seed * 91.f);
            CrystalMotesISM->UpdateInstanceTransform(i, FTransform(Rot, WorldPos, FVector(S, S, S * 1.75f)), true, false, true);
        }
        CrystalMotesISM->MarkRenderStateDirty();
    }
}

void ABlueCrystalKnight::EnterDeath()
{
    const bool bAlreadyDead = (State == EBlueCrystalKnightState::Dead);
    if (bAlreadyDead && (!HasAuthority() || bDeathPresentationStarted))
    {
        if (GetNetMode() != NM_DedicatedServer && !bDeathPresentationStarted)
        {
            BeginDeathPresentationLocal();
        }
        return;
    }

    SetPhase2TransitionImmunity(false);
    State = EBlueCrystalKnightState::Dead;
    AllyBossTarget.Reset();
    CombatTarget.Reset();
    if (bPlayerAlly && HasAuthority() && ActiveVolleyAttack.IsValid())
    {
        ActiveVolleyAttack->Destroy();
        ActiveVolleyAttack.Reset();
    }
    CurrentShield = 0.f;
    DisableSkirtClothImmediately();
    PlantSwordInGround(false);
    if (CarriedSeveredArmMesh) { CarriedSeveredArmMesh->SetVisibility(false, true); }
    ClearWhirlwindTrailsLocal();
    if (OathJudgmentFX) OathJudgmentFX->Hide(true);
    if (PassiveShieldFX) PassiveShieldFX->ClearImmediately();

    GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    if (auto* Move = GetCharacterMovement())
    {
        Move->StopMovementImmediately();
        Move->DisableMovement();
    }

    if (HasAuthority())
    {
        if (auto* AI = Cast<AMonsterAIController>(GetController()))
        {
            AI->StopWander();
            AI->StopMovement();
            AI->UpdateKnowledge();
        }
        if (SpawnedLeftHand.IsValid())
        {
            SpawnedLeftHand->ShatterWithOwner();
        }
        ForceNetUpdate();
        SetLifeSpan(18.0f);
    }

    if (GetNetMode() != NM_DedicatedServer)
    {
        BeginDeathPresentationLocal();
    }
    else if (GetMesh())
    {
        GetMesh()->SetComponentTickEnabled(false);
    }
}

void ABlueCrystalKnight::TriggerHybridDeathRagdollImmediate()
{
    Health = 0.f;
    EnterDeath();
}

void ABlueCrystalKnight::TriggerHybridDeathPhase2Immediate()
{
    bPhase2 = true;
    ApplyPhase2VisualSever();
    Health = 0.f;
    EnterDeath();
}

void ABlueCrystalKnight::BeginDeathPresentationLocal()
{
    if (bDeathPresentationStarted || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    bDeathPresentationStarted = true;
    ActionElapsed = 0.f;

    // 1. Stage 1 (0.00..0.36s): Researcher-style crystal overload fracture stagger & knee-buckle animation (A_Anna_Death)!
    //    Surge crystal aura light briefly during overload crack before detonation at 0.36s.
    if (IceImpactSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, IceImpactSound, GetActorLocation() + FVector(0.f, 0.f, 65.f), 0.85f, 1.15f, 0.f, GetSwordAttenuation());
    }
    if (CrystalAuraLight)
    {
        CrystalAuraLight->SetVisibility(true, true);
        CrystalAuraLight->SetIntensity(3.4f);
    }

    bool bAirborne = false;
    if (const UCapsuleComponent* Cap = GetCapsuleComponent())
    {
        const float CapBottomZ = GetActorLocation().Z - Cap->GetScaledCapsuleHalfHeight();
        FHitResult FloorHit;
        FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(AnnaDeathFloorCheck), false, this);
        FCollisionObjectQueryParams StaticObj;
        StaticObj.AddObjectTypesToQuery(ECC_WorldStatic);
        StaticObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        const bool bHitFloor = GetWorld()->LineTraceSingleByObjectType(
            FloorHit, GetActorLocation() + FVector(0.f, 0.f, 40.f), GetActorLocation() - FVector(0.f, 0.f, 260.f), StaticObj, FloorQ)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.50f;
        if (!bHitFloor || (CapBottomZ - FloorHit.ImpactPoint.Z) > 14.f)
        {
            bAirborne = true;
        }
    }

    if (bAirborne || !DeathClip)
    {
        StartHybridDeathRagdollLocal();
        return;
    }

    bPreRagdollDeathAnimActive = true;
    if (auto* Anim = GetMesh() ? Cast<UBlueCrystalKnightAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr)
    {
        Anim->SetAnimInputs(
            EBlueCrystalKnightAnimState::Death, DeathClip.Get(), 0.f,
            IdleClip.Get(), 0.f, WalkClip.Get(), 0.f, SprintClip.Get(), 0.f,
            0.f, 0.f, 0.f, bPhase2, 0.08f);
    }

    // Play crisp 0.36s overload fracture stagger -> hand off cleanly into live Chaos Soft-Body Armored Ragdoll + 22 Rigid Shards!
    GetWorldTimerManager().SetTimer(HybridRagdollTimer, this, &ABlueCrystalKnight::StartHybridDeathRagdollLocal, 0.36f, false);
}

void ABlueCrystalKnight::StartHybridDeathRagdollLocal()
{
    if (bDeathRagdollActive || bDeathRagdollFrozen || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
    GetWorldTimerManager().ClearTimer(HybridRagdollTimer);
    DisableSkirtClothImmediately();

    if (CrystalAuraLight) { CrystalAuraLight->SetIntensity(0.f); CrystalAuraLight->SetVisibility(false, true); }
    if (CrystalMotesISM) { CrystalMotesISM->SetVisibility(false, true); }
    if (PassiveShieldFX) { PassiveShieldFX->ClearImmediately(); }

    auto* M = GetMesh();
    const UPhysicsAsset* Physics = M ? M->GetPhysicsAsset() : nullptr;

    // 1. Detonate attached body crystals -> 22 unconstrained rigid-body sapphire shards + drop 6-mod Highland Greatsword!
    if (M)
    {
        if (auto* HideMat = LoadObject<UMaterialInterface>(nullptr, BlueCrystalKnightAssets::HiddenMaskMatPath))
        {
            const int32 BreakIdx = M->GetMaterialIndex(TEXT("Anna_BreakableCrystal"));
            if (BreakIdx != INDEX_NONE) M->SetMaterial(BreakIdx, HideMat);
            if (!bLeftArmSeveredVisual)
            {
                const int32 ArmIdx = M->GetMaterialIndex(TEXT("Anna_LeftArmCrystal"));
                if (ArmIdx != INDEX_NONE) M->SetMaterial(ArmIdx, HideMat);
            }
        }
    }
    SpawnRigidCrystalDeathShardsLocal();
    ReleaseSwordDropLocal();
    if (DeathShatterSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, DeathShatterSound, GetActorLocation() + FVector(0.f, 0.f, 65.f), 1.15f, FMath::FRandRange(0.92f, 1.02f), 0.f, GetSwordAttenuation());
    }

    if (!M || !Physics || Physics->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE || Physics->ConstraintSetup.IsEmpty())
    {
        UE_LOG(LogTemp, Warning, TEXT("KNIGHT_HYBRID_RAGDOLL_SKIPPED %s: missing prepared PA_BlueCrystalKnight; continuing A_Anna_Death collapse"), *GetName());
        return;
    }

    // Reserve shared ragdoll budget (gracefully fall back to A_Anna_Death full floor collapse if budget is full!)
    if (auto* Budget = GetWorld()->GetSubsystem<UHumanoidRagdollBudget>())
    {
        if (!Budget->Acquire(this, SimulatedBodyCount(), true))
        {
            UE_LOG(LogTemp, Display, TEXT("KNIGHT_HYBRID_RAGDOLL_BUDGET_FULL %s: keeping authored A_Anna_Death collapse"), *GetName());
            return;
        }
        bHybridBudgetOwned = true;
    }

    bPreRagdollDeathAnimActive = false;
    bDeathRagdollActive = true;
    DeathRagdollElapsed = 0.f;
    DeathSettleRamp = 0.f;
    HybridFreezeChecks = 0;
    bHasDeathFloorZ = false;
    DeathFloorZ = 0.f;

    // CRITICAL: Disable URO & offscreen culling BEFORE sampling handoff pose and throughout live Chaos ragdoll + freeze!
    MonsterRagdollPhysics::PrepareMeshForRagdoll(M);

    // Sample exact 0.36s knee-buckle fracture pose cleanly right before Chaos physics takeover
    if (DeathClip)
    {
        if (auto* Anim = Cast<UBlueCrystalKnightAnimInstance>(M->GetAnimInstance()))
        {
            Anim->SetAnimInputs(
                EBlueCrystalKnightAnimState::Death, DeathClip.Get(), 0.36f,
                IdleClip.Get(), 0.f, WalkClip.Get(), 0.f, SprintClip.Get(), 0.f,
                0.f, 0.f, 0.f, bPhase2, 0.0f);
            MonsterRagdollPhysics::ForceEvaluatePose(M);
        }
    }
    else
    {
        M->RefreshBoneTransforms();
    }

    // Floor clearance check so armored boots never start buried below terrain!
    {
        const FVector PelvisLoc = M->GetBoneLocation(TEXT("pelvis"));
        FHitResult FloorHit;
        FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(AnnaRagdollFloorLift), false, this);
        FCollisionObjectQueryParams StaticObj;
        StaticObj.AddObjectTypesToQuery(ECC_WorldStatic);
        StaticObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        if (GetWorld()->LineTraceSingleByObjectType(FloorHit, PelvisLoc + FVector(0.f, 0.f, 60.f), PelvisLoc - FVector(0.f, 0.f, 260.f), StaticObj, FloorQ)
            && FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.50f)
        {
            DeathFloorZ = float(FloorHit.ImpactPoint.Z);
            bHasDeathFloorZ = true;
            const float FootLZ = M->GetBoneLocation(TEXT("foot_l")).Z;
            const float FootRZ = M->GetBoneLocation(TEXT("foot_r")).Z;
            const float LowestZ = FMath::Min(FootLZ, FootRZ) - 5.f;
            const float Gap = LowestZ - DeathFloorZ;
            if (Gap < 1.5f && Gap > -75.f)
            {
                M->AddWorldOffset(FVector(0.f, 0.f, FMath::Clamp(2.2f - Gap, 0.f, 40.f)), false, nullptr, ETeleportType::TeleportPhysics);
                M->RefreshBoneTransforms();
            }
        }
    }

    // 2. Engage Researcher-grade Live Chaos Soft-Body Armored Ragdoll (works identically in Phase 1 AND Phase 2!)
    M->SetComponentTickEnabled(true);
    MonsterRagdollPhysics::PrepareMeshForRagdoll(M);
    M->SetForcedLOD(1);
    M->SetBoundsScale(3.5f);
    M->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    M->SetCollisionProfileName(TEXT("Ragdoll"));
    M->SetCollisionObjectType(ECC_Pawn);
    M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
    M->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
    M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
    M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    M->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
    M->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
    M->UpdateKinematicBonesToAnim(M->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, false, EAllowKinematicDeferral::DisallowDeferral);

    MonsterRagdollPhysics::AlignContainerRoot(M, TEXT("pelvis"));
    MonsterRagdollPhysics::RelaxJointDrives(M);

    // CRITICAL UE 5.8 FIX: NEVER call FBodyInstance::SetCollisionEnabled(NoCollision) on individual bones —
    // in UE 5.8 that recreates the entire skeletal physics state & resets all bodies back to kinematic (standing still!).
    // Instead, toggle ONLY per-shape collision via SetShapeCollisionEnabled() + UpdatePhysicsFilterData()!
    for (const USkeletalBodySetup* Setup : Physics->SkeletalBodySetups)
    {
        if (!Setup) continue;
        FBodyInstance* Body = M->GetBodyInstance(Setup->BoneName);
        if (!Body || !Body->IsValidBodyInstance()) continue;

        const bool bIsRoot = (Setup->BoneName == TEXT("root"));
        const bool bIsSeveredInvisibleArm = bLeftArmSeveredVisual
            && (Setup->BoneName == TEXT("upperarm_l") || Setup->BoneName == TEXT("lowerarm_l") || Setup->BoneName == TEXT("hand_l"));

        const int32 ShapeCount = Setup->AggGeom.GetElementCount();
        if (bIsRoot || bIsSeveredInvisibleArm)
        {
            for (int32 S = 0; S < ShapeCount; ++S)
                Body->SetShapeCollisionEnabled(S, ECollisionEnabled::NoCollision, false);
            Body->UpdatePhysicsFilterData();
            continue;
        }

        for (int32 S = 0; S < ShapeCount; ++S)
            Body->SetShapeCollisionEnabled(S, ECollisionEnabled::QueryAndPhysics, false);
        Body->UpdatePhysicsFilterData();
        Body->SetUseCCD(true);
        const bool bSchemeC = MonsterRagdollPhysics::IsMuscleDecayEnabled();
        if (bSchemeC)
        {
            const FString Lower = Setup->BoneName.ToString().ToLower();
            const bool bTorso = (Lower == TEXT("pelvis")) || Lower.Contains(TEXT("spine"));
            if (UPhysicalMaterial* DeadMat = MonsterRagdollPhysics::GetDeadWeightPhysicalMaterial())
                Body->SetPhysMaterialOverride(DeadMat);
            Body->LinearDamping = 0.68f;
            Body->AngularDamping = bTorso ? 2.60f : 2.00f;
            Body->UpdateDampingProperties();
            Body->SetMaxAngularVelocityInRadians(7.5f, false);
            Body->SetMaxDepenetrationVelocity(85.f);
            Body->SetPositionSolverIterationCount(20);
            Body->SetVelocitySolverIterationCount(10);
        }
        else
        {
            Body->LinearDamping = 0.04f;
            Body->AngularDamping = 0.08f;
            Body->UpdateDampingProperties();
            Body->SetMaxAngularVelocityInRadians(18.f, false);
            Body->SetMaxDepenetrationVelocity(220.f);
            Body->SetPositionSolverIterationCount(18);
            Body->SetVelocitySolverIterationCount(10);
        }
    }

    {
        const FMonsterRagdollTuningProfile KnightProfile = MonsterRagdollPhysics::MakeKnightCorpseProfile();
        MonsterRagdollPhysics::ApplyJointMuscleDecayOnly(M, TEXT("pelvis"), KnightProfile, HybridMuscleDecay,
            /*bDisableLegLinearProjection=*/true,
            [&](FName ChildBone)
            {
                if (bLeftArmSeveredVisual && (ChildBone == TEXT("upperarm_l") || ChildBone == TEXT("lowerarm_l") || ChildBone == TEXT("hand_l")))
                    return false;
                return true;
            });
        if (HybridMuscleDecay.bEnabled)
        {
            MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, HybridMuscleDecay);
        }
    }

    M->SetEnableGravity(true);
    MonsterRagdollPhysics::EnablePoweredRagdollDrive(M, HybridMuscleDecay);
    M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
    M->SetAllBodiesBelowSimulatePhysics(TEXT("pelvis"), true, true);
    M->SetAllBodiesBelowPhysicsBlendWeight(TEXT("pelvis"), 1.0f, false, true);
    if (HybridMuscleDecay.bEnabled)
    {
        MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, HybridMuscleDecay);
    }

    // 3. Wall-Aware Monotonic Upper-Torso Topple Impulse (ZERO vertical lock / ZERO floor-piercing pelvis slam!)
    const FVector Fwd = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
    const FVector Right = GetActorRightVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::RightVector);
    const float SideSign = (FMath::FRand() < 0.5f) ? 1.f : -1.f;
    FVector ToppleDir = (-Fwd * 0.88f + Right * (SideSign * 0.47f)).GetSafeNormal2D();
    {
        FHitResult WallHit;
        FCollisionObjectQueryParams WallObj;
        WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
        WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams WallQ(SCENE_QUERY_STAT(AnnaDeathToppleWall), false, this);
        const FVector ChestProbe = M->GetBoneLocation(TEXT("spine_03"));
        if (GetWorld()->LineTraceSingleByObjectType(WallHit, ChestProbe, ChestProbe + ToppleDir * 135.f, WallObj, WallQ))
        {
            const FVector WallTangent = FVector::CrossProduct(FVector::UpVector, WallHit.ImpactNormal).GetSafeNormal2D();
            if (!WallTangent.IsNearlyZero())
                ToppleDir = (WallTangent * SideSign).GetSafeNormal2D();
        }
    }
    DeathToppleDir = ToppleDir;
    const FVector ToppleRollAxis = FVector::CrossProduct(FVector::UpVector, ToppleDir).GetSafeNormal();
    const FVector BaseLinearVel = ToppleDir * 44.f + FVector(0.f, 0.f, -24.f);
    MonsterRagdollPhysics::BeginHandoff(M, TEXT("pelvis"), BaseLinearVel, ToppleRollAxis * 1.4f, HybridHandoff);

    auto NudgeBody = [&](const TCHAR* Bone, const FVector& AddLin, const FVector& AddAng)
    {
        if (FBodyInstance* Body = M->GetBodyInstance(Bone); Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
        {
            Body->SetLinearVelocity(BaseLinearVel + AddLin, false);
            Body->SetAngularVelocityInRadians(AddAng, false);
        }
    };

    if (HybridMuscleDecay.bEnabled)
    {
        const FVector SchemeCLin = ToppleDir * 78.f + FVector(0.f, 0.f, -22.f);
        const FVector SchemeCAng = ToppleRollAxis * 1.60f + Fwd * (SideSign * 0.35f);
        MonsterRagdollPhysics::BeginHandoff(M, TEXT("pelvis"), SchemeCLin, SchemeCAng, HybridHandoff);
        NudgeBody(TEXT("spine_02"),   ToppleDir * 44.f, ToppleRollAxis * 1.85f);
        NudgeBody(TEXT("spine_03"),   ToppleDir * 64.f, ToppleRollAxis * 2.05f);
        NudgeBody(TEXT("head"),       ToppleDir * 82.f, ToppleRollAxis * 2.20f);
        NudgeBody(TEXT("upperarm_r"), ToppleDir * 46.f + Right * 30.f, ToppleRollAxis * 1.75f);
        if (!bLeftArmSeveredVisual)
            NudgeBody(TEXT("upperarm_l"), ToppleDir * 46.f - Right * 30.f, ToppleRollAxis * 1.75f);
    }
    else
    {
        NudgeBody(TEXT("pelvis"),     ToppleDir *  14.f + FVector(0.f, 0.f, -38.f), ToppleRollAxis * 2.0f + Fwd * (SideSign * 0.6f));
        NudgeBody(TEXT("spine_01"),   ToppleDir *  42.f + FVector(0.f, 0.f, -28.f), ToppleRollAxis * 2.6f + Fwd * (SideSign * 0.8f));
        NudgeBody(TEXT("spine_02"),   ToppleDir *  76.f + FVector(0.f, 0.f, -20.f), ToppleRollAxis * 3.1f + Fwd * (SideSign * 1.0f));
        NudgeBody(TEXT("spine_03"),   ToppleDir * 114.f + FVector(0.f, 0.f, -14.f), ToppleRollAxis * 3.6f + Fwd * (SideSign * 1.2f));
        NudgeBody(TEXT("neck_01"),    ToppleDir * 136.f + FVector(0.f, 0.f, -10.f), ToppleRollAxis * 4.0f + Fwd * (SideSign * 1.4f));
        NudgeBody(TEXT("head"),       ToppleDir * 156.f + FVector(0.f, 0.f,  -8.f), ToppleRollAxis * 4.4f + Fwd * (SideSign * 1.6f));

        NudgeBody(TEXT("thigh_l"),    -ToppleDir * 24.f - Right * 38.f + FVector(0.f, 0.f,  10.f), -ToppleRollAxis * 2.2f);
        NudgeBody(TEXT("thigh_r"),    -ToppleDir * 22.f + Right * 40.f + FVector(0.f, 0.f,  10.f), -ToppleRollAxis * 2.0f);
        NudgeBody(TEXT("calf_l"),     -ToppleDir * 14.f - Right * 16.f + FVector(0.f, 0.f,  16.f),  ToppleRollAxis * 2.4f);
        NudgeBody(TEXT("calf_r"),     -ToppleDir * 12.f + Right * 18.f + FVector(0.f, 0.f,  16.f),  ToppleRollAxis * 2.2f);
        NudgeBody(TEXT("foot_l"),     -ToppleDir * 18.f + FVector(0.f, 0.f,  22.f), FVector::ZeroVector);
        NudgeBody(TEXT("foot_r"),     -ToppleDir * 18.f + FVector(0.f, 0.f,  22.f), FVector::ZeroVector);

        NudgeBody(TEXT("upperarm_r"),  ToppleDir * 58.f + Right * 68.f + FVector(0.f, 0.f, -20.f), ToppleRollAxis * 2.6f + Fwd * 2.2f);
        NudgeBody(TEXT("lowerarm_r"),  ToppleDir * 78.f + Right * 88.f + FVector(0.f, 0.f, -26.f), ToppleRollAxis * 3.2f + Fwd * 2.6f);
        NudgeBody(TEXT("hand_r"),      ToppleDir * 90.f + Right * 98.f + FVector(0.f, 0.f, -30.f), ToppleRollAxis * 3.6f + Fwd * 3.0f);
        if (!bLeftArmSeveredVisual)
        {
            NudgeBody(TEXT("upperarm_l"), ToppleDir * 56.f - Right * 64.f + FVector(0.f, 0.f, -20.f), ToppleRollAxis * 2.6f - Fwd * 2.0f);
            NudgeBody(TEXT("lowerarm_l"), ToppleDir * 74.f - Right * 84.f + FVector(0.f, 0.f, -26.f), ToppleRollAxis * 3.2f - Fwd * 2.6f);
            NudgeBody(TEXT("hand_l"),     ToppleDir * 86.f - Right * 94.f + FVector(0.f, 0.f, -30.f), ToppleRollAxis * 3.6f - Fwd * 3.0f);
        }
    }

    HybridHandoff.SpeedLimit = FMath::Max(HybridHandoff.SpeedLimit, 380.f);
    M->WakeAllRigidBodies();

    GetWorldTimerManager().SetTimer(HybridRagdollTimer, this, &ABlueCrystalKnight::CheckFreezeHybridRagdoll,
        HybridMuscleDecay.bEnabled ? 1.50f : 2.0f, false);
}

float ABlueCrystalKnight::ComputeTorsoVerticality(float& OutPelvisAboveFloor, float& OutHeadAboveFloor) const
{
    OutPelvisAboveFloor = 0.f;
    OutHeadAboveFloor = 0.f;
    const auto* M = GetMesh();
    if (!M) return 0.f;
    const FVector PelvisP = MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("pelvis")).GetLocation();
    const FVector Spine3P = MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("spine_03")).GetLocation();
    const FVector HeadP   = MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("head")).GetLocation();
    const float FloorRef = bHasDeathFloorZ ? DeathFloorZ : float(GetActorLocation().Z - 102.f);
    OutPelvisAboveFloor = float(PelvisP.Z) - FloorRef;
    OutHeadAboveFloor = float(HeadP.Z) - FloorRef;
    const FVector Axis = (Spine3P - PelvisP).GetSafeNormal();
    return Axis.IsNearlyZero() ? 0.f : FMath::Abs(float(Axis.Z));
}

void ABlueCrystalKnight::CheckFreezeHybridRagdoll()
{
    if (!bDeathRagdollActive || bDeathRagdollFrozen || !GetWorld()) return;
    auto* M = GetMesh();
    if (!M) return;

    ++HybridFreezeChecks;
    FHitResult SupportHit;
    const bool bHasSupport = MonsterRagdollPhysics::FindSupport(M, SupportHit);
    const bool bSettled = MonsterRagdollPhysics::IsSettled(M, 14.f, 0.45f);
    float PelvisAbove = 0.f, HeadAbove = 0.f;
    const float TorsoUpAbs = ComputeTorsoVerticality(PelvisAbove, HeadAbove);
    const bool bCollapsedFlat = (TorsoUpAbs <= 0.45f) && (!bHasDeathFloorZ || HeadAbove <= 62.f);
    const bool bTimedOut = (DeathRagdollElapsed >= 5.5f) || (HybridFreezeChecks >= 18);

    if (!bTimedOut && (!bHasSupport || !bSettled || !bCollapsedFlat))
    {
        GetWorldTimerManager().SetTimer(HybridRagdollTimer, this, &ABlueCrystalKnight::CheckFreezeHybridRagdoll, 0.25f, false);
        return;
    }

    FreezeHybridRagdollPose(true);
}

void ABlueCrystalKnight::FreezeHybridRagdollPose(bool bFromPhysics)
{
    auto* M = GetMesh();
    if (!M || bDeathRagdollFrozen) return;

    if (bFromPhysics)
        MonsterRagdollPhysics::CapturePose(M, FrozenCorpsePose);
    else
        M->SnapshotPose(FrozenCorpsePose);

    if (bFromPhysics)
    {
        M->PutAllRigidBodiesToSleep();
        M->SetSimulatePhysics(false);
        M->SetAllBodiesSimulatePhysics(false);
        M->SetAllBodiesPhysicsBlendWeight(0.f);
    }

    if (FrozenCorpsePose.bIsValid)
    {
        M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
        M->bPauseAnims = false;
        M->SetAnimationMode(EAnimationMode::AnimationBlueprint);
        M->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
        if (auto* PoseInst = Cast<UMonsterCorpsePoseAnimInstance>(M->GetAnimInstance()))
        {
            PoseInst->HoldPose(FrozenCorpsePose);
        }
        MonsterRagdollPhysics::ForceEvaluatePose(M);
    }

    M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    M->SetCollisionObjectType(ECC_Pawn);
    M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    bPreRagdollDeathAnimActive = false;
    bDeathRagdollActive = false;
    bDeathRagdollFrozen = true;
    HybridHandoff.FramesRemaining = 0;
    HybridMuscleDecay = FMonsterMuscleDecayState{};
    ReleaseHybridRagdollBudget();
    MonsterRagdollPhysics::RetireCorpseTicks(M);
}

void ABlueCrystalKnight::ReleaseHybridRagdollBudget()
{
    if (!bHybridBudgetOwned) return;
    if (UWorld* World = GetWorld())
    {
        if (auto* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
        {
            Budget->Release(this);
        }
    }
    bHybridBudgetOwned = false;
}

void ABlueCrystalKnight::SpawnRigidCrystalDeathShardsLocal()
{
    UWorld* World = GetWorld();
    auto* M = GetMesh();
    if (!World || !M || GetNetMode() == NM_DedicatedServer) return;

    UStaticMesh* Chunks[3] = {
        LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::DeathChunkPaths[0]),
        LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::DeathChunkPaths[1]),
        LoadObject<UStaticMesh>(nullptr, BlueCrystalKnightAssets::DeathChunkPaths[2]),
    };
    auto* CrystalMat = LoadObject<UMaterialInterface>(nullptr, BlueCrystalKnightAssets::CrystalMatPath);
    if (!Chunks[0] || !CrystalMat) return;

    const FName ClusterBones[] = {
        TEXT("clavicle_l"), TEXT("clavicle_l"), TEXT("clavicle_l"), TEXT("clavicle_l"), TEXT("clavicle_l"),
        TEXT("spine_03"),   TEXT("spine_03"),   TEXT("spine_03"),   TEXT("spine_03"),
        TEXT("spine_02"),   TEXT("spine_02"),   TEXT("spine_02"),
        TEXT("pelvis"),     TEXT("pelvis"),     TEXT("pelvis"),
        TEXT("calf_l"),     TEXT("calf_l"),     TEXT("calf_l"),
        TEXT("lowerarm_l"), TEXT("lowerarm_l"), TEXT("hand_l"),     TEXT("hand_l"),
    };
    const FVector ActorCenter = GetActorLocation();

    for (int32 I = 0; I < UE_ARRAY_COUNT(ClusterBones); ++I)
    {
        if (bLeftArmSeveredVisual && (ClusterBones[I] == TEXT("lowerarm_l") || ClusterBones[I] == TEXT("hand_l")))
            continue;
        const float Azimuth = float(I) * 2.3999632f + FMath::FRandRange(-0.28f, 0.28f); // Golden-angle 360° burst!
        const FVector Radial2D(FMath::Cos(Azimuth), FMath::Sin(Azimuth), 0.f);
        FVector Pos = M->DoesSocketExist(ClusterBones[I]) ? M->GetSocketLocation(ClusterBones[I]) : (ActorCenter + FVector(0, 0, 50.f));
        // Offset spawn outward along radial burst so chunks NEVER spawn buried inside armored torso!
        Pos += Radial2D * FMath::RandRange(18.f, 30.f) + FVector(0.f, 0.f, FMath::RandRange(5.f, 20.f));

        const FVector LaunchVel = Radial2D * FMath::RandRange(340.f, 720.f) + FVector(0.f, 0.f, FMath::RandRange(240.f, 470.f));
        const FVector AngVel(FMath::RandRange(-580.f, 580.f), FMath::RandRange(-580.f, 580.f), FMath::RandRange(-580.f, 580.f));
        const FVector Scl(FMath::RandRange(0.94f, 1.65f));
        UStaticMesh* MeshAsset = Chunks[I % 3] ? Chunks[I % 3] : Chunks[0];

        if (auto* Shard = World->SpawnActor<ABlueCrystalDeathShard>(Pos, FMath::VRand().Rotation()))
        {
            Shard->LaunchRigidChunk(MeshAsset, CrystalMat, Pos, FMath::VRand().Rotation(), Scl, LaunchVel, AngVel, 14.f);
        }
    }

    // Center sapphire explosion particle burst
    if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
    {
        Fluid->EmitColdImpact(ActorCenter + FVector(0.f, 0.f, 45.f), FVector::UpVector);
    }
    if (IceImpactSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, IceImpactSound, ActorCenter + FVector(0.f, 0.f, 45.f), 1.0f, 0.80f, 0.f, GetSwordAttenuation());
    }
}

void ABlueCrystalKnight::ReleaseSwordDropLocal()
{
    if (!SwordBladeMesh || GetNetMode() == NM_DedicatedServer) return;
    const FTransform SwordWorldT = SwordBladeMesh->GetComponentTransform();
    const UStaticMesh* BladeSM = SwordBladeMesh->GetStaticMesh();
    const bool bHasSimpleCol = (BladeSM && BladeSM->GetBodySetup() && BladeSM->GetBodySetup()->AggGeom.GetElementCount() > 0);
    const FVector DropVel = GetActorRightVector().GetSafeNormal2D() * 135.f + GetActorForwardVector().GetSafeNormal2D() * 55.f + FVector(0.f, 0.f, 95.f);
    const FVector DropAng(45.f, 110.f, 65.f);

    if (bHasSimpleCol)
    {
        SwordBladeMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
        SwordBladeMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
        SwordBladeMesh->SetCollisionObjectType(ECC_PhysicsBody);
        SwordBladeMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
        SwordBladeMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
        SwordBladeMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
        SwordBladeMesh->SetLinearDamping(0.28f);
        SwordBladeMesh->SetAngularDamping(0.45f);
        SwordBladeMesh->SetSimulatePhysics(true);
        SwordBladeMesh->WakeAllRigidBodies();
        SwordBladeMesh->SetPhysicsLinearVelocity(DropVel);
        SwordBladeMesh->SetPhysicsAngularVelocityInDegrees(DropAng);
        return;
    }

    // Fallback Chaos physics box proxy when Highland blade mesh has no authored simple collision primitives!
    if (!SwordDropProxyBox)
    {
        SwordDropProxyBox = NewObject<UBoxComponent>(this, TEXT("SwordDropProxyBox"));
        if (SwordDropProxyBox)
        {
            SwordDropProxyBox->InitBoxExtent(FVector(6.9f, 11.2f, 85.f));
            SwordDropProxyBox->SetMobility(EComponentMobility::Movable);
            SwordDropProxyBox->SetHiddenInGame(true);
            SwordDropProxyBox->SetCanEverAffectNavigation(false);
            SwordDropProxyBox->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
            SwordDropProxyBox->SetCollisionObjectType(ECC_PhysicsBody);
            SwordDropProxyBox->SetCollisionResponseToAllChannels(ECR_Ignore);
            SwordDropProxyBox->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
            SwordDropProxyBox->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
            SwordDropProxyBox->SetLinearDamping(0.28f);
            SwordDropProxyBox->SetAngularDamping(0.45f);
            SwordDropProxyBox->SetMassOverrideInKg(NAME_None, 8.5f, true);
            // Center proxy along blade shaft (+38 cm along blade local +Z)
            const FVector CenterWorld = SwordWorldT.TransformPosition(FVector(0.f, 0.f, 38.f));
            SwordDropProxyBox->SetWorldLocationAndRotation(CenterWorld, SwordWorldT.GetRotation());
            SwordDropProxyBox->RegisterComponent();
            SwordBladeMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
            SwordBladeMesh->AttachToComponent(SwordDropProxyBox, FAttachmentTransformRules::KeepWorldTransform);
            SwordDropProxyBox->SetSimulatePhysics(true);
            SwordDropProxyBox->WakeAllRigidBodies();
            SwordDropProxyBox->SetPhysicsLinearVelocity(DropVel);
            SwordDropProxyBox->SetPhysicsAngularVelocityInDegrees(DropAng);
        }
    }
}

int32 ABlueCrystalKnight::SimulatedBodyCount() const
{
    const UPhysicsAsset* PA = GetMesh() ? GetMesh()->GetPhysicsAsset() : nullptr;
    return PA ? PA->SkeletalBodySetups.Num() : 19;
}
bool ABlueCrystalKnight::CanReleaseCorpseBudget() const
{
    return bDeathRagdollFrozen || (bDeathRagdollActive && DeathRagdollElapsed >= 1.5f);
}

void ABlueCrystalKnight::FreezeForBudget()
{
    FreezeHybridRagdollPose(bDeathRagdollActive);
}

void ABlueCrystalKnight::OnRep_State()
{
    if (State == EBlueCrystalKnightState::Dead)
    {
        DisableSkirtClothImmediately();
        GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (auto* Move = GetCharacterMovement())
        {
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
        PlantSwordInGround(false);
        if (CarriedSeveredArmMesh) { CarriedSeveredArmMesh->SetVisibility(false, true); }
        if (SwordTrail) SwordTrail->Clear();
        if (OathJudgmentFX) OathJudgmentFX->Hide(true);
        if (PassiveShieldFX) PassiveShieldFX->ClearImmediately();
        if (GetNetMode() != NM_DedicatedServer && bAssetsLoaded)
        {
            BeginDeathPresentationLocal();
        }
        else if (GetNetMode() == NM_DedicatedServer && GetMesh())
        {
            GetMesh()->SetComponentTickEnabled(false);
        }
        return;
    }
    else if (State == EBlueCrystalKnightState::KneelSurrender)
    {
        ActionElapsed = NetActionCue.ActionState==static_cast<uint8>(State) && NetActionCue.StartServerTime>=0.
            ? FMath::Max(0.f,float(KeepsakeClock()-NetActionCue.StartServerTime)) : 0.f;
        Tags.AddUnique(TEXT("Friendly"));
        if (auto* Move = GetCharacterMovement())
        {
            Move->StopMovementImmediately();
            Move->DisableMovement();
        }
        if (SwordTrail) SwordTrail->Clear();
        if (OathJudgmentFX) OathJudgmentFX->Hide(true);
        if (PassiveShieldFX) PassiveShieldFX->ClearImmediately();
        if (bAssetsLoaded) PlantSwordBesideKneel(true);
    }
    else if (State == EBlueCrystalKnightState::Phase2ArmRip)
    {
        if (NetActionCue.ActionState == static_cast<uint8>(State) && NetActionCue.StartServerTime > 0.0)
        {
            const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
            const double ServerNow = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
            ActionElapsed = FMath::Max(0.f, float(ServerNow - NetActionCue.StartServerTime));
        }
        else
        {
            ActionElapsed = 0.f;
        }
        bSkillImpactFired = false;
        bArmThrowLaunched = false;
        bSwordPullOutFXFired = false;
    }
    UpdateMovementSpeed();
}

void ABlueCrystalKnight::OnRep_Vitals()
{
    if (PassiveShieldFX)
    {
        const bool bShieldOwnerActive = !IsDead() && State != EBlueCrystalKnightState::KneelSurrender && !bArcaneFadingOut;
        PassiveShieldFX->SetShieldState(CurrentShield, MaxShield, bShieldOwnerActive);
    }
}

void ABlueCrystalKnight::OnRep_Phase2()
{
    if (bPhase2)
    {
        if (bAssetsLoaded)
        {
            ApplyPhase2VisualSever();
        }
        UpdateMovementSpeed();
    }
}

void ABlueCrystalKnight::OnRep_ActionCue()
{
    if (State==EBlueCrystalKnightState::KneelSurrender && NetActionCue.ActionState!=static_cast<uint8>(State)) return;
    if (NetActionCue.Serial == LastSeenActionSerial) return;
    LastSeenActionSerial = NetActionCue.Serial;
    if (NetActionCue.StartServerTime > 0.0)
    {
        const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
        const double ServerNow = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
        ActionElapsed = FMath::Max(0.f, float(ServerNow - NetActionCue.StartServerTime));
    }
    else
    {
        ActionElapsed = 0.f;
    }
    bSkillImpactFired = false;
    bSkillSecondImpactFired = false;
    bOathChimeFired = (ActionElapsed > 0.25f);
    bArmThrowLaunched = false;
    bSwordPullOutFXFired = false;
    bBasicSlashLungeLocked = false;
    BasicSlashLungeAppliedCM = 0.f;
    BasicSlashLungeTargetCM = 0.f;
    bLocalSwingAudioPlayed = (ActionElapsed > 0.25f);
    bLocalSecondSwingAudioPlayed = (ActionElapsed > 0.90f);
}

void ABlueCrystalKnight::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (State == EBlueCrystalKnightState::Dead)
    {
        if (GetNetMode() != NM_DedicatedServer)
        {
            // Stage 1 pre-ragdoll fracture animation (0..0.36s) or full budget-saturated collapse fallback (0..1.83s)
            if (bPreRagdollDeathAnimActive && !bDeathRagdollActive && !bDeathRagdollFrozen && DeathClip)
            {
                ActionElapsed += DeltaSeconds;
                const float DeathLen = FMath::Max(0.1f, DeathClip->GetPlayLength());
                if (auto* Anim = GetMesh() ? Cast<UBlueCrystalKnightAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr)
                {
                    Anim->SetAnimInputs(
                        EBlueCrystalKnightAnimState::Death, DeathClip.Get(), FMath::Min(ActionElapsed, DeathLen),
                        IdleClip.Get(), 0.f, WalkClip.Get(), 0.f, SprintClip.Get(), 0.f,
                        0.f, 0.f, 0.f, bPhase2, 0.08f);
                }
                if (ActionElapsed >= DeathLen)
                {
                    FreezeHybridRagdollPose(false);
                }
            }
            // Stage 2 live Chaos soft-body armored ragdoll: handoff speed limit + upright topple assist + collapse-gated settle ramp!
            else if (bDeathRagdollActive && !bDeathRagdollFrozen && GetMesh())
            {
                const float Dt = FMath::Max(0.f, DeltaSeconds);
                DeathRagdollElapsed += Dt;
                MonsterRagdollPhysics::AdvancePoweredDeathAnim(GetMesh(), HybridMuscleDecay, Dt);
                MonsterRagdollPhysics::LimitHandoffSpeed(GetMesh(), HybridHandoff, DeltaSeconds);
                if (HybridMuscleDecay.bEnabled)
                {
                    const bool bTorsoOnFloor = MonsterRagdollPhysics::IsTorsoGroundedForDecay(GetMesh(), TEXT("pelvis"), HybridMuscleDecay, 36.f);
                    MonsterRagdollPhysics::UpdateMuscleDecay(GetMesh(), HybridMuscleDecay, Dt, bTorsoOnFloor);
                }

                float PelvisAbove = 0.f, HeadAbove = 0.f;
                const float TorsoUpAbs = ComputeTorsoVerticality(PelvisAbove, HeadAbove);

                // Anti-vertical-lock safety: if torso is still upright after 0.85s, apply gentle overturning assist!
                if (DeathRagdollElapsed >= 0.85f && DeathRagdollElapsed <= 3.2f && TorsoUpAbs > 0.42f)
                {
                    const FVector ToppleImpulse = DeathToppleDir * (540.f * Dt);
                    for (const TCHAR* UpperBone : { TEXT("spine_02"), TEXT("spine_03"), TEXT("head") })
                    {
                        if (FBodyInstance* Body = GetMesh()->GetBodyInstance(UpperBone); Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
                        {
                            Body->AddImpulse(ToppleImpulse, true);
                        }
                    }
                    GetMesh()->WakeAllRigidBodies();
                }

                // Hold ultra-low damping until torso actually collapses flat (TorsoUpAbs < 0.42), then smoothly ramp settle damping!
                if (DeathRagdollElapsed > 0.85f && (TorsoUpAbs < 0.42f || DeathRagdollElapsed > 3.2f) && DeathSettleRamp < 1.f)
                {
                    DeathSettleRamp = FMath::Min(1.f, DeathSettleRamp + Dt / 0.95f);
                    const float LinDamp = HybridMuscleDecay.bEnabled
                        ? FMath::Lerp(0.68f, 1.30f, DeathSettleRamp)
                        : FMath::Lerp(0.04f, 0.55f, DeathSettleRamp);
                    const float AngDamp = HybridMuscleDecay.bEnabled
                        ? FMath::Lerp(2.30f, 3.60f, DeathSettleRamp)
                        : FMath::Lerp(0.08f, 1.35f, DeathSettleRamp);
                    if (const UPhysicsAsset* PA = GetMesh()->GetPhysicsAsset())
                    {
                        for (const USkeletalBodySetup* Setup : PA->SkeletalBodySetups)
                        {
                            if (!Setup || Setup->BoneName == TEXT("root")) continue;
                            if (FBodyInstance* Body = GetMesh()->GetBodyInstance(Setup->BoneName); Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
                            {
                                Body->LinearDamping = LinDamp;
                                Body->AngularDamping = AngDamp;
                                Body->UpdateDampingProperties();
                            }
                        }
                    }
                }
            }
        }
        return;
    }

    if (bArcaneFadingOut)
    {
        TickArcaneFadeVisuals(DeltaSeconds);
        if (State == EBlueCrystalKnightState::KneelSurrender)
        {
            ActionElapsed += DeltaSeconds;
        }
        TickPresentation(DeltaSeconds);
        return;
    }

    if (State == EBlueCrystalKnightState::KneelSurrender)
    {
        ActionElapsed += DeltaSeconds;
        if (HasAuthority() && TrialDialogueDelayRemaining > 0.f)
        {
            TrialDialogueDelayRemaining -= DeltaSeconds;
            if (TrialDialogueDelayRemaining <= 0.f)
            {
                TrialDialogueDelayRemaining = -1.f;
                // (Optional BrokenDaggerTrial dialogue handoff omitted until DungeonRandomEventNode publishes.)
            }
        }
        TickPresentation(DeltaSeconds);
        return;
    }

    JudgmentCooldownRemaining = FMath::Max(0.f, JudgmentCooldownRemaining - DeltaSeconds);
    CrystalVolleyCooldownRemaining = FMath::Max(0.f, CrystalVolleyCooldownRemaining - DeltaSeconds);
    WhirlwindCooldownRemaining = FMath::Max(0.f, WhirlwindCooldownRemaining - DeltaSeconds);
    BasicSlashCooldownRemaining = FMath::Max(0.f, BasicSlashCooldownRemaining - DeltaSeconds);

    TickShieldRegeneration(DeltaSeconds);
    if (IsBusy())
    {
        TickActiveSkill(DeltaSeconds);
    }
    else
    {
        UpdateMovementSpeed(DeltaSeconds);
    }
    TickPresentation(DeltaSeconds);
}

bool ABlueCrystalKnight::PrepareKnightPhysics(USkeletalMesh* InMesh, bool bApply)
{
    if (!InMesh) return false;
#if WITH_EDITOR
    const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
    if (Ref.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("head")) == INDEX_NONE) return false;

    const FString PkgPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Physics/PA_BlueCrystalKnight");
    UPackage* Pkg = CreatePackage(*PkgPath);
    if (!Pkg) return false;

    UPhysicsAsset* Asset = FindObject<UPhysicsAsset>(Pkg, TEXT("PA_BlueCrystalKnight"));
    if (!Asset)
    {
        Asset = NewObject<UPhysicsAsset>(Pkg, TEXT("PA_BlueCrystalKnight"), RF_Public | RF_Standalone | RF_Transactional);
        FAssetRegistryModule::AssetCreated(Asset);
    }

    // Dedicated Armored Soft-Body PhysicalMaterial (high floor grip 0.88, near-zero rubber bounce 0.04!)
    const TCHAR* PMPkgPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Physics/PM_BlueCrystalKnight_ArmoredSoft");
    UPhysicalMaterial* SoftPM = LoadObject<UPhysicalMaterial>(nullptr, TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Physics/PM_BlueCrystalKnight_ArmoredSoft.PM_BlueCrystalKnight_ArmoredSoft"));
    if (!SoftPM)
    {
        UPackage* PMPkg = CreatePackage(PMPkgPath);
        SoftPM = NewObject<UPhysicalMaterial>(PMPkg, TEXT("PM_BlueCrystalKnight_ArmoredSoft"), RF_Public | RF_Standalone | RF_Transactional);
        FAssetRegistryModule::AssetCreated(SoftPM);
    }
    if (SoftPM)
    {
        SoftPM->Modify();
        SoftPM->Friction = 0.88f;
        SoftPM->StaticFriction = 0.94f;
        SoftPM->Restitution = 0.04f;
        SoftPM->Density = 1.45f;
        SoftPM->bOverrideRestitutionCombineMode = true;
        SoftPM->RestitutionCombineMode = EFrictionCombineMode::Min;
        SoftPM->MarkPackageDirty();
    }

    TArray<FTransform> Frames = Ref.GetRefBonePose();
    for (int32 I = 0; I < Frames.Num(); ++I)
    {
        if (Ref.GetParentIndex(I) >= 0)
        {
            Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];
        }
    }

    Asset->Modify();
    Asset->SkeletalBodySetups.Reset();
    Asset->ConstraintSetup.Reset();
    Asset->CollisionDisableTable.Reset();
    Asset->SetPreviewMesh(InMesh);

    auto FinalizeBody = [&](USkeletalBodySetup* Body, float MassKg, bool bForBounds)
    {
        Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
        Body->PhysicsType = (Body->BoneName == TEXT("root")) ? PhysType_Kinematic : PhysType_Default;
        Body->bConsiderForBounds = bForBounds;
        Body->PhysMaterial = SoftPM;
        Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
        Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, (Body->BoneName == TEXT("root")) ? ECR_Ignore : ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
        Body->DefaultInstance.SetResponseToChannel(ECC_Camera, ECR_Ignore);
        Body->DefaultInstance.SetResponseToChannel(ECC_WorldStatic, ECR_Block);
        Body->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, ECR_Block);
        Body->DefaultInstance.SetCollisionEnabled((Body->BoneName == TEXT("root")) ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
        Body->DefaultInstance.SetMassOverride(MassKg, true);
        Body->DefaultInstance.bUseCCD = true;
        Body->DefaultInstance.LinearDamping = 0.06f;
        Body->DefaultInstance.AngularDamping = 0.14f;
        Body->DefaultInstance.PositionSolverIterationCount = 18;
        Body->DefaultInstance.VelocitySolverIterationCount = 10;
        Body->InvalidatePhysicsData();
        Body->CreatePhysicsMeshes();
        Asset->SkeletalBodySetups.Add(Body);
    };

    auto AddSphereBody = [&](const TCHAR* BoneName, float RadiusCm, const FVector& CompOffset, float MassKg, bool bForBounds)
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
        FinalizeBody(Body, MassKg, bForBounds);
    };

    auto AddBoxBody = [&](const TCHAR* BoneName, const FVector& ExtentsCm, const FVector& CompOffset, float MassKg, bool bForBounds)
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
        FinalizeBody(Body, MassKg, bForBounds);
    };

    auto AddCapsuleBody = [&](const TCHAR* StartBone, const TCHAR* EndBone, float RadiusCm, float MassKg)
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
            Cap.Length = FMath::Max(1.5f, Len - RadiusCm * 0.50f) * ScaleInv;
            Body->AggGeom.SphylElems.Add(Cap);
        }
        FinalizeBody(Body, MassKg, true);
    };

    // 19 Anatomically Aligned Armored Humanoid Bodies (heavy steel cuirass + supple hinged limbs!)
    AddSphereBody(TEXT("root"), 2.f, FVector::ZeroVector, 1.f, false);
    AddSphereBody(TEXT("pelvis"), 13.0f, FVector(0.f, 0.f, 2.f), 22.f, true);
    AddCapsuleBody(TEXT("spine_01"), TEXT("spine_02"), 11.5f, 11.f);
    AddCapsuleBody(TEXT("spine_02"), TEXT("spine_03"), 12.0f, 12.f);
    AddCapsuleBody(TEXT("spine_03"), TEXT("neck_01"),  12.5f, 14.f);
    AddCapsuleBody(TEXT("neck_01"),  TEXT("head"),      6.0f,  3.f);
    AddSphereBody(TEXT("head"), 9.5f, FVector(0.f, 0.f, 5.f),  6.5f, true);

    AddCapsuleBody(TEXT("upperarm_l"), TEXT("lowerarm_l"), 6.6f, 5.5f);
    AddCapsuleBody(TEXT("lowerarm_l"), TEXT("hand_l"),     5.6f, 3.8f);
    AddSphereBody(TEXT("hand_l"), 4.8f, FVector::ZeroVector, 1.8f, true);

    AddCapsuleBody(TEXT("upperarm_r"), TEXT("lowerarm_r"), 6.6f, 5.5f);
    AddCapsuleBody(TEXT("lowerarm_r"), TEXT("hand_r"),     5.6f, 3.8f);
    AddSphereBody(TEXT("hand_r"), 4.8f, FVector::ZeroVector, 1.8f, true);

    AddCapsuleBody(TEXT("thigh_l"), TEXT("calf_l"), 9.4f, 12.f);
    AddCapsuleBody(TEXT("calf_l"),  TEXT("foot_l"), 7.2f,  7.5f);
    AddBoxBody(TEXT("foot_l"), FVector(10.5f, 22.f, 8.f), FVector(0.f, 4.f, -3.f), 3.0f, true);

    AddCapsuleBody(TEXT("thigh_r"), TEXT("calf_r"), 9.4f, 12.f);
    AddCapsuleBody(TEXT("calf_r"),  TEXT("foot_r"), 7.2f,  7.5f);
    AddBoxBody(TEXT("foot_r"), FVector(10.5f, 22.f, 8.f), FVector(0.f, 4.f, -3.f), 3.0f, true);

    Asset->UpdateBodySetupIndexMap();

    // Anatomically Aligned Constraints with exact Frame1/Frame2 anchors (ZERO origin-collapse pop!)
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
            { TEXT("spine_03"),   TEXT("neck_01") },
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
        const FVector Fallback = Frames[BoneIdx].GetLocation() - Frames[ParentIdx].GetLocation();
        return Fallback.GetSafeNormal(UE_SMALL_NUMBER, CharUp);
    };

    for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
    {
        const FName Name = Asset->SkeletalBodySetups[I]->BoneName;
        if (Name == TEXT("root") || Name == TEXT("pelvis")) continue;

        const int32 Bone = Ref.FindBoneIndex(Name);
        int32 Parent = Ref.GetParentIndex(Bone);
        while (Parent >= 0)
        {
            const FName Cand = Ref.GetBoneName(Parent);
            if (Cand != TEXT("root") && Asset->FindBodyIndex(Cand) != INDEX_NONE) break;
            Parent = Ref.GetParentIndex(Parent);
        }
        if (Parent < 0) continue;
        const FName ParentName = Ref.GetBoneName(Parent);

        auto* Joint = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
        auto& C = Joint->DefaultInstance;
        C.JointName = Name;
        C.ConstraintBone1 = Name;
        C.ConstraintBone2 = ParentName;

        const FVector LongAxis = ChildDirForBone(Name, Bone, Parent);
        FVector HingeZ = CharLeft;
        if (FMath::Abs(FVector::DotProduct(LongAxis, HingeZ)) > 0.88f) HingeZ = CharUp;
        const FQuat JointWorldRot = FRotationMatrix::MakeFromXZ(LongAxis, HingeZ).ToQuat();
        FQuat ParentFrameRot = JointWorldRot;

        FVector Limits(34.f, 28.f, 24.f); // Weighted armored spine — organic heavy plate slump without rubber noodling!
        const FString N = Name.ToString();
        if (N.StartsWith(TEXT("thigh_")))
        {
            const FVector BendAxis = JointWorldRot.GetAxisZ();
            const FQuat PosQ(BendAxis, FMath::DegreesToRadians(22.f));
            const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-22.f));
            const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), CharFwd)) ? PosQ : NegQ;
            ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
            Limits = FVector(80.f, 56.f, 40.f);
        }
        else if (N.StartsWith(TEXT("calf_")))
        {
            const FVector BendAxis = JointWorldRot.GetAxisZ();
            const FQuat PosQ(BendAxis, FMath::DegreesToRadians(56.f));
            const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-56.f));
            const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), -CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), -CharFwd)) ? PosQ : NegQ;
            ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
            Limits = FVector(60.f, 14.f, 14.f);
        }
        else if (N.StartsWith(TEXT("foot_")))
        {
            Limits = FVector(48.f, 30.f, 24.f);
        }
        else if (N.StartsWith(TEXT("upperarm_")))
        {
            Limits = FVector(100.f, 82.f, 58.f);
        }
        else if (N.StartsWith(TEXT("lowerarm_")))
        {
            const FVector BendAxis = JointWorldRot.GetAxisZ();
            const FQuat PosQ(BendAxis, FMath::DegreesToRadians(50.f));
            const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-50.f));
            const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), CharFwd)) ? PosQ : NegQ;
            ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
            Limits = FVector(58.f, 20.f, 28.f);
        }
        else if (N.StartsWith(TEXT("hand_")))
        {
            Limits = FVector(55.f, 40.f, 35.f);
        }
        else if (Name == TEXT("head") || Name == TEXT("neck_01"))
        {
            Limits = FVector(46.f, 42.f, 38.f);
        }

        const FTransform Anchor1(JointWorldRot, Frames[Bone].GetLocation());
        const FTransform Anchor2(ParentFrameRot, Frames[Bone].GetLocation());
        C.SetRefFrame(EConstraintFrame::Frame1, Anchor1.GetRelativeTransform(Frames[Bone]));
        C.SetRefFrame(EConstraintFrame::Frame2, Anchor2.GetRelativeTransform(Frames[Parent]));
        C.SetLinearXLimit(LCM_Locked, 0.f);
        C.SetLinearYLimit(LCM_Locked, 0.f);
        C.SetLinearZLimit(LCM_Locked, 0.f);
        C.SetAngularSwing1Limit(ACM_Limited, Limits.X);
        C.SetAngularSwing2Limit(ACM_Limited, Limits.Y);
        C.SetAngularTwistLimit(ACM_Limited, Limits.Z);
        C.ProfileInstance.ConeLimit.bSoftConstraint = true;
        C.ProfileInstance.ConeLimit.Stiffness = 75.f;
        C.ProfileInstance.ConeLimit.Damping = 12.f;
        C.ProfileInstance.TwistLimit.bSoftConstraint = true;
        C.ProfileInstance.TwistLimit.Stiffness = 65.f;
        C.ProfileInstance.TwistLimit.Damping = 10.f;
        C.SetDisableCollision(true);

        Asset->ConstraintSetup.Add(Joint);
        Asset->DisableCollision(I, Asset->FindBodyIndex(ParentName));
    }

    // Disable Ref-Pose Overlapping Pairs so Chaos NEVER depenetration-pops on frame 0!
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
        OutCenter = Box.IsValid ? Box.GetCenter() : T.GetLocation();
        OutRadius = Box.IsValid ? float(Box.GetExtent().Size()) : 4.f;
    };

    const int32 NumBodies = Asset->SkeletalBodySetups.Num();
    TArray<FVector> Centers; Centers.SetNum(NumBodies);
    TArray<float> Radii;     Radii.SetNum(NumBodies);
    for (int32 I = 0; I < NumBodies; ++I) ComputeBodyRefSphere(Asset->SkeletalBodySetups[I], Centers[I], Radii[I]);
    for (int32 I = 0; I < NumBodies; ++I)
    {
        for (int32 J = I + 1; J < NumBodies; ++J)
        {
            const FName NA = Asset->SkeletalBodySetups[I]->BoneName;
            const FName NB = Asset->SkeletalBodySetups[J]->BoneName;
            if (NA == TEXT("root") || NB == TEXT("root") || FVector::DistSquared(Centers[I], Centers[J]) < FMath::Square(Radii[I] + Radii[J] + 3.5f))
            {
                Asset->DisableCollision(I, J);
            }
        }
    }

    Asset->UpdateBoundsBodiesArray();
    Asset->MarkPackageDirty();
    if (bApply)
    {
        InMesh->SetPhysicsAsset(Asset);
        InMesh->SetEnablePerPolyCollision(false);
        InMesh->MarkPackageDirty();
    }
    UE_LOG(LogTemp, Display, TEXT("KNIGHT_PHYSICS_BUILT asset=%s bodies=%d constraints=%d"),
        *Asset->GetPathName(), Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
    return true;
#else
    return false;
#endif
}
