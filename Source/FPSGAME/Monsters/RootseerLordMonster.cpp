#include "RootseerLordMonster.h"

#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "RootseerLordAnimInstance.h"
#include "RootseerLordDeathFX.h"
#include "RootseerRootEntangle.h"
#include "RootseerSporeDomain.h"
#include "RootseerSummonedEye.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
constexpr TCHAR RootseerMeshPath[]        = TEXT("/Game/Monsters/RootseerLord/Meshes/SK_RootseerLord.SK_RootseerLord");
constexpr TCHAR RootseerIdleAnimPath[]    = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_Idle.A_RootseerLord_Idle");
constexpr TCHAR RootseerWalkAnimPath[]    = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_DriftWalk.A_RootseerLord_DriftWalk");
constexpr TCHAR RootseerChaseAnimPath[]   = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_DriftChase.A_RootseerLord_DriftChase");
constexpr TCHAR RootseerAwakenAnimPath[]  = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_AlertAwaken.A_RootseerLord_AlertAwaken");
constexpr TCHAR RootseerHitAnimPath[]     = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_HitReact.A_RootseerLord_HitReact");
constexpr TCHAR RootseerStunAnimPath[]    = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_StunLoop.A_RootseerLord_StunLoop");
constexpr TCHAR RootseerDeathAnimPath[]   = TEXT("/Game/Monsters/RootseerLord/Animations/A_RootseerLord_Death.A_RootseerLord_Death");
constexpr TCHAR RootseerVoidLaserMat[]    = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidLaser.M_RootseerLord_VoidLaser");
constexpr TCHAR RootseerVoidOrbMat[]      = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidOrb.M_RootseerLord_VoidOrb");
constexpr TCHAR RootseerVoidTendrilMat[]  = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidTendril.M_RootseerLord_VoidTendril");
constexpr TCHAR RootseerEnergyLineMesh[]  = TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine");
constexpr TCHAR RootseerLaserAttackSnd[]  = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserAttack.SW_MCO_LaserAttack");
constexpr TCHAR RootseerLaserLoopSnd[]    = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserLoop.SW_MCO_LaserLoop");
constexpr TCHAR RootseerLaserTailSnd[]    = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail");
} // namespace

ARootseerLordMonster::ARootseerLordMonster(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetCullDistanceSquared(FMath::Square(9000.f));

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	AIControllerClass = AMonsterAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	// V2 (+40% Scale: 270 x 131 x 388.6 cm body, +52 cm hover -> 440.6 cm towering Lord!):
	// Physical capsule scaled +40% (Radius=70, HalfHeight=200 => 400 cm) while NavAgentProps explicitly binds
	// BlindSupplicantM07 SupportedAgent (50 x 312) so NavMesh pathfinding works cleanly on all existing maps!
	GetCapsuleComponent()->InitCapsuleSize(70.f, 200.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	BaseEyeHeight = 50.f;

	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -200.f));
	GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GetMesh()->SetCollisionObjectType(ECC_Pawn);
	GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GetMesh()->SetAnimInstanceClass(URootseerLordAnimInstance::StaticClass());
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	GetMesh()->bEnableUpdateRateOptimizations = true;
	GetMesh()->bReceivesDecals = false;

	// Soft ue5-lighting-workflow compliant crimson-violet Magic Eye glow (Unitless, non-inverse-sq, k=7.0, shadow-free).
	// Disabled completely on Dedicated Server in BeginPlay.
	EyeGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("EyeGlowLight"));
	EyeGlowLight->SetupAttachment(GetMesh(), TEXT("eye_ball"));
	EyeGlowLight->SetMobility(EComponentMobility::Movable);
	EyeGlowLight->SetUseInverseSquaredFalloff(false);
	EyeGlowLight->SetIntensityUnits(ELightUnits::Unitless);
	EyeGlowLight->SetLightFalloffExponent(7.0f);
	EyeGlowLight->SetCastShadows(false);
	EyeGlowLight->SetCastVolumetricShadow(false);
	EyeGlowLight->SetVolumetricScatteringIntensity(0.f);
	EyeGlowLight->SetLightColor(FLinearColor(0.95f, 0.16f, 0.34f));
	EyeGlowLight->SetIntensity(1.05f);
	EyeGlowLight->SetAttenuationRadius(310.f);
	EyeGlowLight->SetSourceRadius(22.f);
	EyeGlowLight->SetSoftSourceRadius(38.f);
	EyeGlowLight->SetSpecularScale(0.28f);
	EyeGlowLight->SetInverseExposureBlend(0.70f);
	EyeGlowLight->MaxDrawDistance = 4200.f;
	EyeGlowLight->MaxDistanceFadeRange = 750.f;

	// Skill 1 Void-Mycelium Purple Laser VFX components (world-space absolute, client-only visibility, zero shadow/DF/RT cost)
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
		Comp->SetCullDistance(7200.f);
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

	SporeCastMotesISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("SporeCastMotesISM"));
	InitLaserVfxComp(SporeCastMotesISM, 6);

	// Skill 4 Phase 2 Rooted Tree Form permanent anchored 8-buttress ground root structure (attached to fixed RootComponent!)
	AnchoredRootsMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("AnchoredRootsMesh"));
	AnchoredRootsMesh->SetupAttachment(RootComponent);
	AnchoredRootsMesh->SetRelativeLocation(FVector(0.f, 0.f, -200.f));
	AnchoredRootsMesh->SetMobility(EComponentMobility::Movable);
	AnchoredRootsMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	AnchoredRootsMesh->SetGenerateOverlapEvents(false);
	AnchoredRootsMesh->SetCanEverAffectNavigation(false);
	AnchoredRootsMesh->SetCastShadow(true);
	AnchoredRootsMesh->SetVisibleInRayTracing(false);
	AnchoredRootsMesh->bAffectDistanceFieldLighting = false;
	AnchoredRootsMesh->bReceivesDecals = false;
	AnchoredRootsMesh->SetCullDistance(8600.f);
	AnchoredRootsMesh->SetVisibility(false);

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
	LaserImpactLight->SetAttenuationRadius(360.f);
	LaserImpactLight->SetSourceRadius(18.f);
	LaserImpactLight->SetSoftSourceRadius(34.f);
	LaserImpactLight->SetSpecularScale(0.30f);
	LaserImpactLight->SetInverseExposureBlend(0.72f);
	LaserImpactLight->MaxDrawDistance = 5200.f;
	LaserImpactLight->MaxDistanceFadeRange = 800.f;
	LaserImpactLight->SetVisibility(false);

	// Crisp floating-drift locomotion: agile cornering without ice-skating overshoot past pillars/stop range
	bUseControllerRotationYaw = false;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bRunPhysicsWithNoController = true;
		Move->bOrientRotationToMovement = false;
		Move->bRequestedMoveUseAcceleration = true;
		Move->RotationRate = FRotator(0.f, 240.f, 0.f);
		Move->MaxStepHeight = 40.f;
		Move->SetWalkableFloorAngle(48.f);
		// Explicitly decouple NavAgentProps from the +40% levitating visual capsule (70x400) so UE binds
		// RecastNavMesh-BlindSupplicantM07 (50x312) cleanly in Hub (DayNight_Lighting), HedgeMaze & Hills!
		Move->SetUpdateNavAgentWithOwnersCollisions(false);
		Move->NavAgentProps.AgentRadius = 50.f;
		Move->NavAgentProps.AgentHeight = 312.f;
		Move->NavAgentProps.AgentStepHeight = 40.f;
		Move->MaxWalkSpeed = ChaseDriftSpeed;
		Move->MaxAcceleration = 920.f;
		Move->BrakingDecelerationWalking = 520.f;
		Move->GroundFriction = 3.2f;
		Move->bCanWalkOffLedges = false;
	}

	Tags.Add(TEXT("Enemy"));
	Tags.Add(TEXT("RootseerLord"));
	Tags.Add(TEXT("Trait.LargeBody"));
}

void ARootseerLordMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(RootseerMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerIdleAnimPath));
	Out.AddUnique(FSoftObjectPath(RootseerWalkAnimPath));
	Out.AddUnique(FSoftObjectPath(RootseerChaseAnimPath));
	Out.AddUnique(FSoftObjectPath(RootseerAwakenAnimPath));
	Out.AddUnique(FSoftObjectPath(RootseerHitAnimPath));
	Out.AddUnique(FSoftObjectPath(RootseerStunAnimPath));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAnimPath));
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(RootseerVoidLaserMat));
		Out.AddUnique(FSoftObjectPath(RootseerVoidOrbMat));
		Out.AddUnique(FSoftObjectPath(RootseerVoidTendrilMat));
		Out.AddUnique(FSoftObjectPath(RootseerEnergyLineMesh));
		Out.AddUnique(FSoftObjectPath(RootseerLaserAttackSnd));
		Out.AddUnique(FSoftObjectPath(RootseerLaserLoopSnd));
		Out.AddUnique(FSoftObjectPath(RootseerLaserTailSnd));
	}
	ARootseerDeathBurstVFX::GatherAssetPaths(Out, bIncludeVisuals);
	ARootseerSporeDomainActor::GatherAssetPaths(Out, bIncludeVisuals);
	ARootseerSummonedEye::GatherAssetPaths(Out, bIncludeVisuals);
	ARootseerRootEntangleActor::GatherAssetPaths(Out, bIncludeVisuals);
}

void ARootseerLordMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARootseerLordMonster, MaxHealth);
	DOREPLIFETIME(ARootseerLordMonster, Health);
	DOREPLIFETIME(ARootseerLordMonster, State);
	DOREPLIFETIME(ARootseerLordMonster, TrackedTarget);
	DOREPLIFETIME(ARootseerLordMonster, bDeathSlamTriggered);
	DOREPLIFETIME(ARootseerLordMonster, LaserState);
	DOREPLIFETIME(ARootseerLordMonster, SporeCastState);
	DOREPLIFETIME(ARootseerLordMonster, SummonCastState);
	DOREPLIFETIME(ARootseerLordMonster, RootEntangleCastState);
	DOREPLIFETIME(ARootseerLordMonster, bIsRootedTreeForm);
	DOREPLIFETIME(ARootseerLordMonster, RootedStartServerTime);
	DOREPLIFETIME(ARootseerLordMonster, RootedBaseYaw);
	DOREPLIFETIME(ARootseerLordMonster, RootedUpperAimYaw);
}

void ARootseerLordMonster::LaunchCharacter(FVector LaunchVelocity, bool bXYOverride, bool bZOverride)
{
	// Phase 2 Rooted Tree Form is completely immune to ALL displacement, knockback, pull, or launch impulses!
	if (bIsRootedTreeForm)
	{
		return;
	}
	Super::LaunchCharacter(LaunchVelocity, bXYOverride, bZOverride);
}

void ARootseerLordMonster::ConfigureMonsterAIController(AController* InController)
{
	if (!HasAuthority()) return;
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(InController))
	{
		// LORD predator awareness: long combat memory around pillars/rooms, fast reaction to long-range gunfire,
		// controlled lair patrol radius so the 4.4 m Lord glides smoothly without wedging into tight side alcoves.
		AI->MemorySeconds = FMath::Max(AI->MemorySeconds, 22.f);
		AI->PassiveDiscoveryDelayMin = 0.12f;
		AI->PassiveDiscoveryDelayMax = 0.25f;
		AI->WanderRadius = 620.f;
		AI->GroupAlertRadius = 1600.f;
	}
}

void ARootseerLordMonster::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	ConfigureMonsterAIController(NewController);
}

FVector ARootseerLordMonster::GetPawnViewLocation() const
{
	return GetMagicEyeLocation();
}

double ARootseerLordMonster::GetServerClockSeconds() const
{
	const UWorld* W = GetWorld();
	if (!W) return 0.0;
	const AGameStateBase* GS = W->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
}

void ARootseerLordMonster::EnsureAssetsLoaded()
{
	if (bAssetsLoaded) return;
	bAssetsLoaded = true;

	if (GetMesh() && !GetMesh()->GetSkeletalMeshAsset())
	{
		if (USkeletalMesh* Loaded = LoadObject<USkeletalMesh>(nullptr, RootseerMeshPath))
		{
			GetMesh()->SetSkeletalMesh(Loaded);
		}
	}
	if (Combat && !Combat->HitClip)
	{
		Combat->HitClip = LoadObject<UAnimSequence>(nullptr, RootseerHitAnimPath);
	}
}

void ARootseerLordMonster::BeginPlay()
{
	EnsureAssetsLoaded();
	Super::BeginPlay();

	HomeLocation = GetActorLocation();
	PrevActorLocation = HomeLocation;
	PrevActorYaw = GetActorRotation().Yaw;
	bPrevLocationValid = true;

	if (HasAuthority())
	{
		MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Health = MaxHealth;
		ConfigureMonsterAIController(GetController());
		const double Now = GetServerClockSeconds();
		NextLaserReadyTime = Now + 0.85;
		NextSporeDomainReadyTime = Now + 1.00;
		NextSummonEyesReadyTime = Now + 0.70;
	}

	if (Combat)
	{
		if (UCombatStatusFormula* StatusComp = FindComponentByClass<UCombatStatusFormula>())
		{
			Combat->CacheStatusComponent(StatusComp);
		}
	}

	if (GetNetMode() == NM_DedicatedServer)
	{
		if (GetMesh())
		{
			GetMesh()->SetComponentTickEnabled(false);
		}
		if (EyeGlowLight)
		{
			EyeGlowLight->SetIntensity(0.f);
			EyeGlowLight->SetVisibility(false);
		}
		if (LaserImpactLight)
		{
			LaserImpactLight->SetIntensity(0.f);
			LaserImpactLight->SetVisibility(false);
		}
	}
	else
	{
		if (EyeGlowLight && GetMesh() && GetMesh()->DoesSocketExist(TEXT("eye_ball")))
		{
			EyeGlowLight->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("eye_ball"));
			EyeGlowLight->SetRelativeLocation(FVector(0.f, -31.f, 0.f));
		}
		InitLaserVisualsAndAudioLocal();
		InitSporeCastVisualsAndAudioLocal();
		InitAnchoredRootsVisualsLocal();
	}

	ApplyStatePresentation(true);
}

void ARootseerLordMonster::EndPlay(const EEndPlayReason::Type Reason)
{
	if (WaistFinalized.IsValid() && GetMesh())
	{
		GetMesh()->UnregisterOnBoneTransformsFinalizedDelegate(WaistFinalized);
		WaistFinalized.Reset();
	}
	StopLaserAudioLocal(false);
	HideSporeCastVisualsLocal();
	HideSummonCastVisualsLocal();
	if (HasAuthority())
	{
		if (ActiveRootEntangle.IsValid())
		{
			ActiveRootEntangle->CancelBeforeEruptionServer();
		}
		DismissSummonedEyesServer(false, false);
	}
	Super::EndPlay(Reason);
}

URootseerLordAnimInstance* ARootseerLordMonster::GetRootseerAnim() const
{
	return GetMesh() ? Cast<URootseerLordAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr;
}

bool ARootseerLordMonster::IsWeakpointHit(const FHitResult& Hit) const
{
	const FString Bone = Hit.BoneName.ToString();
	if (Bone.Equals(TEXT("eye_ball"), ESearchCase::IgnoreCase) || Bone.Equals(TEXT("eye_socket"), ESearchCase::IgnoreCase))
	{
		return true;
	}
	const float EyeWeakpointRadSq = FMath::Square(36.f);
	if (FVector::DistSquared(Hit.ImpactPoint, GetMagicEyeLocation()) <= EyeWeakpointRadSq)
	{
		return true;
	}
	// Deterministic Phase 1/2 fallback for Dedicated Server & off-screen Listen Host when skeletal mesh isn't ticking!
	if (HasAuthority())
	{
		const float EyeZ = bIsRootedTreeForm ? -6.f : 50.f;
		const FVector AnalyticEyePos = GetActorLocation() + GetUpperAimForwardVector() * 28.f + FVector(0.f, 0.f, EyeZ);
		if (FVector::DistSquared(Hit.ImpactPoint, AnalyticEyePos) <= EyeWeakpointRadSq)
		{
			return true;
		}
	}
	return false;
}

bool ARootseerLordMonster::IsMonsterControlled() const
{
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : FindComponentByClass<UCombatStatusFormula>())
	{
		if (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()) return true;
	}
	return Combat && Combat->IsImmobileReaction();
}

bool ARootseerLordMonster::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = Health;
	OutMaxHealth = MaxHealth;
	OutName = DisplayName;
	return true;
}

void ARootseerLordMonster::SetMonsterTarget(APawn* NewTarget)
{
	if (!HasAuthority()) return;
	const bool bNewlyAcquired = (!TrackedTarget.IsValid() && IsValid(NewTarget));
	TrackedTarget = NewTarget;

	// First aggro plays dramatic 1.25s AlertAwaken levitation flare before gliding pursuit (from Idle OR DriftPatrol)!
	if (bNewlyAcquired && !bHasAwakened && !IsMonsterDead() && !IsMonsterControlled()
		&& (State == ERootseerLordState::Idle || State == ERootseerLordState::DriftPatrol))
	{
		bHasAwakened = true;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
		}
		const double ReadyAfterAwaken = GetServerClockSeconds() + double(AwakenDuration) + 0.45;
		NextLaserReadyTime = FMath::Max(NextLaserReadyTime, ReadyAfterAwaken);
		NextSporeDomainReadyTime = FMath::Max(NextSporeDomainReadyTime, ReadyAfterAwaken + 0.15);
		NextSummonEyesReadyTime = FMath::Max(NextSummonEyesReadyTime, ReadyAfterAwaken);
		SetState(ERootseerLordState::Awaken);
		ForceNetUpdate();
	}
}

void ARootseerLordMonster::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
	if (!HasAuthority() || IsMonsterDead()
		|| bIsRootedTreeForm
		|| State == ERootseerLordState::Awaken
		|| State == ERootseerLordState::Rooting
		|| State == ERootseerLordState::Attack
		|| State == ERootseerLordState::Stagger)
	{
		return;
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = (bReturning || !TrackedTarget.IsValid()) ? PatrolDriftSpeed : ChaseDriftSpeed;
	}

	if (bReturning)
	{
		SetState(ERootseerLordState::Returning);
	}
	else if (bMoving)
	{
		SetState(TrackedTarget.IsValid() ? ERootseerLordState::DriftChase : ERootseerLordState::DriftPatrol);
	}
	else
	{
		SetState(ERootseerLordState::Idle);
	}
}

void ARootseerLordMonster::OnMonsterReachedHome()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (LaserState.bActive || SporeCastState.bActive || SummonCastState.bActive || RootEntangleCastState.bActive)
	{
		StopActiveAttackServer(GetServerClockSeconds(), true);
	}
	DismissSummonedEyesServer(false, false);
	TrackedTarget.Reset();
	if (Combat)
	{
		Combat->ResetToughnessOnReturnHome();
	}
	if (bIsRootedTreeForm)
	{
		// Permanent Rooted Tree Form stays rooted until killed (never uproots on target loss!)
		SetState(ERootseerLordState::Idle);
		return;
	}
	bHasAwakened = false;
	bHasCastLaserOnce = false;
	if (Health < MaxHealth)
	{
		Health = MaxHealth;
	}
	SetState(ERootseerLordState::Idle);
}

void ARootseerLordMonster::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead() || State == ERootseerLordState::Rooting) return;
	if (LaserState.bActive || SporeCastState.bActive || SummonCastState.bActive || RootEntangleCastState.bActive || State == ERootseerLordState::Attack)
	{
		StopActiveAttackServer(GetServerClockSeconds(), true);
	}
	StaggerDuration = FMath::Max(0.45f, Seconds);
	if (!bIsRootedTreeForm)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
	}
	SetState(ERootseerLordState::Stagger);
	if (Combat)
	{
		Combat->BeginReaction(StaggerDuration);
	}
	ForceNetUpdate();
}

void ARootseerLordMonster::FinishMonsterHitReaction()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (State == ERootseerLordState::Stagger)
	{
		SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
	}
}

void ARootseerLordMonster::CancelMonsterAttack()
{
	if (!HasAuthority()) return;
	if (LaserState.bActive || SporeCastState.bActive || SummonCastState.bActive || RootEntangleCastState.bActive || State == ERootseerLordState::Attack)
	{
		StopActiveAttackServer(GetServerClockSeconds(), true);
		SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
	}
}

void ARootseerLordMonster::FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds)
{
	if (!IsValid(Candidate) || IsMonsterDead()) return;
	FVector ToTarget = Candidate->GetActorLocation() - GetActorLocation();
	ToTarget.Z = 0.f;
	if (ToTarget.SizeSquared() < 16.f) return;
	const float DesiredYaw = float(ToTarget.Rotation().Yaw);
	ApplyUpperOrActorYawTurn(DesiredYaw, bIsRootedTreeForm ? 260.f : 280.f, DeltaSeconds);
}

void ARootseerLordMonster::SetState(ERootseerLordState NewState)
{
	if (State == NewState) return;
	State = NewState;
	StateElapsed = 0.f;
	ApplyStatePresentation(false);
}

void ARootseerLordMonster::OnRep_State()
{
	StateElapsed = 0.f;
	ApplyStatePresentation(false);
}

void ARootseerLordMonster::OnRep_DeathSlamTriggered()
{
	if (bDeathSlamTriggered)
	{
		PresentGroundSlamScatterLocal();
	}
}

void ARootseerLordMonster::PresentMidAirRuptureLocal()
{
	if (bMidAirRupturePresentedLocal || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bMidAirRupturePresentedLocal = true;
	const FVector FallbackEye = GetActorLocation() + FVector(0.f, 0.f, 50.f);
	ARootseerDeathBurstVFX::SpawnMidAirRuptureLocal(GetWorld(), GetMesh(), FallbackEye);
}

void ARootseerLordMonster::PresentGroundSlamScatterLocal()
{
	if (bGroundSlamPresentedLocal || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bGroundSlamPresentedLocal = true;
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 200.f;
	const FVector FloorOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
	ARootseerDeathBurstVFX::SpawnGroundSlamScatterLocal(GetWorld(), GetMesh(), FloorOrigin);
}

void ARootseerLordMonster::ApplyStatePresentation(bool bForce)
{
	if (State == ERootseerLordState::Dead)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->DisableMovement();
		}
		if (UCapsuleComponent* Cap = GetCapsuleComponent())
		{
			Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		if (GetMesh())
		{
			GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
	}
	if (GetNetMode() == NM_DedicatedServer) return;
	EnsureAssetsLoaded();
	URootseerLordAnimInstance* Anim = GetRootseerAnim();
	if (!Anim) return;

	switch (State)
	{
	case ERootseerLordState::Idle:
		if (bForce || Anim->GetAnimState() != ERootseerLordAnimState::Idle)
		{
			Anim->TransitionToState(ERootseerLordAnimState::Idle, nullptr, 0.22f);
		}
		break;

	case ERootseerLordState::DriftPatrol:
	case ERootseerLordState::Returning:
		Anim->TransitionToState(ERootseerLordAnimState::DriftWalk, nullptr, 0.22f);
		break;

	case ERootseerLordState::DriftChase:
		Anim->TransitionToState(ERootseerLordAnimState::DriftChase, nullptr, 0.20f);
		break;

	case ERootseerLordState::Awaken:
		Anim->TransitionToState(ERootseerLordAnimState::AlertAwaken, nullptr, 0.14f);
		break;

	case ERootseerLordState::Rooting:
	case ERootseerLordState::Attack:
		Anim->TransitionToState(ERootseerLordAnimState::CustomSkill, nullptr, 0.14f);
		break;

	case ERootseerLordState::Stagger:
	{
		if (bIsRootedTreeForm)
		{
			PresentedRootHit = Combat ? Combat->HitReactions : INDEX_NONE;
			Anim->TransitionToState(ERootseerLordAnimState::HitReact, nullptr, .065f);
			break;
		}
		const bool bHardStun = Combat && (Combat->IsToughnessBroken() || Combat->bStunned || StaggerDuration > 0.85f);
		Anim->TransitionToState(bHardStun ? ERootseerLordAnimState::StunLoop : ERootseerLordAnimState::HitReact, nullptr, 0.10f);
		break;
	}

	case ERootseerLordState::Dead:
		if (bIsRootedTreeForm) Anim->SetControlFrozen(false);
		Anim->TransitionToState(ERootseerLordAnimState::Death, nullptr, 0.08f);
		PresentMidAirRuptureLocal();
		break;
	}
}

void ARootseerLordMonster::UpdateDriftPresentation(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	URootseerLordAnimInstance* Anim = GetRootseerAnim();
	if (!Anim) return;

	const FVector CurLoc = GetActorLocation();
	const float CurYaw = GetActorRotation().Yaw;
	const float Dt = FMath::Max(1e-4f, DeltaSeconds);

	float EffectiveSpeed2D = GetVelocity().Size2D();
	float InstantYawRate = 0.f;
	if (bPrevLocationValid)
	{
		// Anti-moonwalk guard: cap speed by true horizontal displacement
		const float DispSpeed2D = FVector::Dist2D(CurLoc, PrevActorLocation) / Dt;
		EffectiveSpeed2D = FMath::Min(EffectiveSpeed2D, DispSpeed2D * 1.15f);
		InstantYawRate = FMath::FindDeltaAngleDegrees(PrevActorYaw, CurYaw) / Dt;
	}
	PrevActorLocation = CurLoc;
	PrevActorYaw = CurYaw;
	bPrevLocationValid = true;

	SmoothedSpeed2D = FMath::FInterpTo(SmoothedSpeed2D, EffectiveSpeed2D, Dt, 7.5f);
	SmoothedYawRate = FMath::FInterpTo(SmoothedYawRate, InstantYawRate, Dt, 6.5f);

	const bool bChaseIntent = (State == ERootseerLordState::DriftChase);
	Anim->UpdateLocomotionMetrics(SmoothedSpeed2D, SmoothedYawRate, bChaseIntent, Dt);

	if (LaserState.bActive && State == ERootseerLordState::Attack)
	{
		const FVector FocusPt = LaserState.bFiring
			? FVector(LaserState.BeamEnd)
			: (GetMagicEyeLocation() + FVector(LaserState.AimDir).GetSafeNormal() * 900.f);
		Anim->SetGazeTargetWorld(true, FocusPt);
	}
	else if (TrackedTarget.IsValid() && State != ERootseerLordState::Dead)
	{
		Anim->SetGazeTargetWorld(true, TrackedTarget->GetActorLocation() + FVector(0.f, 0.f, 55.f));
	}
	else
	{
		Anim->SetGazeTargetWorld(false, FVector::ZeroVector);
	}
}

void ARootseerLordMonster::UpdateEyeLightVisuals(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || !EyeGlowLight) return;
	if (State == ERootseerLordState::Dead)
	{
		if (StateElapsed < 0.45f)
		{
			const float Overload = FMath::Lerp(2.8f, 1.4f, StateElapsed / 0.45f);
			EyeGlowLight->SetIntensity(Overload * (0.78f + 0.22f * FMath::Sin(StateElapsed * 36.f)));
		}
		else if (StateElapsed < DeathSlamTimeSec)
		{
			const float U = (StateElapsed - 0.45f) / FMath::Max(0.1f, DeathSlamTimeSec - 0.45f);
			const float Sputter = FMath::Max(0.f, FMath::Sin(StateElapsed * 28.f));
			EyeGlowLight->SetIntensity(1.1f * (1.f - U) * Sputter);
		}
		else
		{
			EyeGlowLight->SetIntensity(0.f);
			EyeGlowLight->SetVisibility(false);
		}
		return;
	}
	LightPulseClock += DeltaSeconds;
	const FLinearColor CrimsonCol(0.95f, 0.16f, 0.34f);
	const FLinearColor VioletCol(0.76f, 0.16f, 1.00f);
	const float RootedViolet = bIsRootedTreeForm ? ((State == ERootseerLordState::Rooting) ? 0.85f : 0.42f) : 0.f;
	const float VioletAlpha = FMath::Clamp(FMath::Max3(LiveLaserChargeAlpha, LiveLaserFireAlpha, FMath::Max3(LiveSporeShakeAlpha, LiveSporeBurstPulse, FMath::Max(LiveSummonCastAlpha, RootedViolet))), 0.f, 1.f);
	EyeGlowLight->SetLightColor(FMath::Lerp(CrimsonCol, VioletCol, VioletAlpha));
	EyeGlowLight->SetAttenuationRadius(FMath::Lerp(310.f, 470.f, VioletAlpha));

	float BaseI = 0.85f + 0.16f * FMath::Sin(LightPulseClock * 2.4f);
	if (LiveLaserFireAlpha > 0.02f)
	{
		BaseI = (3.40f + 1.25f * LiveLaserPulseBeat) * LiveLaserFireAlpha + 1.15f * (1.f - LiveLaserFireAlpha);
	}
	else if (LiveLaserChargeAlpha > 0.02f)
	{
		const float S = LiveLaserChargeAlpha * LiveLaserChargeAlpha;
		BaseI = 1.45f + 2.15f * S + 0.25f * FMath::Sin(LightPulseClock * 24.f);
	}
	else if (LiveSporeShakeAlpha > 0.02f || LiveSporeBurstPulse > 0.02f)
	{
		BaseI = 1.55f + 1.45f * LiveSporeShakeAlpha + 1.95f * LiveSporeBurstPulse + 0.24f * FMath::Sin(LightPulseClock * 26.f);
	}
	else if (LiveSummonCastAlpha > 0.02f)
	{
		BaseI = 1.65f + 1.85f * LiveSummonCastAlpha + 0.22f * FMath::Sin(LightPulseClock * 20.f);
	}
	else if (State == ERootseerLordState::DriftChase)
	{
		BaseI = 1.25f + 0.24f * FMath::Sin(LightPulseClock * 5.2f);
	}
	else if (State == ERootseerLordState::Awaken || State == ERootseerLordState::Rooting || State == ERootseerLordState::Attack)
	{
		BaseI = 1.75f + 0.35f * FMath::Sin(LightPulseClock * 8.5f);
	}
	else if (State == ERootseerLordState::Stagger)
	{
		BaseI = 0.42f + 0.25f * FMath::Abs(FMath::Sin(LightPulseClock * 14.0f));
	}
	EyeGlowLight->SetIntensity(BaseI);
}

void ARootseerLordMonster::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (IsMonsterDead())
	{
		HideLaserVisualsLocal(false);
		HideSporeCastVisualsLocal();
		HideSummonCastVisualsLocal();
		if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
		{
			Anim->SetLaserShakeState(0.f, 0.f, 0.f, 0.f);
			Anim->SetSporeShakeState(0.f, 0.f, 0.f);
			Anim->SetSummonCastState(0.f, 0.f);
		}
		StateElapsed += DeltaSeconds;
		if (HasAuthority() && !bDeathSlamTriggered && StateElapsed >= DeathSlamTimeSec)
		{
			bDeathSlamTriggered = true;
			PresentGroundSlamScatterLocal();
			ForceNetUpdate();
		}
		else if (!HasAuthority() && !bDeathSlamTriggered && StateElapsed >= DeathSlamTimeSec + 0.06f)
		{
			// Fallback if client packet delayed slightly: stay visually synced with Death anim slam frame
			PresentGroundSlamScatterLocal();
		}
		UpdateRootedTreePresentationLocal(DeltaSeconds);
		UpdateDriftPresentation(DeltaSeconds);
		UpdateEyeLightVisuals(DeltaSeconds);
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
	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		Anim->SetControlFrozen(bFrozenOrPetrified);
	}
	if (bFrozenOrPetrified)
	{
		if (HasAuthority() && bIsRootedTreeForm)
		{
			// Even while frozen, rooted anchor & displacement immunity remain locked!
			if (!GetActorLocation().Equals(RootedAnchorLocation, 0.5f))
			{
				SetActorLocation(RootedAnchorLocation, false, nullptr, ETeleportType::TeleportPhysics);
			}
		}
		if (HasAuthority() && (LaserState.bActive || SporeCastState.bActive || SummonCastState.bActive || RootEntangleCastState.bActive || State == ERootseerLordState::Attack))
		{
			StopActiveAttackServer(GetServerClockSeconds(), true);
			if (State == ERootseerLordState::Attack)
			{
				SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
			}
		}
		HideLaserVisualsLocal(false);
		HideSporeCastVisualsLocal();
		HideSummonCastVisualsLocal();
		SyncRootedWaistVibrationLocal(true);
		return;
	}

	StateElapsed += DeltaSeconds;

	if (HasAuthority())
	{
		if (bIsRootedTreeForm)
		{
			TickRootedTreeFormServer(DeltaSeconds);
		}

		if (State == ERootseerLordState::Attack)
		{
			if (ActiveAttackKind == ERootseerLordAttackKind::RootEntangle || RootEntangleCastState.bActive)
			{
				TickRootEntangleCastServer(DeltaSeconds);
			}
			else if (ActiveAttackKind == ERootseerLordAttackKind::SummonEyes || SummonCastState.bActive)
			{
				TickSummonEyesCastServer(DeltaSeconds);
			}
			else if (ActiveAttackKind == ERootseerLordAttackKind::SporeDomain || SporeCastState.bActive)
			{
				TickSporeCastServer(DeltaSeconds);
			}
			else
			{
				TickLaserAttackServer(DeltaSeconds);
			}
		}
		else if (State == ERootseerLordState::Rooting)
		{
			// Handled inside TickRootedTreeFormServer above
		}
		else if (State == ERootseerLordState::Awaken)
		{
			if (TrackedTarget.IsValid())
			{
				FaceMonsterCombatTarget(TrackedTarget.Get(), DeltaSeconds);
			}
			if (StateElapsed >= AwakenDuration)
			{
				SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
			}
		}
		else if (State == ERootseerLordState::Stagger)
		{
			const bool bStillHardControlled = Combat && (Combat->IsToughnessBroken() || Combat->bStunned);
			if (!bStillHardControlled && StateElapsed >= StaggerDuration)
			{
				FinishMonsterHitReaction();
			}
		}
		else if (!bIsRootedTreeForm && (State == ERootseerLordState::DriftChase || State == ERootseerLordState::DriftPatrol || State == ERootseerLordState::Returning))
		{
			// Smooth spectral gliding orientation: face target when chasing close, otherwise glide cleanly along velocity vector!
			const FVector Vel2D(GetVelocity().X, GetVelocity().Y, 0.f);
			if (State == ERootseerLordState::DriftChase && TrackedTarget.IsValid()
				&& FVector::DistSquared2D(GetActorLocation(), TrackedTarget->GetActorLocation()) <= FMath::Square(StopRange + 340.f))
			{
				FaceMonsterCombatTarget(TrackedTarget.Get(), DeltaSeconds);
			}
			else if (Vel2D.SizeSquared() > 225.f)
			{
				const float DesiredYaw = Vel2D.Rotation().Yaw;
				const FRotator Cur = GetActorRotation();
				const float TurnRate = (State == ERootseerLordState::DriftChase) ? 5.8f : 3.8f;
				SetActorRotation(FMath::RInterpTo(Cur, FRotator(0.f, DesiredYaw, 0.f), DeltaSeconds, TurnRate));
			}
		}
		else if (State == ERootseerLordState::Idle && TrackedTarget.IsValid())
		{
			// In floating idle OR Phase 2 rooted turret stance, smoothly rotate to keep the Magic Eye locked on target!
			FaceMonsterCombatTarget(TrackedTarget.Get(), DeltaSeconds);
		}
	}

	UpdateRootedTreePresentationLocal(DeltaSeconds);
	UpdateLaserPresentationLocal(DeltaSeconds);
	UpdateSporeCastPresentationLocal(DeltaSeconds);
	UpdateSummonCastPresentationLocal(DeltaSeconds);
	UpdateDriftPresentation(DeltaSeconds);
	UpdateEyeLightVisuals(DeltaSeconds);
}

float ARootseerLordMonster::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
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
		// Skill 4 Phase 2 Trigger: at <= 50% HP, descend and permanently root into the ground until killed!
		if (!bIsRootedTreeForm && Health <= MaxHealth * Phase2HealthThresholdRatio)
		{
			EnterRootedTreeFormServer();
		}
		else if (Combat && State != ERootseerLordState::Rooting)
		{
			APawn* AttackerPawn = EventInstigator ? EventInstigator->GetPawn().Get() : Cast<APawn>(Causer);
			Combat->ReceiveHit(Applied, AttackerPawn, MonsterToughness::FormOf(Event.DamageTypeClass));
		}
	}
	else
	{
		if (LaserState.bActive || SporeCastState.bActive || SummonCastState.bActive || RootEntangleCastState.bActive)
		{
			StopActiveAttackServer(GetServerClockSeconds(), true);
		}
		if (ActiveRootEntangle.IsValid())
		{
			ActiveRootEntangle->CancelBeforeEruptionServer();
		}
		DismissSummonedEyesServer(false, true);
		SetState(ERootseerLordState::Dead);
		TrackedTarget.Reset();
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->UpdateKnowledge();
		}
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->DisableMovement();
		}
		if (UCapsuleComponent* Cap = GetCapsuleComponent())
		{
			Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		if (GetMesh())
		{
			GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		SetLifeSpan(CorpseSeconds);
		ForceNetUpdate();

		ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), EventInstigator, this);
		ColdSteelSkills::AwardKillByOwner(GetGameInstance(), EventInstigator, this, ExperienceReward);
	}

	return Applied;
}

bool ARootseerLordMonster::PrepareRootseerPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
	if (!InMesh) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	if (!Asset) return false;
	if (!bApply) return true;

	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
	{
		if (Ref.GetParentIndex(I) >= 0)
		{
			Frames[I] *= Frames[Ref.GetParentIndex(I)];
		}
	}

	struct FBodySpec { const TCHAR* Bone; const TCHAR* End; float Radius; float ExtraLen; float Mass; };
	const FBodySpec Specs[] = {
		// Central gnarled bark core (V2 +40% scaled hit volumes!)
		{ TEXT("trunk_mid"),         TEXT("trunk_upper"),       36.0f,  0.f, 45.f },
		{ TEXT("trunk_upper"),       TEXT("branch_center_01"),  39.0f,  0.f, 36.f },
		{ TEXT("brow_hood"),         TEXT("brow_hood"),         22.5f, 25.f, 14.f },
		// Giant Central Magic Eye WEAKPOINT sphere/capsule (+40% -> 28 cm radius!)
		{ TEXT("eye_ball"),          TEXT("eye_ball"),          28.0f,  8.f,  8.f },
		// 5 Crown Antler Branch Hit Volumes
		{ TEXT("branch_l_outer_01"), TEXT("branch_l_outer_02"), 20.5f,  0.f, 11.f },
		{ TEXT("branch_l_upper_01"), TEXT("branch_l_upper_02"), 21.0f,  0.f, 11.f },
		{ TEXT("branch_center_01"),  TEXT("branch_center_02"),  22.5f,  0.f, 12.f },
		{ TEXT("branch_r_upper_01"), TEXT("branch_r_upper_02"), 21.0f,  0.f, 11.f },
		{ TEXT("branch_r_outer_01"), TEXT("branch_r_outer_02"), 20.5f,  0.f, 11.f },
		// 6 Hanging Root / Mycelium Curtain Hit Volumes
		{ TEXT("root_front_l_01"),   TEXT("root_front_l_02"),   18.5f,  0.f,  8.f },
		{ TEXT("root_side_l_01"),    TEXT("root_side_l_02"),    19.0f,  0.f,  8.f },
		{ TEXT("root_back_l_01"),    TEXT("root_back_l_02"),    18.5f,  0.f,  8.f },
		{ TEXT("root_front_r_01"),   TEXT("root_front_r_02"),   18.5f,  0.f,  8.f },
		{ TEXT("root_side_r_01"),    TEXT("root_side_r_02"),    19.0f,  0.f,  8.f },
		{ TEXT("root_back_r_01"),    TEXT("root_back_r_02"),    18.5f,  0.f,  8.f },
	};

	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	for (const auto& S : Specs)
	{
		const int32 BI = Ref.FindBoneIndex(S.Bone);
		const int32 EI = Ref.FindBoneIndex(S.End);
		if (BI < 0 || EI < 0) continue;

		const FTransform& Frame = Frames[BI];
		const FVector Start = Frame.GetLocation();
		FVector End = Frames[EI].GetLocation();
		if (Start.Equals(End))
		{
			End += FVector(0.f, 0.f, FMath::Max(4.f, S.ExtraLen));
		}
		const float Scale = FMath::Max(1e-4f, float(Frame.GetScale3D().GetAbsMax()));
		USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = S.Bone;
		Body->PhysicsType = PhysType_Default;

		FKSphylElem Shape;
		Shape.Center = Frame.InverseTransformPosition((Start + End) * 0.5);
		Shape.Rotation = FRotationMatrix::MakeFromZ(Frame.InverseTransformVectorNoScale(End - Start)).Rotator();
		Shape.Radius = S.Radius / Scale;
		Shape.Length = FMath::Max(0.f, float(FVector::Distance(Start, End)) - S.Radius * 0.5f) / Scale;
		Body->AggGeom.SphylElems.Add(Shape);
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetMassOverride(S.Mass);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	}

	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->RefreshPhysicsAssetChange();
	Asset->PreviewSkeletalMesh = InMesh;
	Asset->MarkPackageDirty();
	InMesh->MarkPackageDirty();
	return Asset->SkeletalBodySetups.Num() >= 12;
#else
	(void)InMesh; (void)bApply;
	return false;
#endif
}
