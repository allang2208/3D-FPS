#include "AshenHornbearerLord.h"
#include "MonsterMeleeFootwork.h"

#include "AshenHornbearerAnimInstance.h"
#include "AshenHornbearerAttacks.h"
#include "FPSCombatHealthComponent.h"
#include "HumanoidRagdollBudget.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCorpsePoseAnimInstance.h"
#include "MonsterDamageBalance.h"
#include "MonsterGroundSupport.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "MonsterTraits.h"
#include "../FPSGAMECharacter.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/RootMotionSource.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "PhysicsEngine/BodyInstance.h"
#include "PhysicsEngine/ConstraintInstance.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/Package.h"

namespace
{
constexpr TCHAR AshenMeshPath[]          = TEXT("/Game/Monsters/AshenHornbearer/SK_AshenHornbearer.SK_AshenHornbearer");
constexpr TCHAR AshenIdleAnimPath[]      = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Idle.A_AshenHornbearer_Idle");
constexpr TCHAR AshenWalkAnimPath[]      = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Walk.A_AshenHornbearer_Walk");
constexpr TCHAR AshenRunAnimPath[]       = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Run.A_AshenHornbearer_Run");
constexpr TCHAR AshenHitReactAnimPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_HitReact.A_AshenHornbearer_HitReact");
constexpr TCHAR AshenStunAnimPath[]      = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Stun.A_AshenHornbearer_Stun");
constexpr TCHAR AshenKnockdownAnimPath[] = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Knockdown.A_AshenHornbearer_Knockdown");
constexpr TCHAR AshenDownLoopAnimPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_DownLoop.A_AshenHornbearer_DownLoop");
constexpr TCHAR AshenGetUpAnimPath[]        = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_GetUp.A_AshenHornbearer_GetUp");
constexpr TCHAR AshenChargeStartAnimPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_ChargeStart.A_AshenHornbearer_ChargeStart");
constexpr TCHAR AshenChargeLoopAnimPath[]   = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_ChargeLoop.A_AshenHornbearer_ChargeLoop");
constexpr TCHAR AshenChargeImpactAnimPath[]     = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_ChargeImpact.A_AshenHornbearer_ChargeImpact");
constexpr TCHAR AshenMeleeDoubleStompAnimPath[] = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_MeleeDoubleStomp.A_AshenHornbearer_MeleeDoubleStomp");
constexpr TCHAR AshenBrazierFireCastAnimPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_BrazierFireCast.A_AshenHornbearer_BrazierFireCast");
constexpr TCHAR AshenSpinHindKickAnimPath[]     = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_SpinHindKick.A_AshenHornbearer_SpinHindKick");
constexpr TCHAR AshenDeathAnimPath[]            = TEXT("/Game/Monsters/AshenHornbearer/Animations/A_AshenHornbearer_Death.A_AshenHornbearer_Death");
// Strictly reuse project-approved campfire/brazier live fire system per ue5-lighting-workflow/SKILL.md §3.6!
constexpr TCHAR ApprovedBrazierFirePath[] = TEXT("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire.NS_CampfireTorchFire");

// Body & vocal audio assets (19 finalized SoundWaves + direct reuse of player melee hit SFX S_MeleeHit_Quick!)
constexpr const TCHAR* AshenHoofWalkPaths[4] = {
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofWalk_01.S_AshenHornbearer_HoofWalk_01"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofWalk_02.S_AshenHornbearer_HoofWalk_02"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofWalk_03.S_AshenHornbearer_HoofWalk_03"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofWalk_04.S_AshenHornbearer_HoofWalk_04"),
};
constexpr const TCHAR* AshenHoofGallopPaths[4] = {
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofGallop_01.S_AshenHornbearer_HoofGallop_01"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofGallop_02.S_AshenHornbearer_HoofGallop_02"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofGallop_03.S_AshenHornbearer_HoofGallop_03"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HoofGallop_04.S_AshenHornbearer_HoofGallop_04"),
};
constexpr const TCHAR* AshenAggroRoarPaths[2] = {
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_AggroRoar_A.S_AshenHornbearer_AggroRoar_A"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_AggroRoar_B.S_AshenHornbearer_AggroRoar_B"),
};
constexpr const TCHAR* AshenDeathSoundPaths[2] = {
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_Death_A.S_AshenHornbearer_Death_A"),
	TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_Death_B.S_AshenHornbearer_Death_B"),
};
constexpr TCHAR AshenChargeStartAudioPath[]       = TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_ChargeStart.S_AshenHornbearer_ChargeStart");
constexpr TCHAR AshenChargeImpactSwingAudioPath[] = TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_ChargeImpact_Swing.S_AshenHornbearer_ChargeImpact_Swing");
constexpr TCHAR AshenMeleeStompSwingAudioPath[]   = TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_MeleeStomp_Swing.S_AshenHornbearer_MeleeStomp_Swing");
constexpr TCHAR AshenSpinHindKickSwingAudioPath[] = TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_SpinHindKick_Swing.S_AshenHornbearer_SpinHindKick_Swing");
constexpr TCHAR AshenBrazierCastShakeAudioPath[]  = TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_BrazierCast_Shake.S_AshenHornbearer_BrazierCast_Shake");
constexpr TCHAR AshenHitReactAudioPath[]          = TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_HitReact.S_AshenHornbearer_HitReact");
constexpr TCHAR AshenStunAudioPath[]              = TEXT("/Game/Monsters/AshenHornbearer/Audio/S_AshenHornbearer_Stun.S_AshenHornbearer_Stun");
constexpr TCHAR PlayerMeleeHitQuickAudioPath[]    = TEXT("/Game/Audio/WeaponHit20260916/S_MeleeHit_Quick.S_MeleeHit_Quick");

constexpr float BrazierBaseLightIntensity = 1.65f;
constexpr float BrazierFireOnDistSq       = 3400.f * 3400.f;
constexpr float BrazierFireOffDistSq      = 4000.f * 4000.f;
constexpr float DeathRagdollLeadSeconds   = 0.55f; // Dramatic lateral balance-loss lean (0->20 deg right) before Scheme C V2 Chaos takeover!

TAutoConsoleVariable<int32> CVarAshenBrazierFire(
	TEXT("fps.AshenHornbearer.BrazierFire"), 1,
	TEXT("Toggle live burning Niagara flames in AshenHornbearer antler braziers (1=ON, 0=OFF)."),
	ECVF_Default);

TAutoConsoleVariable<int32> CVarAshenDeathRagdoll(
	TEXT("fps.AshenHornbearer.DeathRagdoll"), 1,
	TEXT("Toggle Scheme C V2 Chaos decaying SLERP muscle-tone ragdoll on AshenHornbearer death (1=Ragdoll, 0=Animated fallback)."),
	ECVF_Default);

bool IsAshenDedicatedServerRuntime(const AActor* Actor)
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

float MinLocalPlayerDistSq(const UWorld* World, const FVector& Location)
{
	if (!World) return BIG_NUMBER;
	float BestDistSq = BIG_NUMBER;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		if (!PC || !PC->IsLocalController()) continue;
		FVector ViewLoc;
		FRotator ViewRot;
		PC->GetPlayerViewPoint(ViewLoc, ViewRot);
		BestDistSq = FMath::Min(BestDistSq, float(FVector::DistSquared(ViewLoc, Location)));
	}
	return BestDistSq;
}
} // namespace

AAshenHornbearerLord::AAshenHornbearerLord(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetCullDistanceSquared(FMath::Square(9500.f));

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	AIControllerClass = AMonsterAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	// 275.5 cm towering Sacred Stag Lord: Capsule 62 x 102 (204 cm) matches existing HandBrain (62x204) SupportedAgent!
	GetCapsuleComponent()->InitCapsuleSize(62.f, 102.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	BaseEyeHeight = 96.f;

	// -104.2 cm = -102.0 half-height - 2.2 cm UE MIN_FLOOR_DIST compensation so all 4 hooves stand flush on terrain
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -104.2f));
	GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GetMesh()->SetCollisionObjectType(ECC_Pawn);
	GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GetMesh()->SetAnimInstanceClass(UAshenHornbearerAnimInstance::StaticClass());
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	GetMesh()->bEnableUpdateRateOptimizations = true;
	GetMesh()->bReceivesDecals = false;
	GetMesh()->bVisibleInRayTracing = false;
	GetMesh()->bAffectDistanceFieldLighting = false;

	// Soft ue5-lighting-workflow compliant warm golden firelight inside both antler fire braziers
	// (Unitless, non-inverse-sq, k=7.2, shadow-free, InvExp=0.74, 13.3Hz flicker, disabled completely on Dedicated Server).
	auto InitBrazierLight = [this](const TCHAR* CompName) -> UPointLightComponent*
	{
		UPointLightComponent* Light = CreateDefaultSubobject<UPointLightComponent>(CompName);
		Light->SetupAttachment(GetMesh());
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetUseInverseSquaredFalloff(false);
		Light->SetIntensityUnits(ELightUnits::Unitless);
		Light->SetLightFalloffExponent(7.2f);
		Light->SetCastShadows(false);
		Light->SetCastVolumetricShadow(false);
		Light->SetVolumetricScatteringIntensity(0.f);
		Light->SetLightColor(FLinearColor(1.0f, 0.50f, 0.16f));
		Light->SetIntensity(BrazierBaseLightIntensity);
		Light->SetAttenuationRadius(340.f);
		Light->SetSourceRadius(20.f);
		Light->SetSoftSourceRadius(34.f);
		Light->SetSpecularScale(0.28f);
		Light->SetInverseExposureBlend(0.74f);
		Light->MaxDrawDistance = 4200.f;
		Light->MaxDistanceFadeRange = 800.f;
		return Light;
	};
	BrazierLightL = InitBrazierLight(TEXT("BrazierLightL"));
	BrazierLightR = InitBrazierLight(TEXT("BrazierLightR"));

	// Live Burning Niagara Flames in both ~55 cm golden antler fire basins (world-up buoyancy, 0 Dedicated Server cost!)
	auto InitBrazierFire = [this](const TCHAR* CompName) -> UNiagaraComponent*
	{
		UNiagaraComponent* Fire = CreateDefaultSubobject<UNiagaraComponent>(CompName);
		Fire->SetupAttachment(GetMesh());
		Fire->SetUsingAbsoluteRotation(true);
		Fire->SetWorldRotation(FRotator::ZeroRotator);
		Fire->SetRelativeLocation(FVector(0.f, 0.f, 4.f));
		Fire->SetRelativeScale3D(FVector(0.46f, 0.46f, 0.56f));
		Fire->SetAutoActivate(false);
		Fire->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Fire->SetCanEverAffectNavigation(false);
		Fire->SetCastShadow(false);
		Fire->SetVisibleInRayTracing(false);
		Fire->bAffectDistanceFieldLighting = false;
		Fire->bReceivesDecals = false;
		Fire->SetCullDistance(4500.f);
		Fire->SetAllowScalability(true);
		return Fire;
	};
	BrazierFireL = InitBrazierFire(TEXT("BrazierFireL"));
	BrazierFireR = InitBrazierFire(TEXT("BrazierFireR"));

	bUseControllerRotationYaw = false;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bOrientRotationToMovement = true;
		Move->RotationRate = FRotator(0.f, 340.f, 0.f);
		Move->MaxWalkSpeed = ChaseRunSpeed;
		Move->MaxAcceleration = 1550.f;
		Move->BrakingDecelerationWalking = 1500.f;
		Move->bRunPhysicsWithNoController = true;
		Move->MaxStepHeight = 40.f;
		Move->SetWalkableFloorAngle(48.f);
		Move->bCanWalkOffLedges = false;
		// Wide 62x204 quadruped capsule: use native rounded capsule stair support (ConfigureWideBodyStairs)
		// so broad hooves never catch on stair risers or curbs while matching HandBrain (62x204) NavAgent!
		if (auto* MonsterMove = Cast<UMonsterCharacterMovementComponent>(Move))
		{
			MonsterMove->ConfigureWideBodyStairs(62.f, 204.f);
		}
		else
		{
			Move->SetUpdateNavAgentWithOwnersCollisions(false);
			Move->NavAgentProps.AgentRadius = 62.f;
			Move->NavAgentProps.AgentHeight = 204.f;
			Move->NavAgentProps.AgentStepHeight = 40.f;
		}
	}

	// Calibrate close melee & kick ranges against the giant stag's 3-node quadruped envelope (+132 front / -126 rear + 42 player = 170-176 cm contact)!
	const float MinerLongBase = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange);
	StopRange = FMath::Max(285.f, MinerLongBase);
	MeleeMaxRange = FMath::Max(325.f, MinerLongBase + 40.f);
	MeleeHitRadius = FMath::Max(370.f, MinerLongBase + 85.f);
	SpinHindKickMaxRange = FMath::Max(345.f, MinerLongBase + 60.f);
	SpinHindKickHitRadius = FMath::Max(400.f, MinerLongBase + 115.f);
	ChargeTriggerImpactRange = 265.f;
	ChargeGoreRadius = 385.f;

	Tags.AddUnique(TEXT("Enemy"));
	Tags.AddUnique(TEXT("Lord"));
	Tags.AddUnique(TEXT("AshenHornbearer"));
}

void AAshenHornbearerLord::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	auto Add = [&Out](const TCHAR* Path)
	{
		FSoftObjectPath P(Path);
		if (P.IsValid()) Out.AddUnique(MoveTemp(P));
	};
	Add(AshenMeshPath);
	if (bIncludeVisuals)
	{
		// Active state-machine clips (Run directly reuses ChargeLoop; Dedicated Server runs pure C++ timers with mesh tick disabled!)
		Add(AshenIdleAnimPath);
		Add(AshenWalkAnimPath);
		Add(AshenHitReactAnimPath);
		Add(AshenStunAnimPath);
		Add(AshenKnockdownAnimPath);
		Add(AshenDownLoopAnimPath);
		Add(AshenGetUpAnimPath);
		Add(AshenChargeStartAnimPath);
		Add(AshenChargeLoopAnimPath);
		Add(AshenChargeImpactAnimPath);
		Add(AshenMeleeDoubleStompAnimPath);
		Add(AshenBrazierFireCastAnimPath);
		Add(AshenSpinHindKickAnimPath);
		Add(AshenDeathAnimPath);
		Add(TEXT("/Game/Monsters/AshenHornbearer/Materials/M_AshenHornbearer_Body.M_AshenHornbearer_Body"));
		Add(TEXT("/Game/Monsters/AshenHornbearer/Materials/M_AshenHornbearer_Ribbon.M_AshenHornbearer_Ribbon"));
		Add(TEXT("/Game/Monsters/AshenHornbearer/Materials/M_AshenHornbearer_Chain.M_AshenHornbearer_Chain"));
		Add(TEXT("/Game/Monsters/AshenHornbearer/Materials/M_AshenHornbearer_Foliage.M_AshenHornbearer_Foliage"));
		Add(ApprovedBrazierFirePath);
		for (int32 i = 0; i < 4; ++i) { Add(AshenHoofWalkPaths[i]); Add(AshenHoofGallopPaths[i]); }
		for (int32 i = 0; i < 2; ++i) { Add(AshenAggroRoarPaths[i]); Add(AshenDeathSoundPaths[i]); }
		Add(AshenChargeStartAudioPath);
		Add(AshenChargeImpactSwingAudioPath);
		Add(AshenMeleeStompSwingAudioPath);
		Add(AshenSpinHindKickSwingAudioPath);
		Add(AshenBrazierCastShakeAudioPath);
		Add(AshenHitReactAudioPath);
		Add(AshenStunAudioPath);
		Add(PlayerMeleeHitQuickAudioPath);
	}
	AAshenChargeFireTrail::GatherAssetPaths(Out, bIncludeVisuals);
	AAshenBrazierFireball::GatherAssetPaths(Out, bIncludeVisuals);
}

void AAshenHornbearerLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AAshenHornbearerLord, MaxHealth);
	DOREPLIFETIME(AAshenHornbearerLord, Health);
	DOREPLIFETIME(AAshenHornbearerLord, State);
	DOREPLIFETIME(AAshenHornbearerLord, StateSerial);
	DOREPLIFETIME(AAshenHornbearerLord, TrackedTarget);
	DOREPLIFETIME(AAshenHornbearerLord, ReplicatedDeathHitZone);
	DOREPLIFETIME(AAshenHornbearerLord, ReplicatedDeathImpulseDir);
	DOREPLIFETIME(AAshenHornbearerLord, ReplicatedDeathAudioVariant);
	DOREPLIFETIME(AAshenHornbearerLord, ReplicatedDeathServerTime);
}

FVector AAshenHornbearerLord::GetPawnViewLocation() const
{
	// On Dedicated Server GetMesh() tick is disabled; never trust unrefreshed SpaceBases (which fall back to feet Z-104 cm)!
	if (!IsAshenDedicatedServerRuntime(this) && GetMesh()
		&& GetMesh()->GetNumComponentSpaceTransforms() > 0 && GetMesh()->DoesSocketExist(TEXT("head")))
	{
		return GetMesh()->GetSocketLocation(TEXT("head"));
	}
	return GetActorLocation() + GetActorForwardVector().GetSafeNormal2D() * 110.f + FVector(0.f, 0.f, BaseEyeHeight);
}

void AAshenHornbearerLord::EnsureAssetsLoaded()
{
	if (bAssetsLoaded) return;
	bAssetsLoaded = true;

	if (GetMesh() && !GetMesh()->GetSkeletalMeshAsset())
	{
		if (USkeletalMesh* Loaded = LoadObject<USkeletalMesh>(nullptr, AshenMeshPath))
		{
			GetMesh()->SetSkeletalMesh(Loaded);
		}
	}
	if (!IsAshenDedicatedServerRuntime(this) && Combat && !Combat->HitClip)
	{
		const FString Pkg = FPackageName::ObjectPathToPackageName(FString(AshenHitReactAnimPath));
		if (FPackageName::DoesPackageExist(Pkg))
		{
			Combat->HitClip = LoadObject<UAnimSequence>(nullptr, AshenHitReactAnimPath);
		}
	}
	if (!IsAshenDedicatedServerRuntime(this) && !BrazierFireSystemAsset)
	{
		BrazierFireSystemAsset = LoadObject<UNiagaraSystem>(nullptr, ApprovedBrazierFirePath);
	}
	EnsureAudioLoadedLocal();
}

void AAshenHornbearerLord::EnsureAudioLoadedLocal()
{
	if (bAudioLoaded || IsAshenDedicatedServerRuntime(this)) return;
	bAudioLoaded = true;

	auto LoadSfx = [](const TCHAR* Path) -> USoundBase*
	{
		const FString Pkg = FPackageName::ObjectPathToPackageName(FString(Path));
		if (!FPackageName::DoesPackageExist(Pkg)) return nullptr;
		return LoadObject<USoundBase>(nullptr, Path);
	};

	for (int32 i = 0; i < 4; ++i)
	{
		HoofWalkSounds[i]   = LoadSfx(AshenHoofWalkPaths[i]);
		HoofGallopSounds[i] = LoadSfx(AshenHoofGallopPaths[i]);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		AggroRoarSounds[i] = LoadSfx(AshenAggroRoarPaths[i]);
		DeathSounds[i]     = LoadSfx(AshenDeathSoundPaths[i]);
	}
	ChargeStartSound         = LoadSfx(AshenChargeStartAudioPath);
	ChargeImpactSwingSound   = LoadSfx(AshenChargeImpactSwingAudioPath);
	MeleeStompSwingSound     = LoadSfx(AshenMeleeStompSwingAudioPath);
	SpinHindKickSwingSound   = LoadSfx(AshenSpinHindKickSwingAudioPath);
	BrazierCastShakeSound    = LoadSfx(AshenBrazierCastShakeAudioPath);
	HitReactSound            = LoadSfx(AshenHitReactAudioPath);
	StunSound                = LoadSfx(AshenStunAudioPath);
	PlayerMeleeHitQuickSound = LoadSfx(PlayerMeleeHitQuickAudioPath);

	auto MakeAtten = [this](const TCHAR* Name, float InnerRad, float FalloffDist) -> USoundAttenuation*
	{
		USoundAttenuation* Atten = NewObject<USoundAttenuation>(this, Name, RF_Transient);
		Atten->Attenuation.bAttenuate = true;
		Atten->Attenuation.bSpatialize = true;
		Atten->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::Logarithmic;
		Atten->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		Atten->Attenuation.AttenuationShapeExtents = FVector(InnerRad, 0.f, 0.f);
		Atten->Attenuation.FalloffDistance = FalloffDist;
		return Atten;
	};
	BodyAudioAttenuation  = MakeAtten(TEXT("AshenBodyAudioAtten"),  380.f, 3000.f);
	VocalAudioAttenuation = MakeAtten(TEXT("AshenVocalAudioAtten"), 580.f, 4600.f);
}

void AAshenHornbearerLord::PlayAshenSoundLocal(USoundBase* Sound, const FVector& Location, float Volume, float Pitch, bool bVocalRange)
{
	if (!Sound || IsAshenDedicatedServerRuntime(this) || !GetWorld()) return;
	EnsureAudioLoadedLocal();
	USoundAttenuation* Atten = bVocalRange ? VocalAudioAttenuation.Get() : BodyAudioAttenuation.Get();
	UGameplayStatics::PlaySoundAtLocation(this, Sound, Location, Volume, Pitch, 0.f, Atten);
}

void AAshenHornbearerLord::MulticastPlayAggroRoar_Implementation(uint8 VariantIndex)
{
	if (IsAshenDedicatedServerRuntime(this)) return;
	EnsureAudioLoadedLocal();
	USoundBase* Roar = AggroRoarSounds[VariantIndex & 1].Get();
	if (!Roar) Roar = AggroRoarSounds[0].Get();
	PlayAshenSoundLocal(Roar, GetPawnViewLocation(), 1.12f, FMath::FRandRange(0.96f, 1.04f), true);
}

void AAshenHornbearerLord::MulticastPlayAttackHitSound_Implementation(FVector_NetQuantize HitLocation, uint8 AttackKind)
{
	if (IsAshenDedicatedServerRuntime(this)) return;
	EnsureAudioLoadedLocal();
	float Vol = 1.08f;
	float Pitch = 1.0f;
	switch (AttackKind)
	{
	case 0: Vol = 1.05f; Pitch = FMath::FRandRange(0.97f, 1.04f); break; // MeleeStomp hit 1
	case 1: Vol = 1.15f; Pitch = FMath::FRandRange(0.90f, 0.96f); break; // MeleeStomp hit 2 heavy
	case 2: Vol = 1.22f; Pitch = FMath::FRandRange(0.84f, 0.89f); break; // ChargeGore toss impact
	case 3: Vol = 1.28f; Pitch = FMath::FRandRange(0.80f, 0.85f); break; // SpinHindKick 5m knockback
	default: break;
	}
	PlayAshenSoundLocal(PlayerMeleeHitQuickSound.Get(), FVector(HitLocation), Vol, Pitch, false);
}

void AAshenHornbearerLord::PlayStateEntryAudioLocal()
{
	if (IsAshenDedicatedServerRuntime(this) || !GetWorld()) return;
	EnsureAudioLoadedLocal();
	const float Now = GetWorld()->GetTimeSeconds();
	const FVector BodyLoc = GetActorLocation() + FVector(0.f, 0.f, 75.f);
	const FVector HeadLoc = GetPawnViewLocation();

	switch (State)
	{
	case EAshenHornbearerState::ChargeStart:
		PlayAshenSoundLocal(ChargeStartSound.Get(), HeadLoc, 1.08f, FMath::FRandRange(0.97f, 1.03f), true);
		break;
	case EAshenHornbearerState::ChargeImpact:
		PlayAshenSoundLocal(ChargeImpactSwingSound.Get(), HeadLoc, 1.10f, FMath::FRandRange(0.97f, 1.03f), false);
		break;
	case EAshenHornbearerState::Attack:
		PlayAshenSoundLocal(MeleeStompSwingSound.Get(), BodyLoc, 1.06f, FMath::FRandRange(0.97f, 1.03f), false);
		break;
	case EAshenHornbearerState::SpinHindKick:
		PlayAshenSoundLocal(SpinHindKickSwingSound.Get(), BodyLoc, 1.10f, FMath::FRandRange(0.97f, 1.03f), false);
		break;
	case EAshenHornbearerState::BrazierFireCast:
		PlayAshenSoundLocal(BrazierCastShakeSound.Get(), HeadLoc, 1.04f, FMath::FRandRange(0.97f, 1.03f), true);
		break;
	case EAshenHornbearerState::HitReact:
		if (Now - LastHitReactSoundTime >= 0.45f)
		{
			LastHitReactSoundTime = Now;
			PlayAshenSoundLocal(HitReactSound.Get(), HeadLoc, 1.02f, FMath::FRandRange(0.95f, 1.05f), true);
		}
		break;
	case EAshenHornbearerState::Stun:
		if (Now - LastStunSoundTime >= 2.00f)
		{
			LastStunSoundTime = Now;
			PlayAshenSoundLocal(StunSound.Get(), HeadLoc, 1.04f, FMath::FRandRange(0.96f, 1.04f), true);
		}
		break;
	default:
		break;
	}
}

void AAshenHornbearerLord::UpdateHoofstepAudioLocal(const UAshenHornbearerAnimInstance* Anim, float DeltaSeconds)
{
	if (!Anim || IsAshenDedicatedServerRuntime(this) || IsMonsterDead() || !GetWorld()) return;
	EnsureAudioLoadedLocal();

	const float WalkLen   = (Anim->WalkClip && Anim->WalkClip->GetPlayLength() > 0.05f) ? Anim->WalkClip->GetPlayLength() : 1.40f;
	const float RunLen    = (Anim->RunClip && Anim->RunClip->GetPlayLength() > 0.05f) ? Anim->RunClip->GetPlayLength() : 0.80f;
	const float ChargeLen = (Anim->ChargeLoopClip && Anim->ChargeLoopClip->GetPlayLength() > 0.05f) ? Anim->ChargeLoopClip->GetPlayLength() : 0.567f;

	const float CurWalkPh   = FMath::Fmod(FMath::Max(0.f, Anim->WalkTime) / WalkLen, 1.f);
	const float CurRunPh    = FMath::Fmod(FMath::Max(0.f, Anim->RunTime) / RunLen, 1.f);
	const float CurChargePh = FMath::Fmod(FMath::Max(0.f, Anim->PrimaryTime) / ChargeLen, 1.f);

	if (!bAudioPhaseInitialized)
	{
		PrevWalkAudioPhase   = CurWalkPh;
		PrevRunAudioPhase    = CurRunPh;
		PrevChargeAudioPhase = CurChargePh;
		bAudioPhaseInitialized = true;
		return;
	}

	auto CrossedBeat = [](float PrevPh, float CurPh, const float* Beats, int32 Count) -> bool
	{
		for (int32 i = 0; i < Count; ++i)
		{
			const float B = Beats[i];
			if (PrevPh <= CurPh)
			{
				if (PrevPh < B && B <= CurPh) return true;
			}
			else
			{
				if (PrevPh < B || B <= CurPh) return true;
			}
		}
		return false;
	};

	const float Now = GetWorld()->GetTimeSeconds();
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 102.f;
	const FVector GroundLoc = GetActorLocation() - FVector(0.f, 0.f, HalfH - 6.f);
	const bool bOnGround = !GetCharacterMovement() || GetCharacterMovement()->IsMovingOnGround();

	if (bOnGround && (Now - LastHoofSoundTime >= 0.075f))
	{
		if (State == EAshenHornbearerState::ChargeRush)
		{
			static constexpr float GallopBeats[4] = { 0.06f, 0.24f, 0.40f, 0.62f };
			if (CrossedBeat(PrevChargeAudioPhase, CurChargePh, GallopBeats, 4))
			{
				int32 Idx = FMath::RandRange(0, 3);
				if (Idx == LastGallopHoofIndex) Idx = (Idx + 1) & 3;
				LastGallopHoofIndex = Idx;
				LastHoofSoundTime = Now;
				PlayAshenSoundLocal(HoofGallopSounds[Idx].Get(), GroundLoc, 1.08f, FMath::FRandRange(0.96f, 1.06f), false);
			}
		}
		else if ((State == EAshenHornbearerState::Chase || State == EAshenHornbearerState::Walk || State == EAshenHornbearerState::Returning)
			&& Anim->MoveAlpha > 0.25f && SmoothedSpeed2D > 45.f)
		{
			if (Anim->RunAlpha >= 0.45f)
			{
				static constexpr float GallopBeats[4] = { 0.06f, 0.24f, 0.40f, 0.62f };
				if (CrossedBeat(PrevRunAudioPhase, CurRunPh, GallopBeats, 4))
				{
					int32 Idx = FMath::RandRange(0, 3);
					if (Idx == LastGallopHoofIndex) Idx = (Idx + 1) & 3;
					LastGallopHoofIndex = Idx;
					LastHoofSoundTime = Now;
					const float Vol = 0.90f * FMath::Clamp(SmoothedSpeed2D / FMath::Max(1.f, ChaseRunSpeed), 0.70f, 1.12f);
					PlayAshenSoundLocal(HoofGallopSounds[Idx].Get(), GroundLoc, Vol, FMath::FRandRange(0.93f, 1.04f), false);
				}
			}
			else
			{
				static constexpr float WalkBeats[4] = { 0.02f, 0.27f, 0.52f, 0.77f };
				if (CrossedBeat(PrevWalkAudioPhase, CurWalkPh, WalkBeats, 4))
				{
					int32 Idx = FMath::RandRange(0, 3);
					if (Idx == LastWalkHoofIndex) Idx = (Idx + 1) & 3;
					LastWalkHoofIndex = Idx;
					LastHoofSoundTime = Now;
					const float Vol = 0.76f * FMath::Clamp(SmoothedSpeed2D / FMath::Max(1.f, PatrolWalkSpeed), 0.55f, 1.08f);
					PlayAshenSoundLocal(HoofWalkSounds[Idx].Get(), GroundLoc, Vol, FMath::FRandRange(0.94f, 1.06f), false);
				}
			}
		}
	}

	PrevWalkAudioPhase   = CurWalkPh;
	PrevRunAudioPhase    = CurRunPh;
	PrevChargeAudioPhase = CurChargePh;
}

void AAshenHornbearerLord::BeginPlay()
{
	EnsureAssetsLoaded();
	Super::BeginPlay();

	HomeLocation = GetActorLocation();
	PrevYawDeg = float(GetActorRotation().Yaw);
	bHasPrevYaw = true;

	if (HasAuthority())
	{
		MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Health = MaxHealth;
		MonsterToughnessProfiles::Apply(this, Rank);
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->MemorySeconds = FMath::Max(AI->MemorySeconds, 20.f);
			AI->WanderRadius = 600.f;
			AI->GroupAlertRadius = 1500.f;
		}
	}
	else
	{
		MonsterTraits::ApplyActorTraitTags(this);
	}

	if (Combat)
	{
		if (UCombatStatusFormula* StatusComp = FindComponentByClass<UCombatStatusFormula>())
		{
			Combat->CacheStatusComponent(StatusComp);
		}
	}

	if (IsAshenDedicatedServerRuntime(this))
	{
		if (GetMesh())
		{
			GetMesh()->SetComponentTickEnabled(false);
		}
		for (UPointLightComponent* L : { BrazierLightL.Get(), BrazierLightR.Get() })
		{
			if (L)
			{
				L->SetIntensity(0.f);
				L->SetVisibility(false);
				L->Deactivate();
				L->SetComponentTickEnabled(false);
			}
		}
		for (UNiagaraComponent* F : { BrazierFireL.Get(), BrazierFireR.Get() })
		{
			if (F)
			{
				F->DeactivateImmediate();
				F->SetVisibility(false);
				F->SetComponentTickEnabled(false);
			}
		}
	}
	else if (GetMesh())
	{
		if (BrazierLightL && GetMesh()->DoesSocketExist(TEXT("brazier_l")))
		{
			BrazierLightL->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("brazier_l"));
			BrazierLightL->SetRelativeLocation(FVector(0.f, 0.f, 22.f));
		}
		if (BrazierLightR && GetMesh()->DoesSocketExist(TEXT("brazier_r")))
		{
			BrazierLightR->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("brazier_r"));
			BrazierLightR->SetRelativeLocation(FVector(0.f, 0.f, 22.f));
		}

		// Late-Join dead guard: if replicated already Dead before BeginPlay, never ignite flames on corpse!
		if (IsMonsterDead())
		{
			bBrazierFiresExtinguished = true;
			SetBrazierFiresActiveLocal(false, true);
			for (UPointLightComponent* L : { BrazierLightL.Get(), BrazierLightR.Get() })
			{
				if (L)
				{
					L->SetIntensity(0.f);
					L->SetVisibility(false);
				}
			}
		}
		else
		{
			SetupBrazierFiresLocal();
		}
	}

	ApplyStatePresentation(true);
}

void AAshenHornbearerLord::EndPlay(const EEndPlayReason::Type Reason)
{
	StopChargeMotion();
	if (HasAuthority())
	{
		EndChargeFireTrailAuthority();
		CancelActiveBrazierFireballsAuthority();
	}
	SetBrazierFiresActiveLocal(false, true);
	ReleaseDeathRagdollBudget();
	Super::EndPlay(Reason);
}

void AAshenHornbearerLord::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	if (HasAuthority())
	{
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(NewController))
		{
			AI->MemorySeconds = FMath::Max(AI->MemorySeconds, 20.f);
			AI->WanderRadius = 600.f;
			AI->GroupAlertRadius = 1500.f;
		}
	}
}

void AAshenHornbearerLord::SetupBrazierFiresLocal()
{
	if (IsAshenDedicatedServerRuntime(this) || !GetMesh() || !BrazierFireSystemAsset)
	{
		return;
	}

	auto BindFire = [this](UNiagaraComponent* Comp, const TCHAR* SocketName)
	{
		if (!Comp) return;
		if (GetMesh()->DoesSocketExist(SocketName))
		{
			Comp->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, SocketName);
		}
		Comp->SetUsingAbsoluteRotation(true);
		Comp->SetWorldRotation(FRotator::ZeroRotator);
		Comp->SetRelativeLocation(FVector(0.f, 0.f, 4.f));
		Comp->SetRelativeScale3D(FVector(0.46f, 0.46f, 0.56f));
		if (Comp->GetAsset() != BrazierFireSystemAsset)
		{
			Comp->SetAsset(BrazierFireSystemAsset);
		}
		// Keep pure vivid fire tongues & rising sparks inside antler basins; disable dense white smoke cloud
		Comp->SetEmitterEnable(TEXT("Smoke"), false);
		Comp->SetEmitterEnable(TEXT("SparseNativeSmoke"), false);
		Comp->SetCastShadow(false);
		Comp->bReceivesDecals = false;
	};

	BindFire(BrazierFireL.Get(), TEXT("brazier_l"));
	BindFire(BrazierFireR.Get(), TEXT("brazier_r"));

	bBrazierFiresExtinguished = false;
	const bool bWantOn = (CVarAshenBrazierFire.GetValueOnGameThread() != 0)
		&& (MinLocalPlayerDistSq(GetWorld(), GetActorLocation()) <= BrazierFireOnDistSq);
	SetBrazierFiresActiveLocal(bWantOn, !bWantOn);
}

void AAshenHornbearerLord::SetBrazierFiresActiveLocal(bool bActive, bool bImmediate)
{
	bBrazierFiresActive = bActive;
	for (UNiagaraComponent* Comp : { BrazierFireL.Get(), BrazierFireR.Get() })
	{
		if (!IsValid(Comp)) continue;
		if (bActive)
		{
			Comp->SetUsingAbsoluteRotation(true);
			Comp->SetWorldRotation(FRotator::ZeroRotator);
			if (!Comp->IsVisible()) Comp->SetVisibility(true);
			if (!Comp->IsActive())
			{
				Comp->Activate(true);
				Comp->SetEmitterEnable(TEXT("Smoke"), false);
				Comp->SetEmitterEnable(TEXT("SparseNativeSmoke"), false);
			}
		}
		else
		{
			if (bImmediate)
			{
				if (Comp->IsActive()) Comp->DeactivateImmediate();
				if (Comp->IsVisible()) Comp->SetVisibility(false);
			}
			else if (Comp->IsActive())
			{
				// Graceful burn-out: stops spawning while existing flames & sparks rise and dissipate naturally!
				Comp->Deactivate();
			}
		}
	}
}

UAshenHornbearerAnimInstance* AAshenHornbearerLord::GetStagAnim() const
{
	return GetMesh() ? Cast<UAshenHornbearerAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr;
}

bool AAshenHornbearerLord::IsWeakpointHit(const FHitResult& Hit) const
{
	const FString Bone = Hit.BoneName.ToString();
	if (Bone.Equals(TEXT("head"), ESearchCase::IgnoreCase)
		|| Bone.Equals(TEXT("snout"), ESearchCase::IgnoreCase)
		|| Bone.Equals(TEXT("chest_medallion_01"), ESearchCase::IgnoreCase)
		|| Bone.Equals(TEXT("chest_medallion_02"), ESearchCase::IgnoreCase))
	{
		return true;
	}
	return false;
}

bool AAshenHornbearerLord::IsMonsterControlled() const
{
	if (IsMonsterKnockedDown() || State == EAshenHornbearerState::Stun || State == EAshenHornbearerState::HitReact)
	{
		return true;
	}
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : FindComponentByClass<UCombatStatusFormula>())
	{
		if (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()) return true;
	}
	return Combat && Combat->IsImmobileReaction();
}

bool AAshenHornbearerLord::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = Health;
	OutMaxHealth = MaxHealth;
	OutName = DisplayName;
	return true;
}

void AAshenHornbearerLord::SetMonsterTarget(APawn* NewTarget)
{
	if (!HasAuthority()) return;
	const bool bWasIdleUnaware = !TrackedTarget.IsValid();
	TrackedTarget = NewTarget;
	if (bWasIdleUnaware && IsValid(NewTarget) && !IsMonsterDead() && AggroRoarCooldownLeft <= 0.f)
	{
		AggroRoarCooldownLeft = 10.f;
		MulticastPlayAggroRoar(FMath::RandBool() ? 1 : 0);
	}
}

float AAshenHornbearerLord::GetMonsterStopRange() const
{
	// Envelope-aware dynamic stopping contract (Forebody +132 + Player 42 = 174 cm flush contact):
	//   - LOS blocked by pillar/cover: 188 cm (> 174 cm envelope contact!) so AI sidesteps cleanly without grinding!
	//   - Close attack ready (Melee or HindKick): 285 cm (strictly inside 325/345 cm triggers!)
	//   - Brief close-attack cooldown: 265 cm (keeps intense boss pressure while preserving readable hoof/antler framing!)
	constexpr float BlockedStopCm = 188.f;
	if (APawn* TargetPawn = TrackedTarget.Get(); IsValid(TargetPawn) && !HasUnobstructedCombatSight(TargetPawn))
	{
		return BlockedStopCm;
	}
	const float BaseDist = FMath::Max(MeleeMaxRange, 325.f);
	const bool bCloseReady = (CloseAttackCadenceLeft <= 0.f) && (MeleeCooldownLeft <= 0.f || SpinHindKickCooldownLeft <= 0.f);
	return FMath::Max(BlockedStopCm, bCloseReady ? (BaseDist - 40.f) : (BaseDist - 60.f));
}

float AAshenHornbearerLord::GetMonsterStopHoldGrace() const
{
	// Zero grace when any routine close attack is ready so the stag NEVER pauses outside trigger distance!
	const bool bCloseReady = (CloseAttackCadenceLeft <= 0.f) && (MeleeCooldownLeft <= 0.f || SpinHindKickCooldownLeft <= 0.f);
	return bCloseReady ? 0.f : 24.f;
}

void AAshenHornbearerLord::NotifyAIResumedFromActionAuthority()
{
	if (!HasAuthority()) return;
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->UpdateKnowledge();
	}
}

bool AAshenHornbearerLord::CanMeleeTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (MeleeCooldownLeft > 0.f || CloseAttackCadenceLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	if (!Move || !Move->IsMovingOnGround()) return false;

	const float TriggerDist = FMath::Max(MeleeMaxRange, 325.f);
	if (IceWallCombat::BlockingWall(this, Candidate, TriggerDist, 0.35f))
	{
		return true;
	}

	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(Candidate, SelfLoc);
	const float DistSq2D = float(FVector::DistSquared2D(SelfLoc, TargetLoc));
	if (DistSq2D > FMath::Square(TriggerDist)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > GetMonsterVerticalTolerance()) return false;

	// Prevent blind rear-facing melee whiffs (envelope-aware point-blank threshold ~205 cm; beyond that let pivot/SpinHindKick handle rear!)
	if (DistSq2D > FMath::Square(205.f))
	{
		const FVector ToTarget2D = (TargetLoc - SelfLoc).GetSafeNormal2D();
		if (!ToTarget2D.IsNearlyZero() && FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), ToTarget2D) < 0.32f)
		{
			return false;
		}
	}

	return HasUnobstructedCombatSight(Candidate);
}

bool AAshenHornbearerLord::HasUnobstructedCombatSight(const APawn* Target, const TArray<APawn*>* IgnoredOpponents) const
{
	UWorld* World = GetWorld();
	if (!World || !IsValid(Target)) return false;

	const APawn* Body = MonsterTargeting::ContactBody(Target);
	const FVector BodyLoc = VillageDefenseCombat::Aim(Target, GetActorLocation());
	const FVector SelfLoc = GetActorLocation();
	const FVector TraceStart(SelfLoc.X, SelfLoc.Y, SelfLoc.Z + 25.f);
	const FVector TraceEnd(BodyLoc.X, BodyLoc.Y, BodyLoc.Z + 20.f);

	FCollisionQueryParams Q(SCENE_QUERY_STAT(AshenHornbearerCombatSight), false, this);
	Q.AddIgnoredActor(Target);
	if (Body && Body != Target)
	{
		Q.AddIgnoredActor(Body);
	}
	if (IgnoredOpponents)
	{
		for (APawn* Opp : *IgnoredOpponents)
		{
			if (!IsValid(Opp)) continue;
			Q.AddIgnoredActor(Opp);
			if (const APawn* OppBody = MonsterTargeting::ContactBody(Opp); OppBody && OppBody != Opp)
			{
				Q.AddIgnoredActor(OppBody);
			}
		}
	}

	FHitResult BlockHit;
	return !MagicOcclusion::TraceBlocker(World, TraceStart, TraceEnd, Q, BlockHit, this);
}

bool AAshenHornbearerLord::CanChargeTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (ChargeCooldownLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
	{
		if (Status->BlocksMovement()) return false;
	}
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	const UCapsuleComponent* Cap = GetCapsuleComponent();
	if (!Move || !Move->IsMovingOnGround() || !Cap) return false;

	const FVector SelfLoc = GetActorLocation();
	const APawn* Body = MonsterTargeting::ContactBody(Candidate);
	const FVector TargetLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
	const float DistSq2D = float(FVector::DistSquared2D(SelfLoc, TargetLoc));
	if (DistSq2D < FMath::Square(ChargeMinRange) || DistSq2D > FMath::Square(ChargeMaxRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > GetMonsterVerticalTolerance()) return false;

	// Verify both line-of-sight and capsule corridor clearance so stag doesn't charge blind into a solid wall/rock/pillar
	if (!HasUnobstructedCombatSight(Candidate))
	{
		return false;
	}
	if (const UWorld* World = GetWorld())
	{
		FVector Dir = TargetLoc - SelfLoc;
		Dir.Z = 0.f;
		const float Dist2D = Dir.Size();
		if (Dist2D < 80.f) return false;
		Dir /= Dist2D;

		const float HalfH = Cap->GetScaledCapsuleHalfHeight();
		const float CapR = Cap->GetScaledCapsuleRadius();
		const float CheckDist = FMath::Min(Dist2D, 320.f);
		const FVector ProbePt = SelfLoc + Dir * CheckDist;

		FCollisionQueryParams Params(SCENE_QUERY_STAT(AshenHornbearerChargeCorridor), false, this);
		Params.AddIgnoredActor(Candidate);
		if (Body && Body != Candidate)
		{
			Params.AddIgnoredActor(Body);
		}

		FHitResult FloorHit;
		const FCollisionObjectQueryParams StaticObjParams(ECollisionChannel::ECC_WorldStatic);
		if (!World->LineTraceSingleByObjectType(FloorHit, ProbePt + FVector(0.f, 0.f, 120.f), ProbePt - FVector(0.f, 0.f, 280.f), StaticObjParams, Params)
			|| !Move->IsWalkable(FloorHit)
			|| FMath::Abs(float(FloorHit.ImpactPoint.Z) - (float(SelfLoc.Z) - HalfH)) > 95.f)
		{
			return false;
		}

		FCollisionResponseParams Response(Cap->GetCollisionResponseToChannels());
		Response.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
		const FCollisionShape Shape = FCollisionShape::MakeCapsule(FMath::Max(18.f, CapR - 4.f), FMath::Max(CapR, HalfH - 12.f));
		const FVector SweepEnd = FloorHit.ImpactPoint + FVector(0.f, 0.f, HalfH + 4.f);
		FHitResult BlockHit;
		if (World->SweepSingleByChannel(BlockHit, SelfLoc, SweepEnd, FQuat::Identity, Cap->GetCollisionObjectType(), Shape, Params, Response))
		{
			return false;
		}
	}
	return true;
}

bool AAshenHornbearerLord::CanBrazierFireTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (BrazierFireCooldownLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	if (!Move || !Move->IsMovingOnGround()) return false;

	const FVector SelfLoc = GetActorLocation();
	const APawn* Body = MonsterTargeting::ContactBody(Candidate);
	const FVector TargetLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
	const float DistSq2D = float(FVector::DistSquared2D(SelfLoc, TargetLoc));
	if (DistSq2D < FMath::Square(BrazierFireMinRange) || DistSq2D > FMath::Square(BrazierFireMaxRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > 360.f) return false;

	if (const UWorld* World = GetWorld())
	{
		FCollisionQueryParams Q(SCENE_QUERY_STAT(AshenHornbearerBrazierSight), false, this);
		Q.AddIgnoredActor(Candidate);
		if (Body && Body != Candidate)
		{
			Q.AddIgnoredActor(Body);
		}
		FHitResult Hit;
		const FVector CrownEye(SelfLoc.X, SelfLoc.Y, SelfLoc.Z + 115.f);
		const FVector TargetChest(TargetLoc.X, TargetLoc.Y, TargetLoc.Z + 28.f);
		if (World->LineTraceSingleByChannel(Hit, CrownEye, TargetChest, ECC_Visibility, Q))
		{
			const AActor* Blocker = Hit.GetActor();
			if (Blocker && Blocker != Candidate && Blocker != Body && !Blocker->IsA<APawn>())
			{
				return false;
			}
		}
	}
	return true;
}

bool AAshenHornbearerLord::CanSpinHindKickTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (SpinHindKickCooldownLeft > 0.f || CloseAttackCadenceLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	if (!Move || !Move->IsMovingOnGround()) return false;

	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(Candidate, SelfLoc);
	if (FVector::DistSquared2D(SelfLoc, TargetLoc) > FMath::Square(SpinHindKickMaxRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > GetMonsterVerticalTolerance()) return false;

	return HasUnobstructedCombatSight(Candidate);
}

bool AAshenHornbearerLord::CanMonsterAttack(APawn* Candidate) const
{
	return CanMeleeTarget(Candidate) || CanSpinHindKickTarget(Candidate) || CanChargeTarget(Candidate) || CanBrazierFireTarget(Candidate);
}

bool AAshenHornbearerLord::TryStartMonsterAttack(APawn* Candidate)
{
	if (!HasAuthority()) return false;

	// 1. Routine close combat (Miner Standard <= 275 / 290 cm):
	//    Primary bread-and-butter MeleeDoubleStomp + 180° SpinHindKick!
	//    If player flanks behind/beside the stag (Dot < 0.25), immediately prioritize SpinHindKick!
	const bool bCanMelee = CanMeleeTarget(Candidate);
	const bool bCanKick  = CanSpinHindKickTarget(Candidate);
	if (bCanMelee || bCanKick)
	{
		bool bFlanked = false;
		if (IsValid(Candidate))
		{
			const FVector ToTarget2D = (Candidate->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
			if (!ToTarget2D.IsNearlyZero())
			{
				bFlanked = FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), ToTarget2D) < 0.25f;
			}
		}
		const bool bPickKick = bCanKick && (!bCanMelee || bFlanked || bPreferSpinHindKickNext);
		if (bPickKick)
		{
			bPreferSpinHindKickNext = false;
			SpinHindKickTarget = Candidate;
			TrackedTarget = Candidate;
			bSpinHindKickHitConsumed = false;
			SpinHindKickCooldownLeft = SpinHindKickCooldown;

			if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
			{
				AI->StopMovement();
			}
			if (UCharacterMovementComponent* Move = GetCharacterMovement())
			{
				Move->StopMovementImmediately();
				Move->bOrientRotationToMovement = false;
			}
			SetState(EAshenHornbearerState::SpinHindKick, true);
			ForceNetUpdate();
			return true;
		}

		bPreferSpinHindKickNext = true;
		MeleeTarget = Candidate;
		TrackedTarget = Candidate;
		bMeleeHit1Consumed = false;
		bMeleeHit2Consumed = false;
		MeleeCooldownLeft = MeleeCooldown;

		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
		}
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->bOrientRotationToMovement = false;
		}
		SetState(EAshenHornbearerState::Attack, true);
		ForceNetUpdate();
		return true;
	}

	// 2. Mid-to-long range signature specials (Charge CD 20s, Fireball CD 10s; otherwise relentlessly chase for Melee/Kick!):
	const bool bCanCharge = CanChargeTarget(Candidate);
	const bool bCanFire   = CanBrazierFireTarget(Candidate);
	if (!bCanCharge && !bCanFire) return false;

	const bool bPickFire = bCanFire && (!bCanCharge || bPreferBrazierFireNext);
	if (bPickFire)
	{
		bPreferBrazierFireNext = false;
		BrazierFireTarget = Candidate;
		TrackedTarget = Candidate;
		bBrazierChargeSpawned = false;
		bBrazierLeftLaunched = false;
		bBrazierRightLaunched = false;
		BrazierFireCooldownLeft = BrazierFireCooldown;

		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
		}
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->bOrientRotationToMovement = false;
		}
		SetState(EAshenHornbearerState::BrazierFireCast, true);
		ForceNetUpdate();
		return true;
	}

	bPreferBrazierFireNext = true;
	ChargeLockedTarget = Candidate;
	TrackedTarget = Candidate;
	bChargeDirectionLocked = false;
	bChargeImpactHitConsumed = false;
	bChargeBlockedByObstacle = false;
	bChargePreviewAuto = false;
	ChargeCooldownLeft = ChargeCooldown;

	FVector ToTarget = Candidate->GetActorLocation() - GetActorLocation();
	ToTarget.Z = 0.f;
	ChargeDirection = ToTarget.IsNearlyZero() ? GetActorForwardVector().GetSafeNormal2D() : ToTarget.GetSafeNormal();
	if (ChargeDirection.IsNearlyZero()) ChargeDirection = FVector::ForwardVector;

	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->bOrientRotationToMovement = false;
	}
	SetState(EAshenHornbearerState::ChargeStart, true);
	ForceNetUpdate();
	return true;
}

void AAshenHornbearerLord::StopChargeMotion()
{
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (ChargeMotionID != 0)
		{
			Move->RemoveRootMotionSourceByID(ChargeMotionID);
			ChargeMotionID = 0;
		}
		Move->bOrientRotationToMovement = !IsMonsterBusy();
	}
	else
	{
		ChargeMotionID = 0;
	}
}

void AAshenHornbearerLord::BeginChargeRush()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	StopChargeMotion();

	if (ChargeLockedTarget.IsValid() && !bChargeDirectionLocked)
	{
		FVector Aim = ChargeLockedTarget->GetActorLocation() - GetActorLocation();
		Aim.Z = 0.f;
		if (!Aim.IsNearlyZero()) ChargeDirection = Aim.GetSafeNormal();
	}
	if (ChargeDirection.IsNearlyZero()) ChargeDirection = GetActorForwardVector().GetSafeNormal2D();
	if (ChargeDirection.IsNearlyZero()) ChargeDirection = FVector::ForwardVector;
	bChargeDirectionLocked = true;
	SetActorRotation(ChargeDirection.Rotation());

	ChargeStartLoc = GetActorLocation();
	ChargePrevLoc = ChargeStartLoc;
	ChargeBlockedSeconds = 0.f;
	bChargeImpactHitConsumed = false;
	bChargeBlockedByObstacle = false;

	SetState(EAshenHornbearerState::ChargeRush, true);
	StartChargeFireTrailAuthority();

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		const float MoveMul = [&]()
		{
			if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
			{
				return FMath::Clamp(Status->MovementMultiplier(), 0.2f, 1.f);
			}
			return 1.f;
		}();
		const float EffectiveSpeed = FMath::Max(200.f, ChargeSpeed * MoveMul);
		const float MaxRushDist = bChargePreviewAuto ? FMath::Min(ChargeMaxDistance, 820.f) : ChargeMaxDistance;

		TSharedPtr<FRootMotionSource_ConstantForce> Motion = MakeShared<FRootMotionSource_ConstantForce>();
		Motion->InstanceName = TEXT("AshenHornbearerCharge");
		Motion->Priority = 500;
		Motion->AccumulateMode = ERootMotionAccumulateMode::Override;
		Motion->Duration = MaxRushDist / EffectiveSpeed;
		Motion->bInLocalSpace = false;
		Motion->Force = ChargeDirection * EffectiveSpeed;
		Motion->Settings.SetFlag(ERootMotionSourceSettingsFlags::IgnoreZAccumulate);
		Motion->FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::ClampVelocity;
		Motion->FinishVelocityParams.ClampVelocity = 0.f;

		Move->bOrientRotationToMovement = false;
		UMonsterCharacterMovementComponent::GuardTravel(this, Motion->Duration+.3f);
		ChargeMotionID = Move->ApplyRootMotionSource(Motion);
		if (ChargeMotionID == 0)
		{
			SetState(EAshenHornbearerState::ChargeImpact, true);
		}
	}
	ForceNetUpdate();
}

void AAshenHornbearerLord::ExecuteChargeGoreHit()
{
	if (!HasAuthority() || bChargeImpactHitConsumed || IsMonsterDead()) return;
	bChargeImpactHitConsumed = true;

	UWorld* World = GetWorld();
	if (!World) return;

	const FVector SelfLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	// Envelope-aware frontal antler gore reach (Forebody +132 + Player 42 = 174 cm contact -> ~210 cm antler sweep beyond chest!)
	const UEntityContactSubsystem* ContactSub = World->GetSubsystem<UEntityContactSubsystem>();
	const float BaseGoreReach = FMath::Clamp(ChargeGoreRadius, 320.f, 430.f);

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, SelfLoc, BaseGoreReach + 85.f, Opponents);

	const float RawDmg = MonsterDamageBalance::Limit(PhysicalAttack * ChargeDamageMultiplier, 95.f);
	for (APawn* Victim : Opponents)
	{
		if (!IsValid(Victim) || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		float BodyRadius = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
		const FVector BodyLoc = VillageDefenseCombat::Aim(Victim, SelfLoc);

		const FVector ToV = BodyLoc - SelfLoc;
		if (FMath::Abs(ToV.Z) > GetMonsterVerticalTolerance() + 20.f) continue;

		const float CenterDist2D = float(FVector::Dist2D(SelfLoc, BodyLoc));
		const float EffectiveGoreReach = ContactSub
			? ContactSub->ComputeEnvelopeAwareHitReach(this, Victim, BaseGoreReach, 200.f)
			: BaseGoreReach;
		if (CenterDist2D > EffectiveGoreReach) continue;

		const float EnvelopeGap = ContactSub
			? ContactSub->ComputeEnvelopeSurfaceGap(this, Victim)
			: FMath::Max(0.f, CenterDist2D - BodyRadius - 120.f);
		const FVector Dir2D = FVector(ToV.X, ToV.Y, 0.f).GetSafeNormal();
		if (EnvelopeGap > 75.f && !Dir2D.IsNearlyZero() && FVector::DotProduct(Fwd, Dir2D) < 0.15f)
		{
			// Behind the stag's shoulders — outside frontal antler gore arc
			continue;
		}
		if (!HasUnobstructedCombatSight(Victim, &Opponents))
		{
			continue;
		}

		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector TossDir = Dir2D.IsNearlyZero() ? Fwd : Dir2D;
		const FVector ContactPt = BodyLoc + FVector(0.f, 0.f, 25.f) - TossDir * FMath::Min(24.f, BodyRadius * 0.5f);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -TossDir);
		Hit.TraceStart = SelfLoc + FVector(0.f, 0.f, 40.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, RawDmg, TossDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
		// Parry, stun, or death may synchronously interrupt us inside ApplyPointDamage!
		if (State != EAshenHornbearerState::ChargeImpact || IsMonsterDead()) return;

		// Receiver owns parry / guard / dodge i-frames / immunity: apply stun & launch ONLY if health actually dropped!
		const bool bDamageLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (bDamageLanded)
		{
			MulticastPlayAttackHitSound(ContactPt, 2);
		}
		if (bDamageLanded && IsValid(Victim) && !MonsterTargeting::IsDownedArtisan(Victim) && !CombatControl::IsImmune(Victim))
		{
			if (UCombatStatusFormula* VStatus = UCombatStatusFormula::GetOrAdd(Victim))
			{
				VStatus->AddStun(ChargeStunSeconds);
			}
			if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
			{
				// Explosive upward-forward antler gore toss impulse!
				const FVector LaunchVel = TossDir * FMath::Clamp(ChargeKnockbackDistance * 2.4f, 380.f, 760.f) + FVector(0.f, 0.f, 360.f);
				VictimChar->LaunchCharacter(LaunchVel, true, true);
			}
		}
	}
}

void AAshenHornbearerLord::ExecuteMeleeStompHit(bool bSecondStrike)
{
	if (!HasAuthority() || IsMonsterDead() || State != EAshenHornbearerState::Attack) return;
	if (bSecondStrike)
	{
		if (bMeleeHit2Consumed) return;
		bMeleeHit2Consumed = true;
	}
	else
	{
		if (bMeleeHit1Consumed) return;
		bMeleeHit1Consumed = true;
	}

	UWorld* World = GetWorld();
	if (!World) return;

	const FVector SelfLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	// Envelope-aware front double-stomp reach (Forebody +132 + Player 42 = 174 cm contact -> ~195 cm hoof slam beyond chest!)
	const UEntityContactSubsystem* ContactSub = World->GetSubsystem<UEntityContactSubsystem>();
	const float BaseReach = FMath::Max(MeleeHitRadius, 370.f);
	const float DmgMul = bSecondStrike ? MeleeHit2DamageMultiplier : MeleeHit1DamageMultiplier;
	const float RawDmg = MonsterDamageBalance::Limit(PhysicalAttack * DmgMul, bSecondStrike ? 70.f : 52.f);

	// Smash blocking player Ice Walls directly in front of the hooves (exact Miner parity!)
	if (APawn* Primary = MeleeTarget.IsValid() ? MeleeTarget.Get() : TrackedTarget.Get(); IsValid(Primary))
	{
		if (IceWallCombat::ApplyMelee(this, Primary, BaseReach, RawDmg, bSecondStrike ? 0.50f : 0.35f))
		{
			return;
		}
	}

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, SelfLoc, BaseReach + 85.f, Opponents);

	for (APawn* Victim : Opponents)
	{
		if (!IsValid(Victim) || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		float BodyRadius = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
		const FVector BodyLoc = VillageDefenseCombat::Aim(Victim, SelfLoc);

		const FVector ToV = BodyLoc - SelfLoc;
		if (FMath::Abs(ToV.Z) > GetMonsterVerticalTolerance()) continue;

		const float CenterDist2D = float(FVector::Dist2D(SelfLoc, BodyLoc));
		const float EffectiveReach = ContactSub
			? ContactSub->ComputeEnvelopeAwareHitReach(this, Victim, BaseReach, 190.f)
			: BaseReach;
		if (CenterDist2D > EffectiveReach) continue;

		const float EnvelopeGap = ContactSub
			? ContactSub->ComputeEnvelopeSurfaceGap(this, Victim)
			: FMath::Max(0.f, CenterDist2D - BodyRadius - 120.f);
		const FVector Dir2D = FVector(ToV.X, ToV.Y, 0.f).GetSafeNormal();
		if (EnvelopeGap > 65.f && !Dir2D.IsNearlyZero() && FVector::DotProduct(Fwd, Dir2D) < 0.22f)
		{
			continue;
		}
		if (!HasUnobstructedCombatSight(Victim, &Opponents))
		{
			continue;
		}

		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector PushDir = Dir2D.IsNearlyZero() ? Fwd : Dir2D;
		const FVector ContactPt = BodyLoc + FVector(0.f, 0.f, 25.f) - PushDir * FMath::Min(24.f, BodyRadius * 0.5f);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -PushDir);
		Hit.TraceStart = SelfLoc + FVector(0.f, 0.f, 45.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, RawDmg, PushDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
		// Synchronous parry, stun, or death may interrupt our attack inside ApplyPointDamage!
		if (State != EAshenHornbearerState::Attack || IsMonsterDead()) return;

		// Receiver owns parry / guard / dodge i-frames / immunity: apply stun & launch ONLY if health actually dropped!
		const bool bDamageLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (bDamageLanded)
		{
			MulticastPlayAttackHitSound(ContactPt, bSecondStrike ? 1 : 0);
		}
		if (bDamageLanded && IsValid(Victim) && !MonsterTargeting::IsDownedArtisan(Victim) && !CombatControl::IsImmune(Victim))
		{
			if (bSecondStrike && MeleeHit2StunSeconds > 0.f)
			{
				if (UCombatStatusFormula* VStatus = UCombatStatusFormula::GetOrAdd(Victim))
				{
					VStatus->AddStun(MeleeHit2StunSeconds);
				}
			}
			if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
			{
				const float HorizVel = bSecondStrike ? 420.f : 260.f;
				const float UpVel = bSecondStrike ? 190.f : 90.f;
				VictimChar->LaunchCharacter(PushDir * HorizVel + FVector(0.f, 0.f, UpVel), true, true);
			}
		}
	}
}

void AAshenHornbearerLord::TickMeleeAttack(float DeltaSeconds)
{
	if (!HasAuthority() || IsMonsterDead() || State != EAshenHornbearerState::Attack) return;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (!Move->Velocity.IsNearlyZero(1.f))
		{
			Move->StopMovementImmediately();
		}
	}

	// Track target during gather & initial rear (0.00..0.34s), then commit facing so players can dodge!
	if (StateElapsed < 0.34f && MeleeTarget.IsValid())
	{
		FVector ToTgt = VillageDefenseCombat::Aim(MeleeTarget.Get(), GetActorLocation()) - GetActorLocation();
		ToTgt.Z = 0.f;
		if (!ToTgt.IsNearlyZero())
		{
			SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), ToTgt.Rotation(), DeltaSeconds, 280.f));
		}
	}

	MonsterMeleeSpacing::Beat(this, MeleeTarget.Get(), StateElapsed-DeltaSeconds, StateElapsed, MeleeHit1Time, MonsterMeleeSpacing::EStep::Heavy);
	MonsterMeleeSpacing::Beat(this, MeleeTarget.Get(), StateElapsed-DeltaSeconds, StateElapsed, MeleeHit2Time, MonsterMeleeSpacing::EStep::Heavy, MeleeHit1Time+.10f);
	if (!bMeleeHit1Consumed && StateElapsed >= MeleeHit1Time)
	{
		ExecuteMeleeStompHit(false);
		if (State != EAshenHornbearerState::Attack || IsMonsterDead()) return;
	}
	if (!bMeleeHit2Consumed && StateElapsed >= MeleeHit2Time)
	{
		ExecuteMeleeStompHit(true);
		if (State != EAshenHornbearerState::Attack || IsMonsterDead()) return;
	}

	if (StateElapsed >= MeleeDuration)
	{
		MeleeTarget.Reset();
		CloseAttackCadenceLeft = 0.42f;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->bOrientRotationToMovement = true;
		}
		SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
		ForceNetUpdate();
		NotifyAIResumedFromActionAuthority();
	}
}

void AAshenHornbearerLord::ExecuteSpinHindKickHit()
{
	if (!HasAuthority() || bSpinHindKickHitConsumed || IsMonsterDead() || State != EAshenHornbearerState::SpinHindKick) return;
	bSpinHindKickHitConsumed = true;

	UWorld* World = GetWorld();
	if (!World) return;

	const FVector SelfLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	// Envelope-Aware 180° Spin Hind-Leg Kick Reach:
	// Giant stag hindbody edge sits 126 cm behind center + 42 cm player = 168 cm contact!
	// Guarantee >= 215 cm hoof-kick reach past the actual body envelope edge (~395-400 cm center-to-center),
	// 360° body-spin contact within 85 cm of the envelope, and a wide 220° hoof-kick cone (Dot >= -0.35) beyond!
	const UEntityContactSubsystem* ContactSub = World->GetSubsystem<UEntityContactSubsystem>();
	const float BaseKickReach = FMath::Clamp(SpinHindKickHitRadius, 340.f, 435.f);
	const float RawDmg = MonsterDamageBalance::Limit(PhysicalAttack * SpinHindKickDamageMultiplier, 78.f);

	// Smash any player Ice Wall raised directly in the hind-kick sweep!
	if (APawn* Primary = SpinHindKickTarget.IsValid() ? SpinHindKickTarget.Get() : TrackedTarget.Get(); IsValid(Primary))
	{
		if (IceWallCombat::ApplyMelee(this, Primary, BaseKickReach, RawDmg, 0.25f))
		{
			return;
		}
	}

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, SelfLoc, BaseKickReach + 85.f, Opponents);

	for (APawn* Victim : Opponents)
	{
		if (!IsValid(Victim) || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
		const APawn* ContactPawn = MonsterTargeting::ContactBody(Victim);
		float BodyRadius = 0.f, BodyHalfH = 0.f;
		if (ContactPawn) ContactPawn->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
		const FVector BodyLoc = VillageDefenseCombat::Aim(Victim, SelfLoc);

		const FVector ToV = BodyLoc - SelfLoc;
		if (FMath::Abs(ToV.Z) > GetMonsterVerticalTolerance() + 15.f) continue;

		const float CenterDist2D = float(FVector::Dist2D(SelfLoc, BodyLoc));
		const float EffectiveKickReach = ContactSub
			? ContactSub->ComputeEnvelopeAwareHitReach(this, Victim, BaseKickReach, 215.f)
			: BaseKickReach;
		if (CenterDist2D > EffectiveKickReach) continue;

		const float EnvelopeGap = ContactSub
			? ContactSub->ComputeEnvelopeSurfaceGap(this, Victim)
			: FMath::Max(0.f, CenterDist2D - BodyRadius - 126.f);
		const FVector Dir2D = FVector(ToV.X, ToV.Y, 0.f).GetSafeNormal();
		if (EnvelopeGap > 85.f && !Dir2D.IsNearlyZero() && FVector::DotProduct(Fwd, Dir2D) < -0.35f)
		{
			continue;
		}
		if (!HasUnobstructedCombatSight(Victim, &Opponents))
		{
			continue;
		}

		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector PushDir = Dir2D.IsNearlyZero() ? Fwd : Dir2D;
		const FVector ContactPt = BodyLoc + FVector(0.f, 0.f, 25.f) - PushDir * FMath::Min(24.f, BodyRadius * 0.5f);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -PushDir);
		Hit.TraceStart = SelfLoc + FVector(0.f, 0.f, 45.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, RawDmg, PushDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
		// Synchronous parry, stun, or death may interrupt us inside ApplyPointDamage!
		if (State != EAshenHornbearerState::SpinHindKick || IsMonsterDead()) return;

		// Receiver owns parry / guard / dodge i-frames / immunity: apply 1.5s stun & 5m launch ONLY if health actually dropped!
		const bool bDamageLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (bDamageLanded)
		{
			MulticastPlayAttackHitSound(ContactPt, 3);
		}
		if (bDamageLanded && IsValid(Victim) && !MonsterTargeting::IsDownedArtisan(Victim) && !CombatControl::IsImmune(Victim))
		{
			// Exact 1.5s hard stun!
			if (SpinHindKickStunSeconds > 0.f)
			{
				if (UCombatStatusFormula* VStatus = UCombatStatusFormula::GetOrAdd(Victim))
				{
					VStatus->AddStun(SpinHindKickStunSeconds);
				}
			}

			// Exact physics-calibrated 5.0m (500 cm) heavy knockback impulse (respects KnockbackImmune tag)!
			if (!Victim->ActorHasTag(TEXT("KnockbackImmune")))
			{
				if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
				{
					const float TargetDistCm = FMath::Max(100.f, SpinHindKickKnockbackDistance);
					const float LaunchZ = FMath::Clamp(SpinHindKickKnockbackLift, 240.f, 540.f);
					float EffGravity = 1999.2f; // AFPSGAMECharacter default: 980 * 2.04
					float Friction   = 6.0f;
					float Braking    = 5400.f;
					if (const UCharacterMovementComponent* VMove = VictimChar->GetCharacterMovement())
					{
						EffGravity = FMath::Max(400.f, FMath::Abs(VMove->GetGravityZ()));
						Friction   = FMath::Max(0.5f, VMove->GroundFriction);
						Braking    = FMath::Max(100.f, VMove->BrakingDecelerationWalking);
					}
					const float AirTime = (2.f * LaunchZ) / EffGravity;
					// Solve Vh * AirTime + Vh/F - (B/F^2)*ln(1 + F*Vh/B) = TargetDistCm via monotone bisection
					float Lo = 200.f;
					float Hi = 1800.f;
					const float BOverF2 = Braking / (Friction * Friction);
					for (int32 Iter = 0; Iter < 12; ++Iter)
					{
						const float Mid = 0.5f * (Lo + Hi);
						const float AirD   = Mid * AirTime;
						const float SlideD = (Mid / Friction) - BOverF2 * FMath::Loge(1.f + (Friction * Mid) / Braking);
						if (AirD + SlideD < TargetDistCm) Lo = Mid;
						else Hi = Mid;
					}
					const float LaunchH = FMath::Clamp(0.5f * (Lo + Hi), 500.f, 1450.f);
					VictimChar->LaunchCharacter(PushDir * LaunchH + FVector(0.f, 0.f, LaunchZ), true, true);

					// Cinematic airborne buck-off -> back-slam -> 1P/3P stand-up knockdown on SpinHindKick impact!
					if (AFPSGAMECharacter* VictimPlayer = Cast<AFPSGAMECharacter>(VictimChar))
					{
						if (UPlayerKnockdownComponent* Knockdown = UPlayerKnockdownComponent::GetOrCreate(VictimPlayer))
						{
							if (!Knockdown->BeginBuckOff(PushDir, /*bAutoCommitLandingOnAuthority=*/true))
							{
								Knockdown->Apply();
							}
						}
					}

					if (UFPSPlayerBodyComponent* PlayerBodyComp = VictimChar->FindComponentByClass<UFPSPlayerBodyComponent>())
					{
						PlayerBodyComp->RecordKnockback(PushDir, TargetDistCm, AirTime);
					}
				}
				else if (UMonsterCombatComponent* VictimCombat = Victim->FindComponentByClass<UMonsterCombatComponent>())
				{
					if (!VictimCombat->ReceiveKnockdown(this, PushDir * 680.f + FVector(0.f, 0.f, 340.f), 1.4f))
					{
						VictimCombat->ReceiveDirectedKnockback(this, PushDir, SpinHindKickKnockbackDistance);
					}
				}
			}
		}
	}
}

void AAshenHornbearerLord::TickSpinHindKick(float DeltaSeconds)
{
	if (!HasAuthority() || IsMonsterDead() || State != EAshenHornbearerState::SpinHindKick) return;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (!Move->Velocity.IsNearlyZero(1.f))
		{
			Move->StopMovementImmediately();
		}
	}

	// Spin cleanly onto flanking/rear target during windup gather (0.00..0.42s @ 440 deg/s = full 180° alignment),
	// then lock facing for the final 0.45s before the 0.87s double-barrel hind kick so players still have a fair dodge window!
	if (StateElapsed < 0.42f && SpinHindKickTarget.IsValid())
	{
		FVector ToTgt = VillageDefenseCombat::Aim(SpinHindKickTarget.Get(), GetActorLocation()) - GetActorLocation();
		ToTgt.Z = 0.f;
		if (!ToTgt.IsNearlyZero())
		{
			SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), ToTgt.Rotation(), DeltaSeconds, 440.f));
		}
	}

	if (!bSpinHindKickHitConsumed && StateElapsed >= SpinHindKickHitTime)
	{
		ExecuteSpinHindKickHit();
		if (State != EAshenHornbearerState::SpinHindKick || IsMonsterDead()) return;
	}

	if (StateElapsed >= SpinHindKickDuration)
	{
		SpinHindKickTarget.Reset();
		CloseAttackCadenceLeft = 0.42f;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->bOrientRotationToMovement = true;
		}
		SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
		ForceNetUpdate();
		NotifyAIResumedFromActionAuthority();
	}
}

void AAshenHornbearerLord::MoveBlockedBy(const FHitResult& Impact)
{
	Super::MoveBlockedBy(Impact);
	if (!HasAuthority() || State != EAshenHornbearerState::ChargeRush || IsMonsterDead()) return;
	if (GetCharacterMovement() && GetCharacterMovement()->IsWalkable(Impact)) return;

	AActor* HitActor = Impact.GetActor();
	APawn* HitOpponent = Cast<APawn>(MonsterTargeting::DamageRecipient(HitActor));
	const bool bHitLivingOpponent = IsValid(HitOpponent) && MonsterTargeting::IsLivingOpponent(HitOpponent);
	bChargeBlockedByObstacle = !bHitLivingOpponent;

	// If slamming directly into a player Ice Wall, damage the Ice Wall cleanly without penetrating behind it.
	if (!bHitLivingOpponent)
	{
		if (AFPSIceWall* IceWall = Cast<AFPSIceWall>(HitActor); IceWall && IceWall->IsSolid())
		{
			const float WallDmg = MonsterDamageBalance::Limit(PhysicalAttack * ChargeDamageMultiplier, 95.f);
			UGameplayStatics::ApplyDamage(IceWall, WallDmg, GetController(), this, UEnemyMeleeDamage::StaticClass());
		}
	}

	TryAppendChargeFireTrailNodeAuthority(true);
	EndChargeFireTrailAuthority();
	StopChargeMotion();
	if (bChargeBlockedByObstacle)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
	}
	SetState(EAshenHornbearerState::ChargeImpact, true);
	ForceNetUpdate();
}

void AAshenHornbearerLord::StartChargeFireTrailAuthority()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	EndChargeFireTrailAuthority();

	UWorld* World = GetWorld();
	if (!World) return;

	// Snap trail origin directly onto a verified hard surface below the stag's feet via FMonsterGroundProbe!
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 102.f;
	FVector RootLoc = GetActorLocation() - FVector(0.f, 0.f, HalfH);
	{
		FMonsterGroundProbe Probe(this);
		FHitResult StartHit;
		if (Probe.Trace(World, GetActorLocation() + FVector(0.f, 0.f, 80.f), GetActorLocation() - FVector(0.f, 0.f, 320.f), FVector::UpVector, 0.55f, StartHit))
		{
			RootLoc = StartHit.ImpactPoint;
		}
	}

	const FTransform SpawnT(FRotator::ZeroRotator, RootLoc);
	if (AAshenChargeFireTrail* Trail = World->SpawnActorDeferred<AAshenChargeFireTrail>(
		AAshenChargeFireTrail::StaticClass(),
		SpawnT,
		this,
		this,
		ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
	{
		Trail->InitTrailAuthority(
			this,
			FireTrailNodeRadiusCm,
			FireTrailNodeDurationSec,
			MonsterDamageBalance::Limit(FireTrailContactDamage, 24.f),
			MagicAttack,
			FireTrailBurnStacks);
		UGameplayStatics::FinishSpawningActor(Trail, SpawnT);
		ActiveChargeFireTrail = Trail;
		bHasLastFireTrailNode = false;
		TryAppendChargeFireTrailNodeAuthority(true);
	}
}

void AAshenHornbearerLord::TryAppendChargeFireTrailNodeAuthority(bool bForce)
{
	if (!HasAuthority()) return;
	AAshenChargeFireTrail* Trail = ActiveChargeFireTrail.Get();
	if (!IsValid(Trail) || Trail->GetNodeCount() >= AAshenChargeFireTrail::MaxTrailNodes)
	{
		return;
	}

	const FVector Fwd = ChargeDirection.IsNearlyZero() ? GetActorForwardVector().GetSafeNormal2D() : ChargeDirection;
	const FVector SampleXY = GetActorLocation() - Fwd * 55.f;
	if (!bForce && bHasLastFireTrailNode
		&& FVector::DistSquared2D(LastFireTrailNodeLoc, SampleXY) < FMath::Square(FMath::Max(80.f, FireTrailNodeSpacingCm)))
	{
		return;
	}

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// Reuse FMonsterGroundProbe + exact M-440 Incendiary ground-snap rule (ImpactNormal.Z >= 0.45f, +2cm surface lift, ZERO mid-air fallback!)
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 102.f;
	const float StagFeetZ = float(GetActorLocation().Z) - HalfH;
	FMonsterGroundProbe Probe(this);
	FHitResult Hit;
	if (!Probe.Trace(
		World,
		FVector(SampleXY.X, SampleXY.Y, StagFeetZ + 120.f),
		FVector(SampleXY.X, SampleXY.Y, StagFeetZ - 260.f),
		FVector::UpVector,
		0.45f,
		Hit))
	{
		return;
	}
	if (FMath::Abs(float(Hit.ImpactPoint.Z) - StagFeetZ) > 180.f)
	{
		return;
	}

	const FVector FloorNormal = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector FloorPt = Hit.ImpactPoint + FloorNormal * 2.f;
	Trail->AddTrailNodeAuthority(FloorPt, FloorNormal);
	LastFireTrailNodeLoc = FloorPt;
	bHasLastFireTrailNode = true;
}

void AAshenHornbearerLord::EndChargeFireTrailAuthority()
{
	if (!HasAuthority()) return;
	if (AAshenChargeFireTrail* Trail = ActiveChargeFireTrail.Get(); IsValid(Trail))
	{
		Trail->EndTrailAuthority();
	}
	ActiveChargeFireTrail.Reset();
	bHasLastFireTrailNode = false;
}

void AAshenHornbearerLord::BeginBrazierFireChargeAuthority()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority() || IsMonsterDead()) return;
	CancelActiveBrazierFireballsAuthority();

	auto SpawnBowlOrb = [&](FName SocketName, float ChargeSec, float DmgScale) -> AAshenBrazierFireball*
	{
		const bool bHasLiveBones = !IsAshenDedicatedServerRuntime(this) && GetMesh()
			&& GetMesh()->GetNumComponentSpaceTransforms() > 0 && GetMesh()->DoesSocketExist(SocketName);
		const float SideSign = (SocketName == TEXT("brazier_r")) ? 1.f : -1.f;
		const FVector SpawnLoc = bHasLiveBones
			? (GetMesh()->GetSocketLocation(SocketName) + FVector(0.f, 0.f, 22.f))
			: (GetActorLocation() + GetActorForwardVector().GetSafeNormal2D() * 78.f + GetActorRightVector().GetSafeNormal2D() * (85.f * SideSign) + FVector(0.f, 0.f, 155.f));
		const FTransform SpawnT(GetActorRotation(), SpawnLoc);
		if (AAshenBrazierFireball* Orb = World->SpawnActorDeferred<AAshenBrazierFireball>(
			AAshenBrazierFireball::StaticClass(),
			SpawnT,
			this,
			this,
			ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Orb->BeginChargeAttached(
				this,
				SocketName,
				ChargeSec,
				MonsterDamageBalance::Limit(BrazierFireMagicDamage * DmgScale, 82.f),
				BrazierFireExplosionRadiusCm,
				MagicAttack,
				BrazierFireBurnStacks);
			UGameplayStatics::FinishSpawningActor(Orb, SpawnT);
			return Orb;
		}
		return nullptr;
	};

	const float ChargeLeftSec  = FMath::Max(0.25f, BrazierFireLaunchLeftSec  - BrazierFireChargeStartSec);
	const float ChargeRightSec = FMath::Max(0.25f, BrazierFireLaunchRightSec - BrazierFireChargeStartSec);
	ChargingFireballL = SpawnBowlOrb(TEXT("brazier_l"), ChargeLeftSec,  1.00f);
	ChargingFireballR = SpawnBowlOrb(TEXT("brazier_r"), ChargeRightSec, 1.08f);
}

void AAshenHornbearerLord::LaunchBrazierFireballAuthority(bool bRightBowl)
{
	if (!HasAuthority()) return;
	TWeakObjectPtr<AAshenBrazierFireball>& Slot = bRightBowl ? ChargingFireballR : ChargingFireballL;
	if (AAshenBrazierFireball* Orb = Slot.Get(); IsValid(Orb))
	{
		APawn* TargetPawn = BrazierFireTarget.IsValid() ? BrazierFireTarget.Get() : TrackedTarget.Get();
		Orb->LaunchAtTargetAuthority(TargetPawn);
	}
	Slot.Reset();
}

void AAshenHornbearerLord::CancelActiveBrazierFireballsAuthority()
{
	if (!HasAuthority()) return;
	if (AAshenBrazierFireball* OrbL = ChargingFireballL.Get(); IsValid(OrbL))
	{
		OrbL->CancelBeforeLaunchAuthority();
	}
	if (AAshenBrazierFireball* OrbR = ChargingFireballR.Get(); IsValid(OrbR))
	{
		OrbR->CancelBeforeLaunchAuthority();
	}
	ChargingFireballL.Reset();
	ChargingFireballR.Reset();
}

void AAshenHornbearerLord::TickBrazierFireCast(float DeltaSeconds)
{
	if (!HasAuthority() || IsMonsterDead() || State != EAshenHornbearerState::BrazierFireCast) return;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		if (!Move->Velocity.IsNearlyZero(1.f))
		{
			Move->StopMovementImmediately();
		}
	}

	// Smoothly track target through the charge & twin head-shake whips until both fireballs have launched!
	APawn* AimTarget = BrazierFireTarget.IsValid() ? BrazierFireTarget.Get() : TrackedTarget.Get();
	if (StateElapsed < BrazierFireLaunchRightSec && IsValid(AimTarget))
	{
		FVector ToTgt = AimTarget->GetActorLocation() - GetActorLocation();
		ToTgt.Z = 0.f;
		if (!ToTgt.IsNearlyZero())
		{
			SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), ToTgt.Rotation(), DeltaSeconds, 190.f));
		}
	}

	if (!bBrazierChargeSpawned && StateElapsed >= BrazierFireChargeStartSec)
	{
		bBrazierChargeSpawned = true;
		BeginBrazierFireChargeAuthority();
	}
	if (!bBrazierLeftLaunched && StateElapsed >= BrazierFireLaunchLeftSec)
	{
		bBrazierLeftLaunched = true;
		LaunchBrazierFireballAuthority(false);
	}
	if (!bBrazierRightLaunched && StateElapsed >= BrazierFireLaunchRightSec)
	{
		bBrazierRightLaunched = true;
		LaunchBrazierFireballAuthority(true);
	}

	if (StateElapsed >= BrazierFireDuration)
	{
		BrazierFireTarget.Reset();
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->bOrientRotationToMovement = true;
		}
		SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
		ForceNetUpdate();
		NotifyAIResumedFromActionAuthority();
	}
}

void AAshenHornbearerLord::TickCharge(float DeltaSeconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr;
	if (Status && Status->BlocksMovement())
	{
		StopChargeMotion();
		EndChargeFireTrailAuthority();
		ChargeLockedTarget.Reset();
		bChargePreviewAuto = false;
		if (Move)
		{
			Move->StopMovementImmediately();
			Move->bOrientRotationToMovement = true;
		}
		SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
		ForceNetUpdate();
		NotifyAIResumedFromActionAuthority();
		return;
	}

	if (State == EAshenHornbearerState::ChargeStart)
	{
		// Track live target during earth-paw & coil (0.00..0.72s), then lock intercept heading for fair lateral dodge!
		if (StateElapsed < ChargeStartDuration * 0.72f && ChargeLockedTarget.IsValid())
		{
			FVector ToTgt = ChargeLockedTarget->GetActorLocation() - GetActorLocation();
			ToTgt.Z = 0.f;
			if (!ToTgt.IsNearlyZero())
			{
				const FRotator DesiredRot = ToTgt.Rotation();
				SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), DesiredRot, DeltaSeconds, 260.f));
				ChargeDirection = GetActorForwardVector().GetSafeNormal2D();
			}
		}
		else
		{
			bChargeDirectionLocked = true;
		}

		if (StateElapsed >= ChargeStartDuration)
		{
			BeginChargeRush();
		}
		return;
	}

	if (State == EAshenHornbearerState::ChargeRush)
	{
		const float MoveMul = Status ? FMath::Clamp(Status->MovementMultiplier(), 0.2f, 1.f) : 1.f;
		const float EffectiveSpeed = FMath::Max(200.f, ChargeSpeed * MoveMul);
		if (Move && ChargeMotionID != 0)
		{
			if (TSharedPtr<FRootMotionSource> RMS = Move->GetRootMotionSourceByID(ChargeMotionID))
			{
				StaticCastSharedPtr<FRootMotionSource_ConstantForce>(RMS)->Force = ChargeDirection * EffectiveSpeed;
			}
		}
		SetActorRotation(ChargeDirection.Rotation());

		const float StepFwd = float(FVector::DotProduct(GetActorLocation() - ChargePrevLoc, ChargeDirection));
		ChargeBlockedSeconds = (StepFwd < FMath::Max(1.f, EffectiveSpeed * DeltaSeconds * 0.08f))
			? (ChargeBlockedSeconds + DeltaSeconds)
			: 0.f;
		ChargePrevLoc = GetActorLocation();

		// Leave continuous server-authoritative burning fire trail along the galloping hooves!
		TryAppendChargeFireTrailNodeAuthority(false);

		bool bTriggerImpact = false;
		const float MaxDist = bChargePreviewAuto ? FMath::Min(ChargeMaxDistance, 820.f) : ChargeMaxDistance;
		if (ChargeBlockedSeconds >= 0.16f)
		{
			bChargeBlockedByObstacle = true;
			bTriggerImpact = true;
		}
		else if (FVector::DistSquared2D(ChargeStartLoc, GetActorLocation()) >= FMath::Square(MaxDist)
			|| StateElapsed >= (MaxDist / EffectiveSpeed) + 0.08f)
		{
			bTriggerImpact = true;
		}
		else if (ChargeLockedTarget.IsValid())
		{
			const APawn* TargetBody = MonsterTargeting::ContactBody(ChargeLockedTarget.Get());
			const FVector TargetLoc = TargetBody ? TargetBody->GetActorLocation() : ChargeLockedTarget->GetActorLocation();
			const float TargetDist2D = float(FVector::Dist2D(GetActorLocation(), TargetLoc));
			if (TargetDist2D <= ChargeTriggerImpactRange
				&& FMath::Abs(TargetLoc.Z - GetActorLocation().Z) <= 195.f
				&& HasUnobstructedCombatSight(ChargeLockedTarget.Get()))
			{
				// Close enough & unobstructed for the explosive head-toss uppercut — slightly square shoulders onto target!
				FVector Aim = TargetLoc - GetActorLocation();
				Aim.Z = 0.f;
				if (!Aim.IsNearlyZero())
				{
					ChargeDirection = Aim.GetSafeNormal();
					SetActorRotation(ChargeDirection.Rotation());
				}
				bTriggerImpact = true;
			}
		}

		if (bTriggerImpact)
		{
			TryAppendChargeFireTrailNodeAuthority(true);
			EndChargeFireTrailAuthority();
			StopChargeMotion();
			if (Move)
			{
				if (bChargeBlockedByObstacle)
				{
					Move->StopMovementImmediately();
				}
				else
				{
					// Carry gentle decelerating skid momentum into the braking dive (0.00..0.24s)
					UMonsterCharacterMovementComponent::GuardTravel(this, .26f);
					Move->Velocity = ChargeDirection * 240.f;
				}
			}
			SetState(EAshenHornbearerState::ChargeImpact, true);
			ForceNetUpdate();
		}
		return;
	}

	if (State == EAshenHornbearerState::ChargeImpact)
	{
		// Smooth braking deceleration skid during first 0.24s before explosive upward gore-toss (suppressed when blocked by obstacle)!
		if (Move && !bChargeBlockedByObstacle && StateElapsed < 0.24f)
		{
			const float SkidAlpha = FMath::Clamp(1.f - StateElapsed / 0.24f, 0.f, 1.f);
			Move->Velocity = ChargeDirection * (240.f * SkidAlpha * SkidAlpha);
		}
		else if (Move && !Move->Velocity.IsNearlyZero(1.f))
		{
			Move->StopMovementImmediately();
		}

		if (!bChargeImpactHitConsumed && StateElapsed >= ChargeImpactHitTime)
		{
			ExecuteChargeGoreHit();
			if (State != EAshenHornbearerState::ChargeImpact || IsMonsterDead()) return;
		}

		if (StateElapsed >= ChargeImpactDuration)
		{
			ChargeLockedTarget.Reset();
			bChargePreviewAuto = false;
			if (Move) Move->bOrientRotationToMovement = true;
			SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
			ForceNetUpdate();
			NotifyAIResumedFromActionAuthority();
		}
	}
}

void AAshenHornbearerLord::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
	if (!HasAuthority() || IsMonsterDead() || IsMonsterBusy())
	{
		return;
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = (bReturning || !TrackedTarget.IsValid()) ? PatrolWalkSpeed : ChaseRunSpeed;
	}

	if (bReturning)
	{
		SetState(EAshenHornbearerState::Returning);
	}
	else if (bMoving)
	{
		SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Walk);
	}
	else
	{
		SetState(EAshenHornbearerState::Idle);
	}
}

void AAshenHornbearerLord::OnMonsterReachedHome()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	EndChargeFireTrailAuthority();
	CancelActiveBrazierFireballsAuthority();
	TrackedTarget.Reset();
	if (Combat)
	{
		Combat->ResetToughnessOnReturnHome();
	}
	if (Health < MaxHealth)
	{
		Health = MaxHealth;
	}
	SetState(EAshenHornbearerState::Idle);
}

void AAshenHornbearerLord::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	StopChargeMotion();
	EndChargeFireTrailAuthority();
	CancelActiveBrazierFireballsAuthority();
	bChargePreviewAuto = false;
	if (IsMonsterKnockedDown())
	{
		ExtendMonsterKnockdownControl(Seconds);
		return;
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}

	// Distinguish explicit Stun / Toughness Break (longer groggy sway loop) vs quick HitReact recoil!
	// Note: UMonsterCombatComponent::InterruptOwnerAttack immediately calls BeginReaction(Seconds) after InterruptMonsterAttack.
	const bool bIsHardStun = (Combat && (Combat->bStunned || Combat->StunSecondsRemaining() > 0.f || Combat->IsToughnessBroken())) || Seconds >= 0.90f;
	if (bIsHardStun)
	{
		ActiveControlDuration = FMath::Max(0.95f, Seconds);
		SetState(EAshenHornbearerState::Stun, true);
	}
	else
	{
		ActiveControlDuration = FMath::Clamp(Seconds, 0.45f, HitReactDuration);
		SetState(EAshenHornbearerState::HitReact, true);
	}
	ForceNetUpdate();
}

void AAshenHornbearerLord::FinishMonsterHitReaction()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (State == EAshenHornbearerState::HitReact || State == EAshenHornbearerState::Stun)
	{
		SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
		ForceNetUpdate();
		NotifyAIResumedFromActionAuthority();
	}
}

void AAshenHornbearerLord::CancelMonsterAttack()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (IsChargingState() || State == EAshenHornbearerState::Attack || State == EAshenHornbearerState::BrazierFireCast || State == EAshenHornbearerState::SpinHindKick)
	{
		StopChargeMotion();
		EndChargeFireTrailAuthority();
		CancelActiveBrazierFireballsAuthority();
		ChargeLockedTarget.Reset();
		MeleeTarget.Reset();
		BrazierFireTarget.Reset();
		SpinHindKickTarget.Reset();
		bChargePreviewAuto = false;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->bOrientRotationToMovement = true;
		}
		SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
		ForceNetUpdate();
	}
}

void AAshenHornbearerLord::FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds)
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterKnockedDown()) return;
	FVector ToTarget = VillageDefenseCombat::Aim(Candidate, GetActorLocation()) - GetActorLocation();
	ToTarget.Z = 0.f;
	if (ToTarget.SizeSquared() < 16.f) return;
	const float DesiredYaw = float(ToTarget.Rotation().Yaw);
	const FRotator Cur = GetActorRotation();
	SetActorRotation(FMath::RInterpConstantTo(Cur, FRotator(0.f, DesiredYaw, 0.f), DeltaSeconds, 340.f));
}

bool AAshenHornbearerLord::TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds)
{
	if (!HasAuthority() || IsMonsterDead()) return false;
	StopChargeMotion();
	EndChargeFireTrailAuthority();
	CancelActiveBrazierFireballsAuthority();
	bChargePreviewAuto = false;
	if (IsValid(Attacker))
	{
		TrackedTarget = Attacker;
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}

	// Apply bounded horizontal slide impulse without lifting the 2.75 m Lord awkwardly into outer space
	const FVector HorizontalPush = FVector(LaunchVelocity.X, LaunchVelocity.Y, 0.f).GetClampedToMaxSize(320.f);
	if (!HorizontalPush.IsNearlyZero())
	{
		LaunchCharacter(HorizontalPush, true, false);
	}

	PendingDownSeconds = FMath::Clamp(DownSeconds > 0.f ? DownSeconds : DefaultDownLoopSeconds, 0.80f, 6.0f);
	ActiveControlDuration = KnockdownFallDuration;
	SetState(EAshenHornbearerState::Knockdown, true);
	ForceNetUpdate();
	return true;
}

void AAshenHornbearerLord::ExtendMonsterKnockdownControl(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead() || Seconds <= 0.f) return;
	if (State == EAshenHornbearerState::Knockdown)
	{
		PendingDownSeconds = FMath::Max(PendingDownSeconds, Seconds);
	}
	else if (State == EAshenHornbearerState::DownLoop)
	{
		ActiveControlDuration = FMath::Max(ActiveControlDuration, StateElapsed + Seconds);
	}
}

void AAshenHornbearerLord::TriggerStateForPreview(EAshenHornbearerState DesiredState, float DurationSeconds)
{
	if (!HasAuthority()) return;
	const float SafeDur = FMath::Clamp(DurationSeconds, 0.5f, 8.0f);
	if (DesiredState == EAshenHornbearerState::Knockdown)
	{
		TryStartMonsterKnockdown(nullptr, FVector::ZeroVector, SafeDur);
		return;
	}
	if (DesiredState == EAshenHornbearerState::Stun)
	{
		ActiveControlDuration = SafeDur;
		SetState(EAshenHornbearerState::Stun, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::HitReact)
	{
		ActiveControlDuration = HitReactDuration;
		SetState(EAshenHornbearerState::HitReact, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::GetUp)
	{
		ActiveControlDuration = GetUpDuration;
		SetState(EAshenHornbearerState::GetUp, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::ChargeStart)
	{
		StopChargeMotion();
		ChargeLockedTarget = TrackedTarget;
		ChargeDirection = GetActorForwardVector().GetSafeNormal2D();
		if (ChargeDirection.IsNearlyZero()) ChargeDirection = FVector::ForwardVector;
		bChargeDirectionLocked = false;
		bChargeImpactHitConsumed = false;
		bChargeBlockedByObstacle = false;
		bChargePreviewAuto = true;
		SetState(EAshenHornbearerState::ChargeStart, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::ChargeRush)
	{
		ChargeLockedTarget = TrackedTarget;
		ChargeDirection = GetActorForwardVector().GetSafeNormal2D();
		bChargeDirectionLocked = true;
		bChargePreviewAuto = true;
		BeginChargeRush();
		return;
	}
	if (DesiredState == EAshenHornbearerState::ChargeImpact)
	{
		StopChargeMotion();
		ChargeDirection = GetActorForwardVector().GetSafeNormal2D();
		bChargeImpactHitConsumed = false;
		bChargeBlockedByObstacle = false;
		bChargePreviewAuto = true;
		SetState(EAshenHornbearerState::ChargeImpact, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::Attack)
	{
		StopChargeMotion();
		EndChargeFireTrailAuthority();
		CancelActiveBrazierFireballsAuthority();
		MeleeTarget = TrackedTarget;
		bMeleeHit1Consumed = false;
		bMeleeHit2Consumed = false;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->bOrientRotationToMovement = false;
		}
		SetState(EAshenHornbearerState::Attack, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::BrazierFireCast)
	{
		StopChargeMotion();
		EndChargeFireTrailAuthority();
		CancelActiveBrazierFireballsAuthority();
		BrazierFireTarget = TrackedTarget;
		bBrazierChargeSpawned = false;
		bBrazierLeftLaunched = false;
		bBrazierRightLaunched = false;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->bOrientRotationToMovement = false;
		}
		SetState(EAshenHornbearerState::BrazierFireCast, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::SpinHindKick)
	{
		StopChargeMotion();
		EndChargeFireTrailAuthority();
		CancelActiveBrazierFireballsAuthority();
		SpinHindKickTarget = TrackedTarget;
		bSpinHindKickHitConsumed = false;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->bOrientRotationToMovement = false;
		}
		SetState(EAshenHornbearerState::SpinHindKick, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == EAshenHornbearerState::Dead)
	{
		Health = 0.f;
		SetState(EAshenHornbearerState::Dead, true);
		ForceNetUpdate();
		return;
	}
	SetState(DesiredState, true);
	ForceNetUpdate();
}

void AAshenHornbearerLord::SetState(EAshenHornbearerState NewState, bool bForceRestart)
{
	if (State == NewState && !bForceRestart) return;
	if (State == EAshenHornbearerState::ChargeRush && NewState != EAshenHornbearerState::ChargeRush)
	{
		StopChargeMotion();
		if (HasAuthority()) EndChargeFireTrailAuthority();
	}
	if (State == EAshenHornbearerState::BrazierFireCast && NewState != EAshenHornbearerState::BrazierFireCast)
	{
		if (HasAuthority()) CancelActiveBrazierFireballsAuthority();
	}
	if (HasAuthority() && NewState == EAshenHornbearerState::Dead)
	{
		ReplicatedDeathAudioVariant = FMath::RandBool() ? 1 : 0;
		if (const UWorld* W = GetWorld())
		{
			const AGameStateBase* GS = W->GetGameState();
			ReplicatedDeathServerTime = GS ? GS->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
		}
	}
	State = NewState;
	++StateSerial;
	StateElapsed = 0.f;
	ApplyStatePresentation(bForceRestart);
}

void AAshenHornbearerLord::OnRep_State()
{
	if (StateSerial != LastAppliedStateSerial)
	{
		StateElapsed = 0.f;
		ApplyStatePresentation(true);
	}
}

void AAshenHornbearerLord::ReleaseDeathRagdollBudget()
{
	if (!bDeathBudgetOwned) return;
	bDeathBudgetOwned = false;
	if (UWorld* World = GetWorld())
	{
		if (UHumanoidRagdollBudget* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
		{
			Budget->Release(this);
		}
	}
}

void AAshenHornbearerLord::StartDeathPresentation()
{
	if (bDeathPresentationStarted) return;
	bDeathPresentationStarted = true;
	StopChargeMotion();
	if (HasAuthority())
	{
		EndChargeFireTrailAuthority();
		CancelActiveBrazierFireballsAuthority();
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
		Move->SetComponentTickEnabled(false);
	}
	if (UCapsuleComponent* Cap = GetCapsuleComponent())
	{
		Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (UEntityContactSubsystem* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
	{
		ContactSub->UnregisterEntity(this);
	}

	// Dedicated server runs ZERO corpse physics, anims, or fire VFX!
	if (IsAshenDedicatedServerRuntime(this))
	{
		if (GetMesh())
		{
			GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			GetMesh()->SetComponentTickEnabled(false);
		}
		bDeathRagdollFrozen = true;
		SetActorTickEnabled(false);
		return;
	}

	if (GetMesh())
	{
		GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		GetMesh()->bEnableUpdateRateOptimizations = false;
		GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		if (GetMesh()->DoesSocketExist(TEXT("pelvis")))
		{
			PrevDeathPelvisWorld = GetMesh()->GetSocketTransform(TEXT("pelvis"));
			bHavePrevDeathPelvis = true;
		}
	}
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 102.f;
	DeathFloorZ = float(GetActorLocation().Z) - HalfH;
	RecordedDeathPelvisVel = GetVelocity().GetClampedToMaxSize(320.f);
	RecordedDeathPelvisAngVel = FVector::ZeroVector;

	// Late-joining client entering relevancy after death (> 1.2s ago): skip standing stagger, ragdoll replay & stale death audio!
	bool bLateJoinCorpse = false;
	if (!HasAuthority() && ReplicatedDeathServerTime > 0.0)
	{
		if (const UWorld* W = GetWorld())
		{
			const AGameStateBase* GS = W->GetGameState();
			const double NowServer = GS ? GS->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
			bLateJoinCorpse = (NowServer - ReplicatedDeathServerTime) > 1.2;
		}
	}

	if (bLateJoinCorpse)
	{
		bBrazierFiresExtinguished = true;
		SetBrazierFiresActiveLocal(false, true);
		for (UPointLightComponent* L : { BrazierLightL.Get(), BrazierLightR.Get() })
		{
			if (L) { L->SetIntensity(0.f); L->SetVisibility(false); }
		}
		bDeathRagdollFallback = true;
		if (UAshenHornbearerAnimInstance* Anim = GetStagAnim())
		{
			const float EndT = FMath::Max(0.f, Anim->GetStateClipLength(EAshenHornbearerAnimState::Death) - 0.02f);
			Anim->TransitionToState(EAshenHornbearerAnimState::Death, nullptr, 0.01f, EndT);
		}
		if (GetMesh())
		{
			MonsterRagdollPhysics::ForceEvaluatePose(GetMesh());
			MonsterRagdollPhysics::GroundAnimatedPose(GetMesh());
		}
		FreezeDeathRagdollLocal(false);
		return;
	}

	if (UAshenHornbearerAnimInstance* Anim = GetStagAnim())
	{
		Anim->TransitionToState(EAshenHornbearerAnimState::Death, nullptr, 0.10f, 0.f);
	}
	EnsureAudioLoadedLocal();
	USoundBase* DeathSfx = DeathSounds[ReplicatedDeathAudioVariant & 1].Get();
	if (!DeathSfx) DeathSfx = DeathSounds[0].Get();
	PlayAshenSoundLocal(DeathSfx, GetActorLocation() + FVector(0.f, 0.f, 100.f), 1.12f, FMath::FRandRange(0.97f, 1.03f), true);
}

void AAshenHornbearerLord::StartDeathRagdollLocal()
{
	if (bDeathRagdollActive || bDeathRagdollFrozen || bDeathRagdollFallback
		|| IsAshenDedicatedServerRuntime(this) || !GetWorld())
	{
		return;
	}

	if (CVarAshenDeathRagdoll.GetValueOnGameThread() == 0)
	{
		bDeathRagdollFallback = true;
		return;
	}

	USkeletalMeshComponent* M = GetMesh();
	UPhysicsAsset* PA = M ? M->GetPhysicsAsset() : nullptr;
	if (!M || !PA || PA->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE || PA->ConstraintSetup.IsEmpty())
	{
		bDeathRagdollFallback = true;
		return;
	}

	DeathSimulatedBodyCount = PA->SkeletalBodySetups.Num();
	if (UHumanoidRagdollBudget* Budget = GetWorld()->GetSubsystem<UHumanoidRagdollBudget>())
	{
		if (!Budget->Acquire(this, DeathSimulatedBodyCount, true))
		{
			bDeathRagdollFallback = true;
			return;
		}
		bDeathBudgetOwned = true;
	}

	// Measure true world floor beneath pelvis before physics takeover (adapts cleanly to slopes & stairs!)
	const FVector PelvisWorld = M->GetBoneLocation(TEXT("pelvis"));
	{
		FHitResult FloorHit;
		FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(AshenHornbearerRagdollFloor), false, this);
		FCollisionObjectQueryParams StaticObj;
		StaticObj.AddObjectTypesToQuery(ECC_WorldStatic);
		StaticObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		if (GetWorld()->LineTraceSingleByObjectType(
				FloorHit,
				PelvisWorld + FVector(0.f, 0.f, 80.f),
				PelvisWorld - FVector(0.f, 0.f, 360.f),
				StaticObj,
				FloorQ)
			&& FloorHit.bBlockingHit && FloorHit.ImpactNormal.Z >= 0.45f)
		{
			DeathFloorZ = float(FloorHit.ImpactPoint.Z);
		}
	}

	// Prepare skeletal mesh for Scheme C V2 Chaos decaying SLERP ragdoll while KEEPING live 30-bone ribbon Verlet running!
	MonsterRagdollPhysics::PrepareMeshForRagdoll(M);
	MonsterRagdollPhysics::ForceEvaluatePose(M);
	M->SetForcedLOD(1);
	M->SetBoundsScale(3.2f);
	M->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	M->SetCollisionProfileName(TEXT("Ragdoll"));
	M->SetCollisionObjectType(ECC_Pawn);
	M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	M->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	M->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	M->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	M->UpdateKinematicBonesToAnim(
		M->GetComponentSpaceTransforms(),
		ETeleportType::TeleportPhysics,
		false,
		EAllowKinematicDeferral::DisallowDeferral);

	MonsterRagdollPhysics::AlignContainerRoot(M, TEXT("pelvis"));

	// UE 5.8 safety rule: toggle per-shape collision ONLY via SetShapeCollisionEnabled (never Body->SetCollisionEnabled!)
	// Disable floor physics blocking on `antler_l/r` and `chest_medallion_01` (keep QueryOnly hitboxes!) so the 2-meter-wide
	// rigid antlers NEVER act as a kickstand propping the dead stag's skull & chest 50 cm above the ground!
	for (const USkeletalBodySetup* Setup : PA->SkeletalBodySetups)
	{
		if (!Setup) continue;
		FBodyInstance* Body = M->GetBodyInstance(Setup->BoneName);
		if (!Body || !Body->IsValidBodyInstance()) continue;
		const int32 ShapeCount = Setup->AggGeom.GetElementCount();
		ECollisionEnabled::Type ShapeMode = ECollisionEnabled::QueryAndPhysics;
		if (Setup->BoneName == TEXT("root"))
		{
			ShapeMode = ECollisionEnabled::NoCollision;
		}
		else if (Setup->BoneName == TEXT("antler_l")
			|| Setup->BoneName == TEXT("antler_r")
			|| Setup->BoneName == TEXT("chest_medallion_01"))
		{
			ShapeMode = ECollisionEnabled::QueryOnly;
		}
		for (int32 S = 0; S < ShapeCount; ++S)
		{
			Body->SetShapeCollisionEnabled(S, ShapeMode, false);
		}
		Body->UpdatePhysicsFilterData();
	}

	const FMonsterRagdollTuningProfile Profile = MonsterRagdollPhysics::MakeQuadrupedLordCorpseProfile(240.f);
	DeathMuscleDecay = FMonsterMuscleDecayState{};
	DeathMuscleDecay.HitZone = static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone);
	MonsterRagdollPhysics::ApplyCorpsePhysicsTuning(M, TEXT("pelvis"), Profile, DeathMuscleDecay);
	if (DeathMuscleDecay.bEnabled)
	{
		MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
	}

	M->SetEnableGravity(true);
	// Keep AnimInstance alive during active ragdoll so non-physics 30 ribbon bones flow dynamically over the falling antlers
	// AND Powered Ragdoll V3 drives SLERP motors from any active non-looping Death clip!
	MonsterRagdollPhysics::EnablePoweredRagdollDrive(M, DeathMuscleDecay, /*bKeepAnimsUnpausedForAttachments=*/true);
	M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
	M->SetAllBodiesSimulatePhysics(true);
	M->SetSimulatePhysics(true);
	M->SetAllBodiesPhysicsBlendWeight(1.0f);
	if (DeathMuscleDecay.bEnabled)
	{
		MonsterRagdollPhysics::CaptureHandoffDriveTargets(M, DeathMuscleDecay);
	}

	// Combine recorded lateral topple momentum + killing-blow push + physically aligned side-roll torque (`Up x ToppleDir` -> `w x Up = +ToppleDir`)!
	const FVector RightDir = GetActorRightVector().GetSafeNormal2D();
	FVector ImpulseDir = FVector(ReplicatedDeathImpulseDir).GetSafeNormal2D();
	// Keep handoff aligned with the opening right-side topple so ragdoll continues the fall instead of reversing mid-air
	if (ImpulseDir.IsNearlyZero() || FVector::DotProduct(ImpulseDir, RightDir) < 0.15f)
	{
		ImpulseDir = (RightDir * 0.85f + ImpulseDir * 0.35f).GetSafeNormal2D();
		if (ImpulseDir.IsNearlyZero()) ImpulseDir = RightDir;
	}
	const FVector LaunchVel = (RecordedDeathPelvisVel * 0.80f + ImpulseDir * 155.f + FVector(0.f, 0.f, -35.f)).GetClampedToMaxSize(380.f);
	const FVector RollAxis = FVector::CrossProduct(FVector::UpVector, ImpulseDir).GetSafeNormal();
	const FVector LaunchAngVel = (RecordedDeathPelvisAngVel * 0.80f + RollAxis * 1.45f).GetClampedToMaxSize(3.4f);

	UAnimSequence* DeathClipObj = GetStagAnim() ? GetStagAnim()->DeathClip.Get() : nullptr;
	MonsterRagdollPhysics::BeginPerBoneHandoff(
		M,
		TEXT("pelvis"),
		DeathClipObj,
		DeathRagdollLeadSeconds,
		LaunchVel,
		LaunchAngVel,
		static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone),
		DeathRagdollHandoff);

	bDeathRagdollActive = true;
	DeathRagdollAge = 0.f;
	DeathRagdollProbeAccum = 0.f;
	DeathRagdollStableAge = 0.f;
}

void AAshenHornbearerLord::TickDeathRagdollLocal(float DeltaSeconds)
{
	USkeletalMeshComponent* M = GetMesh();
	if (!M || bDeathRagdollFrozen) return;

	// Phase 1: Dramatic opening stagger/buckle (0.00..0.42s) — record real pelvis collapse velocity
	if (!bDeathRagdollActive && !bDeathRagdollFallback)
	{
		if (M->DoesSocketExist(TEXT("pelvis")))
		{
			const FTransform CurPelvis = M->GetSocketTransform(TEXT("pelvis"));
			if (bHavePrevDeathPelvis && DeltaSeconds > KINDA_SMALL_NUMBER)
			{
				RecordedDeathPelvisVel = (CurPelvis.GetLocation() - PrevDeathPelvisWorld.GetLocation()) / DeltaSeconds;
				FQuat DeltaQ = CurPelvis.GetRotation() * PrevDeathPelvisWorld.GetRotation().Inverse();
				DeltaQ.Normalize();
				if (DeltaQ.W < 0.f) DeltaQ = FQuat(-DeltaQ.X, -DeltaQ.Y, -DeltaQ.Z, -DeltaQ.W);
				FVector Axis;
				float Angle = 0.f;
				DeltaQ.ToAxisAndAngle(Axis, Angle);
				RecordedDeathPelvisAngVel = Axis * (Angle / DeltaSeconds);
			}
			PrevDeathPelvisWorld = CurPelvis;
			bHavePrevDeathPelvis = true;
		}
		if (StateElapsed >= DeathRagdollLeadSeconds)
		{
			StartDeathRagdollLocal();
		}
		return;
	}

	// Fallback path (when ragdoll budget full or CVar=0): complete anatomical Death animation cleanly then freeze to 0.00 ms
	if (bDeathRagdollFallback)
	{
		if (StateElapsed >= 2.35f)
		{
			MonsterRagdollPhysics::GroundAnimatedPose(M);
			FreezeDeathRagdollLocal(false);
		}
		return;
	}

	// Phase 2: Active Powered Ragdoll V3 Chaos SLERP Muscle-Decay simulation
	DeathRagdollAge += DeltaSeconds;
	MonsterRagdollPhysics::AdvancePoweredDeathAnim(M, DeathMuscleDecay, DeltaSeconds);
	MonsterRagdollPhysics::LimitHandoffSpeed(M, DeathRagdollHandoff, DeltaSeconds);
	if (DeathMuscleDecay.bEnabled)
	{
		const bool bTorsoOnFloor = MonsterRagdollPhysics::IsTorsoGroundedForDecay(M, TEXT("pelvis"), DeathMuscleDecay, 42.f);
		MonsterRagdollPhysics::UpdateMuscleDecay(M, DeathMuscleDecay, DeltaSeconds, bTorsoOnFloor);
	}

	// Keep ribbon floor clamp aligned with actual ground under the ragdolled stag!
	if (UAshenHornbearerAnimInstance* Anim = GetStagAnim())
	{
		Anim->SetGroundFloorZ(DeathFloorZ);
	}

	DeathRagdollProbeAccum += DeltaSeconds;
	if (DeathRagdollProbeAccum < 0.10f) return;
	const float ProbeDt = DeathRagdollProbeAccum;
	DeathRagdollProbeAccum = 0.f;

	FHitResult Ground;
	FHitResult PelvisGround;
	const bool bAnySupport = MonsterRagdollPhysics::FindSupport(M, Ground);
	const bool bTorsoGrounded = MonsterRagdollPhysics::FindGround(M, TEXT("pelvis"), PelvisGround);
	if (bTorsoGrounded && PelvisGround.bBlockingHit)
	{
		DeathFloorZ = float(PelvisGround.ImpactPoint.Z);
	}
	else if (bAnySupport && Ground.bBlockingHit)
	{
		DeathFloorZ = float(Ground.ImpactPoint.Z);
	}
	// Require BOTH physical floor support AND torso genuinely settled near terrain (never freeze early balanced on a leg/horn!)
	const bool bGrounded = bAnySupport && bTorsoGrounded;
	const bool bSlow = MonsterRagdollPhysics::IsSettled(M, 10.f, 0.30f);
	DeathRagdollStableAge = (bGrounded && bSlow) ? (DeathRagdollStableAge + ProbeDt) : 0.f;

	if ((DeathRagdollAge >= 1.25f && DeathRagdollStableAge >= 0.45f) || DeathRagdollAge >= 7.5f)
	{
		FreezeDeathRagdollLocal(true);
	}
}

void AAshenHornbearerLord::FreezeDeathRagdollLocal(bool bFromPhysics)
{
	USkeletalMeshComponent* M = GetMesh();
	if (!M || bDeathRagdollFrozen) return;

	if (bFromPhysics)
	{
		MonsterRagdollPhysics::CapturePose(M, FrozenDeathPose);
	}
	else
	{
		M->SnapshotPose(FrozenDeathPose);
	}
	if (!FrozenDeathPose.bIsValid) return;

	if (bFromPhysics)
	{
		M->PutAllRigidBodiesToSleep();
		M->SetSimulatePhysics(false);
		M->SetAllBodiesSimulatePhysics(false);
		M->SetAllBodiesPhysicsBlendWeight(0.f);
	}

	M->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
	M->bUpdateJointsFromAnimation = false;
	M->bPauseAnims = false;
	M->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	M->SetAnimInstanceClass(UMonsterCorpsePoseAnimInstance::StaticClass());
	if (auto* PoseInst = Cast<UMonsterCorpsePoseAnimInstance>(M->GetAnimInstance()))
	{
		PoseInst->HoldPose(FrozenDeathPose);
	}
	M->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	M->SetCollisionObjectType(ECC_Pawn);
	M->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	MonsterRagdollPhysics::ForceEvaluatePose(M);

	DeathRagdollHandoff.FramesRemaining = 0;
	DeathMuscleDecay = FMonsterMuscleDecayState{};
	bDeathRagdollActive = false;
	bDeathRagdollFrozen = true;
	ReleaseDeathRagdollBudget();
	MonsterRagdollPhysics::RetireCorpseTicks(M);

	// Ensure lights & fires are completely off before retiring Actor tick (0.00 ms steady-state corpse!)
	SetBrazierFiresActiveLocal(false, true);
	for (UPointLightComponent* L : { BrazierLightL.Get(), BrazierLightR.Get() })
	{
		if (L)
		{
			L->SetIntensity(0.f);
			L->SetVisibility(false);
		}
	}
	SetActorTickEnabled(false);
}

void AAshenHornbearerLord::ApplyStatePresentation(bool bForce)
{
	LastAppliedStateSerial = StateSerial;
	if (State == EAshenHornbearerState::Dead)
	{
		StartDeathPresentation();
		return;
	}

	UAshenHornbearerAnimInstance* Anim = GetStagAnim();
	if (!Anim) return;

	switch (State)
	{
	case EAshenHornbearerState::Idle:
		Anim->TransitionToState(EAshenHornbearerAnimState::Idle, nullptr, 0.22f, 0.f);
		break;
	case EAshenHornbearerState::Walk:
	case EAshenHornbearerState::Returning:
		Anim->TransitionToState(EAshenHornbearerAnimState::Walk, nullptr, 0.22f, 0.f);
		break;
	case EAshenHornbearerState::Chase:
		Anim->TransitionToState(EAshenHornbearerAnimState::Run, nullptr, 0.22f, 0.f);
		break;
	case EAshenHornbearerState::HitReact:
		Anim->TransitionToState(EAshenHornbearerAnimState::HitReact, nullptr, 0.08f, 0.f);
		break;
	case EAshenHornbearerState::Stun:
		Anim->TransitionToState(EAshenHornbearerAnimState::Stun, nullptr, 0.16f, 0.f);
		break;
	case EAshenHornbearerState::Knockdown:
		Anim->TransitionToState(EAshenHornbearerAnimState::Knockdown, nullptr, 0.10f, 0.f);
		break;
	case EAshenHornbearerState::DownLoop:
		Anim->TransitionToState(EAshenHornbearerAnimState::DownLoop, nullptr, 0.14f, 0.f);
		break;
	case EAshenHornbearerState::GetUp:
		Anim->TransitionToState(EAshenHornbearerAnimState::GetUp, nullptr, 0.14f, 0.f);
		break;
	case EAshenHornbearerState::ChargeStart:
		Anim->TransitionToState(EAshenHornbearerAnimState::ChargeStart, nullptr, 0.14f, 0.f);
		break;
	case EAshenHornbearerState::ChargeRush:
		Anim->TransitionToState(EAshenHornbearerAnimState::ChargeLoop, nullptr, 0.09f, 0.f);
		break;
	case EAshenHornbearerState::ChargeImpact:
		Anim->TransitionToState(EAshenHornbearerAnimState::ChargeImpact, nullptr, 0.12f, 0.f);
		break;
	case EAshenHornbearerState::Attack:
		Anim->TransitionToState(EAshenHornbearerAnimState::MeleeDoubleStomp, nullptr, 0.14f, 0.f);
		break;
	case EAshenHornbearerState::BrazierFireCast:
		Anim->TransitionToState(EAshenHornbearerAnimState::BrazierFireCast, nullptr, 0.16f, 0.f);
		break;
	case EAshenHornbearerState::SpinHindKick:
		Anim->TransitionToState(EAshenHornbearerAnimState::SpinHindKick, nullptr, 0.14f, 0.f);
		break;
	default:
		break;
	}
	PlayStateEntryAudioLocal();
}

void AAshenHornbearerLord::UpdateLocomotionPresentation(float DeltaSeconds)
{
	if (IsAshenDedicatedServerRuntime(this)) return;
	UAshenHornbearerAnimInstance* Anim = GetStagAnim();
	if (!Anim) return;

	if (bDeathRagdollActive)
	{
		Anim->SetGroundFloorZ(DeathFloorZ);
	}
	else
	{
		const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 102.f;
		Anim->SetGroundFloorZ(float(GetActorLocation().Z) - HalfH);
	}

	const float RawSpeed2D = float(GetVelocity().Size2D());
	SmoothedSpeed2D = FMath::FInterpTo(SmoothedSpeed2D, RawSpeed2D, DeltaSeconds, 9.0f);

	const float CurYaw = float(GetActorRotation().Yaw);
	const float YawRate = (bHasPrevYaw && DeltaSeconds > KINDA_SMALL_NUMBER)
		? FMath::FindDeltaAngleDegrees(PrevYawDeg, CurYaw) / DeltaSeconds
		: 0.f;
	PrevYawDeg = CurYaw;
	bHasPrevYaw = true;

	const bool bChaseIntent = (State == EAshenHornbearerState::Chase);
	Anim->UpdateLocomotionMetrics(SmoothedSpeed2D, YawRate, bChaseIntent, DeltaSeconds);
	UpdateHoofstepAudioLocal(Anim, DeltaSeconds);

	if (TrackedTarget.IsValid() && !IsMonsterDead() && !IsMonsterBusy())
	{
		Anim->SetGazeTargetWorld(true, TrackedTarget->GetPawnViewLocation());
	}
	else
	{
		Anim->SetGazeTargetWorld(false, FVector::ZeroVector);
	}
}

void AAshenHornbearerLord::UpdateBrazierFiresAndLightsLocal(float DeltaSeconds)
{
	if (IsAshenDedicatedServerRuntime(this)) return;

	// Handle live burning Niagara flame distance gating (4Hz) & death burn-out
	if (IsMonsterDead())
	{
		if (!bBrazierFiresExtinguished && StateElapsed >= 0.36f)
		{
			bBrazierFiresExtinguished = true;
			SetBrazierFiresActiveLocal(false, false); // Graceful burn-out as braziers crash toward earth!
		}
	}
	else
	{
		FireRangeCheckAccum += DeltaSeconds;
		if (FireRangeCheckAccum >= 0.25f)
		{
			FireRangeCheckAccum = 0.f;
			const bool bCvarOn = (CVarAshenBrazierFire.GetValueOnGameThread() != 0);
			const float DistSq = MinLocalPlayerDistSq(GetWorld(), GetActorLocation());
			const bool bWantOn = bCvarOn && (bBrazierFiresActive ? (DistSq <= BrazierFireOffDistSq) : (DistSq <= BrazierFireOnDistSq));
			if (bWantOn != bBrazierFiresActive)
			{
				SetBrazierFiresActiveLocal(bWantOn, !bWantOn);
			}
		}
	}

	// 13.3 Hz ue5-lighting-workflow compliant warm firelight flicker & subtle amber-gold hue shift
	LightPulseClock += DeltaSeconds;
	LightUpdateAccum += DeltaSeconds;
	if (LightUpdateAccum < 0.075f) return;
	LightUpdateAccum = 0.f;

	float TargetIntensity = 0.f;
	FLinearColor FireCol(1.0f, 0.50f, 0.16f);
	if (!IsMonsterDead())
	{
		const float WaveA = FMath::Sin(LightPulseClock * 8.4f);
		const float WaveB = FMath::Cos(LightPulseClock * 17.3f + 0.7f);
		const float WaveC = FMath::Sin(LightPulseClock * 29.1f + 1.9f);
		const float Flicker = 0.86f + 0.11f * WaveA + 0.06f * WaveB + 0.03f * WaveC;
		const float StateDim = (State == EAshenHornbearerState::Stun || IsMonsterKnockedDown())
			? 0.72f
			: ((State == EAshenHornbearerState::BrazierFireCast) ? 1.65f
			: ((State == EAshenHornbearerState::ChargeRush) ? 1.38f
			: ((IsChargingState() || State == EAshenHornbearerState::Attack || State == EAshenHornbearerState::SpinHindKick) ? 1.24f : 1.0f)));
		const float CvarScale = (CVarAshenBrazierFire.GetValueOnGameThread() != 0) ? 1.0f : 0.45f;
		TargetIntensity = BrazierBaseLightIntensity * Flicker * StateDim * CvarScale;
		// Subtle warm fire hue shift (reddish ember trough -> brighter golden flame peak)
		FireCol = FLinearColor(1.0f, FMath::Clamp(0.46f + 0.08f * WaveA + 0.03f * WaveB, 0.38f, 0.60f), 0.14f);
	}
	else
	{
		// Brief flare during stagger, then embers softly die out over 1.45s
		const float Fade = FMath::Clamp(1.0f - FMath::Max(0.f, StateElapsed - 0.25f) / 1.35f, 0.f, 1.f);
		TargetIntensity = BrazierBaseLightIntensity * Fade * Fade;
		FireCol = FLinearColor(1.0f, 0.34f * Fade + 0.18f, 0.08f);
	}

	if (FMath::Abs(TargetIntensity - LastPushedLightIntensity) > 0.015f)
	{
		LastPushedLightIntensity = TargetIntensity;
		for (UPointLightComponent* L : { BrazierLightL.Get(), BrazierLightR.Get() })
		{
			if (L)
			{
				L->SetLightColor(FireCol);
				L->SetIntensity(TargetIntensity);
				L->SetVisibility(TargetIntensity > 0.01f);
			}
		}
	}
}

void AAshenHornbearerLord::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (IsMonsterDead())
	{
		StateElapsed += DeltaSeconds;
		TickDeathRagdollLocal(DeltaSeconds);
		UpdateLocomotionPresentation(DeltaSeconds);
		UpdateBrazierFiresAndLightsLocal(DeltaSeconds);
		return;
	}

	const bool bFrozenOrPetrified = [&]()
	{
		if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
		{
			return Status->IsFrozen() || Status->IsPetrified();
		}
		return false;
	}();

	if (UAshenHornbearerAnimInstance* Anim = GetStagAnim())
	{
		Anim->SetControlFrozen(bFrozenOrPetrified);
	}
	if (bFrozenOrPetrified)
	{
		return;
	}

	StateElapsed += DeltaSeconds;
	if (HasAuthority())
	{
		if (ChargeCooldownLeft > 0.f)
		{
			ChargeCooldownLeft = FMath::Max(0.f, ChargeCooldownLeft - DeltaSeconds);
		}
		if (MeleeCooldownLeft > 0.f)
		{
			MeleeCooldownLeft = FMath::Max(0.f, MeleeCooldownLeft - DeltaSeconds);
		}
		if (BrazierFireCooldownLeft > 0.f)
		{
			BrazierFireCooldownLeft = FMath::Max(0.f, BrazierFireCooldownLeft - DeltaSeconds);
		}
		if (SpinHindKickCooldownLeft > 0.f)
		{
			SpinHindKickCooldownLeft = FMath::Max(0.f, SpinHindKickCooldownLeft - DeltaSeconds);
		}
		if (CloseAttackCadenceLeft > 0.f)
		{
			CloseAttackCadenceLeft = FMath::Max(0.f, CloseAttackCadenceLeft - DeltaSeconds);
		}
		if (AggroRoarCooldownLeft > 0.f)
		{
			AggroRoarCooldownLeft = FMath::Max(0.f, AggroRoarCooldownLeft - DeltaSeconds);
		}
	}

	if (HasAuthority())
	{
		switch (State)
		{
		case EAshenHornbearerState::Attack:
			TickMeleeAttack(DeltaSeconds);
			break;

		case EAshenHornbearerState::BrazierFireCast:
			TickBrazierFireCast(DeltaSeconds);
			break;

		case EAshenHornbearerState::SpinHindKick:
			TickSpinHindKick(DeltaSeconds);
			break;

		case EAshenHornbearerState::ChargeStart:
		case EAshenHornbearerState::ChargeRush:
		case EAshenHornbearerState::ChargeImpact:
			TickCharge(DeltaSeconds);
			break;

		case EAshenHornbearerState::HitReact:
			if (StateElapsed >= FMath::Max(0.25f, ActiveControlDuration))
			{
				FinishMonsterHitReaction();
			}
			break;

		case EAshenHornbearerState::Stun:
		{
			const bool bStillHardControlled = Combat && (Combat->IsToughnessBroken() || Combat->bStunned || Combat->StunSecondsRemaining() > 0.f);
			if (!bStillHardControlled && StateElapsed >= FMath::Max(0.50f, ActiveControlDuration))
			{
				FinishMonsterHitReaction();
			}
			break;
		}

		case EAshenHornbearerState::Knockdown:
			if (StateElapsed >= KnockdownFallDuration)
			{
				ActiveControlDuration = PendingDownSeconds;
				SetState(EAshenHornbearerState::DownLoop, true);
				ForceNetUpdate();
			}
			break;

		case EAshenHornbearerState::DownLoop:
			if (StateElapsed >= FMath::Max(0.40f, ActiveControlDuration))
			{
				ActiveControlDuration = GetUpDuration;
				SetState(EAshenHornbearerState::GetUp, true);
				ForceNetUpdate();
			}
			break;

		case EAshenHornbearerState::GetUp:
			if (StateElapsed >= GetUpDuration)
			{
				SetState(TrackedTarget.IsValid() ? EAshenHornbearerState::Chase : EAshenHornbearerState::Idle);
				ForceNetUpdate();
				NotifyAIResumedFromActionAuthority();
			}
			break;

		case EAshenHornbearerState::Idle:
			if (TrackedTarget.IsValid())
			{
				FaceMonsterCombatTarget(TrackedTarget.Get(), DeltaSeconds);
			}
			break;

		default:
			break;
		}
	}

	UpdateLocomotionPresentation(DeltaSeconds);
	UpdateBrazierFiresAndLightsLocal(DeltaSeconds);
}

float AAshenHornbearerLord::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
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
		// Record 1-byte localized hit region & impulse direction for synchronized Host/Client Scheme C V2 death ragdoll
		FName KillingBone = NAME_None;
		FVector ImpulseDir = GetActorRightVector();
		if (Event.IsOfType(FPointDamageEvent::ClassID))
		{
			const auto& PtEv = static_cast<const FPointDamageEvent&>(Event);
			KillingBone = PtEv.HitInfo.BoneName;
			if (!PtEv.ShotDirection.IsNearlyZero())
			{
				ImpulseDir = PtEv.ShotDirection.GetSafeNormal();
			}
		}
		else
		{
			const AActor* Src = (EventInstigator && EventInstigator->GetPawn()) ? static_cast<AActor*>(EventInstigator->GetPawn().Get()) : Causer;
			if (IsValid(Src))
			{
				ImpulseDir = (GetActorLocation() - Src->GetActorLocation()).GetSafeNormal2D();
			}
		}
		ReplicatedDeathHitZone = static_cast<uint8>(MonsterRagdollPhysics::ClassifyHitZone(KillingBone));
		ReplicatedDeathImpulseDir = ImpulseDir.GetSafeNormal();

		SetState(EAshenHornbearerState::Dead, true);
		TrackedTarget.Reset();
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->UpdateKnowledge();
		}
		SetLifeSpan(CorpseSeconds);
		ForceNetUpdate();

		if (!bDeathAwarded)
		{
			bDeathAwarded = true;
			ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), EventInstigator, this);
			ColdSteelSkills::AwardKillByOwner(GetGameInstance(), EventInstigator, this, ExperienceReward);
		}
	}

	return Applied;
}

bool AAshenHornbearerLord::PrepareAshenHornbearerPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	if (!Asset) return false;

	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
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

	// Derive exact component-space anatomical quadruped basis directly from SK_AshenHornbearer RefSkeleton!
	const FVector Upright = FVector::UpVector;
	FVector Forward = (BonePos(TEXT("chest")) - BonePos(TEXT("pelvis"))).GetSafeNormal2D();
	if (Forward.IsNearlyZero()) Forward = FVector(0.f, 1.f, 0.f);
	FVector LeftDir = (BonePos(TEXT("front_upper_l")) - BonePos(TEXT("front_upper_r"))).GetSafeNormal2D();
	if (LeftDir.IsNearlyZero()) LeftDir = FVector::CrossProduct(Upright, Forward).GetSafeNormal();

	struct FBodySpec { const TCHAR* Bone; const TCHAR* End; float Radius; float ExtraLen; float Mass; };
	// 22 anatomical collision bodies (+ 1 NoCollision root container = 23 total) for tight hitboxes & full 3-segment leg ragdoll!
	static const FBodySpec Specs[] = {
		// Axial core tightened to actual gaunt visual flank surface (19..21 cm, eliminates 8..10 cm capsule hover on death!)
		{ TEXT("pelvis"),             TEXT("spine_01"),           19.f,  0.f, 42.f },
		{ TEXT("spine_01"),           TEXT("spine_02"),           19.f,  0.f, 34.f },
		{ TEXT("spine_02"),           TEXT("spine_03"),           20.f,  0.f, 36.f },
		{ TEXT("spine_03"),           TEXT("chest"),              21.f,  0.f, 40.f },
		{ TEXT("chest"),              TEXT("neck_01"),            21.f,  0.f, 38.f },
		{ TEXT("neck_01"),            TEXT("neck_02"),            13.f,  0.f, 14.f },
		{ TEXT("neck_02"),            TEXT("head"),               12.f,  0.f, 12.f },
		{ TEXT("head"),               TEXT("snout"),              14.f, 10.f, 16.f }, // Weakpoint: Carved skull mask
		// Glowing amber chest medallion WEAKPOINT (QueryOnly on death ragdoll so chest rests flush!)
		{ TEXT("chest_medallion_01"), TEXT("chest_medallion_02"), 12.f,  0.f,  4.f },
		// Giant Antlers & Golden Braziers (QueryOnly on death ragdoll so wide antlers NEVER act as a rigid floor kickstand!)
		{ TEXT("antler_l"),           TEXT("brazier_l"),          12.f,  6.f,  6.f },
		{ TEXT("antler_r"),           TEXT("brazier_r"),          12.f,  6.f,  6.f },
		// 4 Quadruped Legs — full 3-segment articulation (upper/forearm/cannon & thigh/shin/cannon) so knees & hocks fold naturally!
		{ TEXT("front_upper_l"),      TEXT("front_forearm_l"),    12.f,  0.f, 10.f },
		{ TEXT("front_forearm_l"),    TEXT("front_cannon_l"),      9.f,  0.f,  7.f },
		{ TEXT("front_cannon_l"),     TEXT("front_hoof_l"),        8.f,  8.f,  5.f },
		{ TEXT("front_upper_r"),      TEXT("front_forearm_r"),    12.f,  0.f, 10.f },
		{ TEXT("front_forearm_r"),    TEXT("front_cannon_r"),      9.f,  0.f,  7.f },
		{ TEXT("front_cannon_r"),     TEXT("front_hoof_r"),        8.f,  8.f,  5.f },
		{ TEXT("hind_thigh_l"),       TEXT("hind_shin_l"),        14.f,  0.f, 12.f },
		{ TEXT("hind_shin_l"),        TEXT("hind_cannon_l"),      10.f,  0.f,  8.f },
		{ TEXT("hind_cannon_l"),      TEXT("hind_hoof_l"),         8.f,  6.f,  5.f },
		{ TEXT("hind_thigh_r"),       TEXT("hind_shin_r"),        14.f,  0.f, 12.f },
		{ TEXT("hind_shin_r"),        TEXT("hind_cannon_r"),      10.f,  0.f,  8.f },
		{ TEXT("hind_cannon_r"),      TEXT("hind_hoof_r"),         8.f,  6.f,  5.f },
	};

	struct FRefCap { FVector Center; FVector HalfAxis; double Radius; };
	TArray<FRefCap> RefCaps;

	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	// 1) Tiny NoCollision `root` container body (required by AlignContainerRoot during Scheme C ragdoll handoff)
	const int32 RootIdx = Ref.FindBoneIndex(TEXT("root"));
	if (RootIdx != INDEX_NONE)
	{
		USkeletalBodySetup* RootBody = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		RootBody->BoneName = TEXT("root");
		RootBody->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		RootBody->PhysicsType = PhysType_Default;
		RootBody->bConsiderForBounds = false;
		FKSphereElem Sphere;
		Sphere.Radius = 1.0f;
		RootBody->AggGeom.SphereElems.Add(Sphere);
		RootBody->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		RootBody->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
		RootBody->DefaultInstance.SetMassOverride(1.0f);
		RootBody->InvalidatePhysicsData();
		RootBody->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(RootBody);
		RefCaps.Add({ Frames[RootIdx].GetLocation(), FVector::ZeroVector, 1.0 });
	}

	// 2) Create 23 anatomical capsules covering axial spine, skull, antlers, medallion, and 3-segment legs
	for (const auto& S : Specs)
	{
		const int32 BI = Ref.FindBoneIndex(S.Bone);
		const int32 EI = Ref.FindBoneIndex(S.End);
		if (BI < 0 || EI < 0) continue;

		const FTransform& Frame = Frames[BI];
		const FVector Start = Frame.GetLocation();
		FVector End = Frames[EI].GetLocation();
		FVector Axis = (End - Start).GetSafeNormal(UE_SMALL_NUMBER, Upright);
		if (S.ExtraLen > 0.f) End += Axis * S.ExtraLen;
		const double Scale = FMath::Max(1e-4, Frame.GetScale3D().GetAbsMax());
		const double SegLen = FVector::Distance(Start, End);
		const double CylLen = FMath::Max(0.0, SegLen - 1.2 * S.Radius);
		const FVector Center = (Start + End) * 0.5;

		USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = S.Bone;
		Body->PhysicsType = PhysType_Default;

		FKSphylElem Shape;
		Shape.Center = Frame.InverseTransformPosition(Center);
		Shape.Rotation = FRotationMatrix::MakeFromZ(Frame.InverseTransformVectorNoScale(Axis)).Rotator();
		Shape.Radius = float(S.Radius / Scale);
		Shape.Length = float(CylLen / Scale);
		Body->AggGeom.SphylElems.Add(Shape);
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetMassOverride(S.Mass);
		Body->DefaultInstance.bUseCCD = true;
		Body->DefaultInstance.LinearDamping = 0.42f;
		Body->DefaultInstance.AngularDamping = 1.65f;
		Body->DefaultInstance.SetPositionSolverIterationCount(20);
		Body->DefaultInstance.SetVelocitySolverIterationCount(10);
		Body->DefaultInstance.SetMaxDepenetrationVelocity(64.f);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
		RefCaps.Add({ Center, Axis * (CylLen * 0.5), double(S.Radius) });
	}
	Asset->UpdateBodySetupIndexMap();

	// 3) Author strict single-sided quadruped anatomical PhysicsConstraints (+X=Shaft, +Y=Flexion dir -> Swing1 bends around +Z!)
	struct FQuadJointLim { float Swing1; float Swing2; float Twist; float HingeOffset; bool bRigidLock; };
	auto LimitsFor = [](const FString& S) -> FQuadJointLim
	{
		if (S.StartsWith(TEXT("antler_")) || S.StartsWith(TEXT("chest_medallion")))
			return { 0.f, 0.f, 0.f, 0.f, true };
		if (S.StartsWith(TEXT("spine_")) || S == TEXT("chest"))
			return { 16.f, 14.f, 10.f, 0.f, false };
		if (S.StartsWith(TEXT("neck_")))
			return { 32.f, 28.f, 24.f, 0.f, false };
		if (S == TEXT("head"))
			return { 34.f, 30.f, 28.f, 0.f, false };
		if (S.StartsWith(TEXT("front_upper_")))
			return { 46.f, 62.f, 24.f,  8.f, false }; // Wide lateral splay (62 deg) so top/bottom forelegs drop flat onto earth!
		if (S.StartsWith(TEXT("front_forearm_")))
			return { 38.f,  6.f,  8.f, 36.f, false }; // Deer Elbow: bends STRICTLY FORWARD (-2..+74 deg), ZERO backward twist!
		if (S.StartsWith(TEXT("front_cannon_")))
			return { 56.f,  6.f,  8.f, 54.f, false }; // Deer Carpus: folds STRICTLY BACKWARD (-2..+110 deg)!
		if (S.StartsWith(TEXT("hind_thigh_")))
			return { 50.f, 62.f, 24.f, 16.f, false }; // Wide lateral splay (62 deg) so top/bottom hindlegs rest flush on earth!
		if (S.StartsWith(TEXT("hind_shin_")))
			return { 46.f,  6.f,  8.f, 44.f, false }; // Deer Stifle: bends STRICTLY BACKWARD (-2..+90 deg)!
		if (S.StartsWith(TEXT("hind_cannon_")))
			return { 46.f,  6.f,  8.f, 44.f, false }; // Deer Hock: folds STRICTLY FORWARD (-2..+90 deg)!
		return { 20.f, 14.f, 10.f, 0.f, false };
	};

	for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
	{
		const FName Name = Asset->SkeletalBodySetups[I]->BoneName;
		if (Name == TEXT("root")) continue;
		const int32 Bone = Ref.FindBoneIndex(Name);
		int32 Parent = Ref.GetParentIndex(Bone);
		while (Parent >= 0 && Asset->FindBodyIndex(Ref.GetBoneName(Parent)) == INDEX_NONE)
		{
			Parent = Ref.GetParentIndex(Parent);
		}
		if (Parent < 0) continue;
		const FName ParentName = Ref.GetBoneName(Parent);
		const bool bRootJoint = (ParentName == TEXT("root"));

		FVector Shaft = RefCaps[I].HalfAxis.GetSafeNormal();
		if (Shaft.IsNearlyZero())
		{
			Shaft = (Frames[Bone].GetLocation() - Frames[Parent].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, Upright);
		}

		const FString NS = Name.ToString();
		FVector BendDir = Forward;
		if (NS.StartsWith(TEXT("front_forearm_")) || NS.StartsWith(TEXT("hind_cannon_"))
			|| NS.StartsWith(TEXT("front_upper_")) || NS.StartsWith(TEXT("hind_thigh_")))
		{
			// Elbow, hock, shoulder & hip primary flexion swings toward +Forward!
			BendDir = Forward;
		}
		else if (NS.StartsWith(TEXT("front_cannon_")) || NS.StartsWith(TEXT("hind_shin_")))
		{
			// Carpus & stifle fold strictly BACKWARD (-Forward)!
			BendDir = -Forward;
		}
		else
		{
			// Spine / neck / head pitch in sagittal plane (+Upright)
			BendDir = Upright;
		}
		BendDir = (BendDir - Shaft * FVector::DotProduct(BendDir, Shaft)).GetSafeNormal(UE_SMALL_NUMBER, LeftDir);

		const FQuat ChildAnchorQ = FRotationMatrix::MakeFromXY(Shaft, BendDir).ToQuat();
		const FQuadJointLim Lim = LimitsFor(NS);
		const bool bLocked = bRootJoint || Lim.bRigidLock;
		const FQuat ParentAnchorQ = bLocked
			? ChildAnchorQ
			: (ChildAnchorQ * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Lim.HingeOffset))).GetNormalized();

		const FTransform ChildAnchor(ChildAnchorQ, Frames[Bone].GetLocation());
		const FTransform ParentAnchor(ParentAnchorQ, Frames[Bone].GetLocation());

		UPhysicsConstraintTemplate* Joint = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
		FConstraintInstance& C = Joint->DefaultInstance;
		C.JointName = Name;
		C.ConstraintBone1 = Name;
		C.ConstraintBone2 = ParentName;
		C.SetRefFrame(EConstraintFrame::Frame1, ChildAnchor.GetRelativeTransform(Frames[Bone]));
		C.SetRefFrame(EConstraintFrame::Frame2, ParentAnchor.GetRelativeTransform(Frames[Parent]));
		C.SetLinearXLimit(LCM_Locked, 0.f);
		C.SetLinearYLimit(LCM_Locked, 0.f);
		C.SetLinearZLimit(LCM_Locked, 0.f);
		C.SetAngularSwing1Limit(bLocked ? ACM_Locked : ACM_Limited, Lim.Swing1);
		C.SetAngularSwing2Limit(bLocked ? ACM_Locked : ACM_Limited, Lim.Swing2);
		C.SetAngularTwistLimit(bLocked ? ACM_Locked : ACM_Limited, Lim.Twist);
		C.SetLinearBreakable(false, 0.f);
		C.SetAngularBreakable(false, 0.f);
		C.SetDisableCollision(true);
		// Keep angular projection OFF (0.0) on unlocked joints so limbs yield smoothly to gravity without locking into push-up crutches!
		C.SetProjectionParams(true, 0.28f, 0.f, 1.8f, 180.f);
		Asset->ConstraintSetup.Add(Joint);
		Asset->DisableCollision(I, Asset->FindBodyIndex(ParentName));
	}

	// 4) Suppress rest-pose overlaps, adjacent spine pairs & left/right sibling limb wedging so ragdoll handoff NEVER explodes!
	for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
	{
		for (int32 J = I + 1; J < Asset->SkeletalBodySetups.Num(); ++J)
		{
			const FString NA = Asset->SkeletalBodySetups[I]->BoneName.ToString();
			const FString NB = Asset->SkeletalBodySetups[J]->BoneName.ToString();
			bool bDisable = (NA == TEXT("root") || NB == TEXT("root"));
			if (!bDisable)
			{
				const bool bBothFront = NA.StartsWith(TEXT("front_")) && NB.StartsWith(TEXT("front_"));
				const bool bBothHind  = NA.StartsWith(TEXT("hind_"))  && NB.StartsWith(TEXT("hind_"));
				const bool bSpineTorso = (NA == TEXT("pelvis") || NA.StartsWith(TEXT("spine_")) || NA == TEXT("chest") || NA.StartsWith(TEXT("neck_")) || NA.StartsWith(TEXT("chest_medallion")))
					&& (NB == TEXT("pelvis") || NB.StartsWith(TEXT("spine_")) || NB == TEXT("chest") || NB.StartsWith(TEXT("neck_")) || NB.StartsWith(TEXT("chest_medallion")) || NB == TEXT("head"));
				const bool bUpperLegToTorso = (NA == TEXT("chest") || NA == TEXT("spine_03") || NA == TEXT("pelvis") || NA == TEXT("spine_01"))
					&& (NB.StartsWith(TEXT("front_upper_")) || NB.StartsWith(TEXT("hind_thigh_")));
				const bool bHeadAntler = (NA.StartsWith(TEXT("antler_")) || NB.StartsWith(TEXT("antler_")))
					&& (NA == TEXT("head") || NB == TEXT("head") || NA == TEXT("neck_02") || NB == TEXT("neck_02") || (NA.StartsWith(TEXT("antler_")) && NB.StartsWith(TEXT("antler_"))));
				if (bBothFront || bBothHind || bSpineTorso || bUpperLegToTorso || bHeadAntler)
				{
					bDisable = true;
				}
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
	Asset->RefreshPhysicsAssetChange();
	Asset->PreviewSkeletalMesh = InMesh;
	Asset->MarkPackageDirty();
	InMesh->MarkPackageDirty();
	UE_LOG(LogTemp, Display, TEXT("ASHEN_HORNBEARER_PHYSICS_PREPARED bodies=%d constraints=%d"),
		Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
	return Asset->SkeletalBodySetups.Num() >= 20 && Asset->ConstraintSetup.Num() >= 18;
#else
	(void)InMesh;
	return false;
#endif
}
