#include "MagicCrystalConstructBoss.h"
#include "../Audio/ColdSteelSpatialAudio.h"

#include "BlueCrystalKnightAttacks.h"
#include "BlueCrystalKnight.h"
#include "ScorchedFireMage.h"
#include "BlueCrystalOreSpider.h"
#include "BlueCrystalResearcherAttacks.h"
#include "FPSCombatHealthComponent.h"
#include "MagicCrystalConstructAnimInstance.h"
#include "MagicCrystalConstructAttacks.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "SymbioticHeartCombatKit.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSFrostSurfaceMesh.h"
#include "../Skills/FPSIceSpikeVolley.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/OverlapResult.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NavigationSystem.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace CrystalConstructAssets
{
	// Bespoke Dual-Phase Meshes & VFX (/Game/Monsters/MineZombies/MagicCrystalConstruct/)
	const TCHAR* Phase1MoundPath         = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Meshes/SM_MagicCrystalConstruct_Phase1Mound.SM_MagicCrystalConstruct_Phase1Mound");
	const TCHAR* Phase2MeshPath          = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Meshes/SK_MagicCrystalConstruct_Phase2.SK_MagicCrystalConstruct_Phase2");
	const TCHAR* Phase1AuraPath          = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/SM_MagicCrystalConstruct_Phase1Aura.SM_MagicCrystalConstruct_Phase1Aura");
	const TCHAR* Phase2AuraPath          = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/SM_MagicCrystalConstruct_Phase2Aura.SM_MagicCrystalConstruct_Phase2Aura");
	const TCHAR* CoreAbyssMeshPath       = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/SM_Construct_CoreAbyssPit.SM_Construct_CoreAbyssPit");
	const TCHAR* CoreSingularityMeshPath = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/SM_Construct_CoreSingularity.SM_Construct_CoreSingularity");
	const TCHAR* CoreVortexSwirlMeshPath = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/SM_Construct_CoreVortexSwirl.SM_Construct_CoreVortexSwirl");
	const TCHAR* CoreArcRingsMeshPath    = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/SM_Construct_CoreArcRings.SM_Construct_CoreArcRings");
	const TCHAR* CoreCoronaRaysMeshPath  = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/VFX/SM_Construct_CoreCoronaRays.SM_Construct_CoreCoronaRays");
	const TCHAR* DebrisPaths[4]          = {
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_01.SM_MagicCrystalConstruct_Debris_01"),
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_02.SM_MagicCrystalConstruct_Debris_02"),
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_03.SM_MagicCrystalConstruct_Debris_03"),
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_04.SM_MagicCrystalConstruct_Debris_04"),
	};

	// Bespoke Zero-VRAM Procedural SM6 Materials + Approved Reused Project Materials
	const TCHAR* CoreAbyssMatPath    = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_CoreAbyss.M_MagicCrystalConstruct_CoreAbyss");
	const TCHAR* CoreHeartMatPath    = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_CoreHeart.M_MagicCrystalConstruct_CoreHeart");
	const TCHAR* VortexCoreMatPath   = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_VortexCore.M_MagicCrystalConstruct_VortexCore");
	const TCHAR* CoreCoronaMatPath   = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_CoreCorona.M_MagicCrystalConstruct_CoreCorona");
	const TCHAR* EtherealAuraMatPath = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_EtherealAura.M_MagicCrystalConstruct_EtherealAura");
	const TCHAR* CrystalMatPath      = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal.M_BlueCrystalKnight_Crystal");
	const TCHAR* HostRockMatPath     = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock.M_BlueCrystalSpider_HostRock");
	const TCHAR* AuraMoteMatPath     = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_AuraMote.M_BlueCrystalKnight_AuraMote");

	// 10x Authored 60fps Phase 2 AnimSequences (including dedicated A_Construct_Eruption!)
	const TCHAR* IdleAnimPath     = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Idle.A_Construct_Idle");
	const TCHAR* MoveAnimPath     = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Move.A_Construct_Move");
	const TCHAR* EmergeAnimPath   = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Phase2Emerge.A_Construct_Phase2Emerge");
	const TCHAR* SlamAnimPath     = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Slam.A_Construct_Slam");
	const TCHAR* VolleyAnimPath   = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Volley.A_Construct_Volley");
	const TCHAR* PulseAnimPath    = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Pulse.A_Construct_Pulse");
	const TCHAR* EruptionAnimPath = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Eruption.A_Construct_Eruption");
	const TCHAR* HitAnimPath      = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Hit.A_Construct_Hit");
	const TCHAR* StaggerAnimPath  = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Stagger.A_Construct_Stagger");
	const TCHAR* DeathAnimPath    = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations/A_Construct_Death.A_Construct_Death");

	// Reused Shared VFX & Audio (+0 MB VRAM)
	const TCHAR* ShardMeshPath       = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
	const TCHAR* PulseSoundPath      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
	// V3 User spec: Death uses BlueCrystalResearcher's self-blast ResonancePulse attack SFX!
	const TCHAR* DeathSoundPath      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
	const TCHAR* VolleyCastSoundPath = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/S_Anna_CrystalVolleyCast.S_Anna_CrystalVolleyCast");

	// Exact UE5 local-space core anchors verified via coord_probe (Blender -Y Front -> UE Mesh +Y!)
	const FVector Phase1CoreVisualLocal   = FVector(0.f, 66.f, 124.f);
	const FVector Phase1CoreWeakspotLocal = FVector(0.f, 74.f, 124.f);
	const FVector Phase2CoreVisualCSOff   = FVector(0.f, 4.f, 0.f);
	const FVector Phase2CoreWeakspotCSOff = FVector(0.f, 8.f, 0.f);
	constexpr float Phase1CoreScale       = 1.85f;
	constexpr float Phase1WeakspotRadius  = 48.f;
	constexpr float Phase2WeakspotRadius  = 26.f;
	constexpr float WeakspotFlashDuration = 0.24f;
}

static FTransform ComputeBoneRefCSTransform(const USkeletalMesh* Mesh, const FName BoneName)
{
	if (!Mesh) return FTransform::Identity;
	const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton();
	int32 Idx = Ref.FindBoneIndex(BoneName);
	if (Idx == INDEX_NONE) return FTransform::Identity;
	const TArray<FTransform>& LocalPoses = Ref.GetRefBonePose();
	FTransform CS = LocalPoses[Idx];
	Idx = Ref.GetParentIndex(Idx);
	while (Idx != INDEX_NONE)
	{
		CS = CS * LocalPoses[Idx];
		Idx = Ref.GetParentIndex(Idx);
	}
	return CS;
}

static TAutoConsoleVariable<int32> CVarConstructAuraVFX(
	TEXT("fps.MagicCrystalConstruct.AuraVFX"),
	1,
	TEXT("Enable orbiting ethereal blue glow veil, rising sapphire motes & soft core light on MagicCrystalConstructBoss (1=On, 0=Off)."),
	ECVF_Default);

AMagicCrystalConstructBoss::AMagicCrystalConstructBoss(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(40.f);
	SetMinNetUpdateFrequency(4.f);
	SetNetCullDistanceSquared(FMath::Square(8500.f));
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	static ConstructorHelpers::FClassFinder<AAIController> AI(TEXT("/Game/Monsters/AI/BP_MonsterAIController"));
	AIControllerClass = AI.Succeeded() ? AI.Class.Get() : AMonsterAIController::StaticClass();
	bUseControllerRotationYaw = false;

	Tags.AddUnique(TEXT("MagicCrystalConstructBoss"));
	Tags.AddUnique(TEXT("DungeonBoss"));
	Tags.AddUnique(TEXT("Boss"));
	Tags.AddUnique(TEXT("KnockdownImmune"));

	// Movement uses the capsule; ranged bullet/bow/spell traces bypass the capsule (ECC_Visibility=Ignore)
	// so precision shots reach the recessed central glowing core weakspot cleanly in both phases!
	GetCapsuleComponent()->InitCapsuleSize(CapsuleRadius, CapsuleHalfHeight);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);

	if (auto* Move = Cast<UMonsterCharacterMovementComponent>(GetCharacterMovement()))
	{
		Move->ConfigureWideBodyStairs(62.f, 204.f);
		Move->bOrientRotationToMovement = true;
		Move->GetNavMovementProperties()->bUseAccelerationForPaths = true;
		Move->RotationRate = FRotator(0.f, 340.f, 0.f);
		Move->MaxWalkSpeed = MoveSpeed;
		Move->MaxAcceleration = 1300.f;
		Move->BrakingDecelerationWalking = 1300.f;
	}

	// Phase 2 SkeletalMesh (1.25x stature = 389 cm, Blender -Y Front -> Yaw -90 aligns 0.00° with Actor +X; smooth crossfade AnimInstance!)
	if (auto* M = GetMesh())
	{
		M->SetRelativeLocation(FVector(0.f, 0.f, -CapsuleHalfHeight));
		M->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
		M->SetRelativeScale3D(FVector(ModelScale));
		M->SetCollisionProfileName(TEXT("CharacterMesh"));
		M->SetCollisionObjectType(ECC_Pawn);
		M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		M->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		M->SetAnimInstanceClass(UMagicCrystalConstructAnimInstance::StaticClass());
		M->SetDisablePostProcessBlueprint(true);
		M->SetBoundsScale(2.0f);
		M->bReceivesDecals = false;
		M->bEnableUpdateRateOptimizations = true;
		M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		M->SetVisibility(false, true);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("Combat"));
	CreateDefaultSubobject<UCombatStatusFormula>(TEXT("CombatStatus"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	// Phase 1 Mountain-Shaped Crystal Mound (1.25x = 607 x 550 x 455 cm, flush grounded at Z = -CapsuleHalfHeight, Blender -Y Front -> Yaw -90)
	Phase1MoundMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Phase1MoundMesh"));
	Phase1MoundMesh->SetupAttachment(RootComponent);
	Phase1MoundMesh->SetRelativeLocation(FVector(0.f, 0.f, -CapsuleHalfHeight));
	Phase1MoundMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	Phase1MoundMesh->SetRelativeScale3D(FVector(ModelScale));
	Phase1MoundMesh->SetMobility(EComponentMobility::Movable);
	Phase1MoundMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Phase1MoundMesh->SetCollisionObjectType(ECC_WorldDynamic);
	Phase1MoundMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	Phase1MoundMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Phase1MoundMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Phase1MoundMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	Phase1MoundMesh->SetCastShadow(true);
	Phase1MoundMesh->bReceivesDecals = false;
	Phase1MoundMesh->SetCanEverAffectNavigation(false);
	Phase1MoundMesh->SetCullDistance(7200.f);

	// Central Glowing Core Weakspot Hit Volume (Phase 1 front geode core / Phase 2 ChestVortex socket)
	CoreWeakpointSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CoreWeakpointSphere"));
	CoreWeakpointSphere->SetupAttachment(Phase1MoundMesh);
	CoreWeakpointSphere->SetRelativeLocation(CrystalConstructAssets::Phase1CoreWeakspotLocal);
	CoreWeakpointSphere->InitSphereRadius(CrystalConstructAssets::Phase1WeakspotRadius);
	CoreWeakpointSphere->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	CoreWeakpointSphere->SetCollisionObjectType(ECC_Pawn);
	CoreWeakpointSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	CoreWeakpointSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	CoreWeakpointSphere->SetGenerateOverlapEvents(false);
	CoreWeakpointSphere->SetCanEverAffectNavigation(false);

	auto ConfigureAuraShell = [](UStaticMeshComponent* Comp, float CullDist = 5200.f)
	{
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetGenerateOverlapEvents(false);
		Comp->SetCanEverAffectNavigation(false);
		Comp->SetCastShadow(false);
		Comp->SetVisibleInRayTracing(false);
		Comp->bAffectDynamicIndirectLighting = false;
		Comp->bAffectDistanceFieldLighting = false;
		Comp->bReceivesDecals = false;
		Comp->SetCullDistance(CullDist);
	};

	Phase1AuraMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Phase1AuraMesh"));
	Phase1AuraMesh->SetupAttachment(Phase1MoundMesh);
	ConfigureAuraShell(Phase1AuraMesh);

	Phase2AuraMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Phase2AuraMesh"));
	Phase2AuraMesh->SetupAttachment(GetMesh());
	ConfigureAuraShell(Phase2AuraMesh);
	Phase2AuraMesh->SetVisibility(false, true);

	// Multi-Layer AAA Central Sapphire Mana Singularity VFX Assembly (re-parents from Phase 1 geode -> Phase 2 ChestVortex!)
	CoreVisualRoot = CreateDefaultSubobject<USceneComponent>(TEXT("CoreVisualRoot"));
	CoreVisualRoot->SetupAttachment(Phase1MoundMesh);
	CoreVisualRoot->SetRelativeLocation(CrystalConstructAssets::Phase1CoreVisualLocal);
	CoreVisualRoot->SetRelativeScale3D(FVector(CrystalConstructAssets::Phase1CoreScale));

	CoreAbyssMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CoreAbyssMesh"));
	CoreAbyssMesh->SetupAttachment(CoreVisualRoot);
	ConfigureAuraShell(CoreAbyssMesh, 6200.f);

	CoreSingularityMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CoreSingularityMesh"));
	CoreSingularityMesh->SetupAttachment(CoreVisualRoot);
	ConfigureAuraShell(CoreSingularityMesh, 6200.f);

	CoreVortexSwirlMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CoreVortexSwirlMesh"));
	CoreVortexSwirlMesh->SetupAttachment(CoreVisualRoot);
	ConfigureAuraShell(CoreVortexSwirlMesh, 6200.f);

	CoreArcRingsMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CoreArcRingsMesh"));
	CoreArcRingsMesh->SetupAttachment(CoreVisualRoot);
	ConfigureAuraShell(CoreArcRingsMesh, 5800.f);

	CoreCoronaRaysMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CoreCoronaRaysMesh"));
	CoreCoronaRaysMesh->SetupAttachment(CoreVisualRoot);
	ConfigureAuraShell(CoreCoronaRaysMesh, 5400.f);

	// 1-Draw-Call Orbiting Rising Sapphire Motes ISM (44 instances, completely disabled on DedicatedServer)
	AuraMotesISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("AuraMotesISM"));
	AuraMotesISM->SetupAttachment(RootComponent);
	AuraMotesISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	AuraMotesISM->SetGenerateOverlapEvents(false);
	AuraMotesISM->SetCanEverAffectNavigation(false);
	AuraMotesISM->SetCastShadow(false);
	AuraMotesISM->SetVisibleInRayTracing(false);
	AuraMotesISM->bAffectDynamicIndirectLighting = false;
	AuraMotesISM->bAffectDistanceFieldLighting = false;
	AuraMotesISM->bReceivesDecals = false;
	AuraMotesISM->SetCullDistances(2600, 4200);

	// 1-Draw-Call Swirling Inward Core Plasma Sparks ISM (24 instances, completely disabled on DedicatedServer)
	CoreSparksISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("CoreSparksISM"));
	CoreSparksISM->SetupAttachment(RootComponent);
	CoreSparksISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CoreSparksISM->SetGenerateOverlapEvents(false);
	CoreSparksISM->SetCanEverAffectNavigation(false);
	CoreSparksISM->SetCastShadow(false);
	CoreSparksISM->SetVisibleInRayTracing(false);
	CoreSparksISM->bAffectDynamicIndirectLighting = false;
	CoreSparksISM->bAffectDistanceFieldLighting = false;
	CoreSparksISM->bReceivesDecals = false;
	CoreSparksISM->SetCullDistances(2200, 3800);

	// Compliant Shadowless Cool Sapphire Core Glow Light (ue5-lighting-workflow: k=7.2, NoShadow, InvExp=0.76, scaled 1.25x)
	CoreAuraLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("CoreAuraLight"));
	CoreAuraLight->SetupAttachment(RootComponent);
	CoreAuraLight->SetRelativeLocation(FVector(0.f, 0.f, 88.f * ModelScale));
	CoreAuraLight->SetUseInverseSquaredFalloff(false);
	CoreAuraLight->SetIntensityUnits(ELightUnits::Unitless);
	CoreAuraLight->SetLightFalloffExponent(7.2f);
	CoreAuraLight->SetAttenuationRadius(540.f * ModelScale);
	CoreAuraLight->SetIntensity(2.4f);
	CoreAuraLight->SetLightColor(FLinearColor(0.14f, 0.56f, 1.0f, 1.f));
	CoreAuraLight->SetSourceRadius(34.f * ModelScale);
	CoreAuraLight->SetSoftSourceRadius(68.f * ModelScale);
	CoreAuraLight->SetSpecularScale(0.20f);
	CoreAuraLight->SetInverseExposureBlend(0.76f);
	CoreAuraLight->SetCastShadows(false);
	CoreAuraLight->SetCastVolumetricShadow(false);
	CoreAuraLight->SetVolumetricScatteringIntensity(0.f);
	CoreAuraLight->MaxDrawDistance = 4400.f;
	CoreAuraLight->MaxDistanceFadeRange = 800.f;
}

void AMagicCrystalConstructBoss::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::Phase1MoundPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::Phase2MeshPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::IdleAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::MoveAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::EmergeAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::SlamAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::VolleyAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::PulseAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::EruptionAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::HitAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::StaggerAnimPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::DeathAnimPath));

	if (!bIncludeVisuals) return;

	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::Phase1AuraPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::Phase2AuraPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreAbyssMeshPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreSingularityMeshPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreVortexSwirlMeshPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreArcRingsMeshPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreCoronaRaysMeshPath));
	for (const TCHAR* P : CrystalConstructAssets::DebrisPaths) Out.AddUnique(FSoftObjectPath(P));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreAbyssMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreHeartMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::VortexCoreMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CoreCoronaMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::EtherealAuraMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::CrystalMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::HostRockMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::AuraMoteMatPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::ShardMeshPath));
	Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::InwardMistPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::PulseSoundPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::DeathSoundPath));
	Out.AddUnique(FSoftObjectPath(CrystalConstructAssets::VolleyCastSoundPath));

	// V3 Phase 2 signature attacks, reused SymbioticHeart Crystal Meteor barrage, Phase 1 Researcher crystal VFX & summoned BlueCrystalOreSpider preloads (zero runtime hitch!)
	AConstructPurpleVolleyArray::GatherAssetPaths(Out, bIncludeVisuals);
	AConstructGlacialDomainAttack::GatherAssetPaths(Out, bIncludeVisuals);
	AConstructCrystalGreatswordAttack::GatherAssetPaths(Out, bIncludeVisuals);
	ASymbioticCrystalMeteor::GatherAssetPaths(Out, bIncludeVisuals);
	ABlueCrystalOreSpider::GatherAssetPaths(Out, bIncludeVisuals);
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonFissure.M_ForemanSummonFissure")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonBlackSmoke.M_ForemanSummonBlackSmoke")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_VeinSpike.SM_CrystalResearcher_VeinSpike")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_Needle.SM_CrystalResearcher_Needle")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_Crystal.MI_CrystalResearcher_Crystal")));
	}
}

void AMagicCrystalConstructBoss::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMagicCrystalConstructBoss, MaxHealth);
	DOREPLIFETIME(AMagicCrystalConstructBoss, Health);
	DOREPLIFETIME(AMagicCrystalConstructBoss, Phase);
	DOREPLIFETIME(AMagicCrystalConstructBoss, State);
	DOREPLIFETIME(AMagicCrystalConstructBoss, SkillCueSerial);
	DOREPLIFETIME(AMagicCrystalConstructBoss, bTransitionExploded);
}

void AMagicCrystalConstructBoss::EnsureAssetsLoaded()
{
	if (bAssetsLoaded || HasAnyFlags(RF_ClassDefaultObject)) return;
	bAssetsLoaded = true;

	Phase1MoundAsset = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::Phase1MoundPath);
	Phase2MeshAsset  = LoadObject<USkeletalMesh>(nullptr, CrystalConstructAssets::Phase2MeshPath);
	IdleClip         = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::IdleAnimPath);
	MoveClip         = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::MoveAnimPath);
	EmergeClip       = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::EmergeAnimPath);
	SlamClip         = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::SlamAnimPath);
	VolleyClip       = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::VolleyAnimPath);
	PulseClip        = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::PulseAnimPath);
	EruptionClip     = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::EruptionAnimPath);
	HitClip          = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::HitAnimPath);
	StaggerClip      = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::StaggerAnimPath);
	DeathClip        = LoadObject<UAnimSequence>(nullptr, CrystalConstructAssets::DeathAnimPath);

	if (Phase1MoundMesh && Phase1MoundAsset)
	{
		Phase1MoundMesh->SetStaticMesh(Phase1MoundAsset);
	}
	if (GetMesh() && Phase2MeshAsset)
	{
		GetMesh()->SetSkeletalMeshAsset(Phase2MeshAsset);
		if (!Cast<UMagicCrystalConstructAnimInstance>(GetMesh()->GetAnimInstance()))
		{
			GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
			GetMesh()->SetAnimInstanceClass(UMagicCrystalConstructAnimInstance::StaticClass());
		}
	}

	if (GetNetMode() != NM_DedicatedServer)
	{
		Phase1AuraAsset      = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::Phase1AuraPath);
		Phase2AuraAsset      = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::Phase2AuraPath);
		CoreAbyssAsset       = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::CoreAbyssMeshPath);
		CoreSingularityAsset = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::CoreSingularityMeshPath);
		CoreVortexSwirlAsset = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::CoreVortexSwirlMeshPath);
		CoreArcRingsAsset    = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::CoreArcRingsMeshPath);
		CoreCoronaRaysAsset  = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::CoreCoronaRaysMeshPath);
		CoreInwardMistAsset  = LoadObject<UNiagaraSystem>(nullptr, FrostSurfaceMesh::InwardMistPath);
		ShardMeshAsset       = LoadObject<UStaticMesh>(nullptr, CrystalConstructAssets::ShardMeshPath);
		AuraMoteMatAsset     = LoadObject<UMaterialInterface>(nullptr, CrystalConstructAssets::AuraMoteMatPath);
		PulseSoundAsset      = LoadObject<USoundBase>(nullptr, CrystalConstructAssets::PulseSoundPath);
		DeathSoundAsset      = LoadObject<USoundBase>(nullptr, CrystalConstructAssets::DeathSoundPath);
		VolleyCastSoundAsset = LoadObject<USoundBase>(nullptr, CrystalConstructAssets::VolleyCastSoundPath);

		DebrisMeshAssets.Reset();
		for (const TCHAR* P : CrystalConstructAssets::DebrisPaths)
		{
			if (UStaticMesh* DM = LoadObject<UStaticMesh>(nullptr, P))
			{
				DebrisMeshAssets.Add(DM);
			}
		}

		if (Phase1AuraMesh && Phase1AuraAsset) Phase1AuraMesh->SetStaticMesh(Phase1AuraAsset);
		if (Phase2AuraMesh && Phase2AuraAsset) Phase2AuraMesh->SetStaticMesh(Phase2AuraAsset);
		if (CoreAbyssMesh && CoreAbyssAsset) CoreAbyssMesh->SetStaticMesh(CoreAbyssAsset);
		if (CoreSingularityMesh && CoreSingularityAsset) CoreSingularityMesh->SetStaticMesh(CoreSingularityAsset);
		if (CoreVortexSwirlMesh && CoreVortexSwirlAsset) CoreVortexSwirlMesh->SetStaticMesh(CoreVortexSwirlAsset);
		if (CoreArcRingsMesh && CoreArcRingsAsset) CoreArcRingsMesh->SetStaticMesh(CoreArcRingsAsset);
		if (CoreCoronaRaysMesh && CoreCoronaRaysAsset) CoreCoronaRaysMesh->SetStaticMesh(CoreCoronaRaysAsset);
	}
	else
	{
		if (Phase1AuraMesh)      { Phase1AuraMesh->SetVisibility(false, true);      Phase1AuraMesh->SetComponentTickEnabled(false); }
		if (Phase2AuraMesh)      { Phase2AuraMesh->SetVisibility(false, true);      Phase2AuraMesh->SetComponentTickEnabled(false); }
		if (CoreVisualRoot)      { CoreVisualRoot->SetVisibility(false, true); }
		if (AuraMotesISM)        { AuraMotesISM->SetVisibility(false, true);        AuraMotesISM->SetComponentTickEnabled(false); }
		if (CoreSparksISM)       { CoreSparksISM->SetVisibility(false, true);       CoreSparksISM->SetComponentTickEnabled(false); }
		if (CoreAuraLight)       { CoreAuraLight->SetVisibility(false, true);       CoreAuraLight->SetIntensity(0.f); }
	}
}

void AMagicCrystalConstructBoss::SnapPhase1ToFloorAuthority()
{
	if (!HasAuthority() || !GetWorld()) return;
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight;
	const FVector CurLoc = GetActorLocation();
	FHitResult FloorHit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CrystalConstructFloorSnap), false, this);
	if (GetWorld()->LineTraceSingleByChannel(
			FloorHit,
			CurLoc + FVector(0.f, 0.f, 220.f),
			CurLoc - FVector(0.f, 0.f, 460.f),
			ECC_WorldStatic,
			Params))
	{
		const FVector GroundedLoc(CurLoc.X, CurLoc.Y, FloorHit.ImpactPoint.Z + HalfH);
		SetActorLocation(GroundedLoc, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

void AMagicCrystalConstructBoss::ApplyPhase1ImmunityAndLock(bool bEnableImmovableImmunity)
{
	bPhase1ImmunityActive = bEnableImmovableImmunity;

	if (bEnableImmovableImmunity)
	{
		Tags.AddUnique(TEXT("ControlImmune"));
		Tags.AddUnique(TEXT("KnockbackImmune"));
		Tags.AddUnique(TEXT("ParryImmune"));

		if (auto* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->Velocity = FVector::ZeroVector;
			Move->MaxWalkSpeed = 0.f;
			Move->GravityScale = 0.f;
			Move->DisableMovement();
		}

		if (HasAuthority())
		{
			if (auto* Status = UCombatStatusFormula::GetOrAdd(this))
			{
				Status->ClearAllDebuffs();
				Status->SetStatusImmune(true);
			}
			if (Combat)
			{
				Combat->ForceClearAllReactions();
			}
			if (auto* AI = Cast<AMonsterAIController>(GetController()))
			{
				AI->StopMovement();
			}
		}
	}
	else
	{
		Tags.Remove(TEXT("ControlImmune"));
		Tags.Remove(TEXT("KnockbackImmune"));
		Tags.Remove(TEXT("ParryImmune"));

		if (auto* Move = GetCharacterMovement())
		{
			Move->GravityScale = 1.f;
			Move->MaxWalkSpeed = MoveSpeed;
			Move->SetMovementMode(MOVE_Walking);
		}

		if (HasAuthority())
		{
			if (auto* Status = FindComponentByClass<UCombatStatusFormula>())
			{
				Status->SetStatusImmune(false);
			}
		}
	}
}

void AMagicCrystalConstructBoss::InitDynamicGlowMIDsAndMotesLocal()
{
	if (bAuraVfxInitialized || GetNetMode() == NM_DedicatedServer) return;
	bAuraVfxInitialized = true;

	CrystalGlowMIDs.Reset();
	VortexCoreMIDs.Reset();
	EtherealAuraMIDs.Reset();
	CoreDynamicMIDs.Reset();

	auto BindMeshMIDs = [this](UMeshComponent* Comp)
	{
		if (!Comp) return;
		const int32 NumMats = Comp->GetNumMaterials();
		for (int32 I = 0; I < NumMats; ++I)
		{
			UMaterialInterface* BaseMat = Comp->GetMaterial(I);
			if (!BaseMat) continue;
			const FString MName = BaseMat->GetName();
			if (MName.Contains(TEXT("VortexCore"), ESearchCase::IgnoreCase)
				|| MName.Contains(TEXT("CoreHeart"), ESearchCase::IgnoreCase)
				|| MName.Contains(TEXT("CoreCorona"), ESearchCase::IgnoreCase)
				|| MName.Contains(TEXT("CoreAbyss"), ESearchCase::IgnoreCase))
			{
				if (UMaterialInstanceDynamic* MID = Comp->CreateAndSetMaterialInstanceDynamic(I))
				{
					CoreDynamicMIDs.Add(MID);
					if (MName.Contains(TEXT("VortexCore"), ESearchCase::IgnoreCase))
					{
						VortexCoreMIDs.Add(MID);
					}
				}
			}
			else if (MName.Contains(TEXT("Crystal"), ESearchCase::IgnoreCase))
			{
				if (UMaterialInstanceDynamic* MID = Comp->CreateAndSetMaterialInstanceDynamic(I))
				{
					CrystalGlowMIDs.Add(MID);
				}
			}
			else if (MName.Contains(TEXT("EtherealAura"), ESearchCase::IgnoreCase))
			{
				if (UMaterialInstanceDynamic* MID = Comp->CreateAndSetMaterialInstanceDynamic(I))
				{
					EtherealAuraMIDs.Add(MID);
				}
			}
		}
	};

	BindMeshMIDs(Phase1MoundMesh);
	BindMeshMIDs(Phase1AuraMesh);
	BindMeshMIDs(GetMesh());
	BindMeshMIDs(Phase2AuraMesh);
	BindMeshMIDs(CoreAbyssMesh);
	BindMeshMIDs(CoreSingularityMesh);
	BindMeshMIDs(CoreVortexSwirlMesh);
	BindMeshMIDs(CoreArcRingsMesh);
	BindMeshMIDs(CoreCoronaRaysMesh);

	if (AuraMotesISM && ShardMeshAsset && AuraMoteMatAsset)
	{
		AuraMotesISM->SetStaticMesh(ShardMeshAsset);
		AuraMotesISM->SetMaterial(0, AuraMoteMatAsset);
		AuraMotesISM->ClearInstances();
		constexpr int32 MoteCount = 44;
		for (int32 I = 0; I < MoteCount; ++I)
		{
			AuraMotesISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(0.01f)), false);
		}
	}

	if (CoreSparksISM && ShardMeshAsset && AuraMoteMatAsset)
	{
		CoreSparksISM->SetStaticMesh(ShardMeshAsset);
		CoreSparksISM->SetMaterial(0, AuraMoteMatAsset);
		CoreSparksISM->ClearInstances();
		constexpr int32 SparkCount = 24;
		for (int32 I = 0; I < SparkCount; ++I)
		{
			CoreSparksISM->AddInstance(FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(0.01f)), false);
		}
	}

	// GPU Niagara inward-suction cold sapphire mist continuously pulling arcane mist into the central core!
	if (!CoreInwardMistFX && CoreInwardMistAsset && GetWorld())
	{
		const FVector CoreCenter = GetCoreWorldCenter();
		CoreInwardMistFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			GetWorld(), CoreInwardMistAsset, CoreCenter, FRotator::ZeroRotator, FVector(ModelScale), false, false);
		if (CoreInwardMistFX)
		{
			CoreInwardMistFX->SetCastShadow(false);
			CoreInwardMistFX->SetVisibleInRayTracing(false);
			CoreInwardMistFX->bAffectDistanceFieldLighting = false;
			CoreInwardMistFX->SetCullDistance(5500.f);
			CoreInwardMistFX->SetVariablePosition(TEXT("User.Center"), CoreCenter);
			CoreInwardMistFX->SetVariableFloat(TEXT("User.Progress"), 0.f);
			CoreInwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.58f);
			CoreInwardMistFX->SetVariableFloat(TEXT("User.Radius"), 148.f * ModelScale);
			CoreInwardMistFX->SetVariableFloat(TEXT("User.Synergy"), 1.f);
			CoreInwardMistFX->Activate(true);
		}
	}
}

FVector AMagicCrystalConstructBoss::GetCoreWorldCenter() const
{
	if (CoreWeakpointSphere)
	{
		return CoreWeakpointSphere->GetComponentLocation();
	}
	const bool bShowPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened)
		|| (Phase == ECrystalConstructPhase::PhaseTransition && bTransitionExploded);
	if (bShowPhase2 && GetMesh() && GetMesh()->DoesSocketExist(TEXT("ChestVortex")))
	{
		return GetMesh()->GetSocketLocation(TEXT("ChestVortex"));
	}
	if (!bShowPhase2 && Phase1MoundMesh)
	{
		return Phase1MoundMesh->GetComponentTransform().TransformPosition(CrystalConstructAssets::Phase1CoreWeakspotLocal);
	}
	return GetActorLocation() + FVector(0.f, 0.f, 96.f * ModelScale);
}

FVector AMagicCrystalConstructBoss::GetCoreWorldForward() const
{
	if (CoreVisualRoot)
	{
		const FVector Fwd = CoreVisualRoot->GetComponentTransform().TransformVectorNoScale(FVector(0.f, 1.f, 0.f));
		if (!Fwd.IsNearlyZero())
		{
			return Fwd.GetSafeNormal();
		}
	}
	return GetActorForwardVector().GetSafeNormal();
}

bool AMagicCrystalConstructBoss::IsWeakpointHit(const FHitResult& Hit) const
{
	// Keep classification available after a lethal hit for headshot crit audio & HUD hitmarkers.
	if (Hit.GetActor() != this) return false;
	if (Phase == ECrystalConstructPhase::PhaseTransition && !bTransitionExploded) return false;

	const bool bShowPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened)
		|| (Phase == ECrystalConstructPhase::PhaseTransition && bTransitionExploded);

	// Direct hit on the central glowing core weakspot sphere (works in both Phase 1 & Phase 2!)
	if (CoreWeakpointSphere && Hit.GetComponent() == CoreWeakpointSphere)
	{
		return true;
	}

	const FVector CoreCenter = GetCoreWorldCenter();
	const FVector CoreFwd = GetCoreWorldForward();

	if (!bShowPhase2)
	{
		// Phase 1 Crystal Mountain: ONLY the recessed front glowing geode core is a weakspot.
		// Supports direct complex mesh hits inside the cavity AND component-less remote MP hit reports!
		const FVector Impact = Hit.ImpactPoint.IsNearlyZero() ? FVector(Hit.Location) : FVector(Hit.ImpactPoint);
		const FVector Delta = Impact - CoreCenter;
		if (Delta.SizeSquared() > FMath::Square(58.f * ModelScale)) return false;
		const FVector RayDir = (Hit.TraceEnd - Hit.TraceStart).GetSafeNormal();
		if (!RayDir.IsNearlyZero() && FVector::DotProduct(RayDir, CoreFwd) > 0.35f)
		{
			return false; // Shot travelling back -> front through solid mountain cannot hit front core
		}
		return FVector::DotProduct(Delta, CoreFwd) >= -36.f * ModelScale;
	}

	// Phase 2 Awakened Construct: ONLY the glowing ChestVortex core is a weakspot
	// (Head_Crown, 12 wings, limbs, and dorsal basalt spine are intentionally non-weakspot!).
	if (Hit.BoneName == TEXT("ChestVortex"))
	{
		return true;
	}
	if (!Hit.BoneName.IsNone() && Hit.BoneName != TEXT("Core_Chest"))
	{
		return false;
	}

	// Fallback for component-less remote hits or rays grazing the inner ribcage edge right next to ChestVortex
	const FVector Impact = Hit.ImpactPoint.IsNearlyZero() ? FVector(Hit.Location) : FVector(Hit.ImpactPoint);
	const FVector Delta = Impact - CoreCenter;
	if (Delta.SizeSquared() > FMath::Square(32.f * ModelScale)) return false;
	const FVector RayDir = (Hit.TraceEnd - Hit.TraceStart).GetSafeNormal();
	if (!RayDir.IsNearlyZero() && FVector::DotProduct(RayDir, CoreFwd) > 0.25f)
	{
		return false; // Rear basalt spine shot rejected
	}
	return FVector::DotProduct(Delta, CoreFwd) >= -14.f * ModelScale;
}

void AMagicCrystalConstructBoss::ApplyPhaseVisualsLocal()
{
	const bool bShowPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened)
		|| (Phase == ECrystalConstructPhase::PhaseTransition && bTransitionExploded);
	const bool bIsDead = (State == ECrystalConstructState::Dead);
	const bool bShowP1 = !bShowPhase2 && !bIsDead;
	const bool bShowP2 = bShowPhase2 && !(bIsDead && bDeathShatterPlayed);
	const bool bHasVisuals = (GetNetMode() != NM_DedicatedServer);

	if (Phase1MoundMesh)
	{
		Phase1MoundMesh->SetRelativeLocation(FVector(0.f, 0.f, -CapsuleHalfHeight));
		Phase1MoundMesh->SetVisibility(bShowP1 && bHasVisuals, false);
		Phase1MoundMesh->SetCollisionEnabled(bShowP1 ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	if (Phase1AuraMesh)
	{
		Phase1AuraMesh->SetVisibility(bShowP1 && bHasVisuals, false);
	}

	if (auto* M = GetMesh())
	{
		M->SetVisibility(bShowP2 && bHasVisuals, false);
		M->SetCollisionEnabled(bShowP2 ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
		// Keep authority skeleton ticking live on dedicated/listen servers so remote ranged hits track animated ChestVortex!
		M->VisibilityBasedAnimTickOption = (HasAuthority() && bShowP2)
			? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
			: EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		M->SetComponentTickEnabled(bShowP2 && (bHasVisuals || HasAuthority()));
	}
	if (Phase2AuraMesh)
	{
		Phase2AuraMesh->SetVisibility(bShowP2 && !bIsDead && bHasVisuals, false);
	}

	// Re-parent Central Core Weakspot Sphere (Server & Client) and Multi-Layer Core VFX Root (Client only)
	const bool bCoreActive = !bIsDead && !(Phase == ECrystalConstructPhase::PhaseTransition && !bTransitionExploded);
	if (bShowPhase2 && GetMesh() && GetMesh()->DoesSocketExist(TEXT("ChestVortex")))
	{
		const FTransform ChestRefCS = ComputeBoneRefCSTransform(GetMesh()->GetSkeletalMeshAsset(), TEXT("ChestVortex"));
		const FQuat InvRefRot = ChestRefCS.GetRotation().Inverse().GetNormalized();

		if (CoreWeakpointSphere)
		{
			if (CoreWeakpointSphere->GetAttachParent() != GetMesh() || CoreWeakpointSphere->GetAttachSocketName() != TEXT("ChestVortex"))
			{
				CoreWeakpointSphere->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("ChestVortex"));
			}
			CoreWeakpointSphere->SetRelativeLocation(InvRefRot.RotateVector(CrystalConstructAssets::Phase2CoreWeakspotCSOff));
			CoreWeakpointSphere->SetRelativeRotation(FQuat::Identity);
			CoreWeakpointSphere->SetSphereRadius(CrystalConstructAssets::Phase2WeakspotRadius, true);
			CoreWeakpointSphere->SetCollisionEnabled((bShowP2 && !bIsDead) ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
		}
		if (CoreVisualRoot)
		{
			if (CoreVisualRoot->GetAttachParent() != GetMesh() || CoreVisualRoot->GetAttachSocketName() != TEXT("ChestVortex"))
			{
				CoreVisualRoot->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("ChestVortex"));
			}
			CoreVisualRoot->SetRelativeLocation(InvRefRot.RotateVector(CrystalConstructAssets::Phase2CoreVisualCSOff));
			CoreVisualRoot->SetRelativeRotation(InvRefRot);
			CoreVisualRoot->SetRelativeScale3D(FVector(1.0f));
			CoreVisualRoot->SetVisibility(bShowP2 && !bIsDead && bHasVisuals, true);
		}
	}
	else if (Phase1MoundMesh)
	{
		if (CoreWeakpointSphere)
		{
			if (CoreWeakpointSphere->GetAttachParent() != Phase1MoundMesh || CoreWeakpointSphere->GetAttachSocketName() != NAME_None)
			{
				CoreWeakpointSphere->AttachToComponent(Phase1MoundMesh, FAttachmentTransformRules::KeepRelativeTransform);
			}
			CoreWeakpointSphere->SetRelativeLocation(CrystalConstructAssets::Phase1CoreWeakspotLocal);
			CoreWeakpointSphere->SetRelativeRotation(FQuat::Identity);
			CoreWeakpointSphere->SetSphereRadius(CrystalConstructAssets::Phase1WeakspotRadius, true);
			CoreWeakpointSphere->SetCollisionEnabled((bShowP1 && bCoreActive) ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
		}
		if (CoreVisualRoot)
		{
			if (CoreVisualRoot->GetAttachParent() != Phase1MoundMesh || CoreVisualRoot->GetAttachSocketName() != NAME_None)
			{
				CoreVisualRoot->AttachToComponent(Phase1MoundMesh, FAttachmentTransformRules::KeepRelativeTransform);
			}
			CoreVisualRoot->SetRelativeLocation(CrystalConstructAssets::Phase1CoreVisualLocal);
			CoreVisualRoot->SetRelativeRotation(FQuat::Identity);
			CoreVisualRoot->SetRelativeScale3D(FVector(CrystalConstructAssets::Phase1CoreScale));
			CoreVisualRoot->SetVisibility(bShowP1 && bHasVisuals, true);
		}
	}

	if (CoreAuraLight && bHasVisuals)
	{
		CoreAuraLight->SetAttenuationRadius((bShowPhase2 ? 500.f : 600.f) * ModelScale);
		if (bIsDead)
		{
			CoreAuraLight->SetIntensity(0.f);
			CoreAuraLight->SetVisibility(false, true);
		}
	}
	if (bHasVisuals && bIsDead)
	{
		if (AuraMotesISM) AuraMotesISM->SetVisibility(false, true);
		if (CoreSparksISM) CoreSparksISM->SetVisibility(false, true);
		if (CoreInwardMistFX)
		{
			CoreInwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.f);
			CoreInwardMistFX->Deactivate();
		}
	}
}

void AMagicCrystalConstructBoss::TickPhase2AnimationLocal(float DeltaSeconds)
{
	const bool bShowPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened)
		|| (Phase == ECrystalConstructPhase::PhaseTransition && bTransitionExploded);
	if (!bShowPhase2) return;

	auto* M = GetMesh();
	if (!M) return;
	auto* Anim = Cast<UMagicCrystalConstructAnimInstance>(M->GetAnimInstance());
	if (!Anim)
	{
		M->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		M->SetAnimInstanceClass(UMagicCrystalConstructAnimInstance::StaticClass());
		Anim = Cast<UMagicCrystalConstructAnimInstance>(M->GetAnimInstance());
	}
	if (!Anim) return;

	const float IdleLen    = IdleClip    ? FMath::Max(0.1f, IdleClip->GetPlayLength())    : 2.4f;
	const float MoveLen    = MoveClip    ? FMath::Max(0.1f, MoveClip->GetPlayLength())    : 1.6f;
	const float StaggerLen = StaggerClip ? FMath::Max(0.1f, StaggerClip->GetPlayLength()) : 1.4f;
	const float DeathLen   = DeathClip   ? FMath::Max(0.1f, DeathClip->GetPlayLength())   : 1.1f;
	const float EmergeLen  = EmergeClip  ? FMath::Max(0.1f, EmergeClip->GetPlayLength())  : 1.6f;

	AnimIdleTime = FMath::Fmod(AnimIdleTime + DeltaSeconds, IdleLen);
	AnimMoveTime = FMath::Fmod(AnimMoveTime + DeltaSeconds * 1.06f, MoveLen);

	const float Speed2D = GetVelocity().Size2D();
	const bool bLocoMoving = (State == ECrystalConstructState::Chase || State == ECrystalConstructState::Returning);
	const float TargetMoveAlpha = bLocoMoving
		? FMath::Clamp(FMath::Max(Speed2D / FMath::Max(80.f, MoveSpeed), 0.72f), 0.f, 1.f)
		: FMath::Clamp(Speed2D / FMath::Max(120.f, MoveSpeed), 0.f, 1.f);
	AnimMoveAlpha = FMath::FInterpTo(AnimMoveAlpha, TargetMoveAlpha, DeltaSeconds, 6.5f);

	ECrystalConstructAnimState OutState = ECrystalConstructAnimState::Idle;
	UAnimSequence* Primary = nullptr;
	float PrimaryTime = 0.f;
	float BlendSec = 0.18f;

	if (State == ECrystalConstructState::Dead)
	{
		AnimDeathTime = FMath::Min(AnimDeathTime + DeltaSeconds, DeathLen);
		OutState = ECrystalConstructAnimState::Death;
		Primary = DeathClip;
		PrimaryTime = AnimDeathTime;
		BlendSec = 0.10f;
	}
	else if (State == ECrystalConstructState::PhaseTransition || bPhase2EmergeSettling)
	{
		AnimEmergeTime = FMath::Min(AnimEmergeTime + DeltaSeconds, EmergeLen);
		OutState = ECrystalConstructAnimState::Phase2Emerge;
		Primary = EmergeClip;
		PrimaryTime = AnimEmergeTime;
		BlendSec = 0.14f;
	}
	else if (State == ECrystalConstructState::CrystalSlam || State == ECrystalConstructState::CrystalGreatsword)
	{
		OutState = ECrystalConstructAnimState::Slam;
		Primary = SlamClip;
		PrimaryTime = SlamClip ? FMath::Clamp(ActionElapsed, 0.f, SlamClip->GetPlayLength()) : ActionElapsed;
		BlendSec = 0.14f;
	}
	else if (State == ECrystalConstructState::CrystalVolley)
	{
		OutState = ECrystalConstructAnimState::Volley;
		Primary = VolleyClip;
		PrimaryTime = VolleyClip ? FMath::Clamp(ActionElapsed, 0.f, VolleyClip->GetPlayLength()) : ActionElapsed;
		BlendSec = 0.18f;
	}
	else if (State == ECrystalConstructState::ResonancePulse)
	{
		OutState = ECrystalConstructAnimState::Pulse;
		Primary = PulseClip;
		PrimaryTime = PulseClip ? FMath::Clamp(ActionElapsed, 0.f, PulseClip->GetPlayLength()) : ActionElapsed;
		BlendSec = 0.16f;
	}
	else if (State == ECrystalConstructState::GroundEruption
		|| State == ECrystalConstructState::SummonSpiders
		|| State == ECrystalConstructState::CrystalMeteor)
	{
		OutState = ECrystalConstructAnimState::Eruption;
		Primary = EruptionClip ? EruptionClip.Get() : PulseClip.Get();
		PrimaryTime = Primary ? FMath::Clamp(ActionElapsed, 0.f, Primary->GetPlayLength()) : ActionElapsed;
		BlendSec = 0.16f;
	}
	else if (State == ECrystalConstructState::HitReaction)
	{
		OutState = ECrystalConstructAnimState::Hit;
		Primary = HitClip;
		PrimaryTime = HitClip ? FMath::Clamp(ActionElapsed, 0.f, HitClip->GetPlayLength()) : ActionElapsed;
		BlendSec = 0.08f;
	}
	else if (State == ECrystalConstructState::Staggered)
	{
		AnimStaggerTime = FMath::Fmod(AnimStaggerTime + DeltaSeconds, StaggerLen);
		OutState = ECrystalConstructAnimState::Stagger;
		Primary = StaggerClip;
		PrimaryTime = AnimStaggerTime;
		BlendSec = 0.15f;
	}
	else
	{
		OutState = (AnimMoveAlpha > 0.08f) ? ECrystalConstructAnimState::Move : ECrystalConstructAnimState::Idle;
		BlendSec = 0.20f;
	}

	Anim->SetAnimInputs(
		OutState,
		Primary,
		PrimaryTime,
		IdleClip,
		AnimIdleTime,
		MoveClip,
		AnimMoveTime,
		AnimMoveAlpha,
		BlendSec,
		AnimActionSerial);
}

void AMagicCrystalConstructBoss::SyncAnimationForCurrentState(bool bForceRestart)
{
	if (bForceRestart)
	{
		++AnimActionSerial;
		if (State == ECrystalConstructState::Dead) AnimDeathTime = 0.f;
		if (State == ECrystalConstructState::Staggered) AnimStaggerTime = 0.f;
		if (State == ECrystalConstructState::PhaseTransition || bPhase2EmergeSettling) AnimEmergeTime = 0.f;
	}
	TickPhase2AnimationLocal(0.f);
}

void AMagicCrystalConstructBoss::BeginPlay()
{
	Super::BeginPlay();
	EnsureAssetsLoaded();

	if (HasAuthority())
	{
		if (USkeletalMeshComponent* M = GetMesh())
		{
			M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			M->bEnableUpdateRateOptimizations = false;
		}
		if (Phase == ECrystalConstructPhase::Phase1Mound)
		{
			SnapPhase1ToFloorAuthority();
		}
		HomeLocation = GetActorLocation();
		MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Health = MaxHealth;
	}
	else
	{
		HomeLocation = GetActorLocation();
	}

	if (Combat)
	{
		Combat->HitClip = HitClip;
		Combat->DizzyClip = StaggerClip;
		Combat->RegisterInterruptHandler([this](float Seconds) { HandleInterrupt(Seconds); });
		if (HasAuthority())
		{
			MonsterToughnessProfiles::Apply(this, Rank);
		}
	}

	// Reconcile Phase 1 immovable immunity vs Phase 2 mobility (also late-join safe!)
	ApplyPhase1ImmunityAndLock(Phase != ECrystalConstructPhase::Phase2Awakened);
	InitDynamicGlowMIDsAndMotesLocal();
	ApplyPhaseVisualsLocal();
	SyncAnimationForCurrentState(true);
}

void AMagicCrystalConstructBoss::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(DeathShatterTimer);
	}
	if (AConstructPurpleVolleyArray* Array = ActivePurpleVolleyArray.Get())
	{
		Array->CancelArray();
	}
	ActivePurpleVolleyArray.Reset();
	if (ASymbioticMeteorBarrage* Barrage = ActiveMeteorBarrage.Get())
	{
		Barrage->CancelBeforeLaunch();
	}
	ActiveMeteorBarrage.Reset();
	if (CoreInwardMistFX)
	{
		CoreInwardMistFX->Deactivate();
		CoreInwardMistFX->DestroyComponent();
		CoreInwardMistFX = nullptr;
	}
	Super::EndPlay(Reason);
}

void AMagicCrystalConstructBoss::LaunchCharacter(FVector LaunchVelocity, bool bXYOverride, bool bZOverride)
{
	if (Phase != ECrystalConstructPhase::Phase2Awakened)
	{
		return;
	}
	Super::LaunchCharacter(LaunchVelocity, bXYOverride, bZOverride);
}

void AMagicCrystalConstructBoss::RefreshVisualsForQA()
{
	EnsureAssetsLoaded();
	InitDynamicGlowMIDsAndMotesLocal();
	ApplyPhaseVisualsLocal();
	SyncAnimationForCurrentState(true);
	TickEtherealAuraVFXLocal(0.016f);
}

void AMagicCrystalConstructBoss::TriggerPhaseTransitionImmediate()
{
	if (!HasAuthority() || IsDead() || Phase != ECrystalConstructPhase::Phase1Mound) return;
	Health = FMath::Min(Health, MaxHealth * 0.50f);
	StartPhaseTransitionAuthority();
}

bool AMagicCrystalConstructBoss::IsBusy() const
{
	return State == ECrystalConstructState::PhaseTransition
		|| State == ECrystalConstructState::CrystalSlam
		|| State == ECrystalConstructState::CrystalVolley
		|| State == ECrystalConstructState::ResonancePulse
		|| State == ECrystalConstructState::GroundEruption
		|| State == ECrystalConstructState::SummonSpiders
		|| State == ECrystalConstructState::CrystalGreatsword
		|| State == ECrystalConstructState::CrystalMeteor
		|| State == ECrystalConstructState::HitReaction
		|| State == ECrystalConstructState::Staggered
		|| State == ECrystalConstructState::Dead;
}

bool AMagicCrystalConstructBoss::CanAttackTarget(APawn* Victim) const
{
	// Strict attack state-machine mutual exclusion + mandatory >=2.0s global internal cooldown between ALL attacks!
	if (IsDead() || IsBusy() || GlobalSkillCooldownRemaining > 0.f || !IsValid(Victim) || Victim->IsActorBeingDestroyed())
	{
		return false;
	}
	const float Dist = FVector::Dist2D(GetActorLocation(), Victim->GetActorLocation());

	if (Phase == ECrystalConstructPhase::Phase1Mound)
	{
		// Immovable Crystal Mountain engages across the entire arena with Pulse, 5-Wave CrystalMeteor, GroundEruption & Volley!
		if (Dist <= 660.f * ModelScale && PulseCooldownRemaining <= 0.f) return true;
		if (Dist <= 2600.f && MeteorCooldownRemaining <= 0.f && !ActiveMeteorBarrage.IsValid()) return true;
		if (Dist <= 2500.f && EruptionCooldownRemaining <= 0.f) return true;
		if (Dist <= 2800.f && VolleyCooldownRemaining <= 0.f) return true;
		return false;
	}

	// Phase 2 Floating Construct Kit (ranges scaled 1.25x to match ModelScale):
	//   1) Purple 10s Magic Circle Volley (250ms zero-lead Magic bolts)
	//   2) Glacial Domain Huge Circular Sigil (R = 700 cm Magic Crystal cones, Magic + 5s Slow + 3x Magic Vuln)
	//   3) Summon BlueCrystalOreSpiders (CAP = 2 living spiders: skip when >=2, summon 1 when 1, summon 2 when 0!)
	//   4) Colossal 3.75x Overhead Crystal Greatsword Cleave (lead-predicted from above Boss, Physical + 5s Slow + Blue Scorch)
	//   5) 5-Wave Crystal Meteor Barrage (reuses SymbioticHeart falling rock attack: R = 350 cm [+25%], 5 waves [3+2])
	//   + Close-range Slam & ResonancePulse
	int32 LivingSpiders = 0;
	for (const TWeakObjectPtr<AActor>& W : SummonedSpiders)
	{
		const AActor* A = W.Get();
		const auto* Sp = Cast<ABlueCrystalOreSpider>(A);
		if (IsValid(A) && (!Sp || Sp->State != ENurseState::Dead)) ++LivingSpiders;
	}
	if (Dist <= 2600.f && SummonCooldownRemaining <= 0.f && LivingSpiders < MaxLivingSummonedSpiders) return true;
	if (Dist <= 2400.f && EruptionCooldownRemaining <= 0.f) return true;
	if (Dist <= 2600.f && MeteorCooldownRemaining <= 0.f && !ActiveMeteorBarrage.IsValid()) return true;
	if (Dist <= 2600.f && VolleyCooldownRemaining <= 0.f && !ActivePurpleVolleyArray.IsValid()) return true;
	if (Dist <= 1180.f * ModelScale && GreatswordCooldownRemaining <= 0.f) return true;
	if (Dist <= 620.f * ModelScale && PulseCooldownRemaining <= 0.f) return true;
	if (Dist <= 460.f * ModelScale && SlamCooldownRemaining <= 0.f) return true;
	return false;
}

bool AMagicCrystalConstructBoss::TryStartAttack(APawn* Victim)
{
	if (!HasAuthority() || !CanAttackTarget(Victim)) return false;
	CombatTarget = Victim;
	const float Dist = FVector::Dist2D(GetActorLocation(), Victim->GetActorLocation());

	if (Phase == ECrystalConstructPhase::Phase1Mound)
	{
		if (Dist <= 660.f * ModelScale && PulseCooldownRemaining <= 0.f)
		{
			StartSkill(ECrystalConstructState::ResonancePulse);
			return true;
		}
		if (Dist <= 2600.f && MeteorCooldownRemaining <= 0.f && !ActiveMeteorBarrage.IsValid())
		{
			StartSkill(ECrystalConstructState::CrystalMeteor);
			return true;
		}
		if (Dist <= 2500.f && EruptionCooldownRemaining <= 0.f)
		{
			StartSkill(ECrystalConstructState::GroundEruption);
			return true;
		}
		if (Dist <= 2800.f && VolleyCooldownRemaining <= 0.f)
		{
			StartSkill(ECrystalConstructState::CrystalVolley);
			return true;
		}
		return false;
	}

	// Phase 2 Priority: Summon OreSpiders (strictly skipped when >=2 alive!) -> Huge Magic Crystal Domain
	// -> 5-Wave Crystal Meteor Barrage (R=350 cm) -> 10s Purple Volley Array -> 3.75x Overhead Crystal Greatsword (Dist <= 1475) -> Close Pulse/Slam
	if (Dist <= 2600.f && SummonCooldownRemaining <= 0.f && CountLivingSummonedSpiders() < MaxLivingSummonedSpiders)
	{
		StartSkill(ECrystalConstructState::SummonSpiders);
		return true;
	}
	if (Dist <= 2400.f && EruptionCooldownRemaining <= 0.f)
	{
		StartSkill(ECrystalConstructState::GroundEruption);
		return true;
	}
	if (Dist <= 2600.f && MeteorCooldownRemaining <= 0.f && !ActiveMeteorBarrage.IsValid())
	{
		StartSkill(ECrystalConstructState::CrystalMeteor);
		return true;
	}
	if (Dist <= 2600.f && VolleyCooldownRemaining <= 0.f && !ActivePurpleVolleyArray.IsValid())
	{
		StartSkill(ECrystalConstructState::CrystalVolley);
		return true;
	}
	if (Dist <= 1180.f * ModelScale && GreatswordCooldownRemaining <= 0.f)
	{
		StartSkill(ECrystalConstructState::CrystalGreatsword);
		return true;
	}
	if (Dist <= 620.f * ModelScale && PulseCooldownRemaining <= 0.f)
	{
		StartSkill(ECrystalConstructState::ResonancePulse);
		return true;
	}
	if (Dist <= 460.f * ModelScale && SlamCooldownRemaining <= 0.f)
	{
		StartSkill(ECrystalConstructState::CrystalSlam);
		return true;
	}
	return false;
}

void AMagicCrystalConstructBoss::SetLocomotion(bool bMoving, bool bReturning)
{
	if (IsDead() || IsBusy()) return;
	if (Phase != ECrystalConstructPhase::Phase2Awakened)
	{
		State = ECrystalConstructState::Idle;
		return;
	}
	const ECrystalConstructState NextState = bReturning
		? ECrystalConstructState::Returning
		: (bMoving ? ECrystalConstructState::Chase : ECrystalConstructState::Idle);
	if (State != NextState)
	{
		State = NextState;
		SyncAnimationForCurrentState(false);
	}
}

void AMagicCrystalConstructBoss::FaceCombatTarget(APawn* Target, float DeltaSeconds, float MaxYawDegPerSec)
{
	if (Phase != ECrystalConstructPhase::Phase2Awakened || !IsValid(Target)) return;
	const FVector ToTarget = (Target->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
	if (ToTarget.IsNearlyZero()) return;
	const float CurYaw = GetActorRotation().Yaw;
	const float DeltaYaw = FMath::FindDeltaAngleDegrees(CurYaw, ToTarget.Rotation().Yaw);
	SetActorRotation(FRotator(0.f, CurYaw + FMath::Clamp(DeltaYaw, -MaxYawDegPerSec * DeltaSeconds, MaxYawDegPerSec * DeltaSeconds), 0.f));
}

void AMagicCrystalConstructBoss::ReachedHome()
{
	if (HasAuthority())
	{
		if (AConstructPurpleVolleyArray* Array = ActivePurpleVolleyArray.Get())
		{
			Array->CancelArray();
		}
		ActivePurpleVolleyArray.Reset();
		if (ASymbioticMeteorBarrage* Barrage = ActiveMeteorBarrage.Get())
		{
			Barrage->CancelBeforeLaunch();
		}
		ActiveMeteorBarrage.Reset();
	}
	if (!IsDead() && !IsBusy())
	{
		State = ECrystalConstructState::Idle;
		SyncAnimationForCurrentState(false);
	}
}

void AMagicCrystalConstructBoss::StartPhaseTransitionAuthority()
{
	if (!HasAuthority() || Phase != ECrystalConstructPhase::Phase1Mound || IsDead()) return;

	Phase = ECrystalConstructPhase::PhaseTransition;
	State = ECrystalConstructState::PhaseTransition;
	bTransitionExploded = false;
	bTransitionVfxExplodedLocal = false;
	bSkillImpactFired = false;
	ActionElapsed = 0.f;
	if (ASymbioticMeteorBarrage* Barrage = ActiveMeteorBarrage.Get())
	{
		Barrage->CancelBeforeLaunch();
	}
	ActiveMeteorBarrage.Reset();
	++SkillCueSerial;
	LastSeenSkillCue = SkillCueSerial;

	ApplyPhase1ImmunityAndLock(true);
	MulticastPhaseExplosion(false);
	ForceNetUpdate();
}

void AMagicCrystalConstructBoss::ExecuteTransitionExplosionAuthority()
{
	if (!HasAuthority() || bTransitionExploded) return;
	bTransitionExploded = true;

	// Dramatic 360° detonation shockwave pushing nearby combatants away from the exploding mountain!
	if (UWorld* World = GetWorld())
	{
		const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight;
		const FVector GroundOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
		constexpr float BlastR = 760.f * ModelScale; // 950 cm

		TArray<APawn*> Opponents;
		MonsterTargeting::GatherAreaOpponents(World, GroundOrigin, BlastR + 125.f, Opponents);
		for (APawn* Candidate : Opponents)
		{
			if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
			if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

			const APawn* Body = MonsterTargeting::ContactBody(Candidate);
			float BodyR = 0.f, BodyHalfH = 0.f;
			if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
			const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
			const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
			if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 260.f * ModelScale) continue;
			if (FMath::Max(0.f, FVector::Dist2D(BodyLoc, GroundOrigin) - BodyR) > BlastR) continue;

			const FVector Away = (BodyLoc - GroundOrigin).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
			const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 55.f);
			const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
			const float HPBefore = Vitals ? Vitals->Health : 0.f;
			FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -Away);
			Hit.TraceStart = GroundOrigin + FVector(0.f, 0.f, 90.f * ModelScale);
			Hit.TraceEnd = ContactPt;

			const float Applied = UGameplayStatics::ApplyPointDamage(
				Candidate, 48.f, Away, Hit, GetController(), this, UStatusMagicDamage::StaticClass());
			const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HPBefore) : (Applied > 0.f);
			if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
			{
				if (ACharacter* VC = Cast<ACharacter>(Candidate))
				{
					VC->LaunchCharacter(Away * 460.f + FVector(0.f, 0.f, 160.f), true, false);
				}
			}
		}
	}

	bPhase2EmergeSettling = true;
	Phase2EmergeHoldRemaining = 1.00f;
	ApplyPhaseVisualsLocal();
	SyncAnimationForCurrentState(true);
	MulticastPhaseExplosion(true);
	ForceNetUpdate();
}

void AMagicCrystalConstructBoss::CompletePhaseTransitionAuthority()
{
	if (!HasAuthority() || IsDead()) return;

	Phase = ECrystalConstructPhase::Phase2Awakened;
	if (!bPhase2HealthScaled && Phase2HealthMultiplier > 1.f)
	{
		bPhase2HealthScaled = true;
		MaxHealth = FMath::RoundToFloat(MaxHealth * Phase2HealthMultiplier);
		Health = FMath::RoundToFloat(Health * Phase2HealthMultiplier);
	}
	State = ECrystalConstructState::Idle;
	ActionElapsed = 0.f;
	GlobalSkillCooldownRemaining = FMath::Max(MinGlobalAttackCooldown, SharedAttackCooldownSeconds);
	SlamCooldownRemaining        = 2.6f;
	VolleyCooldownRemaining      = 2.2f;
	EruptionCooldownRemaining    = 3.4f;
	MeteorCooldownRemaining      = 4.2f;
	GreatswordCooldownRemaining  = 5.2f;
	SummonCooldownRemaining      = 7.5f;
	PulseCooldownRemaining       = 6.4f;

	// Unlock floating locomotion & remove Phase 1 debuff/CC immunity!
	ApplyPhase1ImmunityAndLock(false);
	ApplyPhaseVisualsLocal();
	ForceNetUpdate();
}

void AMagicCrystalConstructBoss::StartSkill(ECrystalConstructState NewSkill)
{
	// Hard state-machine mutual-exclusion + >=2.0s global internal CD guard!
	if (!HasAuthority() || IsDead() || IsBusy() || GlobalSkillCooldownRemaining > 0.f)
	{
		return;
	}
	State = NewSkill;
	ActionElapsed = 0.f;
	bSkillImpactFired = false;
	bPhase2EmergeSettling = false;
	++SkillCueSerial;
	LastSeenSkillCue = SkillCueSerial;

	const bool bIsPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened);
	if (NewSkill == ECrystalConstructState::CrystalSlam)
	{
		SlamCooldownRemaining = 2.8f;
	}
	else if (NewSkill == ECrystalConstructState::ResonancePulse)
	{
		PulseCooldownRemaining = bIsPhase2 ? 7.2f : 6.4f;
	}
	else if (NewSkill == ECrystalConstructState::GroundEruption)
	{
		EruptionCooldownRemaining = bIsPhase2 ? 10.5f : 5.8f;
	}
	else if (NewSkill == ECrystalConstructState::SummonSpiders)
	{
		SummonCooldownRemaining = 24.0f;
	}
	else if (NewSkill == ECrystalConstructState::CrystalGreatsword)
	{
		GreatswordCooldownRemaining = 9.5f;
	}
	else if (NewSkill == ECrystalConstructState::CrystalMeteor)
	{
		MeteorCooldownRemaining = bIsPhase2 ? 14.5f : 11.5f;
		if (HasAuthority() && GetWorld())
		{
			// Reuse SymbioticHeart's tracking crystal meteor barrage with +25% radius (280 -> 350 cm),
			// Phase 1 = 3 waves / Phase 2 = 5 waves (3+2), and MonsterSpellAim wall-clamped lead prediction!
			APawn* Victim = CombatTarget.Get();
			const FVector InitLoc = IsValid(Victim) ? Victim->GetActorLocation() : GetActorLocation();
			const int32 MeteorWaves = bIsPhase2 ? 5 : 3;
			FActorSpawnParameters SP;
			SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			if (ASymbioticMeteorBarrage* Barrage = GetWorld()->SpawnActor<ASymbioticMeteorBarrage>(InitLoc, FRotator::ZeroRotator, SP))
			{
				Barrage->ConfigureAndStart(
					this,
					Victim,
					/*InCastDurationSeconds=*/1.25f,
					/*InLockBeforeSpawnSeconds=*/0.25f,
					/*InWaveIntervalSeconds=*/0.50f,
					/*InFallSeconds=*/0.62f,
					/*InImpactRadiusCm=*/280.f * ModelScale, // 350.0 cm (+25%)
					/*InBaseMagicDamage=*/44.f,
					/*InStunSeconds=*/1.5f,
					/*InMagicVulnStacks=*/2,
					/*InMagicVulnDuration=*/15.0f,
					/*InWaveCount=*/MeteorWaves, // Phase 1 = 3 waves, Phase 2 = 5 waves
					/*InLeadMaxDistanceCm=*/340.f * ModelScale,
					/*InLeadStrength=*/0.80f);
				ActiveMeteorBarrage = Barrage;
			}
			MulticastImpactBurst(GetActorLocation(), false);
		}
	}
	else if (NewSkill == ECrystalConstructState::CrystalVolley)
	{
		VolleyCooldownRemaining = bIsPhase2 ? 15.5f : 5.6f;
		if (HasAuthority() && GetWorld())
		{
			if (bIsPhase2)
			{
				// V3 Phase 2 Skill 1: Behind-back Purple Arcane Sigil lasting 10.0s firing crystal lances every 250ms
				// with ZERO lead prediction & Magic Damage (`UStatusMagicDamage`)!
				FActorSpawnParameters SP;
				SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				const FVector ArrayOrigin = GetActorLocation() - GetActorForwardVector().GetSafeNormal2D() * (88.f * ModelScale) + FVector(0.f, 0.f, 162.f * ModelScale);
				if (auto* Array = GetWorld()->SpawnActor<AConstructPurpleVolleyArray>(ArrayOrigin, GetActorRotation(), SP))
				{
					ActivePurpleVolleyArray = Array;
					Array->ConfigureAndStart(this, CombatTarget.Get(), 10.0f, 0.25f, 20.f, 2450.f);
				}
			}
			else
			{
				const FVector SpawnOrigin = GetActorLocation() + FVector(0.f, 0.f, 190.f * ModelScale);
				if (auto* Volley = GetWorld()->SpawnActor<ABlueCrystalVolleyAttack>(SpawnOrigin, GetActorRotation()))
				{
					Volley->ConfigureAndStart(this, CombatTarget.Get(), 8, 26.f, 0.86f, 2100.f);
				}
			}
		}
	}

	SyncAnimationForCurrentState(true);
	if (HasAuthority()) ForceNetUpdate();
}

void AMagicCrystalConstructBoss::FaceTargetSmooth(float DeltaSeconds, float MaxYawDegPerSec, float LeadSeconds, float MaxLeadCm)
{
	if (Phase != ECrystalConstructPhase::Phase2Awakened) return;
	const APawn* Target = CombatTarget.Get();
	if (!IsValid(Target)) return;
	const FVector AimPos = (LeadSeconds > 0.01f && MaxLeadCm > 1.f)
		? MonsterSpellAim::PredictTargetPosition(this, Target, LeadSeconds, MaxLeadCm, 0.78f)
		: Target->GetActorLocation();
	const FVector ToTarget = (AimPos - GetActorLocation()).GetSafeNormal2D();
	if (ToTarget.IsNearlyZero()) return;
	const float CurYaw = GetActorRotation().Yaw;
	const float DeltaYaw = FMath::FindDeltaAngleDegrees(CurYaw, ToTarget.Rotation().Yaw);
	SetActorRotation(FRotator(0.f, CurYaw + FMath::Clamp(DeltaYaw, -MaxYawDegPerSec * DeltaSeconds, MaxYawDegPerSec * DeltaSeconds), 0.f));
}

void AMagicCrystalConstructBoss::FinishSkillToIdleAuthority()
{
	if (!HasAuthority() || IsDead()) return;
	State = ECrystalConstructState::Idle;
	ActionElapsed = 0.f;
	bSkillImpactFired = false;
	// Enforce mandatory >=2.0s shared internal cooldown after every completed attack/spell (ScorchedFireMage parity)!
	GlobalSkillCooldownRemaining = FMath::Max(GlobalSkillCooldownRemaining, FMath::Max(MinGlobalAttackCooldown, SharedAttackCooldownSeconds));
	SyncAnimationForCurrentState(false);
	ForceNetUpdate();
}

void AMagicCrystalConstructBoss::ExecuteCrystalSlamImpact()
{
	if (!HasAuthority() || !GetWorld()) return;
	// Short-horizon predictive snap on melee slam release (mirrors AScorchedFireMage::ExecuteLeftPunchImpact)
	if (const APawn* Target = CombatTarget.Get(); IsValid(Target) && Phase == ECrystalConstructPhase::Phase2Awakened)
	{
		const FVector LeadDir = (MonsterSpellAim::PredictTargetPosition(this, Target, 0.12f, 110.f * ModelScale, 0.70f) - GetActorLocation()).GetSafeNormal2D();
		if (!LeadDir.IsNearlyZero())
		{
			SetActorRotation(FRotator(0.f, LeadDir.Rotation().Yaw, 0.f));
		}
	}
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight;
	const FVector GroundOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH) + GetActorForwardVector().GetSafeNormal2D() * (90.f * ModelScale);
	constexpr float SlamRadius = 480.f * ModelScale; // 600 cm

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), GroundOrigin, SlamRadius + 110.f, Opponents);

	for (APawn* Candidate : Opponents)
	{
		if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
		if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Candidate);
		float BodyR = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
		const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
		if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 220.f * ModelScale) continue;
		if (FMath::Max(0.f, FVector::Dist2D(BodyLoc, GroundOrigin) - BodyR) > SlamRadius) continue;

		const FVector Away = (BodyLoc - GetActorLocation()).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector().GetSafeNormal2D());
		const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 55.f);
		const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HPBefore = Vitals ? Vitals->Health : 0.f;
		FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -Away);
		Hit.TraceStart = GroundOrigin + FVector(0.f, 0.f, 80.f * ModelScale);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Candidate, 76.f, Away, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
		const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HPBefore) : (Applied > 0.f);
		if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
		{
			if (ACharacter* VC = Cast<ACharacter>(Candidate))
			{
				VC->LaunchCharacter(Away * 390.f + FVector(0.f, 0.f, 125.f), false, false);
			}
		}
	}
	MulticastImpactBurst(GroundOrigin + FVector(0.f, 0.f, 40.f * ModelScale), false);
}

void AMagicCrystalConstructBoss::ExecuteResonancePulseImpact()
{
	if (!HasAuthority() || !GetWorld()) return;
	const bool bIsPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened);
	// Match visual shockwave blast radius cleanly (1.25x: P2 = 850 cm, P1 Mound = 900 cm)
	const float Radius = (bIsPhase2 ? 680.f : 720.f) * ModelScale;
	const float Damage = bIsPhase2 ? 96.f : 86.f;

	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight;
	FVector GroundOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
	FVector GroundNormal = FVector::UpVector;
	{
		FHitResult FloorHit;
		FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(ConstructPulseFloor), false, this);
		if (GetWorld()->LineTraceSingleByChannel(FloorHit, GroundOrigin + FVector(0.f, 0.f, 140.f), GroundOrigin - FVector(0.f, 0.f, 240.f), ECC_WorldStatic, FloorQ)
			&& FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.50f)
		{
			GroundOrigin = FloorHit.ImpactPoint;
			GroundNormal = FloorHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		}
	}

	// 1) Shatter overlapping player IceWalls inside the resonance blast
	{
		TArray<FOverlapResult> WallOvs;
		FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(ConstructPulseWalls), false, this);
		FCollisionObjectQueryParams WallObj;
		WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
		TSet<AActor*> HitWalls;
		if (GetWorld()->OverlapMultiByObjectType(WallOvs, GroundOrigin + FVector(0.f, 0.f, 65.f), FQuat::Identity, WallObj, FCollisionShape::MakeSphere(Radius), WallQuery))
		{
			for (const FOverlapResult& Ov : WallOvs)
			{
				if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
				{
					HitWalls.Add(Wall);
					const FVector Push = (Wall->GetActorLocation() - GroundOrigin).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector());
					FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Push);
					UGameplayStatics::ApplyPointDamage(Wall, Damage * 1.4f, Push, Hit, GetController(), this, UStatusMagicDamage::StaticClass());
				}
			}
		}
	}

	// 2) Battle-tested hostile-only opponent gather (ALWAYS finds live players via PlayerControllerIterator!)
	//    + floor-snapped 2D radius minus BodyRadius + ApplyPointDamage(UStatusMagicDamage) + bLanded-gated CC!
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), GroundOrigin, Radius + 110.f, Opponents);

	FCollisionQueryParams OcclQuery(SCENE_QUERY_STAT(ConstructPulseOccl), false, this);
	for (APawn* Opp : Opponents)
	{
		if (IsValid(Opp)) OcclQuery.AddIgnoredActor(Opp);
	}

	for (APawn* Candidate : Opponents)
	{
		if (!IsValid(Candidate) || Candidate == this || !Candidate->CanBeDamaged()) continue;
		if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Candidate);
		float BodyR = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
		const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
		if (FMath::Abs(FeetLoc.Z - GroundOrigin.Z) > 250.f * ModelScale) continue;

		const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, GroundOrigin) - BodyR);
		if (Dist2D > Radius) continue;

		const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 55.f);
		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(GetWorld(), GroundOrigin + GroundNormal * 65.f, ContactPt, OcclQuery, BlockHit, this))
		{
			continue;
		}

		const FVector PushDir = (BodyLoc - GroundOrigin).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector().GetSafeNormal2D());
		const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HPBefore = Vitals ? Vitals->Health : 0.f;
		FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -PushDir);
		Hit.TraceStart = GroundOrigin + FVector(0.f, 0.f, 75.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Candidate, Damage, PushDir, Hit, GetController(), this, UStatusMagicDamage::StaticClass());
		const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HPBefore) : (Applied > 0.f);
		if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
		{
			if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
			{
				Status->AddSlow(4.0f, 0.35f);
			}
			if (ACharacter* VC = Cast<ACharacter>(Candidate))
			{
				VC->LaunchCharacter(PushDir * 440.f + FVector(0.f, 0.f, 135.f), false, false);
			}
		}
	}
	MulticastImpactBurst(GroundOrigin + FVector(0.f, 0.f, 45.f), true);
}

void AMagicCrystalConstructBoss::ExecuteGroundEruptionSpawn()
{
	if (!HasAuthority() || !GetWorld()) return;
	APawn* Target = CombatTarget.Get();
	if (!IsValid(Target)) return;

	const bool bIsPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened);
	const FVector TargetLoc = Target->GetActorLocation();

	FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(CrystalConstructVeinGround), false, this);
	TraceParams.AddIgnoredActor(Target);
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (bIsPhase2)
	{
		// V3 Phase 2 Skill 2: Single huge circular Magic Circle (reusing M_AbsoluteZeroSigil) + Absolute-Zero
		// style expanding crystal cone forest AOE with 1.15s wall-clamped lead prediction (mirrors ScorchedFireMage)!
		constexpr float DomainWindup = 1.15f;
		constexpr float DomainMaxCastRange = 2400.f;
		FVector PredictedPos = MonsterSpellAim::PredictTargetPosition(this, Target, DomainWindup, 440.f * ModelScale, 0.85f);
		const FVector ToPred = PredictedPos - GetActorLocation();
		if (ToPred.Size2D() > DomainMaxCastRange)
		{
			const FVector ClampDir = ToPred.GetSafeNormal2D();
			PredictedPos.X = GetActorLocation().X + ClampDir.X * DomainMaxCastRange;
			PredictedPos.Y = GetActorLocation().Y + ClampDir.Y * DomainMaxCastRange;
		}

		FHitResult Ground;
		FVector SpawnPos = PredictedPos;
		FVector GroundNrm = FVector::UpVector;
		if (GetWorld()->LineTraceSingleByChannel(
				Ground,
				PredictedPos + FVector(0.f, 0.f, 260.f),
				PredictedPos - FVector(0.f, 0.f, 440.f),
				ECC_WorldStatic,
				TraceParams))
		{
			SpawnPos = Ground.ImpactPoint;
			GroundNrm = Ground.ImpactNormal;
		}
		else
		{
			SpawnPos.Z = TargetLoc.Z - Target->GetSimpleCollisionHalfHeight();
		}

		if (auto* Domain = GetWorld()->SpawnActor<AConstructGlacialDomainAttack>(SpawnPos, FRotator::ZeroRotator, SP))
		{
			Domain->ConfigureAndStart(this, SpawnPos, GroundNrm, 560.f * ModelScale, DomainWindup, 78.f);
		}
		MulticastImpactBurst(GetActorLocation(), false);
		return;
	}

	// Phase 1 Mountain: 3-spike cascading vein eruption scaled 1.25x with per-spike lead prediction!
	const int32 SpikeCount = 3;
	const float WarnBase   = 0.78f;
	const float Dmg        = 58.f;
	const float RadiusCM   = 155.f * ModelScale; // 193.75 cm
	const FVector Dir2D    = (TargetLoc - GetActorLocation()).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector().GetSafeNormal2D());
	const FVector Right2D(-Dir2D.Y, Dir2D.X, 0.f);

	for (int32 I = 0; I < SpikeCount; ++I)
	{
		const float SpikeDelay = WarnBase + float(I) * 0.16f;
		const FVector PredictedSpike = MonsterSpellAim::PredictTargetPosition(
			this, Target, SpikeDelay, (320.f + float(I) * 50.f) * ModelScale, 0.84f);
		FVector SampleXY = PredictedSpike;
		if (I == 1) SampleXY = PredictedSpike + Dir2D * (115.f * ModelScale);
		else if (I == 2) SampleXY = PredictedSpike + Right2D * (145.f * ModelScale);

		FHitResult Ground;
		FVector SpawnPos = SampleXY;
		FVector GroundNrm = FVector::UpVector;
		if (GetWorld()->LineTraceSingleByChannel(
				Ground,
				SampleXY + FVector(0.f, 0.f, 260.f),
				SampleXY - FVector(0.f, 0.f, 420.f),
				ECC_WorldStatic,
				TraceParams))
		{
			SpawnPos = Ground.ImpactPoint;
			GroundNrm = Ground.ImpactNormal;
		}
		else
		{
			SpawnPos.Z = TargetLoc.Z - Target->GetSimpleCollisionHalfHeight();
		}

		if (auto* Spike = GetWorld()->SpawnActor<ABlueCrystalVeinSpike>(SpawnPos, FRotator::ZeroRotator, SP))
		{
			Spike->ArmVeinSpike(this, GroundNrm, WarnBase + float(I) * 0.16f, Dmg, RadiusCM, ModelScale);
		}
	}
	MulticastImpactBurst(GetActorLocation(), false);
}

int32 AMagicCrystalConstructBoss::CountLivingSummonedSpiders()
{
	int32 Alive = 0;
	for (int32 I = SummonedSpiders.Num() - 1; I >= 0; --I)
	{
		AActor* A = SummonedSpiders[I].Get();
		const auto* Spider = Cast<ABlueCrystalOreSpider>(A);
		if (!IsValid(A) || (Spider && Spider->State == ENurseState::Dead))
		{
			SummonedSpiders.RemoveAtSwap(I);
		}
		else
		{
			++Alive;
		}
	}
	return Alive;
}

bool AMagicCrystalConstructBoss::FindSpiderSummonSpot(
	const FVector& Origin,
	const FVector& Forward,
	float AngleDeg,
	float DistCM,
	const TArray<FVector>& UsedSpots,
	FVector& OutGround) const
{
	UWorld* World = GetWorld();
	if (!World) return false;
	UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);
	const float RefFloorZ = Origin.Z - (GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight);

	auto ValidateCandidate = [&](const FVector& RawXY) -> bool
	{
		FVector Candidate = RawXY;
		if (NavSys)
		{
			FNavLocation NavPt;
			if (!NavSys->ProjectPointToNavigation(RawXY, NavPt, FVector(120.f, 120.f, 180.f)))
				return false;
			Candidate = NavPt.Location;
		}
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(ConstructSpiderSummonFloor), false, this);
		if (!World->LineTraceSingleByChannel(Hit, Candidate + FVector(0.f, 0.f, 180.f), Candidate - FVector(0.f, 0.f, 340.f), ECC_WorldStatic, Params))
			return false;
		if (Hit.ImpactNormal.Z < 0.60f) return false;
		const FVector GroundPt = Hit.ImpactPoint;
		if (FMath::Abs(GroundPt.Z - RefFloorZ) > 155.f) return false;
		if (FVector::Dist2D(GroundPt, Origin) < 165.f * ModelScale) return false;
		for (const FVector& Other : UsedSpots)
		{
			if (FVector::Dist2D(GroundPt, Other) < 190.f) return false;
		}
		OutGround = GroundPt;
		return true;
	};

	static constexpr float Offsets[] = { 0.f, 24.f, -24.f, 52.f, -52.f, 95.f, -95.f, 140.f };
	const float Dists[] = { DistCM, 285.f * ModelScale, 365.f * ModelScale, 225.f * ModelScale };
	for (float D : Dists)
	{
		for (float Off : Offsets)
		{
			const FVector Dir = Forward.RotateAngleAxis(AngleDeg + Off, FVector::UpVector).GetSafeNormal2D();
			if (ValidateCandidate(FVector(Origin.X + Dir.X * D, Origin.Y + Dir.Y * D, RefFloorZ + 40.f)))
				return true;
		}
	}
	return false;
}

void AMagicCrystalConstructBoss::ExecuteSummonSpidersAuthority()
{
	if (!HasAuthority() || !GetWorld()) return;
	const int32 Living = CountLivingSummonedSpiders();
	// V4 User spec: Hard cap of 2 living spiders (0 alive -> summon 2; 1 alive -> summon 1; >=2 alive -> skip!)
	const int32 WantCount = FMath::Max(0, MaxLivingSummonedSpiders - Living);
	if (WantCount <= 0) return;

	const FVector Origin = GetActorLocation();
	APawn* Victim = CombatTarget.Get();
	const FVector PredictedVictim = IsValid(Victim)
		? MonsterSpellAim::PredictTargetPosition(this, Victim, 1.25f, 340.f * ModelScale, 0.72f)
		: (Origin + GetActorForwardVector().GetSafeNormal2D() * 400.f);
	FVector Fwd = (PredictedVictim - Origin).GetSafeNormal2D();
	if (Fwd.IsNearlyZero()) Fwd = FVector::ForwardVector;

	static constexpr float FlankAngles[2] = { -52.f, 52.f };
	TArray<FVector> UsedSpots;
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	bool bSpawnedAnySpider = false;
	for (int32 I = 0; I < WantCount; ++I)
	{
		FVector GroundSpot = FVector::ZeroVector;
		if (!FindSpiderSummonSpot(Origin, Fwd, FlankAngles[I], 320.f * ModelScale, UsedSpots, GroundSpot))
		{
			// Safe fallback beside Boss at boss floor height
			const FVector Dir = Fwd.RotateAngleAxis(FlankAngles[I], FVector::UpVector).GetSafeNormal2D();
			GroundSpot = Origin + Dir * (260.f * ModelScale) - FVector(0.f, 0.f, GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight);
		}
		UsedSpots.Add(GroundSpot);

		// BlueCrystalOreSpider capsule half-height = 80 cm -> SpawnLoc = Ground + 82 cm
		const FVector SpawnLoc = GroundSpot + FVector(0.f, 0.f, 82.f);
		const FVector FaceDir = IsValid(Victim) ? (Victim->GetActorLocation() - SpawnLoc).GetSafeNormal2D() : Fwd;
		const FRotator SpawnRot = FaceDir.IsNearlyZero() ? Fwd.Rotation() : FaceDir.Rotation();

		if (auto* Spider = GetWorld()->SpawnActor<ABlueCrystalOreSpider>(ABlueCrystalOreSpider::StaticClass(), SpawnLoc, SpawnRot, SP))
		{
			Spider->Tags.AddUnique(TEXT("DungeonSummonMinion"));
			Spider->ExperienceReward = 0;
			SummonedSpiders.Add(Spider);
			bSpawnedAnySpider = true;
			// Triggers A_OreSpider_Emerge (V12.2 IK crawl-out) + Foreman's exact AForemanSummonSmokeVFX black coal-smoke!
			Spider->BeginUndergroundEmerge(2.35f);
			if (IsValid(Victim))
			{
				if (auto* AI = Cast<AMonsterAIController>(Spider->GetController()))
				{
					AI->RememberDamage(Victim);
				}
			}
		}
	}
	MulticastImpactBurst(Origin, false);
}

void AMagicCrystalConstructBoss::ExecuteCrystalGreatswordSpawn()
{
	if (!HasAuthority() || !GetWorld()) return;
	APawn* Target = CombatTarget.Get();
	if (!IsValid(Target)) return;

	// 1) Resolve Boss true ground floor origin (3.75x colossal sword spawns directly OVERHEAD ABOVE THE BOSS!)
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight;
	FVector BossFloor = GetActorLocation() - FVector(0.f, 0.f, HalfH);
	FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(ConstructSwordGround), false, this);
	TraceParams.AddIgnoredActor(Target);
	{
		FHitResult BossGround;
		if (GetWorld()->LineTraceSingleByChannel(
				BossGround,
				BossFloor + FVector(0.f, 0.f, 160.f),
				BossFloor - FVector(0.f, 0.f, 280.f),
				ECC_WorldStatic,
				TraceParams)
			&& BossGround.ImpactNormal.Z >= 0.50f)
		{
			BossFloor = BossGround.ImpactPoint;
		}
	}

	// 2) Lead prediction (`计算提前量`) for the 1.44s overhead fade-in + slow raise + explosive cleave!
	const FVector PredictedTarget = MonsterSpellAim::PredictTargetPosition(this, Target, 1.44f, 440.f * ModelScale, 0.88f);
	FVector CleaveFwd = (PredictedTarget - BossFloor).GetSafeNormal2D();
	if (CleaveFwd.IsNearlyZero()) CleaveFwd = GetActorForwardVector().GetSafeNormal2D();

	// 3) Snap mid-trench ground height along predicted cleave direction
	const float StrikeDist = FMath::Clamp(float(FVector::Dist2D(BossFloor, PredictedTarget)), 360.f * ModelScale, 920.f * ModelScale);
	FVector ImpactPos = BossFloor + CleaveFwd * StrikeDist;
	FVector GroundNrm = FVector::UpVector;
	{
		FHitResult Ground;
		if (GetWorld()->LineTraceSingleByChannel(
				Ground,
				ImpactPos + FVector(0.f, 0.f, 280.f),
				ImpactPos - FVector(0.f, 0.f, 440.f),
				ECC_WorldStatic,
				TraceParams))
		{
			ImpactPos = Ground.ImpactPoint;
			GroundNrm = Ground.ImpactNormal;
		}
		else
		{
			ImpactPos.Z = Target->GetActorLocation().Z - Target->GetSimpleCollisionHalfHeight();
		}
	}

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (auto* Sword = GetWorld()->SpawnActor<AConstructCrystalGreatswordAttack>(BossFloor, CleaveFwd.Rotation(), SP))
	{
		// V4 Phase 2 Skill 4: 3x colossal overhead Crystal Greatsword -> lead-predicted non-linear cleave -> Physical + 5s Slow + Blue Scorch!
		Sword->ConfigureAndStart(this, BossFloor, ImpactPos, GroundNrm, CleaveFwd, 120.f);
	}
	MulticastImpactBurst(GetActorLocation(), false);
}

void AMagicCrystalConstructBoss::MulticastImpactBurst_Implementation(FVector_NetQuantize Origin, bool bLargePulse)
{
	if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
	const FVector Pos(Origin);
	if (bLargePulse)
	{
		if (auto* Burst = GetWorld()->SpawnActor<ABlueCrystalPulseBurstVFX>(Pos, FRotator::ZeroRotator))
		{
			const float PulseR = (Phase == ECrystalConstructPhase::Phase2Awakened ? 680.f : 720.f) * ModelScale;
			Burst->LaunchPulseBurst(Pos, PulseR, 1.42f);
		}
	}
	if (auto* Fluid = GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
	{
		Fluid->EmitColdImpact(Pos, FVector::UpVector);
	}
	if (PulseSoundAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, PulseSoundAsset, Pos, EColdSteelAudioTier::HeavyDefense, bLargePulse ? 1.08f : 0.86f, bLargePulse ? 0.80f : 1.04f);
	}
}

void AMagicCrystalConstructBoss::MulticastCoreWeakspotFlash_Implementation(FVector_NetQuantize HitLoc)
{
	if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
	CoreHitFlashRemaining = CrystalConstructAssets::WeakspotFlashDuration;
	const FVector Pos = FVector(HitLoc).IsNearlyZero() ? GetCoreWorldCenter() : FVector(HitLoc);
	if (auto* Fluid = GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
	{
		Fluid->EmitColdImpact(Pos, GetCoreWorldForward());
	}
	if (PulseSoundAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, PulseSoundAsset, Pos, EColdSteelAudioTier::HeavyDefense, 0.68f, 1.56f);
	}
}

void AMagicCrystalConstructBoss::MulticastPhaseExplosion_Implementation(bool bDetonation)
{
	if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
	EnsureAssetsLoaded();
	const FVector Pos = GetActorLocation();

	if (!bDetonation)
	{
		// Seismic destabilization buildup audio cue (0.00-0.60s)
		if (VolleyCastSoundAsset)
		{
			ColdSteelSpatialAudio::PlayAtLocation(this, VolleyCastSoundAsset, Pos, EColdSteelAudioTier::HeavyDefense, 1.15f, 0.72f);
		}
		if (PulseSoundAsset)
		{
			ColdSteelSpatialAudio::PlayAtLocation(this, PulseSoundAsset, Pos, EColdSteelAudioTier::HeavyDefense, 0.95f, 0.65f);
		}
		return;
	}

	if (bTransitionVfxExplodedLocal) return;
	bTransitionVfxExplodedLocal = true;
	ExplosionFlashRemaining = 0.45f;

	ApplyPhaseVisualsLocal();
	SyncAnimationForCurrentState(true);

	// 1) Massive 360° cryo/sapphire shockwave detonation (scaled 1.25x = 975 cm)
	if (auto* Burst = GetWorld()->SpawnActor<ABlueCrystalPulseBurstVFX>(Pos, FRotator::ZeroRotator))
	{
		Burst->LaunchPulseBurst(Pos, 780.f * ModelScale, 1.75f);
	}
	if (auto* Fluid = GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
	{
		Fluid->EmitColdImpact(Pos + FVector(0.f, 0.f, 60.f * ModelScale), FVector::UpVector);
	}

	// 2) 32 unconstrained Chaos physics basalt+crystal boulders blasting radially across the cavern!
	SpawnDebrisExplosionLocal(32, 480.f * 1.18f, 1180.f * 1.18f, 260.f * 1.18f, 680.f * 1.18f, 0.85f * ModelScale, 1.75f * ModelScale);

	// 3) Layered shattering mountain audio
	if (DeathSoundAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, DeathSoundAsset, Pos, EColdSteelAudioTier::HeavyDefense, 1.35f, 0.74f);
	}
	if (PulseSoundAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, PulseSoundAsset, Pos, EColdSteelAudioTier::HeavyDefense, 1.20f, 0.78f);
	}
}

void AMagicCrystalConstructBoss::SpawnDebrisExplosionLocal(
	int32 Count,
	float SpeedMin,
	float SpeedMax,
	float UpMin,
	float UpMax,
	float ScaleMin,
	float ScaleMax)
{
	if (GetNetMode() == NM_DedicatedServer || !GetWorld() || DebrisMeshAssets.IsEmpty()) return;

	const FVector BaseOrigin = GetActorLocation() + FVector(0.f, 0.f, -20.f * ModelScale);
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	for (int32 I = 0; I < Count; ++I)
	{
		const float Angle = (float(I) / float(FMath::Max(1, Count))) * TWO_PI + FMath::FRandRange(-0.18f, 0.18f);
		const float RingR = FMath::FRandRange(35.f, 165.f) * ModelScale;
		const float SpawnZ = FMath::FRandRange(18.f, 240.f) * ModelScale;
		const FVector Dir2D(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
		const FVector SpawnPos = BaseOrigin + Dir2D * RingR + FVector(0.f, 0.f, SpawnZ);
		const FRotator SpawnRot(FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f));

		const float Scale = FMath::FRandRange(ScaleMin, ScaleMax);
		const FVector Vel = Dir2D * FMath::FRandRange(SpeedMin, SpeedMax) + FVector(0.f, 0.f, FMath::FRandRange(UpMin, UpMax));
		const FVector AngVel(FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f));

		UStaticMesh* ChunkSM = DebrisMeshAssets[I % DebrisMeshAssets.Num()];
		if (auto* Shard = GetWorld()->SpawnActor<ABlueCrystalDeathShard>(SpawnPos, SpawnRot, SP))
		{
			// Pass nullptr for CrystalMat so SM_MagicCrystalConstruct_Debris_01..04 retains BOTH Mat_HostRock & Mat_BlueCrystal!
			Shard->LaunchRigidChunk(ChunkSM, nullptr, SpawnPos, SpawnRot, FVector(Scale), Vel, AngVel, FMath::FRandRange(9.5f, 14.0f));
		}
	}
}

void AMagicCrystalConstructBoss::TickActiveSkill(float DeltaSeconds)
{
	ActionElapsed += DeltaSeconds;

	if (State == ECrystalConstructState::PhaseTransition)
	{
		if (HasAuthority())
		{
			if (!bTransitionExploded && ActionElapsed >= TransitionExplodeTime)
			{
				ExecuteTransitionExplosionAuthority();
			}
			if (ActionElapsed >= TransitionTotalTime)
			{
				CompletePhaseTransitionAuthority();
			}
		}
		return;
	}

	if (State == ECrystalConstructState::Staggered || State == ECrystalConstructState::HitReaction)
	{
		if (HasAuthority())
		{
			ControlRemaining = FMath::Max(0.f, ControlRemaining - DeltaSeconds);
			if (ControlRemaining <= 0.f)
			{
				State = ECrystalConstructState::Idle;
				GlobalSkillCooldownRemaining = FMath::Max(GlobalSkillCooldownRemaining, FMath::Max(MinGlobalAttackCooldown, SharedAttackCooldownSeconds));
				SyncAnimationForCurrentState(false);
				ForceNetUpdate();
			}
		}
		return;
	}

	// Predictive torso alignment during every skill windup
	if (State == ECrystalConstructState::CrystalSlam && ActionElapsed < 0.58f)
	{
		FaceTargetSmooth(DeltaSeconds, 300.f, FMath::Max(0.08f, 0.58f - ActionElapsed), 220.f * ModelScale);
	}
	else if (State == ECrystalConstructState::CrystalGreatsword && ActionElapsed < 0.44f)
	{
		FaceTargetSmooth(DeltaSeconds, 300.f, FMath::Max(0.25f, 1.44f - ActionElapsed), 440.f * ModelScale);
	}
	else if (State == ECrystalConstructState::GroundEruption && ActionElapsed < 0.62f)
	{
		FaceTargetSmooth(DeltaSeconds, 280.f, 1.15f, 440.f * ModelScale);
	}
	else if (State == ECrystalConstructState::CrystalMeteor && ActionElapsed < 1.00f)
	{
		FaceTargetSmooth(DeltaSeconds, 280.f, 0.87f, 340.f * ModelScale);
	}
	else if (State == ECrystalConstructState::SummonSpiders && ActionElapsed < 0.62f)
	{
		FaceTargetSmooth(DeltaSeconds, 260.f, 1.25f, 340.f * ModelScale);
	}
	else
	{
		FaceTargetSmooth(DeltaSeconds, 260.f, 0.25f, 160.f * ModelScale);
	}

	if (State == ECrystalConstructState::CrystalSlam)
	{
		if (HasAuthority() && !bSkillImpactFired && ActionElapsed >= 0.58f)
		{
			bSkillImpactFired = true;
			ExecuteCrystalSlamImpact();
		}
		if (HasAuthority() && ActionElapsed >= 1.28f)
		{
			FinishSkillToIdleAuthority();
		}
	}
	else if (State == ECrystalConstructState::ResonancePulse)
	{
		if (HasAuthority() && !bSkillImpactFired && ActionElapsed >= 0.74f)
		{
			bSkillImpactFired = true;
			ExecuteResonancePulseImpact();
		}
		if (HasAuthority() && ActionElapsed >= 1.58f)
		{
			FinishSkillToIdleAuthority();
		}
	}
	else if (State == ECrystalConstructState::GroundEruption)
	{
		if (HasAuthority() && !bSkillImpactFired && ActionElapsed >= 0.62f)
		{
			bSkillImpactFired = true;
			ExecuteGroundEruptionSpawn();
		}
		if (HasAuthority() && ActionElapsed >= 1.58f)
		{
			FinishSkillToIdleAuthority();
		}
	}
	else if (State == ECrystalConstructState::CrystalVolley)
	{
		if (HasAuthority() && ActionElapsed >= 1.68f)
		{
			FinishSkillToIdleAuthority();
		}
	}
	else if (State == ECrystalConstructState::SummonSpiders)
	{
		if (HasAuthority() && !bSkillImpactFired && ActionElapsed >= 0.62f)
		{
			bSkillImpactFired = true;
			ExecuteSummonSpidersAuthority();
		}
		if (HasAuthority() && ActionElapsed >= 1.58f)
		{
			FinishSkillToIdleAuthority();
		}
	}
	else if (State == ECrystalConstructState::CrystalGreatsword)
	{
		if (HasAuthority() && !bSkillImpactFired && ActionElapsed >= 0.44f)
		{
			bSkillImpactFired = true;
			ExecuteCrystalGreatswordSpawn();
		}
		if (HasAuthority() && ActionElapsed >= 1.28f)
		{
			FinishSkillToIdleAuthority();
		}
	}
	else if (State == ECrystalConstructState::CrystalMeteor)
	{
		// Barrage spawns at t=0.00s (tracks 1.00s, locks 0.25s early, drops Wave 1..5 at 1.25..3.25s); release Boss into 2s global CD right after Wave 1 launches!
		if (HasAuthority() && ActionElapsed >= 1.45f)
		{
			FinishSkillToIdleAuthority();
		}
	}
}

void AMagicCrystalConstructBoss::HandleInterrupt(float DurationSeconds)
{
	if (!HasAuthority() || IsDead()) return;
	// Phase 1 Crystal Mountain & 50% Explosion Transition are 100% immune to stagger/stun/interrupt!
	if (Phase != ECrystalConstructPhase::Phase2Awakened) return;

	ActionElapsed = 0.f;
	bSkillImpactFired = false;
	bPhase2EmergeSettling = false;
	if (ASymbioticMeteorBarrage* Barrage = ActiveMeteorBarrage.Get())
	{
		// Only cancels if Wave 1 has not yet launched; already-falling locked waves finish cleanly.
		Barrage->CancelBeforeLaunch();
	}
	++SkillCueSerial;
	LastSeenSkillCue = SkillCueSerial;

	if (DurationSeconds >= 0.75f)
	{
		State = ECrystalConstructState::Staggered;
		ControlRemaining = FMath::Max(0.85f, DurationSeconds);
	}
	else
	{
		State = ECrystalConstructState::HitReaction;
		ControlRemaining = FMath::Clamp(DurationSeconds, 0.35f, 0.55f);
	}

	if (auto* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	SyncAnimationForCurrentState(true);
	ForceNetUpdate();
}

float AMagicCrystalConstructBoss::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer)
{
	if (!HasAuthority() || IsDead() || Damage <= 0.f) return 0.f;
	// 100% invulnerable during the 1.35s 50% mountain explosion transition
	if (Phase == ECrystalConstructPhase::PhaseTransition) return 0.f;

	// Accept damage from players & Friendly PlayerAllies (e.g. Allied Anna & Severed Hand), reject fellow hostile monsters
	if (Causer && Causer->FindComponentByClass<UMonsterCombatComponent>() != nullptr && !Causer->ActorHasTag(TEXT("Friendly")))
		return 0.f;

	const bool bOneHitKill = UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorCtrl, Causer);
	float EffectiveDamage = Damage;
	if (bOneHitKill)
	{
		EffectiveDamage = (Phase == ECrystalConstructPhase::Phase1Mound)
			? FMath::Max(1.f, Health - MaxHealth * 0.50f + 1.f)
			: (Health + 10.f);
	}
	else
	{
		EffectiveDamage = CombatFormulaRuntime::MitigateMonster(
			this,
			Damage,
			Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr,
			Causer);
	}
	if (EffectiveDamage <= 0.f) return 0.f;

	// If this precision hit struck the glowing central core weakspot, spike the sapphire core hit-flash!
	if (Event.IsOfType(FPointDamageEvent::ClassID))
	{
		const auto& PointEvent = static_cast<const FPointDamageEvent&>(Event);
		if (IsWeakpointHit(PointEvent.HitInfo))
		{
			const FVector FlashPos = PointEvent.HitInfo.ImpactPoint.IsNearlyZero()
				? GetCoreWorldCenter()
				: FVector(PointEvent.HitInfo.ImpactPoint);
			MulticastCoreWeakspotFlash(FlashPos);
		}
	}

	APawn* Attacker = InstigatorCtrl ? InstigatorCtrl->GetPawn().Get() : Cast<APawn>(Causer);
	const float ThresholdHP = MaxHealth * 0.50f;
	float Applied = FMath::Min(Health, EffectiveDamage);
	const auto ReportAllyHit = [&]()
	{
		if (Applied <= 0.f || !Causer || !Causer->ActorHasTag(TEXT("PlayerAlly"))) return;
		const uint8 Ally = Causer->IsA<AScorchedFireMage>() ? 1 : Causer->IsA<ABlueCrystalKnight>() ? 2 : 0;
		const bool bAwake = Phase == ECrystalConstructPhase::Phase2Awakened;
		const uint8 Mask = bAwake ? (Ally << 2) : Ally;
		if (!Mask || (ReportedAllyHits & Mask)) return;
		ReportedAllyHits |= Mask;
		UE_LOG(LogTemp, Display, TEXT("[MineCavern] R12 first ally damage: source=%s phase=%d applied=%.1f remaining=%.1f"),
			*Causer->GetName(), bAwake ? 2 : 1, Applied, Health);
	};

	// 50% HP Gate: Phase 1 Mountain NEVER dies directly — clamps at 50% HP and explodes into Phase 2!
	if (Phase == ECrystalConstructPhase::Phase1Mound && (Health - Applied) <= ThresholdHP)
	{
		Applied = FMath::Max(0.f, Health - ThresholdHP);
		Health = ThresholdHP;
		ReportAllyHit();
		if (Combat && Applied > 0.f)
		{
			Combat->ApplyHitWithReactionScale(0.f, [&]()
			{
				Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
				return Applied;
			});
		}
		StartPhaseTransitionAuthority();
		return Applied;
	}

	Health = FMath::Max(0.f, Health - Applied);
	ReportAllyHit();

	if (Combat)
	{
		if (Phase == ECrystalConstructPhase::Phase1Mound)
		{
			// Phase 1 keeps aggro notification (AI->RememberDamage) while blocking ALL toughness/stagger/interrupt!
			Combat->ApplyHitWithReactionScale(0.f, [&]()
			{
				Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
				return Applied;
			});
		}
		else
		{
			Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
		}
	}

	if (Health <= 0.f)
	{
		EnterDeath();
		ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorCtrl, this);
		ColdSteelSkills::AwardKillByOwner(GetGameInstance(), InstigatorCtrl, this, ExperienceReward);
	}
	ForceNetUpdate();
	return Applied;
}

void AMagicCrystalConstructBoss::EnterDeath()
{
	if (State == ECrystalConstructState::Dead) return;
	State = ECrystalConstructState::Dead;
	Health = 0.f;
	bPhase2EmergeSettling = false;
	if (AConstructPurpleVolleyArray* Array = ActivePurpleVolleyArray.Get())
	{
		Array->CancelArray();
	}
	ActivePurpleVolleyArray.Reset();
	if (ASymbioticMeteorBarrage* Barrage = ActiveMeteorBarrage.Get())
	{
		Barrage->CancelBeforeLaunch();
	}
	ActiveMeteorBarrage.Reset();

	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (Phase1MoundMesh) Phase1MoundMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (CoreWeakpointSphere) CoreWeakpointSphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (GetMesh()) GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (auto* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
	}

	if (GetNetMode() != NM_DedicatedServer)
	{
		ApplyPhaseVisualsLocal();
		SyncAnimationForCurrentState(true);
		if (UWorld* World = GetWorld())
		{
			World->GetTimerManager().SetTimer(
				DeathShatterTimer,
				this,
				&AMagicCrystalConstructBoss::PlayDeathShatterLocal,
				DeathShatterDelay,
				false);
		}
	}

	if (HasAuthority())
	{
		// Shatter any surviving summoned Ore Spiders so R12 victory & Ally Anna fade-out never leave hostile stragglers!
		for (const TWeakObjectPtr<AActor>& SpiderWeak : SummonedSpiders)
		{
			if (AActor* Spider = SpiderWeak.Get(); IsValid(Spider) && !Spider->IsActorBeingDestroyed())
			{
				const auto* MC = Spider->FindComponentByClass<UMonsterCombatComponent>();
				if (!MC || !MC->IsDead())
				{
					UGameplayStatics::ApplyDamage(Spider, 100000.f, nullptr, nullptr, UCombatDirectDamage::StaticClass());
				}
			}
		}
		SummonedSpiders.Reset();
		ForceNetUpdate();
		SetLifeSpan(4.2f);
	}
}

void AMagicCrystalConstructBoss::PlayDeathShatterLocal()
{
	if (bDeathShatterPlayed || GetNetMode() == NM_DedicatedServer) return;
	bDeathShatterPlayed = true;
	ApplyPhaseVisualsLocal();

	UWorld* World = GetWorld();
	if (!World) return;
	const FVector Pos = GetActorLocation();
	if (auto* Burst = World->SpawnActor<ABlueCrystalPulseBurstVFX>(Pos, FRotator::ZeroRotator))
	{
		Burst->LaunchPulseBurst(Pos, 680.f * ModelScale, 1.48f);
	}
	if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
	{
		Fluid->EmitColdImpact(Pos + FVector(0.f, 0.f, 55.f * ModelScale), FVector::UpVector);
	}
	SpawnDebrisExplosionLocal(28, 360.f * 1.18f, 920.f * 1.18f, 220.f * 1.18f, 540.f * 1.18f, 0.65f * ModelScale, 1.35f * ModelScale);
	if (DeathSoundAsset)
	{
		// V3: BlueCrystalResearcher's self-blast ResonancePulse attack SFX on death detonation!
		ColdSteelSpatialAudio::PlayAtLocation(this, DeathSoundAsset, Pos, EColdSteelAudioTier::HeavyDefense, 1.38f, 0.86f);
	}
}

void AMagicCrystalConstructBoss::OnRep_Phase()
{
	ApplyPhase1ImmunityAndLock(Phase != ECrystalConstructPhase::Phase2Awakened);
	if (Phase == ECrystalConstructPhase::Phase2Awakened && IsBusy())
	{
		bPhase2EmergeSettling = false;
	}
	ApplyPhaseVisualsLocal();
	SyncAnimationForCurrentState(false);
}

void AMagicCrystalConstructBoss::OnRep_TransitionExploded()
{
	if (bTransitionExploded)
	{
		// Only play the 1.00s emerge settle when witnessing the live PhaseTransition;
		// late-joining clients entering in Phase2Awakened must NOT override live combat/chase animations!
		const bool bWitnessingLiveTransition = (Phase == ECrystalConstructPhase::PhaseTransition);
		if (bWitnessingLiveTransition)
		{
			bPhase2EmergeSettling = true;
			Phase2EmergeHoldRemaining = 1.00f;
		}
		ApplyPhaseVisualsLocal();
		SyncAnimationForCurrentState(bWitnessingLiveTransition);
	}
}

void AMagicCrystalConstructBoss::OnRep_State()
{
	if (State == ECrystalConstructState::Dead)
	{
		GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (Phase1MoundMesh) Phase1MoundMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (CoreWeakpointSphere) CoreWeakpointSphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (GetMesh()) GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		ApplyPhaseVisualsLocal();
		SyncAnimationForCurrentState(true);
		if (GetNetMode() != NM_DedicatedServer && !bDeathShatterPlayed && GetWorld())
		{
			GetWorld()->GetTimerManager().SetTimer(
				DeathShatterTimer,
				this,
				&AMagicCrystalConstructBoss::PlayDeathShatterLocal,
				DeathShatterDelay,
				false);
		}
	}
	else
	{
		ActionElapsed = 0.f;
		SyncAnimationForCurrentState(false);
	}
}

void AMagicCrystalConstructBoss::OnRep_SkillCue()
{
	if (SkillCueSerial == LastSeenSkillCue || State == ECrystalConstructState::Dead) return;
	LastSeenSkillCue = SkillCueSerial;
	ActionElapsed = 0.f;
	SyncAnimationForCurrentState(true);
}

void AMagicCrystalConstructBoss::TickEtherealAuraVFXLocal(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	AuraClock += DeltaSeconds;
	ExplosionFlashRemaining = FMath::Max(0.f, ExplosionFlashRemaining - DeltaSeconds);

	const bool bEnable = (CVarConstructAuraVFX.GetValueOnGameThread() != 0) && (State != ECrystalConstructState::Dead);
	const bool bShowPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened)
		|| (Phase == ECrystalConstructPhase::PhaseTransition && bTransitionExploded);

	if (!bEnable)
	{
		if (CoreAuraLight && CoreAuraLight->IsVisible()) CoreAuraLight->SetVisibility(false, true);
		if (AuraMotesISM && AuraMotesISM->IsVisible()) AuraMotesISM->SetVisibility(false, true);
		if (CoreSparksISM && CoreSparksISM->IsVisible()) CoreSparksISM->SetVisibility(false, true);
		if (Phase1AuraMesh && Phase1AuraMesh->IsVisible()) Phase1AuraMesh->SetVisibility(false, true);
		if (Phase2AuraMesh && Phase2AuraMesh->IsVisible()) Phase2AuraMesh->SetVisibility(false, true);
		if (CoreVisualRoot && CoreVisualRoot->IsVisible()) CoreVisualRoot->SetVisibility(false, true);
		if (CoreInwardMistFX && CoreInwardMistFX->IsActive())
		{
			CoreInwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.f);
			CoreInwardMistFX->Deactivate();
		}
		return;
	}

	if (CoreAuraLight && !CoreAuraLight->IsVisible()) CoreAuraLight->SetVisibility(true, true);
	if (AuraMotesISM && !AuraMotesISM->IsVisible()) AuraMotesISM->SetVisibility(true, true);
	if (CoreSparksISM && !CoreSparksISM->IsVisible()) CoreSparksISM->SetVisibility(true, true);
	if (CoreVisualRoot && !CoreVisualRoot->IsVisible()) CoreVisualRoot->SetVisibility(true, true);

	// Phase 1 seismic instability & glow ramp as HP approaches 50% (and violent shudder during 0.00-0.60s transition!)
	const float HpPct = MaxHealth > 0.f ? FMath::Clamp(Health / MaxHealth, 0.f, 1.f) : 1.f;
	const float Phase1Destab = (Phase == ECrystalConstructPhase::Phase1Mound)
		? FMath::Clamp((1.0f - HpPct) * 2.0f, 0.f, 1.f)
		: 0.f;

	float GlowBoost = 1.0f;
	float CoreInt = 1.35f;
	float AuraInt = 0.92f;
	float LightInt = 2.35f;
	float TargetCharge = 0.f;

	if (Phase == ECrystalConstructPhase::Phase1Mound)
	{
		GlowBoost    = FMath::Lerp(0.95f, 1.65f, Phase1Destab);
		CoreInt      = FMath::Lerp(1.25f, 2.25f, Phase1Destab);
		AuraInt      = FMath::Lerp(0.85f, 1.35f, Phase1Destab);
		LightInt     = FMath::Lerp(2.15f, 3.20f, Phase1Destab);
		TargetCharge = FMath::Lerp(0.08f, 0.78f, Phase1Destab);
		if (State == ECrystalConstructState::ResonancePulse
			|| State == ECrystalConstructState::CrystalVolley
			|| State == ECrystalConstructState::GroundEruption
			|| State == ECrystalConstructState::CrystalMeteor)
		{
			TargetCharge = FMath::Max(TargetCharge, 0.88f);
			CoreInt += 0.45f;
		}
	}
	else if (Phase == ECrystalConstructPhase::PhaseTransition && !bTransitionExploded)
	{
		const float U = FMath::Clamp(ActionElapsed / TransitionExplodeTime, 0.f, 1.f);
		GlowBoost    = FMath::Lerp(1.70f, 3.10f, U * U);
		CoreInt      = FMath::Lerp(2.30f, 4.10f, U * U);
		AuraInt      = FMath::Lerp(1.35f, 2.20f, U);
		LightInt     = FMath::Lerp(3.20f, 5.60f, U * U);
		TargetCharge = FMath::Lerp(0.75f, 1.0f, U);
		if (Phase1MoundMesh)
		{
			const float Jitter = (2.5f + 11.5f * U * U) * ModelScale;
			Phase1MoundMesh->SetRelativeLocation(FVector(
				FMath::Sin(AuraClock * 73.f) * Jitter,
				FMath::Cos(AuraClock * 89.f) * Jitter,
				-CapsuleHalfHeight + FMath::Sin(AuraClock * 61.f) * (Jitter * 0.45f)));
		}
	}
	else
	{
		const bool bCasting = (State == ECrystalConstructState::ResonancePulse
			|| State == ECrystalConstructState::CrystalVolley
			|| State == ECrystalConstructState::GroundEruption
			|| State == ECrystalConstructState::SummonSpiders
			|| State == ECrystalConstructState::CrystalGreatsword
			|| State == ECrystalConstructState::CrystalMeteor
			|| State == ECrystalConstructState::CrystalSlam);
		GlowBoost    = bCasting ? 1.55f : 1.15f;
		CoreInt      = bCasting ? 2.25f : 1.50f;
		AuraInt      = bCasting ? 1.32f : 0.98f;
		LightInt     = bCasting ? 3.25f : 2.40f;
		TargetCharge = bCasting ? 0.96f : (bPhase2EmergeSettling ? 0.85f : 0.12f);
	}

	CoreChargeAlpha = FMath::FInterpTo(CoreChargeAlpha, TargetCharge, DeltaSeconds, 5.5f);
	CoreHitFlashRemaining = FMath::Max(0.f, CoreHitFlashRemaining - DeltaSeconds);
	const float HitFlash = FMath::Square(FMath::Clamp(CoreHitFlashRemaining / CrystalConstructAssets::WeakspotFlashDuration, 0.f, 1.f));

	if (ExplosionFlashRemaining > 0.f)
	{
		const float FlashU = ExplosionFlashRemaining / 0.45f;
		LightInt += 4.2f * FlashU * FlashU;
		GlowBoost += 1.4f * FlashU;
	}

	const float Breath = 0.88f + 0.12f * FMath::Sin(AuraClock * (2.2f + CoreChargeAlpha * 2.4f));
	if (CoreAuraLight)
	{
		CoreAuraLight->SetWorldLocation(GetCoreWorldCenter() + GetCoreWorldForward() * ((bShowPhase2 ? 22.f : 38.f) * ModelScale));
		CoreAuraLight->SetIntensity((LightInt * Breath) + 3.4f * HitFlash);
	}
	for (const TWeakObjectPtr<UMaterialInstanceDynamic>& W : CrystalGlowMIDs)
	{
		if (UMaterialInstanceDynamic* M = W.Get()) M->SetScalarParameterValue(TEXT("GlowBoost"), GlowBoost + 0.5f * HitFlash);
	}
	for (const TWeakObjectPtr<UMaterialInstanceDynamic>& W : CoreDynamicMIDs)
	{
		if (UMaterialInstanceDynamic* M = W.Get())
		{
			M->SetScalarParameterValue(TEXT("CoreIntensity"), CoreInt * Breath);
			M->SetScalarParameterValue(TEXT("ChargeAlpha"), CoreChargeAlpha);
			M->SetScalarParameterValue(TEXT("HitFlash"), HitFlash);
		}
	}
	for (const TWeakObjectPtr<UMaterialInstanceDynamic>& W : EtherealAuraMIDs)
	{
		if (UMaterialInstanceDynamic* M = W.Get()) M->SetScalarParameterValue(TEXT("AuraIntensity"), AuraInt * Breath);
	}

	TickCoreVFXLocal(DeltaSeconds, CoreInt * Breath, CoreChargeAlpha);

	// Slow ethereal rotation of layered translucent blue aura veils ("环绕蓝色幽光")
	if (!bShowPhase2 && Phase1AuraMesh && Phase1AuraMesh->IsVisible())
	{
		const float SpinRate = (Phase == ECrystalConstructPhase::PhaseTransition) ? 68.f : 16.f;
		Phase1AuraMesh->AddLocalRotation(FRotator(0.f, SpinRate * DeltaSeconds, 0.f));
	}
	if (bShowPhase2 && Phase2AuraMesh && Phase2AuraMesh->IsVisible())
	{
		Phase2AuraMesh->AddLocalRotation(FRotator(0.f, 28.f * DeltaSeconds, 0.f));
	}

	// Update 44 orbiting rising sapphire motes (strictly gated by WasRecentlyRendered for zero offscreen cost!)
	const UPrimitiveComponent* RenderProbe = bShowPhase2 ? static_cast<UPrimitiveComponent*>(GetMesh()) : static_cast<UPrimitiveComponent*>(Phase1MoundMesh);
	if (AuraMotesISM && RenderProbe && RenderProbe->WasRecentlyRendered(0.25f))
	{
		const int32 Count = AuraMotesISM->GetInstanceCount();
		if (Count <= 0) return;

		const FVector ActorLoc = GetActorLocation();
		const float SwirlRate = (Phase == ECrystalConstructPhase::PhaseTransition && !bTransitionExploded) ? 2.4f : (IsBusy() ? 1.45f : 1.0f);

		for (int32 I = 0; I < Count; ++I)
		{
			const float Seed  = float(I) * 1.6180339f;
			const float Cycle = 2.6f + FMath::Fmod(Seed * 0.81f, 2.0f);
			const float Life  = FMath::Fmod(AuraClock * SwirlRate / Cycle + FMath::Frac(Seed * 2.93f), 1.0f);
			const float Dir   = (I & 1) ? 1.f : -1.f;
			const float Ang   = Seed * TWO_PI + Life * 3.1f * Dir + AuraClock * 0.55f * Dir;

			FVector WorldPos;
			if (!bShowPhase2)
			{
				// Spiral around the massive 6.1m (1.25x) crystal mountain flanks & central glowing vortex summit
				const float RBase = FMath::Lerp(235.f, 95.f, Life) * ModelScale;
				const float R     = RBase + (28.f * ModelScale) * FMath::Sin(Seed * 5.1f + Life * 4.0f);
				const float Z     = -115.f + Life * (355.f * ModelScale);
				WorldPos = ActorLoc + FVector(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R, Z);
			}
			else
			{
				// Orbit the floating 3.9m (1.25x) humanoid construct chest vortex, wing-spires & clawed arms
				const float RBase = ((I < 18) ? 72.f : 128.f) * ModelScale;
				const float R     = RBase * (0.55f + 0.45f * FMath::Sin(Seed * 4.3f + Life * 3.0f));
				const float Z     = (-45.f * ModelScale) + Life * (295.f * ModelScale);
				WorldPos = ActorLoc + FVector(FMath::Cos(Ang) * R, FMath::Sin(Ang) * R, Z);
			}

			const float Env = FMath::Sin(Life * PI);
			const float BaseS = (0.095f + 0.085f * FMath::Frac(Seed * 2.17f)) * (0.85f + 0.25f * GlowBoost) * ModelScale;
			const float S = FMath::Max(0.001f, BaseS * Env);
			const FRotator Rot(Life * 160.f + Seed * 47.f, FMath::RadiansToDegrees(Ang), Seed * 83.f);
			AuraMotesISM->UpdateInstanceTransform(I, FTransform(Rot, WorldPos, FVector(S, S, S * 1.85f)), true, false, true);
		}
		AuraMotesISM->MarkRenderStateDirty();
	}
}

void AMagicCrystalConstructBoss::TickCoreVFXLocal(float DeltaSeconds, float CoreIntensity, float ChargeAlpha)
{
	if (GetNetMode() == NM_DedicatedServer || !CoreVisualRoot || !CoreVisualRoot->IsVisible()) return;

	const bool bShowPhase2 = (Phase == ECrystalConstructPhase::Phase2Awakened)
		|| (Phase == ECrystalConstructPhase::PhaseTransition && bTransitionExploded);
	const float HitFlash = FMath::Square(FMath::Clamp(CoreHitFlashRemaining / CrystalConstructAssets::WeakspotFlashDuration, 0.f, 1.f));
	const float SpinMult = 1.0f + ChargeAlpha * 2.65f + HitFlash * 1.4f;

	// 1) Gyroscopic faceted crystalline star-heart kernel + heartbeat pulsation
	if (CoreSingularityMesh)
	{
		CoreSingularityMesh->AddLocalRotation(FRotator(
			42.f * SpinMult * DeltaSeconds,
			76.f * SpinMult * DeltaSeconds,
			31.f * SpinMult * DeltaSeconds));
		const float HeartScale = 1.0f + 0.065f * FMath::Sin(AuraClock * (3.6f + ChargeAlpha * 4.2f))
			+ 0.15f * ChargeAlpha + 0.24f * HitFlash;
		CoreSingularityMesh->SetRelativeScale3D(FVector(HeartScale));
	}

	// 2) Concave 3-layer parallax FBM maelstrom rotating slowly around local +Y (Core Forward axis!)
	if (CoreVortexSwirlMesh)
	{
		const FQuat SwirlStep(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(26.f * SpinMult * DeltaSeconds));
		CoreVortexSwirlMesh->AddLocalRotation(SwirlStep);
	}

	// 3) Dual tilted fractured crystal & plasma astrolabe rings counter-precessing around local +Y!
	if (CoreArcRingsMesh)
	{
		const FQuat RingSpin(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(-52.f * SpinMult * DeltaSeconds));
		const FQuat RingWobble(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(FMath::Sin(AuraClock * 1.9f) * 10.f * DeltaSeconds));
		CoreArcRingsMesh->AddLocalRotation(RingSpin * RingWobble);
		const float RingScale = 1.0f + 0.10f * ChargeAlpha + 0.16f * HitFlash;
		CoreArcRingsMesh->SetRelativeScale3D(FVector(RingScale));
	}

	// 4) Volumetric radial light-ray corona counter-spinning & flaring outward during spell charge / crit hits!
	if (CoreCoronaRaysMesh)
	{
		const FQuat CoronaSpin(FVector(0.f, 1.f, 0.f), FMath::DegreesToRadians(18.f * (1.f + ChargeAlpha * 1.5f) * DeltaSeconds));
		CoreCoronaRaysMesh->AddLocalRotation(CoronaSpin);
		const float CoronaScale = 0.96f + 0.06f * FMath::Sin(AuraClock * 2.8f) + 0.28f * ChargeAlpha + 0.34f * HitFlash;
		CoreCoronaRaysMesh->SetRelativeScale3D(FVector(CoronaScale, 1.0f, CoronaScale));
	}

	const FVector CoreCenter = GetCoreWorldCenter();
	const FVector CoreFwd = GetCoreWorldForward();

	// 5) GPU Niagara inward-suction sapphire mist pulling cold dungeon mist into the glowing core!
	if (CoreInwardMistFX)
	{
		if (!CoreInwardMistFX->IsActive())
		{
			CoreInwardMistFX->Activate(true);
		}
		CoreInwardMistFX->SetWorldLocation(CoreCenter);
		CoreInwardMistFX->SetVariablePosition(TEXT("User.Center"), CoreCenter);
		CoreInwardMistFX->SetVariableFloat(TEXT("User.Radius"), (bShowPhase2 ? (92.f + 36.f * ChargeAlpha) : (148.f + 52.f * ChargeAlpha)) * ModelScale);
		CoreInwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.56f + 0.44f * ChargeAlpha + 0.50f * HitFlash);
		CoreInwardMistFX->SetVariableFloat(TEXT("User.Progress"), FMath::Fmod(AuraClock * (0.45f + 0.55f * ChargeAlpha), 1.0f));
	}

	// 6) 24 high-speed Keplerian inward-spiralling core sparks (1 draw call, strictly WasRecentlyRendered-gated!)
	const UPrimitiveComponent* RenderProbe = bShowPhase2 ? static_cast<UPrimitiveComponent*>(GetMesh()) : static_cast<UPrimitiveComponent*>(Phase1MoundMesh);
	if (CoreSparksISM && RenderProbe && RenderProbe->WasRecentlyRendered(0.25f))
	{
		const int32 Count = CoreSparksISM->GetInstanceCount();
		if (Count <= 0) return;

		const FVector UpRef = (FMath::Abs(CoreFwd.Z) < 0.95f) ? FVector::UpVector : FVector::RightVector;
		const FVector CoreRight = FVector::CrossProduct(UpRef, CoreFwd).GetSafeNormal();
		const FVector CoreUp = FVector::CrossProduct(CoreFwd, CoreRight).GetSafeNormal();
		const float OuterR = (bShowPhase2 ? 66.f : 112.f) * ModelScale;
		const float Rate = 1.0f + ChargeAlpha * 1.85f + HitFlash * 1.1f;

		for (int32 I = 0; I < Count; ++I)
		{
			const float Seed = float(I) * 2.3999632f;
			const float Cycle = 1.15f + FMath::Fmod(Seed * 0.43f, 0.85f);
			const float U = FMath::Fmod(AuraClock * Rate / Cycle + FMath::Frac(Seed * 1.71f), 1.0f);
			// Accelerating inward pull: radius collapses smoothly from OuterR -> 6.25 cm as U -> 1
			const float R = FMath::Lerp(OuterR, 5.f * ModelScale, FMath::Pow(U, 1.35f));
			const float Dir = (I & 1) ? 1.f : -1.f;
			const float Ang = Seed + (U * 4.4f + AuraClock * 0.9f) * Dir;
			const float Depth = FMath::Lerp((bShowPhase2 ? 26.f : 44.f) * ModelScale, -2.f * ModelScale, U) + FMath::Sin(Seed * 3.1f + U * 6.28f) * (8.f * ModelScale);

			const FVector Radial = CoreRight * FMath::Cos(Ang) + CoreUp * FMath::Sin(Ang);
			const FVector Tangent = (-CoreRight * FMath::Sin(Ang) + CoreUp * FMath::Cos(Ang)) * Dir;
			const FVector WorldPos = CoreCenter + Radial * R + CoreFwd * Depth;

			const float Env = FMath::Sin(U * PI);
			const float BaseS = (bShowPhase2 ? 0.055f : 0.088f) * (0.75f + 0.35f * FMath::Clamp(CoreIntensity * 0.5f, 0.f, 1.5f)) * ModelScale;
			const float S = FMath::Max(0.001f, BaseS * Env);
			const FVector StreakDir = (Tangent * 0.72f - Radial * 0.69f).GetSafeNormal();
			const FRotator Rot = FRotationMatrix::MakeFromZ(StreakDir).Rotator();
			CoreSparksISM->UpdateInstanceTransform(I, FTransform(Rot, WorldPos, FVector(S * 0.55f, S * 0.55f, S * 2.45f)), true, false, true);
		}
		CoreSparksISM->MarkRenderStateDirty();
	}
}

void AMagicCrystalConstructBoss::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (State == ECrystalConstructState::Dead)
	{
		if (!bDeathShatterPlayed)
		{
			TickPhase2AnimationLocal(DeltaSeconds);
		}
		return;
	}

	if (HasAuthority())
	{
		// Global internal attack cooldown ticks down ONLY after the previous attack state has finished!
		if (!IsBusy())
		{
			GlobalSkillCooldownRemaining = FMath::Max(0.f, GlobalSkillCooldownRemaining - DeltaSeconds);
		}
		SlamCooldownRemaining       = FMath::Max(0.f, SlamCooldownRemaining - DeltaSeconds);
		VolleyCooldownRemaining     = FMath::Max(0.f, VolleyCooldownRemaining - DeltaSeconds);
		PulseCooldownRemaining      = FMath::Max(0.f, PulseCooldownRemaining - DeltaSeconds);
		EruptionCooldownRemaining   = FMath::Max(0.f, EruptionCooldownRemaining - DeltaSeconds);
		SummonCooldownRemaining     = FMath::Max(0.f, SummonCooldownRemaining - DeltaSeconds);
		GreatswordCooldownRemaining = FMath::Max(0.f, GreatswordCooldownRemaining - DeltaSeconds);
		MeteorCooldownRemaining     = FMath::Max(0.f, MeteorCooldownRemaining - DeltaSeconds);
	}

	if (bPhase2EmergeSettling)
	{
		Phase2EmergeHoldRemaining = FMath::Max(0.f, Phase2EmergeHoldRemaining - DeltaSeconds);
		if (Phase2EmergeHoldRemaining <= 0.f)
		{
			bPhase2EmergeSettling = false;
			SyncAnimationForCurrentState(false);
		}
	}

	if (IsBusy())
	{
		TickActiveSkill(DeltaSeconds);
	}

	TickPhase2AnimationLocal(DeltaSeconds);
	TickEtherealAuraVFXLocal(DeltaSeconds);
}

// ============================================================================
// Editor Authoring: Crisp Combat Hitbox PhysicsAsset (CTF_UseSimpleAsComplex)
// ============================================================================
bool AMagicCrystalConstructBoss::PrepareConstructPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetPhysicsAsset()) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	if (!bApply) return true;
	if (Ref.FindBoneIndex(TEXT("Core_Chest")) == INDEX_NONE) return false;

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
		Cap.Length = FMath::Max(4.f, Len - RadiusCm * 0.5f) * ScaleInv;
		Body->AggGeom.SphylElems.Add(Cap);
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	};

	AddSphereBody(TEXT("Root"), 2.f, FVector::ZeroVector, true, false);
	// Carve Core_Chest into dorsal basalt spine + left/right lateral crystal rib spheres so the glowing
	// front ChestVortex core sits 100% unobstructed for ranged precision weakspot crits!
	{
		const int32 ChestIdx = Ref.FindBoneIndex(TEXT("Core_Chest"));
		if (ChestIdx != INDEX_NONE)
		{
			const FTransform& BoneT = Frames[ChestIdx];
			auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
			Body->BoneName = TEXT("Core_Chest");
			Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
			Body->PhysicsType = PhysType_Default;
			Body->bConsiderForBounds = true;
			const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
			auto AddChestSph = [&](const FVector& CompOffset, float RadiusCm)
			{
				FKSphereElem Sph;
				Sph.Center = BoneT.InverseTransformPosition(BoneT.GetLocation() + CompOffset);
				Sph.Radius = RadiusCm * ScaleInv;
				Body->AggGeom.SphereElems.Add(Sph);
			};
			// UE Component Space (+Y = Front, -Y = Back): rear basalt spine (-Y=20) + L/R flanking ribs (±X=26)
			AddChestSph(FVector(0.f, -20.f, 22.f), 22.f);
			AddChestSph(FVector(26.f, -2.f, 22.f), 15.f);
			AddChestSph(FVector(-26.f, -2.f, 22.f), 15.f);
			Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
			Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
			Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
			Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			Body->InvalidatePhysicsData();
			Body->CreatePhysicsMeshes();
			Asset->SkeletalBodySetups.Add(Body);
		}
	}
	// Dedicated exposed front chest weakspot hit sphere directly on ChestVortex!
	AddSphereBody(TEXT("ChestVortex"), 25.f, FVector(0.f, 6.f, 0.f), false, true);
	AddSphereBody(TEXT("Head_Crown"), 24.f, FVector(0.f, 0.f, 16.f), false, true);
	AddSphereBody(TEXT("Pelvis"), 28.f, FVector(0.f, 0.f, 4.f), false, true);
	AddCapsuleBody(TEXT("Shoulder_L"), TEXT("Forearm_L"), 17.f);
	AddCapsuleBody(TEXT("Forearm_L"), TEXT("Hand_L"), 15.f);
	AddCapsuleBody(TEXT("Shoulder_R"), TEXT("Forearm_R"), 17.f);
	AddCapsuleBody(TEXT("Forearm_R"), TEXT("Hand_R"), 15.f);
	AddCapsuleBody(TEXT("Thigh_L"), TEXT("ShinBlade_L"), 17.f);
	AddSphereBody(TEXT("ShinBlade_L"), 16.f, FVector(0.f, 0.f, -24.f), false, true);
	AddCapsuleBody(TEXT("Thigh_R"), TEXT("ShinBlade_R"), 17.f);
	AddSphereBody(TEXT("ShinBlade_R"), 16.f, FVector(0.f, 0.f, -24.f), false, true);

	// 6 pairs of hovering crystal wing-spires (accurate wing hit registration + bounds coverage!)
	const TCHAR* Wings[12] = {
		TEXT("Wing_L1"), TEXT("Wing_L2"), TEXT("Wing_L3"), TEXT("Wing_L4"), TEXT("Wing_L5"), TEXT("Wing_L6"),
		TEXT("Wing_R1"), TEXT("Wing_R2"), TEXT("Wing_R3"), TEXT("Wing_R4"), TEXT("Wing_R5"), TEXT("Wing_R6"),
	};
	for (const TCHAR* W : Wings)
	{
		AddSphereBody(W, 20.f, FVector(0.f, 0.f, 22.f), false, true);
	}

	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->MarkPackageDirty();
	InMesh->SetEnablePerPolyCollision(false);
	InMesh->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}
