#include "GantryWinchJuggernautBoss.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "MonsterMeleeFootwork.h"

#include "GantryWinchJuggernautAnimInstance.h"
#include "GantryWinchJuggernautAttacks.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidRagdollBudget.h"
#include "M66CorpseSurface.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCoreStats.h"
#include "../Movement/EntityBodyContact.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkinWeightVertexBuffer.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundBase.h"
#if WITH_EDITOR
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshModel.h"
#endif

namespace GantryJuggernautAssets
{
constexpr const TCHAR* SkeletalMeshPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Meshes/SK_GantryWinchJuggernaut.SK_GantryWinchJuggernaut");
constexpr const TCHAR* CorpsePhysicsAssetPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Meshes/PA_GantryWinchJuggernaut_Corpse.PA_GantryWinchJuggernaut_Corpse");
constexpr const TCHAR* CorpsePhysMatPkgPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Physics/PM_GantryJuggernaut_HeavyIron");
constexpr const TCHAR* CorpsePhysMatAssetPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Physics/PM_GantryJuggernaut_HeavyIron.PM_GantryJuggernaut_HeavyIron");
constexpr const TCHAR* MaterialPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Materials/M_GantryWinchJuggernaut.M_GantryWinchJuggernaut");
constexpr const TCHAR* FurnaceCoreMaterialPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Materials/M_GantryWinchJuggernaut_FurnaceCore.M_GantryWinchJuggernaut_FurnaceCore");
constexpr const TCHAR* FurnaceFlameMaterialPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Materials/M_GantryWinchJuggernaut_FurnaceFlame.M_GantryWinchJuggernaut_FurnaceFlame");
constexpr const TCHAR* FurnaceEmberMaterialPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Materials/M_GantryWinchJuggernaut_FurnaceEmber.M_GantryWinchJuggernaut_FurnaceEmber");
constexpr const TCHAR* FurnaceFireNiagaraPath =
	TEXT("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire.NS_CampfireTorchFire");
constexpr const TCHAR* EmberSphereMeshPath =
	TEXT("/Engine/BasicShapes/Sphere.Sphere");
constexpr const TCHAR* AIControllerClassPath =
	TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C");
constexpr const TCHAR* ImpactSfxPath =
	TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");

constexpr const TCHAR* AnimIdlePath         = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_Idle.A_Juggernaut_Idle");
constexpr const TCHAR* AnimMovePath         = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_Move.A_Juggernaut_Move");
constexpr const TCHAR* AnimHookSweepPath    = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_HookSweep.A_Juggernaut_HookSweep");
constexpr const TCHAR* AnimCrusherSlamPath  = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_CrusherSlam.A_Juggernaut_CrusherSlam");
constexpr const TCHAR* AnimFurnaceEruptPath = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_FurnaceErupt.A_Juggernaut_FurnaceErupt");
constexpr const TCHAR* AnimFireballCastPath = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_FireballCast.A_Juggernaut_FireballCast");
constexpr const TCHAR* AnimHitPath          = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_Hit.A_Juggernaut_Hit");
constexpr const TCHAR* AnimStaggerPath      = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_Stagger.A_Juggernaut_Stagger");
constexpr const TCHAR* AnimDeathPath        = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Animations/A_Juggernaut_Death.A_Juggernaut_Death");

// Exact frame-locked combat & ragdoll handoff timings (matched to 60fps Blender V3 clips!)
constexpr float HookSweepDurationSec      = 1.60f;
constexpr float HookSweepHitStartSec      = 0.56f;
constexpr float HookSweepHitEndSec        = 0.78f;
constexpr float CrusherSlamDurationSec    = 1.533f;
constexpr float CrusherSlamImpactSec      = 0.73f;
constexpr float FurnaceEruptDurationSec   = 2.30f;
constexpr float FurnaceTelegraphSpawnSec  = 0.25f; // Ground red circles appear BEFORE boulders erupt at 0.72 / 0.90 / 1.08s!
constexpr float FurnaceBoulderBlastRadCm  = 220.f;
constexpr float FurnaceOilRadiusCm        = 215.f;
constexpr float FurnaceOilDurationSec     = 8.0f;  // Exact 8s residual Hot Oil burning ground (+1 Burn/0.5s!)
constexpr float FireballCastDurationSec   = 2.30f;
constexpr float FireballChargeStartSec    = 0.20f;
constexpr float FireballChargeDurationSec = 1.50f; // Exact 1.50s aimed charge before launch at 1.70s!
constexpr float FireballLaunchSec         = FireballChargeStartSec + FireballChargeDurationSec;
constexpr float FireballExplosionRadCm    = 320.f; // 1.52x player fireball baseline (210 cm)!
constexpr float HitClipDurationSec        = 0.50f;
constexpr float DeathClipDurationSec      = 1.80f;
constexpr float DeathRagdollLeadSec       = 0.24f; // Crisp furnace-blowout recoil handoff (starts 100% inside joint limits, ZERO frame-0 snap!)

// Miner Standard Attack Reach tolerances (MinerZombie.cpp + AbyssalChoirMatriarch.md Reach V1)
constexpr float TriggerMarginCm           = 10.f;  // Trigger = AttackDistance(Base) - 10 cm
constexpr float MeleeReachGraceCm         = 30.f;  // Settlement max = AttackDistance(Base) + 30 cm (never triggers!)
constexpr float StopReadyMarginCm         = 40.f;  // Ready stop = AttackDistance(Base) - 40 cm
constexpr float StopCooldownMarginCm      = 35.f;  // Cooldown hold stop = AttackDistance(Base) - 35 cm
constexpr float BlockedStopRangeCm        = 165.f; // Shrink stop range to sidestep pillars/cover cleanly outside giant body envelope
constexpr float MaxFeetDeltaZCm           = 145.f; // Strict Miner standard vertical feet delta gate
constexpr float TriggerFacingDot          = 0.64f; // Must face target within ~50 deg to start attack
constexpr float HookSweepHitDot           = 0.18f; // Wide ~160 deg horizontal crane-hook cleave
constexpr float CrusherSlamHitDot         = 0.72f; // Focused frontal overhead crusher smash
constexpr int32 FurnaceEmberCount         = 16;    // 1-DC rising glowing embers ISM inside belly furnace
} // namespace GantryJuggernautAssets

AGantryWinchJuggernautBoss::AGantryWinchJuggernautBoss(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	bAlwaysRelevant = true;
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	Tags.AddUnique(TEXT("DungeonBoss"));
	Tags.AddUnique(TEXT("Boss"));
	Tags.AddUnique(TEXT("KnockdownImmune"));

	if (UClass* AICls = StaticLoadClass(AAIController::StaticClass(), nullptr, GantryJuggernautAssets::AIControllerClassPath))
	{
		AIControllerClass = AICls;
	}
	else
	{
		AIControllerClass = AMonsterAIController::StaticClass();
	}

	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;

	// Broad industrial juggernaut capsule (R=76 cm, HH=148 cm -> 296 cm height).
	// Capsule ignores ECC_Visibility so firearm/bow traces reach SK_GantryWinchJuggernaut PhysicsAsset & belly furnace weakspot!
	UCapsuleComponent* Cap = GetCapsuleComponent();
	Cap->InitCapsuleSize(CapsuleRadius, CapsuleHalfHeight);
	Cap->SetCollisionProfileName(TEXT("Pawn"));
	Cap->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Cap->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);

	if (UMonsterCharacterMovementComponent* Move = Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement()))
	{
		Move->ConfigureWideBodyStairs(62.f, 204.f);
		Move->bOrientRotationToMovement = true;
		Move->GetNavMovementProperties()->bUseAccelerationForPaths = true;
		Move->RotationRate = FRotator(0.f, 280.f, 0.f);
		Move->MaxWalkSpeed = MoveSpeed;
		Move->MaxAcceleration = 980.f;
		Move->BrakingDecelerationWalking = 1100.f;
	}

	// Mount SK_GantryWinchJuggernaut (-Y Front -> Yaw=-90 deg aligns 0 deg to Actor +X; Z=-148 places soles flush at Z=0!)
	USkeletalMeshComponent* SkelMesh = GetMesh();
	SkelMesh->SetRelativeLocation(FVector(0.f, 0.f, -CapsuleHalfHeight));
	SkelMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	SkelMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	SkelMesh->SetCollisionObjectType(ECC_Pawn);
	SkelMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	SkelMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	SkelMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	SkelMesh->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	SkelMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	SkelMesh->SetGenerateOverlapEvents(false);
	SkelMesh->bReceivesDecals = false;
	SkelMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	SkelMesh->SetAnimInstanceClass(UGantryWinchJuggernautAnimInstance::StaticClass());
	SkelMesh->SetDisablePostProcessBlueprint(true);
	SkelMesh->SetBoundsScale(1.75f);
	SkelMesh->bEnableUpdateRateOptimizations = true;
	SkelMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;

	// Attach cleanly to SkelMesh in constructor (snapped to live `winch_core` socket in EnsureAssetsLoaded -> zero spawn warnings!)
	CoreWeakpointSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CoreWeakpointSphere"));
	CoreWeakpointSphere->SetupAttachment(SkelMesh);
	CoreWeakpointSphere->InitSphereRadius(36.f);
	CoreWeakpointSphere->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	CoreWeakpointSphere->SetCollisionObjectType(ECC_Pawn);
	CoreWeakpointSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	CoreWeakpointSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	CoreWeakpointSphere->SetGenerateOverlapEvents(false);
	CoreWeakpointSphere->SetCanEverAffectNavigation(false);

	// Shadowless Molten-Amber Belly Furnace Light (explicitly disabled on Dedicated Server!)
	FurnaceGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FurnaceGlowLight"));
	FurnaceGlowLight->SetupAttachment(SkelMesh);
	FurnaceGlowLight->SetUsingAbsoluteRotation(true);
	FurnaceGlowLight->SetCastShadows(false);
	FurnaceGlowLight->SetCastVolumetricShadow(false);
	FurnaceGlowLight->SetIntensityUnits(ELightUnits::Candelas);
	FurnaceGlowLight->SetIntensity(9.0f);
	FurnaceGlowLight->SetAttenuationRadius(480.f);
	FurnaceGlowLight->SetSourceRadius(16.f);
	FurnaceGlowLight->SetLightColor(FLinearColor(1.0f, 0.44f, 0.08f));
	FurnaceGlowLight->SetUseInverseSquaredFalloff(false);
	FurnaceGlowLight->SetLightFalloffExponent(6.5f);
	FurnaceGlowLight->SetVolumetricScatteringIntensity(0.f);
	FurnaceGlowLight->MaxDrawDistance = 4500.f;
	FurnaceGlowLight->MaxDistanceFadeRange = 600.f;

	// Live Burning Niagara Fire inside Belly Furnace (world-up buoyancy, zero Dedicated Server cost!)
	FurnaceFireVFX = CreateDefaultSubobject<UNiagaraComponent>(TEXT("FurnaceFireVFX"));
	FurnaceFireVFX->SetupAttachment(SkelMesh);
	FurnaceFireVFX->SetUsingAbsoluteRotation(true);
	FurnaceFireVFX->SetRelativeScale3D(FVector(0.56f, 0.56f, 0.64f));
	FurnaceFireVFX->SetAutoActivate(false);
	FurnaceFireVFX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FurnaceFireVFX->SetCanEverAffectNavigation(false);
	FurnaceFireVFX->SetCastShadow(false);
	FurnaceFireVFX->bAffectDistanceFieldLighting = false;
	FurnaceFireVFX->SetVisibleInRayTracing(false);
	FurnaceFireVFX->SetCullDistance(5500.f);

	// 1-DC Rising Glowing Furnace Embers ISM (zero Dedicated Server cost!)
	FurnaceEmbersISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("FurnaceEmbersISM"));
	FurnaceEmbersISM->SetupAttachment(SkelMesh);
	FurnaceEmbersISM->SetUsingAbsoluteRotation(true);
	FurnaceEmbersISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FurnaceEmbersISM->SetCanEverAffectNavigation(false);
	FurnaceEmbersISM->SetCastShadow(false);
	FurnaceEmbersISM->bReceivesDecals = false;
	FurnaceEmbersISM->bAffectDistanceFieldLighting = false;
	FurnaceEmbersISM->SetVisibleInRayTracing(false);
	FurnaceEmbersISM->SetCullDistance(4500.f);
	FurnaceEmbersISM->SetGenerateOverlapEvents(false);

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("Combat"));
	CreateDefaultSubobject<UCombatStatusFormula>(TEXT("CombatStatus"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
}

void AGantryWinchJuggernautBoss::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AGantryWinchJuggernautBoss, MaxHealth);
	DOREPLIFETIME(AGantryWinchJuggernautBoss, Health);
	DOREPLIFETIME(AGantryWinchJuggernautBoss, State);
	DOREPLIFETIME(AGantryWinchJuggernautBoss, ActionSerial);
}

void AGantryWinchJuggernautBoss::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	auto AddPath = [&Out](const TCHAR* P)
	{
		const FSoftObjectPath SP(P);
		if (SP.IsValid()) Out.AddUnique(SP);
	};
	AddPath(GantryJuggernautAssets::SkeletalMeshPath);
	AddPath(GantryJuggernautAssets::CorpsePhysicsAssetPath);
	AddPath(GantryJuggernautAssets::CorpsePhysMatAssetPath);
	AddPath(GantryJuggernautAssets::AnimIdlePath);
	AddPath(GantryJuggernautAssets::AnimMovePath);
	AddPath(GantryJuggernautAssets::AnimHookSweepPath);
	AddPath(GantryJuggernautAssets::AnimCrusherSlamPath);
	AddPath(GantryJuggernautAssets::AnimFurnaceEruptPath);
	AddPath(GantryJuggernautAssets::AnimFireballCastPath);
	AddPath(GantryJuggernautAssets::AnimHitPath);
	AddPath(GantryJuggernautAssets::AnimStaggerPath);
	AddPath(GantryJuggernautAssets::AnimDeathPath);
	if (bIncludeVisuals)
	{
		AddPath(GantryJuggernautAssets::MaterialPath);
		AddPath(GantryJuggernautAssets::FurnaceCoreMaterialPath);
		AddPath(GantryJuggernautAssets::FurnaceFlameMaterialPath);
		AddPath(GantryJuggernautAssets::FurnaceEmberMaterialPath);
		AddPath(GantryJuggernautAssets::FurnaceFireNiagaraPath);
		AddPath(GantryJuggernautAssets::ImpactSfxPath);
	}
	AGantrySlagBoulderProjectile::GatherAssetPaths(Out, bIncludeVisuals);
	AGantryEmpoweredFireball::GatherAssetPaths(Out, bIncludeVisuals);
}

void AGantryWinchJuggernautBoss::EnsureAssetsLoaded()
{
	const bool bDedicated = (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer());

	if (!BodyMeshAsset)             BodyMeshAsset             = LoadObject<USkeletalMesh>(nullptr, GantryJuggernautAssets::SkeletalMeshPath);
	if (!CorpsePhysicsAsset)        CorpsePhysicsAsset        = LoadObject<UPhysicsAsset>(nullptr, GantryJuggernautAssets::CorpsePhysicsAssetPath);
	if (!bDedicated)
	{
		if (!BodyMaterialAsset)         BodyMaterialAsset         = LoadObject<UMaterialInterface>(nullptr, GantryJuggernautAssets::MaterialPath);
		if (!FurnaceCoreMaterialAsset)  FurnaceCoreMaterialAsset  = LoadObject<UMaterialInterface>(nullptr, GantryJuggernautAssets::FurnaceCoreMaterialPath);
		if (!FurnaceFlameMaterialAsset) FurnaceFlameMaterialAsset = LoadObject<UMaterialInterface>(nullptr, GantryJuggernautAssets::FurnaceFlameMaterialPath);
		if (!FurnaceEmberMaterialAsset) FurnaceEmberMaterialAsset = LoadObject<UMaterialInterface>(nullptr, GantryJuggernautAssets::FurnaceEmberMaterialPath);
		if (!FurnaceFireSystemAsset)    FurnaceFireSystemAsset    = LoadObject<UNiagaraSystem>(nullptr, GantryJuggernautAssets::FurnaceFireNiagaraPath);
		if (!ImpactSfxAsset)            ImpactSfxAsset            = LoadObject<USoundBase>(nullptr, GantryJuggernautAssets::ImpactSfxPath);
	}
	if (!ClipIdle)                  ClipIdle                  = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimIdlePath);
	if (!ClipMove)                  ClipMove                  = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimMovePath);
	if (!ClipHookSweep)             ClipHookSweep             = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimHookSweepPath);
	if (!ClipCrusherSlam)           ClipCrusherSlam           = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimCrusherSlamPath);
	if (!ClipFurnaceErupt)          ClipFurnaceErupt          = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimFurnaceEruptPath);
	if (!ClipFireballCast)          ClipFireballCast          = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimFireballCastPath);
	if (!ClipHit)                   ClipHit                   = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimHitPath);
	if (!ClipStagger)               ClipStagger               = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimStaggerPath);
	if (!ClipDeath)                 ClipDeath                 = LoadObject<UAnimSequence>(nullptr, GantryJuggernautAssets::AnimDeathPath);

	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		if (BodyMeshAsset && SkelMesh->GetSkeletalMeshAsset() != BodyMeshAsset)
		{
			SkelMesh->SetSkeletalMeshAsset(BodyMeshAsset);
		}
		if (SkelMesh->GetAnimationMode() != EAnimationMode::AnimationBlueprint
			|| SkelMesh->GetAnimClass() != UGantryWinchJuggernautAnimInstance::StaticClass()
			|| !Cast<UGantryWinchJuggernautAnimInstance>(SkelMesh->GetAnimInstance()))
		{
			SkelMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
			SkelMesh->SetAnimInstanceClass(UGantryWinchJuggernautAnimInstance::StaticClass());
			SkelMesh->InitAnim(true);
		}

		// Slot 0: Riveted Cast-Iron Body + Sapphire Dorsal Crystals
		if (BodyMaterialAsset && !BodyMID)
		{
			if (!bDedicated)
			{
				BodyMID = UMaterialInstanceDynamic::Create(BodyMaterialAsset, this);
				SkelMesh->SetMaterial(0, BodyMID);
			}
			else
			{
				SkelMesh->SetMaterial(0, BodyMaterialAsset);
			}
		}

		// Slot 1: Re-Engineered 3D Belly Furnace Core (charred coal + incandescent magma veins!)
		if (FurnaceCoreMaterialAsset && SkelMesh->GetNumMaterials() > 1 && !FurnaceCoreMID)
		{
			if (!bDedicated)
			{
				FurnaceCoreMID = UMaterialInstanceDynamic::Create(FurnaceCoreMaterialAsset, this);
				SkelMesh->SetMaterial(1, FurnaceCoreMID);
			}
			else
			{
				SkelMesh->SetMaterial(1, FurnaceCoreMaterialAsset);
			}
		}

		// Slot 2: Volumetric Animated 3D Roaring Belly Flame Tongues behind iron grate bars!
		if (FurnaceFlameMaterialAsset && SkelMesh->GetNumMaterials() > 2 && !FurnaceFlameMID)
		{
			if (!bDedicated)
			{
				FurnaceFlameMID = UMaterialInstanceDynamic::Create(FurnaceFlameMaterialAsset, this);
				SkelMesh->SetMaterial(2, FurnaceFlameMID);
			}
			else
			{
				SkelMesh->SetMaterial(2, FurnaceFlameMaterialAsset);
			}
		}

		// Re-snap weakspot, furnace light, burning Niagara fire, & embers ISM onto live `winch_core` bone!
		const FName CoreSocket(TEXT("winch_core"));
		if (SkelMesh->DoesSocketExist(CoreSocket))
		{
			if (CoreWeakpointSphere)
			{
				CoreWeakpointSphere->AttachToComponent(SkelMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, CoreSocket);
			}
			if (FurnaceGlowLight)
			{
				FurnaceGlowLight->AttachToComponent(SkelMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, CoreSocket);
				FurnaceGlowLight->SetUsingAbsoluteRotation(true);
				FurnaceGlowLight->SetWorldRotation(FRotator::ZeroRotator);
				FurnaceGlowLight->SetRelativeLocation(FVector(0.f, -20.f, 0.f));
			}
			if (FurnaceFireVFX)
			{
				FurnaceFireVFX->AttachToComponent(SkelMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, CoreSocket);
				FurnaceFireVFX->SetUsingAbsoluteRotation(true);
				FurnaceFireVFX->SetWorldRotation(FRotator::ZeroRotator);
				FurnaceFireVFX->SetRelativeLocation(FVector(0.f, 4.f, -15.f));
				FurnaceFireVFX->SetRelativeScale3D(FVector(0.56f, 0.56f, 0.64f));
			}
			if (FurnaceEmbersISM)
			{
				FurnaceEmbersISM->AttachToComponent(SkelMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, CoreSocket);
				FurnaceEmbersISM->SetUsingAbsoluteRotation(true);
				FurnaceEmbersISM->SetWorldRotation(FRotator::ZeroRotator);
				FurnaceEmbersISM->SetRelativeLocation(FVector::ZeroVector);
			}
		}

		// Keep animated socket/weakspot bone transforms live on Authority Server!
		if (HasAuthority())
		{
			SkelMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			SkelMesh->bEnableUpdateRateOptimizations = false;
		}
	}
}

void AGantryWinchJuggernautBoss::InitVisualsLocal()
{
	const bool bDedicated = (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer());
	if (bDedicated)
	{
		if (FurnaceGlowLight)
		{
			FurnaceGlowLight->SetIntensity(0.f);
			FurnaceGlowLight->SetVisibility(false);
			FurnaceGlowLight->SetComponentTickEnabled(false);
		}
		if (FurnaceFireVFX)
		{
			FurnaceFireVFX->DeactivateImmediate();
			FurnaceFireVFX->SetVisibility(false);
			FurnaceFireVFX->SetComponentTickEnabled(false);
		}
		if (FurnaceEmbersISM)
		{
			FurnaceEmbersISM->ClearInstances();
			FurnaceEmbersISM->SetVisibility(false);
			FurnaceEmbersISM->SetComponentTickEnabled(false);
		}
		return;
	}

	if (FurnaceGlowLight)
	{
		FurnaceGlowLight->SetVisibility(true);
	}
	if (FurnaceFireVFX && FurnaceFireSystemAsset)
	{
		if (FurnaceFireVFX->GetAsset() != FurnaceFireSystemAsset)
		{
			FurnaceFireVFX->SetAsset(FurnaceFireSystemAsset);
		}
		FurnaceFireVFX->SetVisibility(true);
		if (!IsDead() && !FurnaceFireVFX->IsActive())
		{
			FurnaceFireVFX->Activate(true);
		}
	}
	if (FurnaceEmbersISM && !bEmbersInitialized)
	{
		if (UStaticMesh* SphereMesh = LoadObject<UStaticMesh>(nullptr, GantryJuggernautAssets::EmberSphereMeshPath))
		{
			FurnaceEmbersISM->SetStaticMesh(SphereMesh);
		}
		if (FurnaceEmberMaterialAsset)
		{
			FurnaceEmbersISM->SetMaterial(0, FurnaceEmberMaterialAsset);
		}
		FurnaceEmbersISM->ClearInstances();
		for (int32 I = 0; I < GantryJuggernautAssets::FurnaceEmberCount; ++I)
		{
			FurnaceEmbersISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(0.001f)), false);
		}
		FurnaceEmbersISM->SetVisibility(true);
		bEmbersInitialized = true;
	}
}

void AGantryWinchJuggernautBoss::BeginPlay()
{
	Super::BeginPlay();

	EnsureAssetsLoaded();
	InitVisualsLocal();

	HomeLocation = GetActorLocation();
	if (HasAuthority())
	{
		MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Health = MaxHealth;
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = MoveSpeed;
	}
	if (Combat)
	{
		Combat->RegisterInterruptHandler([this](float Sec) { HandleInterrupt(Sec); });
	}

	if (State == EGantryJuggernautState::Dead || Health <= 0.f)
	{
		BeginDeathPresentationLocal();
		ExtinguishFurnacePresentationLocal(1.0f);
	}

	LastPresentedState = State;
	LastSeenActionSerial = ActionSerial;
	PushAnimStateToInstance(0.0f);
}

void AGantryWinchJuggernautBoss::EndPlay(const EEndPlayReason::Type Reason)
{
	CancelActiveFireballAuthority();
	ReleaseDeathRagdollBudget();
	Super::EndPlay(Reason);
}

bool AGantryWinchJuggernautBoss::IsWeakpointHit(const FHitResult& Hit) const
{
	if (IsDead())
	{
		return false;
	}
	if (Hit.GetComponent() == CoreWeakpointSphere)
	{
		return true;
	}
	const FName Bone = Hit.BoneName;
	return Bone == FName(TEXT("winch_core"));
}

bool AGantryWinchJuggernautBoss::IsBusy() const
{
	return IsDead()
		|| IsControlled()
		|| State == EGantryJuggernautState::HookSweep
		|| State == EGantryJuggernautState::CrusherSlam
		|| State == EGantryJuggernautState::FurnaceBarrage
		|| State == EGantryJuggernautState::FireballCast;
}

float AGantryWinchJuggernautBoss::FeetDeltaZ(const AActor* Other) const
{
	if (!IsValid(Other))
	{
		return TNumericLimits<float>::Max();
	}
	const float MyFeetZ = GetActorLocation().Z - CapsuleHalfHeight;
	float OtherFeetZ = Other->GetActorLocation().Z;
	if (const ACharacter* OtherChar = Cast<ACharacter>(Other))
	{
		if (const UCapsuleComponent* OtherCap = OtherChar->GetCapsuleComponent())
		{
			OtherFeetZ -= OtherCap->GetScaledCapsuleHalfHeight();
		}
	}
	return FMath::Abs(MyFeetZ - OtherFeetZ);
}

bool AGantryWinchJuggernautBoss::HasMeleeSight(const AActor* Actor) const
{
	UWorld* World = GetWorld();
	if (!IsValid(Actor) || !World)
	{
		return false;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(GantryJuggernautMeleeSight), false, this);
	Params.AddIgnoredActor(Actor);
	if (const APawn* TargetPawn = Cast<APawn>(Actor))
	{
		if (const AActor* ContactBody = MonsterTargeting::ContactBody(TargetPawn))
		{
			Params.AddIgnoredActor(ContactBody);
		}
	}
	TArray<AActor*> Attached;
	Actor->GetAttachedActors(Attached, true, true);
	if (!Attached.IsEmpty())
	{
		Params.AddIgnoredActors(Attached);
	}

	const FVector BossLoc = GetActorLocation();
	const float BossFeetZ = BossLoc.Z - CapsuleHalfHeight;
	FVector TargetAim = Actor->GetActorLocation();
	if (const ACharacter* TargetChar = Cast<ACharacter>(Actor))
	{
		if (const UCapsuleComponent* Cap = TargetChar->GetCapsuleComponent())
		{
			TargetAim.Z = (TargetChar->GetActorLocation().Z - Cap->GetScaledCapsuleHalfHeight()) + 120.f;
		}
	}

	auto RayClear = [&](const FVector& Start) -> bool
	{
		FHitResult Hit;
		if (!World->LineTraceSingleByChannel(Hit, Start, TargetAim, ECC_Visibility, Params))
		{
			return true;
		}
		const AActor* Blocker = Hit.GetActor();
		if (!Blocker)
		{
			return false;
		}
		if (Blocker == Actor || Blocker->GetOwner() == Actor || Blocker->GetAttachParentActor() == Actor)
		{
			return true;
		}
		if (const APawn* BlockerPawn = Cast<APawn>(Blocker);
			BlockerPawn && !BlockerPawn->IsPlayerControlled() && BlockerPawn->FindComponentByClass<UMonsterCombatComponent>())
		{
			return true;
		}
		if (Blocker->GetClass()->GetFName() == FName(TEXT("DungeonRandomEventNode")))
		{
			return true;
		}
		return false;
	};

	// Miner Standard dual-height melee LoS (+140 cm chest & +168 cm eye height above Boss feet!)
	return RayClear(FVector(BossLoc.X, BossLoc.Y, BossFeetZ + 140.f))
		|| RayClear(FVector(BossLoc.X, BossLoc.Y, BossFeetZ + 168.f));
}

bool AGantryWinchJuggernautBoss::HasRangedSight(const AActor* Actor) const
{
	UWorld* World = GetWorld();
	if (!IsValid(Actor) || !World)
	{
		return false;
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GantryJuggernautRangedSight), false, this);
	Params.AddIgnoredActor(Actor);
	const FVector BossLoc = GetActorLocation();
	const float BossFeetZ = BossLoc.Z - CapsuleHalfHeight;
	const FVector Start(BossLoc.X, BossLoc.Y, BossFeetZ + 225.f);
	const FVector End = Actor->GetActorLocation() + FVector(0.f, 0.f, 30.f);
	FHitResult Hit;
	if (!World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		return true;
	}
	const AActor* Blocker = Hit.GetActor();
	if (!Blocker || Blocker == Actor || Blocker->GetOwner() == Actor)
	{
		return true;
	}
	if (const APawn* BlockerPawn = Cast<APawn>(Blocker);
		BlockerPawn && !BlockerPawn->IsPlayerControlled() && BlockerPawn->FindComponentByClass<UMonsterCombatComponent>())
	{
		return true;
	}
	return false;
}

float AGantryWinchJuggernautBoss::ActiveAttackBaseRange() const
{
	const bool bHookReady = (HookSweepCooldownRemaining <= 0.f);
	const bool bSlamReady = (CrusherSlamCooldownRemaining <= 0.f);
	if (bHookReady && bSlamReady)
	{
		return bPreferCrusherNext ? CrusherSlamBaseRangeCm : HookSweepBaseRangeCm;
	}
	if (bSlamReady)
	{
		return CrusherSlamBaseRangeCm;
	}
	if (bHookReady)
	{
		return HookSweepBaseRangeCm;
	}
	return bPreferCrusherNext ? CrusherSlamBaseRangeCm : HookSweepBaseRangeCm;
}

float AGantryWinchJuggernautBoss::CombatStoppingRange() const
{
	// Miner Standard dynamic StopRange (MinerZombie.cpp + AbyssalChoirMatriarch.md Reach V1):
	// - Shrink safely to 125 cm when cover/pillar blocks LoS so Boss sidesteps cleanly!
	// - Ready attack: AttackDistance(Base) - 40 cm (strictly inside TriggerDist = AttackDistance - 10 cm!)
	// - Cooldown hold: AttackDistance(Base) - 35 cm (stays right in pressure pocket!)
	if (APawn* TargetPawn = CombatTarget.Get(); IsValid(TargetPawn) && !HasMeleeSight(TargetPawn))
	{
		return GantryJuggernautAssets::BlockedStopRangeCm;
	}

	const float AttackDist = MonsterCombatTuning::AttackDistance(ActiveAttackBaseRange());
	const bool bReadyNow = (SharedCooldownRemaining <= 0.f)
		&& (HookSweepCooldownRemaining <= 0.f || CrusherSlamCooldownRemaining <= 0.f);
	const float Margin = bReadyNow ? GantryJuggernautAssets::StopReadyMarginCm : GantryJuggernautAssets::StopCooldownMarginCm;
	return FMath::Max(GantryJuggernautAssets::BlockedStopRangeCm, AttackDist - Margin);
}

bool AGantryWinchJuggernautBoss::CanAttackTarget(APawn* Victim) const
{
	if (!IsValid(Victim) || IsBusy() || SharedCooldownRemaining > 0.f)
	{
		return false;
	}
	if (!MonsterTargeting::IsLivingOpponent(Victim))
	{
		return false;
	}

	const float HookTrigger = MonsterCombatTuning::AttackDistance(HookSweepBaseRangeCm) - GantryJuggernautAssets::TriggerMarginCm;
	const float SlamTrigger = MonsterCombatTuning::AttackDistance(CrusherSlamBaseRangeCm) - GantryJuggernautAssets::TriggerMarginCm;
	const bool bHookReady    = (HookSweepCooldownRemaining <= 0.f);
	const bool bSlamReady    = (CrusherSlamCooldownRemaining <= 0.f);
	const bool bBarrageReady = (FurnaceBarrageCooldownRemaining <= 0.f);
	const bool bFireballReady = (FireballCastCooldownRemaining <= 0.f);

	const float MaxMeleeTrigger = FMath::Max(bHookReady ? HookTrigger : 0.f, bSlamReady ? SlamTrigger : 0.f);
	if (MaxMeleeTrigger > 0.f && IceWallCombat::BlockingWall(this, Victim, MaxMeleeTrigger) != nullptr)
	{
		return true;
	}

	const FVector MyLoc = GetActorLocation();
	const FVector TargetLoc = Victim->GetActorLocation();
	const float Dist2D = FVector::Dist2D(MyLoc, TargetLoc);
	const float DeltaZ = FeetDeltaZ(Victim);

	// 1. Check Miner-Standard Melee Attacks (HookSweep / CrusherSlam)
	const bool bInHook = (bHookReady && Dist2D <= HookTrigger && DeltaZ <= GantryJuggernautAssets::MaxFeetDeltaZCm);
	const bool bInSlam = (bSlamReady && Dist2D <= SlamTrigger && DeltaZ <= GantryJuggernautAssets::MaxFeetDeltaZCm);
	if ((bInHook || bInSlam) && HasMeleeSight(Victim))
	{
		const float EnvelopeGap = (GetWorld() && GetWorld()->GetSubsystem<UEntityContactSubsystem>())
			? GetWorld()->GetSubsystem<UEntityContactSubsystem>()->ComputeEnvelopeSurfaceGap(this, Victim) : Dist2D;
		if (Dist2D <= 195.f || EnvelopeGap <= 65.f)
		{
			return true;
		}
		const FVector ToTarget = (TargetLoc - MyLoc).GetSafeNormal2D();
		if (FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), ToTarget) >= GantryJuggernautAssets::TriggerFacingDot)
		{
			return true;
		}
	}

	// 2. Check Signature Ranged Fire Attacks (FurnaceBarrage 3x Slag Boulders & Left-Hand 1.5s Empowered Fireball!)
	const bool bCanBarrage = bBarrageReady && Dist2D >= 260.f && Dist2D <= FurnaceBarrageMaxRangeCm && DeltaZ <= 480.f;
	const bool bCanFireball = bFireballReady && Dist2D >= 340.f && Dist2D <= FireballCastMaxRangeCm && DeltaZ <= 420.f && HasRangedSight(Victim);
	if (bCanBarrage || bCanFireball)
	{
		return true;
	}

	return false;
}

bool AGantryWinchJuggernautBoss::TryStartAttack(APawn* Victim)
{
	if (!HasAuthority() || !CanAttackTarget(Victim))
	{
		return false;
	}

	CombatTarget = Victim;
	const FVector MyLoc = GetActorLocation();
	const FVector TargetLoc = Victim->GetActorLocation();
	const float Dist2D = FVector::Dist2D(MyLoc, TargetLoc);
	const float DeltaZ = FeetDeltaZ(Victim);

	const float HookTrigger = MonsterCombatTuning::AttackDistance(HookSweepBaseRangeCm) - GantryJuggernautAssets::TriggerMarginCm;
	const float SlamTrigger = MonsterCombatTuning::AttackDistance(CrusherSlamBaseRangeCm) - GantryJuggernautAssets::TriggerMarginCm;
	const bool bIceWall = (IceWallCombat::BlockingWall(this, Victim, FMath::Max(HookTrigger, SlamTrigger)) != nullptr);
	const bool bMeleeSight = HasMeleeSight(Victim);
	const FVector ToTarget = (TargetLoc - MyLoc).GetSafeNormal2D();
	const float EnvelopeGap = (GetWorld() && GetWorld()->GetSubsystem<UEntityContactSubsystem>())
		? GetWorld()->GetSubsystem<UEntityContactSubsystem>()->ComputeEnvelopeSurfaceGap(this, Victim) : Dist2D;
	const bool bFacingOk = (Dist2D <= 195.f || EnvelopeGap <= 65.f) || (FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), ToTarget) >= GantryJuggernautAssets::TriggerFacingDot);

	const bool bCanHook = (HookSweepCooldownRemaining <= 0.f) && (bIceWall || (Dist2D <= HookTrigger && DeltaZ <= GantryJuggernautAssets::MaxFeetDeltaZCm && bMeleeSight && bFacingOk));
	const bool bCanSlam = (CrusherSlamCooldownRemaining <= 0.f) && (bIceWall || (Dist2D <= SlamTrigger && DeltaZ <= GantryJuggernautAssets::MaxFeetDeltaZCm && bMeleeSight && bFacingOk));
	const bool bCanBarrage = (FurnaceBarrageCooldownRemaining <= 0.f) && (Dist2D >= 260.f && Dist2D <= FurnaceBarrageMaxRangeCm && DeltaZ <= 480.f);
	const bool bCanFireball = (FireballCastCooldownRemaining <= 0.f) && (Dist2D >= 340.f && Dist2D <= FireballCastMaxRangeCm && DeltaZ <= 420.f && HasRangedSight(Victim));

	EGantryJuggernautState Chosen = EGantryJuggernautState::Idle;

	// If player has stayed in melee for 2+ swings and FurnaceBarrage is ready, unleash belly eruption to break melee camping!
	if (!bIceWall && ConsecutiveMeleeCount >= 2 && bCanBarrage)
	{
		Chosen = EGantryJuggernautState::FurnaceBarrage;
	}
	else if (bCanHook || bCanSlam)
	{
		if (bCanHook && bCanSlam)
		{
			Chosen = bPreferCrusherNext ? EGantryJuggernautState::CrusherSlam : EGantryJuggernautState::HookSweep;
		}
		else
		{
			Chosen = bCanSlam ? EGantryJuggernautState::CrusherSlam : EGantryJuggernautState::HookSweep;
		}
	}
	else if (bCanBarrage && bCanFireball)
	{
		Chosen = bPreferFireballNext ? EGantryJuggernautState::FireballCast : EGantryJuggernautState::FurnaceBarrage;
	}
	else if (bCanFireball)
	{
		Chosen = EGantryJuggernautState::FireballCast;
	}
	else if (bCanBarrage)
	{
		Chosen = EGantryJuggernautState::FurnaceBarrage;
	}
	else
	{
		return false;
	}

	if (Chosen == EGantryJuggernautState::HookSweep || Chosen == EGantryJuggernautState::CrusherSlam)
	{
		bPreferCrusherNext = (Chosen == EGantryJuggernautState::HookSweep);
		++ConsecutiveMeleeCount;
	}
	else
	{
		bPreferFireballNext = (Chosen == EGantryJuggernautState::FurnaceBarrage);
		ConsecutiveMeleeCount = 0;
	}

	HitVictimsThisSwing.Reset();
	bSlamImpactFired = false;
	bBarrageBouldersSpawned = false;
	bFireballChargeSpawned = false;
	bFireballLaunched = false;

	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}

	SetStateAuthority(Chosen, true);
	return true;
}

void AGantryWinchJuggernautBoss::SetLocomotion(bool bMoving, bool bReturning)
{
	if (!HasAuthority() || IsBusy())
	{
		return;
	}
	const EGantryJuggernautState Desired = bMoving
		? (bReturning ? EGantryJuggernautState::Returning : EGantryJuggernautState::Chase)
		: EGantryJuggernautState::Idle;
	if (State != Desired)
	{
		SetStateAuthority(Desired, false);
	}
}

void AGantryWinchJuggernautBoss::FaceCombatTarget(APawn* Target, float DeltaSeconds, float MaxYawDegPerSec)
{
	FaceTargetWithLead(Target, DeltaSeconds, MaxYawDegPerSec, 0.f, 0.f);
}

void AGantryWinchJuggernautBoss::FaceTargetWithLead(APawn* Target, float DeltaSeconds, float MaxYawDegPerSec, float LeadSeconds, float MaxLeadCm)
{
	if (!IsValid(Target) || DeltaSeconds <= 0.f)
	{
		return;
	}
	const FVector AimPos = (LeadSeconds > 0.f)
		? MonsterSpellAim::PredictTargetPosition(this, Target, LeadSeconds, MaxLeadCm, 0.85f)
		: Target->GetActorLocation();
	const FVector Delta = AimPos - GetActorLocation();
	if (Delta.SizeSquared2D() < 16.f)
	{
		return;
	}
	const float CurYaw = GetActorRotation().Yaw;
	const float TargetYaw = Delta.Rotation().Yaw;
	const float Diff = FMath::FindDeltaAngleDegrees(CurYaw, TargetYaw);
	const float Step = FMath::Clamp(Diff, -MaxYawDegPerSec * DeltaSeconds, MaxYawDegPerSec * DeltaSeconds);
	SetActorRotation(FRotator(0.f, CurYaw + Step, 0.f));
}

void AGantryWinchJuggernautBoss::ReachedHome()
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	CombatTarget.Reset();
	CancelActiveFireballAuthority();
	if (!IsBusy())
	{
		SetStateAuthority(EGantryJuggernautState::Idle, false);
	}
}

void AGantryWinchJuggernautBoss::SetStateAuthority(EGantryJuggernautState NewState, bool bBumpActionSerial)
{
	if (!HasAuthority())
	{
		return;
	}
	State = NewState;
	StateElapsed = 0.f;
	if (bBumpActionSerial)
	{
		++ActionSerial;
		ActionClock = 0.f;
	}
	ForceNetUpdate();
}

void AGantryWinchJuggernautBoss::TickActiveStateAuthority(float DeltaSeconds)
{
	StateElapsed += DeltaSeconds;

	if (State == EGantryJuggernautState::HookSweep)
	{
		if (StateElapsed < 0.50f)
		{
			FaceTargetWithLead(CombatTarget.Get(), DeltaSeconds, 260.f, 0.30f, 180.f);
		}
		MonsterMeleeSpacing::Beat(this, CombatTarget.Get(), StateElapsed-DeltaSeconds, StateElapsed, GantryJuggernautAssets::HookSweepHitStartSec, MonsterMeleeSpacing::EStep::Heavy);
		if (StateElapsed >= GantryJuggernautAssets::HookSweepHitStartSec
			&& StateElapsed <= GantryJuggernautAssets::HookSweepHitEndSec)
		{
			ExecuteHookSweepImpactAuthority();
		}
		if (StateElapsed >= GantryJuggernautAssets::HookSweepDurationSec)
		{
			HookSweepCooldownRemaining = 3.2f;
			SharedCooldownRemaining = SharedAttackCooldownSeconds;
			SetStateAuthority(EGantryJuggernautState::Idle, false);
		}
		return;
	}

	if (State == EGantryJuggernautState::CrusherSlam)
	{
		if (StateElapsed < 0.52f)
		{
			FaceTargetWithLead(CombatTarget.Get(), DeltaSeconds, 240.f, 0.28f, 175.f);
		}
		// The crusher has no placed ring. Plant before the socket drives both
		// the physical hit and the secondary shockwave, with no extra hit radius.
		if (!bSlamImpactFired)
		    MonsterMeleeSpacing::Beat(this, CombatTarget.Get(), StateElapsed-DeltaSeconds, StateElapsed,
		        GantryJuggernautAssets::CrusherSlamImpactSec, MonsterMeleeSpacing::EStep::Heavy);
		if (!bSlamImpactFired && StateElapsed >= GantryJuggernautAssets::CrusherSlamImpactSec)
		{
			bSlamImpactFired = true;
			ExecuteCrusherSlamImpactAuthority();
		}
		if (StateElapsed >= GantryJuggernautAssets::CrusherSlamDurationSec)
		{
			CrusherSlamCooldownRemaining = 4.0f;
			SharedCooldownRemaining = SharedAttackCooldownSeconds;
			SetStateAuthority(EGantryJuggernautState::Idle, false);
		}
		return;
	}

	if (State == EGantryJuggernautState::FurnaceBarrage)
	{
		// Face target cleanly while flinging arms open (0.00-0.25s), then lock facing as red warning circles appear!
		if (StateElapsed < GantryJuggernautAssets::FurnaceTelegraphSpawnSec)
		{
			FaceCombatTarget(CombatTarget.Get(), DeltaSeconds, 280.f);
		}
		if (!bBarrageBouldersSpawned && StateElapsed >= GantryJuggernautAssets::FurnaceTelegraphSpawnSec)
		{
			bBarrageBouldersSpawned = true;
			SpawnFurnaceBarrageBouldersAuthority();
		}
		if (StateElapsed >= GantryJuggernautAssets::FurnaceEruptDurationSec)
		{
			FurnaceBarrageCooldownRemaining = 10.5f;
			SharedCooldownRemaining = SharedAttackCooldownSeconds;
			SetStateAuthority(EGantryJuggernautState::Idle, false);
		}
		return;
	}

	if (State == EGantryJuggernautState::FireballCast)
	{
		// Continuously track & aim left hydraulic crusher at target throughout the full 1.50s charge window!
		if (StateElapsed < GantryJuggernautAssets::FireballLaunchSec)
		{
			FaceCombatTarget(CombatTarget.Get(), DeltaSeconds, 210.f);
		}
		if (!bFireballChargeSpawned && StateElapsed >= GantryJuggernautAssets::FireballChargeStartSec)
		{
			bFireballChargeSpawned = true;
			BeginFireballChargeAuthority();
		}
		if (!bFireballLaunched && StateElapsed >= GantryJuggernautAssets::FireballLaunchSec)
		{
			bFireballLaunched = true;
			LaunchChargedFireballAuthority();
		}
		if (StateElapsed >= GantryJuggernautAssets::FireballCastDurationSec)
		{
			FireballCastCooldownRemaining = 8.5f;
			SharedCooldownRemaining = SharedAttackCooldownSeconds;
			SetStateAuthority(EGantryJuggernautState::Idle, false);
		}
		return;
	}

	if (State == EGantryJuggernautState::HitReaction || State == EGantryJuggernautState::Staggered)
	{
		ControlRemaining -= DeltaSeconds;
		if (ControlRemaining <= 0.f)
		{
			ControlRemaining = 0.f;
			SetStateAuthority(EGantryJuggernautState::Idle, false);
		}
	}
}

void AGantryWinchJuggernautBoss::SpawnFurnaceBarrageBouldersAuthority()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	const FVector BossLoc = GetActorLocation();
	const FVector BossFwd = GetActorForwardVector().GetSafeNormal2D();
	const FVector CoreOrigin = (GetMesh() && GetMesh()->DoesSocketExist(FName(TEXT("winch_core"))))
		? (GetMesh()->GetSocketLocation(FName(TEXT("winch_core"))) + BossFwd * 28.f)
		: (BossLoc + BossFwd * 75.f + FVector(0.f, 0.f, 70.f));

	FVector TargetCenter = BossLoc + BossFwd * 850.f;
	TargetCenter.Z = BossLoc.Z - CapsuleHalfHeight;
	if (APawn* TargetPawn = CombatTarget.Get(); IsValid(TargetPawn))
	{
		// Mild lead prediction around target's position (clamped within barrage range!)
		const FVector Pred = MonsterSpellAim::PredictTargetPosition(this, TargetPawn, 0.75f, 320.f, 0.65f);
		const FVector Delta2D(Pred.X - BossLoc.X, Pred.Y - BossLoc.Y, 0.f);
		const float Dist = FMath::Clamp(float(Delta2D.Size()), 280.f, FurnaceBarrageMaxRangeCm);
		const FVector Dir = Delta2D.IsNearlyZero() ? BossFwd : Delta2D.GetSafeNormal();
		TargetCenter = FVector(BossLoc.X + Dir.X * Dist, BossLoc.Y + Dir.Y * Dist, TargetPawn->GetActorLocation().Z);
	}

	// Snap any candidate XY onto walkable world surface (floor / slope / stone slab)
	auto SnapToWalkableFloor = [&](const FVector& Candidate, FVector& OutPt, FVector& OutNormal) -> bool
	{
		FCollisionObjectQueryParams Obj;
		Obj.AddObjectTypesToQuery(ECC_WorldStatic);
		Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Q(SCENE_QUERY_STAT(GantrySlagLandingSnap), false, this);
		FHitResult Hit;
		if (World->LineTraceSingleByObjectType(Hit, Candidate + FVector(0.f, 0.f, 260.f), Candidate - FVector(0.f, 0.f, 520.f), Obj, Q)
			&& Hit.bBlockingHit && Hit.ImpactNormal.Z >= 0.55f)
		{
			OutPt = Hit.ImpactPoint;
			OutNormal = Hit.ImpactNormal.GetSafeNormal();
			return true;
		}
		return false;
	};

	// Compute 3 scattered landing points around TargetCenter (1 near center + 2 scattered in clean triangle with >= 250 cm separation!)
	const float BaseAngle = FMath::FRandRange(0.f, 2.f * PI);
	struct FLandingSlot { FVector Point; FVector Normal; };
	TArray<FLandingSlot> Slots;
	Slots.Reserve(3);

	const float RadialOffsets[3] = {
		FMath::FRandRange(20.f, 95.f),
		FMath::FRandRange(260.f, 355.f),
		FMath::FRandRange(260.f, 355.f)
	};
	const float AngleOffsets[3] = {
		BaseAngle,
		BaseAngle + FMath::DegreesToRadians(125.f + FMath::FRandRange(-18.f, 18.f)),
		BaseAngle + FMath::DegreesToRadians(245.f + FMath::FRandRange(-18.f, 18.f))
	};

	for (int32 I = 0; I < 3; ++I)
	{
		FVector LandPt = TargetCenter;
		FVector LandN = FVector::UpVector;
		bool bPlaced = false;

		for (int32 Attempt = 0; Attempt < 6; ++Attempt)
		{
			const float Ang = AngleOffsets[I] + Attempt * FMath::DegreesToRadians(35.f);
			const float Rad = (Attempt < 3) ? RadialOffsets[I] : (RadialOffsets[I] * 0.60f);
			const FVector Cand = TargetCenter + FVector(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, 0.f);
			FVector SnapP, SnapN;
			if (!SnapToWalkableFloor(Cand, SnapP, SnapN))
			{
				continue;
			}
			bool bTooClose = false;
			for (const FLandingSlot& Prev : Slots)
			{
				if (FVector::Dist2D(Prev.Point, SnapP) < 235.f)
				{
					bTooClose = true;
					break;
				}
			}
			if (!bTooClose || Attempt >= 4)
			{
				LandPt = SnapP;
				LandN = SnapN;
				bPlaced = true;
				break;
			}
		}

		if (!bPlaced)
		{
			SnapToWalkableFloor(TargetCenter, LandPt, LandN);
		}
		Slots.Add({ LandPt, LandN });
	}

	// Launch lead times align with the 3 volcanic chest-heave pulses in A_Juggernaut_FurnaceErupt (0.72 / 0.90 / 1.08s)!
	// Because telegraph spawns at t=0.25s, red ground circles appear 0.47s / 0.65s / 0.83s BEFORE launch,
	// giving a fair, crystal-clear ~1.42s - 1.78s total telegraph before impact!
	constexpr float LaunchLeads[3] = { 0.47f, 0.65f, 0.83f };
	constexpr float FlightSecs[3]  = { 0.95f, 0.95f, 0.95f };

	for (int32 I = 0; I < Slots.Num(); ++I)
	{
		const FTransform SpawnT(FRotator::ZeroRotator, CoreOrigin);
		if (AGantrySlagBoulderProjectile* Boulder = World->SpawnActorDeferred<AGantrySlagBoulderProjectile>(
			AGantrySlagBoulderProjectile::StaticClass(),
			SpawnT,
			this,
			this,
			ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Boulder->InitSlagBoulder(
				this,
				CoreOrigin,
				Slots[I].Point,
				Slots[I].Normal,
				LaunchLeads[I],
				FlightSecs[I],
				GantryJuggernautAssets::FurnaceBoulderBlastRadCm,
				FurnaceBoulderMagicDamage,
				BurnStatusMagicAttack,
				GantryJuggernautAssets::FurnaceOilRadiusCm,
				GantryJuggernautAssets::FurnaceOilDurationSec);
			UGameplayStatics::FinishSpawningActor(Boulder, SpawnT);
		}
	}
}

void AGantryWinchJuggernautBoss::BeginFireballChargeAuthority()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}
	CancelActiveFireballAuthority();

	const FVector MuzzleLoc = (GetMesh() && GetMesh()->DoesSocketExist(FName(TEXT("crusher_socket_l"))))
		? (GetMesh()->GetSocketLocation(FName(TEXT("crusher_socket_l"))) + GetActorForwardVector().GetSafeNormal2D() * 36.f)
		: (GetActorLocation() + GetActorForwardVector().GetSafeNormal2D() * 195.f + FVector(0.f, 0.f, 52.f));

	const FTransform SpawnT(GetActorRotation(), MuzzleLoc);
	if (AGantryEmpoweredFireball* Orb = World->SpawnActorDeferred<AGantryEmpoweredFireball>(
		AGantryEmpoweredFireball::StaticClass(),
		SpawnT,
		this,
		this,
		ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
	{
		Orb->BeginChargeAttached(
			this,
			FName(TEXT("crusher_socket_l")),
			GantryJuggernautAssets::FireballChargeDurationSec, // Exact 1.50s charge!
			EmpoweredFireballMagicDamage,
			GantryJuggernautAssets::FireballExplosionRadCm,    // Giant 320 cm blast!
			BurnStatusMagicAttack,
			3); // Exact 3 stacks of Burn!
		UGameplayStatics::FinishSpawningActor(Orb, SpawnT);
		ActiveChargingFireball = Orb;
	}
}

void AGantryWinchJuggernautBoss::LaunchChargedFireballAuthority()
{
	if (!HasAuthority())
	{
		return;
	}
	if (AGantryEmpoweredFireball* Orb = ActiveChargingFireball.Get(); IsValid(Orb))
	{
		Orb->LaunchAtTargetAuthority(CombatTarget.Get());
	}
	ActiveChargingFireball.Reset();
}

void AGantryWinchJuggernautBoss::CancelActiveFireballAuthority()
{
	if (AGantryEmpoweredFireball* Orb = ActiveChargingFireball.Get(); IsValid(Orb))
	{
		Orb->CancelBeforeLaunchAuthority();
	}
	ActiveChargingFireball.Reset();
}

void AGantryWinchJuggernautBoss::ExecuteHookSweepImpactAuthority()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	const float EffectiveReach = MonsterCombatTuning::AttackDistance(HookSweepBaseRangeCm) + GantryJuggernautAssets::MeleeReachGraceCm;

	if (APawn* Primary = CombatTarget.Get(); IsValid(Primary) && !HitVictimsThisSwing.Contains(Primary))
	{
		if (IceWallCombat::ApplyMelee(this, Primary, EffectiveReach, HookSweepPhysicalDamage, GantryJuggernautAssets::HookSweepHitDot))
		{
			HitVictimsThisSwing.Add(Primary);
			MulticastImpactFeedback(GetActorLocation() + GetActorForwardVector().GetSafeNormal2D() * 210.f, false);
			return;
		}
	}

	const FVector BossLoc = GetActorLocation();
	const FVector BossFwd = GetActorForwardVector().GetSafeNormal2D();
	const FVector HookPos = (GetMesh() && GetMesh()->DoesSocketExist(FName(TEXT("hook_socket_r"))))
		? GetMesh()->GetSocketLocation(FName(TEXT("hook_socket_r")))
		: (BossLoc + BossFwd * 235.f);

	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, BossLoc, EffectiveReach + 50.f, Candidates);

	bool bHitAny = false;
	FVector HitFxLoc = HookPos;
	for (APawn* Candidate : Candidates)
	{
		if (!IsValid(Candidate) || Candidate == this || !MonsterTargeting::IsLivingOpponent(Candidate))
		{
			continue;
		}
		if (HitVictimsThisSwing.Contains(Candidate))
		{
			continue;
		}
		if (FeetDeltaZ(Candidate) > GantryJuggernautAssets::MaxFeetDeltaZCm)
		{
			continue;
		}
		const FVector CandLoc = Candidate->GetActorLocation();
		const float DistFromBoss = FVector::Dist2D(BossLoc, CandLoc);
		if (DistFromBoss > EffectiveReach)
		{
			continue;
		}
		const FVector ToCand = (CandLoc - BossLoc).GetSafeNormal2D();
		const bool bInCleaveArc = (FVector::DotProduct(BossFwd, ToCand) >= GantryJuggernautAssets::HookSweepHitDot);
		const bool bDirectHookTouch = (FVector::Dist2D(HookPos, CandLoc) <= 135.f);
		if (!bInCleaveArc && !bDirectHookTouch)
		{
			continue;
		}
		if (!HasMeleeSight(Candidate))
		{
			continue;
		}

		HitVictimsThisSwing.Add(Candidate);
		const float Applied = UGameplayStatics::ApplyDamage(
			Candidate,
			HookSweepPhysicalDamage,
			GetController(),
			this,
			UEnemyMeleeDamage::StaticClass());
		if (Applied > 0.f)
		{
			bHitAny = true;
			HitFxLoc = CandLoc;
			if (ACharacter* VictimChar = Cast<ACharacter>(Candidate))
			{
				const FVector KnockDir = (ToCand * 0.65f - GetActorRightVector().GetSafeNormal2D() * 0.35f).GetSafeNormal();
				VictimChar->LaunchCharacter(KnockDir * 680.f + FVector(0.f, 0.f, 220.f), true, true);
			}
		}
	}

	if (bHitAny)
	{
		MulticastImpactFeedback(HitFxLoc, false);
	}
}

void AGantryWinchJuggernautBoss::ExecuteCrusherSlamImpactAuthority()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	const float EffectiveReach = MonsterCombatTuning::AttackDistance(CrusherSlamBaseRangeCm) + GantryJuggernautAssets::MeleeReachGraceCm;
	const FVector BossLoc = GetActorLocation();
	const FVector BossFwd = GetActorForwardVector().GetSafeNormal2D();
	FVector SlamCenter = (GetMesh() && GetMesh()->DoesSocketExist(FName(TEXT("crusher_socket_l"))))
		? GetMesh()->GetSocketLocation(FName(TEXT("crusher_socket_l")))
		: (BossLoc + BossFwd * 240.f);
	SlamCenter.Z = BossLoc.Z - CapsuleHalfHeight + 20.f;

	MulticastImpactFeedback(SlamCenter, true);

	if (APawn* Primary = CombatTarget.Get(); IsValid(Primary))
	{
		IceWallCombat::ApplyMelee(this, Primary, EffectiveReach, CrusherSlamPhysicalDamage, 0.50f);
	}

	constexpr float SlamAoERadiusCm = 225.f;
	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, BossLoc, EffectiveReach + 60.f, Candidates);

	for (APawn* Candidate : Candidates)
	{
		if (!IsValid(Candidate) || Candidate == this || !MonsterTargeting::IsLivingOpponent(Candidate))
		{
			continue;
		}
		if (FeetDeltaZ(Candidate) > GantryJuggernautAssets::MaxFeetDeltaZCm)
		{
			continue;
		}
		const FVector CandLoc = Candidate->GetActorLocation();
		const float DistFromBoss = FVector::Dist2D(BossLoc, CandLoc);
		const float DistFromSlam = FVector::Dist2D(SlamCenter, CandLoc);
		const FVector ToCand = (CandLoc - BossLoc).GetSafeNormal2D();
		const bool bFrontalHit = (DistFromBoss <= EffectiveReach && FVector::DotProduct(BossFwd, ToCand) >= GantryJuggernautAssets::CrusherSlamHitDot);
		const bool bShockwaveHit = (DistFromSlam <= SlamAoERadiusCm && DistFromBoss <= EffectiveReach + 30.f);
		if (!bFrontalHit && !bShockwaveHit)
		{
			continue;
		}
		if (!HasMeleeSight(Candidate))
		{
			continue;
		}

		const float Applied = UGameplayStatics::ApplyDamage(
			Candidate,
			CrusherSlamPhysicalDamage,
			GetController(),
			this,
			UEnemyMeleeDamage::StaticClass());
		if (Applied > 0.f)
		{
			if (ACharacter* VictimChar = Cast<ACharacter>(Candidate))
			{
				const FVector Away = (CandLoc - SlamCenter).GetSafeNormal2D();
				const FVector KnockDir = Away.IsNearlyZero() ? BossFwd : Away;
				VictimChar->LaunchCharacter(KnockDir * 780.f + FVector(0.f, 0.f, 290.f), true, true);
			}
		}
	}
}

void AGantryWinchJuggernautBoss::MulticastImpactFeedback_Implementation(FVector_NetQuantize Origin, bool bHeavySlam)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!ImpactSfxAsset)
	{
		ImpactSfxAsset = LoadObject<USoundBase>(nullptr, GantryJuggernautAssets::ImpactSfxPath);
	}
	if (ImpactSfxAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSfxAsset, Origin, EColdSteelAudioTier::HeavyDefense, bHeavySlam ? 1.25f : 1.05f, bHeavySlam ? 0.62f : 0.78f);
	}
	const float ShakeRange = bHeavySlam ? 920.f : 560.f;
	const float ShakeScale = bHeavySlam ? 1.05f : 0.65f;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
		{
			if (const APawn* P = PC->GetPawn(); P && FVector::Dist(P->GetActorLocation(), Origin) <= ShakeRange)
			{
				PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), ShakeScale);
			}
		}
	}
}

void AGantryWinchJuggernautBoss::MulticastWeakpointFlare_Implementation(FVector_NetQuantize HitLocation)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	WeakpointFlashAlpha = 1.0f;
	if (!ImpactSfxAsset)
	{
		ImpactSfxAsset = LoadObject<USoundBase>(nullptr, GantryJuggernautAssets::ImpactSfxPath);
	}
	if (ImpactSfxAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSfxAsset, HitLocation, EColdSteelAudioTier::HeavyDefense, 0.85f, 1.48f);
	}
}

void AGantryWinchJuggernautBoss::HandleInterrupt(float DurationSeconds)
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	const bool bAttacking = (State == EGantryJuggernautState::HookSweep
		|| State == EGantryJuggernautState::CrusherSlam
		|| State == EGantryJuggernautState::FurnaceBarrage
		|| State == EGantryJuggernautState::FireballCast);
	if (bAttacking && DurationSeconds < 0.75f)
	{
		return;
	}

	CancelActiveFireballAuthority();
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}

	if (DurationSeconds >= 0.75f)
	{
		ControlRemaining = FMath::Max(1.1f, DurationSeconds);
		SetStateAuthority(EGantryJuggernautState::Staggered, true);
	}
	else
	{
		ControlRemaining = FMath::Clamp(DurationSeconds, 0.35f, 0.50f);
		SetStateAuthority(EGantryJuggernautState::HitReaction, true);
	}
}

float AGantryWinchJuggernautBoss::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer)
{
	if (!HasAuthority() || IsDead() || Damage <= 0.f)
	{
		return 0.f;
	}
	if (Causer && Causer->FindComponentByClass<UMonsterCombatComponent>() != nullptr && !Causer->ActorHasTag(TEXT("Friendly")))
	{
		return 0.f;
	}

	if (Event.IsOfType(FPointDamageEvent::ClassID))
	{
		const FPointDamageEvent& Pt = static_cast<const FPointDamageEvent&>(Event);
		LastDamageImpulseDir = Pt.ShotDirection.GetSafeNormal2D();
		if (IsWeakpointHit(Pt.HitInfo))
		{
			MulticastWeakpointFlare(Pt.HitInfo.ImpactPoint);
		}
	}
	else if (IsValid(Causer))
	{
		LastDamageImpulseDir = (GetActorLocation() - Causer->GetActorLocation()).GetSafeNormal2D();
	}

	const bool bOneHitKill = UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorCtrl, Causer);
	const float EffectiveDamage = bOneHitKill
		? (Health + 10.f)
		: CombatFormulaRuntime::MitigateMonster(
			this,
			Damage,
			Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr,
			Causer);
	if (EffectiveDamage <= 0.f)
	{
		return 0.f;
	}

	const float Applied = FMath::Min(Health, EffectiveDamage);
	Health = FMath::Max(0.f, Health - Applied);

	APawn* Attacker = InstigatorCtrl ? InstigatorCtrl->GetPawn().Get() : Cast<APawn>(Causer);
	if (IsValid(Attacker) && !CombatTarget.IsValid())
	{
		CombatTarget = Attacker;
	}
	if (Combat)
	{
		Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
	}

	if (Health <= 0.f)
	{
		EnterDeathAuthority();
		ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorCtrl, this);
		ColdSteelSkills::AwardKillByOwner(GetGameInstance(), InstigatorCtrl, this, ExperienceReward);
	}
	ForceNetUpdate();
	return Applied;
}

// ============================================================================
// Zero-Float Direct Heavy-Iron Chaos Ragdoll Death (BlueCrystalKnight / M66 Grade!)
// ============================================================================
int32 AGantryWinchJuggernautBoss::SimulatedBodyCount() const
{
	return 14;
}

bool AGantryWinchJuggernautBoss::CanReleaseCorpseBudget() const
{
	return bDeathRagdollActive && !bDeathRagdollFrozen && DeathRagdollElapsed >= 1.8f && DeathStableElapsed >= 0.40f;
}

void AGantryWinchJuggernautBoss::FreezeForBudget()
{
	if (CanReleaseCorpseBudget())
	{
		FreezeDeathRagdollPose(true);
	}
}

void AGantryWinchJuggernautBoss::ReleaseDeathRagdollBudget()
{
	if (!bDeathBudgetOwned)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (UHumanoidRagdollBudget* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
		{
			Budget->Release(this);
		}
	}
	bDeathBudgetOwned = false;
}

void AGantryWinchJuggernautBoss::EnterDeathAuthority()
{
	if (!HasAuthority() || State == EGantryJuggernautState::Dead)
	{
		return;
	}
	Health = 0.f;
	CancelActiveFireballAuthority();
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	if (Combat)
	{
		Combat->SetComponentTickEnabled(false);
	}

	BeginDeathPresentationLocal();
	SetStateAuthority(EGantryJuggernautState::Dead, true);
	SetLifeSpan(22.0f);
}

void AGantryWinchJuggernautBoss::BeginDeathPresentationLocal()
{
	if (bDeathPrepared)
	{
		return;
	}
	bDeathPrepared = true;
	SetCanBeDamaged(false);

	if (UCapsuleComponent* Cap = GetCapsuleComponent())
	{
		Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (CoreWeakpointSphere)
	{
		CoreWeakpointSphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
		Move->SetComponentTickEnabled(false);
	}
	if (FurnaceFireVFX)
	{
		FurnaceFireVFX->Deactivate();
	}

	// Dedicated server runs zero corpse ragdoll physics!
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (USkeletalMeshComponent* SkelMesh = GetMesh())
		{
			SkelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			SkelMesh->SetComponentTickEnabled(false);
		}
		bDeathRagdollFrozen = true;
		SetActorTickEnabled(false);
		return;
	}

	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		SkelMesh->bEnableUpdateRateOptimizations = false;
		SkelMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	}
}

void AGantryWinchJuggernautBoss::OnRep_State()
{
	if (State == EGantryJuggernautState::Dead)
	{
		BeginDeathPresentationLocal();
	}
	if (State != LastPresentedState)
	{
		ActionClock = 0.f;
		LastPresentedState = State;
		PushAnimStateToInstance(State == EGantryJuggernautState::Dead ? 0.10f : 0.16f);
	}
}

void AGantryWinchJuggernautBoss::OnRep_ActionSerial()
{
	if (ActionSerial != LastSeenActionSerial)
	{
		LastSeenActionSerial = ActionSerial;
		ActionClock = 0.f;
		PushAnimStateToInstance(0.14f);
	}
}

void AGantryWinchJuggernautBoss::StartDeathRagdollLocal()
{
	if (bDeathRagdollActive || bDeathRagdollFrozen || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !GetWorld())
	{
		return;
	}
	ExtinguishFurnacePresentationLocal(1.0f);
	EnsureAssetsLoaded();

	USkeletalMeshComponent* M = GetMesh();
	if (!M || !CorpsePhysicsAsset || CorpsePhysicsAsset->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE || CorpsePhysicsAsset->ConstraintSetup.IsEmpty())
	{
		UE_LOG(LogTemp, Warning, TEXT("JUGGERNAUT_RAGDOLL_FALLBACK %s: missing PA_GantryWinchJuggernaut_Corpse"), *GetName());
		bDeathRagdollFallback = true;
		return;
	}

	// Reserve shared ragdoll budget (gracefully fall back to grounded full Death clip if budget is exhausted!)
	if (UHumanoidRagdollBudget* Budget = GetWorld()->GetSubsystem<UHumanoidRagdollBudget>())
	{
		if (!Budget->Acquire(this, SimulatedBodyCount(), true))
		{
			bDeathRagdollFallback = true;
			return;
		}
		bDeathBudgetOwned = true;
	}

	// 1. Evaluate exact 0.42s furnace-blowout knee-buckle pose BEFORE physics takeover!
	MonsterRagdollPhysics::PrepareMeshForRagdoll(M);
	if (ClipDeath)
	{
		if (UGantryWinchJuggernautAnimInstance* Anim = Cast<UGantryWinchJuggernautAnimInstance>(M->GetAnimInstance()))
		{
			Anim->SetAnimInputs(
				EGantryJuggernautAnimState::Death, ClipDeath.Get(), GantryJuggernautAssets::DeathRagdollLeadSec,
				ClipIdle.Get(), 0.f, ClipMove.Get(), 0.f, 0.f, 0.0f, ActionSerial);
			MonsterRagdollPhysics::ForceEvaluatePose(M);
		}
	}
	else
	{
		M->RefreshBoneTransforms();
	}

	// 2. Measure actual world floor beneath pelvis & ensure boots have clean 1.5 cm sole clearance
	//    (true sole bottom is 31.5 cm below foot_l/r; NEVER over-lift by rotated AABB!).
	bHasDeathFloorZ = false;
	DeathFloorZ = float(GetActorLocation().Z - CapsuleHalfHeight);
	{
		const FVector PelvisLoc = M->GetBoneLocation(TEXT("pelvis"));
		FHitResult FloorHit;
		FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(JuggernautRagdollFloorLift), false, this);
		FCollisionObjectQueryParams StaticObj;
		StaticObj.AddObjectTypesToQuery(ECC_WorldStatic);
		StaticObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		if (GetWorld()->LineTraceSingleByObjectType(FloorHit, PelvisLoc + FVector(0.f, 0.f, 80.f), PelvisLoc - FVector(0.f, 0.f, 360.f), StaticObj, FloorQ)
			&& FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.50f)
		{
			DeathFloorZ = float(FloorHit.ImpactPoint.Z);
			bHasDeathFloorZ = true;
			const float FootLZ = float(M->GetBoneLocation(TEXT("foot_l")).Z);
			const float FootRZ = float(M->GetBoneLocation(TEXT("foot_r")).Z);
			const float LowestSoleZ = FMath::Min(FootLZ, FootRZ) - 31.5f;
			const float Gap = LowestSoleZ - DeathFloorZ;
			if (Gap < 1.5f && Gap > -60.f)
			{
				M->AddWorldOffset(FVector(0.f, 0.f, FMath::Clamp(2.0f - Gap, 0.f, 32.f)), false, nullptr, ETeleportType::TeleportPhysics);
				M->RefreshBoneTransforms();
			}
		}
	}

	// 3. Swap atomically to PA_GantryWinchJuggernaut_Corpse (15 fitted convex bodies starting directly at pelvis, ZERO kinematic root!)
	M->SetPhysicsAsset(CorpsePhysicsAsset, true);
	M->SetComponentTickEnabled(true);
	MonsterRagdollPhysics::PrepareMeshForRagdoll(M);
	M->SetForcedLOD(1);
	M->SetBoundsScale(3.8f);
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

	MonsterRagdollPhysics::RelaxJointDrives(M);

	// CRITICAL UE 5.8 FIX: NEVER call FBodyInstance::SetCollisionEnabled() on individual bones —
	// in UE 5.8 that recreates the entire skeletal physics state! Configure ONLY per-shape collision + damping.
	for (const USkeletalBodySetup* Setup : CorpsePhysicsAsset->SkeletalBodySetups)
	{
		if (!Setup) continue;
		FBodyInstance* Body = M->GetBodyInstance(Setup->BoneName);
		if (!Body || !Body->IsValidBodyInstance()) continue;

		const int32 ShapeCount = Setup->AggGeom.GetElementCount();
		if (Setup->BoneName == TEXT("root"))
		{
			for (int32 S = 0; S < ShapeCount; ++S)
			{
				Body->SetShapeCollisionEnabled(S, ECollisionEnabled::NoCollision, false);
			}
			Body->UpdatePhysicsFilterData();
			continue;
		}

		for (int32 S = 0; S < ShapeCount; ++S)
		{
			Body->SetShapeCollisionEnabled(S, ECollisionEnabled::QueryAndPhysics, false);
		}
		Body->UpdatePhysicsFilterData();
		Body->SetUseCCD(true);
		if (MonsterRagdollPhysics::IsMuscleDecayEnabled())
		{
			const FString Lower = Setup->BoneName.ToString().ToLower();
			const bool bTorso = (Lower == TEXT("pelvis")) || Lower.Contains(TEXT("spine"));
			// Keep authored PM_GantryJuggernaut_HeavyIron physmat (avoid 0.92 flesh static friction locking 500kg tripod!).
			Body->LinearDamping = 0.20f;
			Body->AngularDamping = bTorso ? 0.75f : 0.65f;
			Body->UpdateDampingProperties();
			Body->SetMaxAngularVelocityInRadians(7.5f, false);
			Body->SetMaxDepenetrationVelocity(85.f);
			Body->SetPositionSolverIterationCount(20);
			Body->SetVelocitySolverIterationCount(10);
		}
		else
		{
			Body->LinearDamping = 0.08f;
			Body->AngularDamping = 0.16f;
			Body->UpdateDampingProperties();
			Body->SetMaxAngularVelocityInRadians(10.f, false);
			Body->SetMaxDepenetrationVelocity(95.f);
			Body->SetPositionSolverIterationCount(18);
			Body->SetVelocitySolverIterationCount(10);
		}
	}

	{
		const FMonsterRagdollTuningProfile JugProfile = MonsterRagdollPhysics::MakeJuggernautCorpseProfile();
		MonsterRagdollPhysics::ApplyJointMuscleDecayOnly(M, TEXT("pelvis"), JugProfile, DeathMuscleDecay,
			/*bDisableLegLinearProjection=*/true,
			[](FName) { return true; });
		if (DeathMuscleDecay.bEnabled)
		{
			MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
		}
	}

	M->SetEnableGravity(true);
	MonsterRagdollPhysics::EnablePoweredRagdollDrive(M, DeathMuscleDecay);
	M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
	M->PhysicsTransformUpdateMode = EPhysicsTransformUpdateMode::SimulationUpatesComponentTransform;
	// Pelvis IS SkeletalBodySetups[0] (Bodies[0]) with ZERO kinematic root helper -> full Chaos component simulation!
	M->SetAllBodiesSimulatePhysics(true);
	M->SetSimulatePhysics(true);
	M->SetAllBodiesPhysicsBlendWeight(1.0f);
	for (FBodyInstance* Body : M->Bodies)
	{
		if (Body && Body->IsValidBodyInstance() && !Body->IsInstanceSimulatingPhysics())
		{
			Body->SetInstanceSimulatePhysics(true);
		}
	}
	if (DeathMuscleDecay.bEnabled)
	{
		MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
	}

	// 4. Wall-aware monotonic overturning impulse so heavy torso collapses cleanly flat onto floor/slope (ZERO upright lock!)
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Right = GetActorRightVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::RightVector);
	const float SideSign = (FMath::FRand() < 0.5f) ? 1.f : -1.f;
	FVector ToppleDir = LastDamageImpulseDir.IsNearlyZero()
		? (Fwd * 0.84f + Right * (SideSign * 0.54f)).GetSafeNormal2D()
		: (LastDamageImpulseDir * 0.78f + Right * (SideSign * 0.42f)).GetSafeNormal2D();
	{
		FHitResult WallHit;
		FCollisionObjectQueryParams WallObj;
		WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
		WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams WallQ(SCENE_QUERY_STAT(JuggernautDeathToppleWall), false, this);
		const FVector ChestProbe = M->GetBoneLocation(TEXT("spine_02"));
		if (GetWorld()->LineTraceSingleByObjectType(WallHit, ChestProbe, ChestProbe + ToppleDir * 210.f, WallObj, WallQ))
		{
			const FVector WallTangent = FVector::CrossProduct(FVector::UpVector, WallHit.ImpactNormal).GetSafeNormal2D();
			if (!WallTangent.IsNearlyZero())
			{
				ToppleDir = (WallTangent * SideSign).GetSafeNormal2D();
			}
		}
	}
	DeathToppleDir = ToppleDir;

	// Clean cohesive forward/sideways fall of a 500 kg cast-iron juggernaut:
	// Single rigid topple angular velocity around pelvis pivot (NO fighting limb kicks / ZERO upside-down backflip!).
	const FVector ToppleRollAxis = FVector::CrossProduct(FVector::UpVector, ToppleDir).GetSafeNormal();
	const FVector BaseLinearVel = ToppleDir * (DeathMuscleDecay.bEnabled ? 72.f : 35.f) + FVector(0.f, 0.f, -20.f);
	MonsterRagdollPhysics::BeginHandoff(M, TEXT("pelvis"), BaseLinearVel,
		ToppleRollAxis * (DeathMuscleDecay.bEnabled ? 1.70f : 1.25f), DeathHandoff);

	auto NudgeBody = [&](const TCHAR* Bone, const FVector& AddLin, const FVector& AddAng)
	{
		if (FBodyInstance* Body = M->GetBodyInstance(Bone); Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
		{
			Body->SetLinearVelocity(BaseLinearVel + AddLin, false);
			Body->SetAngularVelocityInRadians(AddAng, false);
		}
	};

	NudgeBody(TEXT("pelvis"),     ToppleDir *  24.f + FVector(0.f, 0.f, -24.f), ToppleRollAxis * (DeathMuscleDecay.bEnabled ? 1.55f : 1.15f));
	NudgeBody(TEXT("spine_01"),   ToppleDir *  68.f + FVector(0.f, 0.f, -18.f), ToppleRollAxis * (DeathMuscleDecay.bEnabled ? 1.85f : 1.35f));
	NudgeBody(TEXT("spine_02"),   ToppleDir * 124.f + FVector(0.f, 0.f, -12.f), ToppleRollAxis * (DeathMuscleDecay.bEnabled ? 2.10f : 1.55f));

	// Legs yield behind falling torso (ZERO upward catapult!)
	NudgeBody(TEXT("thigh_r"),   -ToppleDir * 14.f + Right * 10.f, -ToppleRollAxis * 0.6f);
	NudgeBody(TEXT("thigh_l"),   -ToppleDir * 14.f - Right * 10.f, -ToppleRollAxis * 0.6f);
	NudgeBody(TEXT("calf_r"),    -ToppleDir * 22.f + Right *  8.f,  ToppleRollAxis * 0.5f);
	NudgeBody(TEXT("calf_l"),    -ToppleDir * 22.f - Right *  8.f,  ToppleRollAxis * 0.5f);
	NudgeBody(TEXT("foot_r"),    -ToppleDir * 26.f, FVector::ZeroVector);
	NudgeBody(TEXT("foot_l"),    -ToppleDir * 26.f, FVector::ZeroVector);

	// Heavy cast-iron arms follow torso naturally & splay slightly outward on impact
	NudgeBody(TEXT("upperarm_r"), ToppleDir * 68.f + Right * 24.f + FVector(0.f, 0.f, -12.f), ToppleRollAxis * 1.4f);
	NudgeBody(TEXT("lowerarm_r"), ToppleDir * 82.f + Right * 38.f + FVector(0.f, 0.f, -16.f), ToppleRollAxis * 1.5f);
	NudgeBody(TEXT("hook_01_r"),  ToppleDir * 88.f + Right * 44.f + FVector(0.f, 0.f, -18.f), ToppleRollAxis * 1.5f);
	NudgeBody(TEXT("upperarm_l"), ToppleDir * 68.f - Right * 24.f + FVector(0.f, 0.f, -12.f), ToppleRollAxis * 1.4f);
	NudgeBody(TEXT("lowerarm_l"), ToppleDir * 82.f - Right * 38.f + FVector(0.f, 0.f, -16.f), ToppleRollAxis * 1.5f);

	DeathHandoff.SpeedLimit = FMath::Max(DeathHandoff.SpeedLimit, DeathMuscleDecay.bEnabled ? 260.f : 180.f);
	M->WakeAllRigidBodies();

	bDeathRagdollActive = true;
	DeathRagdollElapsed = 0.f;
	DeathSettleRamp = 0.f;
	DeathStableElapsed = 0.f;
}

float AGantryWinchJuggernautBoss::ComputeTorsoVerticality(float& OutPelvisAboveFloor, float& OutHeadAboveFloor) const
{
	OutPelvisAboveFloor = 0.f;
	OutHeadAboveFloor = 0.f;
	const USkeletalMeshComponent* M = GetMesh();
	if (!M || !GetWorld())
	{
		return 0.f;
	}
	const FVector PelvisP = MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("pelvis")).GetLocation();
	const FVector Spine2P = MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("spine_02")).GetLocation();
	const FVector HeadP   = MonsterRagdollPhysics::BoneWorldTransform(M, TEXT("head")).GetLocation();

	// Live floor probe under pelvis & head so slopes, stairs & uneven rocks are measured accurately!
	auto FloorUnder = [&](const FVector& Pos, float Fallback) -> float
	{
		FHitResult Hit;
		FCollisionObjectQueryParams Obj;
		Obj.AddObjectTypesToQuery(ECC_WorldStatic);
		Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Q(SCENE_QUERY_STAT(JuggernautTorsoFloor), false, this);
		if (GetWorld()->LineTraceSingleByObjectType(Hit, Pos + FVector(0.f, 0.f, 40.f), Pos - FVector(0.f, 0.f, 380.f), Obj, Q)
			&& Hit.bBlockingHit && Hit.ImpactNormal.Z >= 0.45f)
		{
			return float(Hit.ImpactPoint.Z);
		}
		return Fallback;
	};

	const float PelvisFloor = FloorUnder(PelvisP, DeathFloorZ);
	const float HeadFloor   = FloorUnder(HeadP, PelvisFloor);
	OutPelvisAboveFloor = float(PelvisP.Z) - PelvisFloor;
	OutHeadAboveFloor   = float(HeadP.Z) - HeadFloor;

	// Measure true full-trunk inclination across pelvis -> head (~135 cm span!) so barrel chest radius
	// doesn't give a false upright reading when the giant juggernaut lies flat on the floor!
	const FVector Axis = (HeadP - PelvisP).GetSafeNormal();
	return Axis.IsNearlyZero() ? 0.f : FMath::Abs(float(Axis.Z));
}

bool AGantryWinchJuggernautBoss::HasTrueTorsoGroundSupport() const
{
	const USkeletalMeshComponent* M = GetMesh();
	if (!M || !GetWorld())
	{
		return false;
	}
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(JuggernautTorsoSupport), false, this);

	// Require genuine physical floor contact under a MAJOR trunk/shoulder body — NEVER accept a single floating toe!
	for (const TCHAR* TrunkBone : { TEXT("pelvis"), TEXT("spine_01"), TEXT("spine_02"), TEXT("upperarm_r"), TEXT("upperarm_l") })
	{
		const FBodyInstance* Body = M->GetBodyInstance(TrunkBone);
		if (!Body || !Body->IsInstanceSimulatingPhysics() || Body->GetCollisionEnabled() == ECollisionEnabled::NoCollision)
		{
			continue;
		}
		const FBox Bounds = Body->GetBodyBounds();
		if (!Bounds.IsValid) continue;
		const FVector Bottom(Bounds.GetCenter().X, Bounds.GetCenter().Y, Bounds.Min.Z);
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByObjectType(Hit, Bottom + FVector(0.f, 0.f, 24.f), Bottom - FVector(0.f, 0.f, 16.f), Objects, Query)
			&& Hit.ImpactNormal.Z > 0.45f
			&& (Bottom.Z - Hit.ImpactPoint.Z) <= 10.f
			&& (Hit.ImpactPoint.Z - Bottom.Z) <= 22.f)
		{
			return true;
		}
	}
	FHitResult SurfaceHit;
	return M66CorpseSurface::FindPhysicalSupport(M, SurfaceHit);
}

void AGantryWinchJuggernautBoss::TickDeathRagdollLocal(float DeltaSeconds)
{
	if (bDeathRagdollFrozen)
	{
		return;
	}
	if (!bDeathPrepared)
	{
		BeginDeathPresentationLocal();
		if (bDeathRagdollFrozen) return;
	}

	USkeletalMeshComponent* M = GetMesh();
	if (!M)
	{
		return;
	}

	// Stage 1: Crisp 0.42s furnace-blowout knee-buckle lead-in -> hand off seamlessly to live Chaos ragdoll!
	if (!bDeathRagdollActive && !bDeathRagdollFallback)
	{
		const float FadeAlpha = FMath::Clamp(ActionClock / GantryJuggernautAssets::DeathRagdollLeadSec, 0.f, 1.f);
		ExtinguishFurnacePresentationLocal(FadeAlpha);
		if (ActionClock >= GantryJuggernautAssets::DeathRagdollLeadSec)
		{
			StartDeathRagdollLocal();
		}
		return;
	}

	// Budget-exhausted fallback: finish full grounded Death clip & surface-ground LOD0 vertices flush onto terrain!
	if (bDeathRagdollFallback)
	{
		ExtinguishFurnacePresentationLocal(1.0f);
		const float DeathLen = ClipDeath ? ClipDeath->GetPlayLength() : GantryJuggernautAssets::DeathClipDurationSec;
		if (ActionClock >= DeathLen - 0.02f)
		{
			M->TickAnimation(0.f, false);
			M->RefreshBoneTransforms();
			if (!M66CorpseSurface::GroundAnimated(M))
			{
				MonsterRagdollPhysics::GroundAnimatedPose(M);
			}
			FreezeDeathRagdollPose(false);
		}
		return;
	}

	// Stage 2: Live Heavy-Iron Chaos Ragdoll — handoff speed clamp + Scheme C decaying SLERP + anti-vertical-lock + settle ramp!
	DeathRagdollElapsed += DeltaSeconds;
	MonsterRagdollPhysics::AdvancePoweredDeathAnim(M, DeathMuscleDecay, DeltaSeconds);
	MonsterRagdollPhysics::LimitHandoffSpeed(M, DeathHandoff, DeltaSeconds);
	if (DeathMuscleDecay.bEnabled)
	{
		const bool bTorsoOnFloor = MonsterRagdollPhysics::IsTorsoGroundedForDecay(M, TEXT("pelvis"), DeathMuscleDecay, 72.f);
		MonsterRagdollPhysics::UpdateMuscleDecay(M, DeathMuscleDecay, DeltaSeconds, bTorsoOnFloor);
	}

	float PelvisAbove = 0.f;
	float HeadAbove = 0.f;
	const float TorsoUpAbs = ComputeTorsoVerticality(PelvisAbove, HeadAbove);

	// Anti-vertical-lock assist: if heavy torso is still seated/upright after 0.65s, apply pure horizontal
	// overturning nudge on upper chest (NO downward slam that pins him sitting upright on his pelvis!).
	if (DeathRagdollElapsed >= 0.65f && DeathRagdollElapsed <= 2.8f && (TorsoUpAbs > 0.44f || PelvisAbove > 118.f))
	{
		const FVector ToppleImpulse = (DeathToppleDir * 420.f) * DeltaSeconds;
		if (FBodyInstance* Body = M->GetBodyInstance(TEXT("spine_02")); Body && Body->IsValidBodyInstance() && Body->IsInstanceSimulatingPhysics())
		{
			Body->AddImpulse(ToppleImpulse, true);
		}
		M->WakeAllRigidBodies();
	}

	// Collapse-gated settle damping ramp: hold low damping until heavy torso actually lies flat on the floor!
	const bool bCollapsedFlat = (TorsoUpAbs <= 0.48f) && (PelvisAbove <= 105.f) && (HeadAbove <= 125.f);
	if (DeathRagdollElapsed >= 0.70f && (bCollapsedFlat || DeathRagdollElapsed >= 3.0f) && DeathSettleRamp < 1.0f)
	{
		DeathSettleRamp = FMath::Min(1.0f, DeathSettleRamp + DeltaSeconds / 0.85f);
		const float LinDamp = DeathMuscleDecay.bEnabled
			? FMath::Lerp(0.24f, 1.90f, DeathSettleRamp)
			: FMath::Lerp(0.08f, 1.90f, DeathSettleRamp);
		const float AngDamp = DeathMuscleDecay.bEnabled
			? FMath::Lerp(0.85f, 4.80f, DeathSettleRamp)
			: FMath::Lerp(0.16f, 4.80f, DeathSettleRamp);
		for (FBodyInstance* Body : M->Bodies)
		{
			if (!Body || !Body->IsValidBodyInstance() || !Body->IsInstanceSimulatingPhysics()) continue;
			Body->LinearDamping = LinDamp;
			Body->AngularDamping = AngDamp;
			Body->UpdateDampingProperties();
		}
	}

	// Strict True-Grounded Freeze Gate (after >= 1.8s, hard cap 6.0s!)
	if (DeathRagdollElapsed >= 1.60f)
	{
		const bool bSlow = MonsterRagdollPhysics::IsSettled(M, 14.f, 0.45f);
		const bool bSupported = HasTrueTorsoGroundSupport();
		if (bSlow && bCollapsedFlat && bSupported)
		{
			DeathStableElapsed += DeltaSeconds;
		}
		else
		{
			DeathStableElapsed = 0.f;
		}

		if ((DeathRagdollElapsed >= 1.80f && DeathStableElapsed >= 0.40f) || DeathRagdollElapsed >= 6.0f)
		{
			FreezeDeathRagdollPose(true);
		}
	}
}

void AGantryWinchJuggernautBoss::FreezeDeathRagdollPose(bool bFromPhysics)
{
	USkeletalMeshComponent* M = GetMesh();
	if (!M || bDeathRagdollFrozen)
	{
		return;
	}
	bDeathRagdollFrozen = true;
	bDeathRagdollActive = false;
	DeathMuscleDecay = FMonsterMuscleDecayState{};

	if (bFromPhysics)
	{
		MonsterRagdollPhysics::CapturePose(M, FrozenCorpsePose);
		M->PutAllRigidBodiesToSleep();
		M->SetSimulatePhysics(false);
		M->SetAllBodiesSimulatePhysics(false);
		M->SetAllBodiesPhysicsBlendWeight(0.f);
	}
	else
	{
		M->SnapshotPose(FrozenCorpsePose);
	}

	if (FrozenCorpsePose.bIsValid)
	{
		M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
		M->bPauseAnims = false;
		M->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		M->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
		if (UMonsterCorpsePoseAnimInstance* PoseInst = Cast<UMonsterCorpsePoseAnimInstance>(M->GetAnimInstance()))
		{
			PoseInst->HoldPose(FrozenCorpsePose);
		}
		M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		M->SetCollisionObjectType(ECC_Pawn);
		M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		MonsterRagdollPhysics::ForceEvaluatePose(M);
	}

	ReleaseDeathRagdollBudget();
	MonsterRagdollPhysics::RetireCorpseTicks(M);
}

FString AGantryWinchJuggernautBoss::SimulateRagdollForQA(float SlopePitchDeg, float SimSeconds, FVector ImpulseDir)
{
#if WITH_EDITOR
	EnsureAssetsLoaded();
	InitVisualsLocal();

	// Create a single clean standalone GameInstance + Game World (zero duplicate worlds or subsystem teardown asserts!)
	UGameInstance* TempGI = NewObject<UGameInstance>(GEngine);
	TempGI->InitializeStandalone(FName(TEXT("JuggernautRagdollAuditWorld")));
	UWorld* SimWorld = TempGI->GetWorld();
	if (!SimWorld)
	{
		TempGI->Shutdown();
		return TEXT("{\"error\":\"InitializeStandalone world null\"}");
	}
	SimWorld->PersistentLevel->bIsVisible = true;
	SimWorld->SetShouldTick(true);
	SimWorld->InitializeActorsForPlay(FURL());
	SimWorld->BeginPlay();

	// Spawn solid floor slab (top flush at Z=0 at X=0, optionally pitched by SlopePitchDeg around Y!)
	if (UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")))
	{
		const FRotator FloorRot(SlopePitchDeg, 0.f, 0.f);
		const FVector FloorNormal = FloorRot.RotateVector(FVector::UpVector);
		const FVector FloorCenter = -FloorNormal * 50.f; // Half-thickness = 50 cm (Z scale = 1.0)
		if (AStaticMeshActor* Floor = SimWorld->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FloorCenter, FloorRot))
		{
			UStaticMeshComponent* FMC = Floor->GetStaticMeshComponent();
			FMC->SetMobility(EComponentMobility::Static);
			FMC->SetStaticMesh(Cube);
			FMC->SetWorldScale3D(FVector(36.f, 36.f, 1.f));
			FMC->SetCollisionProfileName(TEXT("BlockAll"));
			FMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			FMC->RecreatePhysicsState();
		}
	}

	const FVector SpawnLoc(0.f, 0.f, CapsuleHalfHeight + 2.f);
	AGantryWinchJuggernautBoss* SimBoss = SimWorld->SpawnActor<AGantryWinchJuggernautBoss>(AGantryWinchJuggernautBoss::StaticClass(), SpawnLoc, FRotator::ZeroRotator);
	FString ResultJson = TEXT("{\"error\":\"SpawnBoss failed\"}");

	if (SimBoss)
	{
		SimBoss->RegisterAllActorTickFunctions(true, true);
		SimBoss->SetActorTickEnabled(true);
		SimBoss->EnsureAssetsLoaded();
		SimBoss->LastDamageImpulseDir = ImpulseDir.GetSafeNormal2D();
		SimBoss->EnterDeathAuthority();

		UE_LOG(LogTemp, Display, TEXT("JUGGERNAUT_QA_INIT tick=%d phys_scene=%d sim_mesh_tick=%d"),
			SimBoss->IsActorTickEnabled() ? 1 : 0,
			SimWorld->GetPhysicsScene() != nullptr ? 1 : 0,
			(SimBoss->GetMesh() && SimBoss->GetMesh()->IsComponentTickEnabled()) ? 1 : 0);

		const int32 Steps = FMath::Clamp(FMath::RoundToInt(SimSeconds * 60.f), 60, 480);
		constexpr float Dt = 1.0f / 60.0f;
		for (int32 Step = 0; Step < Steps; ++Step)
		{
			++GFrameCounter;
			FApp::SetDeltaTime(Dt);
			SimWorld->Tick(LEVELTICK_All, Dt);
			if (Step == 30 || Step == 60 || Step == 120 || Step == 180 || Step == 240)
			{
				USkeletalMeshComponent* SM = SimBoss->GetMesh();
				const FVector Pz = SM ? MonsterRagdollPhysics::BoneWorldTransform(SM, TEXT("pelvis")).GetLocation() : FVector::ZeroVector;
				const FVector S2 = SM ? MonsterRagdollPhysics::BoneWorldTransform(SM, TEXT("spine_02")).GetLocation() : FVector::ZeroVector;
				const FVector Fl = SM ? MonsterRagdollPhysics::BoneWorldTransform(SM, TEXT("foot_l")).GetLocation() : FVector::ZeroVector;
				const FVector Hk = SM ? MonsterRagdollPhysics::BoneWorldTransform(SM, TEXT("hook_01_r")).GetLocation() : FVector::ZeroVector;
				const FBodyInstance* PBI = SM ? SM->GetBodyInstance(TEXT("pelvis")) : nullptr;
				const FVector PVel = (PBI && PBI->IsValidBodyInstance()) ? PBI->GetUnrealWorldVelocity() : FVector::ZeroVector;
				const float PMass = (PBI && PBI->IsValidBodyInstance()) ? PBI->GetBodyMass() : -1.f;
				float PA = 0.f, HA = 0.f;
				const float TU = SimBoss->ComputeTorsoVerticality(PA, HA);
				UE_LOG(LogTemp, Display, TEXT("JUGGERNAUT_QA_STEP step=%d act=%d frz=%d compSim=%d pelvSim=%d mass=%.1f pelv=(%.1f,%.1f,%.1f) vel=(%.0f,%.0f,%.0f) spine2Z=%.1f footLZ=%.1f hookZ=%.1f up=%.3f"),
					Step, SimBoss->bDeathRagdollActive ? 1 : 0, SimBoss->bDeathRagdollFrozen ? 1 : 0,
					(SM && SM->IsSimulatingPhysics()) ? 1 : 0, (SM && SM->IsSimulatingPhysics(TEXT("pelvis"))) ? 1 : 0,
					PMass, Pz.X, Pz.Y, Pz.Z, PVel.X, PVel.Y, PVel.Z, S2.Z, Fl.Z, Hk.Z, TU);
			}
			if (SimBoss->bDeathRagdollFrozen)
			{
				break;
			}
		}

		USkeletalMeshComponent* SimMesh = SimBoss->GetMesh();
		FPoseSnapshot FinalPose = SimBoss->FrozenCorpsePose;
		if (!FinalPose.bIsValid && SimMesh)
		{
			MonsterRagdollPhysics::CapturePose(SimMesh, FinalPose);
		}
		const FTransform SimMeshWorld = SimMesh ? SimMesh->GetComponentTransform() : FTransform::Identity;

		float PelvisAbove = 0.f, HeadAbove = 0.f;
		const float TorsoUpAbs = SimBoss->ComputeTorsoVerticality(PelvisAbove, HeadAbove);
		const FVector PelvisLoc  = SimMesh ? MonsterRagdollPhysics::BoneWorldTransform(SimMesh, TEXT("pelvis")).GetLocation()   : FVector::ZeroVector;
		const FVector Spine2Loc  = SimMesh ? MonsterRagdollPhysics::BoneWorldTransform(SimMesh, TEXT("spine_02")).GetLocation() : FVector::ZeroVector;
		const FVector HeadLoc    = SimMesh ? MonsterRagdollPhysics::BoneWorldTransform(SimMesh, TEXT("head")).GetLocation()     : FVector::ZeroVector;
		const FVector FootLLoc   = SimMesh ? MonsterRagdollPhysics::BoneWorldTransform(SimMesh, TEXT("foot_l")).GetLocation()   : FVector::ZeroVector;
		const FVector FootRLoc   = SimMesh ? MonsterRagdollPhysics::BoneWorldTransform(SimMesh, TEXT("foot_r")).GetLocation()   : FVector::ZeroVector;
		const FVector HookLoc    = SimMesh ? MonsterRagdollPhysics::BoneWorldTransform(SimMesh, TEXT("hook_01_r")).GetLocation(): FVector::ZeroVector;

		// Measure TRUE LOD0 skinned surface vertex gap above the real floor (identical to M66CorpseSurface!)
		double MinVertexGap = 9999.0;
		double MaxPenetration = 0.0;
		double MinVertZ = 9999.0;
		double MaxVertZ = -9999.0;
		int32 SampledVerts = 0;
		if (SimMesh && SimMesh->GetSkeletalMeshAsset())
		{
			const FSkeletalMeshRenderData* Data = SimMesh->GetSkeletalMeshRenderData();
			FSkinWeightVertexBuffer* Skin = SimMesh->GetSkinWeightBuffer(0);
			if (Data && !Data->LODRenderData.IsEmpty() && Skin)
			{
				const FSkeletalMeshLODRenderData& LOD = Data->LODRenderData[0];
				if (LOD.GetNumVertices() > 0 && Skin->GetNumVertices() == LOD.GetNumVertices())
				{
					TArray<FMatrix44f> RefToLocal;
					SimMesh->GetCurrentRefToLocalMatrices(RefToLocal, 0);
					FCollisionObjectQueryParams StaticObj;
					StaticObj.AddObjectTypesToQuery(ECC_WorldStatic);
					FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(JuggernautQAFloorAudit), false, SimBoss);

					int32 Remaining = 2048;
					for (const FSkelMeshRenderSection& Sec : LOD.RenderSections)
					{
						if (Sec.bDisabled || Sec.NumVertices == 0 || Remaining <= 0) continue;
						const int32 Count = FMath::Min3(int32(Sec.NumVertices), Remaining, FMath::Max(32, int32(int64(2048) * Sec.NumVertices / LOD.GetNumVertices())));
						Remaining -= Count;
						for (int32 I = 0; I < Count; ++I)
						{
							const uint32 VIdx = Sec.BaseVertexIndex + (Count == 1 ? 0 : uint32(int64(I) * (Sec.NumVertices - 1) / (Count - 1)));
							const FVector P = SimMeshWorld.TransformPosition(FVector(USkinnedMeshComponent::GetSkinnedVertexPosition(SimMesh, VIdx, LOD, *Skin, RefToLocal)));
							MinVertZ = FMath::Min(MinVertZ, P.Z);
							MaxVertZ = FMath::Max(MaxVertZ, P.Z);
							++SampledVerts;
							FHitResult FHit;
							if (SimWorld->LineTraceSingleByObjectType(FHit, P + FVector(0, 0, 80), P - FVector(0, 0, 400), StaticObj, FloorQ))
							{
								const double Gap = P.Z - FHit.ImpactPoint.Z;
								MinVertexGap = FMath::Min(MinVertexGap, Gap);
								if (Gap < 0.0) MaxPenetration = FMath::Max(MaxPenetration, -Gap);
							}
						}
					}
				}
			}
		}

		// Copy exact post-Chaos-physics settled pose & mesh world transform onto THIS actor for D3D12 visual inspection!
		ExtinguishFurnacePresentationLocal(1.0f);
		if (USkeletalMeshComponent* DstMesh = GetMesh(); DstMesh && FinalPose.bIsValid)
		{
			DstMesh->SetUpdateAnimationInEditor(true);
			DstMesh->bEnableUpdateRateOptimizations = false;
			DstMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			DstMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
			DstMesh->SetWorldTransform(SimMeshWorld, false, nullptr, ETeleportType::TeleportPhysics);
			DstMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
			DstMesh->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
			DstMesh->InitAnim(true);
			if (UMonsterCorpsePoseAnimInstance* PoseInst = Cast<UMonsterCorpsePoseAnimInstance>(DstMesh->GetAnimInstance()))
			{
				PoseInst->HoldPose(FinalPose);
			}
			DstMesh->TickAnimation(0.016f, false);
			DstMesh->RefreshBoneTransforms();
			DstMesh->FinalizeBoneTransform();
			DstMesh->UpdateComponentToWorld();
			DstMesh->MarkRenderDynamicDataDirty();
		}

		ResultJson = FString::Printf(
			TEXT("{\"slope_deg\":%.1f,\"ragdoll_started\":%s,\"ragdoll_frozen\":%s,\"ragdoll_fallback\":%s,\"elapsed_sec\":%.2f,\"torso_up_abs\":%.3f,\"pelvis_above_floor\":%.1f,\"head_above_floor\":%.1f,\"pelvis_z\":%.1f,\"spine2_z\":%.1f,\"head_z\":%.1f,\"foot_l_z\":%.1f,\"foot_r_z\":%.1f,\"hook_z\":%.1f,\"min_vert_z\":%.1f,\"max_vert_z\":%.1f,\"min_vert_gap_cm\":%.2f,\"max_penetration_cm\":%.2f,\"sampled_verts\":%d}"),
			SlopePitchDeg,
			(SimBoss->bDeathRagdollActive || SimBoss->bDeathRagdollFrozen) ? TEXT("true") : TEXT("false"),
			SimBoss->bDeathRagdollFrozen ? TEXT("true") : TEXT("false"),
			SimBoss->bDeathRagdollFallback ? TEXT("true") : TEXT("false"),
			SimBoss->DeathRagdollElapsed,
			TorsoUpAbs,
			PelvisAbove,
			HeadAbove,
			PelvisLoc.Z,
			Spine2Loc.Z,
			HeadLoc.Z,
			FootLLoc.Z,
			FootRLoc.Z,
			HookLoc.Z,
			MinVertZ,
			MaxVertZ,
			MinVertexGap,
			MaxPenetration,
			SampledVerts);

		UE_LOG(LogTemp, Display, TEXT("JUGGERNAUT_RAGDOLL_QA %s"), *ResultJson);
	}

	if (SimWorld->bIsWorldInitialized)
	{
		SimWorld->CleanupWorld();
	}
	GEngine->DestroyWorldContext(SimWorld);
	SimWorld->DestroyWorld(false);
	if (TempGI->GetWorldContext() != nullptr)
	{
		TempGI->Shutdown();
	}
	return ResultJson;
#else
	return TEXT("{\"error\":\"Editor only\"}");
#endif
}

void AGantryWinchJuggernautBoss::ExtinguishFurnacePresentationLocal(float FadeAlpha)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	const float Live = FMath::Clamp(1.0f - FadeAlpha, 0.f, 1.f);
	if (BodyMID)
	{
		BodyMID->SetScalarParameterValue(TEXT("FurnaceIntensity"), Live * 0.4f);
		BodyMID->SetScalarParameterValue(TEXT("CrystalIntensity"), FMath::Lerp(0.12f, 1.0f, Live));
	}
	if (FurnaceCoreMID)
	{
		FurnaceCoreMID->SetScalarParameterValue(TEXT("FurnaceHeat"), Live * 0.85f);
	}
	if (FurnaceFlameMID)
	{
		FurnaceFlameMID->SetScalarParameterValue(TEXT("FurnaceHeat"), Live);
	}
	if (FurnaceGlowLight)
	{
		FurnaceGlowLight->SetIntensity(Live * 7.0f);
		if (Live <= 0.01f)
		{
			FurnaceGlowLight->SetVisibility(false);
		}
	}
	if (FurnaceFireVFX && FadeAlpha > 0.15f && FurnaceFireVFX->IsActive())
	{
		FurnaceFireVFX->Deactivate();
	}
	if (FurnaceEmbersISM && FadeAlpha > 0.35f)
	{
		FurnaceEmbersISM->SetVisibility(false);
	}
}

void AGantryWinchJuggernautBoss::UpdateFurnaceEmbersLocal(float DeltaSeconds, bool bActive, bool bSurging)
{
	if (!FurnaceEmbersISM || !bEmbersInitialized)
	{
		return;
	}
	if (!bActive)
	{
		if (FurnaceEmbersISM->IsVisible())
		{
			FurnaceEmbersISM->SetVisibility(false);
		}
		return;
	}
	if (USkeletalMeshComponent* SkelMesh = GetMesh(); SkelMesh && !SkelMesh->WasRecentlyRendered(0.25f))
	{
		return;
	}
	if (!FurnaceEmbersISM->IsVisible())
	{
		FurnaceEmbersISM->SetVisibility(true);
	}

	const float SpeedMul = bSurging ? 1.65f : 1.0f;
	const FVector BossFwd = GetActorForwardVector().GetSafeNormal2D();
	const FVector BossRight = GetActorRightVector().GetSafeNormal2D();

	for (int32 I = 0; I < GantryJuggernautAssets::FurnaceEmberCount; ++I)
	{
		const float Seed = float(I) * 0.6180339f;
		const float Period = 1.05f + 0.55f * FMath::Frac(Seed * 3.7f);
		const float Life = FMath::Fmod(FurnaceClock * SpeedMul + Seed * 5.3f, Period) / Period;
		const float Lateral = (FMath::Frac(Seed * 7.1f) * 2.f - 1.f) * 20.f + FMath::Sin(Life * 8.5f + Seed * 12.f) * 4.5f;
		const float Outward = -6.f + Life * 18.f + FMath::Cos(Life * 6.0f + Seed * 9.f) * 3.0f;
		const float RiseZ   = -20.f + Life * 58.f;
		const float Scale   = FMath::Sin(Life * PI) * (bSurging ? 0.048f : 0.032f);

		const FVector LocalPos = BossRight * Lateral + BossFwd * Outward + FVector(0.f, 0.f, RiseZ);
		FurnaceEmbersISM->UpdateInstanceTransform(
			I,
			FTransform(FRotator::ZeroRotator, LocalPos, FVector(FMath::Max(0.002f, Scale))),
			false,
			I == (GantryJuggernautAssets::FurnaceEmberCount - 1),
			true);
	}
}

void AGantryWinchJuggernautBoss::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);

	if (HasAuthority() && !IsDead())
	{
		if (!IsBusy())
		{
			SharedCooldownRemaining = FMath::Max(0.f, SharedCooldownRemaining - Dt);
		}
		HookSweepCooldownRemaining      = FMath::Max(0.f, HookSweepCooldownRemaining - Dt);
		CrusherSlamCooldownRemaining    = FMath::Max(0.f, CrusherSlamCooldownRemaining - Dt);
		FurnaceBarrageCooldownRemaining = FMath::Max(0.f, FurnaceBarrageCooldownRemaining - Dt);
		FireballCastCooldownRemaining   = FMath::Max(0.f, FireballCastCooldownRemaining - Dt);
		TickActiveStateAuthority(Dt);
	}

	if (!bDeathRagdollActive && !bDeathRagdollFrozen)
	{
		TickAnimationAndVisualsLocal(Dt);
	}

	if (State == EGantryJuggernautState::Dead && !bDeathRagdollFrozen)
	{
		TickDeathRagdollLocal(Dt);
	}
}

void AGantryWinchJuggernautBoss::TickAnimationAndVisualsLocal(float DeltaSeconds)
{
	if (State != LastPresentedState || ActionSerial != LastSeenActionSerial)
	{
		const bool bWasLoco = (LastPresentedState == EGantryJuggernautState::Idle
			|| LastPresentedState == EGantryJuggernautState::Chase
			|| LastPresentedState == EGantryJuggernautState::Returning);
		const bool bNowLoco = (State == EGantryJuggernautState::Idle
			|| State == EGantryJuggernautState::Chase
			|| State == EGantryJuggernautState::Returning);
		if (!bNowLoco || ActionSerial != LastSeenActionSerial)
		{
			ActionClock = 0.f;
		}
		LastPresentedState = State;
		LastSeenActionSerial = ActionSerial;
		if (!bWasLoco || !bNowLoco)
		{
			const float Blend = (State == EGantryJuggernautState::Dead) ? 0.10f
				: ((State == EGantryJuggernautState::HookSweep || State == EGantryJuggernautState::CrusherSlam
					|| State == EGantryJuggernautState::FurnaceBarrage || State == EGantryJuggernautState::FireballCast) ? 0.14f : 0.22f);
			PushAnimStateToInstance(Blend);
		}
	}

	const float IdleLen = ClipIdle ? FMath::Max(0.1f, ClipIdle->GetPlayLength()) : 2.4f;
	const float MoveLen = ClipMove ? FMath::Max(0.1f, ClipMove->GetPlayLength()) : 1.333f;
	IdleClock = FMath::Fmod(IdleClock + DeltaSeconds, IdleLen);

	const float Speed2D = GetVelocity().Size2D();
	const bool bLocoState = (State == EGantryJuggernautState::Idle
		|| State == EGantryJuggernautState::Chase
		|| State == EGantryJuggernautState::Returning);
	const bool bWantsMove = (State == EGantryJuggernautState::Chase || State == EGantryJuggernautState::Returning);
	const float TargetMoveAlpha = bLocoState
		? FMath::Clamp(bWantsMove ? FMath::Max(0.25f, Speed2D / FMath::Max(60.f, AnimationWalkSpeedCm)) : (Speed2D / FMath::Max(60.f, AnimationWalkSpeedCm)), 0.f, 1.f)
		: 0.f;
	MoveBlendAlpha = FMath::FInterpTo(MoveBlendAlpha, TargetMoveAlpha, DeltaSeconds, 9.0f);
	const float MoveRate = FMath::Clamp(Speed2D / AnimationWalkSpeedCm, 0.55f, 1.45f);
	MoveClock = FMath::Fmod(MoveClock + DeltaSeconds * MoveRate, MoveLen);

	switch (State)
	{
	case EGantryJuggernautState::HookSweep:
		ActionClock = FMath::Min(ActionClock + DeltaSeconds, ClipHookSweep ? ClipHookSweep->GetPlayLength() : GantryJuggernautAssets::HookSweepDurationSec);
		break;
	case EGantryJuggernautState::CrusherSlam:
		ActionClock = FMath::Min(ActionClock + DeltaSeconds, ClipCrusherSlam ? ClipCrusherSlam->GetPlayLength() : GantryJuggernautAssets::CrusherSlamDurationSec);
		break;
	case EGantryJuggernautState::FurnaceBarrage:
		ActionClock = FMath::Min(ActionClock + DeltaSeconds, ClipFurnaceErupt ? ClipFurnaceErupt->GetPlayLength() : GantryJuggernautAssets::FurnaceEruptDurationSec);
		break;
	case EGantryJuggernautState::FireballCast:
		ActionClock = FMath::Min(ActionClock + DeltaSeconds, ClipFireballCast ? ClipFireballCast->GetPlayLength() : GantryJuggernautAssets::FireballCastDurationSec);
		break;
	case EGantryJuggernautState::HitReaction:
		ActionClock = FMath::Min(ActionClock + DeltaSeconds, ClipHit ? ClipHit->GetPlayLength() : GantryJuggernautAssets::HitClipDurationSec);
		break;
	case EGantryJuggernautState::Staggered:
		ActionClock = FMath::Fmod(ActionClock + DeltaSeconds, ClipStagger ? FMath::Max(0.1f, ClipStagger->GetPlayLength()) : 1.6f);
		break;
	case EGantryJuggernautState::Dead:
		ActionClock = FMath::Min(ActionClock + DeltaSeconds, ClipDeath ? ClipDeath->GetPlayLength() : GantryJuggernautAssets::DeathClipDurationSec);
		break;
	default:
		break;
	}

	PushAnimStateToInstance(0.18f);

	// Client-only live belly furnace fire, ember drift, light flicker & weakspot hit flare (zero Dedicated Server cost!)
	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer() && State != EGantryJuggernautState::Dead)
	{
		FurnaceClock += DeltaSeconds;
		WeakpointFlashAlpha = FMath::Max(0.f, WeakpointFlashAlpha - DeltaSeconds * 4.5f);

		const bool bFurnaceErupting = (State == EGantryJuggernautState::FurnaceBarrage);
		const bool bAttacking = bFurnaceErupting
			|| State == EGantryJuggernautState::HookSweep
			|| State == EGantryJuggernautState::CrusherSlam
			|| State == EGantryJuggernautState::FireballCast;
		const float Flicker = 0.84f
			+ 0.11f * FMath::Sin(FurnaceClock * (bAttacking ? 12.0f : 4.2f))
			+ 0.05f * FMath::Sin(FurnaceClock * 17.3f);
		const float HeatBoost = (bFurnaceErupting ? 2.15f : (bAttacking ? 1.55f : 1.0f)) + WeakpointFlashAlpha * 1.4f;

		if (BodyMID)
		{
			BodyMID->SetScalarParameterValue(TEXT("FurnaceIntensity"), HeatBoost * Flicker);
			BodyMID->SetScalarParameterValue(TEXT("CrystalIntensity"), 1.0f);
		}
		if (FurnaceCoreMID)
		{
			FurnaceCoreMID->SetScalarParameterValue(TEXT("FurnaceHeat"), HeatBoost * Flicker);
		}
		if (FurnaceFlameMID)
		{
			FurnaceFlameMID->SetScalarParameterValue(TEXT("FurnaceHeat"), HeatBoost * Flicker);
		}
		if (FurnaceGlowLight)
		{
			const float TargetCandela = (bFurnaceErupting ? 20.0f : (bAttacking ? 14.5f : 9.2f)) * Flicker + WeakpointFlashAlpha * 12.0f;
			FurnaceGlowLight->SetIntensity(FMath::FInterpTo(FurnaceGlowLight->Intensity, TargetCandela, DeltaSeconds, 12.0f));
		}
		if (FurnaceFireVFX)
		{
			const float FireScale = (bFurnaceErupting ? 1.45f : (bAttacking ? 1.18f : 1.0f)) + WeakpointFlashAlpha * 0.25f;
			FurnaceFireVFX->SetRelativeScale3D(FVector(0.56f * FireScale, 0.56f * FireScale, 0.64f * FireScale));
		}
		UpdateFurnaceEmbersLocal(DeltaSeconds, true, bAttacking || WeakpointFlashAlpha > 0.1f);
	}
}

void AGantryWinchJuggernautBoss::PushAnimStateToInstance(float BlendSeconds)
{
	USkeletalMeshComponent* SkelMesh = GetMesh();
	if (!SkelMesh)
	{
		return;
	}
	UGantryWinchJuggernautAnimInstance* Anim = Cast<UGantryWinchJuggernautAnimInstance>(SkelMesh->GetAnimInstance());
	if (!Anim)
	{
		return;
	}

	EGantryJuggernautAnimState AnimState = EGantryJuggernautAnimState::Idle;
	UAnimSequence* Primary = ClipIdle;
	switch (State)
	{
	case EGantryJuggernautState::Idle:
		AnimState = EGantryJuggernautAnimState::Idle;
		Primary = ClipIdle;
		break;
	case EGantryJuggernautState::Chase:
	case EGantryJuggernautState::Returning:
		AnimState = EGantryJuggernautAnimState::Move;
		Primary = ClipMove;
		break;
	case EGantryJuggernautState::HookSweep:
		AnimState = EGantryJuggernautAnimState::HookSweep;
		Primary = ClipHookSweep;
		break;
	case EGantryJuggernautState::CrusherSlam:
		AnimState = EGantryJuggernautAnimState::CrusherSlam;
		Primary = ClipCrusherSlam;
		break;
	case EGantryJuggernautState::FurnaceBarrage:
		AnimState = EGantryJuggernautAnimState::FurnaceErupt;
		Primary = ClipFurnaceErupt;
		break;
	case EGantryJuggernautState::FireballCast:
		AnimState = EGantryJuggernautAnimState::FireballCast;
		Primary = ClipFireballCast;
		break;
	case EGantryJuggernautState::HitReaction:
		AnimState = EGantryJuggernautAnimState::Hit;
		Primary = ClipHit;
		break;
	case EGantryJuggernautState::Staggered:
		AnimState = EGantryJuggernautAnimState::Stagger;
		Primary = ClipStagger;
		break;
	case EGantryJuggernautState::Dead:
		AnimState = EGantryJuggernautAnimState::Death;
		Primary = ClipDeath;
		break;
	}

	Anim->SetAnimInputs(
		AnimState,
		Primary,
		ActionClock,
		ClipIdle,
		IdleClock,
		ClipMove,
		MoveClock,
		MoveBlendAlpha,
		BlendSeconds,
		ActionSerial);
}

void AGantryWinchJuggernautBoss::SetDebugAnimPoseForQA(EGantryJuggernautState InState, float NormalizedPhase)
{
	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		SkelMesh->SetUpdateAnimationInEditor(true);
		SkelMesh->bEnableUpdateRateOptimizations = false;
		SkelMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	}
	EnsureAssetsLoaded();
	InitVisualsLocal();
	State = InState;
	++ActionSerial;
	LastPresentedState = InState;
	LastSeenActionSerial = ActionSerial;
	const float Phase = FMath::Clamp(NormalizedPhase, 0.f, 1.f);
	IdleClock = Phase * (ClipIdle ? ClipIdle->GetPlayLength() : 2.4f);
	MoveClock = Phase * (ClipMove ? ClipMove->GetPlayLength() : 1.333f);
	MoveBlendAlpha = (InState == EGantryJuggernautState::Chase || InState == EGantryJuggernautState::Returning) ? 1.0f : 0.0f;

	UAnimSequence* TargetClip = ClipIdle;
	if (InState == EGantryJuggernautState::HookSweep)           TargetClip = ClipHookSweep;
	else if (InState == EGantryJuggernautState::CrusherSlam)    TargetClip = ClipCrusherSlam;
	else if (InState == EGantryJuggernautState::FurnaceBarrage) TargetClip = ClipFurnaceErupt;
	else if (InState == EGantryJuggernautState::FireballCast)   TargetClip = ClipFireballCast;
	else if (InState == EGantryJuggernautState::HitReaction)    TargetClip = ClipHit;
	else if (InState == EGantryJuggernautState::Staggered)      TargetClip = ClipStagger;
	else if (InState == EGantryJuggernautState::Dead)           TargetClip = ClipDeath;

	ActionClock = Phase * (TargetClip ? TargetClip->GetPlayLength() : 1.0f);
	PushAnimStateToInstance(0.0f);

	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		SkelMesh->TickAnimation(0.016f, false);
		SkelMesh->RefreshBoneTransforms();
		SkelMesh->FinalizeBoneTransform();
		SkelMesh->UpdateComponentToWorld();
		SkelMesh->MarkRenderDynamicDataDirty();
	}

	if (InState != EGantryJuggernautState::Dead)
	{
		FurnaceClock = 0.5f;
		const bool bSurging = (InState == EGantryJuggernautState::FurnaceBarrage || InState == EGantryJuggernautState::FireballCast);
		UpdateFurnaceEmbersLocal(0.016f, true, bSurging);
		if (FurnaceFireVFX)
		{
			FurnaceFireVFX->AdvanceSimulationByTime(0.45f, 0.016f);
		}
	}
	else
	{
		ExtinguishFurnacePresentationLocal(1.0f);
	}
}

// ============================================================================
// Editor Authoring 1: Crisp Living Query Hitbox PhysicsAsset (CTF_UseSimpleAsComplex)
// ============================================================================
bool AGantryWinchJuggernautBoss::PrepareJuggernautPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetPhysicsAsset())
	{
		return false;
	}
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	if (!bApply)
	{
		return true;
	}
	if (Ref.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("winch_core")) == INDEX_NONE)
	{
		return false;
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
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, bNoCollision ? ECR_Ignore : ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, bNoCollision ? ECR_Ignore : ECR_Block);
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
		Cap.Length = FMath::Max(4.f, Len - RadiusCm * 0.45f) * ScaleInv;
		Body->AggGeom.SphylElems.Add(Cap);
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	};

	AddSphereBody(TEXT("root"), 2.f, FVector::ZeroVector, true, false);
	// Dorsal armored spine shifted +Y back so front belly furnace `winch_core` weakspot is 100% unobstructed!
	AddSphereBody(TEXT("pelvis"),     44.f, FVector(0.f,  0.f,  6.f), false, true);
	AddSphereBody(TEXT("spine_01"),   46.f, FVector(0.f, 18.f,  4.f), false, true);
	AddSphereBody(TEXT("spine_02"),   50.f, FVector(0.f, 24.f,  6.f), false, true);
	AddSphereBody(TEXT("spine_03"),   52.f, FVector(0.f, 26.f, 10.f), false, true);
	AddSphereBody(TEXT("winch_core"), 34.f, FVector(0.f, -4.f,  0.f), false, true);
	AddSphereBody(TEXT("head"),       28.f, FVector(0.f, -4.f,  4.f), false, true);

	AddSphereBody(TEXT("clavicle_r"), 32.f, FVector(-14.f, 0.f, 6.f), false, true);
	AddCapsuleBody(TEXT("upperarm_r"), TEXT("lowerarm_r"), 24.f);
	AddCapsuleBody(TEXT("lowerarm_r"), TEXT("hand_r"),     28.f);
	AddCapsuleBody(TEXT("hand_r"),     TEXT("hook_03_r"),  22.f);

	AddSphereBody(TEXT("clavicle_l"), 32.f, FVector(14.f, 0.f, 6.f), false, true);
	AddCapsuleBody(TEXT("upperarm_l"),     TEXT("lowerarm_l"),     24.f);
	AddCapsuleBody(TEXT("lowerarm_l"),     TEXT("hand_l"),         28.f);
	AddCapsuleBody(TEXT("jaw_inner_01_l"), TEXT("jaw_inner_03_l"), 18.f);
	AddCapsuleBody(TEXT("jaw_outer_01_l"), TEXT("jaw_outer_03_l"), 18.f);

	AddCapsuleBody(TEXT("thigh_r"), TEXT("calf_r"), 26.f);
	AddCapsuleBody(TEXT("calf_r"),  TEXT("foot_r"), 22.f);
	AddSphereBody(TEXT("foot_r"),   22.f, FVector(0.f, -10.f, -6.f), false, true);
	AddCapsuleBody(TEXT("thigh_l"), TEXT("calf_l"), 26.f);
	AddCapsuleBody(TEXT("calf_l"),  TEXT("foot_l"), 22.f);
	AddSphereBody(TEXT("foot_l"),   22.f, FVector(0.f, -10.f, -6.f), false, true);

	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

// ============================================================================
// Editor Authoring 2: 15 Vertex-Fitted Convex Hull Heavy-Iron Chaos Ragdoll V3
// - Dedicated PM_GantryJuggernaut_HeavyIron (Friction=0.90, Restitution=0.03)
// - NO root<->pelvis constraint! (Pelvis is free ragdoll root; root is non-colliding kinematic!)
// - Ultra-low initial damping (0.04/0.08) + generous collapse limits -> ZERO floating / ZERO upright lock!
// ============================================================================
UPhysicsAsset* AGantryWinchJuggernautBoss::BuildCorpsePhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetImportedModel() || InMesh->GetImportedModel()->LODModels.IsEmpty())
	{
		return nullptr;
	}

	// Dedicated Heavy Cast-Iron PhysicalMaterial (high floor grip 0.90, near-zero bounce 0.03!)
	UPhysicalMaterial* IronPM = LoadObject<UPhysicalMaterial>(nullptr, GantryJuggernautAssets::CorpsePhysMatAssetPath);
	if (!IronPM)
	{
		UPackage* PMPkg = CreatePackage(GantryJuggernautAssets::CorpsePhysMatPkgPath);
		IronPM = NewObject<UPhysicalMaterial>(PMPkg, TEXT("PM_GantryJuggernaut_HeavyIron"), RF_Public | RF_Standalone | RF_Transactional);
		FAssetRegistryModule::AssetCreated(IronPM);
	}
	IronPM->Modify();
	IronPM->Friction = 0.68f;
	IronPM->StaticFriction = 0.72f;
	IronPM->Restitution = 0.03f;
	IronPM->FrictionCombineMode = EFrictionCombineMode::Average;
	IronPM->RestitutionCombineMode = EFrictionCombineMode::Min;
	IronPM->MarkPackageDirty();

	// 14 Rigid-Armored Dynamic Bodies: bolted diving-bell helmet (`head`), 3-tier steel pauldrons (`clavicle_l/r`),
	// and dorsal gantry winch (`spine_03`/`neck_01`) are fused rigidly into `spine_02` -> ZERO helmet/neck mesh tearing!
	const FName Names[] = {
		TEXT("pelvis"), TEXT("spine_01"), TEXT("spine_02"),
		TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hook_01_r"),
		TEXT("upperarm_l"), TEXT("lowerarm_l"),
		TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"),
		TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l")
	};
	const float Masses[] = {
		65.f, 42.f, 117.f,
		26.f, 45.f, 18.f,
		26.f, 48.f,
		32.f, 22.f, 15.f,
		32.f, 22.f, 15.f
	};

	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
	{
		if (Ref.GetParentIndex(I) >= 0)
		{
			Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];
		}
	}

	TArray<int32> BoneToBody;
	BoneToBody.Init(INDEX_NONE, Ref.GetNum());
	for (int32 I = 0; I < UE_ARRAY_COUNT(Names); ++I)
	{
		const int32 Bone = Ref.FindBoneIndex(Names[I]);
		if (Bone == INDEX_NONE)
		{
			UE_LOG(LogTemp, Error, TEXT("JUGGERNAUT_CORPSE_PHYSICS missing bone %s"), *Names[I].ToString());
			return nullptr;
		}
		BoneToBody[Bone] = I;
	}

	auto MapBone = [&](const TCHAR* BName, int32 RegionIdx)
	{
		if (const int32 Bi = Ref.FindBoneIndex(BName); Bi != INDEX_NONE)
		{
			BoneToBody[Bi] = RegionIdx;
		}
	};
	MapBone(TEXT("spine_03"),   2); // Rigid upper boiler + dorsal gantry -> spine_02
	MapBone(TEXT("neck_01"),    2);
	MapBone(TEXT("head"),       2); // Bolted diving-bell helmet fused rigidly to iron boiler chassis -> ZERO neck stretch!
	MapBone(TEXT("clavicle_r"), 2); // Rigid 3-tier steel pauldrons stay locked to spine_02 hull (ZERO shoulder stretching!)
	MapBone(TEXT("clavicle_l"), 2);

	// Inherit leaf/weapon bones from nearest parent region (`hand_r`->`lowerarm_r`, `jaw_*`->`lowerarm_l`, `ball_*`->`foot_*`)
	for (int32 Bone = 0; Bone < Ref.GetNum(); ++Bone)
	{
		if (BoneToBody[Bone] == INDEX_NONE && Ref.GetParentIndex(Bone) >= 0)
		{
			BoneToBody[Bone] = BoneToBody[Ref.GetParentIndex(Bone)];
		}
	}

	TArray<TArray<FVector>> Points;
	Points.SetNum(UE_ARRAY_COUNT(Names));
	for (const auto& Section : InMesh->GetImportedModel()->LODModels[0].Sections)
	{
		for (int32 V = 0; V < Section.SoftVertices.Num(); V += 2)
		{
			const auto& Vertex = Section.SoftVertices[V];
			int32 BestInf = 0;
			for (int32 J = 1; J < MAX_TOTAL_INFLUENCES; ++J)
			{
				if (Vertex.InfluenceWeights[J] > Vertex.InfluenceWeights[BestInf])
				{
					BestInf = J;
				}
			}
			const int32 Bone = Section.BoneMap[Vertex.InfluenceBones[BestInf]];
			const int32 Region = BoneToBody[Bone];
			if (Region != INDEX_NONE)
			{
				Points[Region].Add(Frames[Ref.FindBoneIndex(Names[Region])].InverseTransformPosition(FVector(Vertex.Position)));
			}
		}
	}

	const FString PkgPath = TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Meshes/PA_GantryWinchJuggernaut_Corpse");
	UPackage* Package = CreatePackage(*PkgPath);
	UPhysicsAsset* Asset = FindObject<UPhysicsAsset>(Package, TEXT("PA_GantryWinchJuggernaut_Corpse"));
	if (!Asset)
	{
		Asset = NewObject<UPhysicsAsset>(Package, TEXT("PA_GantryWinchJuggernaut_Corpse"), RF_Public | RF_Standalone | RF_Transactional);
	}
	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	// ZERO kinematic `root` helper body! SkeletalBodySetups[0] IS `pelvis` (free dynamic ragdoll root)
	// so `SetSimulatePhysics(true)` + `SetAllBodiesSimulatePhysics(true)` moves the entire mesh freely under gravity!

	for (int32 I = 0; I < UE_ARRAY_COUNT(Names); ++I)
	{
		auto* Setup = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Setup->BoneName = Names[I];
		Setup->PhysicsType = PhysType_Default;
		Setup->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Setup->PhysMaterial = IronPM;

		if (Points[I].Num() >= 8)
		{
			// 134-direction surface support points -> tight convex hull flush on visible iron skin!
			FKConvexElem Shape;
			for (int32 DirIdx = 0; DirIdx < 134; ++DirIdx)
			{
				FVector Dir;
				if (DirIdx < 6)
				{
					Dir = FVector::ZeroVector;
					Dir[DirIdx / 2] = (DirIdx % 2) ? 1.0 : -1.0;
				}
				else
				{
					const double Z = 1.0 - 2.0 * (DirIdx - 6 + 0.5) / 128.0;
					const double Angle = (DirIdx - 6) * 2.399963229728653;
					const double Radius = FMath::Sqrt(FMath::Max(0.0, 1.0 - Z * Z));
					Dir = FVector(Radius * FMath::Cos(Angle), Radius * FMath::Sin(Angle), Z);
				}
				double Best = -TNumericLimits<double>::Max();
				FVector Support = FVector::ZeroVector;
				for (const FVector& P : Points[I])
				{
					const double D = FVector::DotProduct(P, Dir);
					if (D > Best)
					{
						Best = D;
						Support = P;
					}
				}
				Shape.VertexData.AddUnique(Support);
			}
			Shape.UpdateElemBox();
			UE_LOG(LogTemp, Display, TEXT("JUGGERNAUT_CORPSE_HULL bone=%s verts=%d hull_pts=%d size=(%.1f,%.1f,%.1f)"),
				*Names[I].ToString(), Points[I].Num(), Shape.VertexData.Num(),
				Shape.ElemBox.GetSize().X, Shape.ElemBox.GetSize().Y, Shape.ElemBox.GetSize().Z);
			Setup->AggGeom.ConvexElems.Add(MoveTemp(Shape));
		}
		else
		{
			// Anatomical upperarm bridge capsule (upperarm_l/r -> lowerarm_l/r) so ZERO intermediate arm bone is skipped
			// between spine_02 and lowerarm -> eliminates shoulder-to-elbow skin cone stretching completely!
			const int32 SIdx = Ref.FindBoneIndex(Names[I]);
			const FName ChildName = (Names[I] == TEXT("upperarm_r")) ? FName(TEXT("lowerarm_r")) : FName(TEXT("lowerarm_l"));
			const int32 EIdx = Ref.FindBoneIndex(ChildName);
			if (SIdx != INDEX_NONE && EIdx != INDEX_NONE)
			{
				const FTransform& BoneT = Frames[SIdx];
				const FVector A = BoneT.GetLocation();
				const FVector B = Frames[EIdx].GetLocation();
				const FVector Delta = B - A;
				const float Len = float(Delta.Size());
				const FVector MidWorld = 0.5f * (A + B);
				const FQuat WorldRot = FRotationMatrix::MakeFromZ(Delta.GetSafeNormal()).ToQuat();
				const FTransform LocalT = FTransform(WorldRot, MidWorld).GetRelativeTransform(BoneT);
				const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
				FKSphylElem Cap;
				Cap.Center = LocalT.GetLocation();
				Cap.Rotation = LocalT.GetRotation().Rotator();
				Cap.Radius = 22.f * ScaleInv;
				Cap.Length = FMath::Max(12.f, Len - 22.f * 0.5f) * ScaleInv;
				Setup->AggGeom.SphylElems.Add(Cap);
				UE_LOG(LogTemp, Display, TEXT("JUGGERNAUT_CORPSE_CAPSULE bone=%s child=%s len=%.1f rad=22.0"),
					*Names[I].ToString(), *ChildName.ToString(), Len);
			}
		}
		Setup->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Setup->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Setup->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Setup->DefaultInstance.SetResponseToChannel(ECC_Camera, ECR_Ignore);
		Setup->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Setup->DefaultInstance.SetResponseToChannel(ECC_WorldStatic, ECR_Block);
		Setup->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, ECR_Block);
		Setup->DefaultInstance.LinearDamping = 0.04f;
		Setup->DefaultInstance.AngularDamping = 0.08f;
		Setup->DefaultInstance.SetMassOverride(Masses[I], true);
		Setup->DefaultInstance.bUseCCD = true;
		Setup->DefaultInstance.PositionSolverIterationCount = 18;
		Setup->DefaultInstance.VelocitySolverIterationCount = 10;
		Setup->InvalidatePhysicsData();
		Setup->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Setup);
	}
	Asset->UpdateBodySetupIndexMap();

	// Connect every dynamic body (SKIPPING pelvis!) to its nearest ancestor using ANATOMICALLY ALIGNED
	// FRotationMatrix::MakeFromXZ(LongAxis, HingeZ) frames (X=Twist along bone, Z=Swing1 flexion hinge, Y=Swing2 lateral)!
	const auto BoneLoc = [&](const TCHAR* BName) -> FVector
	{
		const int32 BIdx = Ref.FindBoneIndex(BName);
		return (BIdx != INDEX_NONE) ? Frames[BIdx].GetLocation() : FVector::ZeroVector;
	};
	const FVector CharFwd  = (BoneLoc(TEXT("ball_l")) - BoneLoc(TEXT("foot_l"))).GetSafeNormal2D(UE_SMALL_NUMBER, FVector(0.f, -1.f, 0.f));
	const FVector CharLeft = (BoneLoc(TEXT("thigh_l")) - BoneLoc(TEXT("thigh_r"))).GetSafeNormal2D(UE_SMALL_NUMBER, FVector(1.f, 0.f, 0.f));
	const FVector CharUp   = FVector::UpVector;

	auto ChildDirForBone = [&](FName BoneName, int32 BoneIdx, int32 ParentIdx) -> FVector
	{
		static const TMap<FName, FName> PrimaryChild = {
			{ TEXT("pelvis"),     TEXT("spine_01") },
			{ TEXT("spine_01"),   TEXT("spine_02") },
			{ TEXT("spine_02"),   TEXT("head") },
			{ TEXT("thigh_r"),    TEXT("calf_r") },
			{ TEXT("calf_r"),     TEXT("foot_r") },
			{ TEXT("foot_r"),     TEXT("ball_r") },
			{ TEXT("thigh_l"),    TEXT("calf_l") },
			{ TEXT("calf_l"),     TEXT("foot_l") },
			{ TEXT("foot_l"),     TEXT("ball_l") },
			{ TEXT("upperarm_r"), TEXT("lowerarm_r") },
			{ TEXT("lowerarm_r"), TEXT("hand_r") },
			{ TEXT("hook_01_r"),  TEXT("hook_03_r") },
			{ TEXT("upperarm_l"), TEXT("lowerarm_l") },
			{ TEXT("lowerarm_l"), TEXT("hand_l") },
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

	for (int32 I = 0; I < UE_ARRAY_COUNT(Names); ++I)
	{
		if (Names[I] == TEXT("pelvis")) continue; // Pelvis is the FREE ragdoll root under gravity!

		const int32 Bone = Ref.FindBoneIndex(Names[I]);
		int32 Parent = Ref.GetParentIndex(Bone);
		while (Parent >= 0)
		{
			const FName ParentName = Ref.GetBoneName(Parent);
			if (ParentName != TEXT("root") && Asset->FindBodyIndex(ParentName) != INDEX_NONE)
			{
				break;
			}
			Parent = Ref.GetParentIndex(Parent);
		}
		if (Parent < 0) continue;

		const FName ParentName = Ref.GetBoneName(Parent);
		auto* Joint = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
		auto& C = Joint->DefaultInstance;
		C.JointName = Names[I];
		C.ConstraintBone1 = Names[I];
		C.ConstraintBone2 = ParentName;

		const FVector LongAxis = ChildDirForBone(Names[I], Bone, Parent);
		FVector HingeZ = CharLeft;
		if (FMath::Abs(FVector::DotProduct(LongAxis, HingeZ)) > 0.88f) HingeZ = CharUp;
		const FQuat JointWorldRot = FRotationMatrix::MakeFromXZ(LongAxis, HingeZ).ToQuat();
		FQuat ParentFrameRot = JointWorldRot;

		const FString N = Names[I].ToString();
		// Rigid cast-iron boiler torso & armored joints: naturally collapses flat onto chest/side WITHOUT
		// rubber-pretzel folding or stretching shoulder pauldrons!
		FVector Limits(26.f, 20.f, 16.f); // Spine: cleanly accommodates handoff pose with ZERO frame-0 snap!
		if (N.StartsWith(TEXT("thigh_")))
		{
			const FVector BendAxis = JointWorldRot.GetAxisZ();
			const FQuat PosQ(BendAxis, FMath::DegreesToRadians(16.f));
			const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-16.f));
			const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), CharFwd)) ? PosQ : NegQ;
			ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
			Limits = FVector(50.f, 24.f, 16.f);
		}
		else if (N.StartsWith(TEXT("calf_")))
		{
			// True anatomical backward-only knee hinge (0..84 deg) — legs fold naturally without curling under armpits!
			const FVector BendAxis = JointWorldRot.GetAxisZ();
			const FQuat PosQ(BendAxis, FMath::DegreesToRadians(42.f));
			const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-42.f));
			const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), -CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), -CharFwd)) ? PosQ : NegQ;
			ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
			Limits = FVector(42.f, 8.f, 8.f);
		}
		else if (N.StartsWith(TEXT("foot_")))
		{
			Limits = FVector(32.f, 18.f, 15.f);
		}
		else if (N.StartsWith(TEXT("upperarm_")))
		{
			// True anatomical shoulder ball joint beneath rigid 3-tier clavicle pauldron -> ZERO stretched bicep/shoulder cone!
			Limits = FVector(42.f, 34.f, 22.f);
		}
		else if (N.StartsWith(TEXT("lowerarm_")))
		{
			const FVector BendAxis = JointWorldRot.GetAxisZ();
			const FQuat PosQ(BendAxis, FMath::DegreesToRadians(28.f));
			const FQuat NegQ(BendAxis, FMath::DegreesToRadians(-28.f));
			const FQuat PickQ = (FVector::DotProduct(PosQ.RotateVector(LongAxis), CharFwd) > FVector::DotProduct(NegQ.RotateVector(LongAxis), CharFwd)) ? PosQ : NegQ;
			ParentFrameRot = (PickQ * JointWorldRot).GetNormalized();
			Limits = FVector(38.f, 14.f, 16.f);
		}
		else if (N == TEXT("hook_01_r"))
		{
			Limits = FVector(48.f, 40.f, 22.f);
		}
		else if (N == TEXT("head"))
		{
			Limits = FVector(22.f, 18.f, 16.f);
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
		Joint->SetDefaultProfile(C);
		Asset->ConstraintSetup.Add(Joint);
		Asset->DisableCollision(Asset->FindBodyIndex(Names[I]), Asset->FindBodyIndex(ParentName));
	}

	// Disable self-collisions between oversized cast-iron armored parts while preserving full world collision!
	for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
	{
		for (int32 J = I + 1; J < Asset->SkeletalBodySetups.Num(); ++J)
		{
			Asset->DisableCollision(I, J);
		}
	}

	Asset->UpdateBoundsBodiesArray();
	Asset->MarkPackageDirty();

	// Enable LOD0 CPU access so M66CorpseSurface::GroundAnimated works cleanly for the budget-exhausted fallback!
	if (FSkeletalMeshLODInfo* LOD0 = InMesh->GetLODInfo(0); LOD0 && !LOD0->bAllowCPUAccess)
	{
		InMesh->Modify();
		LOD0->bAllowCPUAccess = true;
		InMesh->PostEditChange();
		InMesh->MarkPackageDirty();
	}

	UE_LOG(LogTemp, Display, TEXT("JUGGERNAUT_CORPSE_PHYSICS bodies=%d joints=%d convex=%d"),
		Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num(), UE_ARRAY_COUNT(Names));
	return Asset;
#else
	return nullptr;
#endif
}
