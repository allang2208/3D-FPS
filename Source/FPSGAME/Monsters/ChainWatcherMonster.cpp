#include "ChainWatcherMonster.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterSpellAim.h"

#include "ChainWatcherAnimInstance.h"
#include "EyelessWatcherMonster.h"
#include "BellowSacCameraShake.h"
#include "DemolisherBombProjectile.h"
#include "WitchRebuiltClothingAsset.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CoreCombatFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Dungeons/DungeonRoomSubsystem.h"
#include "../Dungeons/DungeonRandomEventNode.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../UI/ColdSteelPickup.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Animation/AnimSequence.h"
#include "Animation/PoseSnapshot.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundConcurrency.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/Package.h"
#if WITH_EDITOR
#include "MonsterSurfaceAudit.h"
#include "ClothingAsset.h"
#include "ClothingAssetFactory.h"
#include "ClothingSimulationInstance.h"
#include "ClothingSimulationInterface.h"
#include "ChaosCloth/ChaosClothConfig.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/WorldSettings.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Misc/App.h"
#include "Misc/Paths.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshModel.h"
#include "RenderingThread.h"
#include "ShaderCompiler.h"
#include "TimerManager.h"
#endif

namespace
{
#if WITH_EDITOR
bool GChainWatcherQAForceLocalViewer = false;
bool GChainWatcherQASimulateV38ClothBug = false;
#endif
constexpr TCHAR ChainWatcherMeshPath[]            = TEXT("/Game/Monsters/ChainWatcher/SK_ChainWatcher.SK_ChainWatcher");
constexpr TCHAR ChainWatcherCorpseMeshPath[]      = TEXT("/Game/Monsters/ChainWatcher/CorpseFollow/SK_ChainWatcher_CorpseFollow.SK_ChainWatcher_CorpseFollow");
constexpr TCHAR ChainWatcherIdleAnimPath[]        = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Idle.A_ChainWatcher_Idle");
constexpr TCHAR ChainWatcherWalkAnimPath[]        = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Walk.A_ChainWatcher_Walk");
constexpr TCHAR ChainWatcherChaseAnimPath[]       = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Chase.A_ChainWatcher_Chase");
constexpr TCHAR ChainWatcherHitAnimPath[]         = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Hit.A_ChainWatcher_Hit");
constexpr TCHAR ChainWatcherDeathAnimPath[]       = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Death.A_ChainWatcher_Death");
constexpr TCHAR ChainWatcherLanternWhipAnimPath[] = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_AttackLanternWhip.A_ChainWatcher_AttackLanternWhip");
constexpr TCHAR ChainWatcherEyeBeamAnimPath[]     = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_AttackEyeBeam.A_ChainWatcher_AttackEyeBeam");
constexpr TCHAR ChainWatcherGroundSlamAnimPath[]  = TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_AttackGroundSlam.A_ChainWatcher_AttackGroundSlam");

// Dedicated Ground Slam V2 Concussive Blast Shockwave Audio (48kHz/24-bit Mono, AlwaysCook under /Game/Monsters/ChainWatcher/)
// + Reused Purple Shockwave VFX (+0.00 MB VRAM)
constexpr TCHAR CWGroundSlamImpactSnd[] = TEXT("/Game/Monsters/ChainWatcher/Audio/SW_ChainWatcher_GroundSlam_Impact.SW_ChainWatcher_GroundSlam_Impact");
constexpr TCHAR CWGroundSlamAttPath[]   = TEXT("/Game/Monsters/ChainWatcher/Audio/ATT_ChainWatcher_GroundSlam.ATT_ChainWatcher_GroundSlam");
constexpr TCHAR CWGroundSlamConPath[]   = TEXT("/Game/Monsters/ChainWatcher/Audio/CON_ChainWatcher_GroundSlam.CON_ChainWatcher_GroundSlam");
constexpr TCHAR CWReusedSlamWaveMat[]   = TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamWave.M_SupportBeam_SlamWave");
constexpr TCHAR CWReusedSlamDustMat[]   = TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamDust.M_SupportBeam_SlamDust");
constexpr TCHAR CWReusedSlamCrackMat[]  = TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_SlamCrack.M_SupportBeam_SlamCrack");
constexpr TCHAR CWReusedSlamRockMesh[]  = TEXT("/Game/Monsters/SupportBeamBrute/VFX/SM_SupportBeam_RockChunk.SM_SupportBeam_RockChunk");
constexpr TCHAR CWReusedSlamRockMat[]   = TEXT("/Game/Monsters/SupportBeamBrute/VFX/M_SupportBeam_MineRock.M_SupportBeam_MineRock");

// Reused RootseerLord SM6 Void Laser VFX & Audio (zero extra VRAM!)
constexpr TCHAR CWReusedVoidLaserMat[]   = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidLaser.M_RootseerLord_VoidLaser");
constexpr TCHAR CWReusedVoidOrbMat[]     = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidOrb.M_RootseerLord_VoidOrb");
constexpr TCHAR CWReusedVoidTendrilMat[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidTendril.M_RootseerLord_VoidTendril");
constexpr TCHAR CWReusedRuptureRingMat[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RuptureFX.M_RootseerLord_RuptureFX");
constexpr TCHAR CWReusedImpactRingMesh[] = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_ImpactRing.SM_RootseerLord_ImpactRing");
constexpr TCHAR CWReusedEnergyLineMesh[] = TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine");
constexpr TCHAR CWReusedLaserAttackSnd[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserAttack.SW_MCO_LaserAttack");
constexpr TCHAR CWReusedLaserLoopSnd[]   = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserLoop.SW_MCO_LaserLoop");
constexpr TCHAR CWReusedLaserTailSnd[]   = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail");

UAnimSequence* LoadOptionalChainWatcherClip(const TCHAR* Path)
{
	const FString Pkg = FPackageName::ObjectPathToPackageName(FString(Path));
	if (!FPackageName::DoesPackageExist(Pkg))
	{
		return nullptr;
	}
	return LoadObject<UAnimSequence>(nullptr, Path);
}

bool IsChainWatcherDedicatedServerRuntime(const AActor* Actor)
{
	if (!Actor) return IsRunningDedicatedServer();
	if (Actor->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return true;
	}
	if (const UGameInstance* GI = Actor->GetGameInstance())
	{
		if (GI->IsDedicatedServerInstance())
		{
			return true;
		}
	}
	return false;
}
} // namespace

AChainWatcherMonster::AChainWatcherMonster(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetCullDistanceSquared(FMath::Square(8500.f));

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	AIControllerClass = AMonsterAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	// 290 cm tall hulking giant brute: Capsule 48 x 145 (290 cm); eyeball core at Z ≈ 260 cm (+115 above capsule center).
	GetCapsuleComponent()->InitCapsuleSize(48.f, 145.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	BaseEyeHeight = 115.f;

	// -147.2 cm = -145.0 half-height - 2.2 cm UE MIN_FLOOR_DIST compensation (paired with FMonsterSurfaceGroundingNode)
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -147.2f));
	GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GetMesh()->SetCollisionObjectType(ECC_Pawn);
	GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GetMesh()->SetAnimInstanceClass(UChainWatcherAnimInstance::StaticClass());
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	GetMesh()->bEnableUpdateRateOptimizations = true;
	GetMesh()->bReceivesDecals = false;
	GetMesh()->bVisibleInRayTracing = false;
	GetMesh()->bAffectDistanceFieldLighting = false;
	// Safe Chaos Cloth startup (WitchRebuilt / LanternHusk standard: starts cleanly at weight 0, ramped by UpdateClothSimulation)
	GetMesh()->bDisableClothSimulation = false;
	GetMesh()->bCollideWithEnvironment = false;
	GetMesh()->SetTeleportDistanceThreshold(90.f);
	GetMesh()->SetTeleportRotationThreshold(35.f);
	GetMesh()->bResetAfterTeleport = true;
	GetMesh()->ClothBlendWeight = 0.f;

	// Soft ue5-lighting-workflow compliant arcane-cyan bounce inside the 6-lantern grape cluster
	// (Unitless, non-inverse-sq, k=7.0, shadow-free, client-only, disabled completely on Dedicated Server).
	LanternClusterLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("LanternClusterLight"));
	LanternClusterLight->SetupAttachment(GetMesh());
	LanternClusterLight->SetRelativeLocation(FVector(0.f, 0.f, -45.f));
	LanternClusterLight->SetMobility(EComponentMobility::Movable);
	LanternClusterLight->SetUseInverseSquaredFalloff(false);
	LanternClusterLight->SetIntensityUnits(ELightUnits::Unitless);
	LanternClusterLight->SetLightFalloffExponent(7.0f);
	LanternClusterLight->SetCastShadows(false);
	LanternClusterLight->SetCastVolumetricShadow(false);
	LanternClusterLight->SetVolumetricScatteringIntensity(0.f);
	LanternClusterLight->SetLightColor(FLinearColor(0.16f, 0.76f, 1.0f));
	LanternClusterLight->SetIntensity(0.85f);
	LanternClusterLight->SetAttenuationRadius(260.f);
	LanternClusterLight->SetSourceRadius(18.f);
	LanternClusterLight->SetSoftSourceRadius(32.f);
	LanternClusterLight->SetSpecularScale(0.24f);
	LanternClusterLight->SetInverseExposureBlend(0.72f);
	LanternClusterLight->MaxDrawDistance = 3600.f;
	LanternClusterLight->MaxDistanceFadeRange = 650.f;

	// Attack 3 Client-only Ground Slam AOE Warning Telegraph Ring (world-space absolute, shadow/RT/DF/collision free)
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

	// Attack 2 Reused RootseerLord Eyeball Laser VFX components (world-space absolute, client-only, zero shadow/RT/DF cost)
	auto InitLaserVfxComp = [this](UStaticMeshComponent* Comp, int32 SortPriority)
	{
		Comp->SetupAttachment(RootComponent);
		Comp->SetAbsolute(true, true, true);
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetGenerateOverlapEvents(false);
		Comp->SetCanEverAffectNavigation(false);
		Comp->SetCastShadow(false);
		Comp->SetVisibleInRayTracing(false);
		Comp->bAffectDistanceFieldLighting = false;
		Comp->bAffectDynamicIndirectLighting = false;
		Comp->bReceivesDecals = false;
		Comp->SetCullDistance(6800.f);
		Comp->SetTranslucentSortPriority(SortPriority);
		Comp->SetVisibility(false);
	};

	LaserStreamsISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("LaserStreamsISM"));
	InitLaserVfxComp(LaserStreamsISM, 6);

	LaserBeamMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LaserBeamMesh"));
	InitLaserVfxComp(LaserBeamMesh, 5);

	LaserEyeOrbMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LaserEyeOrbMesh"));
	InitLaserVfxComp(LaserEyeOrbMesh, 7);

	LaserImpactOrbMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LaserImpactOrbMesh"));
	InitLaserVfxComp(LaserImpactOrbMesh, 7);

	LaserImpactRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LaserImpactRingMesh"));
	InitLaserVfxComp(LaserImpactRingMesh, 4);

	LaserImpactLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("LaserImpactLight"));
	LaserImpactLight->SetupAttachment(RootComponent);
	LaserImpactLight->SetAbsolute(true, true, true);
	LaserImpactLight->SetMobility(EComponentMobility::Movable);
	LaserImpactLight->SetUseInverseSquaredFalloff(false);
	LaserImpactLight->SetIntensityUnits(ELightUnits::Unitless);
	LaserImpactLight->SetLightFalloffExponent(6.8f);
	LaserImpactLight->SetCastShadows(false);
	LaserImpactLight->SetCastVolumetricShadow(false);
	LaserImpactLight->SetVolumetricScatteringIntensity(0.f);
	LaserImpactLight->SetLightColor(FLinearColor(0.76f, 0.16f, 1.0f));
	LaserImpactLight->SetIntensity(0.f);
	LaserImpactLight->SetAttenuationRadius(340.f);
	LaserImpactLight->SetSourceRadius(18.f);
	LaserImpactLight->SetSoftSourceRadius(32.f);
	LaserImpactLight->SetSpecularScale(0.28f);
	LaserImpactLight->SetInverseExposureBlend(0.72f);
	LaserImpactLight->MaxDrawDistance = 4800.f;
	LaserImpactLight->MaxDistanceFadeRange = 750.f;
	LaserImpactLight->SetVisibility(false);

	bUseControllerRotationYaw = false;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bRunPhysicsWithNoController = true;
		Move->bOrientRotationToMovement = true;
		Move->RotationRate = FRotator(0.f, 240.f, 0.f);
		Move->SetWalkableFloorAngle(48.f);
		// Wide-body stair & slope capsule support (disables 96cm flat-base corner perching + binds RecastNavMesh-BlindSupplicantM07 50x312)
		if (UMonsterCharacterMovementComponent* MonsterMove = Cast<UMonsterCharacterMovementComponent>(Move))
		{
			MonsterMove->ConfigureWideBodyStairs(50.f, 312.f);
		}
		else
		{
			Move->MaxStepHeight = 40.f;
			Move->SetUpdateNavAgentWithOwnersCollisions(false);
			Move->NavAgentProps.AgentRadius = 50.f;
			Move->NavAgentProps.AgentHeight = 312.f;
			Move->NavAgentProps.AgentStepHeight = 40.f;
		}
		Move->MaxWalkSpeed = ChaseMoveSpeed;
		Move->MaxAcceleration = 780.f;
		Move->BrakingDecelerationWalking = 560.f;
		Move->bCanWalkOffLedges = false;
	}

	Tags.Add(TEXT("Enemy"));
	Tags.Add(TEXT("ChainWatcher"));
	Tags.Add(TEXT("Trait.Construct"));
	Tags.Add(TEXT("Trait.Humanoid"));
	Tags.Add(TEXT("Trait.LargeBody"));
}

void AChainWatcherMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(ChainWatcherMeshPath));
	if (bIncludeVisuals && FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FString(ChainWatcherCorpseMeshPath))))
	{
		Out.AddUnique(FSoftObjectPath(ChainWatcherCorpseMeshPath));
	}
	for (const TCHAR* ClipPath : {
		ChainWatcherIdleAnimPath,
		ChainWatcherWalkAnimPath,
		ChainWatcherChaseAnimPath,
		ChainWatcherHitAnimPath,
		ChainWatcherDeathAnimPath,
		ChainWatcherLanternWhipAnimPath,
		ChainWatcherEyeBeamAnimPath,
		ChainWatcherGroundSlamAnimPath })
	{
		const FString Pkg = FPackageName::ObjectPathToPackageName(FString(ClipPath));
		if (FPackageName::DoesPackageExist(Pkg))
		{
			Out.AddUnique(FSoftObjectPath(ClipPath));
		}
	}
	if (bIncludeVisuals)
	{
		for (const TCHAR* VfxPath : {
			CWReusedVoidLaserMat,
			CWReusedVoidOrbMat,
			CWReusedVoidTendrilMat,
			CWReusedRuptureRingMat,
			CWReusedImpactRingMesh,
			CWReusedEnergyLineMesh,
			CWReusedLaserAttackSnd,
			CWReusedLaserLoopSnd,
			CWReusedLaserTailSnd,
			CWGroundSlamImpactSnd,
			CWGroundSlamAttPath,
			CWGroundSlamConPath,
			CWReusedSlamWaveMat,
			CWReusedSlamDustMat,
			CWReusedSlamCrackMat,
			CWReusedSlamRockMesh,
			CWReusedSlamRockMat })
		{
			Out.AddUnique(FSoftObjectPath(VfxPath));
		}
	}
}

void AChainWatcherMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AChainWatcherMonster, MaxHealth);
	DOREPLIFETIME(AChainWatcherMonster, Health);
	DOREPLIFETIME(AChainWatcherMonster, State);
	DOREPLIFETIME(AChainWatcherMonster, ActionCue);
	DOREPLIFETIME(AChainWatcherMonster, LaserState);
	DOREPLIFETIME(AChainWatcherMonster, TrackedTarget);
	DOREPLIFETIME(AChainWatcherMonster, ReplicatedDeathPushDir);
	DOREPLIFETIME(AChainWatcherMonster, ReplicatedDeathHitZone);
	DOREPLIFETIME(AChainWatcherMonster, VariantKind);
}

const TCHAR* AChainWatcherMonster::GetBodyMeshPath() const
{
	return ChainWatcherMeshPath;
}

const TCHAR* AChainWatcherMonster::GetCorpseMeshPath() const
{
	return ChainWatcherCorpseMeshPath;
}

void AChainWatcherMonster::EnsureAssetsLoaded()
{
	if (bAssetsLoaded) return;
	bAssetsLoaded = true;

	if (GetMesh() && !GetMesh()->GetSkeletalMeshAsset())
	{
		if (USkeletalMesh* LoadedMesh = LoadObject<USkeletalMesh>(nullptr, GetBodyMeshPath()))
		{
			GetMesh()->SetSkeletalMesh(LoadedMesh);
		}
	}
	if (GetNetMode() != NM_DedicatedServer && !CorpseVisualMesh)
	{
		const TCHAR* CorpsePath = GetCorpseMeshPath();
		if (CorpsePath && FPackageName::DoesPackageExist(FPackageName::ObjectPathToPackageName(FString(CorpsePath))))
		{
			CorpseVisualMesh = LoadObject<USkeletalMesh>(nullptr, CorpsePath);
		}
	}

	if (!IdleClip)  IdleClip  = LoadOptionalChainWatcherClip(ChainWatcherIdleAnimPath);
	if (!WalkClip)  WalkClip  = LoadOptionalChainWatcherClip(ChainWatcherWalkAnimPath);
	if (!ChaseClip) ChaseClip = LoadOptionalChainWatcherClip(ChainWatcherChaseAnimPath);
	if (!HitClip)   HitClip   = LoadOptionalChainWatcherClip(ChainWatcherHitAnimPath);
	if (!DeathClip) DeathClip = LoadOptionalChainWatcherClip(ChainWatcherDeathAnimPath);
	if (!AttackLanternWhipClip) AttackLanternWhipClip = LoadOptionalChainWatcherClip(ChainWatcherLanternWhipAnimPath);
	if (!AttackEyeBeamClip)     AttackEyeBeamClip     = LoadOptionalChainWatcherClip(ChainWatcherEyeBeamAnimPath);
	if (!AttackGroundSlamClip)  AttackGroundSlamClip  = LoadOptionalChainWatcherClip(ChainWatcherGroundSlamAnimPath);

	if (Combat && HitClip && !Combat->HitClip)
	{
		Combat->HitClip = HitClip;
	}
}

void AChainWatcherMonster::BeginPlay()
{
	EnsureAssetsLoaded();
	Super::BeginPlay();

	HomeLocation = GetActorLocation();
	PrevYawDeg = GetActorRotation().Yaw;
	bHasPrevYaw = true;

	if (HasAuthority())
	{
		MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Health = MaxHealth;
		MonsterToughnessProfiles::Apply(this, Rank);
	}

	if (Combat)
	{
		if (UCombatStatusFormula* StatusComp = FindComponentByClass<UCombatStatusFormula>())
		{
			Combat->CacheStatusComponent(StatusComp);
		}
	}

	// Dedicated server optimization: zero skeletal animation tick, zero Chaos Cloth, zero dynamic material / point light / audio load cost
	if (IsChainWatcherDedicatedServerRuntime(this))
	{
		if (GetMesh())
		{
			GetMesh()->bDisableClothSimulation = true;
			GetMesh()->ClothBlendWeight = 0.f;
			if (!GetMesh()->IsClothingSimulationSuspended()) GetMesh()->SuspendClothingSimulation();
			GetMesh()->SetComponentTickEnabled(false);
		}
		if (LanternClusterLight)
		{
			LanternClusterLight->SetIntensity(0.f);
			LanternClusterLight->SetVisibility(false);
			LanternClusterLight->Deactivate();
			LanternClusterLight->SetComponentTickEnabled(false);
		}
		for (UStaticMeshComponent* VfxComp : { static_cast<UStaticMeshComponent*>(LaserStreamsISM.Get()), LaserBeamMesh.Get(), LaserEyeOrbMesh.Get(), LaserImpactOrbMesh.Get(), LaserImpactRingMesh.Get() })
		{
			if (VfxComp)
			{
				VfxComp->SetVisibility(false);
				VfxComp->Deactivate();
				VfxComp->SetComponentTickEnabled(false);
			}
		}
		if (LaserImpactLight)
		{
			LaserImpactLight->SetIntensity(0.f);
			LaserImpactLight->SetVisibility(false);
			LaserImpactLight->Deactivate();
			LaserImpactLight->SetComponentTickEnabled(false);
		}
		if (SlamWarningRing)
		{
			SlamWarningRing->SetVisibility(false);
			SlamWarningRing->Deactivate();
			SlamWarningRing->SetComponentTickEnabled(false);
		}
	}
	else if (GetMesh())
	{
		// Start cloth cleanly suspended at weight 0; UpdateClothSimulation enables & blends in within 20 m
		GetMesh()->ClothBlendWeight = 0.f;
		GetMesh()->ForceClothNextUpdateTeleportAndReset();
		if (!GetMesh()->IsClothingSimulationSuspended()) GetMesh()->SuspendClothingSimulation();
		bWantsClothSimulation = false;
		ClothResumeCooldown = 0.f;

		InitLaserVisualsAndAudioLocal();
		if (!SlamWarningRingMaterial)
		{
			SlamWarningRingMaterial = ADemolisherBombProjectile::ResolveWarningZoneMaterial();
		}
		if (SlamWarningRing && SlamWarningRingMaterial)
		{
			SlamWarningRing->SetMaterial(0, SlamWarningRingMaterial);
		}
		if (!GroundSlamImpactSound)
		{
			GroundSlamImpactSound = LoadObject<USoundBase>(nullptr, CWGroundSlamImpactSnd);
		}
		if (!GroundSlamAttenuation)
		{
			GroundSlamAttenuation = LoadObject<USoundAttenuation>(nullptr, CWGroundSlamAttPath);
			if (!GroundSlamAttenuation)
			{
				GroundSlamAttenuation = NewObject<USoundAttenuation>(this);
				GroundSlamAttenuation->Attenuation.bAttenuate = true;
				GroundSlamAttenuation->Attenuation.bSpatialize = true;
				GroundSlamAttenuation->Attenuation.AttenuationShapeExtents = FVector(550.f, 0.f, 0.f);
				GroundSlamAttenuation->Attenuation.FalloffDistance = 3600.f;
			}
		}
		if (!GroundSlamConcurrency)
		{
			GroundSlamConcurrency = LoadObject<USoundConcurrency>(nullptr, CWGroundSlamConPath);
		}
		// Bind client-only dynamic material instances for subtle ArcaneCore & Eyeball glow pulse
		const TArray<FName> SlotNames = GetMesh()->GetMaterialSlotNames();
		for (int32 I = 0; I < SlotNames.Num(); ++I)
		{
			const FString S = SlotNames[I].ToString();
			if (!CrystalCoreMID && S.Contains(TEXT("ArcaneCore")))
			{
				CrystalCoreMID = GetMesh()->CreateDynamicMaterialInstance(I);
			}
			else if (!EyeballMID && S.Contains(TEXT("Eyeball")))
			{
				EyeballMID = GetMesh()->CreateDynamicMaterialInstance(I);
			}
		}

		if (LanternClusterLight && GetMesh()->DoesSocketExist(TEXT("lantern_grip_r")))
		{
			LanternClusterLight->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("lantern_grip_r"));
			LanternClusterLight->SetRelativeLocation(FVector(0.f, 0.f, -45.f));
		}

		if (UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance())
		{
			if (IdleClip)  Anim->IdleClip  = IdleClip;
			if (WalkClip)  Anim->WalkClip  = WalkClip;
			if (ChaseClip) Anim->ChaseClip = ChaseClip;
			if (HitClip)   Anim->HitClip   = HitClip;
			if (DeathClip) Anim->DeathClip = DeathClip;
			if (AttackLanternWhipClip) Anim->AttackLanternWhipClip = AttackLanternWhipClip;
			if (AttackEyeBeamClip)     Anim->AttackEyeBeamClip     = AttackEyeBeamClip;
			if (AttackGroundSlamClip)  Anim->AttackGroundSlamClip  = AttackGroundSlamClip;
		}
	}

	// Late-join / initial-relevancy sync: reconcile replicated ActionCue & live server elapsed before initial pose!
	if (!HasAuthority())
	{
		const bool bCueUpdated = SyncAttackCueFromRep();
		if (State == EChainWatcherState::Attack && ActionCue.StartServerTime > 0.0)
		{
			const float LiveElapsed = FMath::Max(0.f, float(ServerClock() - ActionCue.StartServerTime));
			if (bCueUpdated || LiveElapsed <= GetDurationFor(ActiveAttackKind) + 0.15f)
			{
				StateElapsed = LiveElapsed;
			}
		}
	}

	ApplyVariantPresentationLocal();
	ApplyStatePresentation(true);
}

void AChainWatcherMonster::OnRep_VariantKind()
{
	ApplyVariantPresentationLocal();
}

void AChainWatcherMonster::ApplyVariantPresentationLocal()
{
	if (VariantKind == 1)
	{
		DisplayName = FText::FromString(TEXT("发狂的提灯观者"));
		if (LanternClusterLight && GetNetMode() != NM_DedicatedServer)
		{
			LanternClusterLight->SetLightColor(FLinearColor(1.0f, 0.16f, 0.24f));
		}
	}
}

void AChainWatcherMonster::ApplyFrenziedModifier()
{
	if (!HasAuthority() || bVariantStatsApplied) return;
	bVariantStatsApplied = true;
	VariantKind = 1;
	DisplayName = FText::FromString(TEXT("发狂的提灯观者"));
	MaxHealth = FMath::Max(1.f, FMath::RoundToFloat(MaxHealth * 1.50f));
	Health = MaxHealth;
	PhysicalAttack *= 1.25f;
	MagicAttack *= 1.25f;
	EyeLaserDamagePerTick *= 1.25f;
	CritChanceBonusPct += 25.f;
	bDropsHorrificEyeballOnDeath = false;
	Tags.AddUnique(TEXT("FrenziedLanternWatcher"));
	ApplyVariantPresentationLocal();
	ForceNetUpdate();
}

void AChainWatcherMonster::ApplyAmbushDebuff()
{
	if (!HasAuthority() || bVariantStatsApplied) return;
	bVariantStatsApplied = true;
	VariantKind = 2;
	MaxHealth = FMath::Max(1.f, FMath::RoundToFloat(MaxHealth * 0.50f));
	Health = MaxHealth;
	PhysicalAttack *= 0.75f;
	MagicAttack *= 0.75f;
	Tags.AddUnique(TEXT("AmbushDebuffedWatcher"));
	ForceNetUpdate();
}

float AChainWatcherMonster::ApplyWatcherAttackCrit(APawn* Victim, float RawDamage) const
{
	if (RawDamage <= 0.f || CritChanceBonusPct <= 0.f || !IsValid(Victim))
	{
		return RawDamage;
	}
	const bool bCrit = (FMath::FRand() * 100.f) < FMath::Clamp(CritChanceBonusPct, 0.f, 100.f);
	return bCrit ? float(CoreCombatFormula::CriticalDamage(double(RawDamage), double(CritDamageBonus))) : RawDamage;
}

void AChainWatcherMonster::EndPlay(const EEndPlayReason::Type Reason)
{
	HideLaserVisualsLocal(false);
	HideSlamWarningRing();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(DeathRagdollTimer);
	}
	ReleaseDeathRagdollBudget();
	Super::EndPlay(Reason);
}

UChainWatcherAnimInstance* AChainWatcherMonster::GetWatcherAnimInstance() const
{
	return GetMesh() ? Cast<UChainWatcherAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr;
}

bool AChainWatcherMonster::IsWeakpointHit(const FHitResult& Hit) const
{
	const FString Bone = Hit.BoneName.ToString();
	return Bone.Equals(TEXT("head"), ESearchCase::IgnoreCase)
		|| Bone.Equals(TEXT("eyeball_core"), ESearchCase::IgnoreCase);
}

bool AChainWatcherMonster::IsMonsterControlled() const
{
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : FindComponentByClass<UCombatStatusFormula>())
	{
		if (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()) return true;
	}
	return Combat && Combat->IsImmobileReaction();
}

bool AChainWatcherMonster::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = Health;
	OutMaxHealth = MaxHealth;
	OutName = DisplayName;
	return true;
}

void AChainWatcherMonster::SetMonsterTarget(APawn* NewTarget)
{
	if (HasAuthority())
	{
		TrackedTarget = NewTarget;
	}
}

double AChainWatcherMonster::ServerClock() const
{
	if (const UWorld* World = GetWorld())
	{
		if (const AGameStateBase* GS = World->GetGameState())
		{
			return GS->GetServerWorldTimeSeconds();
		}
		return World->GetTimeSeconds();
	}
	return 0.0;
}

// A cast gets one lead distance. Clients use the same cue for the warning,
// floor probe, impact and outer ring, including when joining mid-windup.
static float ChainWatcherSlamLead(const AChainWatcherMonster* Owner,const APawn* Pawn)
{
	if (!IsValid(Pawn) || !Pawn->IsPlayerControlled() || MonsterTargeting::ContactBody(Pawn)!=Pawn)
		return 0.f;
	const FVector Origin=Owner->GetActorLocation();
	const FVector Delta=Pawn->GetActorLocation()-Origin;
	const FVector Future=MonsterSpellAim::PredictTargetPosition(Owner,Pawn,Owner->GroundSlamImpactTime,450.f,1.f);
	const float Outward=FMath::Max(0.f,float((Future-Pawn->GetActorLocation())|Delta.GetSafeNormal2D()));
	return FMath::Clamp(float(Delta.Size2D())+Outward+20.f-(105.f+Owner->GroundSlamOuterRadius),0.f,Outward);
}

bool AChainWatcherMonster::SelectAttackFor(APawn* Candidate, EChainWatcherAttackKind& OutKind) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	const double Now = ServerClock();
	if (Now < NextAnyAttackAt) return false;

	const FVector Delta = Candidate->GetActorLocation() - GetActorLocation();
	const float Dist2D = Delta.Size2D();
	const float AbsDZ = FMath::Abs(Delta.Z);

	// 1) Close-range melee duo: alternate organically between fast LanternWhipSweep (CD 2.6s) & heavy GroundSlamAOE (CD 6.8s)!
	if (AbsDZ <= GetMonsterVerticalTolerance())
	{
		const bool bIceWallInRange = (IceWallCombat::BlockingWall(this, Candidate, GroundSlamTriggerRange) != nullptr);
		const AVillageDefenseSection* BlockingBarricade = VillageDefenseCombat::Blocking(this, Candidate);
		const float BarricadeDist2D = BlockingBarricade
			? FVector::Dist2D(VillageDefenseCombat::Aim(BlockingBarricade, GetActorLocation()), GetActorLocation())
			: FLT_MAX;
		const bool bBarricadeInWhip = (BlockingBarricade && BarricadeDist2D <= LanternWhipTriggerRange);
		const bool bBarricadeInSlam = (BlockingBarricade && BarricadeDist2D <= GroundSlamTriggerRange);

		const bool bWhipReady = (Now >= NextLanternWhipAt)
			&& ((Dist2D <= LanternWhipTriggerRange && AbsDZ <= 175.f)
				|| (IceWallCombat::BlockingWall(this, Candidate, LanternWhipTriggerRange) != nullptr)
				|| bBarricadeInWhip);

		const bool bSlamReady = (AttackGroundSlamClip != nullptr)
			&& (Now >= NextGroundSlamAt)
			&& ((Dist2D <= GroundSlamTriggerRange && AbsDZ <= 185.f && ChainWatcherSlamLead(this,Candidate) <= 130.f) || bIceWallInRange || bBarricadeInSlam);

		if (bSlamReady && (!bWhipReady || bPreferGroundSlamNext || Dist2D > LanternWhipTriggerRange))
		{
			OutKind = EChainWatcherAttackKind::GroundSlamAOE;
			return true;
		}
		if (bWhipReady)
		{
			OutKind = EChainWatcherAttackKind::LanternWhipSweep;
			return true;
		}
	}

	// 2) Mid-to-long-range ranged attack (or close-range fallback while melee attacks are on CD): Reused Treant Giant Eyeball Void Laser!
	if (CanCastEyeLaser(Candidate, Now))
	{
		OutKind = EChainWatcherAttackKind::EyeballLaser;
		return true;
	}
	return false;
}

bool AChainWatcherMonster::CanMonsterAttack(APawn* Candidate) const
{
	EChainWatcherAttackKind Dummy = EChainWatcherAttackKind::LanternWhipSweep;
	return SelectAttackFor(Candidate, Dummy);
}

bool AChainWatcherMonster::TryStartMonsterAttack(APawn* Candidate)
{
	if (!HasAuthority()) return false;
	EChainWatcherAttackKind Chosen = EChainWatcherAttackKind::LanternWhipSweep;
	if (!SelectAttackFor(Candidate, Chosen)) return false;

	const double Now = ServerClock();
	if (Chosen == EChainWatcherAttackKind::EyeballLaser)
	{
		return StartEyeLaserServer(Candidate, Now);
	}

	TrackedTarget = Candidate;
	ActiveAttackKind = Chosen;
	MeleeHitActors.Reset();
	bGroundSlamImpacted = false;
	bSlamWarningBuilt = false;

	// Commit cooldown immediately on start to prevent interrupt-reset loops
	NextAnyAttackAt = Now + 0.65;
	if (Chosen == EChainWatcherAttackKind::GroundSlamAOE)
	{
		NextGroundSlamAt = Now + GroundSlamCooldown;
		bPreferGroundSlamNext = false;
	}
	else
	{
		NextLanternWhipAt = Now + LanternWhipCooldown;
		bPreferGroundSlamNext = true;
	}

	FaceMonsterCombatTarget(Candidate, 0.25f);

	ActionCue.Serial = uint8(ActionCue.Serial + 1);
	ActionCue.AttackKind = uint8(Chosen);
	ActionCue.SlamLeadCm = Chosen == EChainWatcherAttackKind::GroundSlamAOE &&
		!IceWallCombat::BlockingWall(this,Candidate,GroundSlamTriggerRange) && !VillageDefenseCombat::Blocking(this,Candidate) ? uint8(FMath::Clamp(FMath::RoundToInt(ChainWatcherSlamLead(this,Candidate)),0,130)) : 0;
	ActionCue.StartServerTime = Now;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}

	SetState(EChainWatcherState::Attack);
	ForceNetUpdate();
	return true;
}

void AChainWatcherMonster::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
	if (!HasAuthority() || IsMonsterDead() || State == EChainWatcherState::Stagger || State == EChainWatcherState::Attack)
	{
		return;
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = bReturning ? PatrolWalkSpeed : (bMoving ? ChaseMoveSpeed : PatrolWalkSpeed);
	}
	if (!bMoving)
	{
		SetState(EChainWatcherState::Idle);
	}
	else if (bReturning)
	{
		SetState(EChainWatcherState::Returning);
	}
	else
	{
		SetState(EChainWatcherState::Chase);
	}
}

void AChainWatcherMonster::OnMonsterReachedHome()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	MeleeHitActors.Reset();
	bGroundSlamImpacted = false;
	if (LaserState.bActive)
	{
		StopEyeLaserServer(ServerClock(), true);
	}
	TrackedTarget.Reset();
	if (Health < MaxHealth)
	{
		Health = MaxHealth;
	}
	SetState(EChainWatcherState::Idle);
	ForceNetUpdate();
}

void AChainWatcherMonster::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	MeleeHitActors.Reset();
	bGroundSlamImpacted = false;
	HideSlamWarningRing();
	StopEyeLaserServer(ServerClock(), true);
	StaggerDuration = FMath::Clamp(Seconds, 0.2f, 4.0f);
	StateElapsed = 0.f;
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	// Note: UMonsterCombatComponent::InterruptOwnerAttack() invokes BeginReaction(Seconds) right after this hook;
	// do NOT call Combat->BeginReaction() here or HitReactions/AI->UpdateKnowledge() fires twice!
	SetState(EChainWatcherState::Stagger);
	ForceNetUpdate();
}

void AChainWatcherMonster::FinishMonsterHitReaction()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (State == EChainWatcherState::Stagger)
	{
		SetState(TrackedTarget.IsValid() ? EChainWatcherState::Chase : EChainWatcherState::Idle);
	}
}

void AChainWatcherMonster::CancelMonsterAttack()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (State == EChainWatcherState::Attack)
	{
		MeleeHitActors.Reset();
		bGroundSlamImpacted = false;
		HideSlamWarningRing();
		StopEyeLaserServer(ServerClock(), true);
		SetState(TrackedTarget.IsValid() ? EChainWatcherState::Chase : EChainWatcherState::Idle);
	}
}

void AChainWatcherMonster::FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds)
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterControlled() || DeltaSeconds <= 0.f) return;
	const FVector Delta = Candidate->GetActorLocation() - GetActorLocation();
	if (Delta.SizeSquared2D() < 16.f) return;
	const FRotator Current = GetActorRotation();
	const FRotator Desired(0.f, Delta.Rotation().Yaw, 0.f);
	SetActorRotation(FMath::RInterpConstantTo(Current, Desired, DeltaSeconds, 240.f));
}

void AChainWatcherMonster::SetState(EChainWatcherState NewState)
{
	if (State == NewState) return;
	const EChainWatcherState OldState = State;
	State = NewState;
	StateElapsed = 0.f;
	if (OldState == EChainWatcherState::Attack)
	{
		MeleeHitActors.Reset();
		bGroundSlamImpacted = false;
		HideSlamWarningRing();
		if (HasAuthority() && LaserState.bActive)
		{
			StopEyeLaserServer(ServerClock(), NewState != EChainWatcherState::Idle && NewState != EChainWatcherState::Chase);
		}
	}
	ApplyStatePresentation(false);
	ForceNetUpdate();
}

bool AChainWatcherMonster::SyncAttackCueFromRep()
{
	if (ActionCue.Serial == LastHandledCueSerial)
	{
		return false;
	}
	LastHandledCueSerial = ActionCue.Serial;
	ActiveAttackKind = static_cast<EChainWatcherAttackKind>(
		FMath::Clamp<uint8>(ActionCue.AttackKind, 0, uint8(EChainWatcherAttackKind::GroundSlamAOE)));
	bGroundSlamImpacted = false;
	bSlamWarningBuilt = false;
	if (ActiveAttackKind != EChainWatcherAttackKind::GroundSlamAOE)
	{
		HideSlamWarningRing();
	}
	return true;
}

UAnimSequence* AChainWatcherMonster::GetClipFor(EChainWatcherAttackKind Kind) const
{
	switch (Kind)
	{
	case EChainWatcherAttackKind::LanternWhipSweep: return AttackLanternWhipClip;
	case EChainWatcherAttackKind::EyeballLaser:     return AttackEyeBeamClip;
	case EChainWatcherAttackKind::GroundSlamAOE:    return AttackGroundSlamClip;
	default:                                        return AttackLanternWhipClip;
	}
}

float AChainWatcherMonster::GetDurationFor(EChainWatcherAttackKind Kind) const
{
	if (const UAnimSequence* Clip = GetClipFor(Kind))
	{
		const float Len = Clip->GetPlayLength();
		if (Len > 0.1f) return Len;
	}
	if (Kind == EChainWatcherAttackKind::EyeballLaser)
	{
		return EyeLaserChargeDuration + EyeLaserFireDuration + EyeLaserRecoverDuration;
	}
	if (Kind == EChainWatcherAttackKind::GroundSlamAOE)
	{
		return 2.30f;
	}
	return 1.60f;
}

void AChainWatcherMonster::OnRep_State()
{
	// Sync ActionCue first so same-bunch (State + ActionCue) replication never plays wrong attack clip/time!
	// Guard against out-of-order bunches where State=Attack arrives before a fresh ActionCue: ignore stale StartServerTime.
	const bool bCueUpdated = SyncAttackCueFromRep();
	if (State == EChainWatcherState::Attack && ActionCue.StartServerTime > 0.0)
	{
		const float LiveElapsed = FMath::Max(0.f, float(ServerClock() - ActionCue.StartServerTime));
		StateElapsed = (bCueUpdated || LiveElapsed <= GetDurationFor(ActiveAttackKind) + 0.15f) ? LiveElapsed : 0.f;
	}
	else
	{
		StateElapsed = 0.f;
	}
	ApplyVariantPresentationLocal();
	ApplyStatePresentation(true);
}

void AChainWatcherMonster::OnRep_ActionCue()
{
	if (!SyncAttackCueFromRep()) return;
	if (State == EChainWatcherState::Attack)
	{
		StateElapsed = (ActionCue.StartServerTime > 0.0)
			? FMath::Max(0.f, float(ServerClock() - ActionCue.StartServerTime))
			: 0.f;
		ApplyStatePresentation(true);
	}
}

void AChainWatcherMonster::EvaluateLanternWhipArc()
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	const FVector Origin = GetActorLocation();
	const FVector Forward2D = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Left2D(-Forward2D.Y, Forward2D.X, 0.f);
	const float CosLimit = FMath::Cos(FMath::DegreesToRadians(LanternWhipHalfArcDeg));
	const float RawDmg = MonsterDamageBalance::Limit(PhysicalAttack * LanternWhipDamageMultiplier, 110.f);

	// 1. Smash player IceWalls blocking the 6-lantern sweep
	APawn* PrimaryTarget = TrackedTarget.Get();
	if (AFPSIceWall* Wall = IceWallCombat::BlockingWall(this, PrimaryTarget, LanternWhipHitRange, 0.42f))
	{
		if (!MeleeHitActors.Contains(Wall))
		{
			MeleeHitActors.Add(Wall);
			IceWallCombat::ApplyMelee(this, PrimaryTarget, LanternWhipHitRange, RawDmg * 1.35f, 0.42f);
			if (State != EChainWatcherState::Attack || IsMonsterDead()) return;
		}
	}

	// 2. Smash VillageDefense barricades in sweep reach
	if (IsValid(PrimaryTarget))
	{
		if (AVillageDefenseSection* Barricade = VillageDefenseCombat::Blocking(this, PrimaryTarget))
		{
			const FVector Aim = VillageDefenseCombat::Aim(Barricade, Origin);
			if (!MeleeHitActors.Contains(Barricade) && FVector::Dist2D(Aim, Origin) <= LanternWhipHitRange)
			{
				MeleeHitActors.Add(Barricade);
				const FVector Dir2D = (Aim - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, Forward2D);
				FHitResult Hit(Barricade, Cast<UPrimitiveComponent>(Barricade->GetRootComponent()), Aim, -Dir2D);
				Hit.TraceStart = Origin + FVector(0.f, 0.f, 40.f);
				Hit.TraceEnd = Aim;
				UGameplayStatics::ApplyPointDamage(Barricade, RawDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
				if (State != EChainWatcherState::Attack || IsMonsterDead()) return;
			}
		}
	}

	// 3. Sweeping horizontal 156-deg centrifugal lantern flail arc against opponents
	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, Origin, LanternWhipHitRange + 45.f, Candidates);
	FCollisionQueryParams OccQuery(SCENE_QUERY_STAT(ChainWatcherLanternWhipOcc), false, this);

	for (APawn* Victim : Candidates)
	{
		if (!IsValid(Victim) || MeleeHitActors.Contains(Victim)) continue;
		const FVector ToVictim = Victim->GetActorLocation() - Origin;
		if (FMath::Abs(ToVictim.Z) > 175.f) continue;

		const float Dist2D = ToVictim.Size2D();
		float EffectiveWhipReach = LanternWhipHitRange;
		float EnvelopeGap = Dist2D;
		if (const auto* ContactSub = World->GetSubsystem<UEntityContactSubsystem>())
		{
			EffectiveWhipReach = ContactSub->ComputeEnvelopeAwareHitReach(this, Victim, LanternWhipHitRange, 160.f);
			EnvelopeGap = ContactSub->ComputeEnvelopeSurfaceGap(this, Victim);
		}
		if (Dist2D > EffectiveWhipReach) continue;

		const FVector Dir2D = ToVictim.GetSafeNormal2D(UE_SMALL_NUMBER, Forward2D);
		if (EnvelopeGap > 55.f && FVector::DotProduct(Forward2D, Dir2D) < CosLimit) continue;

		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(World, Origin + FVector(0.f, 0.f, 45.f), Victim->GetActorLocation() + FVector(0.f, 0.f, 45.f), OccQuery, BlockHit, this))
		{
			continue;
		}

		MeleeHitActors.Add(Victim);

		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector ContactPt = Victim->GetActorLocation() + FVector(0.f, 0.f, 42.f) - Dir2D * 20.f;
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -Dir2D);
		Hit.TraceStart = Origin + FVector(0.f, 0.f, 45.f);
		Hit.TraceEnd = ContactPt;

		const float WhipDmg = ApplyWatcherAttackCrit(Victim, RawDmg);
		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, WhipDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		// Synchronous parry can interrupt our attack mid-loop — abort cleanly!
		if (State != EChainWatcherState::Attack || IsMonsterDead()) return;

		const bool bConnected = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (IsValid(Victim) && bConnected)
		{
			if (LanternWhipKnockbackSpeed > 1.f)
			{
				if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
				{
					// Combine radial push + right-to-left tangential flail sweep momentum for heavy centrifugal feel!
					const FVector LaunchDir = (Dir2D * 0.78f + Left2D * 0.35f).GetSafeNormal2D(UE_SMALL_NUMBER, Dir2D);
					VictimChar->LaunchCharacter(LaunchDir * LanternWhipKnockbackSpeed + FVector(0.f, 0.f, LanternWhipKnockbackLift), false, false);
				}
			}
			// Lantern Whip Curse: 5.0s Slow (40%) via authoritative CombatStatusFormula (replicates to clients & HUD automatically)
			if (LanternWhipSlowSeconds > 0.05f && LanternWhipSlowPercent > 0.01f)
			{
				if (UCombatStatusFormula* Status = UCombatStatusFormula::GetOrAdd(Victim))
				{
					Status->AddSlow(LanternWhipSlowSeconds, LanternWhipSlowPercent);
				}
			}
		}
	}
}

void AChainWatcherMonster::ApplyLocalWhipImpactTremor(float CurTime, float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (!World || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || DeltaSeconds <= 0.f) return;

	const float TremorStart = FMath::Max(0.f, LanternWhipHitStart - 0.02f);
	const float TremorEnd = LanternWhipHitEnd + 0.02f;
	if (CurTime < TremorStart || CurTime > TremorEnd) return;

	const float Frac = FMath::Clamp((CurTime - TremorStart) / FMath::Max(0.05f, TremorEnd - TremorStart), 0.f, 1.f);
	const float Env = FMath::Sin(Frac * PI);
	const FVector Origin = GetActorLocation();
	const float DtScale = FMath::Min(DeltaSeconds * 60.f, 1.5f);

	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* PC = It->Get();
		if (!PC || !PC->IsLocalController() || !PC->GetPawn()) continue;

		const float Dist = float(FVector::Distance(PC->GetPawn()->GetActorLocation(), Origin));
		if (Dist > 780.f) continue;

		const float Proximity = FMath::Square(1.f - FMath::Clamp(Dist / 780.f, 0.f, 1.f));
		const float Amp = Proximity * Env * 0.72f * DtScale;
		PC->AddPitchInput(FMath::Sin(CurTime * 68.f) * Amp * 0.24f);
		PC->AddYawInput(FMath::Cos(CurTime * 54.f + 0.5f) * Amp * 0.18f);
	}
}

void AChainWatcherMonster::ComputeGroundSlamEpicenter(FVector& OutOrigin, FVector& OutNormal) const
{
	const FVector Forward2D = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 145.f;
	const FVector SelfLoc = GetActorLocation();
	FVector ProbeXY = SelfLoc + Forward2D * (105.f + ActionCue.SlamLeadCm);
	OutOrigin = FVector(ProbeXY.X, ProbeXY.Y, SelfLoc.Z - HalfH);
	OutNormal = FVector::UpVector;

	if (UWorld* World = GetWorld())
	{
		// Clamp slam epicenter to the monster's side of any solid wall/pillar/IceWall so shockwave cannot originate behind cover!
		{
			FCollisionQueryParams WallQ(SCENE_QUERY_STAT(ChainWatcherGroundSlamWall), false, this);
			FHitResult WallHit;
			if (MagicOcclusion::TraceBlocker(World, SelfLoc + FVector(0.f, 0.f, 50.f), ProbeXY + FVector(0.f, 0.f, 50.f), WallQ, WallHit, this))
			{
				ProbeXY = WallHit.ImpactPoint - Forward2D * 20.f;
				OutOrigin = FVector(ProbeXY.X, ProbeXY.Y, SelfLoc.Z - HalfH);
			}
		}

		FHitResult Hit;
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(ChainWatcherGroundSlamFloor), false, this);
		if (World->LineTraceSingleByObjectType(Hit, ProbeXY + FVector(0.f, 0.f, 80.f), ProbeXY - FVector(0.f, 0.f, HalfH + 140.f), Objects, Query)
			&& Hit.ImpactNormal.Z > 0.35f)
		{
			OutOrigin = Hit.ImpactPoint;
			OutNormal = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		}
	}
}

void AChainWatcherMonster::EvaluateGroundSlamAOE()
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	FVector SlamOrigin = FVector::ZeroVector;
	FVector SlamNormal = FVector::UpVector;
	ComputeGroundSlamEpicenter(SlamOrigin, SlamNormal);

	const float InnerDmg = MonsterDamageBalance::Limit(PhysicalAttack * GroundSlamInnerDamageMultiplier, 130.f);
	const float OuterDmg = MonsterDamageBalance::Limit(PhysicalAttack * GroundSlamOuterDamageMultiplier, 95.f);

	// 1) Broadcast shockwave / debris / bass impact / grass wave VFX to all relevant clients immediately
	MulticastGroundSlamImpactFX(SlamOrigin, SlamNormal, GroundSlamOuterRadius);

	// 2) 360-degree tiered shockwave AOE against all hostile opponents BEFORE breaking blocking IceWalls (ZERO friendly fire, cover occluded!)
	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, SlamOrigin, GroundSlamOuterRadius + 45.f, Candidates);
	FCollisionQueryParams OccQuery(SCENE_QUERY_STAT(ChainWatcherGroundSlamOcc), false, this);
	for (APawn* Opp : Candidates)
	{
		if (!IsValid(Opp)) continue;
		OccQuery.AddIgnoredActor(Opp);
		if (const APawn* OppBody = MonsterTargeting::ContactBody(Opp); OppBody && OppBody != Opp)
		{
			OccQuery.AddIgnoredActor(OppBody);
		}
	}

	for (APawn* Victim : Candidates)
	{
		if (!IsValid(Victim) || MeleeHitActors.Contains(Victim)) continue;
		const FVector ToVictim = Victim->GetActorLocation() - SlamOrigin;
		if (FMath::Abs(ToVictim.Z) > 195.f) continue;

		const float Dist2D = ToVictim.Size2D();
		if (Dist2D > GroundSlamOuterRadius) continue;

		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(World, SlamOrigin + FVector(0.f, 0.f, 50.f), Victim->GetActorLocation() + FVector(0.f, 0.f, 45.f), OccQuery, BlockHit, this))
		{
			continue;
		}

		MeleeHitActors.Add(Victim);
		const bool bInnerCore = (Dist2D <= GroundSlamInnerRadius);
		const float RawDmg = bInnerCore ? InnerDmg : OuterDmg;
		const FVector Dir2D = ToVictim.GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector().GetSafeNormal2D());

		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector ContactPt = Victim->GetActorLocation() + FVector(0.f, 0.f, 35.f) - Dir2D * 18.f;
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -Dir2D);
		Hit.TraceStart = SlamOrigin + FVector(0.f, 0.f, 45.f);
		Hit.TraceEnd = ContactPt;

		const float SlamDmg = ApplyWatcherAttackCrit(Victim, RawDmg);
		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, SlamDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		// Synchronous parry / reflect can interrupt mid-loop — abort safely!
		if (State != EChainWatcherState::Attack || IsMonsterDead()) return;

		const bool bConnected = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (IsValid(Victim) && bConnected)
		{
			if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
			{
				const float KbSpd  = bInnerCore ? GroundSlamInnerKnockbackSpeed : GroundSlamOuterKnockbackSpeed;
				const float KbLift = bInnerCore ? GroundSlamInnerKnockbackLift  : GroundSlamOuterKnockbackLift;
				VictimChar->LaunchCharacter(Dir2D * KbSpd + FVector(0.f, 0.f, KbLift), false, false);
			}
			const float StunSec = bInnerCore ? GroundSlamInnerStunSeconds : GroundSlamOuterStunSeconds;
			if (StunSec > 0.05f)
			{
				if (UCombatStatusFormula* Status = UCombatStatusFormula::GetOrAdd(Victim))
				{
					Status->AddStun(StunSec);
				}
			}
		}
	}

	// 3) Smash blocking IceWalls & VillageDefense barricades within shockwave reach (after player occlusion check!)
	APawn* PrimaryTarget = TrackedTarget.Get();
	if (AFPSIceWall* Wall = IceWallCombat::BlockingWall(this, PrimaryTarget, GroundSlamOuterRadius, 0.25f))
	{
		if (!MeleeHitActors.Contains(Wall))
		{
			MeleeHitActors.Add(Wall);
			IceWallCombat::ApplyMelee(this, PrimaryTarget, GroundSlamOuterRadius, InnerDmg * 1.45f, 0.25f);
			if (State != EChainWatcherState::Attack || IsMonsterDead()) return;
		}
	}
	if (IsValid(PrimaryTarget))
	{
		if (AVillageDefenseSection* Barricade = VillageDefenseCombat::Blocking(this, PrimaryTarget))
		{
			const FVector Aim = VillageDefenseCombat::Aim(Barricade, SlamOrigin);
			if (!MeleeHitActors.Contains(Barricade) && FVector::Dist2D(Aim, SlamOrigin) <= GroundSlamOuterRadius)
			{
				MeleeHitActors.Add(Barricade);
				const FVector Dir2D = (Aim - SlamOrigin).GetSafeNormal2D(UE_SMALL_NUMBER, GetActorForwardVector().GetSafeNormal2D());
				FHitResult Hit(Barricade, Cast<UPrimitiveComponent>(Barricade->GetRootComponent()), Aim, -Dir2D);
				Hit.TraceStart = SlamOrigin + FVector(0.f, 0.f, 45.f);
				Hit.TraceEnd = Aim;
				UGameplayStatics::ApplyPointDamage(Barricade, InnerDmg * 1.25f, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
				if (State != EChainWatcherState::Attack || IsMonsterDead()) return;
			}
		}
	}
}

void AChainWatcherMonster::UpdateGroundSlamWarningLocal(float CurTime)
{
	if (GetNetMode() == NM_DedicatedServer || !SlamWarningRing || !SlamWarningRingMaterial) return;

	if (CurTime >= GroundSlamImpactTime)
	{
		HideSlamWarningRing();
		return;
	}

	FVector SlamOrigin = FVector::ZeroVector;
	FVector SlamNormal = FVector::UpVector;
	ComputeGroundSlamEpicenter(SlamOrigin, SlamNormal);

	// Build warning ring once at start, and update only during tracking window if shifted > 55cm (zero per-frame rebuild hitch!)
	const bool bAllowRebuild = !bSlamWarningBuilt
		|| FVector::DistSquared2D(LastSlamWarningLoc, SlamOrigin) > FMath::Square(CurTime <= GroundSlamTrackUntil ? 55.f : 4.f);
	if (bAllowRebuild)
	{
		bSlamWarningBuilt = true;
		LastSlamWarningLoc = SlamOrigin;
		ADemolisherBombProjectile::BuildGroundWarningSurface(
			GetWorld(), this, SlamOrigin, SlamNormal, false, GroundSlamOuterRadius, SlamWarningRing);
	}
	if (SlamWarningRing->IsVisible())
	{
		const float Progress = FMath::Clamp(CurTime / FMath::Max(0.1f, GroundSlamImpactTime), 0.f, 1.f);
		const float Urgency = FMath::Lerp(0.62f, 1.0f, Progress);
		ADemolisherBombProjectile::UpdateGroundWarningMaterial(SlamWarningRing, Progress, Urgency, GroundSlamOuterRadius);
	}
}

void AChainWatcherMonster::HideSlamWarningRing()
{
	bSlamWarningBuilt = false;
	if (SlamWarningRing)
	{
		SlamWarningRing->SetVisibility(false);
	}
}

void AChainWatcherMonster::MulticastGroundSlamImpactFX_Implementation(
	FVector_NetQuantize SlamOrigin,
	FVector_NetQuantizeNormal SlamNormal,
	float RadiusCM)
{
	if (IsChainWatcherDedicatedServerRuntime(this) || !GetWorld()) return;

	HideSlamWarningRing();
	const FVector Origin(SlamOrigin);
	const FVector Normal = FVector(SlamNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

	if (GroundSlamImpactSound)
	{
		UGameplayStatics::PlaySoundAtLocation(
			this, GroundSlamImpactSound, Origin, 1.08f, FMath::FRandRange(0.96f, 1.04f), 0.f, GroundSlamAttenuation, GroundSlamConcurrency);
	}

	// Reused purple-tinted shockwave rings + 3D raised violet crest + purple-ash dust + crater cracks + slate rubble (+0.00 MB VRAM!)
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (AChainWatcherSlamVFX* VFX = GetWorld()->SpawnActor<AChainWatcherSlamVFX>(Origin, FRotator::ZeroRotator, SP))
	{
		VFX->LaunchPurpleSlam(Origin, Normal, RadiusCM, /*ShakeScale=*/1.18f);
	}

	// Live foliage blast wave rippling through grass around the crater!
	if (UGrassDeformSubsystem* Grass = GetWorld()->GetSubsystem<UGrassDeformSubsystem>())
	{
		Grass->AddImpulse(Origin, RadiusCM * 1.20f, 1.0f, 1400.f);
	}
}

void AChainWatcherMonster::StepActiveAttack(float PrevTime, float CurTime, float DeltaSeconds)
{
	if (ActiveAttackKind == EChainWatcherAttackKind::EyeballLaser)
	{
		if (HasAuthority())
		{
			TickEyeLaserServer(DeltaSeconds);
			if (State != EChainWatcherState::Attack || IsMonsterDead()) return;
		}
		if (GetNetMode() != NM_DedicatedServer)
		{
			if (UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance())
			{
				const float SyncTime = (LaserState.bActive && LaserState.StartServerTime > 0.0)
					? FMath::Max(0.f, float(ServerClock() - LaserState.StartServerTime))
					: CurTime;
				Anim->SetCombatTime(SyncTime);
				if (LaserState.bActive && !FVector(LaserState.AimDir).IsNearlyZero())
				{
					Anim->SetGazeTargetWorld(true, GetMagicEyeLocation() + FVector(LaserState.AimDir).GetSafeNormal() * 600.f);
				}
				else if (APawn* LookPawn = TrackedTarget.Get(); IsValid(LookPawn))
				{
					Anim->SetGazeTargetWorld(true, LookPawn->GetPawnViewLocation());
				}
			}
		}
		return;
	}

	// ── Attack 3: Overhead Ground Slam AOE ───────────────────────────────
	if (ActiveAttackKind == EChainWatcherAttackKind::GroundSlamAOE)
	{
		// Track target during overhead raise (0..0.72s); lock facing during apex hang (0.72..1.07s) so players can dodge!
		if (HasAuthority() && CurTime <= GroundSlamTrackUntil && TrackedTarget.IsValid())
		{
			FaceMonsterCombatTarget(TrackedTarget.Get(), DeltaSeconds);
		}

		if (HasAuthority() && !bGroundSlamImpacted && CurTime >= GroundSlamImpactTime)
		{
			bGroundSlamImpacted = true;
			EvaluateGroundSlamAOE();
			if (State != EChainWatcherState::Attack || IsMonsterDead()) return;
		}

		if (GetNetMode() != NM_DedicatedServer)
		{
			UpdateGroundSlamWarningLocal(CurTime);
			if (UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance())
			{
				Anim->SetCombatTime(CurTime);
				if (APawn* LookPawn = TrackedTarget.Get(); IsValid(LookPawn))
				{
					Anim->SetGazeTargetWorld(true, LookPawn->GetPawnViewLocation());
				}
			}
		}

		if (HasAuthority() && CurTime >= GetDurationFor(ActiveAttackKind))
		{
			MeleeHitActors.Reset();
			bGroundSlamImpacted = false;
			HideSlamWarningRing();
			SetState(TrackedTarget.IsValid() ? EChainWatcherState::Chase : EChainWatcherState::Idle);
		}
		return;
	}

	// Attack 1: Track target smoothly during windup telegraph only; lock facing at release so players can dodge/parry!
	if (HasAuthority() && CurTime <= LanternWhipTrackUntil && TrackedTarget.IsValid())
	{
		FaceMonsterCombatTarget(TrackedTarget.Get(), DeltaSeconds);
	}

	if (HasAuthority() && ActiveAttackKind == EChainWatcherAttackKind::LanternWhipSweep)
	{
		MonsterMeleeSpacing::Beat(this, TrackedTarget.Get(), PrevTime, CurTime, LanternWhipHitStart, MonsterMeleeSpacing::EStep::Weapon, 0.f, LanternWhipHitRange-30.f);
		if (CurTime >= LanternWhipHitStart && PrevTime <= LanternWhipHitEnd)
		{
			EvaluateLanternWhipArc();
			if (State != EChainWatcherState::Attack || IsMonsterDead()) return;
		}
	}

	if (GetNetMode() != NM_DedicatedServer)
	{
		if (ActiveAttackKind == EChainWatcherAttackKind::LanternWhipSweep)
		{
			ApplyLocalWhipImpactTremor(CurTime, DeltaSeconds);
		}
		if (UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance())
		{
			Anim->SetCombatTime(CurTime);
			if (APawn* LookPawn = TrackedTarget.Get(); IsValid(LookPawn))
			{
				Anim->SetGazeTargetWorld(true, LookPawn->GetPawnViewLocation());
			}
		}
	}

	if (HasAuthority() && CurTime >= GetDurationFor(ActiveAttackKind))
	{
		MeleeHitActors.Reset();
		SetState(TrackedTarget.IsValid() ? EChainWatcherState::Chase : EChainWatcherState::Idle);
	}
}

void AChainWatcherMonster::ApplyStatePresentation(bool bForce)
{
	if (State != EChainWatcherState::Attack)
	{
		HideSlamWarningRing();
	}
	if (State == EChainWatcherState::Dead)
	{
		StartDeathPresentation();
		return;
	}
	if (GetNetMode() == NM_DedicatedServer) return;

	UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance();
	if (!Anim) return;

	switch (State)
	{
	case EChainWatcherState::Idle:
		if (bForce || Anim->GetAnimState() != EChainWatcherAnimState::Idle)
		{
			Anim->TransitionToState(EChainWatcherAnimState::Idle, IdleClip, 0.22f);
		}
		break;

	case EChainWatcherState::Returning:
		if (bForce || Anim->GetAnimState() != EChainWatcherAnimState::Walk)
		{
			Anim->TransitionToState(EChainWatcherAnimState::Walk, WalkClip, 0.20f);
		}
		break;

	case EChainWatcherState::Chase:
		if (bForce || (Anim->GetAnimState() != EChainWatcherAnimState::Chase && Anim->GetAnimState() != EChainWatcherAnimState::Walk))
		{
			Anim->TransitionToState(EChainWatcherAnimState::Chase, ChaseClip ? ChaseClip : WalkClip, 0.18f);
		}
		break;

	case EChainWatcherState::Stagger:
		Anim->TransitionToState(EChainWatcherAnimState::Stagger, HitClip, 0.08f);
		break;

	case EChainWatcherState::Attack:
	{
		UAnimSequence* AtkClip = GetClipFor(ActiveAttackKind);
		const float StartSec = AtkClip
			? FMath::Clamp(StateElapsed, 0.f, FMath::Max(0.f, AtkClip->GetPlayLength() - 0.02f))
			: 0.f;
		Anim->TransitionToState(EChainWatcherAnimState::CustomAttack, AtkClip, 0.12f, StartSec);
		Anim->SetCombatTime(StartSec);
		break;
	}

	case EChainWatcherState::Dead:
		break;
	}
}

bool AChainWatcherMonster::GetLocalViewerLocation(FVector& OutLocation) const
{
	const UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_DedicatedServer) return false;

#if WITH_EDITOR
	if (GChainWatcherQAForceLocalViewer)
	{
		OutLocation = GetActorLocation() + FVector(320.f, 0.f, 40.f);
		return true;
	}
#endif

	double BestDistSq = DBL_MAX;
	bool bFound = false;
	const FVector MyLoc = GetActorLocation();
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		if (!PC || !PC->IsLocalController()) continue;
		FVector ViewLoc;
		FRotator ViewRot;
		PC->GetPlayerViewPoint(ViewLoc, ViewRot);
		const double DSq = FVector::DistSquared(ViewLoc, MyLoc);
		if (DSq < BestDistSq)
		{
			BestDistSq = DSq;
			OutLocation = ViewLoc;
			bFound = true;
		}
	}
	return bFound;
}

void AChainWatcherMonster::UpdateLocomotionPresentation(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance();
	if (!Anim) return;

	const float RawSpeed2D = GetVelocity().Size2D();
	SmoothedSpeed2D = (DeltaSeconds > 0.f)
		? FMath::FInterpTo(SmoothedSpeed2D, RawSpeed2D, DeltaSeconds, 10.f)
		: RawSpeed2D;

	const float CurYaw = GetActorRotation().Yaw;
	const float YawRate = (bHasPrevYaw && DeltaSeconds > UE_SMALL_NUMBER)
		? FMath::FindDeltaAngleDegrees(PrevYawDeg, CurYaw) / DeltaSeconds
		: 0.f;
	PrevYawDeg = CurYaw;
	bHasPrevYaw = true;

	Anim->UpdateLocomotionMetrics(SmoothedSpeed2D, YawRate, State == EChainWatcherState::Chase, DeltaSeconds);

	// Drive giant eyeball tracking toward replicated combat target (100% multiplayer-safe, never uses GetFirstPlayerController!)
	if (APawn* LookPawn = TrackedTarget.Get(); IsValid(LookPawn))
	{
		Anim->SetGazeTargetWorld(true, LookPawn->GetPawnViewLocation());
	}
	else
	{
		Anim->SetGazeTargetWorld(false, FVector::ZeroVector);
	}
}

void AChainWatcherMonster::DisableLoinclothClothPermanently()
{
#if WITH_EDITOR
	if (GChainWatcherQASimulateV38ClothBug)
	{
		// Exact V3.8 legacy path: FreezeDeathRagdoll ONLY called RetireCorpseTicks()->SuspendClothingSimulation()
		// while ClothBlendWeight stayed 1.00 (ramped back up by UpdateClothSimulation during death)!
		return;
	}
#endif
	bWantsClothSimulation = false;
	if (USkeletalMeshComponent* BodyMesh = GetMesh())
	{
		// SuspendClothingSimulation() alone keeps the last standing Chaos Cloth buffer alive in CurrentSimulationData,
		// which on a 100x-scaled root_001 ragdoll blows the loincloth up / leaves it floating in mid-air!
		// Destroying cloth actors via SetAllowClothActors(false) + RecreateClothingActors() switches M_ChainWatcher_Loincloth
		// cleanly to 100% pure GPU skeletal skinning on the supine corpse (zero floating giant cloth, zero stale buffer!).
		BodyMesh->ClothBlendWeight = 0.f;
		if (!BodyMesh->IsClothingSimulationSuspended())
		{
			BodyMesh->SuspendClothingSimulation();
		}
		if (!BodyMesh->bDisableClothSimulation || BodyMesh->GetAllowClothActors())
		{
			BodyMesh->bDisableClothSimulation = true;
			BodyMesh->SetAllowClothActors(false);
			BodyMesh->ReleaseAllClothingResources();
			BodyMesh->RecreateClothingActors();
			BodyMesh->MarkRenderStateDirty();
		}
		if (BodyMesh->GetForcedLOD() != 0)
		{
			BodyMesh->SetForcedLOD(0);
		}
		BodyMesh->UpdateBounds();
	}
}

void AChainWatcherMonster::UpdateClothSimulation(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || !GetMesh()) return;

	// Dead corpses swap to cloth-free CorpseFollow mesh & Scheme C V2 ragdoll -> frozen snapshot;
	// live Chaos Cloth must NEVER run or resume on corpses!
	if (IsMonsterDead() || bCorpseVisualPrepared)
	{
#if WITH_EDITOR
		if (!GChainWatcherQASimulateV38ClothBug)
#endif
		{
			DisableLoinclothClothPermanently();
			return;
		}
	}

	// Frozen / Petrified statues: pause cloth in place so statues never flutter
	if (IsMonsterControlled())
	{
		if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
		{
			if (Status->IsFrozen() || Status->IsPetrified())
			{
				if (!GetMesh()->IsClothingSimulationSuspended()) GetMesh()->SuspendClothingSimulation();
				return;
			}
		}
	}

	// Multiplayer-safe local viewer distance hysteresis (20 m resume / 24 m suspend)
	FVector ViewerLoc = FVector::ZeroVector;
	if (!GetLocalViewerLocation(ViewerLoc))
	{
		bWantsClothSimulation = false;
	}
	else
	{
		const double DistSq = FVector::DistSquared(ViewerLoc, GetMesh()->GetComponentLocation());
		if (DistSq <= FMath::Square(2000.f)) bWantsClothSimulation = true;
		else if (DistSq >= FMath::Square(2400.f)) bWantsClothSimulation = false;
	}

	if (ClothResumeCooldown > 0.f)
	{
		ClothResumeCooldown = FMath::Max(0.f, ClothResumeCooldown - DeltaSeconds);
	}

	// Enforce LOD0 & disable URO while Chaos Cloth window is active so thigh capsules never step-tunnel cloth
	const bool bClothWindowActive = (bWantsClothSimulation || GetMesh()->ClothBlendWeight > 0.f);
	const int32 DesiredForcedLOD = bClothWindowActive ? 1 : 0;
	if (GetMesh()->GetForcedLOD() != DesiredForcedLOD)
	{
		GetMesh()->SetForcedLOD(DesiredForcedLOD);
	}
	if (GetMesh()->bEnableUpdateRateOptimizations == bClothWindowActive)
	{
		GetMesh()->bEnableUpdateRateOptimizations = !bClothWindowActive;
	}
	const EVisibilityBasedAnimTickOption DesiredAnimTick = bClothWindowActive
		? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
		: EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	if (GetMesh()->VisibilityBasedAnimTickOption != DesiredAnimTick)
	{
		GetMesh()->VisibilityBasedAnimTickOption = DesiredAnimTick;
	}
	const bool bClothLodReady = (GetMesh()->GetPredictedLODLevel() == 0);

	// Runtime bounds spike guard (290cm giant normal extent ≈ (125, 110, 155) cm; reset cleanly if > 380 cm)
	const FVector Extent = GetMesh()->Bounds.BoxExtent;
	if (GetMesh()->ClothBlendWeight > 0.01f &&
		(!FMath::IsFinite(Extent.X) || !FMath::IsFinite(Extent.Y) || !FMath::IsFinite(Extent.Z) ||
		 Extent.X > 380.f || Extent.Y > 380.f || Extent.Z > 380.f))
	{
		UE_LOG(LogTemp, Warning, TEXT("CHAINWATCHER_CLOTH_GUARD reset %s abnormal bounds=(%.1f,%.1f,%.1f) lod=%d"),
			*GetName(), Extent.X, Extent.Y, Extent.Z, GetMesh()->GetPredictedLODLevel());
		GetMesh()->ClothBlendWeight = 0.f;
		GetMesh()->ForceClothNextUpdateTeleportAndReset();
		if (!GetMesh()->IsClothingSimulationSuspended()) GetMesh()->SuspendClothingSimulation();
		ClothResumeCooldown = 0.25f;
		return;
	}

	const bool bAllowClothNow = bWantsClothSimulation && bClothLodReady && ClothResumeCooldown <= 0.f;
	if (bAllowClothNow && GetMesh()->IsClothingSimulationSuspended())
	{
		GetMesh()->ResumeClothingSimulation();
		GetMesh()->ForceClothNextUpdateTeleportAndReset();
	}

	if (!bClothLodReady)
	{
		GetMesh()->ClothBlendWeight = 0.f;
		if (!GetMesh()->IsClothingSimulationSuspended()) GetMesh()->SuspendClothingSimulation();
	}
	else
	{
		GetMesh()->ClothBlendWeight = FMath::FInterpConstantTo(
			GetMesh()->ClothBlendWeight, bAllowClothNow ? 1.f : 0.f, DeltaSeconds, 1.f / 0.35f);
		if (!bAllowClothNow && GetMesh()->ClothBlendWeight <= 0.001f && !GetMesh()->IsClothingSimulationSuspended())
		{
			GetMesh()->ClothBlendWeight = 0.f;
			GetMesh()->SuspendClothingSimulation();
		}
	}
}

void AChainWatcherMonster::UpdateLanternVisuals(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	if (State == EChainWatcherState::Dead)
	{
		if (CrystalCoreMID && FMath::Abs(LastCoreBoost - 0.14f) > 0.01f)
		{
			LastCoreBoost = 0.14f;
			CrystalCoreMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 0.14f);
		}
		if (EyeballMID && FMath::Abs(LastEyeGlow - 0.f) > 0.01f)
		{
			LastEyeGlow = 0.f;
			EyeballMID->SetScalarParameterValue(TEXT("EyeGlowIntensity"), 0.f);
		}
		if (LanternClusterLight && LanternClusterLight->IsVisible())
		{
			LastLightIntensity = 0.f;
			LanternClusterLight->SetIntensity(0.f);
			LanternClusterLight->SetVisibility(false);
		}
		return;
	}

	FVector ViewerLoc = FVector::ZeroVector;
	const bool bHasViewer = GetLocalViewerLocation(ViewerLoc);
	const bool bWithinDist = bHasViewer && (FVector::DistSquared(ViewerLoc, GetActorLocation()) <= FMath::Square(3600.f));
	if (!bWithinDist)
	{
		if (LanternClusterLight && LanternClusterLight->IsVisible())
		{
			LanternClusterLight->SetVisibility(false);
		}
		return;
	}
	if (LanternClusterLight && !LanternClusterLight->IsVisible())
	{
		LanternClusterLight->SetVisibility(true);
	}

	GlowPulseClock += DeltaSeconds;
	GlowUpdateAccum += DeltaSeconds;
	const float UpdatePeriod = (State == EChainWatcherState::Attack) ? 0.033f : 0.075f;
	if (GlowUpdateAccum < UpdatePeriod) return;
	GlowUpdateAccum = 0.f;

	float WhipSurge = 0.f;
	float EyeSurge = 0.f;
	if (State == EChainWatcherState::Attack)
	{
		if (ActiveAttackKind == EChainWatcherAttackKind::EyeballLaser || LaserState.bActive)
		{
			// 6 lanterns surge intensely while siphoning energy into the giant eyeball; eyeball flares massively during beam!
			WhipSurge = FMath::Max(LiveLaserChargeAlpha * 1.15f, LiveLaserFireAlpha * (0.85f + 0.35f * LiveLaserPulseBeat));
			EyeSurge  = FMath::Max(LiveLaserChargeAlpha * 2.20f, LiveLaserFireAlpha * (4.60f + 1.40f * LiveLaserPulseBeat));
		}
		else if (ActiveAttackKind == EChainWatcherAttackKind::GroundSlamAOE)
		{
			// 6 lanterns surge intensely while hoisted overhead (0.15..1.07s) -> explosive arcane flash at earth impact (1.07s)!
			const float RaiseCharge = FMath::Clamp((StateElapsed - 0.12f) / FMath::Max(0.1f, GroundSlamImpactTime - 0.12f), 0.f, 1.f);
			const float ImpactFlash = FMath::Exp(-FMath::Square((StateElapsed - GroundSlamImpactTime) / 0.16f));
			const float PostFade = (StateElapsed > GroundSlamImpactTime)
				? FMath::Clamp(1.f - (StateElapsed - GroundSlamImpactTime) / 0.55f, 0.f, 1.f)
				: RaiseCharge;
			WhipSurge = FMath::Max(PostFade * 1.15f, ImpactFlash * 2.10f);
			EyeSurge  = FMath::Max(PostFade * 0.85f, ImpactFlash * 1.65f);
		}
		else
		{
			// Fast punchy cyan arcane flare ramping through 0.34s coiled windup -> peaking across 0.38..0.66s explosive whip crack!
			const float RampIn  = FMath::Clamp((StateElapsed - 0.06f) / 0.30f, 0.f, 1.f);
			const float FadeOut = FMath::Clamp((0.92f - StateElapsed) / 0.28f, 0.f, 1.f);
			WhipSurge = FMath::SmoothStep(0.f, 1.f, RampIn * FadeOut);
			EyeSurge  = FMath::SmoothStep(0.f, 1.f, FMath::Clamp(StateElapsed / 0.26f, 0.f, 1.f) * FadeOut);
		}
	}

	const float CorePulse = 1.05f + 0.16f * FMath::Sin(GlowPulseClock * 2.4f) + WhipSurge * 2.05f;
	const float EyePulse  = (TrackedTarget.IsValid() ? 0.95f : 0.65f) + 0.12f * FMath::Sin(GlowPulseClock * 3.1f) + EyeSurge * 0.55f;
	const float LightInt  = 0.82f + 0.14f * FMath::Sin(GlowPulseClock * 2.4f) + WhipSurge * 1.48f;

	if (CrystalCoreMID && FMath::Abs(LastCoreBoost - CorePulse) > 0.01f)
	{
		LastCoreBoost = CorePulse;
		CrystalCoreMID->SetScalarParameterValue(TEXT("EmissiveBoost"), CorePulse);
	}
	if (EyeballMID && FMath::Abs(LastEyeGlow - EyePulse) > 0.01f)
	{
		LastEyeGlow = EyePulse;
		EyeballMID->SetScalarParameterValue(TEXT("EyeGlowIntensity"), EyePulse);
	}
	if (LanternClusterLight && FMath::Abs(LastLightIntensity - LightInt) > 0.01f)
	{
		LastLightIntensity = LightInt;
		LanternClusterLight->SetIntensity(LightInt);
	}
}

void AChainWatcherMonster::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (IsMonsterDead())
	{
		if (GetNetMode() != NM_DedicatedServer && !bDeathCorpseFrozen && GetMesh())
		{
			StateElapsed += DeltaSeconds;
			if (!bDeathRagdollActive && !GetMesh()->IsSimulatingPhysics())
			{
				UpdatePreRagdollDeathGrounding(DeltaSeconds);
				if (!bDeathRagdoll && !bDeathAnimRetired)
				{
					const float ClipLen = DeathClip ? DeathClip->GetPlayLength() : 1.85f;
					if (StateElapsed >= ClipLen + 0.12f)
					{
						if (UChainWatcherAnimInstance* CorpseAnim = GetWatcherAnimInstance())
						{
							if (DeathClip)
							{
								CorpseAnim->HoldClipAtTime(FMath::Max(0.f, ClipLen - 0.01f));
							}
						}
						GetMesh()->RefreshBoneTransforms();
						UpdatePreRagdollDeathGrounding(0.10f);
						GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
						GetMesh()->SetCollisionObjectType(ECC_Pawn);
						GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
						GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
						bDeathAnimRetired = true;
						bDeathCorpseFrozen = true;
						MonsterRagdollPhysics::RetireCorpseTicks(GetMesh());
						SetActorTickEnabled(false);
					}
				}
			}
			else if (bDeathRagdollActive && GetMesh()->IsSimulatingPhysics())
			{
				MonsterRagdollPhysics::AdvancePoweredDeathAnim(GetMesh(), DeathMuscleDecay, DeltaSeconds);
				MonsterRagdollPhysics::LimitHandoffSpeed(GetMesh(), DeathRagdollHandoff, DeltaSeconds);
				if (DeathMuscleDecay.bEnabled)
				{
					const bool bTorsoOnFloor = MonsterRagdollPhysics::IsTorsoGroundedForDecay(GetMesh(), TEXT("pelvis"), DeathMuscleDecay, 42.f);
					MonsterRagdollPhysics::UpdateMuscleDecay(GetMesh(), DeathMuscleDecay, DeltaSeconds, bTorsoOnFloor);
				}
			}
		}
		UpdateClothSimulation(DeltaSeconds);
		UpdateLaserPresentationLocal(DeltaSeconds);
		UpdateLanternVisuals(DeltaSeconds);
		return;
	}

	const bool bControlled = IsMonsterControlled();
	if (UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance())
	{
		bool bHardFrozen = false;
		if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
		{
			bHardFrozen = Status->IsFrozen() || Status->IsPetrified();
		}
		Anim->SetControlFrozen(bHardFrozen);
	}

	if (bControlled)
	{
		HideSlamWarningRing();
		if (HasAuthority())
		{
			if (LaserState.bActive)
			{
				StopEyeLaserServer(ServerClock(), true);
			}
			// Guard against any external Stun/Freeze/Petrify source leaving melee/slam stuck in Attack state
			if (State == EChainWatcherState::Attack)
			{
				MeleeHitActors.Reset();
				bGroundSlamImpacted = false;
				SetState(TrackedTarget.IsValid() ? EChainWatcherState::Chase : EChainWatcherState::Idle);
			}
		}
		UpdateClothSimulation(DeltaSeconds);
		UpdateLaserPresentationLocal(DeltaSeconds);
		UpdateLanternVisuals(DeltaSeconds);
		return;
	}

	const float PrevTime = StateElapsed;
	StateElapsed += DeltaSeconds;

	switch (State)
	{
	case EChainWatcherState::Idle:
	case EChainWatcherState::Chase:
	case EChainWatcherState::Returning:
		UpdateLocomotionPresentation(DeltaSeconds);
		break;

	case EChainWatcherState::Attack:
		StepActiveAttack(PrevTime, StateElapsed, DeltaSeconds);
		break;

	case EChainWatcherState::Stagger:
		if (HasAuthority() && StateElapsed >= StaggerDuration)
		{
			FinishMonsterHitReaction();
		}
		break;

	case EChainWatcherState::Dead:
		break;
	}

	UpdateClothSimulation(DeltaSeconds);
	UpdateLaserPresentationLocal(DeltaSeconds);
	UpdateLanternVisuals(DeltaSeconds);
}

float AChainWatcherMonster::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
	if (!HasAuthority() || IsMonsterDead() || Damage <= 0.f) return 0.f;

	if (UDevelopmentTuningSubsystem::ShouldOneHitKill(this, EventInstigator, Causer))
	{
		Damage = Health;
	}
	else
	{
		const UDamageType* DmgTypeObj = Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr;
		Damage = CombatFormulaRuntime::MitigateMonster(this, Damage, DmgTypeObj, Causer);
	}
	if (Damage <= 0.f) return 0.f;

	if (Event.IsOfType(FPointDamageEvent::ClassID))
	{
		const FPointDamageEvent& Pt = static_cast<const FPointDamageEvent&>(Event);
		if (!Pt.ShotDirection.IsNearlyZero()) IncomingHitDirection = Pt.ShotDirection.GetSafeNormal();
		IncomingHitBone = Pt.HitInfo.BoneName;
	}
	else if (Event.IsOfType(FRadialDamageEvent::ClassID))
	{
		const FRadialDamageEvent& Rad = static_cast<const FRadialDamageEvent&>(Event);
		const FVector Delta = GetActorLocation() - Rad.Origin;
		if (!Delta.IsNearlyZero()) IncomingHitDirection = Delta.GetSafeNormal();
		IncomingHitBone = Rad.ComponentHits.Num() > 0 ? Rad.ComponentHits[0].BoneName : NAME_None;
	}
	else if (IsValid(Causer))
	{
		const FVector Delta = GetActorLocation() - Causer->GetActorLocation();
		if (!Delta.IsNearlyZero()) IncomingHitDirection = Delta.GetSafeNormal();
		IncomingHitBone = NAME_None;
	}

	const float Before = Health;
	Health = FMath::Max(0.f, Health - Damage);
	const float Applied = Before - Health;
	Super::TakeDamage(Applied, Event, EventInstigator, Causer);

	if (Health > 0.f)
	{
		if (Combat)
		{
			APawn* AttackerPawn = EventInstigator ? EventInstigator->GetPawn().Get() : Cast<APawn>(Causer);
			Combat->ReceiveHit(Applied, AttackerPawn, MonsterToughness::FormOf(Event.DamageTypeClass));
		}
	}
	else
	{
		const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
		const FVector Hit2D = IncomingHitDirection.GetSafeNormal2D();
		const FVector BlendDir = (!Hit2D.IsNearlyZero() && FVector::DotProduct(BackDir, Hit2D) > -0.2f)
			? (BackDir * 0.72f + Hit2D * 0.28f).GetSafeNormal2D() : BackDir;
		ReplicatedDeathPushDir = BlendDir.IsNearlyZero() ? BackDir : BlendDir;
		ReplicatedDeathHitZone = static_cast<uint8>(MonsterRagdollPhysics::ClassifyHitZone(IncomingHitBone));

		TrackedTarget.Reset();
		StopEyeLaserServer(ServerClock(), true);
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
			AI->UpdateKnowledge();
		}
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->DisableMovement();
		}
		if (UCapsuleComponent* Cap = GetCapsuleComponent())
		{
			Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		if (GetMesh() && GetNetMode() == NM_DedicatedServer)
		{
			GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		SetState(EChainWatcherState::Dead);
		SetLifeSpan(CorpseSeconds);
		ForceNetUpdate();

		ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), EventInstigator, this);
		ColdSteelSkills::AwardKillByOwner(GetGameInstance(), EventInstigator, this, ExperienceReward);
		DropHorrificEyeballOnDeath(EventInstigator);
		OnDefeated.Broadcast(this, EventInstigator);
	}

	return Applied;
}

void AChainWatcherMonster::DropHorrificEyeballOnDeath(AController* EventInstigator)
{
	if (!HasAuthority() || !bDropsHorrificEyeballOnDeath) return;
	if (ActorHasTag(TEXT("DungeonSummonMinion")) || ActorHasTag(TEXT("ObeliskSummon")) || ActorHasTag(TEXT("Summoned")))
	{
		return;
	}
	if (ActorHasTag(TEXT("HorrificEyeballDropRolled")))
	{
		return;
	}
	Tags.AddUnique(TEXT("HorrificEyeballDropRolled"));

	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client) return;

	const FVector Origin = GetActorLocation();
	const float Angle = FMath::FRandRange(0.f, 360.f);
	const float OffsetDist = FMath::Clamp(GetSimpleCollisionRadius() * 0.85f, 44.f, 76.f);
	const FVector OffsetPos = Origin + FRotator(0.f, Angle, 0.f).Vector() * OffsetDist;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternWatcherEyeballDrop), false, this);
	Query.AddIgnoredActor(this);
	auto TraceDropFloor = [&](const FVector& XYOrigin, FVector& OutLanding) -> bool
	{
		FHitResult Hit;
		if (World->LineTraceSingleByObjectType(
				Hit,
				XYOrigin + FVector(0.f, 0.f, 120.f),
				XYOrigin - FVector(0.f, 0.f, 380.f),
				FCollisionObjectQueryParams(ECC_WorldStatic),
				Query) &&
			Hit.bBlockingHit && Hit.ImpactNormal.Z >= 0.50f)
		{
			OutLanding = Hit.ImpactPoint + FVector(0.f, 0.f, 18.f);
			return true;
		}
		return false;
	};

	FVector DropPos = Origin + FVector(0.f, 0.f, 18.f);
	if (!TraceDropFloor(OffsetPos, DropPos))
	{
		TraceDropFloor(Origin, DropPos);
	}
	const FRotator DropRot(0.f, Angle, 0.f);
	const bool bStandalone = (World->GetNetMode() == NM_Standalone);
	const AActor* MapAnchor = (EventInstigator && EventInstigator->GetPawn())
		? static_cast<const AActor*>(EventInstigator->GetPawn())
		: static_cast<const AActor*>(this);
	const FString MapName = bStandalone
		? UGameplayStatics::GetCurrentLevelName(World, true)
		: UDungeonRoomSubsystem::LogicalMap(MapAnchor);
	const FString VictimName = GetName();

	TWeakObjectPtr<UWorld> WeakWorld(World);
	World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateLambda(
		[WeakWorld, DropPos, DropRot, MapName, VictimName]()
		{
			UWorld* W = WeakWorld.Get();
			if (!W || W->GetNetMode() == NM_Client) return;
			UGameInstance* GI = W->GetGameInstance();
			UColdSteelStatusModel* Model = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr;
			if (!Model || !Model->ItemDefinitions().Contains(TEXT("horrific_eyeball"))) return;

			FColdSteelItem Drop = Model->CreateItem(TEXT("horrific_eyeball"), 1);
			Drop.Place = 2;
			Drop.Cell = -1;
			Drop.BackpackCell = -1;
			Drop.Container.Reset();
			Drop.HarvestWorldId.Invalidate();
			Drop.Map = MapName;
			Drop.Position = DropPos;
			Drop.WorldRotation = DropRot;

			bool bDropped = false;
			if (W->GetNetMode() == NM_Standalone)
			{
				Model->SyncRuntime();
				FColdSteelProfile ProfileState = Model->Snapshot();
				ProfileState.Items.Add(Drop);
				if (Model->CommitState(MoveTemp(ProfileState)))
				{
					FActorSpawnParameters SP;
					SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
					if (AColdSteelPickup* Pickup = W->SpawnActor<AColdSteelPickup>(Drop.Position, Drop.WorldRotation, SP))
					{
						Pickup->InitializeItem(Drop);
					}
					bDropped = true;
				}
			}
			else if (UColdSteelSharedInventorySubsystem* Shared = W->GetSubsystem<UColdSteelSharedInventorySubsystem>())
			{
				bDropped = Shared->AddWorldDrops({ Drop });
			}

			if (bDropped)
			{
				UE_LOG(LogTemp, Display, TEXT("[LanternWatcher] Guaranteed death drop: victim=%s item=horrific_eyeball x1 pos=(%.0f,%.0f,%.0f) map=%s mp=%d"),
					*VictimName, DropPos.X, DropPos.Y, DropPos.Z, *MapName, W->GetNetMode() != NM_Standalone ? 1 : 0);
			}
		}));
}

// ============================================================================
// Scheme C V2 Realistic Death Ragdoll & UHumanoidRagdollBudget
// ============================================================================

void AChainWatcherMonster::ReleaseDeathRagdollBudget()
{
	if (!bDeathRagdollBudgetOwned) return;
	bDeathRagdollBudgetOwned = false;
	if (UWorld* World = GetWorld())
	{
		if (UHumanoidRagdollBudget* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
		{
			Budget->Release(this);
		}
	}
}

int32 AChainWatcherMonster::SimulatedBodyCount() const
{
	if (!bDeathRagdollActive || bDeathCorpseFrozen || !GetMesh() || !GetMesh()->IsSimulatingPhysics())
	{
		return 0;
	}
	const UPhysicsAsset* PA = GetMesh()->GetPhysicsAsset();
	return PA ? PA->SkeletalBodySetups.Num() : 18;
}

bool AChainWatcherMonster::CanReleaseCorpseBudget() const
{
	if (!bDeathRagdollActive || bDeathCorpseFrozen || !GetMesh()) return false;
	FHitResult SupportHit;
	return MonsterRagdollPhysics::FindSupport(GetMesh(), SupportHit)
		&& MonsterRagdollPhysics::IsSettled(GetMesh(), 12.f, 0.35f);
}

void AChainWatcherMonster::FreezeForBudget()
{
	if (CanReleaseCorpseBudget())
	{
		DeathFreezeRetryCount = 99;
		FreezeDeathRagdoll();
	}
}

void AChainWatcherMonster::ComputeDeathMomentum(FVector& OutExtraLinear, FVector& OutAngular) const
{
	const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
	FVector PushDir = FVector(ReplicatedDeathPushDir).GetSafeNormal2D();
	if (PushDir.IsNearlyZero())
	{
		const FVector Hit2D = IncomingHitDirection.GetSafeNormal2D();
		PushDir = !Hit2D.IsNearlyZero() ? (BackDir * 0.72f + Hit2D * 0.28f).GetSafeNormal2D() : BackDir;
	}
	if (PushDir.IsNearlyZero()) PushDir = BackDir;

	float WallScale = 1.f;
	if (UWorld* World = GetWorld())
	{
		FHitResult WallHit;
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(ChainWatcherDeathWallGuard), false, this);
		const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 95.f);
		if (World->LineTraceSingleByObjectType(WallHit, Start, Start + PushDir * 150.f, Objects, Query))
		{
			WallScale = FMath::Clamp((WallHit.Distance - 40.f) / 110.f, 0.15f, 1.f);
		}
	}

	OutExtraLinear = PushDir * (FMath::Clamp(RagdollImpulseSpeed, 0.f, 260.f) * WallScale);
	OutAngular = FVector::CrossProduct(FVector::UpVector, PushDir) * (0.95f * WallScale);
}

bool AChainWatcherMonster::TraceWalkableDeathFloor(const FVector& Origin, float TraceUp, float TraceDown, FHitResult& OutHit) const
{
	UWorld* World = GetWorld();
	if (!World) return false;
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(ChainWatcherWalkableDeathFloor), false, this);
	TArray<FHitResult> Hits;
	const FVector Start = Origin + FVector(0.f, 0.f, TraceUp);
	const FVector End   = Origin - FVector(0.f, 0.f, TraceDown);
	if (!World->LineTraceMultiByObjectType(Hits, Start, End, Objects, Query)) return false;

	const double MaxAcceptableZ = Origin.Z + 45.0;
	for (const FHitResult& Hit : Hits)
	{
		if (!Hit.bBlockingHit || Hit.bStartPenetrating) continue;
		if (Hit.ImpactNormal.Z < 0.55f) continue;
		if (Hit.ImpactPoint.Z > MaxAcceptableZ) continue;
		if (const AActor* HitActor = Hit.GetActor(); HitActor && HitActor->IsA<APawn>()) continue;
		OutHit = Hit;
		return true;
	}
	return false;
}

bool AChainWatcherMonster::ComputeLowestDeathSurfaceZ(double& OutLowestSurfaceZ) const
{
	const USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) return false;
	// Calibrated directly against anatomical body bone-to-skin radii (excludes hanging lanterns so they never prop torso up!)
	struct FBoneClearance { const TCHAR* Name; float RadiusCm; };
	static const FBoneClearance CheckBones[] = {
		{TEXT("ball_l"),     1.8f},
		{TEXT("ball_r"),     1.8f},
		{TEXT("foot_l"),    10.5f},
		{TEXT("foot_r"),    10.5f},
		{TEXT("calf_l"),    12.0f},
		{TEXT("calf_r"),    12.0f},
		{TEXT("pelvis"),    21.0f},
		{TEXT("spine_03"),  24.0f},
		{TEXT("spine_05"),  24.0f},
		{TEXT("head"),      19.0f},
	};
	double Lowest = TNumericLimits<double>::Max();
	for (const FBoneClearance& Entry : CheckBones)
	{
		if (BodyMesh->GetBoneIndex(Entry.Name) != INDEX_NONE)
		{
			Lowest = FMath::Min(Lowest, BodyMesh->GetBoneLocation(Entry.Name).Z - double(Entry.RadiusCm));
		}
	}
	if (Lowest == TNumericLimits<double>::Max()) return false;
	OutLowestSurfaceZ = Lowest;
	return true;
}

float AChainWatcherMonster::UpdatePreRagdollDeathGrounding(float DeltaSeconds)
{
	USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh || !GetWorld() || BodyMesh->IsSimulatingPhysics() || DeltaSeconds <= 0.f) return 0.f;

	const FVector MeshLoc = BodyMesh->GetComponentLocation();
	const FVector PelvisLoc = BodyMesh->GetBoneIndex(TEXT("pelvis")) != INDEX_NONE
		? BodyMesh->GetBoneLocation(TEXT("pelvis"))
		: GetActorLocation();
	const FVector HeadLoc = BodyMesh->GetBoneIndex(TEXT("head")) != INDEX_NONE
		? BodyMesh->GetBoneLocation(TEXT("head"))
		: (BodyMesh->GetBoneIndex(TEXT("spine_05")) != INDEX_NONE ? BodyMesh->GetBoneLocation(TEXT("spine_05")) : PelvisLoc);
	FVector FeetLoc = MeshLoc;
	if (BodyMesh->GetBoneIndex(TEXT("foot_l")) != INDEX_NONE && BodyMesh->GetBoneIndex(TEXT("foot_r")) != INDEX_NONE)
	{
		FeetLoc = (BodyMesh->GetBoneLocation(TEXT("foot_l")) + BodyMesh->GetBoneLocation(TEXT("foot_r"))) * 0.5;
	}

	// Dual-region walkable floor probe (under actual falling pelvis + head/back AND feet) so falling backward down a slope
	// settles dead-flush on the real lower floor instead of hovering at the old standing elevation!
	FHitResult PelHit, HeadHit, FootHit;
	const bool bHasPel  = TraceWalkableDeathFloor(PelvisLoc, 95.f, 380.f, PelHit);
	const bool bHasHead = TraceWalkableDeathFloor(HeadLoc,   95.f, 380.f, HeadHit);
	const bool bHasFoot = TraceWalkableDeathFloor(FeetLoc,   95.f, 380.f, FootHit);

	const double InitFloorZ = bHasDeathGroundZ
		? double(DeathGroundZ)
		: (bHasPel ? PelHit.ImpactPoint.Z : MeshLoc.Z);

	double LocalDropFloorZ = InitFloorZ;
	double LocalGuardFloorZ = InitFloorZ;
	if (bHasPel && bHasHead)
	{
		LocalDropFloorZ  = FMath::Min(PelHit.ImpactPoint.Z, HeadHit.ImpactPoint.Z);
		LocalGuardFloorZ = FMath::Max(PelHit.ImpactPoint.Z, HeadHit.ImpactPoint.Z);
	}
	else if (bHasPel)
	{
		LocalDropFloorZ  = PelHit.ImpactPoint.Z;
		LocalGuardFloorZ = PelHit.ImpactPoint.Z;
	}
	else if (bHasHead)
	{
		LocalDropFloorZ  = HeadHit.ImpactPoint.Z;
		LocalGuardFloorZ = HeadHit.ImpactPoint.Z;
	}
	if (bHasFoot)
	{
		LocalGuardFloorZ = FMath::Max(LocalGuardFloorZ, FootHit.ImpactPoint.Z);
	}

	// Clamp downhill drop smoothly within reasonable terrain relief (never drop into an infinite abyss!)
	LocalDropFloorZ = FMath::Clamp(LocalDropFloorZ, InitFloorZ - 140.0, InitFloorZ + 65.0);
	const float ClipLen = DeathClip ? FMath::Max(0.5f, DeathClip->GetPlayLength()) : 1.85f;
	const float FallProgress = FMath::SmoothStep(0.32f, 0.78f, StateElapsed / ClipLen);
	const double AnchorFloorZ = FMath::Lerp(InitFloorZ, LocalDropFloorZ, double(FallProgress));
	const double TargetFloorZ = FMath::Max(AnchorFloorZ, FMath::Lerp(InitFloorZ, LocalGuardFloorZ, double(FallProgress)));

	// Gentle bounded corpse terrain slope tilt along feet -> head so supine corpse conforms cleanly on ramps!
	float DesiredSlopePitchDeg = 0.f;
	if (bHasHead && bHasFoot && FallProgress > 0.05f)
	{
		const double Run = FVector::Dist2D(HeadLoc, FeetLoc);
		if (Run > 65.0)
		{
			const double Rise = HeadHit.ImpactPoint.Z - FootHit.ImpactPoint.Z;
			DesiredSlopePitchDeg = FMath::Clamp(float(FMath::RadiansToDegrees(FMath::Atan2(Rise, Run))), -14.f, 14.f) * FallProgress;
		}
	}
	SmoothedDeathSlopePitchDeg = FMath::FInterpTo(SmoothedDeathSlopePitchDeg, DesiredSlopePitchDeg, DeltaSeconds, 7.5f);
	// Mesh Yaw is -90 relative to Actor (+X forward = mesh +Y; head lies backward along -ActorForward -> mesh Roll tilts head!)
	const FRotator CurRelRot = BodyMesh->GetRelativeRotation();
	if (FMath::Abs(CurRelRot.Roll - (-SmoothedDeathSlopePitchDeg)) > 0.1f)
	{
		BodyMesh->SetRelativeRotation(FRotator(CurRelRot.Pitch, CurRelRot.Yaw, -SmoothedDeathSlopePitchDeg));
	}

	float ShiftZ = 0.f;
	// 1) Settle smoothly down onto real underlying floor (handles both airborne death and falling backward down slopes!)
	const double MeshAboveAnchor = MeshLoc.Z - AnchorFloorZ;
	if (MeshAboveAnchor > 1.5)
	{
		const float Gravity = FMath::Abs(GetWorld()->GetGravityZ());
		DeathFallVelocityZ = FMath::Min(DeathFallVelocityZ + Gravity * DeltaSeconds, 950.f);
		const float DropStep = FMath::Min(float(MeshAboveAnchor), FMath::Max(160.f * DeltaSeconds, DeathFallVelocityZ * DeltaSeconds));
		ShiftZ = -DropStep;
	}
	else
	{
		DeathFallVelocityZ = 0.f;
		// Hard anti-sink clamp: never allow mesh origin to drift below underlying floor Z!
		if (MeshLoc.Z < AnchorFloorZ - 0.5)
		{
			ShiftZ = float(AnchorFloorZ - MeshLoc.Z);
		}
	}

	// 2) Uphill step/stair clearance guard: if any body bone clips below real underlying floor, lift smoothly upward!
	double LowestSurfaceZ = 0.0;
	if (ComputeLowestDeathSurfaceZ(LowestSurfaceZ))
	{
		const double PostLowestZ = LowestSurfaceZ + double(ShiftZ);
		const double PenDepth = TargetFloorZ - PostLowestZ;
		if (PenDepth > 0.8 && PenDepth < 65.0)
		{
			const float LiftStep = FMath::Min(float(PenDepth), FMath::Max(24.f, 260.f * DeltaSeconds));
			ShiftZ += LiftStep;
		}
	}

	if (FMath::Abs(ShiftZ) > 0.05f)
	{
		BodyMesh->AddWorldOffset(FVector(0.f, 0.f, ShiftZ), false, nullptr, ETeleportType::TeleportPhysics);
		BodyMesh->RefreshBoneTransforms();
	}
	return ShiftZ;
}

bool AChainWatcherMonster::UseCorpsePresentation()
{
	if (bCorpseVisualPrepared || GetNetMode() == NM_DedicatedServer || !GetMesh() || !CorpseVisualMesh)
	{
		return false;
	}
#if WITH_EDITOR
	if (GChainWatcherQASimulateV38ClothBug)
	{
		return false;
	}
#endif
	bCorpseVisualPrepared = true;
	bWantsClothSimulation = false;

	USkeletalMeshComponent* BodyMesh = GetMesh();
	FPoseSnapshot CapturedPose;
	MonsterRagdollPhysics::CapturePose(BodyMesh, CapturedPose);
	const FTransform SavedWorld = BodyMesh->GetComponentTransform();

	// Swap to 100% cloth-free CorpseFollow mesh (ZERO ClothingAssets, ZERO APEXClothVertexFactory,
	// matching WitchRebuilt / LanternHusk / CandleHusk gold standard!) so dead corpses can NEVER spike cloth!
	BodyMesh->ClothBlendWeight = 0.f;
	if (!BodyMesh->IsClothingSimulationSuspended())
	{
		BodyMesh->SuspendClothingSimulation();
	}
	BodyMesh->bDisableClothSimulation = true;
	BodyMesh->SetAllowClothActors(false);
	BodyMesh->ReleaseAllClothingResources();
	BodyMesh->SetSkeletalMesh(CorpseVisualMesh, false);
	BodyMesh->EmptyOverrideMaterials();
	BodyMesh->SetWorldTransform(SavedWorld, false, nullptr, ETeleportType::TeleportPhysics);
	BodyMesh->SetForcedLOD(0);
	BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
	BodyMesh->bPauseAnims = false;
	BodyMesh->MarkRenderStateDirty();

	if (UChainWatcherAnimInstance* CorpseAnim = GetWatcherAnimInstance())
	{
		if (IdleClip)  CorpseAnim->IdleClip  = IdleClip;
		if (WalkClip)  CorpseAnim->WalkClip  = WalkClip;
		if (ChaseClip) CorpseAnim->ChaseClip = ChaseClip;
		if (HitClip)   CorpseAnim->HitClip   = HitClip;
		if (DeathClip) CorpseAnim->DeathClip = DeathClip;
		if (AttackLanternWhipClip) CorpseAnim->AttackLanternWhipClip = AttackLanternWhipClip;
		if (AttackEyeBeamClip)     CorpseAnim->AttackEyeBeamClip     = AttackEyeBeamClip;
		if (AttackGroundSlamClip)  CorpseAnim->AttackGroundSlamClip  = AttackGroundSlamClip;
		if (CapturedPose.bIsValid)
		{
			CorpseAnim->HoldSnapshot(CapturedPose);
			MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
		}
	}

	// Rebind ArcaneCore & Eyeball MIDs on the swapped corpse mesh so dimmed post-death emissive updates cleanly
	CrystalCoreMID = nullptr;
	EyeballMID = nullptr;
	LastCoreBoost = -1.f;
	LastEyeGlow = -1.f;
	const TArray<FName> SlotNames = BodyMesh->GetMaterialSlotNames();
	for (int32 I = 0; I < SlotNames.Num(); ++I)
	{
		const FString S = SlotNames[I].ToString();
		if (!CrystalCoreMID && S.Contains(TEXT("ArcaneCore")))
		{
			CrystalCoreMID = BodyMesh->CreateDynamicMaterialInstance(I);
		}
		else if (!EyeballMID && S.Contains(TEXT("Eyeball")))
		{
			EyeballMID = BodyMesh->CreateDynamicMaterialInstance(I);
		}
	}
	BodyMesh->UpdateBounds();
	return true;
}

void AChainWatcherMonster::StartDeathPresentation()
{
	if (bDeathPresentationStarted) return;
	bDeathPresentationStarted = true;
	bDeathAnimRetired = false;
	bDeathCorpseFrozen = false;
	StateElapsed = 0.f;
	DeathFallVelocityZ = 0.f;
	SmoothedDeathSlopePitchDeg = 0.f;
	DeathFreezeRetryCount = 0;

	if (LanternClusterLight)
	{
		LanternClusterLight->SetIntensity(0.f);
		LanternClusterLight->SetVisibility(false);
	}
	HideLaserVisualsLocal(false);
	HideSlamWarningRing();

	// Disable capsule collision on BOTH server and remote clients immediately so death ragdoll never collides with own capsule!
	if (UCapsuleComponent* Cap = GetCapsuleComponent())
	{
		Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}

	// Dedicated server runs ZERO corpse physics or animation
	if (GetNetMode() == NM_DedicatedServer)
	{
		SetActorTickEnabled(false);
		return;
	}

	// Swap immediately to 100% cloth-free CorpseFollow SkeletalMesh BEFORE grounding/ragdoll handoff
	// (with DisableLoinclothClothPermanently as defense-in-depth fallback) so Chaos Cloth can NEVER spike on death!
	UseCorpsePresentation();
	DisableLoinclothClothPermanently();
	if (USkeletalMeshComponent* BodyMesh = GetMesh())
	{
		BodyMesh->bEnableUpdateRateOptimizations = false;
		BodyMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	}

	// Record authoritative walkable floor Z directly under actor so A_ChainWatcher_Death (Z=0 baked floor) NEVER sinks underground!
	const float InitCapBottomZ = GetCapsuleComponent()
		? float(GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight())
		: float(GetActorLocation().Z);
	FHitResult GroundHit;
	const bool bFoundGround = TraceWalkableDeathFloor(GetActorLocation(), 85.f, 360.f, GroundHit);
	DeathGroundZ = bFoundGround ? float(GroundHit.ImpactPoint.Z) : InitCapBottomZ;
	bHasDeathGroundZ = true;

	if (USkeletalMeshComponent* BodyMesh = GetMesh())
	{
		BodyMesh->SetSimulatePhysics(false);
		BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		const FVector CurMeshLoc = BodyMesh->GetComponentLocation();
		if (FMath::Abs(CurMeshLoc.Z - DeathGroundZ) <= 32.f || CurMeshLoc.Z < DeathGroundZ)
		{
			BodyMesh->SetWorldLocation(FVector(CurMeshLoc.X, CurMeshLoc.Y, DeathGroundZ), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
	if (UChainWatcherAnimInstance* CorpseAnim = GetWatcherAnimInstance())
	{
		CorpseAnim->TransitionToState(EChainWatcherAnimState::Death, DeathClip, 0.08f);
	}

	if (!bDeathRagdoll || !GetWorld()) return;

	// If DeathClip has not been imported yet, engage realistic Scheme C V2 ragdoll immediately!
	if (!DeathClip)
	{
		ActiveDeathHandoffTime = 0.f;
		StartDeathRagdoll();
		return;
	}

	bool bImmediateAirborneRagdoll = false;
	if (const UCapsuleComponent* Cap = GetCapsuleComponent())
	{
		const float CapBottomZ = GetActorLocation().Z - Cap->GetScaledCapsuleHalfHeight();
		FHitResult FloorHit;
		const bool bFoundFloor = TraceWalkableDeathFloor(GetActorLocation(), 50.f, 320.f, FloorHit);
		if (!bFoundFloor || (CapBottomZ - FloorHit.ImpactPoint.Z) > 18.f)
		{
			bImmediateAirborneRagdoll = true;
		}
	}
	if (bImmediateAirborneRagdoll)
	{
		ActiveDeathHandoffTime = 0.f;
		StartDeathRagdoll();
		return;
	}

	float HandoffFrac = FMath::Clamp(DeathRagdollFraction, 0.22f, 0.78f);
	{
		FHitResult BackHit;
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(ChainWatcherDeathBackWall), false, this);
		const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 95.f);
		const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
		if (GetWorld()->LineTraceSingleByObjectType(BackHit, Start, Start + BackDir * 130.f, Objects, Query))
		{
			HandoffFrac = FMath::Lerp(0.24f, HandoffFrac, FMath::Clamp((BackHit.Distance - 35.f) / 95.f, 0.f, 1.f));
		}
	}

	ActiveDeathHandoffTime = DeathClip->GetPlayLength() * HandoffFrac;
	if (ActiveDeathHandoffTime > 0.01f)
	{
		GetWorld()->GetTimerManager().SetTimer(DeathRagdollTimer, this, &AChainWatcherMonster::StartDeathRagdoll, ActiveDeathHandoffTime, false);
	}
	else
	{
		StartDeathRagdoll();
	}
}

void AChainWatcherMonster::StartDeathRagdoll()
{
	if (State != EChainWatcherState::Dead || bDeathRagdollActive || GetNetMode() == NM_DedicatedServer) return;
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(DeathRagdollTimer);
	}

	USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh) return;
	const UPhysicsAsset* Physics = BodyMesh->GetPhysicsAsset();
	if (!Physics || Physics->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE || Physics->ConstraintSetup.IsEmpty())
	{
		UE_LOG(LogTemp, Error, TEXT("CHAINWATCHER_RAGDOLL_ASSET_MISSING %s: run PrepareChainWatcherPhysics"), *GetName());
		return;
	}

	if (UWorld* World = GetWorld())
	{
		if (UHumanoidRagdollBudget* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
		{
			if (!Budget->Acquire(this, Physics->SkeletalBodySetups.Num(), /*bCorpse=*/true))
			{
				return;
			}
			bDeathRagdollBudgetOwned = true;
		}
	}

	MonsterRagdollPhysics::PrepareMeshForRagdoll(BodyMesh);
	const float HandoffTime = ActiveDeathHandoffTime >= 0.f
		? ActiveDeathHandoffTime
		: (DeathClip ? DeathClip->GetPlayLength() * FMath::Clamp(DeathRagdollFraction, 0.22f, 0.78f) : 0.f);
	if (DeathClip && HandoffTime > 0.001f)
	{
		if (UChainWatcherAnimInstance* CorpseAnim = GetWatcherAnimInstance())
		{
			CorpseAnim->HoldClipAtTime(HandoffTime);
			MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
		}
	}
	BodyMesh->RefreshBoneTransforms();

	const FVector PelvisLoc = BodyMesh->GetBoneLocation(TEXT("pelvis"));
	FHitResult FloorHit;
	double LowestSurfaceZ = 0.0;
	if (TraceWalkableDeathFloor(PelvisLoc, 65.f, 320.f, FloorHit) && ComputeLowestDeathSurfaceZ(LowestSurfaceZ))
	{
		const double Gap = LowestSurfaceZ - FloorHit.ImpactPoint.Z;
		if (Gap < 1.0 && Gap > -110.0)
		{
			const float LiftZ = static_cast<float>(FMath::Clamp(1.0 - Gap, 0.0, 28.0));
			BodyMesh->AddWorldOffset(FVector(0.f, 0.f, LiftZ), false, nullptr, ETeleportType::TeleportPhysics);
			BodyMesh->RefreshBoneTransforms();
		}
		else if (HandoffTime > 0.001f && Gap > 5.0 && Gap < 48.0)
		{
			const float DropZ = static_cast<float>(FMath::Min(Gap - 1.5, 40.0));
			BodyMesh->AddWorldOffset(FVector(0.f, 0.f, -DropZ), false, nullptr, ETeleportType::TeleportPhysics);
			BodyMesh->RefreshBoneTransforms();
		}
	}

	FVector ExtraLinear = FVector::ZeroVector;
	FVector ExtraAngular = FVector::ZeroVector;
	ComputeDeathMomentum(ExtraLinear, ExtraAngular);

	FVector HandoffVel = ExtraLinear;
	if (DeathClip && HandoffTime > 0.01f && BodyMesh->GetSkeletalMeshAsset())
	{
		const FVector CurPel = BodyMesh->GetBoneLocation(TEXT("pelvis"));
		if (UChainWatcherAnimInstance* CorpseAnim = GetWatcherAnimInstance())
		{
			CorpseAnim->HoldClipAtTime(FMath::Max(0.f, HandoffTime - 1.f / 30.f));
			BodyMesh->TickAnimation(0.f, false);
			BodyMesh->RefreshBoneTransforms();
			const FVector PrevPel = BodyMesh->GetBoneLocation(TEXT("pelvis"));
			CorpseAnim->HoldClipAtTime(HandoffTime);
			BodyMesh->TickAnimation(0.f, false);
			BodyMesh->RefreshBoneTransforms();

			FVector ClipVel = ((CurPel - PrevPel) * 30.f).GetClampedToMaxSize(320.f);
			ClipVel.Z = FMath::Min(0.0, ClipVel.Z);
			FVector Horiz(ClipVel.X + ExtraLinear.X, ClipVel.Y + ExtraLinear.Y, 0.0);
			Horiz = Horiz.GetClampedToMaxSize(380.0);
			HandoffVel = FVector(Horiz.X, Horiz.Y, ClipVel.Z);
		}
	}

	const EMonsterRagdollHitZone HitZone = static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone);

	BodyMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	MonsterRagdollPhysics::PrepareMeshForRagdoll(BodyMesh);
	BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	BodyMesh->SetCollisionProfileName(TEXT("Ragdoll"));
	BodyMesh->SetCollisionObjectType(ECC_Pawn);
	BodyMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	BodyMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	BodyMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	BodyMesh->UpdateKinematicBonesToAnim(
		BodyMesh->GetComponentSpaceTransforms(),
		ETeleportType::TeleportPhysics,
		false,
		EAllowKinematicDeferral::DisallowDeferral);
	MonsterRagdollPhysics::AlignContainerRoot(BodyMesh, TEXT("pelvis"));

	// Runtime invariance guard: guarantee every anatomical Chaos joint's Pos1/Pos2 is in exact rigid-body centimetres
	// (immune to UE 5.8 100x scaled-root InitArticulated scale discrepancies across PIE/-game/SimWorld,
	// and syncing skipped-bone offsets like clavicle/lantern_grip_r to the exact live handoff pose),
	// strictly preserving all authored hinge axes (PriAxis/SecAxis) and angular limits!
	{
		const FName ContainerBone = MonsterRagdollPhysics::ContainerRoot(BodyMesh, TEXT("pelvis"));
		for (FConstraintInstance* Joint : BodyMesh->Constraints)
		{
			if (!Joint || Joint->ConstraintBone1 == ContainerBone || Joint->ConstraintBone2 == ContainerBone) continue;
			const FBodyInstance* ChildBI = BodyMesh->GetBodyInstance(Joint->ConstraintBone1);
			const FBodyInstance* ParentBI = BodyMesh->GetBodyInstance(Joint->ConstraintBone2);
			if (!ChildBI || !ParentBI || !ChildBI->IsValidBodyInstance() || !ParentBI->IsValidBodyInstance()) continue;

			FTransform ChildWorld = ChildBI->GetUnrealWorldTransform(false, true);
			FTransform ParentWorld = ParentBI->GetUnrealWorldTransform(false, true);
			ChildWorld.RemoveScaling();
			ParentWorld.RemoveScaling();
			const FVector LivePos2Cm = ParentWorld.InverseTransformPosition(ChildWorld.GetLocation());
			const FVector CurPos1 = Joint->GetRefFrame(EConstraintFrame::Frame1).GetLocation();
			const FVector CurPos2 = Joint->GetRefFrame(EConstraintFrame::Frame2).GetLocation();
			if (CurPos1.SizeSquared() > 1.0 || FVector::DistSquared(CurPos2, LivePos2Cm) > FMath::Square(2.5))
			{
				Joint->SetRefPosition(EConstraintFrame::Frame1, FVector::ZeroVector);
				Joint->SetRefPosition(EConstraintFrame::Frame2, LivePos2Cm);
			}
		}
	}

	{
		FMonsterRagdollTuningProfile Profile = MonsterRagdollPhysics::MakeHumanoidCorpseProfile(RagdollTotalMassKg, false);
		// Heavy 290 cm hunched giant: fast 0.24s tone decay + soft angular projection (0.08) so 185 kg gravity
		// uncurls the hunched spine & shoulders dead-flat onto floors/slopes without arching or push-up crutches!
		Profile.MuscleDecaySeconds = 0.24f;
		Profile.PassiveDampFadeStart = 0.34f;
		Profile.PassiveDampFadeEnd = 1.05f;
		Profile.CoreStiffness = 50.f;
		Profile.CoreDamping = 14.f;
		Profile.ProximalStiffness = 34.f;
		Profile.ProximalDamping = 11.f;
		Profile.DistalStiffness = 18.f;
		Profile.DistalDamping = 9.f;
		Profile.LinearProjectionAlpha = 0.30f;
		Profile.AngularProjectionAlpha = 0.08f;
		DeathMuscleDecay = FMonsterMuscleDecayState{};
		DeathMuscleDecay.HitZone = HitZone;
		MonsterRagdollPhysics::ApplyCorpsePhysicsTuning(BodyMesh, TEXT("pelvis"), Profile, DeathMuscleDecay);
		// Hanging iron lanterns must obey pure gravity immediately (zero spring holding cages in mid-air!)
		for (FConstraintInstance* Joint : BodyMesh->Constraints)
		{
			if (Joint && Joint->ConstraintBone1.ToString().StartsWith(TEXT("lantern_chain_")))
			{
				Joint->SetOrientationDriveSLERP(false);
				Joint->SetAngularVelocityDriveSLERP(true);
				Joint->SetAngularDriveParams(0.f, 3.5f, 0.f);
			}
		}
		if (DeathMuscleDecay.bEnabled)
		{
			MonsterRagdollPhysics::CaptureHandoffDriveTargets(BodyMesh, DeathMuscleDecay);
		}
	}

	BodyMesh->SetEnableGravity(true);
	MonsterRagdollPhysics::EnablePoweredRagdollDrive(BodyMesh, DeathMuscleDecay);
	BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
	BodyMesh->SetAllBodiesSimulatePhysics(true);
	BodyMesh->SetSimulatePhysics(true);
	BodyMesh->SetAllBodiesPhysicsBlendWeight(1.f);

	if (DeathMuscleDecay.bEnabled)
	{
		MonsterRagdollPhysics::CaptureHandoffDriveTargets(BodyMesh, DeathMuscleDecay);
		MonsterRagdollPhysics::BeginPerBoneHandoff(
			BodyMesh, TEXT("pelvis"), DeathClip, HandoffTime,
			HandoffVel, ExtraAngular, HitZone, DeathRagdollHandoff);
	}
	else
	{
		MonsterRagdollPhysics::BeginHandoff(BodyMesh, TEXT("pelvis"), HandoffVel, ExtraAngular, DeathRagdollHandoff);
	}

	bDeathRagdollActive = true;
	DeathFreezeRetryCount = 0;
	if (UWorld* World = GetWorld())
	{
		const float FirstFreezeCheck = DeathMuscleDecay.bEnabled ? 1.55f : 2.45f;
		World->GetTimerManager().SetTimer(DeathRagdollTimer, this, &AChainWatcherMonster::FreezeDeathRagdoll, FirstFreezeCheck, false);
	}
}

void AChainWatcherMonster::FreezeDeathRagdoll()
{
	if (State != EChainWatcherState::Dead || !bDeathRagdollActive || bDeathCorpseFrozen) return;
	USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh) return;

	if (DeathFreezeRetryCount < 14)
	{
		FHitResult SupportHit;
		const bool bHasSupport = MonsterRagdollPhysics::FindSupport(BodyMesh, SupportHit);
		const bool bSettled = MonsterRagdollPhysics::IsSettled(BodyMesh, 9.f, 0.28f);
		bool bTorsoRested = false;
		const FVector PelvisLoc = MonsterRagdollPhysics::BoneWorldTransform(BodyMesh, TEXT("pelvis")).GetLocation();
		const FVector Spine5Loc = MonsterRagdollPhysics::BoneWorldTransform(BodyMesh, TEXT("spine_05")).GetLocation();
		FHitResult PelFloor, SpineFloor;
		const bool bPelOk = TraceWalkableDeathFloor(PelvisLoc, 36.f, 280.f, PelFloor)
			&& (PelvisLoc.Z - PelFloor.ImpactPoint.Z) <= 38.f;
		const bool bSpineOk = TraceWalkableDeathFloor(Spine5Loc, 36.f, 280.f, SpineFloor)
			&& (Spine5Loc.Z - SpineFloor.ImpactPoint.Z) <= 42.f;
		bTorsoRested = bPelOk && bSpineOk;
		if (!bHasSupport || !bTorsoRested || (!bSettled && DeathFreezeRetryCount < 9))
		{
			++DeathFreezeRetryCount;
			if (UWorld* World = GetWorld())
			{
				World->GetTimerManager().SetTimer(DeathRagdollTimer, this, &AChainWatcherMonster::FreezeDeathRagdoll, 0.35f, false);
			}
			return;
		}
	}

	FPoseSnapshot FrozenPose;
	MonsterRagdollPhysics::CapturePose(BodyMesh, FrozenPose);
	BodyMesh->PutAllRigidBodiesToSleep();
	BodyMesh->SetSimulatePhysics(false);
	BodyMesh->SetAllBodiesSimulatePhysics(false);
	BodyMesh->SetAllBodiesPhysicsBlendWeight(0.f);
	DeathRagdollHandoff.FramesRemaining = 0;
	DeathMuscleDecay = FMonsterMuscleDecayState{};
	bDeathCorpseFrozen = true;

	BodyMesh->bUpdateJointsFromAnimation = false;
	if (FrozenPose.bIsValid)
	{
		BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
		BodyMesh->bPauseAnims = false;
		BodyMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		BodyMesh->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
		if (UMonsterCorpsePoseAnimInstance* FrozenAnim = Cast<UMonsterCorpsePoseAnimInstance>(BodyMesh->GetAnimInstance()))
		{
			FrozenAnim->HoldPose(FrozenPose);
		}
		MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
	}
	BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	BodyMesh->SetCollisionObjectType(ECC_Pawn);
	BodyMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	DisableLoinclothClothPermanently();
	HideLaserVisualsLocal(false);
	HideSlamWarningRing();

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->DisableMovement();
	}
	if (UCapsuleComponent* Cap = GetCapsuleComponent())
	{
		Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	ReleaseDeathRagdollBudget();
	MonsterRagdollPhysics::RetireCorpseTicks(BodyMesh);
	SetActorTickEnabled(false);
}

// ============================================================================
// Editor PhysicsAsset Authoring (290 cm Giant Miner-Standard V4 Hitboxes)
// ============================================================================

bool AChainWatcherMonster::PrepareChainWatcherPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	if (!Asset) return false;

	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	if (Ref.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE) return false;
	// Resolve actual skeleton root bone dynamically (Blender FBX exports root_001 with 100x scale, not "root"!)
	const FName RootBoneName = (Ref.GetNum() > 0) ? Ref.GetBoneName(0) : NAME_None;
	const bool bHasRootBone = (!RootBoneName.IsNone() && RootBoneName != TEXT("pelvis"));

	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
	{
		if (Ref.GetParentIndex(I) >= 0)
		{
			Frames[I] *= Frames[Ref.GetParentIndex(I)];
		}
	}

	auto BonePos = [&](const TCHAR* Name) -> FVector
	{
		const int32 Idx = Ref.FindBoneIndex(Name);
		return Idx != INDEX_NONE ? Frames[Idx].GetLocation() : FVector::ZeroVector;
	};

	const FVector Upright = (BonePos(TEXT("spine_05")) - BonePos(TEXT("pelvis"))).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector AcrossL = (BonePos(TEXT("upperarm_l")) - BonePos(TEXT("upperarm_r"))).GetSafeNormal(UE_SMALL_NUMBER, FVector::LeftVector);
	FVector Forward = ((BonePos(TEXT("ball_l")) - BonePos(TEXT("foot_l"))) + (BonePos(TEXT("ball_r")) - BonePos(TEXT("foot_r")))).GetSafeNormal2D();
	if (Forward.IsNearlyZero())
	{
		Forward = FVector::CrossProduct(Upright, AcrossL).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	}
	FVector LeftDir = FVector::CrossProduct(Forward, Upright).GetSafeNormal(UE_SMALL_NUMBER, AcrossL);
	if (FVector::DotProduct(LeftDir, AcrossL) < 0.0) LeftDir = -LeftDir;
	const FVector RightDir = -LeftDir;

	// 290 cm giant tight ground-flush anatomical hitbox & ragdoll mass distribution (~185 kg body + 27 kg 6 iron lanterns!)
	struct FBodySpec { const TCHAR* Bone; const TCHAR* End; float RadiusCm; float MassKg; float ExtraLenCm; bool bLantern; };
	static const FBodySpec Specs[] = {
		{TEXT("pelvis"),     TEXT("spine_02"),       17.5f, 34.0f,  0.f, false},
		{TEXT("spine_02"),   TEXT("spine_05"),       18.5f, 28.0f,  0.f, false},
		{TEXT("spine_05"),   TEXT("neck_01"),        19.0f, 30.0f,  0.f, false},
		{TEXT("neck_01"),    TEXT("head"),            9.0f,  6.0f,  0.f, false},
		// Giant fleshy eyeball head headshot volume (tight 18 cm radius rests dead-flush on floor when supine!)
		{TEXT("head"),       TEXT("head"),           18.0f, 15.0f, 18.f, false},
		{TEXT("upperarm_l"), TEXT("lowerarm_l"),      9.8f,  8.5f,  0.f, false},
		{TEXT("upperarm_r"), TEXT("lowerarm_r"),      9.8f,  8.5f,  0.f, false},
		{TEXT("lowerarm_l"), TEXT("hand_l"),          7.8f,  5.5f,  0.f, false},
		{TEXT("lowerarm_r"), TEXT("hand_r"),          7.8f,  5.5f,  0.f, false},
		{TEXT("hand_l"),     TEXT("wrist_chain_l_01"),6.2f,  2.8f,  4.f, false},
		{TEXT("hand_r"),     TEXT("lantern_grip_r"),  7.2f,  4.2f,  5.f, false},
		{TEXT("thigh_l"),    TEXT("calf_l"),         12.5f, 16.0f,  0.f, false},
		{TEXT("thigh_r"),    TEXT("calf_r"),         12.5f, 16.0f,  0.f, false},
		{TEXT("calf_l"),     TEXT("foot_l"),          9.0f,  9.0f,  0.f, false},
		{TEXT("calf_r"),     TEXT("foot_r"),          9.0f,  9.0f,  0.f, false},
		{TEXT("foot_l"),     TEXT("ball_l"),          5.8f,  3.5f,  5.f, false},
		{TEXT("foot_r"),     TEXT("ball_r"),          5.8f,  3.5f,  5.f, false},
		// 6 dynamic iron lantern bodies (Visibility=Ignore while alive; collide cleanly with floor/stairs during death ragdoll!)
		{TEXT("lantern_chain_01_a"), TEXT("lantern_01"), 11.0f, 4.5f, 18.f, true},
		{TEXT("lantern_chain_02_a"), TEXT("lantern_02"), 11.0f, 4.5f, 18.f, true},
		{TEXT("lantern_chain_03_a"), TEXT("lantern_03"), 11.0f, 4.5f, 18.f, true},
		{TEXT("lantern_chain_04_a"), TEXT("lantern_04"), 11.0f, 4.5f, 18.f, true},
		{TEXT("lantern_chain_05_a"), TEXT("lantern_05"), 11.0f, 4.5f, 18.f, true},
		{TEXT("lantern_chain_06_a"), TEXT("lantern_06"), 11.0f, 4.5f, 18.f, true},
	};

	for (const FBodySpec& S : Specs)
	{
		if (Ref.FindBoneIndex(S.Bone) == INDEX_NONE || Ref.FindBoneIndex(S.End) == INDEX_NONE)
		{
			UE_LOG(LogTemp, Error, TEXT("CHAINWATCHER_PHYSICS_MISSING_BONE %s -> %s"), S.Bone, S.End);
			return false;
		}
	}

	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	struct FRefCap { FVector Center; FVector HalfAxis; double Radius; };
	TArray<FRefCap> RefCaps;

	// 1) Optional container root body (e.g. "root_001" or "root") for AlignContainerRoot during ragdoll handoff
	if (bHasRootBone)
	{
		USkeletalBodySetup* RootBody = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		RootBody->BoneName = RootBoneName;
		RootBody->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		RootBody->PhysicsType = PhysType_Default;
		RootBody->bConsiderForBounds = false;
		FKSphereElem Sphere;
		const int32 RootIdx = Ref.FindBoneIndex(RootBoneName);
		const double RootScale = FMath::Max(0.01, Frames[RootIdx].GetScale3D().GetAbsMax());
		Sphere.Radius = 1.f / RootScale;
		RootBody->AggGeom.SphereElems.Add(Sphere);
		RootBody->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		RootBody->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
		RootBody->DefaultInstance.SetMassOverride(1.f);
		RootBody->InvalidatePhysicsData();
		RootBody->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(RootBody);
		RefCaps.Add({Frames[RootIdx].GetLocation(), FVector::ZeroVector, 1.0});
	}

	// 2) 17 anatomical combat & ragdoll bodies
	for (const FBodySpec& S : Specs)
	{
		const int32 BoneIdx = Ref.FindBoneIndex(S.Bone);
		const FTransform& BoneFrame = Frames[BoneIdx];
		const double BoneScale = FMath::Max(0.01, BoneFrame.GetScale3D().GetAbsMax());
		const FVector Start = BoneFrame.GetLocation();
		FVector End = Frames[Ref.FindBoneIndex(S.End)].GetLocation();
		if (Start.Equals(End))
		{
			End = Start + Upright * FMath::Max(16.f, S.ExtraLenCm);
		}
		const FVector Axis = (End - Start).GetSafeNormal(UE_SMALL_NUMBER, Upright);
		if (S.ExtraLenCm > 0.f && FName(S.Bone) != TEXT("head"))
		{
			End += Axis * S.ExtraLenCm;
		}

		USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = S.Bone;
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->PhysicsType = PhysType_Default;

		const double SegLen = FVector::Distance(Start, End);
		const double CylLen = FMath::Max(0.0, SegLen - ((FName(S.Bone) == TEXT("head")) ? S.RadiusCm * 0.55 : 2.0 * S.RadiusCm));
		const FVector Center = (Start + End) * 0.5;
		FKSphylElem Cap;
		Cap.Center = BoneFrame.InverseTransformPosition(Center);
		Cap.Rotation = FRotationMatrix::MakeFromZ(BoneFrame.InverseTransformVectorNoScale(Axis)).Rotator();
		Cap.Radius = S.RadiusCm / BoneScale;
		Cap.Length = CylLen / BoneScale;
		Body->AggGeom.SphylElems.Add(Cap);
		RefCaps.Add({Center, Axis * (CylLen * 0.5), S.RadiusCm});

		// Broad giant shoulder bar on spine_05 keeps upper arms outside torso during ragdoll collapse
		if (FName(S.Bone) == TEXT("spine_05") &&
			Ref.FindBoneIndex(TEXT("upperarm_l")) != INDEX_NONE &&
			Ref.FindBoneIndex(TEXT("upperarm_r")) != INDEX_NONE)
		{
			const FVector L = BonePos(TEXT("upperarm_l"));
			const FVector R = BonePos(TEXT("upperarm_r"));
			FKSphylElem Bar;
			Bar.Center = BoneFrame.InverseTransformPosition((L + R) * 0.5);
			Bar.Rotation = FRotationMatrix::MakeFromZ(BoneFrame.InverseTransformVectorNoScale((L - R).GetSafeNormal())).Rotator();
			Bar.Radius = 12.5 / BoneScale;
			Bar.Length = FMath::Max(0.0, FVector::Distance(L, R) - 25.0) / BoneScale;
			Body->AggGeom.SphylElems.Add(Bar);
		}

		FBodyInstance& Inst = Body->DefaultInstance;
		Inst.SetCollisionProfileName(TEXT("Ragdoll"));
		// Lantern bodies collide with world floors during ragdoll, but ignore Visibility so bullets only hit true body/head!
		Inst.SetResponseToChannel(ECC_Visibility, S.bLantern ? ECR_Ignore : ECR_Block);
		Inst.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Inst.LinearDamping = S.bLantern ? 0.55f : 0.78f;
		Inst.AngularDamping = S.bLantern ? 1.4f : ((FName(S.Bone) == TEXT("pelvis") || FString(S.Bone).StartsWith(TEXT("spine"))) ? 2.8f : 2.1f);
		Inst.SetMassOverride(S.MassKg);
		Inst.bUseCCD = true;
		Inst.SetPositionSolverIterationCount(20);
		Inst.SetVelocitySolverIterationCount(10);
		Inst.SetMaxDepenetrationVelocity(58.f);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	}
	Asset->UpdateBodySetupIndexMap();

	// 3) Anatomically aligned one-way hinge constraints (widened spine/shoulders so 290cm hunched giant uncurls flat!)
	struct FJointLim { float Swing1Deg; float Swing2Deg; float TwistDeg; float HingeOffsetDeg; };
	auto LimitsFor = [](FName BoneName) -> FJointLim
	{
		const FString S = BoneName.ToString();
		if (S == TEXT("spine_02") || S == TEXT("spine_05")) return {28.f, 20.f, 16.f,  0.f};
		if (S == TEXT("neck_01"))                           return {24.f, 18.f, 18.f,  0.f};
		if (S == TEXT("head"))                              return {30.f, 22.f, 24.f,  0.f};
		if (S.StartsWith(TEXT("thigh_")))                   return {58.f, 26.f, 20.f, 22.f};
		if (S.StartsWith(TEXT("calf_")))                    return {60.f,  8.f, 10.f, 56.f};
		if (S.StartsWith(TEXT("foot_")))                    return {32.f, 16.f, 14.f,  0.f};
		if (S.StartsWith(TEXT("upperarm_")))                return {78.f, 58.f, 36.f, 20.f};
		if (S.StartsWith(TEXT("lowerarm_")))                return {62.f, 10.f, 24.f, 58.f};
		if (S.StartsWith(TEXT("hand_")))                    return {28.f, 16.f, 14.f,  0.f};
		if (S.StartsWith(TEXT("lantern_chain_")))           return {85.f, 85.f, 40.f,  0.f};
		return {22.f, 16.f, 14.f, 0.f};
	};

	const int32 StartIdx = bHasRootBone ? 1 : 0;
	for (int32 I = StartIdx; I < Asset->SkeletalBodySetups.Num(); ++I)
	{
		const FName Name = Asset->SkeletalBodySetups[I]->BoneName;
		const int32 Bone = Ref.FindBoneIndex(Name);
		int32 Parent = Ref.GetParentIndex(Bone);
		while (Parent >= 0 && Asset->FindBodyIndex(Ref.GetBoneName(Parent)) == INDEX_NONE)
		{
			Parent = Ref.GetParentIndex(Parent);
		}
		if (Parent < 0) continue;
		const FName ParentName = Ref.GetBoneName(Parent);
		const bool bRootJoint = (bHasRootBone && ParentName == RootBoneName);

		FVector Shaft = RefCaps[I].HalfAxis.GetSafeNormal();
		if (Shaft.IsNearlyZero())
		{
			Shaft = (Frames[Bone].GetLocation() - Frames[Parent].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, Upright);
		}

		const FString NS = Name.ToString();
		const bool bLeft = NS.EndsWith(TEXT("_l"));
		FVector BendDir = Forward;
		if (NS.StartsWith(TEXT("calf_")))          BendDir = -Forward;
		else if (NS.StartsWith(TEXT("lowerarm_"))) BendDir = (Forward * 0.85 + (bLeft ? RightDir : LeftDir) * 0.52).GetSafeNormal();
		else if (NS.StartsWith(TEXT("upperarm_"))) BendDir = (Forward * 0.58 - Upright * 0.81).GetSafeNormal();
		else if (NS.StartsWith(TEXT("foot_")))     BendDir = Upright;
		else if (FMath::Abs(FVector::DotProduct(Shaft, Forward)) > 0.92) BendDir = Upright;
		BendDir = (BendDir - Shaft * FVector::DotProduct(BendDir, Shaft)).GetSafeNormal(UE_SMALL_NUMBER, Upright);

		const FQuat ChildAnchorQ = FRotationMatrix::MakeFromXY(Shaft, BendDir).ToQuat();
		const FJointLim Lim = LimitsFor(Name);
		const FQuat ParentAnchorQ = bRootJoint
			? ChildAnchorQ
			: (ChildAnchorQ * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Lim.HingeOffsetDeg))).GetNormalized();

		const FTransform ChildAnchor(ChildAnchorQ, Frames[Bone].GetLocation());
		const FTransform ParentAnchor(ParentAnchorQ, Frames[Bone].GetLocation());

		UPhysicsConstraintTemplate* Joint = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
		FConstraintInstance& C = Joint->DefaultInstance;
		C.JointName = Name;
		C.ConstraintBone1 = Name;
		C.ConstraintBone2 = ParentName;
		// Keep RefPose bone scaling intact (matching HundredEyedSlagPhysics / ForemanZombiePhysics / Juggernaut)
		// so UE 5.8 InitArticulated scales bone-local Pos1/Pos2 by root_001 (100x) to exact rigid-body centimetres!
		C.SetRefFrame(EConstraintFrame::Frame1, ChildAnchor.GetRelativeTransform(Frames[Bone]));
		C.SetRefFrame(EConstraintFrame::Frame2, ParentAnchor.GetRelativeTransform(Frames[Parent]));
		C.SetLinearXLimit(LCM_Locked, 0.f);
		C.SetLinearYLimit(LCM_Locked, 0.f);
		C.SetLinearZLimit(LCM_Locked, 0.f);
		C.SetAngularSwing1Limit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.Swing1Deg);
		C.SetAngularSwing2Limit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.Swing2Deg);
		C.SetAngularTwistLimit(bRootJoint ? ACM_Locked : ACM_Limited, Lim.TwistDeg);
		C.SetLinearBreakable(false, 0.f);
		C.SetAngularBreakable(false, 0.f);
		C.SetDisableCollision(true);
		C.SetProjectionParams(true, 0.25f, 0.22f, 1.8f, 10.f);
		// UPhysicsConstraintTemplate::Serialize overwrites DefaultInstance.ProfileInstance from DefaultProfile on save!
		Joint->SetDefaultProfile(C);
		Asset->ConstraintSetup.Add(Joint);
		Asset->DisableCollision(I, Asset->FindBodyIndex(ParentName));
	}

	// 4) Suppress rest-pose overlaps & tight adjacent pairs so ragdoll handoff never kicks
	for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
	{
		for (int32 J = I + 1; J < Asset->SkeletalBodySetups.Num(); ++J)
		{
			const FName NA = Asset->SkeletalBodySetups[I]->BoneName;
			const FName NB = Asset->SkeletalBodySetups[J]->BoneName;
			const FString SA = NA.ToString();
			const FString SB = NB.ToString();
			const bool bLanA = SA.StartsWith(TEXT("lantern_chain_"));
			const bool bLanB = SB.StartsWith(TEXT("lantern_chain_"));
			bool bDisable = (bHasRootBone && (NA == RootBoneName || NB == RootBoneName));
			// Disable inter-lantern & lantern-vs-right-arm/leg self-collision so all 6 lanterns sprawl smoothly onto floors!
			if (bLanA && bLanB)
			{
				bDisable = true;
			}
			else if (bLanA || bLanB)
			{
				const FName Other = bLanA ? NB : NA;
				if (Other == TEXT("hand_r") || Other == TEXT("lowerarm_r") || Other == TEXT("upperarm_r") ||
					Other == TEXT("pelvis") || Other == TEXT("thigh_r") || Other == TEXT("calf_r") || Other == TEXT("foot_r"))
				{
					bDisable = true;
				}
			}
			if ((NA == TEXT("thigh_l") && NB == TEXT("thigh_r")) ||
				(NA == TEXT("pelvis") && NB == TEXT("spine_05")) ||
				(NA == TEXT("spine_02") && (NB == TEXT("neck_01") || NB == TEXT("upperarm_l") || NB == TEXT("upperarm_r"))) ||
				(NA == TEXT("spine_05") && (NB == TEXT("head") || NB == TEXT("upperarm_l") || NB == TEXT("upperarm_r"))))
			{
				bDisable = true;
			}
			if (!bDisable)
			{
				const FRefCap& CA = RefCaps[I];
				const FRefCap& CB = RefCaps[J];
				FVector NearA, NearB;
				FMath::SegmentDistToSegmentSafe(
					CA.Center - CA.HalfAxis, CA.Center + CA.HalfAxis,
					CB.Center - CB.HalfAxis, CB.Center + CB.HalfAxis,
					NearA, NearB);
				bDisable = FVector::DistSquared(NearA, NearB) < FMath::Square(CA.Radius + CB.Radius + 2.0);
			}
			if (bDisable)
			{
				Asset->DisableCollision(I, J);
			}
		}
	}

	Asset->UpdateBoundsBodiesArray();
	Asset->PreviewSkeletalMesh = InMesh;
	Asset->MarkPackageDirty();
	InMesh->MarkPackageDirty();
	UE_LOG(LogTemp, Display, TEXT("CHAINWATCHER_PHYSICS_V4_MINER_STANDARD bodies=%d constraints=%d"),
		Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
	return true;
#else
	(void)InMesh;
	return false;
#endif
}

// ============================================================================
// Editor Chaos Cloth Authoring (WitchRebuilt / LanternHusk Standard Loincloth)
// ============================================================================

bool AChainWatcherMonster::PrepareChainWatcherLoinclothCloth(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh) return false;
	FSkeletalMeshModel* Model = InMesh->GetImportedModel();
	if (!Model || Model->LODModels.IsEmpty()) return false;

	auto FindSection = [InMesh](bool bWantProxy) -> int32
	{
		const auto& Sections = InMesh->GetImportedModel()->LODModels[0].Sections;
		const auto& Mats = InMesh->GetMaterials();
		for (int32 I = 0; I < Sections.Num(); ++I)
		{
			if (!Mats.IsValidIndex(Sections[I].MaterialIndex)) continue;
			const FName ImpFName = Mats[Sections[I].MaterialIndex].ImportedMaterialSlotName;
			const FName CurFName = Mats[Sections[I].MaterialIndex].MaterialSlotName;
			const FString Name = !ImpFName.IsNone() ? ImpFName.ToString() : CurFName.ToString();
			const bool bIsProxy = Name.Contains(TEXT("LoinclothSimProxy"));
			const bool bIsRender = Name.Contains(TEXT("Loincloth")) && !bIsProxy;
			if (bWantProxy ? bIsProxy : bIsRender) return I;
		}
		return INDEX_NONE;
	};

	const int32 ProxySec = FindSection(true);
	const int32 RenderSecInitial = FindSection(false);
	if (ProxySec == INDEX_NONE || RenderSecInitial == INDEX_NONE)
	{
		UE_LOG(LogTemp, Error, TEXT("CHAINWATCHER_LOINCLOTH_MISSING_SECTION proxy=%d render=%d"), ProxySec, RenderSecInitial);
		return false;
	}

	// Clear any previous cloth assets cleanly across ALL LODs so repeated imports are 100% idempotent
	const TArray<UClothingAssetBase*> Previous = InMesh->GetMeshClothingAssets();
	for (UClothingAssetBase* Old : Previous)
	{
		if (Old) Old->UnbindFromSkeletalMesh(InMesh, 0, INDEX_NONE);
	}
	InMesh->SetMeshClothingAssets({});
	for (FSkeletalMeshLODModel& MeshLOD : Model->LODModels)
	{
		for (auto& Pair : MeshLOD.UserSectionsData)
		{
			Pair.Value.bDisabled = false;
			Pair.Value.CorrespondClothAssetIndex = INDEX_NONE;
			Pair.Value.ClothingData = FClothingSectionData();
		}
		for (FSkelMeshSection& S : MeshLOD.Sections)
		{
			S.bDisabled = false;
			S.CorrespondClothAssetIndex = INDEX_NONE;
			S.ClothingData = FClothingSectionData();
		}
	}

	// Build dedicated smooth pelvis + thigh + calf Chaos Cloth collision PhysicsAsset
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
	{
		if (Ref.GetParentIndex(I) >= 0) Frames[I] *= Frames[Ref.GetParentIndex(I)];
	}

	UPhysicsAsset* ClothCollision = NewObject<UPhysicsAsset>(
		InMesh,
		MakeUniqueObjectName(InMesh, UPhysicsAsset::StaticClass(), TEXT("ChainWatcher_LoinclothCollision")),
		RF_Transactional);

	auto AddClothCapsule = [&](const TCHAR* BoneName, const TCHAR* EndName, float RadiusCm)
	{
		const int32 B = Ref.FindBoneIndex(BoneName);
		const int32 E = Ref.FindBoneIndex(EndName);
		if (B == INDEX_NONE || E == INDEX_NONE) return;
		const FVector A = Frames[B].GetLocation();
		const FVector End = Frames[E].GetLocation();
		const double Scale = FMath::Max(0.01, Frames[B].GetScale3D().GetAbsMax());
		USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(ClothCollision);
		Body->BoneName = BoneName;
		FKSphylElem Shape;
		Shape.Center = Frames[B].InverseTransformPosition((A + End) * 0.5);
		Shape.Rotation = FRotationMatrix::MakeFromZ(Frames[B].InverseTransformVectorNoScale((End - A).GetSafeNormal())).Rotator();
		Shape.Radius = float(RadiusCm / Scale);
		Shape.Length = float(FMath::Max(0.0, (End - A).Size() - RadiusCm) / Scale);
		Body->AggGeom.SphylElems.Add(Shape);
		ClothCollision->SkeletalBodySetups.Add(Body);
	};

	AddClothCapsule(TEXT("pelvis"),  TEXT("spine_02"), 21.5f);
	AddClothCapsule(TEXT("thigh_l"), TEXT("calf_l"),   16.0f);
	AddClothCapsule(TEXT("thigh_r"), TEXT("calf_r"),   16.0f);
	AddClothCapsule(TEXT("calf_l"),  TEXT("foot_l"),   11.0f);
	AddClothCapsule(TEXT("calf_r"),  TEXT("foot_r"),   11.0f);
	ClothCollision->UpdateBodySetupIndexMap();
	ClothCollision->SetPreviewMesh(InMesh, false);

	// Extract 1:1 coincident physical mesh from LoinclothSimProxy section
	FSkeletalMeshClothBuildParams Params;
	Params.AssetName = TEXT("ChainWatcher_LoinclothDrape_Extract");
	Params.LodIndex = 0;
	Params.SourceSection = ProxySec;
	Params.bRemoveFromMesh = true;
	Params.PhysicsAsset = ClothCollision;

	UClothingAssetCommon* Extracted = Cast<UClothingAssetCommon>(
		NewObject<UClothingAssetFactory>()->CreateFromSkeletalMesh(InMesh, Params));
	if (!Extracted || Extracted->LodData.IsEmpty())
	{
		UE_LOG(LogTemp, Error, TEXT("CHAINWATCHER_LOINCLOTH_EXTRACT_FAILED"));
		return false;
	}

	UWitchRebuiltClothingAsset* Cloth = NewObject<UWitchRebuiltClothingAsset>(
		InMesh,
		MakeUniqueObjectName(InMesh, UWitchRebuiltClothingAsset::StaticClass(), TEXT("ChainWatcher_LoinclothDrape")),
		RF_Transactional);
	Cloth->InitializeSimulationFrom(Extracted);

	FClothLODDataCommon& Lod = Cloth->LodData[0];
	Lod.bUseMultipleInfluences = false;
	Lod.bSmoothTransition = true;
	Lod.PointWeightMaps.Reset();

	// Pin waistband top (Z >= 127 cm, tucked cleanly under iron waist chains); free tattered flaps hang up to 28 cm travel
	FPointWeightMap Distance(Lod.PhysicalMeshData.Vertices.Num());
	Distance.Name = TEXT("WaistPinned_TatteredFlaps");
	Distance.bEnabled = true;
	Distance.CurrentTarget = static_cast<uint8>(EWeightMapTargetCommon::MaxDistance);
	int32 PinnedCount = 0;
	float MaxDistCm = 0.f;
	for (int32 I = 0; I < Distance.Num(); ++I)
	{
		const FVector V(Lod.PhysicalMeshData.Vertices[I]);
		const float Drop = 127.0f - float(V.Z);
		const float D = (Drop <= 0.f) ? 0.f : FMath::Clamp(Drop * 0.62f, 0.f, 28.f);
		Distance[I] = D;
		if (D <= 0.f) ++PinnedCount;
		MaxDistCm = FMath::Max(MaxDistCm, D);
	}
	Lod.PointWeightMaps.Add(MoveTemp(Distance));

	// Heavy weathered gothic linen/wool Chaos Cloth parameters (LanternHusk V3.7b Zero-Spike Clamped Standard)
	UChaosClothConfig* Config = NewObject<UChaosClothConfig>(Cloth);
	Config->bUseLegacyBackstop = false;
	Config->Density = 0.44f;
	Config->EdgeStiffnessWeighted = { 0.98f, 0.98f };
	Config->AreaStiffnessWeighted = { 0.95f, 0.95f };
	Config->bUseBendingElements = true;
	Config->BendingStiffnessWeighted = { 0.065f, 0.065f };
	Config->BucklingRatio = 0.46f;
	Config->BucklingStiffnessWeighted = { 0.030f, 0.030f };
	Config->TetherStiffness = { 1.0f, 1.0f };
	Config->TetherScale = { 1.015f, 1.015f };
	Config->bUseGeodesicDistance = true;
	Config->AnimDriveStiffness = { 0.12f, 0.12f };
	Config->AnimDriveDamping = { 0.22f, 0.22f };
	Config->CollisionThickness = 1.25f;
	Config->FrictionCoefficient = 0.22f;
	Config->DampingCoefficient = 0.045f;
	Config->LocalDampingCoefficient = 0.22f;
	Config->bUseCCD = true;
	Config->bUseSelfCollisions = false;
	Config->bUseSelfCollisionSpheres = true;
	Config->SelfCollisionSphereRadius = 0.85f;
	Config->SelfCollisionSphereRadiusCullMultiplier = 2.0f;
	Config->SelfCollisionSphereStiffness = 0.82f;
	Config->LinearVelocityScale = FVector(0.45);
	Config->AngularVelocityScale = 0.35f;
	Config->bEnableLinearVelocityClamping = true;
	Config->MaxLinearVelocity = FVector3f(450.f);
	Config->bEnableAngularVelocityClamping = true;
	Config->MaxAngularVelocity = 140.f;
	Config->bEnableLinearAccelerationClamping = true;
	Config->MaxLinearAcceleration = FVector3f(18000.f);
	Config->bEnableAngularAccelerationClamping = true;
	Config->MaxAngularAcceleration = 6000.f;
	Cloth->ClothConfigs.Add(Config->GetClass()->GetFName(), Config);

	UChaosClothSharedSimConfig* Shared = NewObject<UChaosClothSharedSimConfig>(Cloth);
	Shared->IterationCount = 8;
	Shared->MaxIterationCount = 10;
	Shared->SubdivisionCount = 4;
	Cloth->ClothConfigs.Add(Shared->GetClass()->GetFName(), Shared);

	Cloth->ApplyParameterMasks(true);
	Cloth->InvalidateAllCachedData();

	FScopedSkeletalMeshPostEditChange PostEditScope(InMesh);
	InMesh->Modify();
	InMesh->SetMeshClothingAssets({ Cloth });

	const int32 RenderSec = FindSection(false);
	if (RenderSec == INDEX_NONE || !Cloth->BindToSkeletalMesh(InMesh, 0, RenderSec, 0))
	{
		UE_LOG(LogTemp, Error, TEXT("CHAINWATCHER_LOINCLOTH_BIND_FAILED render_sec=%d"), RenderSec);
		return false;
	}

	FSkeletalMeshLODModel& LOD0 = InMesh->GetImportedModel()->LODModels[0];
	{
		auto& User = LOD0.UserSectionsData.FindOrAdd(LOD0.Sections[RenderSec].OriginalDataSectionIndex);
		User.CorrespondClothAssetIndex = 0;
		User.ClothingData.AssetGuid = Cloth->GetAssetGuid();
		User.ClothingData.AssetLodIndex = 0;
	}
	for (FSkelMeshSection& S : LOD0.Sections)
	{
		FString SlotStr;
		if (InMesh->GetMaterials().IsValidIndex(S.MaterialIndex))
		{
			const FName ImpFName = InMesh->GetMaterials()[S.MaterialIndex].ImportedMaterialSlotName;
			const FName CurFName = InMesh->GetMaterials()[S.MaterialIndex].MaterialSlotName;
			SlotStr = !ImpFName.IsNone() ? ImpFName.ToString() : CurFName.ToString();
		}
		const bool bIsProxy = SlotStr.Contains(TEXT("LoinclothSimProxy"));
		S.bDisabled = bIsProxy;
		LOD0.UserSectionsData.FindOrAdd(S.OriginalDataSectionIndex).bDisabled = bIsProxy;
	}

	InMesh->InvalidateDeriveDataCacheGUID();
	InMesh->MarkPackageDirty();
	UE_LOG(LogTemp, Display, TEXT("CHAINWATCHER_LOINCLOTH_CLOTH_PASS particles=%d pinned=%d max_distance_cm=%.2f render_sec=%d"),
		Lod.PhysicalMeshData.Vertices.Num(), PinnedCount, MaxDistCm, RenderSec);
	return true;
#else
	(void)InMesh;
	return false;
#endif
}

bool AChainWatcherMonster::RunHeadlessRagdollFloorAudit()
{
#if WITH_EDITOR
	struct FScopedAuditViewer
	{
		FScopedAuditViewer() { GChainWatcherQAForceLocalViewer = true; GChainWatcherQASimulateV38ClothBug = false; }
		~FScopedAuditViewer() { GChainWatcherQAForceLocalViewer = false; GChainWatcherQASimulateV38ClothBug = false; }
	} ScopedAuditViewer;

	UGameInstance* TempGI = NewObject<UGameInstance>(GEngine);
	TempGI->InitializeStandalone(FName(TEXT("ChainWatcherRagdollAuditWorld")));
	UWorld* SimWorld = TempGI->GetWorld();
	if (!SimWorld)
	{
		TempGI->Shutdown();
		return false;
	}
	SimWorld->PersistentLevel->bIsVisible = true;
	SimWorld->SetShouldTick(true);
	SimWorld->InitializeActorsForPlay(FURL());
	SimWorld->BeginPlay();
	if (AWorldSettings* WS = SimWorld->GetWorldSettings())
	{
		WS->NotifyBeginPlay();
	}

	if (UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")))
	{
		const FTransform FloorTf(FRotator::ZeroRotator, FVector(0.f, 0.f, -50.f), FVector(40.f, 40.f, 1.f));
		if (AStaticMeshActor* Floor = SimWorld->SpawnActorDeferred<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FloorTf))
		{
			UStaticMeshComponent* FMC = Floor->GetStaticMeshComponent();
			FMC->SetMobility(EComponentMobility::Movable);
			FMC->SetStaticMesh(Cube);
			FMC->SetCollisionProfileName(TEXT("BlockAll"));
			FMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			Floor->FinishSpawning(FloorTf);
			FMC->RecreatePhysicsState();
		}
	}

	FActorSpawnParameters Spawn;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AChainWatcherMonster* Monster = SimWorld->SpawnActor<AChainWatcherMonster>(
		AChainWatcherMonster::StaticClass(), FVector(0.f, 0.f, 147.2f), FRotator::ZeroRotator, Spawn);
	bool bPass = false;
	if (Monster && Monster->GetMesh())
	{
		Monster->RegisterAllActorTickFunctions(true, true);
		Monster->SetActorTickEnabled(true);
		Monster->EnsureAssetsLoaded();

		constexpr float Dt = 1.f / 60.f;
		// Instantiate & warm up real Chaos Cloth BEFORE death (reproducing live PIE player < 20m combat state!)
		if (USkeletalMeshComponent* BodyMesh = Monster->GetMesh())
		{
			BodyMesh->SetUpdateClothInEditor(true);
			BodyMesh->bDisableClothSimulation = false;
			BodyMesh->SetAllowClothActors(true);
			BodyMesh->RecreateClothingActors();
		}
		for (int32 I = 0; I < 40; ++I)
		{
			++GFrameCounter;
			FApp::SetDeltaTime(Dt);
			SimWorld->Tick(LEVELTICK_All, Dt);
		}

		const USkeletalMeshComponent* Mesh = Monster->GetMesh();
		const auto BoneZ = [Mesh](const TCHAR* Name) -> double
		{
			if (!Mesh || Mesh->GetBoneIndex(Name) == INDEX_NONE) return -999.0;
			return MonsterRagdollPhysics::BoneWorldTransform(Mesh, Name).GetLocation().Z;
		};
		UE_LOG(LogTemp, Display, TEXT("CW_RAGDOLL_AUDIT_IDLE foot_l=%.1f foot_r=%.1f ball_l=%.1f ball_r=%.1f pelvis=%.1f cloth_w=%.2f cloth_inst=%d bounds_ext=(%.1f,%.1f,%.1f)"),
			BoneZ(TEXT("foot_l")), BoneZ(TEXT("foot_r")), BoneZ(TEXT("ball_l")), BoneZ(TEXT("ball_r")), BoneZ(TEXT("pelvis")),
			Mesh->ClothBlendWeight, Mesh->GetClothingSimulationInstances().Num(),
			Mesh->Bounds.BoxExtent.X, Mesh->Bounds.BoxExtent.Y, Mesh->Bounds.BoxExtent.Z);

		FDamageEvent LethalEvent;
		Monster->TakeDamage(Monster->MaxHealth * 4.f, LethalEvent, nullptr, nullptr);

		bool bSawRagdoll = false;
		bool bSawFrozen = false;
		double PreFreezePelZ = -999.0;
		double PreFreezeHdZ  = -999.0;
		for (int32 Frame = 1; Frame <= 360; ++Frame)
		{
			if (bSawRagdoll && !Monster->bDeathCorpseFrozen)
			{
				PreFreezePelZ = BoneZ(TEXT("pelvis"));
				PreFreezeHdZ  = BoneZ(TEXT("head"));
			}
			++GFrameCounter;
			FApp::SetDeltaTime(Dt);
			SimWorld->Tick(LEVELTICK_All, Dt);
			if (Monster->bDeathRagdollActive && !bSawRagdoll)
			{
				bSawRagdoll = true;
				UE_LOG(LogTemp, Display, TEXT("CW_RAGDOLL_AUDIT_HANDOFF t=%.2fs pelvis=%.1f spine_05=%.1f head=%.1f foot_l=%.1f foot_r=%.1f cloth_allow=%d bounds_ext=(%.1f,%.1f,%.1f)"),
					Frame * Dt, BoneZ(TEXT("pelvis")), BoneZ(TEXT("spine_05")), BoneZ(TEXT("head")), BoneZ(TEXT("foot_l")), BoneZ(TEXT("foot_r")),
					Mesh->GetAllowClothActors() ? 1 : 0, Mesh->Bounds.BoxExtent.X, Mesh->Bounds.BoxExtent.Y, Mesh->Bounds.BoxExtent.Z);
			}
			if (Frame == 120 || Frame == 180 || Frame == 240)
			{
				UE_LOG(LogTemp, Display, TEXT("CW_RAGDOLL_AUDIT_STEP t=%.2fs sim=%d frz=%d pelvis=%.1f spine_05=%.1f head=%.1f calf_l=%.1f foot_l=%.1f foot_r=%.1f hand_r=%.1f L1=%.1f L6=%.1f bounds_ext=(%.1f,%.1f,%.1f)"),
					Frame * Dt, Mesh->IsSimulatingPhysics() ? 1 : 0, Monster->bDeathCorpseFrozen ? 1 : 0,
					BoneZ(TEXT("pelvis")), BoneZ(TEXT("spine_05")), BoneZ(TEXT("head")),
					BoneZ(TEXT("calf_l")), BoneZ(TEXT("foot_l")), BoneZ(TEXT("foot_r")),
					BoneZ(TEXT("hand_r")), BoneZ(TEXT("lantern_01")), BoneZ(TEXT("lantern_06")),
					Mesh->Bounds.BoxExtent.X, Mesh->Bounds.BoxExtent.Y, Mesh->Bounds.BoxExtent.Z);
			}
			if (Monster->bDeathCorpseFrozen && !bSawFrozen)
			{
				bSawFrozen = true;
				UE_LOG(LogTemp, Display, TEXT("CW_RAGDOLL_AUDIT_FROZEN t=%.2fs pelvis=%.1f(pre=%.1f) spine_05=%.1f head=%.1f(pre=%.1f) calf_l=%.1f calf_r=%.1f foot_l=%.1f foot_r=%.1f hand_r=%.1f L1=%.1f L6=%.1f"),
					Frame * Dt, BoneZ(TEXT("pelvis")), PreFreezePelZ, BoneZ(TEXT("spine_05")),
					BoneZ(TEXT("head")), PreFreezeHdZ,
					BoneZ(TEXT("calf_l")), BoneZ(TEXT("calf_r")), BoneZ(TEXT("foot_l")), BoneZ(TEXT("foot_r")),
					BoneZ(TEXT("hand_r")), BoneZ(TEXT("lantern_01")), BoneZ(TEXT("lantern_06")));
				break;
			}
		}

		// Audit ALL 48 bones & final bounds + full Chaos Cloth actor destruction + zero simulation buffers!
		double MaxBoneZ = -999.0;
		double MinBoneZ = 999.0;
		double MaxBoneScale = 0.0;
		FName HighestBone = NAME_None;
		const int32 NumBones = Mesh->GetNumBones();
		for (int32 Bi = 0; Bi < NumBones; ++Bi)
		{
			const FName BN = Mesh->GetBoneName(Bi);
			const FTransform BT = MonsterRagdollPhysics::BoneWorldTransform(Mesh, BN);
			const double BS = BT.GetScale3D().GetAbsMax();
			if (BS > MaxBoneScale) { MaxBoneScale = BS; }
			if (Bi == 0) continue; // skip invisible container root_001 helper for visible max-height check
			const double BZ = BT.GetLocation().Z;
			if (BZ > MaxBoneZ) { MaxBoneZ = BZ; HighestBone = BN; }
			if (BZ < MinBoneZ) { MinBoneZ = BZ; }
		}

		TMap<int32, FClothSimulData> PostDeathClothSim;
		FMatrix ClothL2W = FMatrix::Identity;
		float PostDeathClothBlend = 0.f;
		Mesh->GetUpdateClothSimulationData_AnyThread(PostDeathClothSim, ClothL2W, PostDeathClothBlend);

		const FVector FinalExt = Mesh->Bounds.BoxExtent;
		const bool bClothDestroyed = Mesh->bDisableClothSimulation
			&& !Mesh->GetAllowClothActors()
			&& Mesh->ClothBlendWeight <= 0.001f
			&& PostDeathClothSim.IsEmpty()
			&& Mesh->GetClothingSimulationInstances().IsEmpty();
		// Normal supine 290cm skeleton rotated RefBounds half-extent is ~(166, 160, 126) cm; any 100x cloth spike would exceed 1000 cm!
		const bool bBoundsSane = (FinalExt.X <= 240.f && FinalExt.Y <= 240.f && FinalExt.Z <= 155.f);
		const bool bAllBonesGrounded = (MaxBoneZ <= 48.0 && MinBoneZ >= -8.0 && MaxBoneScale <= 105.0);

		const double PelZ = BoneZ(TEXT("pelvis"));
		const double Sp5Z = BoneZ(TEXT("spine_05"));
		const double HdZ  = BoneZ(TEXT("head"));
		const double FtLZ = BoneZ(TEXT("foot_l"));
		const double FtRZ = BoneZ(TEXT("foot_r"));
		const double L1Z  = BoneZ(TEXT("lantern_01"));
		const double L6Z  = BoneZ(TEXT("lantern_06"));
		const double FreezePopCm = bSawFrozen
			? FMath::Max(FMath::Abs(PelZ - PreFreezePelZ), FMath::Abs(HdZ - PreFreezeHdZ))
			: 999.0;
		UE_LOG(LogTemp, Display, TEXT("CW_RAGDOLL_AUDIT_FINAL ragdoll=%d frozen=%d freeze_pop_cm=%.2f cloth_off=%d cloth_sim_entries=%d bounds_ext=(%.1f,%.1f,%.1f) max_bone=%s(%.1f) min_bone=%.1f max_scale=%.2f pelvis=%.1f spine_05=%.1f head=%.1f foot_l=%.1f foot_r=%.1f L1=%.1f L6=%.1f"),
			bSawRagdoll ? 1 : 0, bSawFrozen ? 1 : 0, FreezePopCm, bClothDestroyed ? 1 : 0, PostDeathClothSim.Num(),
			FinalExt.X, FinalExt.Y, FinalExt.Z, *HighestBone.ToString(), MaxBoneZ, MinBoneZ, MaxBoneScale,
			PelZ, Sp5Z, HdZ, FtLZ, FtRZ, L1Z, L6Z);

		bPass = bSawRagdoll && bSawFrozen && bClothDestroyed && bBoundsSane && bAllBonesGrounded
			&& (FreezePopCm <= 2.5)
			&& (PelZ >= 8.0 && PelZ <= 36.0)
			&& (Sp5Z >= 8.0 && Sp5Z <= 38.0)
			&& (HdZ >= 8.0 && HdZ <= 42.0)
			&& (FtLZ >= 2.0 && FtLZ <= 30.0)
			&& (FtRZ >= 2.0 && FtRZ <= 30.0)
			&& (L1Z >= 3.0 && L6Z >= 3.0);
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
	UE_LOG(LogTemp, Display, TEXT("CW_RAGDOLL_AUDIT_RESULT=%s"), bPass ? TEXT("PASS") : TEXT("FAIL"));
	return bPass;
#else
	return false;
#endif
}

bool AChainWatcherMonster::RunHeadlessDeathD3D12QA(const FString& OutDir, bool bReproduceV38SuspendedCloth)
{
#if WITH_EDITOR
	struct FScopedQAFlags
	{
		FScopedQAFlags(bool bV38)
		{
			GChainWatcherQAForceLocalViewer = true;
			GChainWatcherQASimulateV38ClothBug = bV38;
		}
		~FScopedQAFlags()
		{
			GChainWatcherQAForceLocalViewer = false;
			GChainWatcherQASimulateV38ClothBug = false;
		}
	} ScopedFlags(bReproduceV38SuspendedCloth);

	UGameInstance* TempGI = NewObject<UGameInstance>(GEngine);
	TempGI->InitializeStandalone(FName(TEXT("ChainWatcherDeathD3D12World")));
	UWorld* SimWorld = TempGI->GetWorld();
	if (!SimWorld)
	{
		TempGI->Shutdown();
		return false;
	}
	SimWorld->PersistentLevel->bIsVisible = true;
	SimWorld->SetShouldTick(true);
	SimWorld->InitializeActorsForPlay(FURL());
	SimWorld->BeginPlay();
	if (AWorldSettings* WS = SimWorld->GetWorldSettings())
	{
		WS->NotifyBeginPlay();
	}

	// Spawn a local APlayerController at 350 cm so GetLocalViewerLocation() + UpdateClothSimulation() run 100% identically to live PIE!
	if (APlayerController* ViewerPC = SimWorld->SpawnActor<APlayerController>(
		APlayerController::StaticClass(), FVector(350.f, 0.f, 170.f), FRotator(0.f, 180.f, 0.f)))
	{
		ViewerPC->SetInitialLocationAndRotation(FVector(350.f, 0.f, 170.f), FRotator(0.f, 180.f, 0.f));
	}

	// Lit matte-slate studio floor at Z = 0 + distant backdrop wall for crisp silhouette contrast
	// IMPORTANT: Spawn with deferred FTransform (scale BEFORE FinishSpawning) so Static physics body has exact 8000x8000x100 cm box!
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (Cube)
	{
		const FTransform FloorTf(FRotator::ZeroRotator, FVector(1200.f, -800.f, -50.f), FVector(80.f, 80.f, 1.f));
		if (AStaticMeshActor* Floor = SimWorld->SpawnActorDeferred<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FloorTf))
		{
			UStaticMeshComponent* FMC = Floor->GetStaticMeshComponent();
			FMC->SetMobility(EComponentMobility::Movable);
			FMC->SetStaticMesh(Cube);
			FMC->SetCollisionProfileName(TEXT("BlockAll"));
			FMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			if (BaseMat)
			{
				if (UMaterialInstanceDynamic* Mid = FMC->CreateDynamicMaterialInstance(0, BaseMat))
				{
					Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.32f, 0.34f, 0.36f, 1.f));
				}
			}
			Floor->FinishSpawning(FloorTf);
			FMC->RecreatePhysicsState();
		}
		const FTransform WallTf(FRotator::ZeroRotator, FVector(-400.f, -800.f, 900.f), FVector(0.5f, 120.f, 40.f));
		if (AStaticMeshActor* Wall = SimWorld->SpawnActorDeferred<AStaticMeshActor>(AStaticMeshActor::StaticClass(), WallTf))
		{
			UStaticMeshComponent* WMC = Wall->GetStaticMeshComponent();
			WMC->SetMobility(EComponentMobility::Movable);
			WMC->SetStaticMesh(Cube);
			WMC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			if (BaseMat)
			{
				if (UMaterialInstanceDynamic* Mid = WMC->CreateDynamicMaterialInstance(0, BaseMat))
				{
					// Bright sky-blue backdrop so ANY dark floating cloth/mesh in mid-air pops with 100% contrast!
					Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.55f, 0.64f, 0.78f, 1.f));
				}
			}
			Wall->FinishSpawning(WallTf);
		}
	}

	// Studio 3-point lighting + SkyLight + Manual Exposure
	if (ADirectionalLight* Sun = SimWorld->SpawnActor<ADirectionalLight>(
		ADirectionalLight::StaticClass(), FVector(0.f, 0.f, 1200.f), FRotator(-38.f, -132.f, 0.f)))
	{
		if (UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(Sun->GetLightComponent()))
		{
			LC->SetMobility(EComponentMobility::Movable);
			LC->SetIntensity(4.0f);
			LC->SetLightColor(FLinearColor(1.f, 0.96f, 0.91f));
			LC->SetCastShadows(true);
		}
	}
	if (ADirectionalLight* Fill = SimWorld->SpawnActor<ADirectionalLight>(
		ADirectionalLight::StaticClass(), FVector(0.f, 0.f, 1200.f), FRotator(-24.f, 52.f, 0.f)))
	{
		if (UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(Fill->GetLightComponent()))
		{
			LC->SetMobility(EComponentMobility::Movable);
			LC->SetIntensity(1.9f);
			LC->SetLightColor(FLinearColor(0.80f, 0.87f, 1.f));
			LC->SetCastShadows(false);
		}
	}
	if (ASkyLight* Sky = SimWorld->SpawnActor<ASkyLight>(
		ASkyLight::StaticClass(), FVector(0.f, 0.f, 900.f), FRotator::ZeroRotator))
	{
		if (USkyLightComponent* SC = Sky->GetLightComponent())
		{
			SC->SetMobility(EComponentMobility::Movable);
			SC->SetIntensity(0.95f);
			if (UTextureCube* EnvCube = LoadObject<UTextureCube>(nullptr, TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment.T_StudioEnvironment")))
			{
				SC->SourceType = ESkyLightSourceType::SLS_SpecifiedCubemap;
				SC->SetCubemap(EnvCube);
			}
			SC->RecaptureSky();
		}
	}

	UTextureRenderTarget2D* RT = UKismetRenderingLibrary::CreateRenderTarget2D(SimWorld, 960, 540, RTF_RGBA8_SRGB);
	ASceneCapture2D* CapActor = SimWorld->SpawnActor<ASceneCapture2D>(
		ASceneCapture2D::StaticClass(), FVector(500.f, 0.f, 180.f), FRotator::ZeroRotator);
	USceneCaptureComponent2D* Cap = CapActor ? CapActor->GetCaptureComponent2D() : nullptr;
	if (Cap && RT)
	{
		Cap->TextureTarget = RT;
		Cap->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
		Cap->bCaptureEveryFrame = false;
		Cap->bCaptureOnMovement = false;
		Cap->bAlwaysPersistRenderingState = true;
		Cap->PostProcessSettings.bOverride_AutoExposureMethod = true;
		Cap->PostProcessSettings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
		Cap->PostProcessSettings.bOverride_AutoExposureBias = true;
		Cap->PostProcessSettings.AutoExposureBias = 11.45f;
		Cap->PostProcessSettings.bOverride_BloomIntensity = true;
		Cap->PostProcessSettings.BloomIntensity = 0.20f;
	}

	auto Shoot = [&](const FVector& Eye, const FVector& LookAt, const FString& FileName, float FovDeg)
	{
		if (!Cap || !RT) return;
		SimWorld->SendAllEndOfFrameUpdates();
		FlushRenderingCommands();
		const FRotator Rot = UKismetMathLibrary::FindLookAtRotation(Eye, LookAt);
		CapActor->SetActorLocationAndRotation(Eye, Rot, false, nullptr, ETeleportType::TeleportPhysics);
		Cap->FOVAngle = FovDeg;
		for (int32 K = 0; K < 3; ++K)
		{
			Cap->CaptureScene();
			FlushRenderingCommands();
		}
		UKismetRenderingLibrary::ExportRenderTarget(SimWorld, RT, OutDir, FileName);
		UE_LOG(LogTemp, Display, TEXT("CW_D3D12_SHOT saved=%s/%s"), *OutDir, *FileName);
	};

	// Spawn at REAL non-zero world coordinates (1200, -800, 147.2) with non-zero Yaw=-142 deg so world/rotation bugs never hide!
	const FVector SpawnBase(1200.f, -800.f, 147.2f);
	const FRotator SpawnRot(0.f, -142.f, 0.f);
	FActorSpawnParameters Spawn;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AChainWatcherMonster* Monster = static_cast<AChainWatcherMonster*>(SimWorld->SpawnActor<AEyelessWatcherMonster>(
		AEyelessWatcherMonster::StaticClass(), SpawnBase, SpawnRot, Spawn));
	// Respect bReproduceV38SuspendedCloth so Case A shows REAL V38 Chaos Cloth bug on solid floor,
	// while Case B tests full V4.2 CorpseFollow + mid-combat Attack + frozen LOD0/1/2 switching!
	GChainWatcherQASimulateV38ClothBug = bReproduceV38SuspendedCloth;
	if (IConsoleVariable* SkinCacheCV = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SkinCache.Mode")))
	{
		UE_LOG(LogTemp, Display, TEXT("CW_FORENSIC_CVAR r.SkinCache.Mode=%d"), SkinCacheCV->GetInt());
	}
	bool bOk = false;
	if (Monster && Monster->GetMesh())
	{
		Monster->RegisterAllActorTickFunctions(true, true);
		Monster->SetActorTickEnabled(true);
		Monster->EnsureAssetsLoaded();

		USkeletalMeshComponent* Mesh = Monster->GetMesh();
		// Enable editor/commandlet cloth updates & recreate cloth actors so UE 5.8 Chaos Cloth genuinely instantiates & ticks!
		Mesh->SetUpdateClothInEditor(true);
		Mesh->bDisableClothSimulation = false;
		Mesh->SetAllowClothActors(true);
		Mesh->RecreateClothingActors();
		constexpr float Dt = 1.f / 60.f;

		auto DumpAllBonesAndBounds = [&](const TCHAR* Tag)
		{
			const FVector Pel = MonsterRagdollPhysics::BoneWorldTransform(Mesh, TEXT("pelvis")).GetLocation();
			double MaxDist = 0.0;
			FName FarBone = NAME_None;
			FVector FarPos = FVector::ZeroVector;
			double MaxNonRootScale = 0.0;
			FName BigScaleBone = NAME_None;
			const int32 NB = Mesh->GetNumBones();
			for (int32 Bi = 0; Bi < NB; ++Bi)
			{
				const FName BN = Mesh->GetBoneName(Bi);
				const FTransform BT = Mesh->GetBoneTransform(Bi);
				const double Sc = BT.GetScale3D().GetAbsMax();
				if (Bi > 0 && Sc > MaxNonRootScale) { MaxNonRootScale = Sc; BigScaleBone = BN; }
				const double D = FVector::Distance(BT.GetLocation(), Pel);
				if (Bi > 0 && D > MaxDist) { MaxDist = D; FarBone = BN; FarPos = BT.GetLocation(); }
			}
			const FTransform RootBT = Mesh->GetBoneTransform(0);
			const FTransform PelLocal = Mesh->GetBoneTransform(1, FTransform::Identity);
			UE_LOG(LogTemp, Display, TEXT("CW_FORENSIC [%s] actor=%s sk=%s cloths=%d lod_f=%d lod_p=%d sim=%d frz=%d pel=(%.1f,%.1f,%.1f) root0=(%.1f,%.1f,%.1f)s=(%.2f,%.2f,%.2f) far=%s(%.1fcm @ %.1f,%.1f,%.1f) maxNonRootScl=%s(%.3f) bounds_org=(%.1f,%.1f,%.1f) bounds_ext=(%.1f,%.1f,%.1f)"),
				Tag, *Monster->GetName(),
				Mesh->GetSkeletalMeshAsset() ? *Mesh->GetSkeletalMeshAsset()->GetName() : TEXT("NONE"),
				Mesh->GetSkeletalMeshAsset() ? Mesh->GetSkeletalMeshAsset()->GetMeshClothingAssets().Num() : -1,
				Mesh->GetForcedLOD(), Mesh->GetPredictedLODLevel(),
				Mesh->IsSimulatingPhysics() ? 1 : 0, Monster->bDeathCorpseFrozen ? 1 : 0,
				Pel.X, Pel.Y, Pel.Z,
				RootBT.GetLocation().X, RootBT.GetLocation().Y, RootBT.GetLocation().Z,
				RootBT.GetScale3D().X, RootBT.GetScale3D().Y, RootBT.GetScale3D().Z,
				*FarBone.ToString(), MaxDist, FarPos.X, FarPos.Y, FarPos.Z,
				*BigScaleBone.ToString(), MaxNonRootScale,
				Mesh->Bounds.Origin.X, Mesh->Bounds.Origin.Y, Mesh->Bounds.Origin.Z,
				Mesh->Bounds.BoxExtent.X, Mesh->Bounds.BoxExtent.Y, Mesh->Bounds.BoxExtent.Z);
		};

		auto LogClothSimData = [&](const TCHAR* Stage)
		{
			TMap<int32, FClothSimulData> SimMap;
			FMatrix ClothL2W = FMatrix::Identity;
			float OutBlendW = 0.f;
			Mesh->GetUpdateClothSimulationData_AnyThread(SimMap, ClothL2W, OutBlendW);
			if (SimMap.IsEmpty())
			{
				UE_LOG(LogTemp, Display, TEXT("CW_CLOTH_SIM [%s] mode=%s entries=0 out_blend=%.2f cloth_w=%.2f susp=%d allow=%d inst=%d"),
					Stage, bReproduceV38SuspendedCloth ? TEXT("V38_BUG") : TEXT("V39_FIX"),
					OutBlendW, Mesh->ClothBlendWeight, Mesh->IsClothingSimulationSuspended() ? 1 : 0, Mesh->GetAllowClothActors() ? 1 : 0,
					Mesh->GetClothingSimulationInstances().Num());
				return;
			}
			const FTransform MeshToWorld = Mesh->GetComponentTransform();
			for (const auto& Pair : SimMap)
			{
				const FClothSimulData& D = Pair.Value;
				const FTransform C2L = D.ComponentRelativeTransform;
				const FTransform ClothToWorld = C2L * MeshToWorld;
				FBox WorldBox(ForceInit);
				for (const FVector3f& P : D.Positions)
				{
					WorldBox += ClothToWorld.TransformPosition(FVector(P));
				}
				const FVector Span = WorldBox.IsValid ? WorldBox.GetSize() : FVector::ZeroVector;
				UE_LOG(LogTemp, Display, TEXT("CW_CLOTH_SIM [%s] mode=%s idx=%d npos=%d out_blend=%.2f cloth_w=%.2f susp=%d allow=%d c2l_loc=(%.1f,%.1f,%.1f) c2l_scl=(%.2f,%.2f,%.2f) wmin=(%.1f,%.1f,%.1f) wmax=(%.1f,%.1f,%.1f) wspan=(%.1f,%.1f,%.1f)"),
					Stage, bReproduceV38SuspendedCloth ? TEXT("V38_BUG") : TEXT("V39_FIX"),
					Pair.Key, D.Positions.Num(), OutBlendW,
					Mesh->ClothBlendWeight, Mesh->IsClothingSimulationSuspended() ? 1 : 0, Mesh->GetAllowClothActors() ? 1 : 0,
					C2L.GetLocation().X, C2L.GetLocation().Y, C2L.GetLocation().Z,
					C2L.GetScale3D().X, C2L.GetScale3D().Y, C2L.GetScale3D().Z,
					WorldBox.Min.X, WorldBox.Min.Y, WorldBox.Min.Z,
					WorldBox.Max.X, WorldBox.Max.Y, WorldBox.Max.Z,
					Span.X, Span.Y, Span.Z);
			}
		};

		if (GShaderCompilingManager)
		{
			GShaderCompilingManager->FinishAllCompilation();
		}

		// Point SceneCapture2D at the monster during ticking so WasRecentlyRendered() stays TRUE (100% real PIE cloth pipeline!)
		const FVector WatchEye = SpawnBase + FVector(480.f, -260.f, 40.f);
		if (CapActor && Cap)
		{
			CapActor->SetActorLocationAndRotation(WatchEye, UKismetMathLibrary::FindLookAtRotation(WatchEye, SpawnBase), false, nullptr, ETeleportType::TeleportPhysics);
			Cap->FOVAngle = 56.f;
		}

		// 1) Alive warm-up 60 frames (1.00s) WITH real render frames so Chaos Cloth genuinely ticks & drapes!
		for (int32 I = 0; I < 60; ++I)
		{
			++GFrameCounter;
			FApp::SetDeltaTime(Dt);
			SimWorld->Tick(LEVELTICK_All, Dt);
			if ((I % 3) == 0 && Cap)
			{
				SimWorld->SendAllEndOfFrameUpdates();
				Cap->CaptureScene();
			}
		}
		const FVector LivePel = MonsterRagdollPhysics::BoneWorldTransform(Mesh, TEXT("pelvis")).GetLocation();
		UE_LOG(LogTemp, Display, TEXT("CW_D3D12_ALIVE mode=%s cloth_w=%.2f cloth_susp=%d cloth_allow=%d forced_lod=%d pred_lod=%d pel=(%.1f,%.1f,%.1f) bounds_org=(%.1f,%.1f,%.1f) bounds_ext=(%.1f,%.1f,%.1f)"),
			bReproduceV38SuspendedCloth ? TEXT("V38_BUG") : TEXT("V39_FIX"),
			Mesh->ClothBlendWeight, Mesh->IsClothingSimulationSuspended() ? 1 : 0, Mesh->GetAllowClothActors() ? 1 : 0,
			Mesh->GetForcedLOD(), Mesh->GetPredictedLODLevel(),
			LivePel.X, LivePel.Y, LivePel.Z,
			Mesh->Bounds.Origin.X, Mesh->Bounds.Origin.Y, Mesh->Bounds.Origin.Z,
			Mesh->Bounds.BoxExtent.X, Mesh->Bounds.BoxExtent.Y, Mesh->Bounds.BoxExtent.Z);
		LogClothSimData(TEXT("ALIVE"));

		const FString Prefix = bReproduceV38SuspendedCloth ? TEXT("v38bug_") : TEXT("v39fix_");
		Shoot(SpawnBase + FVector(380.f, -160.f, 8.f), SpawnBase + FVector(0.f, 0.f, -17.f), Prefix + TEXT("01_alive_cloth_front.png"), 52.f);
		Shoot(SpawnBase + FVector(210.f, -55.f, -32.f), SpawnBase + FVector(0.f, 0.f, -37.f), Prefix + TEXT("02_alive_cloth_crotch.png"), 42.f);

		// 2) Exercise REAL combat attacks (AttackLanternWhip + AttackGroundSlam + Stagger) before lethal kill!
		if (!bReproduceV38SuspendedCloth)
		{
			Monster->ActiveAttackKind = EChainWatcherAttackKind::GroundSlamAOE;
			Monster->SetState(EChainWatcherState::Attack);
			for (int32 K = 0; K < 45; ++K)
			{
				++GFrameCounter;
				FApp::SetDeltaTime(Dt);
				SimWorld->Tick(LEVELTICK_All, Dt);
				if ((K % 3) == 0 && Cap) { SimWorld->SendAllEndOfFrameUpdates(); Cap->CaptureScene(); }
			}
			Monster->ActiveAttackKind = EChainWatcherAttackKind::LanternWhipSweep;
			Monster->SetState(EChainWatcherState::Idle);
			Monster->SetState(EChainWatcherState::Attack);
			for (int32 K = 0; K < 25; ++K)
			{
				++GFrameCounter;
				FApp::SetDeltaTime(Dt);
				SimWorld->Tick(LEVELTICK_All, Dt);
				if ((K % 3) == 0 && Cap) { SimWorld->SendAllEndOfFrameUpdates(); Cap->CaptureScene(); }
			}
		}
		// Apply a non-lethal combat hit first, then lethal FPointDamageEvent mid-combat!
		FHitResult Hit1;
		Hit1.BoneName = TEXT("spine_02");
		Hit1.ImpactPoint = SpawnBase + FVector(0.f, 0.f, 40.f);
		FPointDamageEvent NonLethalPt(400.f, Hit1, FVector(0.86f, 0.51f, 0.04f), nullptr);
		Monster->TakeDamage(400.f, NonLethalPt, nullptr, nullptr);
		for (int32 K = 0; K < 12; ++K)
		{
			++GFrameCounter;
			FApp::SetDeltaTime(Dt);
			SimWorld->Tick(LEVELTICK_All, Dt);
		}
		DumpAllBonesAndBounds(TEXT("PRE_KILL"));

		FHitResult HitLethal;
		HitLethal.BoneName = TEXT("pelvis");
		HitLethal.ImpactPoint = SpawnBase;
		FPointDamageEvent LethalEvent(Monster->MaxHealth * 4.f, HitLethal, FVector(0.86f, 0.51f, 0.04f), nullptr);
		Monster->TakeDamage(Monster->MaxHealth * 4.f, LethalEvent, nullptr, nullptr);
		DumpAllBonesAndBounds(TEXT("KILL_FRAME0"));

		bool bShotPreRag = false;
		bool bShotMidRag = false;
		bool bShotFrozen = false;
		for (int32 Frame = 1; Frame <= 380; ++Frame)
		{
			++GFrameCounter;
			FApp::SetDeltaTime(Dt);
			SimWorld->Tick(LEVELTICK_All, Dt);
			if ((Frame % 3) == 0 && Cap)
			{
				SimWorld->SendAllEndOfFrameUpdates();
				Cap->CaptureScene();
			}

			if (!bShotPreRag && Frame == 30)
			{
				bShotPreRag = true;
				const FVector P = MonsterRagdollPhysics::BoneWorldTransform(Mesh, TEXT("pelvis")).GetLocation();
				LogClothSimData(TEXT("PRERAG"));
				DumpAllBonesAndBounds(TEXT("PRERAG"));
				Shoot(FVector(P.X + 420.f, P.Y - 260.f, 180.f), FVector(P.X, P.Y, 115.f), Prefix + TEXT("03_death_preragdoll.png"), 56.f);
			}
			if (!bShotMidRag && Monster->bDeathRagdollActive && Frame == 96)
			{
				bShotMidRag = true;
				const FVector P = MonsterRagdollPhysics::BoneWorldTransform(Mesh, TEXT("pelvis")).GetLocation();
				LogClothSimData(TEXT("MIDRAG"));
				DumpAllBonesAndBounds(TEXT("MIDRAG"));
				Shoot(FVector(P.X + 520.f, P.Y - 340.f, 220.f), FVector(P.X, P.Y, 145.f), Prefix + TEXT("04_death_ragdoll_mid.png"), 64.f);
			}
			if (Monster->bDeathCorpseFrozen && !bShotFrozen)
			{
				bShotFrozen = true;
				// Tick 90 more frames (1.5s) after freeze so UHumanoidRagdollBudget::UpdateFrozenLODs fires multiple times!
				for (int32 K = 0; K < 90; ++K)
				{
					++GFrameCounter;
					FApp::SetDeltaTime(Dt);
					SimWorld->Tick(LEVELTICK_All, Dt);
					if ((K % 15) == 0 && Cap)
					{
						SimWorld->SendAllEndOfFrameUpdates();
						Cap->CaptureScene();
					}
				}
				LogClothSimData(TEXT("FROZEN"));
				DumpAllBonesAndBounds(TEXT("FROZEN_PLUS_1500MS"));

				const FVector Pel = MonsterRagdollPhysics::BoneWorldTransform(Mesh, TEXT("pelvis")).GetLocation();
				const FVector Hd  = MonsterRagdollPhysics::BoneWorldTransform(Mesh, TEXT("head")).GetLocation();
				const FVector Mid = (Pel + Hd) * 0.5;
				const FTransform RootTf = Mesh->GetBoneTransform(0);
				const FTransform MeshTf = Mesh->GetComponentTransform();
				UE_LOG(LogTemp, Display, TEXT("CW_D3D12_FROZEN_DIAG pel=(%.1f,%.1f,%.1f) hd=(%.1f,%.1f,%.1f) root001_loc=(%.1f,%.1f,%.1f) root001_scl=(%.1f,%.1f,%.1f) mesh_loc=(%.1f,%.1f,%.1f) mesh_rot=(%.1f,%.1f,%.1f) bounds_org=(%.1f,%.1f,%.1f) bounds_ext=(%.1f,%.1f,%.1f)"),
					Pel.X, Pel.Y, Pel.Z, Hd.X, Hd.Y, Hd.Z,
					RootTf.GetLocation().X, RootTf.GetLocation().Y, RootTf.GetLocation().Z,
					RootTf.GetScale3D().X, RootTf.GetScale3D().Y, RootTf.GetScale3D().Z,
					MeshTf.GetLocation().X, MeshTf.GetLocation().Y, MeshTf.GetLocation().Z,
					MeshTf.Rotator().Pitch, MeshTf.Rotator().Yaw, MeshTf.Rotator().Roll,
					Mesh->Bounds.Origin.X, Mesh->Bounds.Origin.Y, Mesh->Bounds.Origin.Z,
					Mesh->Bounds.BoxExtent.X, Mesh->Bounds.BoxExtent.Y, Mesh->Bounds.BoxExtent.Z);

				// Dump every UPrimitiveComponent & every BodyInstance bounds to pinpoint ANY outlier!
				TArray<UPrimitiveComponent*> Prims;
				Monster->GetComponents<UPrimitiveComponent>(Prims);
				for (UPrimitiveComponent* PC : Prims)
				{
					if (!PC) continue;
					UE_LOG(LogTemp, Display, TEXT("CW_D3D12_PRIM name=%s vis=%d hidden=%d loc=(%.1f,%.1f,%.1f) borg=(%.1f,%.1f,%.1f) bext=(%.1f,%.1f,%.1f)"),
						*PC->GetName(), PC->IsVisible() ? 1 : 0, PC->bHiddenInGame ? 1 : 0,
						PC->GetComponentLocation().X, PC->GetComponentLocation().Y, PC->GetComponentLocation().Z,
						PC->Bounds.Origin.X, PC->Bounds.Origin.Y, PC->Bounds.Origin.Z,
						PC->Bounds.BoxExtent.X, PC->Bounds.BoxExtent.Y, PC->Bounds.BoxExtent.Z);
				}
				for (const FBodyInstance* BI : Mesh->Bodies)
				{
					if (!BI || !BI->BodySetup.IsValid()) continue;
					const FBox BB = BI->GetBodyBounds();
					const FVector BExt = BB.GetExtent();
					if (BExt.GetMax() > 60.f || BB.Max.Z > 60.f || BB.Min.Z < -30.f)
					{
						UE_LOG(LogTemp, Warning, TEXT("CW_D3D12_BIGBODY bone=%s sim=%d min=(%.1f,%.1f,%.1f) max=(%.1f,%.1f,%.1f) ext=(%.1f,%.1f,%.1f)"),
							*BI->BodySetup->BoneName.ToString(), BI->IsInstanceSimulatingPhysics() ? 1 : 0,
							BB.Min.X, BB.Min.Y, BB.Min.Z, BB.Max.X, BB.Max.Y, BB.Max.Z, BExt.X, BExt.Y, BExt.Z);
					}
				}

				// 4 decisive frozen-corpse camera views: Wide 3/4 (sky up to Z=600cm), Wide Side, Macro Crotch Close-Up, Overhead Top-Down!
				Shoot(FVector(Mid.X + 540.f, Mid.Y - 380.f, 220.f), FVector(Mid.X, Mid.Y, 130.f), Prefix + TEXT("05_frozen_wide_3quarter.png"), 64.f);
				Shoot(FVector(Mid.X + 40.f,  Mid.Y - 620.f, 185.f), FVector(Mid.X, Mid.Y, 130.f), Prefix + TEXT("06_frozen_wide_side.png"), 62.f);
				Shoot(FVector(Pel.X + 135.f, Pel.Y - 120.f, 105.f), FVector(Pel.X, Pel.Y, 14.f),  Prefix + TEXT("07_frozen_crotch_closeup.png"), 42.f);
				Shoot(FVector(Mid.X + 20.f,  Mid.Y - 15.f,  460.f), FVector(Mid.X, Mid.Y, 10.f),  Prefix + TEXT("08_frozen_topdown.png"), 52.f);

				// ALSO test frozen corpse LOD1 & LOD2 switching (reproducing UHumanoidRagdollBudget::UpdateFrozenLODs!)
				if (!bReproduceV38SuspendedCloth)
				{
					for (int32 TestLod = 1; TestLod <= 2; ++TestLod)
					{
						Mesh->SetForcedLOD(TestLod + 1);
						Mesh->UpdateLODStatus();
						Mesh->bEnableUpdateRateOptimizations = false;
						Mesh->TickAnimation(0.f, false);
						Mesh->RefreshBoneTransforms();
						DumpAllBonesAndBounds(TestLod == 1 ? TEXT("FROZEN_LOD1") : TEXT("FROZEN_LOD2"));
						Shoot(FVector(Mid.X + 540.f, Mid.Y - 380.f, 220.f), FVector(Mid.X, Mid.Y, 130.f),
							FString::Printf(TEXT("%s09_frozen_LOD%d.png"), *Prefix, TestLod), 64.f);
					}
					Mesh->SetForcedLOD(0);
				}
				bOk = true;
				break;
			}
		}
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
	UE_LOG(LogTemp, Display, TEXT("CW_D3D12_QA_DONE ok=%d"), bOk ? 1 : 0);
	return bOk;
#else
	(void)OutDir;
	(void)bReproduceV38SuspendedCloth;
	return false;
#endif
}

// ============================================================================
// AChainWatcherSlamVFX — Client-Only Reused Purple Shockwave VFX (+0.00 MB VRAM)
// ============================================================================
AChainWatcherSlamVFX::AChainWatcherSlamVFX()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;
	SetActorEnableCollision(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	auto ConfigVfxPrim = [](UPrimitiveComponent* Comp, float CullDist)
	{
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetGenerateOverlapEvents(false);
		Comp->SetCanEverAffectNavigation(false);
		Comp->SetCastShadow(false);
		Comp->bReceivesDecals = false;
		Comp->SetVisibleInRayTracing(false);
		Comp->bAffectDistanceFieldLighting = false;
		Comp->bAffectDynamicIndirectLighting = false;
		Comp->SetCullDistance(CullDist);
	};

	PrimaryWaveRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PrimaryWaveRing"));
	PrimaryWaveRing->SetupAttachment(Root);
	ConfigVfxPrim(PrimaryWaveRing, 5800.f);
	PrimaryWaveRing->SetTranslucentSortPriority(3);
	PrimaryWaveRing->SetVisibility(false);

	TrailingWaveRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TrailingWaveRing"));
	TrailingWaveRing->SetupAttachment(Root);
	ConfigVfxPrim(TrailingWaveRing, 5800.f);
	TrailingWaveRing->SetTranslucentSortPriority(4);
	TrailingWaveRing->SetVisibility(false);

	CrestRing3D = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CrestRing3D"));
	CrestRing3D->SetupAttachment(Root);
	ConfigVfxPrim(CrestRing3D, 5800.f);
	CrestRing3D->SetTranslucentSortPriority(6);
	CrestRing3D->SetVisibility(false);

	CrackDecal = CreateDefaultSubobject<UDecalComponent>(TEXT("CrackDecal"));
	CrackDecal->SetupAttachment(Root);
	CrackDecal->SetFadeScreenSize(0.001f);
	CrackDecal->SetVisibility(false);

	RockChunks = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RockChunks"));
	RockChunks->SetupAttachment(Root);
	ConfigVfxPrim(RockChunks, 4600.f);
	RockChunks->SetVisibility(false);

	DustPlumes = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DustPlumes"));
	DustPlumes->SetupAttachment(Root);
	ConfigVfxPrim(DustPlumes, 5200.f);
	DustPlumes->NumCustomDataFloats = 1;
	DustPlumes->SetTranslucentSortPriority(2);
	DustPlumes->SetVisibility(false);

	// ue5-lighting-workflow compliant unitless non-inverse-sq shadow-free purple ground flash (k = 7.0)
	FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlashLight"));
	FlashLight->SetupAttachment(Root);
	FlashLight->SetMobility(EComponentMobility::Movable);
	FlashLight->SetUseInverseSquaredFalloff(false);
	FlashLight->SetIntensityUnits(ELightUnits::Unitless);
	FlashLight->SetLightFalloffExponent(7.0f);
	FlashLight->SetCastShadows(false);
	FlashLight->SetCastVolumetricShadow(false);
	FlashLight->SetVolumetricScatteringIntensity(0.f);
	FlashLight->SetLightColor(FLinearColor(0.64f, 0.14f, 1.0f));
	FlashLight->SetIntensity(0.f);
	FlashLight->SetAttenuationRadius(520.f);
	FlashLight->SetSourceRadius(24.f);
	FlashLight->SetSoftSourceRadius(48.f);
	FlashLight->SetSpecularScale(0.28f);
	FlashLight->SetInverseExposureBlend(0.72f);
	FlashLight->MaxDrawDistance = 4800.f;
	FlashLight->MaxDistanceFadeRange = 700.f;
	FlashLight->SetVisibility(false);
}

void AChainWatcherSlamVFX::LaunchPurpleSlam(
	const FVector& Origin,
	const FVector& SurfaceNormal,
	float RadiusCM,
	float ShakeScale,
	const FVector& OverrideCameraLoc)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !GetWorld())
	{
		Destroy();
		return;
	}

	ImpactNormal = SurfaceNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	BlastRadiusCM = FMath::Clamp(RadiusCM, 140.f, 640.f);
	CachedAuditCamera = OverrideCameraLoc;
	Elapsed = 0.f;
	bLaunched = true;

	SetActorLocationAndRotation(Origin, FRotator::ZeroRotator);

	UStaticMesh* PlaneMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	UMaterialInterface* WaveMat = LoadObject<UMaterialInterface>(nullptr, CWReusedSlamWaveMat);
	UMaterialInterface* DustMat = LoadObject<UMaterialInterface>(nullptr, CWReusedSlamDustMat);
	UMaterialInterface* CrackMat = LoadObject<UMaterialInterface>(nullptr, CWReusedSlamCrackMat);
	UStaticMesh* RockMesh = LoadObject<UStaticMesh>(nullptr, CWReusedSlamRockMesh);
	UMaterialInterface* RockMat = LoadObject<UMaterialInterface>(nullptr, CWReusedSlamRockMat);
	UStaticMesh* CrestMesh = LoadObject<UStaticMesh>(nullptr, CWReusedImpactRingMesh);
	UMaterialInterface* RuptureMat = LoadObject<UMaterialInterface>(nullptr, CWReusedRuptureRingMat);

	const FRotator GroundRingRot = FRotationMatrix::MakeFromZ(ImpactNormal).Rotator();

	// 1) Primary expanding purple ground shockwave ring (reused M_SupportBeam_SlamWave recolored arcane purple!)
	bHasPrimaryWave = false;
	if (PrimaryWaveRing && PlaneMesh && WaveMat)
	{
		bHasPrimaryWave = true;
		PrimaryWaveRing->SetStaticMesh(PlaneMesh);
		PrimaryWaveRing->SetMaterial(0, WaveMat);
		PrimaryWaveRing->SetWorldLocationAndRotation(Origin + ImpactNormal * 12.f, GroundRingRot);
		PrimaryWaveMID = PrimaryWaveRing->CreateDynamicMaterialInstance(0, WaveMat);
		if (PrimaryWaveMID)
		{
			PrimaryWaveMID->SetVectorParameterValue(TEXT("WaveColor"), FLinearColor(1.65f, 0.44f, 2.75f, 1.f));
			PrimaryWaveMID->SetVectorParameterValue(TEXT("WaveDarkColor"), FLinearColor(0.36f, 0.05f, 0.88f, 1.f));
		}
	}

	// 2) Secondary trailing purple inner shockwave ripple (rotated +38 deg so radial filaments weave cleanly)
	bHasTrailingWave = false;
	if (TrailingWaveRing && PlaneMesh && WaveMat)
	{
		bHasTrailingWave = true;
		TrailingWaveRing->SetStaticMesh(PlaneMesh);
		TrailingWaveRing->SetMaterial(0, WaveMat);
		const FQuat YawSpin(ImpactNormal, FMath::DegreesToRadians(38.f));
		TrailingWaveRing->SetWorldLocationAndRotation(Origin + ImpactNormal * 15.f, (YawSpin * GroundRingRot.Quaternion()).Rotator());
		TrailingWaveMID = TrailingWaveRing->CreateDynamicMaterialInstance(0, WaveMat);
		if (TrailingWaveMID)
		{
			TrailingWaveMID->SetVectorParameterValue(TEXT("WaveColor"), FLinearColor(1.22f, 0.24f, 2.40f, 1.f));
			TrailingWaveMID->SetVectorParameterValue(TEXT("WaveDarkColor"), FLinearColor(0.24f, 0.03f, 0.66f, 1.f));
		}
	}

	// 3) 3D raised electric-violet shockwave crest (reused SM_RootseerLord_ImpactRing + M_RootseerLord_RuptureFX)
	bHasCrestRing = false;
	if (CrestRing3D && CrestMesh && RuptureMat)
	{
		bHasCrestRing = true;
		CrestRing3D->SetStaticMesh(CrestMesh);
		CrestRing3D->SetMaterial(0, RuptureMat);
		CrestRing3D->SetWorldLocationAndRotation(Origin + ImpactNormal * 3.f, GroundRingRot);
		CrestRingMID = CrestRing3D->CreateDynamicMaterialInstance(0, RuptureMat);
	}

	// 4) Ground fracture crater decal (thin 22cm projection prevents bleed onto monster/player legs)
	if (CrackDecal && CrackMat)
	{
		const float DecalR = FMath::Min(BlastRadiusCM * 0.84f, 340.f);
		CrackDecal->SetDecalMaterial(CrackMat);
		CrackDecal->DecalSize = FVector(22.f, DecalR, DecalR);
		FRotator DecalRot = FRotationMatrix::MakeFromX(-ImpactNormal).Rotator();
		DecalRot.Roll = FMath::FRandRange(-180.f, 180.f);
		CrackDecal->SetWorldLocationAndRotation(Origin + ImpactNormal * 2.f, DecalRot);
		CrackDecal->SetVisibility(true);
		CrackDecal->MarkRenderStateDirty();
		CrackMID = CrackDecal->CreateDynamicMaterialInstance();
	}

	// Local tangent frame on the impact surface
	const FVector TangentA = (FMath::Abs(ImpactNormal.Z) < 0.9f)
		? FVector::CrossProduct(ImpactNormal, FVector::UpVector).GetSafeNormal()
		: FVector::ForwardVector;
	const FVector TangentB = FVector::CrossProduct(ImpactNormal, TangentA).GetSafeNormal();
	const float RScale = FMath::Clamp(BlastRadiusCM / 220.f, 0.85f, 2.15f);

	// 5) Tumbling dark slate crater rubble chunks (ZERO blue crystal debris!)
	Rocks.Reset();
	if (RockChunks && RockMesh && RockMat)
	{
		RockChunks->SetStaticMesh(RockMesh);
		RockChunks->SetMaterial(0, RockMat);
		RockChunks->ClearInstances();
		constexpr int32 RockCount = 22;
		Rocks.Reserve(RockCount);
		for (int32 I = 0; I < RockCount; ++I)
		{
			const float Ang = (2.f * PI * float(I) / float(RockCount)) + FMath::FRandRange(-0.18f, 0.18f);
			const FVector Radial = TangentA * FMath::Cos(Ang) + TangentB * FMath::Sin(Ang);
			const bool bHeavy = (I % 3 == 0);
			FRockState R;
			R.StartOffset = Radial * FMath::FRandRange(18.f, 62.f) + ImpactNormal * FMath::FRandRange(4.f, 14.f);
			const float OutSpd = (bHeavy ? FMath::FRandRange(190.f, 360.f) : FMath::FRandRange(280.f, 520.f)) * FMath::Lerp(1.f, RScale, 0.55f);
			const float UpSpd = (bHeavy ? FMath::FRandRange(220.f, 360.f) : FMath::FRandRange(260.f, 440.f));
			R.Vel0 = Radial * OutSpd + ImpactNormal * UpSpd;
			R.Rot0 = FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f));
			R.AngVel = FRotator(FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f));
			const float Base = bHeavy ? FMath::FRandRange(0.75f, 1.25f) : FMath::FRandRange(0.38f, 0.72f);
			R.Scale = FVector(Base * FMath::FRandRange(0.85f, 1.25f), Base * FMath::FRandRange(0.80f, 1.20f), Base * FMath::FRandRange(0.70f, 1.15f));
			R.GroundLocalZ = 5.5f * Base;
			Rocks.Add(R);
			RockChunks->AddInstance(FTransform(R.Rot0, R.StartOffset, R.Scale), false);
		}
	}

	// 6) Purple-tinted billowing stone-ash dust clouds (reused M_SupportBeam_SlamDust MID!)
	Dusts.Reset();
	bHasDustMat = false;
	if (DustPlumes && PlaneMesh && DustMat)
	{
		bHasDustMat = true;
		DustPlumes->SetStaticMesh(PlaneMesh);
		DustPlumes->SetMaterial(0, DustMat);
		DustMID = DustPlumes->CreateDynamicMaterialInstance(0, DustMat);
		if (DustMID)
		{
			DustMID->SetVectorParameterValue(TEXT("DustTint"), FLinearColor(0.56f, 0.28f, 0.82f, 1.f));
			DustMID->SetVectorParameterValue(TEXT("DustTintDark"), FLinearColor(0.18f, 0.08f, 0.34f, 1.f));
			DustMID->SetScalarParameterValue(TEXT("DustOpacity"), 0.74f);
		}
		DustPlumes->ClearInstances();
		constexpr int32 RingPlumes = 14;
		constexpr int32 CrownPlumes = 4;
		constexpr int32 DustCount = RingPlumes + CrownPlumes;
		Dusts.Reserve(DustCount);
		for (int32 I = 0; I < DustCount; ++I)
		{
			FDustState D;
			if (I < RingPlumes)
			{
				const float Ang = (2.f * PI * float(I) / float(RingPlumes)) + FMath::FRandRange(-0.16f, 0.16f);
				D.Dir = (TangentA * FMath::Cos(Ang) + TangentB * FMath::Sin(Ang)).GetSafeNormal();
				const bool bOuter = ((I % 2) == 1);
				D.StartOffset = D.Dir * (bOuter ? FMath::FRandRange(75.f, 150.f) : FMath::FRandRange(28.f, 68.f))
					+ ImpactNormal * FMath::FRandRange(14.f, 28.f);
				D.Speed = (bOuter ? FMath::FRandRange(340.f, 520.f) : FMath::FRandRange(220.f, 380.f)) * FMath::Lerp(1.f, RScale, 0.65f);
				D.RiseSpeed = FMath::FRandRange(60.f, 120.f);
				D.SizeStart = FMath::FRandRange(64.f, 94.f);
				D.SizeEnd = FMath::FRandRange(155.f, 225.f);
				D.Life = FMath::FRandRange(0.90f, 1.30f);
				D.Delay = bOuter ? FMath::FRandRange(0.02f, 0.07f) : FMath::FRandRange(0.f, 0.04f);
			}
			else
			{
				const float Ang = 2.f * PI * float(I - RingPlumes) / float(CrownPlumes) + 0.35f;
				D.Dir = (TangentA * FMath::Cos(Ang) + TangentB * FMath::Sin(Ang)).GetSafeNormal();
				D.StartOffset = D.Dir * FMath::FRandRange(14.f, 40.f) + ImpactNormal * FMath::FRandRange(18.f, 36.f);
				D.Speed = FMath::FRandRange(60.f, 140.f);
				D.RiseSpeed = FMath::FRandRange(140.f, 215.f);
				D.SizeStart = FMath::FRandRange(72.f, 100.f);
				D.SizeEnd = FMath::FRandRange(175.f, 240.f);
				D.Life = FMath::FRandRange(1.00f, 1.38f);
				D.Delay = 0.01f;
			}
			D.Roll0 = FMath::FRandRange(-180.f, 180.f);
			D.RollVel = FMath::FRandRange(-36.f, 36.f);
			Dusts.Add(D);
			const int32 Idx = DustPlumes->AddInstance(FTransform(FRotator::ZeroRotator, D.StartOffset, FVector(0.01f)), false);
			DustPlumes->SetCustomDataValue(Idx, 0, 0.f, false);
		}
	}

	// 7) Purple ground flash light positioning
	if (FlashLight)
	{
		FlashLight->SetRelativeLocation(ImpactNormal * 72.f);
		FlashLight->SetAttenuationRadius(FMath::Clamp(BlastRadiusCM * 1.15f, 320.f, 680.f));
		FlashLight->SetVisibility(true);
	}

	// 8) Distance-attenuated radial camera shake for nearby local players (skipped in deterministic audit capture)
	if (ShakeScale > KINDA_SMALL_NUMBER && OverrideCameraLoc.IsNearlyZero())
	{
		const float ShakeRange = 1450.f;
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		{
			if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
			{
				const float Dist = FVector::Dist(PC->PlayerCameraManager->GetCameraLocation(), Origin);
				if (Dist < ShakeRange)
				{
					const float Falloff = FMath::Pow(1.f - Dist / ShakeRange, 1.35f);
					PC->PlayerCameraManager->StartCameraShake(UBellowSacCameraShake::StaticClass(), ShakeScale * Falloff);
				}
			}
		}
	}

	auto ResolveLocalViewLoc = [this, &Origin]() -> FVector
	{
		if (!CachedAuditCamera.IsNearlyZero()) return CachedAuditCamera;
		double BestDistSq = DBL_MAX;
		FVector BestLoc = FVector::ZeroVector;
		bool bFound = false;
		if (const UWorld* World = GetWorld())
		{
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
				{
					const FVector CamLoc = PC->PlayerCameraManager->GetCameraLocation();
					const double DSq = FVector::DistSquared(CamLoc, Origin);
					if (DSq < BestDistSq)
					{
						BestDistSq = DSq;
						BestLoc = CamLoc;
						bFound = true;
					}
				}
			}
		}
		return bFound ? BestLoc : (Origin + FVector(380.f, -220.f, 180.f));
	};

	UpdateVisuals(0.016f, ResolveLocalViewLoc());
	SetLifeSpan(3.2f);
}

void AChainWatcherSlamVFX::EvaluateAtAgeForAudit(float AgeSeconds, const FVector& CameraLoc)
{
	if (!bLaunched) return;
	Elapsed = FMath::Max(0.f, AgeSeconds);
	CachedAuditCamera = CameraLoc;
	UpdateVisuals(Elapsed, CameraLoc);
}

void AChainWatcherSlamVFX::UpdateVisuals(float AgeSeconds, const FVector& ViewLoc)
{
	const FVector Origin = GetActorLocation();

	// 1) Primary purple shockwave ring (0.00 -> 0.58s, sweeping full 460+ cm AOE reach!)
	if (PrimaryWaveRing && PrimaryWaveMID && bHasPrimaryWave)
	{
		constexpr float WaveDur = 0.58f;
		if (AgeSeconds <= WaveDur)
		{
			const float U = FMath::Clamp(AgeSeconds / WaveDur, 0.f, 1.f);
			const float Ease = 1.f - FMath::Pow(1.f - U, 2.35f);
			const float CurR = FMath::Lerp(38.f, BlastRadiusCM * 1.12f, Ease);
			const float S = (CurR * 2.f) / 100.f; // BasicShapes/Plane is 100x100 cm
			PrimaryWaveRing->SetVisibility(true);
			PrimaryWaveRing->SetWorldScale3D(FVector(S, S, 1.f));
			const float Alpha = (1.f - FMath::SmoothStep(0.18f, 1.f, U)) * 0.96f;
			PrimaryWaveMID->SetScalarParameterValue(TEXT("WaveAlpha"), Alpha);
			PrimaryWaveMID->SetScalarParameterValue(TEXT("GlowScale"), FMath::Lerp(2.45f, 0.95f, U));
		}
		else
		{
			PrimaryWaveRing->SetVisibility(false);
		}
	}

	// 2) Secondary trailing inner purple shockwave ripple (+0.085s delay -> 0.64s)
	if (TrailingWaveRing && TrailingWaveMID && bHasTrailingWave)
	{
		constexpr float Delay2 = 0.085f;
		constexpr float Dur2 = 0.55f;
		const float T2 = AgeSeconds - Delay2;
		if (T2 > 0.f && T2 <= Dur2)
		{
			const float U2 = FMath::Clamp(T2 / Dur2, 0.f, 1.f);
			const float Ease2 = 1.f - FMath::Pow(1.f - U2, 2.2f);
			const float CurR2 = FMath::Lerp(28.f, BlastRadiusCM * 0.80f, Ease2);
			const float S2 = (CurR2 * 2.f) / 100.f;
			TrailingWaveRing->SetVisibility(true);
			TrailingWaveRing->SetWorldScale3D(FVector(S2, S2, 1.f));
			const float Alpha2 = FMath::Clamp(T2 / 0.04f, 0.f, 1.f) * (1.f - FMath::SmoothStep(0.15f, 1.f, U2)) * 0.86f;
			TrailingWaveMID->SetScalarParameterValue(TEXT("WaveAlpha"), Alpha2);
			TrailingWaveMID->SetScalarParameterValue(TEXT("GlowScale"), FMath::Lerp(1.95f, 0.72f, U2));
		}
		else
		{
			TrailingWaveRing->SetVisibility(false);
		}
	}

	// 3) 3D raised electric-violet shockwave crest (SM_RootseerLord_ImpactRing, native R = 100cm, H = 16cm)
	if (CrestRing3D && CrestRingMID && bHasCrestRing)
	{
		constexpr float CrestDur = 0.56f;
		if (AgeSeconds <= CrestDur)
		{
			const float Uc = FMath::Clamp(AgeSeconds / CrestDur, 0.f, 1.f);
			const float EaseC = 1.f - FMath::Pow(1.f - Uc, 2.4f);
			const float CurRC = FMath::Lerp(42.f, BlastRadiusCM * 1.04f, EaseC);
			const float Sxy = CurRC / 100.f;
			const float Sz = FMath::Lerp(0.75f, 2.25f, FMath::Sin(Uc * PI * 0.78f));
			const FQuat BaseQ = FRotationMatrix::MakeFromZ(ImpactNormal).ToQuat();
			const FQuat SpinQ(ImpactNormal, FMath::DegreesToRadians(AgeSeconds * 48.f));
			CrestRing3D->SetVisibility(true);
			CrestRing3D->SetWorldRotation((SpinQ * BaseQ).Rotator());
			CrestRing3D->SetWorldScale3D(FVector(Sxy, Sxy, Sz));
			CrestRingMID->SetScalarParameterValue(TEXT("Progress"), Uc);
			CrestRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - FMath::Pow(Uc, 1.55f), 0.f, 1.f) * 0.96f);
		}
		else
		{
			CrestRing3D->SetVisibility(false);
		}
	}

	// 4) Crater fracture decal fade (holds crisp 1.7s, fades smoothly over 1.1s)
	if (CrackMID)
	{
		const float Fade = (AgeSeconds < 1.7f)
			? FMath::Clamp(AgeSeconds / 0.05f, 0.25f, 1.f)
			: FMath::Clamp(1.f - (AgeSeconds - 1.7f) / 1.1f, 0.f, 1.f);
		CrackMID->SetScalarParameterValue(TEXT("FadeAlpha"), Fade * 0.94f);
	}

	// 5) Purple ground flash light decay (unitless k=7.0, peak 3.2 -> 0 over 0.48s)
	if (FlashLight)
	{
		constexpr float FlashDur = 0.48f;
		if (AgeSeconds < FlashDur)
		{
			const float Uf = FMath::Clamp(AgeSeconds / FlashDur, 0.f, 1.f);
			const float Inten = 3.2f * FMath::Pow(1.f - Uf, 2.1f);
			FlashLight->SetIntensity(Inten);
			FlashLight->SetVisibility(Inten > 0.02f);
		}
		else
		{
			FlashLight->SetIntensity(0.f);
			FlashLight->SetVisibility(false);
		}
	}

	// 6) Analytic 1-bounce slate rock trajectories
	if (RockChunks && !Rocks.IsEmpty())
	{
		constexpr float G = 1120.f;
		constexpr float RockDur = 1.45f;
		const float Shrink = (AgeSeconds > 1.05f) ? FMath::Clamp(1.f - (AgeSeconds - 1.05f) / (RockDur - 1.05f), 0.f, 1.f) : 1.f;
		const bool bAlive = (AgeSeconds < RockDur);
		RockChunks->SetVisibility(bAlive);
		if (bAlive)
		{
			for (int32 I = 0; I < Rocks.Num(); ++I)
			{
				const FRockState& R = Rocks[I];
				const float Vz0 = FVector::DotProduct(R.Vel0, ImpactNormal);
				const float Z0 = FVector::DotProduct(R.StartOffset, ImpactNormal);
				const float Disc = Vz0 * Vz0 + 2.f * G * FMath::Max(0.f, Z0 - R.GroundLocalZ);
				const float TImpact = (Vz0 + FMath::Sqrt(FMath::Max(0.f, Disc))) / G;

				FVector LocalPos;
				FRotator LocalRot;
				if (AgeSeconds <= TImpact)
				{
					LocalPos = R.StartOffset + R.Vel0 * AgeSeconds - ImpactNormal * (0.5f * G * AgeSeconds * AgeSeconds);
					LocalRot = R.Rot0 + R.AngVel * AgeSeconds;
				}
				else
				{
					const FVector HitPos = R.StartOffset + R.Vel0 * TImpact - ImpactNormal * (0.5f * G * TImpact * TImpact);
					const FVector VHit = R.Vel0 - ImpactNormal * (G * TImpact);
					const float VnHit = FVector::DotProduct(VHit, ImpactNormal);
					const FVector VtHit = VHit - ImpactNormal * VnHit;
					const FVector VBounce = VtHit * 0.54f + ImpactNormal * (FMath::Abs(VnHit) * 0.34f);
					const float Tb = AgeSeconds - TImpact;
					const float Vbn = FVector::DotProduct(VBounce, ImpactNormal);
					const float TSettle = FMath::Max(0.05f, (2.f * Vbn) / G);
					const float TUse = FMath::Min(Tb, TSettle);
					LocalPos = HitPos + VBounce * TUse - ImpactNormal * (0.5f * G * TUse * TUse);
					LocalRot = R.Rot0 + R.AngVel * (TImpact + TUse * 0.45f);
				}
				RockChunks->UpdateInstanceTransform(I, FTransform(LocalRot, LocalPos, R.Scale * Shrink), false, I == Rocks.Num() - 1, true);
			}
		}
	}

	// 7) Camera-facing purple-tinted dust clouds
	if (DustPlumes && bHasDustMat && !Dusts.IsEmpty())
	{
		constexpr float Drag = 2.75f;
		bool bAnyAlive = false;
		for (int32 I = 0; I < Dusts.Num(); ++I)
		{
			const FDustState& D = Dusts[I];
			const float T = AgeSeconds - D.Delay;
			if (T <= 0.f || T >= D.Life)
			{
				DustPlumes->UpdateInstanceTransform(I, FTransform(FRotator::ZeroRotator, D.StartOffset, FVector(0.001f)), false, false, true);
				DustPlumes->SetCustomDataValue(I, 0, 0.f, I == Dusts.Num() - 1);
				continue;
			}
			bAnyAlive = true;
			const float U = T / D.Life;
			const float DragDisp = (1.f - FMath::Exp(-Drag * T)) / Drag;
			const FVector LocalPos = D.StartOffset + D.Dir * (D.Speed * DragDisp) + ImpactNormal * (D.RiseSpeed * DragDisp);
			const FVector WorldPos = Origin + LocalPos;
			const FVector ToCam = (ViewLoc - WorldPos).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
			const FQuat BaseBillboard = FRotationMatrix::MakeFromZ(ToCam).ToQuat();
			const FQuat SpinQ(ToCam, FMath::DegreesToRadians(D.Roll0 + D.RollVel * T));
			const float SizeCm = FMath::Lerp(D.SizeStart, D.SizeEnd, FMath::Pow(U, 0.65f));
			const float S = SizeCm / 100.f;
			const float Alpha = FMath::Clamp(T / 0.06f, 0.f, 1.f) * (1.f - FMath::SmoothStep(0.30f, 1.f, U));
			DustPlumes->UpdateInstanceTransform(I, FTransform(SpinQ * BaseBillboard, LocalPos, FVector(S, S, 1.f)), false, I == Dusts.Num() - 1, true);
			DustPlumes->SetCustomDataValue(I, 0, Alpha, I == Dusts.Num() - 1);
		}
		DustPlumes->SetVisibility(bAnyAlive);
	}
}

void AChainWatcherSlamVFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bLaunched) return;
	Elapsed += DeltaSeconds;

	FVector ViewLoc = CachedAuditCamera;
	if (ViewLoc.IsNearlyZero() && GetWorld())
	{
		double BestDistSq = DBL_MAX;
		const FVector MyLoc = GetActorLocation();
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		{
			if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
			{
				const FVector CamLoc = PC->PlayerCameraManager->GetCameraLocation();
				const double DSq = FVector::DistSquared(CamLoc, MyLoc);
				if (DSq < BestDistSq)
				{
					BestDistSq = DSq;
					ViewLoc = CamLoc;
				}
			}
		}
	}
	if (ViewLoc.IsNearlyZero()) ViewLoc = GetActorLocation() + FVector(380.f, -220.f, 180.f);
	UpdateVisuals(Elapsed, ViewLoc);
}

bool AChainWatcherMonster::RunHeadlessPurpleSlamD3D12QA(const FString& OutDir)
{
#if WITH_EDITOR
	UGameInstance* TempGI = NewObject<UGameInstance>(GEngine);
	TempGI->InitializeStandalone(FName(TEXT("ChainWatcherPurpleSlamQAWorld")));
	UWorld* SimWorld = TempGI->GetWorld();
	if (!SimWorld)
	{
		TempGI->Shutdown();
		return false;
	}
	SimWorld->PersistentLevel->bIsVisible = true;
	SimWorld->SetShouldTick(true);
	SimWorld->InitializeActorsForPlay(FURL());
	SimWorld->BeginPlay();
	if (AWorldSettings* WS = SimWorld->GetWorldSettings())
	{
		WS->NotifyBeginPlay();
	}

	const FVector SpawnBase(1200.f, -800.f, 147.2f);
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (Cube)
	{
		if (AStaticMeshActor* Floor = SimWorld->SpawnActor<AStaticMeshActor>(
			AStaticMeshActor::StaticClass(), FVector(SpawnBase.X, SpawnBase.Y, -50.f), FRotator::ZeroRotator))
		{
			UStaticMeshComponent* FMC = Floor->GetStaticMeshComponent();
			FMC->SetMobility(EComponentMobility::Static);
			FMC->SetStaticMesh(Cube);
			FMC->SetWorldScale3D(FVector(80.f, 80.f, 1.f));
			FMC->SetCollisionProfileName(TEXT("BlockAll"));
			FMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			if (BaseMat)
			{
				if (UMaterialInstanceDynamic* Mid = FMC->CreateDynamicMaterialInstance(0, BaseMat))
				{
					// Dark dungeon stone floor so purple emissive shockwave, 3D violet crest & crater cracks read like real gameplay
					Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.14f, 0.15f, 0.18f, 1.f));
				}
			}
			FMC->RecreatePhysicsState();
		}
	}

	if (ADirectionalLight* Sun = SimWorld->SpawnActor<ADirectionalLight>(
		ADirectionalLight::StaticClass(), FVector(0.f, 0.f, 1200.f), FRotator(-36.f, -135.f, 0.f)))
	{
		if (UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(Sun->GetLightComponent()))
		{
			LC->SetMobility(EComponentMobility::Movable);
			LC->SetIntensity(2.8f);
			LC->SetLightColor(FLinearColor(0.88f, 0.90f, 1.f));
			LC->SetCastShadows(true);
		}
	}
	if (ASkyLight* Sky = SimWorld->SpawnActor<ASkyLight>(
		ASkyLight::StaticClass(), FVector(0.f, 0.f, 900.f), FRotator::ZeroRotator))
	{
		if (USkyLightComponent* SC = Sky->GetLightComponent())
		{
			SC->SetMobility(EComponentMobility::Movable);
			SC->SetIntensity(0.75f);
			if (UTextureCube* EnvCube = LoadObject<UTextureCube>(nullptr, TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment.T_StudioEnvironment")))
			{
				SC->SourceType = ESkyLightSourceType::SLS_SpecifiedCubemap;
				SC->SetCubemap(EnvCube);
			}
			SC->RecaptureSky();
		}
	}

	UTextureRenderTarget2D* RT = UKismetRenderingLibrary::CreateRenderTarget2D(SimWorld, 960, 540, RTF_RGBA8_SRGB);
	ASceneCapture2D* CapActor = SimWorld->SpawnActor<ASceneCapture2D>(
		ASceneCapture2D::StaticClass(), SpawnBase + FVector(700.f, -500.f, 380.f), FRotator::ZeroRotator);
	USceneCaptureComponent2D* Cap = CapActor ? CapActor->GetCaptureComponent2D() : nullptr;
	if (Cap && RT)
	{
		Cap->TextureTarget = RT;
		Cap->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
		Cap->bCaptureEveryFrame = false;
		Cap->bCaptureOnMovement = false;
		Cap->bAlwaysPersistRenderingState = true;
		Cap->PostProcessSettings.bOverride_AutoExposureMethod = true;
		Cap->PostProcessSettings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
		Cap->PostProcessSettings.bOverride_AutoExposureBias = true;
		Cap->PostProcessSettings.AutoExposureBias = 11.45f;
		Cap->PostProcessSettings.bOverride_BloomIntensity = true;
		Cap->PostProcessSettings.BloomIntensity = 0.32f;
	}

	auto Shoot = [&](const FVector& Eye, const FVector& LookAt, const FString& FileName, float FovDeg)
	{
		if (!Cap || !RT) return;
		SimWorld->SendAllEndOfFrameUpdates();
		FlushRenderingCommands();
		CapActor->SetActorLocationAndRotation(Eye, UKismetMathLibrary::FindLookAtRotation(Eye, LookAt), false, nullptr, ETeleportType::TeleportPhysics);
		Cap->FOVAngle = FovDeg;
		for (int32 K = 0; K < 3; ++K)
		{
			Cap->CaptureScene();
			FlushRenderingCommands();
		}
		UKismetRenderingLibrary::ExportRenderTarget(SimWorld, RT, OutDir, FileName);
		UE_LOG(LogTemp, Display, TEXT("CW_SLAM_D3D12_SHOT saved=%s/%s"), *OutDir, *FileName);
	};

	bool bOk = false;
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AChainWatcherMonster* Monster = SimWorld->SpawnActor<AChainWatcherMonster>(
		AChainWatcherMonster::StaticClass(), SpawnBase, FRotator::ZeroRotator, SP);
	if (Monster && Monster->GetMesh())
	{
		Monster->EnsureAssetsLoaded();

		// 1) Programmatic combat status verification (5s slow on LanternWhip, 2s stun on GroundSlam)
		bool bStatusPass = false;
		if (ACharacter* DummyVictim = SimWorld->SpawnActor<ACharacter>(
			ACharacter::StaticClass(), SpawnBase + FVector(300.f, 0.f, 0.f), FRotator::ZeroRotator, SP))
		{
			if (UCombatStatusFormula* Status = UCombatStatusFormula::GetOrAdd(DummyVictim))
			{
				Status->AddSlow(Monster->LanternWhipSlowSeconds, Monster->LanternWhipSlowPercent);
				const float MoveMulAfterSlow = Status->MovementMultiplier();
				Status->AddStun(Monster->GroundSlamOuterStunSeconds);
				const bool bStunned = Status->IsStunned();
				const bool bBlocksMove = Status->BlocksMovement();
				bStatusPass = FMath::IsNearlyEqual(Monster->LanternWhipSlowSeconds, 5.0f, 0.01f)
					&& FMath::IsNearlyEqual(Monster->GroundSlamInnerStunSeconds, 2.0f, 0.01f)
					&& FMath::IsNearlyEqual(Monster->GroundSlamOuterStunSeconds, 2.0f, 0.01f)
					&& FMath::IsNearlyEqual(MoveMulAfterSlow, 1.f - Monster->LanternWhipSlowPercent, 0.02f)
					&& bStunned && bBlocksMove;
				UE_LOG(LogTemp, Display, TEXT("CW_STATUS_AUDIT pass=%d whip_slow_s=%.2f whip_slow_pct=%.2f move_mul=%.2f slam_in_stun_s=%.2f slam_out_stun_s=%.2f stunned=%d blocks_move=%d"),
					bStatusPass ? 1 : 0, Monster->LanternWhipSlowSeconds, Monster->LanternWhipSlowPercent, MoveMulAfterSlow,
					Monster->GroundSlamInnerStunSeconds, Monster->GroundSlamOuterStunSeconds, bStunned ? 1 : 0, bBlocksMove ? 1 : 0);
			}
			DummyVictim->Destroy();
		}

		// 2) Pose ChainWatcher at exact GroundSlam impact frame (t = 1.07s)
		if (Monster->AttackGroundSlamClip)
		{
			USkeletalMeshComponent* Mesh = Monster->GetMesh();
			Mesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
			Mesh->SetAnimation(Monster->AttackGroundSlamClip);
			Mesh->SetPosition(Monster->GroundSlamImpactTime, false);
			Mesh->TickAnimation(0.f, false);
			Mesh->RefreshBoneTransforms();
		}

		FVector SlamOrigin = FVector::ZeroVector;
		FVector SlamNormal = FVector::UpVector;
		Monster->ComputeGroundSlamEpicenter(SlamOrigin, SlamNormal);

		if (AChainWatcherSlamVFX* VFX = SimWorld->SpawnActor<AChainWatcherSlamVFX>(SlamOrigin, FRotator::ZeroRotator, SP))
		{
			const FVector CamHero = SlamOrigin + FVector(680.f, -540.f, 360.f);
			const FVector CamWide = SlamOrigin + FVector(820.f, -660.f, 470.f);
			const FVector CamTop  = SlamOrigin + FVector(40.f, -40.f, 1080.f);
			const FVector LookMid = SlamOrigin + FVector(0.f, 0.f, 95.f);

			VFX->LaunchPurpleSlam(SlamOrigin, SlamNormal, Monster->GroundSlamOuterRadius, /*ShakeScale=*/0.f, CamHero);
			if (GShaderCompilingManager)
			{
				GShaderCompilingManager->FinishAllCompilation();
			}

			VFX->EvaluateAtAgeForAudit(0.06f, CamHero);
			Shoot(CamHero, LookMid, TEXT("slam_01_t006_impact.png"), 58.f);

			VFX->EvaluateAtAgeForAudit(0.16f, CamHero);
			Shoot(CamHero, LookMid, TEXT("slam_02_t016_expand.png"), 60.f);

			VFX->EvaluateAtAgeForAudit(0.30f, CamWide);
			Shoot(CamWide, LookMid, TEXT("slam_03_t030_fullwave.png"), 64.f);

			VFX->EvaluateAtAgeForAudit(0.22f, CamTop);
			Shoot(CamTop, SlamOrigin + FVector(0.f, 0.f, 10.f), TEXT("slam_04_t022_topdown.png"), 58.f);

			bOk = bStatusPass;
		}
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
	UE_LOG(LogTemp, Display, TEXT("CW_SLAM_D3D12_QA_DONE ok=%d"), bOk ? 1 : 0);
	return bOk;
#else
	(void)OutDir;
	return false;
#endif
}

bool AChainWatcherMonster::RunHeadlessLanternEyelessSuiteQA(const FString& OutDir)
{
#if WITH_EDITOR
	UGameInstance* TempGI = NewObject<UGameInstance>(GEngine);
	TempGI->InitializeStandalone(FName(TEXT("LanternEyelessSuiteQAWorld")));
	UWorld* SimWorld = TempGI->GetWorld();
	if (!SimWorld)
	{
		TempGI->Shutdown();
		return false;
	}
	SimWorld->PersistentLevel->bIsVisible = true;
	SimWorld->SetShouldTick(true);
	SimWorld->InitializeActorsForPlay(FURL());
	SimWorld->BeginPlay();
	if (AWorldSettings* WS = SimWorld->GetWorldSettings())
	{
		WS->NotifyBeginPlay();
	}

	const FVector SpawnBase(1200.f, -800.f, 0.f);
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (Cube)
	{
		if (AStaticMeshActor* Floor = SimWorld->SpawnActor<AStaticMeshActor>(
			AStaticMeshActor::StaticClass(), FVector(SpawnBase.X, SpawnBase.Y, -50.f), FRotator::ZeroRotator))
		{
			UStaticMeshComponent* FMC = Floor->GetStaticMeshComponent();
			FMC->SetMobility(EComponentMobility::Static);
			FMC->SetStaticMesh(Cube);
			FMC->SetWorldScale3D(FVector(100.f, 100.f, 1.f));
			FMC->SetCollisionProfileName(TEXT("BlockAll"));
			FMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			if (BaseMat)
			{
				if (UMaterialInstanceDynamic* Mid = FMC->CreateDynamicMaterialInstance(0, BaseMat))
				{
					Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.20f, 0.21f, 0.24f, 1.f));
				}
			}
			FMC->RecreatePhysicsState();
		}
	}

	if (ADirectionalLight* Sun = SimWorld->SpawnActor<ADirectionalLight>(
		ADirectionalLight::StaticClass(), FVector(0.f, 0.f, 1200.f), FRotator(-18.f, 162.f, 0.f)))
	{
		if (UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(Sun->GetLightComponent()))
		{
			LC->SetMobility(EComponentMobility::Movable);
			LC->SetIntensity(4.2f);
			LC->SetLightColor(FLinearColor(0.96f, 0.97f, 1.f));
			LC->SetCastShadows(true);
		}
	}
	if (ASkyLight* Sky = SimWorld->SpawnActor<ASkyLight>(
		ASkyLight::StaticClass(), FVector(0.f, 0.f, 900.f), FRotator::ZeroRotator))
	{
		if (USkyLightComponent* SC = Sky->GetLightComponent())
		{
			SC->SetMobility(EComponentMobility::Movable);
			SC->SetIntensity(2.6f);
			if (UTextureCube* EnvCube = LoadObject<UTextureCube>(nullptr, TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment.T_StudioEnvironment")))
			{
				SC->SourceType = ESkyLightSourceType::SLS_SpecifiedCubemap;
				SC->SetCubemap(EnvCube);
			}
			SC->RecaptureSky();
		}
	}

	UTextureRenderTarget2D* RT = UKismetRenderingLibrary::CreateRenderTarget2D(SimWorld, 960, 540, RTF_RGBA8_SRGB);
	ASceneCapture2D* CapActor = SimWorld->SpawnActor<ASceneCapture2D>(
		ASceneCapture2D::StaticClass(), SpawnBase + FVector(700.f, 0.f, 220.f), FRotator::ZeroRotator);
	USceneCaptureComponent2D* Cap = CapActor ? CapActor->GetCaptureComponent2D() : nullptr;
	if (Cap && RT)
	{
		Cap->TextureTarget = RT;
		Cap->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
		Cap->bCaptureEveryFrame = false;
		Cap->bCaptureOnMovement = false;
		Cap->bAlwaysPersistRenderingState = true;
		Cap->PostProcessSettings.bOverride_AutoExposureMethod = true;
		Cap->PostProcessSettings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
		Cap->PostProcessSettings.bOverride_AutoExposureBias = true;
		Cap->PostProcessSettings.AutoExposureBias = 10.65f;
		Cap->PostProcessSettings.bOverride_BloomIntensity = true;
		Cap->PostProcessSettings.BloomIntensity = 0.24f;
	}

	auto Shoot = [&](const FVector& Eye, const FVector& LookAt, const FString& FileName, float FovDeg)
	{
		if (!Cap || !RT) return;
		if (GShaderCompilingManager)
		{
			GShaderCompilingManager->FinishAllCompilation();
		}
		SimWorld->SendAllEndOfFrameUpdates();
		FlushRenderingCommands();
		CapActor->SetActorLocationAndRotation(Eye, UKismetMathLibrary::FindLookAtRotation(Eye, LookAt), false, nullptr, ETeleportType::TeleportPhysics);
		Cap->FOVAngle = FovDeg;
		for (int32 K = 0; K < 3; ++K)
		{
			Cap->CaptureScene();
			FlushRenderingCommands();
		}
		UKismetRenderingLibrary::ExportRenderTarget(SimWorld, RT, OutDir, FileName);
		UE_LOG(LogTemp, Display, TEXT("CW_SUITE_D3D12_SHOT saved=%s/%s"), *OutDir, *FileName);
	};

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// 1) Spawn Lantern Watcher (Left) & Eyeless Watcher (Right) side by side
	AChainWatcherMonster* Lantern = SimWorld->SpawnActor<AChainWatcherMonster>(
		AChainWatcherMonster::StaticClass(), SpawnBase + FVector(0.f, -155.f, 147.2f), FRotator::ZeroRotator, SP);
	AEyelessWatcherMonster* Eyeless = SimWorld->SpawnActor<AEyelessWatcherMonster>(
		AEyelessWatcherMonster::StaticClass(), SpawnBase + FVector(0.f, 155.f, 147.2f), FRotator::ZeroRotator, SP);

	bool bLordAuditOk = false;
	bool bEyelessAuditOk = false;
	bool bFrenziedAuditOk = false;
	bool bDebuffAuditOk = false;
	bool bEventAuditOk = false;
	bool bCorpseZeroClothOk = false;

	if (Lantern && Eyeless)
	{
		Lantern->EnsureAssetsLoaded();
		Eyeless->EnsureAssetsLoaded();

		bLordAuditOk = (Lantern->DisplayName.ToString() == TEXT("提灯观者"))
			&& (Lantern->Rank == EMonsterRank::Lord)
			&& (Lantern->Level == 8)
			&& FMath::IsNearlyEqual(Lantern->MaxHealth, 2200.f, 0.5f)
			&& Lantern->bDropsHorrificEyeballOnDeath
			&& Lantern->AllowsEyeLaserAttack()
			&& Lantern->Combat && Lantern->Combat->UsesToughnessBar();

		FHitResult FakeEyeHit;
		FakeEyeHit.BoneName = TEXT("eyeball_core");
		bEyelessAuditOk = (Eyeless->DisplayName.ToString() == TEXT("无眼观者"))
			&& (Eyeless->Rank == EMonsterRank::Lord)
			&& (Eyeless->Level == 8)
			&& FMath::IsNearlyEqual(Eyeless->MaxHealth, 2000.f, 0.5f)
			&& !Eyeless->AllowsEyeLaserAttack()
			&& !Eyeless->IsWeakpointHit(FakeEyeHit)
			&& !Eyeless->bDropsHorrificEyeballOnDeath
			&& Eyeless->Combat && Eyeless->Combat->UsesToughnessBar();

		UE_LOG(LogTemp, Display, TEXT("CW_LORD_EYELESS_TOUGHNESS lantern_hp=%.1f lantern_tough=%.1f(use=%d) eyeless_hp=%.1f eyeless_tough=%.1f(use=%d) lord_ok=%d eyeless_ok=%d"),
			Lantern->MaxHealth, Lantern->Combat ? Lantern->Combat->ToughnessThreshold : -1.f, (Lantern->Combat && Lantern->Combat->UsesToughnessBar()) ? 1 : 0,
			Eyeless->MaxHealth, Eyeless->Combat ? Eyeless->Combat->ToughnessThreshold : -1.f, (Eyeless->Combat && Eyeless->Combat->UsesToughnessBar()) ? 1 : 0,
			bLordAuditOk ? 1 : 0, bEyelessAuditOk ? 1 : 0);

		// Pose both in Idle for crisp lighting & material comparison
		auto PoseIdle = [](AChainWatcherMonster* M)
		{
			if (M && M->GetMesh() && M->IdleClip)
			{
				USkeletalMeshComponent* MC = M->GetMesh();
				MC->SetAnimationMode(EAnimationMode::AnimationSingleNode);
				MC->SetAnimation(M->IdleClip);
				MC->SetPosition(0.45f, false);
				MC->TickAnimation(0.f, false);
				MC->RefreshBoneTransforms();
			}
		};
		PoseIdle(Lantern);
		PoseIdle(Eyeless);

		// Shot 1: Side-by-side Lantern Watcher vs Eyeless Watcher (pulled back to show full head-to-toe 2.9m silhouettes)
		Shoot(SpawnBase + FVector(650.f, 0.f, 165.f), SpawnBase + FVector(0.f, 0.f, 138.f),
			TEXT("suite_01_side_by_side.png"), 48.f);

		// Shot 2: Eyeless Watcher close-up on sculpted neck pit & shoulders
		Shoot(SpawnBase + FVector(225.f, 165.f, 238.f), SpawnBase + FVector(0.f, 155.f, 208.f),
			TEXT("suite_02_eyeless_neck_closeup.png"), 40.f);

		// Verify Frenzied & Ambush Debuff modifiers on separate test instances
		if (AChainWatcherMonster* Frenzied = SimWorld->SpawnActor<AChainWatcherMonster>(
			AChainWatcherMonster::StaticClass(), SpawnBase + FVector(-900.f, -500.f, 147.2f), FRotator::ZeroRotator, SP))
		{
			const float BaseHp = Frenzied->MaxHealth;
			const float BasePhys = Frenzied->PhysicalAttack;
			const float BaseMag = Frenzied->MagicAttack;
			Frenzied->ApplyFrenziedModifier();
			bFrenziedAuditOk = (Frenzied->DisplayName.ToString() == TEXT("发狂的提灯观者"))
				&& FMath::IsNearlyEqual(Frenzied->MaxHealth, FMath::RoundToFloat(BaseHp * 1.50f), 1.f)
				&& FMath::IsNearlyEqual(Frenzied->PhysicalAttack, BasePhys * 1.25f, 0.05f)
				&& FMath::IsNearlyEqual(Frenzied->MagicAttack, BaseMag * 1.25f, 0.05f)
				&& FMath::IsNearlyEqual(Frenzied->CritChanceBonusPct, 25.f, 0.1f)
				&& !Frenzied->bDropsHorrificEyeballOnDeath;
			Frenzied->Destroy();
		}
		if (AEyelessWatcherMonster* Debuffed = SimWorld->SpawnActor<AEyelessWatcherMonster>(
			AEyelessWatcherMonster::StaticClass(), SpawnBase + FVector(-900.f, 500.f, 147.2f), FRotator::ZeroRotator, SP))
		{
			const float BaseHp = Debuffed->MaxHealth;
			const float BasePhys = Debuffed->PhysicalAttack;
			const float BaseMag = Debuffed->MagicAttack;
			Debuffed->ApplyAmbushDebuff();
			bDebuffAuditOk = FMath::IsNearlyEqual(Debuffed->MaxHealth, FMath::RoundToFloat(BaseHp * 0.50f), 1.f)
				&& FMath::IsNearlyEqual(Debuffed->PhysicalAttack, BasePhys * 0.75f, 0.05f)
				&& FMath::IsNearlyEqual(Debuffed->MagicAttack, BaseMag * 0.75f, 0.05f);
			Debuffed->Destroy();
		}

		// Hide showcase pair and test REAL gameplay death path (AnimationBlueprint -> TakeDamage lethal -> CorpseFollow 0-cloth swap -> Scheme C V2 ragdoll -> frozen corpse)!
		Lantern->Destroy();
		Eyeless->Destroy();
		Lantern = nullptr;
		Eyeless = nullptr;

		if (AChainWatcherMonster* DeathTest = SimWorld->SpawnActor<AChainWatcherMonster>(
			AChainWatcherMonster::StaticClass(), SpawnBase + FVector(0.f, 0.f, 147.2f), FRotator::ZeroRotator, SP))
		{
			DeathTest->EnsureAssetsLoaded();
			constexpr float Dt = 1.f / 60.f;
			// Warm up live Chaos Cloth for 0.6s in normal AnimationBlueprint mode before lethal hit
			for (int32 Step = 0; Step < 36; ++Step)
			{
				++GFrameCounter;
				FApp::SetDeltaTime(Dt);
				SimWorld->Tick(LEVELTICK_All, Dt);
			}
			FDamageEvent LethalDmg;
			DeathTest->TakeDamage(99999.f, LethalDmg, nullptr, nullptr);

			int32 CorpseClothCount = -1;
			FString CorpseAssetName;
			if (USkeletalMesh* ActiveSK = DeathTest->GetMesh() ? DeathTest->GetMesh()->GetSkeletalMeshAsset() : nullptr)
			{
				CorpseClothCount = ActiveSK->GetMeshClothingAssets().Num();
				CorpseAssetName = ActiveSK->GetName();
			}
			bCorpseZeroClothOk = (CorpseClothCount == 0) && CorpseAssetName.Contains(TEXT("CorpseFollow"));

			// Tick real Scheme C V2 ragdoll 4.8 seconds so corpse falls onto floor & freezes cleanly
			for (int32 Step = 0; Step < 288; ++Step)
			{
				++GFrameCounter;
				FApp::SetDeltaTime(Dt);
				SimWorld->Tick(LEVELTICK_All, Dt);
			}
			const FBoxSphereBounds CorpseBounds = DeathTest->GetMesh()->CalcBounds(DeathTest->GetMesh()->GetComponentTransform());
			const FVector PelvisPos = MonsterRagdollPhysics::BoneWorldTransform(DeathTest->GetMesh(), TEXT("pelvis")).GetLocation();
			const bool bBoundsClean = (CorpseBounds.BoxExtent.GetMax() < 260.f)
				&& (CorpseBounds.Origin.Z + CorpseBounds.BoxExtent.Z < 210.f)
				&& (PelvisPos.Z < 95.f);
			bCorpseZeroClothOk = bCorpseZeroClothOk && bBoundsClean;
			UE_LOG(LogTemp, Display, TEXT("CW_CORPSE_AUDIT asset=%s cloth_count=%d ragdoll_active=%d frozen=%d pelvis_z=%.1f bounds_max_extent=%.1f bounds_top_z=%.1f ok=%d"),
				*CorpseAssetName, CorpseClothCount, DeathTest->bDeathRagdollActive ? 1 : 0, DeathTest->bDeathCorpseFrozen ? 1 : 0,
				PelvisPos.Z, CorpseBounds.BoxExtent.GetMax(),
				CorpseBounds.Origin.Z + CorpseBounds.BoxExtent.Z, bCorpseZeroClothOk ? 1 : 0);

			// Shot 3: Frozen grounded corpse proving ZERO giant floating black cloth object
			Shoot(PelvisPos + FVector(380.f, -250.f, 220.f), PelvisPos + FVector(0.f, 0.f, 20.f),
				TEXT("suite_03_death_corpsefollow_clean.png"), 48.f);

			DeathTest->Destroy();
		}
	}

	// 2) Spawn Crimson Event 「游荡的观者 (wanderingWatcher)」 and audit choices/copy + D3D12 render!
	if (ADungeonRandomEventNode* EventNode = SimWorld->SpawnActor<ADungeonRandomEventNode>(
		ADungeonRandomEventNode::StaticClass(), SpawnBase, FRotator::ZeroRotator, SP))
	{
		EventNode->ConfigureEvent(FName(TEXT("wanderingWatcher")), TEXT("QA_HM_Room"), 73109, TEXT("C"));
		const TArray<FColdSteelSpokenPassage> Intro = EventNode->BuildIntroPassages();
		const TArray<FDungeonEventChoiceSpec> Choices = EventNode->BuildChoices(nullptr);
		bEventAuditOk = EventNode->IsHighRiskCrimsonEvent()
			&& (EventNode->GetDisplayName() == TEXT("游荡的观者"))
			&& (Intro.Num() == 1 && Intro[0].Text.Len() >= 80 && Intro[0].Text.Len() <= 170)
			&& (Choices.Num() == 4)
			&& (Choices[0].Label == TEXT("给他恐怖的眼球") && !Choices[0].bEnabled)
			&& (Choices[1].Label == TEXT("给他忘忧花") && !Choices[1].bEnabled && Choices[1].CheckBadge == TEXT("后续开发"))
			&& (Choices[2].Label == TEXT("偷袭！") && Choices[2].CheckAttribute == EDungeonCheckAttribute::Agility)
			&& Choices[3].bIsLeave;

		for (int32 Step = 0; Step < 20; ++Step)
		{
			++GFrameCounter;
			FApp::SetDeltaTime(1.f / 60.f);
			SimWorld->Tick(LEVELTICK_All, 1.f / 60.f);
		}
		Shoot(SpawnBase + FVector(520.f, -220.f, 175.f), SpawnBase + FVector(0.f, 0.f, 138.f),
			TEXT("suite_04_wandering_watcher_event.png"), 46.f);

		UE_LOG(LogTemp, Display, TEXT("CW_EVENT_AUDIT crimson=%d name=%s intro_len=%d choices=%d ok=%d"),
			EventNode->IsHighRiskCrimsonEvent() ? 1 : 0, *EventNode->GetDisplayName(),
			Intro.Num() > 0 ? Intro[0].Text.Len() : 0, Choices.Num(), bEventAuditOk ? 1 : 0);
		EventNode->Destroy();
	}

	const bool bAllOk = bLordAuditOk && bEyelessAuditOk && bFrenziedAuditOk && bDebuffAuditOk && bEventAuditOk && bCorpseZeroClothOk;
	UE_LOG(LogTemp, Display, TEXT("CW_SUITE_AUDIT_SUMMARY all_ok=%d lord=%d eyeless=%d frenzied=%d debuff=%d corpse_0cloth=%d event=%d"),
		bAllOk ? 1 : 0, bLordAuditOk ? 1 : 0, bEyelessAuditOk ? 1 : 0,
		bFrenziedAuditOk ? 1 : 0, bDebuffAuditOk ? 1 : 0, bCorpseZeroClothOk ? 1 : 0, bEventAuditOk ? 1 : 0);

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
	return bAllOk;
#else
	(void)OutDir;
	return false;
#endif
}

bool AChainWatcherMonster::RunHeadlessEyeLaserFootGroundQA(const FString& OutDir)
{
#if WITH_EDITOR
	UGameInstance* TempGI = NewObject<UGameInstance>(GEngine);
	TempGI->InitializeStandalone(FName(TEXT("EyeLaserFootGroundQAWorld")));
	UWorld* SimWorld = TempGI->GetWorld();
	if (!SimWorld)
	{
		TempGI->Shutdown();
		return false;
	}
	SimWorld->PersistentLevel->bIsVisible = true;
	SimWorld->SetShouldTick(true);
	SimWorld->InitializeActorsForPlay(FURL());
	SimWorld->BeginPlay();
	if (AWorldSettings* WS = SimWorld->GetWorldSettings())
	{
		WS->NotifyBeginPlay();
	}

	const bool bPrevForceViewer = GChainWatcherQAForceLocalViewer;
	GChainWatcherQAForceLocalViewer = true;

	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

	if (ADirectionalLight* Sun = SimWorld->SpawnActor<ADirectionalLight>(
		ADirectionalLight::StaticClass(), FVector(0.f, 0.f, 1200.f), FRotator(-24.f, 145.f, 0.f)))
	{
		if (UDirectionalLightComponent* LC = Cast<UDirectionalLightComponent>(Sun->GetLightComponent()))
		{
			LC->SetMobility(EComponentMobility::Movable);
			LC->SetIntensity(4.0f);
			LC->SetLightColor(FLinearColor(0.96f, 0.97f, 1.f));
			LC->SetCastShadows(true);
		}
	}
	if (ASkyLight* Sky = SimWorld->SpawnActor<ASkyLight>(
		ASkyLight::StaticClass(), FVector(0.f, 0.f, 900.f), FRotator::ZeroRotator))
	{
		if (USkyLightComponent* SC = Sky->GetLightComponent())
		{
			SC->SetMobility(EComponentMobility::Movable);
			SC->SetIntensity(2.4f);
			if (UTextureCube* EnvCube = LoadObject<UTextureCube>(nullptr, TEXT("/Game/UI/GunsmithWorkbench/T_StudioEnvironment.T_StudioEnvironment")))
			{
				SC->SourceType = ESkyLightSourceType::SLS_SpecifiedCubemap;
				SC->SetCubemap(EnvCube);
			}
			SC->RecaptureSky();
		}
	}

	UTextureRenderTarget2D* RT = UKismetRenderingLibrary::CreateRenderTarget2D(SimWorld, 960, 540, RTF_RGBA8_SRGB);
	ASceneCapture2D* CapActor = SimWorld->SpawnActor<ASceneCapture2D>(
		ASceneCapture2D::StaticClass(), FVector(400.f, 0.f, 160.f), FRotator::ZeroRotator);
	USceneCaptureComponent2D* Cap = CapActor ? CapActor->GetCaptureComponent2D() : nullptr;
	if (Cap && RT)
	{
		Cap->TextureTarget = RT;
		Cap->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
		Cap->bCaptureEveryFrame = false;
		Cap->bCaptureOnMovement = false;
		Cap->bAlwaysPersistRenderingState = true;
		Cap->PostProcessSettings.bOverride_AutoExposureMethod = true;
		Cap->PostProcessSettings.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
		Cap->PostProcessSettings.bOverride_AutoExposureBias = true;
		Cap->PostProcessSettings.AutoExposureBias = 10.65f;
	}

	auto Shoot = [&](const FVector& Eye, const FVector& LookAt, const FString& FileName, float FovDeg)
	{
		if (!Cap || !RT) return;
		if (GShaderCompilingManager)
		{
			GShaderCompilingManager->FinishAllCompilation();
		}
		SimWorld->SendAllEndOfFrameUpdates();
		FlushRenderingCommands();
		CapActor->SetActorLocationAndRotation(Eye, UKismetMathLibrary::FindLookAtRotation(Eye, LookAt), false, nullptr, ETeleportType::TeleportPhysics);
		Cap->FOVAngle = FovDeg;
		for (int32 K = 0; K < 3; ++K)
		{
			Cap->CaptureScene();
			FlushRenderingCommands();
		}
		UKismetRenderingLibrary::ExportRenderTarget(SimWorld, RT, OutDir, FileName);
	};

	auto MeasureFootGaps = [](AChainWatcherMonster* M, UPrimitiveComponent* FloorComp, const TCHAR* Tag, float T)
	{
		if (!M || !M->GetMesh() || !FloorComp) return;
		USkeletalMeshComponent* MC = M->GetMesh();
		const FVector FootL = MC->GetSocketLocation(TEXT("foot_l"));
		const FVector BallL = MC->GetSocketLocation(TEXT("ball_l"));
		const FVector FootR = MC->GetSocketLocation(TEXT("foot_r"));
		const FVector BallR = MC->GetSocketLocation(TEXT("ball_r"));
		const FVector Pelvis = MC->GetSocketLocation(TEXT("pelvis"));
		const TArray<FVector> Verts = MonsterSurfaceAudit::WorldVertices(MC);

		auto FloorZAt = [&](const FVector& P) -> float
		{
			FHitResult Hit;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(CWLaserFloorProbe), true);
			if (FloorComp->LineTraceComponent(Hit, FVector(P.X, P.Y, P.Z + 250.f), FVector(P.X, P.Y, P.Z - 350.f), Q))
			{
				return float(Hit.ImpactPoint.Z);
			}
			return 0.f;
		};

		float MinGapL = 999.f, MinGapR = 999.f;
		float MinHeelL = 999.f, MinToeL = 999.f, MinHeelR = 999.f, MinToeR = 999.f;
		const FVector LDir = (BallL - FootL).GetSafeNormal2D();
		const FVector RDir = (BallR - FootR).GetSafeNormal2D();
		const FVector LMid = (FootL + BallL) * 0.5f;
		const FVector RMid = (FootR + BallR) * 0.5f;
		for (const FVector& V : Verts)
		{
			const float dL = FVector::Dist2D(V, LMid);
			const float dR = FVector::Dist2D(V, RMid);
			if (dL < 24.f && V.Z < FootL.Z + 12.f)
			{
				const float Gap = float(V.Z) - FloorZAt(V);
				MinGapL = FMath::Min(MinGapL, Gap);
				if (FVector::DotProduct(V - LMid, LDir) < 0.f) MinHeelL = FMath::Min(MinHeelL, Gap);
				else MinToeL = FMath::Min(MinToeL, Gap);
			}
			else if (dR < 24.f && V.Z < FootR.Z + 12.f)
			{
				const float Gap = float(V.Z) - FloorZAt(V);
				MinGapR = FMath::Min(MinGapR, Gap);
				if (FVector::DotProduct(V - RMid, RDir) < 0.f) MinHeelR = FMath::Min(MinHeelR, Gap);
				else MinToeR = FMath::Min(MinToeR, Gap);
			}
		}
		const float FlrL = FloorZAt(FootL);
		const float FlrR = FloorZAt(FootR);
		UE_LOG(LogTemp, Display,
			TEXT("CW_LASER_GROUND [%s] t=%.2fs pelZ=%.1f | L(foot=%.2f ball=%.2f flr=%.1f skin=%.2f heel=%.2f toe=%.2f) | R(foot=%.2f ball=%.2f flr=%.1f skin=%.2f heel=%.2f toe=%.2f)"),
			Tag, T, Pelvis.Z - FloorZAt(Pelvis),
			FootL.Z - FlrL, BallL.Z - FlrL, FlrL, MinGapL, MinHeelL, MinToeL,
			FootR.Z - FlrR, BallR.Z - FlrR, FlrR, MinGapR, MinHeelR, MinToeR);
	};

	auto RunScenario = [&](const TCHAR* Tag, const FVector& BasePos, float SlopePitchDeg)
	{
		UStaticMeshComponent* FloorComp = nullptr;
		AStaticMeshActor* FloorActor = nullptr;
		if (Cube)
		{
			// Pivot floor top at BasePos with SlopePitchDeg (+pitch tilts +X UP, so -X behind monster slopes DOWN!)
			const FQuat SlopeQ = FRotator(SlopePitchDeg, 0.f, 0.f).Quaternion();
			const FVector FloorCenter = BasePos + SlopeQ.RotateVector(FVector(0.f, 0.f, -50.f));
			FloorActor = SimWorld->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FloorCenter, FRotator(SlopePitchDeg, 0.f, 0.f));
			if (FloorActor)
			{
				FloorComp = FloorActor->GetStaticMeshComponent();
				FloorComp->SetMobility(EComponentMobility::Movable);
				FloorComp->SetStaticMesh(Cube);
				FloorComp->SetWorldLocationAndRotation(FloorCenter, FRotator(SlopePitchDeg, 0.f, 0.f));
				FloorComp->SetWorldScale3D(FVector(40.f, 40.f, 1.f));
				FloorComp->SetCollisionProfileName(TEXT("BlockAll"));
				FloorComp->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				FloorComp->SetMobility(EComponentMobility::Static);
				if (BaseMat)
				{
					if (UMaterialInstanceDynamic* Mid = FloorComp->CreateDynamicMaterialInstance(0, BaseMat))
					{
						Mid->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.26f, 0.28f, 0.31f, 1.f));
					}
				}
				FloorComp->RecreatePhysicsState();
			}
		}

		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AChainWatcherMonster* Watcher = SimWorld->SpawnActor<AChainWatcherMonster>(
			AChainWatcherMonster::StaticClass(), BasePos + FVector(0.f, 0.f, 148.0f), FRotator::ZeroRotator, SP);
		ACharacter* DummyTarget = SimWorld->SpawnActor<ACharacter>(
			ACharacter::StaticClass(), BasePos + FVector(850.f, 0.f, 120.f + 850.f * FMath::Tan(FMath::DegreesToRadians(SlopePitchDeg))), FRotator::ZeroRotator, SP);

		if (Watcher && DummyTarget && FloorComp)
		{
			Watcher->EnsureAssetsLoaded();
			Watcher->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			if (UCharacterMovementComponent* Mv = Watcher->GetCharacterMovement())
			{
				Mv->SetMovementMode(MOVE_Walking);
				Mv->FindFloor(Watcher->GetActorLocation(), Mv->CurrentFloor, false);
			}
			constexpr float Dt = 1.f / 60.f;
			// Settle 0.35s in Idle so capsule & FMonsterSurfaceGroundingNode settle cleanly on floor
			for (int32 Step = 0; Step < 21; ++Step)
			{
				++GFrameCounter;
				FApp::SetDeltaTime(Dt);
				SimWorld->Tick(LEVELTICK_All, Dt);
			}
			const bool bOnGround = Watcher->GetCharacterMovement() && Watcher->GetCharacterMovement()->IsMovingOnGround();
			UE_LOG(LogTemp, Display, TEXT("CW_LASER_GROUND [%s] SETTLED onGround=%d actorZ=%.2f meshRelZ=%.2f"),
				Tag, bOnGround ? 1 : 0, Watcher->GetActorLocation().Z, Watcher->GetMesh()->GetRelativeLocation().Z);
			MeasureFootGaps(Watcher, FloorComp, Tag, -0.01f);

			// Trigger REAL Attack 2 EyeballLaser!
			Watcher->StartEyeLaserServer(DummyTarget, Watcher->ServerClock());
			const FVector Loc0 = Watcher->GetActorLocation();
			for (int32 Step = 1; Step <= 264; ++Step)
			{
				++GFrameCounter;
				FApp::SetDeltaTime(Dt);
				SimWorld->Tick(LEVELTICK_All, Dt);
				const float T = Step * Dt;
				if (Step == 15 || Step == 45 || Step == 81 || Step == 96 || Step == 120 || Step == 150 || Step == 180 || Step == 210 || Step == 225 || Step == 250)
				{
					MeasureFootGaps(Watcher, FloorComp, Tag, T);
				}
				if (Step == 81)
				{
					Shoot(Loc0 + FVector(340.f, 220.f, -65.f), Loc0 + FVector(-15.f, 15.f, -80.f),
						FString::Printf(TEXT("%s_t135_front34.png"), Tag), 44.f);
				}
				else if (Step == 96)
				{
					Shoot(Loc0 + FVector(-15.f, 290.f, -108.f), Loc0 + FVector(-35.f, 20.f, -118.f),
						FString::Printf(TEXT("%s_t160_right_low.png"), Tag), 38.f);
				}
				else if (Step == 150)
				{
					Shoot(Loc0 + FVector(360.f, 120.f, -25.f), Loc0 + FVector(-15.f, 10.f, -45.f),
						FString::Printf(TEXT("%s_t250_front_full.png"), Tag), 52.f);
					Shoot(Loc0 + FVector(-220.f, 240.f, -108.f), Loc0 + FVector(-35.f, 30.f, -118.f),
						FString::Printf(TEXT("%s_t250_rear_right_low.png"), Tag), 38.f);
				}
			}
		}

		if (Watcher) Watcher->Destroy();
		if (DummyTarget) DummyTarget->Destroy();
		if (FloorActor) FloorActor->Destroy();
	};

	RunScenario(TEXT("flat"), FVector(1200.f, -800.f, 0.f), 0.f);
	RunScenario(TEXT("slope8"), FVector(6200.f, -800.f, 0.f), 8.f);

	GChainWatcherQAForceLocalViewer = bPrevForceViewer;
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
	UE_LOG(LogTemp, Display, TEXT("CW_LASER_GROUND_QA_DONE=PASS"));
	return true;
#else
	(void)OutDir;
	return false;
#endif
}
