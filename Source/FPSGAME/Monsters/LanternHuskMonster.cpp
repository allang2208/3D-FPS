#include "LanternHuskMonster.h"
#include "MonsterMeleeFootwork.h"

#include "FPSCombatHealthComponent.h"
#include "FatZombieAnimInstance.h"
#include "HumanoidRagdollBudget.h"
#include "LanternHuskArcaneOrb.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Animation/AnimSequence.h"
#include "Animation/PoseSnapshot.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"

namespace
{
constexpr TCHAR LanternHuskMeshPath[]          = TEXT("/Game/Monsters/LanternHusk/SK_LanternHusk.SK_LanternHusk");
constexpr TCHAR LanternHuskCorpseMeshPath[]    = TEXT("/Game/Monsters/LanternHusk/CorpseFollow/SK_LanternHusk_CorpseFollow.SK_LanternHusk_CorpseFollow");
constexpr TCHAR LanternHuskIdleAnimPath[]      = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_Idle.A_LanternHusk_Idle");
constexpr TCHAR LanternHuskWalkAnimPath[]      = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_Walk.A_LanternHusk_Walk");
constexpr TCHAR LanternHuskChaseAnimPath[]     = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_Chase.A_LanternHusk_Chase");
constexpr TCHAR LanternHuskLeftAxeAnimPath[]   = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_AttackLeftAxe.A_LanternHusk_AttackLeftAxe");
constexpr TCHAR LanternHuskRightHookAnimPath[] = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_AttackRightHook.A_LanternHusk_AttackRightHook");
constexpr TCHAR LanternHuskOrbAnimPath[]       = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_AttackArcaneOrb.A_LanternHusk_AttackArcaneOrb");
constexpr TCHAR LanternHuskHitAnimPath[]       = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_Hit.A_LanternHusk_Hit");
constexpr TCHAR LanternHuskDeathAnimPath[]     = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_Death.A_LanternHusk_Death");
constexpr TCHAR LanternHuskOrbImpactVfxPath[]  = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
constexpr TCHAR LanternHuskOrbCrystalMatPath[] = TEXT("/Game/Monsters/LanternHusk/Materials/MI_LanternHusk_ArcaneCore.MI_LanternHusk_ArcaneCore");

constexpr float SourceWalkSpeedCMPerSec  = 135.f;
constexpr float SourceChaseSpeedCMPerSec = 344.f;
constexpr float WalkToChaseThresholdCM   = 230.f;
} // namespace

ALanternHuskMonster::ALanternHuskMonster(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetCullDistanceSquared(FMath::Square(7500.f));

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	AIControllerClass = AMonsterAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	// Matches Witch NavAgent profile (radius=34, height=192); -97.0 cm compensates UE5 FloorDist (+2.15 cm)
	// against SK_LanternHusk's -1.80 cm animation sole plane so feet plant dead-flush with zero micro-float!
	GetCapsuleComponent()->InitCapsuleSize(34.f, 96.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);

	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, -97.0f));
	GetMesh()->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GetMesh()->SetCollisionObjectType(ECC_Pawn);
	GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	GetMesh()->bEnableUpdateRateOptimizations = true;
	GetMesh()->bReceivesDecals = false;
	GetMesh()->bVisibleInRayTracing = false;
	GetMesh()->bAffectDistanceFieldLighting = false;
	GetMesh()->bDisableClothSimulation = false;
	GetMesh()->bCollideWithEnvironment = false;
	GetMesh()->SetTeleportDistanceThreshold(90.f);
	GetMesh()->SetTeleportRotationThreshold(35.f);
	GetMesh()->bResetAfterTeleport = true;
	GetMesh()->ClothBlendWeight = 0.f;

	// Soft ue5-lighting-workflow compliant arcane-cyan lantern bounce (Unitless, non-inverse-sq, k=7.0, low specular)
	// Client-only; disabled completely on dedicated server in BeginPlay.
	LanternGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("LanternGlowLight"));
	LanternGlowLight->SetupAttachment(GetMesh());
	LanternGlowLight->SetMobility(EComponentMobility::Movable);
	LanternGlowLight->SetUseInverseSquaredFalloff(false);
	LanternGlowLight->SetIntensityUnits(ELightUnits::Unitless);
	LanternGlowLight->SetLightFalloffExponent(7.0f);
	LanternGlowLight->SetCastShadows(false);
	LanternGlowLight->SetCastVolumetricShadow(false);
	LanternGlowLight->SetVolumetricScatteringIntensity(0.f);
	LanternGlowLight->SetLightColor(FLinearColor(0.14f, 0.72f, 1.0f));
	LanternGlowLight->SetIntensity(0.70f);
	LanternGlowLight->SetAttenuationRadius(185.f);
	LanternGlowLight->SetSourceRadius(14.f);
	LanternGlowLight->SetSoftSourceRadius(24.f);
	LanternGlowLight->SetSpecularScale(0.24f);
	LanternGlowLight->SetInverseExposureBlend(0.72f);
	LanternGlowLight->MaxDrawDistance = 3200.f;
	LanternGlowLight->MaxDistanceFadeRange = 600.f;

	bUseControllerRotationYaw = false;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bRunPhysicsWithNoController = true;
		Move->bOrientRotationToMovement = true;
		Move->RotationRate = FRotator(0.f, 340.f, 0.f);
		Move->MaxStepHeight = 40.f;
		Move->MaxWalkSpeed = ChaseMoveSpeed;
		Move->bCanWalkOffLedges = false;
	}

	Tags.Add(TEXT("Enemy"));
	Tags.Add(TEXT("LanternHusk"));
	Tags.Add(TEXT("Trait.Construct"));
	Tags.Add(TEXT("Trait.Humanoid"));
}

void ALanternHuskMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(LanternHuskMeshPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskIdleAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskWalkAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskChaseAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskLeftAxeAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskRightHookAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskOrbAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskHitAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternHuskDeathAnimPath));
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(LanternHuskCorpseMeshPath));
		GatherHuskSounds(Out, false);
		Out.AddUnique(FSoftObjectPath(LanternHuskOrbImpactVfxPath));
		Out.AddUnique(FSoftObjectPath(LanternHuskOrbCrystalMatPath));
	}
}

void ALanternHuskMonster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALanternHuskMonster, MaxHealth);
	DOREPLIFETIME(ALanternHuskMonster, Health);
	DOREPLIFETIME(ALanternHuskMonster, State);
	DOREPLIFETIME(ALanternHuskMonster, ActionCue);
	DOREPLIFETIME(ALanternHuskMonster, ReplicatedDeathPushDir);
	DOREPLIFETIME(ALanternHuskMonster, ReplicatedDeathHitZone);
}

const TCHAR* ALanternHuskMonster::GetVisualMeshPath() const
{
	return LanternHuskMeshPath;
}

const TCHAR* ALanternHuskMonster::GetCorpseMeshPath() const
{
	return LanternHuskCorpseMeshPath;
}

void ALanternHuskMonster::EnsureAssetsLoaded()
{
	if (bAssetsLoaded) return;
	bAssetsLoaded = true;

	if (GetMesh() && !GetMesh()->GetSkeletalMeshAsset())
	{
		if (USkeletalMesh* LoadedMesh = LoadObject<USkeletalMesh>(nullptr, GetVisualMeshPath()))
		{
			GetMesh()->SetSkeletalMesh(LoadedMesh);
		}
	}
	if (GetNetMode() != NM_DedicatedServer && !CorpseVisualMesh)
	{
		CorpseVisualMesh = LoadObject<USkeletalMesh>(nullptr, GetCorpseMeshPath());
	}

	auto LoadClip = [](TObjectPtr<UAnimSequence>& Slot, const TCHAR* Path)
	{
		if (!Slot)
		{
			Slot = LoadObject<UAnimSequence>(nullptr, Path);
		}
	};
	LoadClip(IdleClip, LanternHuskIdleAnimPath);
	LoadClip(WalkClip, LanternHuskWalkAnimPath);
	LoadClip(ChaseClip, LanternHuskChaseAnimPath);
	LoadClip(AttackLeftAxeClip, LanternHuskLeftAxeAnimPath);
	LoadClip(AttackRightHookClip, LanternHuskRightHookAnimPath);
	LoadClip(AttackArcaneOrbClip, LanternHuskOrbAnimPath);
	LoadClip(HitClip, LanternHuskHitAnimPath);
	LoadClip(DeathClip, LanternHuskDeathAnimPath);

	if (Combat && HitClip && !Combat->HitClip)
	{
		Combat->HitClip = HitClip;
	}
}

void ALanternHuskMonster::BeginPlay()
{
	EnsureAssetsLoaded();
	Super::BeginPlay();

	HomeLocation = GetActorLocation();

	if (HasAuthority())
	{
		MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Health = MaxHealth;
	}

	// Cache status component in Combat to avoid 60Hz FindComponentByClass scans
	if (Combat)
	{
		if (UCombatStatusFormula* StatusComp = FindComponentByClass<UCombatStatusFormula>())
		{
			Combat->CacheStatusComponent(StatusComp);
		}
	}

	// Dedicated server optimization: zero skeletal animation tick, zero Chaos Cloth, zero dynamic material / point light cost
	if (GetNetMode() == NM_DedicatedServer)
	{
		if (GetMesh())
		{
			GetMesh()->bDisableClothSimulation = true;
			GetMesh()->SuspendClothingSimulation();
			GetMesh()->SetComponentTickEnabled(false);
		}
		if (LanternGlowLight)
		{
			LanternGlowLight->SetIntensity(0.f);
			LanternGlowLight->SetVisibility(false);
			LanternGlowLight->Deactivate();
			LanternGlowLight->SetComponentTickEnabled(false);
		}
	}
	else if (GetMesh())
	{
		// Match AWitchRebuiltMonster safe cloth startup: start suspended at blend 0 & reset solver before first wake
		GetMesh()->bDisableClothSimulation = false;
		GetMesh()->bCollideWithEnvironment = false;
		GetMesh()->SetTeleportDistanceThreshold(90.f);
		GetMesh()->SetTeleportRotationThreshold(35.f);
		GetMesh()->bResetAfterTeleport = true;
		bWantsClothSimulation = false;
		ClothResumeCooldown = 0.1f;
		GetMesh()->ClothBlendWeight = 0.f;
		GetMesh()->SuspendClothingSimulation();
		GetMesh()->ForceClothNextUpdateTeleportAndReset();

		// Bind dynamic material on ArcaneCore slot so HeadArcaneOrb charge flares brightly!
		const TArray<FName> SlotNames = GetMesh()->GetMaterialSlotNames();
		for (int32 i = 0; i < SlotNames.Num(); ++i)
		{
			if (SlotNames[i].ToString().Contains(TEXT("ArcaneCore")))
			{
				CrystalCoreMID = GetMesh()->CreateDynamicMaterialInstance(i);
				break;
			}
		}
		if (LanternGlowLight && GetMesh()->DoesSocketExist(TEXT("lantern_hand")))
		{
			LanternGlowLight->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("lantern_hand"));
			LanternGlowLight->SetRelativeLocation(FVector(0.f, 0.f, 10.f));
		}
	}

	// Sync any already-replicated ActionCue BEFORE initial presentation (Late-Join / relevancy re-entry mid-attack!)
	StartHuskAudio();
	SyncAttackCueFromRep();
	if (State == ELanternHuskState::Attack && ActionCue.StartServerTime >= 0.0)
	{
		StateElapsed = FMath::Max(0.f, float(ServerClock() - ActionCue.StartServerTime));
	}
	ApplyStatePresentation(true);
}

void ALanternHuskMonster::EndPlay(const EEndPlayReason::Type Reason)
{
	ListenForLanternContact(false);
	StopHuskAudio(false);
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(DeathRagdollTimer);
	}
	ReleaseDeathRagdollBudget();
	Super::EndPlay(Reason);
}

double ALanternHuskMonster::ServerClock() const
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

UFatZombieAnimInstance* ALanternHuskMonster::GetLanternAnimInstance() const
{
	return GetMesh() ? Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr;
}

bool ALanternHuskMonster::IsMonsterControlled() const
{
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : FindComponentByClass<UCombatStatusFormula>())
	{
		if (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()) return true;
	}
	return Combat && Combat->IsImmobileReaction();
}

bool ALanternHuskMonster::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = Health;
	OutMaxHealth = MaxHealth;
	OutName = DisplayName;
	return true;
}

float ALanternHuskMonster::GetMonsterStopRange() const
{
	// Keep close enough for LeftAxe (270) / RightHook (240) when orb is on cooldown; pause slightly earlier if orb is ready
	if (ServerClock() >= NextOrbAt && OrbMinRange > 0.f)
	{
		return FMath::Min(LeftAxeTriggerRange - 35.f, 220.f);
	}
	return 215.f;
}

bool ALanternHuskMonster::HasOrbLineOfSight(const APawn* Candidate) const
{
	if (!IsValid(Candidate) || !GetWorld()) return false;
	const FVector Start = GetHeadOrbOrigin();
	const FVector End = Candidate->GetActorLocation() + FVector(0.f, 0.f, 45.f);
	FHitResult Hit;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternHuskOrbLOS), false, this);
	Query.AddIgnoredActor(Candidate);
	return !RangedAttackQuery::LineTraceSingle(GetWorld(), this, Hit, Start, End, ECC_Visibility, Query);
}

bool ALanternHuskMonster::SelectAttackFor(APawn* Candidate, ELanternHuskAttackKind& OutKind) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	const double Now = ServerClock();
	if (Now < NextAnyAttackAt) return false;

	const FVector Delta = Candidate->GetActorLocation() - GetActorLocation();
	const float Dist2D = Delta.Size2D();
	const float AbsDZ = FMath::Abs(Delta.Z);
	if (AbsDZ > 220.f) return false;

	// Proactively smash player IceWalls or VillageDefense barricades blocking our close melee approach (matches Miner standard)
	const bool bIceWallInLeftRange  = (IceWallCombat::BlockingWall(this, Candidate, LeftAxeTriggerRange) != nullptr);
	const bool bIceWallInRightRange = (IceWallCombat::BlockingWall(this, Candidate, RightHookTriggerRange) != nullptr);
	const AVillageDefenseSection* BlockingBarricade = VillageDefenseCombat::Blocking(this, Candidate);
	const float BarricadeDist2D = BlockingBarricade
		? FVector::Dist2D(VillageDefenseCombat::Aim(BlockingBarricade, GetActorLocation()), GetActorLocation())
		: FLT_MAX;
	const bool bBarricadeInLeftRange  = (BlockingBarricade && BarricadeDist2D <= LeftAxeTriggerRange);
	const bool bBarricadeInRightRange = (BlockingBarricade && BarricadeDist2D <= RightHookTriggerRange);

	const bool bCanLeftAxe = (
		((Dist2D <= LeftAxeTriggerRange && AbsDZ <= 155.f) || bIceWallInLeftRange || bBarricadeInLeftRange)
		&& Now >= NextLeftAxeAt);
	const bool bCanRightHook = (
		((Dist2D <= RightHookTriggerRange && AbsDZ <= 150.f) || bIceWallInRightRange || bBarricadeInRightRange)
		&& Now >= NextRightHookAt);
	const bool bCanOrb = (Dist2D >= OrbMinRange && Dist2D <= OrbMaxRange && Now >= NextOrbAt && HasOrbLineOfSight(Candidate));

	// Close melee priority: alternate naturally between wide heavy LeftAxe & snappy horizontal RightHook
	if (bCanLeftAxe && bCanRightHook)
	{
		OutKind = (FMath::FRand() < 0.52f) ? ELanternHuskAttackKind::LeftAxeCleave : ELanternHuskAttackKind::RightHookSlash;
		return true;
	}
	if (bCanLeftAxe)
	{
		OutKind = ELanternHuskAttackKind::LeftAxeCleave;
		return true;
	}
	if (bCanRightHook)
	{
		OutKind = ELanternHuskAttackKind::RightHookSlash;
		return true;
	}
	if (bCanOrb)
	{
		OutKind = ELanternHuskAttackKind::HeadArcaneOrb;
		return true;
	}
	return false;
}

bool ALanternHuskMonster::CanMonsterAttack(APawn* Candidate) const
{
	ELanternHuskAttackKind Dummy = ELanternHuskAttackKind::LeftAxeCleave;
	return SelectAttackFor(Candidate, Dummy);
}

bool ALanternHuskMonster::TryStartMonsterAttack(APawn* Candidate)
{
	if (!HasAuthority()) return false;
	ELanternHuskAttackKind Chosen = ELanternHuskAttackKind::LeftAxeCleave;
	if (!SelectAttackFor(Candidate, Chosen)) return false;

	Target = Candidate;
	ActiveAttackKind = Chosen;
	bOrbLaunched = false;
	bContactSoundSent = false;
	MeleeHitActors.Reset();

	// Commit attack cooldown immediately on start (prevents interrupt-reset abuse!)
	const double Now = ServerClock();
	NextAnyAttackAt = Now + 0.55;
	OnAttackStarted(Chosen, Now);

	// Face target immediately on attack start
	FaceMonsterCombatTarget(Candidate, 0.25f);

	ActionCue.Serial = uint8(ActionCue.Serial + 1);
	ActionCue.AttackKind = uint8(Chosen);
	ActionCue.StartServerTime = Now;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}

	SetState(ELanternHuskState::Attack);
	ForceNetUpdate();
	return true;
}

void ALanternHuskMonster::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
	if (!HasAuthority() || IsMonsterDead() || State == ELanternHuskState::Attack || State == ELanternHuskState::Stagger) return;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = bReturning ? PatrolWalkSpeed : ChaseMoveSpeed;
	}
	if (bReturning)
	{
		SetState(ELanternHuskState::Returning);
	}
	else if (bMoving)
	{
		SetState(ELanternHuskState::Chase);
	}
	else
	{
		SetState(ELanternHuskState::Idle);
	}
}

void ALanternHuskMonster::OnMonsterReachedHome()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	Target.Reset();
	if (Health < MaxHealth)
	{
		Health = MaxHealth;
	}
	SetState(ELanternHuskState::Idle);
}

void ALanternHuskMonster::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	bOrbLaunched = true;
	MeleeHitActors.Reset();
	StaggerDuration = FMath::Max(0.25f, Seconds);
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	SetState(ELanternHuskState::Stagger);
	if (Combat)
	{
		Combat->BeginReaction(StaggerDuration);
	}
	ForceNetUpdate();
}

void ALanternHuskMonster::FinishMonsterHitReaction()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (State == ELanternHuskState::Stagger)
	{
		SetState(Target.IsValid() ? ELanternHuskState::Chase : ELanternHuskState::Idle);
	}
}

void ALanternHuskMonster::CancelMonsterAttack()
{
	if (!HasAuthority() || State != ELanternHuskState::Attack) return;
	bOrbLaunched = true;
	MeleeHitActors.Reset();
	SetState(Target.IsValid() ? ELanternHuskState::Chase : ELanternHuskState::Idle);
}

void ALanternHuskMonster::FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds)
{
	if (!IsValid(Candidate) || IsMonsterDead()) return;
	FVector ToTarget = Candidate->GetActorLocation() - GetActorLocation();
	ToTarget.Z = 0.f;
	if (ToTarget.SizeSquared() < 16.f) return;
	const float DesiredYaw = ToTarget.Rotation().Yaw;
	const FRotator Cur = GetActorRotation();
	const FRotator Next = FMath::RInterpTo(Cur, FRotator(0.f, DesiredYaw, 0.f), DeltaSeconds, 9.5f);
	SetActorRotation(Next);
}

void ALanternHuskMonster::OnAttackStarted(ELanternHuskAttackKind Kind, double Now)
{
	switch (Kind)
	{
	case ELanternHuskAttackKind::LeftAxeCleave:  NextLeftAxeAt   = Now + LeftAxeCooldown; break;
	case ELanternHuskAttackKind::RightHookSlash: NextRightHookAt = Now + RightHookCooldown; break;
	case ELanternHuskAttackKind::HeadArcaneOrb:  NextOrbAt       = Now + OrbCooldown; break;
	default: break;
	}
}

void ALanternHuskMonster::OnAttackEndedOrInterrupted()
{
}

void ALanternHuskMonster::SetState(ELanternHuskState NewState)
{
	if (State == NewState) return;
	const ELanternHuskState OldState = State;
	State = NewState;
	StateElapsed = 0.f;
	if (OldState == ELanternHuskState::Attack)
	{
		OnAttackEndedOrInterrupted();
	}
	ApplyStatePresentation(false);
}

bool ALanternHuskMonster::GetLocalViewerLocation(FVector& OutLocation) const
{
	const UWorld* World = GetWorld();
	if (!World || GetNetMode() == NM_DedicatedServer) return false;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		if (!PC || !PC->IsLocalController()) continue;
		if (const APawn* ViewerPawn = PC->GetPawn())
		{
			OutLocation = ViewerPawn->GetActorLocation();
			return true;
		}
		if (PC->PlayerCameraManager)
		{
			OutLocation = PC->PlayerCameraManager->GetCameraLocation();
			return true;
		}
	}
	return false;
}

bool ALanternHuskMonster::SyncAttackCueFromRep()
{
	// The byte serial can wrap while a proxy is irrelevant. The audio cue
	// also keys on the server stamp, so the pose must use the same identity.
	if (ActionCue.StartServerTime<0. ||
		(ActionCue.Serial == LastHandledCueSerial && ActionCue.StartServerTime == LastHandledCueStart))
	{
		return false;
	}
	LastHandledCueSerial = ActionCue.Serial;
	LastHandledCueStart = ActionCue.StartServerTime;
	ActiveAttackKind = static_cast<ELanternHuskAttackKind>(
		FMath::Clamp<uint8>(ActionCue.AttackKind, 0, uint8(ELanternHuskAttackKind::CandleBurstDoubleThrust)));
	return true;
}

void ALanternHuskMonster::OnRep_State()
{
	// Sync ActionCue first so same-bunch (State + ActionCue) replication NEVER flashes the prior/default attack clip!
	SyncAttackCueFromRep();
	if (State == ELanternHuskState::Attack && ActionCue.StartServerTime >= 0.0)
	{
		StateElapsed = FMath::Max(0.f, float(ServerClock() - ActionCue.StartServerTime));
	}
	else
	{
		StateElapsed = 0.f;
	}
	ApplyStatePresentation(State == ELanternHuskState::Attack);
}

void ALanternHuskMonster::OnRep_ActionCue()
{
	if (!SyncAttackCueFromRep()) return;
	if (State == ELanternHuskState::Attack)
	{
		StateElapsed = FMath::Max(0.f, float(ServerClock() - ActionCue.StartServerTime));
		ApplyStatePresentation(true);
	}
}

float ALanternHuskMonster::GetDurationFor(ELanternHuskAttackKind Kind) const
{
	if (const UAnimSequence* Clip = GetClipFor(Kind))
	{
		const float Len = Clip->GetPlayLength();
		if (Len > 0.1f) return Len;
	}
	switch (Kind)
	{
	case ELanternHuskAttackKind::LeftAxeCleave:           return 1.55f;
	case ELanternHuskAttackKind::RightHookSlash:          return 1.25f;
	case ELanternHuskAttackKind::HeadArcaneOrb:           return 1.50f;
	case ELanternHuskAttackKind::CandleChargeThrustC3:    return 2.25f;
	case ELanternHuskAttackKind::CandleChargeThrustC4:    return 2.25f;
	case ELanternHuskAttackKind::CandleBurstDoubleThrust: return 2.25f;
	}
	return 1.40f;
}

UAnimSequence* ALanternHuskMonster::GetClipFor(ELanternHuskAttackKind Kind) const
{
	switch (Kind)
	{
	case ELanternHuskAttackKind::LeftAxeCleave:  return AttackLeftAxeClip;
	case ELanternHuskAttackKind::RightHookSlash: return AttackRightHookClip;
	case ELanternHuskAttackKind::HeadArcaneOrb:  return AttackArcaneOrbClip;
	default: break;
	}
	return AttackLeftAxeClip;
}

void ALanternHuskMonster::ApplyStatePresentation(bool bForce)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	EnsureAssetsLoaded();
	UFatZombieAnimInstance* Anim = GetLanternAnimInstance();
	if (!Anim) return;

	switch (State)
	{
	case ELanternHuskState::Idle:
		if (IdleClip && (bForce || Anim->ActiveClip != IdleClip))
		{
			Anim->TransitionTo(IdleClip, true, false, 0.22f);
		}
		break;

	case ELanternHuskState::Chase:
	case ELanternHuskState::Returning:
		UpdateLocomotionPresentation(0.f);
		break;

	case ELanternHuskState::Attack:
	{
		UAnimSequence* AtkClip = GetClipFor(ActiveAttackKind);
		if (AtkClip)
		{
			FMonsterClipTransition Tr;
			Tr.StartTime = FMath::Clamp(StateElapsed, 0.f, FMath::Max(0.f, AtkClip->GetPlayLength() - 0.02f));
			Anim->TransitionTo(AtkClip, false, true, 0.12f, Tr);
			Anim->SetCombatTime(StateElapsed);
		}
		break;
	}

	case ELanternHuskState::Stagger:
		if (HitClip)
		{
			Anim->TransitionTo(HitClip, false, false, 0.08f);
		}
		break;

	case ELanternHuskState::Dead:
		StartDeathPresentation();
		break;
	}
}

void ALanternHuskMonster::UpdateLocomotionPresentation(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	UFatZombieAnimInstance* Anim = GetLanternAnimInstance();
	if (!Anim) return;

	const float RawSpeed2D = GetVelocity().Size2D();
	SmoothedSpeed2D = (DeltaSeconds > 0.f)
		? FMath::FInterpTo(SmoothedSpeed2D, RawSpeed2D, DeltaSeconds, 12.f)
		: RawSpeed2D;

	if (SmoothedSpeed2D < 20.f)
	{
		if (IdleClip && Anim->ActiveClip != IdleClip)
		{
			Anim->TransitionTo(IdleClip, true, false, 0.22f);
		}
		Anim->SetLocomotionRate(1.f);
		return;
	}

	const bool bUseChase = (State == ELanternHuskState::Chase && SmoothedSpeed2D >= WalkToChaseThresholdCM && ChaseClip != nullptr);
	UAnimSequence* Desired = bUseChase ? ChaseClip.Get() : (WalkClip ? WalkClip.Get() : ChaseClip.Get());
	const float RefSpeed = bUseChase ? SourceChaseSpeedCMPerSec : SourceWalkSpeedCMPerSec;
	const float PlayRate = FMath::Clamp(SmoothedSpeed2D / FMath::Max(1.f, RefSpeed), 0.45f, 1.75f);

	if (Desired && Anim->ActiveClip != Desired)
	{
		FMonsterClipTransition Tr;
		Tr.InitialPlayRate = PlayRate;
		Tr.bContinueOutgoingLoop = true;
		Anim->TransitionTo(Desired, true, false, 0.18f, Tr);
	}
	Anim->SetLocomotionRate(PlayRate);
}

void ALanternHuskMonster::UpdateLanternGlowVisuals(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	if (State == ELanternHuskState::Dead)
	{
		if (CrystalCoreMID && FMath::Abs(LastAppliedCoreBoost - 0.12f) > 0.01f)
		{
			LastAppliedCoreBoost = 0.12f;
			CrystalCoreMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 0.12f);
		}
		if (LanternGlowLight && LanternGlowLight->IsVisible())
		{
			LastAppliedLanternIntensity = 0.f;
			LanternGlowLight->SetIntensity(0.f);
			LanternGlowLight->SetVisibility(false);
		}
		return;
	}

	// Distance-gate MID & light updates using local multiplayer camera/pawn (zero RenderThread churn beyond 32 m!)
	FVector ViewerLoc = FVector::ZeroVector;
	const bool bHasViewer = GetLocalViewerLocation(ViewerLoc);
	const bool bWithinGlowDist = bHasViewer && (FVector::DistSquared(ViewerLoc, GetActorLocation()) <= FMath::Square(3200.f));
	if (!bWithinGlowDist)
	{
		if (LanternGlowLight && LanternGlowLight->IsVisible())
		{
			LanternGlowLight->SetVisibility(false);
		}
		return;
	}
	if (LanternGlowLight && !LanternGlowLight->IsVisible())
	{
		LanternGlowLight->SetVisibility(true);
	}

	GlowPulseClock += DeltaSeconds;
	const bool bChargingOrb = (State == ELanternHuskState::Attack && ActiveAttackKind == ELanternHuskAttackKind::HeadArcaneOrb);
	GlowUpdateAccumulator += DeltaSeconds;
	if (!bChargingOrb && GlowUpdateAccumulator < 0.075f)
	{
		return;
	}
	GlowUpdateAccumulator = 0.f;

	float Boost = 1.05f + 0.18f * FMath::Sin(GlowPulseClock * 2.8f);
	float LightIntensity = 0.70f + 0.14f * FMath::Sin(GlowPulseClock * 2.8f);

	// Crisp arcane-cyan surge while charging Attack 3 (HeadArcaneOrb) without clipping crystal facets to white
	if (bChargingOrb)
	{
		if (StateElapsed <= OrbLaunchTime)
		{
			const float ChargeAlpha = FMath::Clamp(StateElapsed / FMath::Max(0.1f, OrbLaunchTime), 0.f, 1.f);
			const float Surge = ChargeAlpha * ChargeAlpha;
			Boost = FMath::Lerp(1.15f, 3.8f, Surge);
			LightIntensity = FMath::Lerp(0.80f, 2.6f, Surge);
		}
		else
		{
			const float CoolAlpha = FMath::Clamp((StateElapsed - OrbLaunchTime) / 0.45f, 0.f, 1.f);
			Boost = FMath::Lerp(2.8f, 1.05f, CoolAlpha);
			LightIntensity = FMath::Lerp(1.8f, 0.70f, CoolAlpha);
		}
	}

	if (CrystalCoreMID && FMath::Abs(LastAppliedCoreBoost - Boost) > 0.01f)
	{
		LastAppliedCoreBoost = Boost;
		CrystalCoreMID->SetScalarParameterValue(TEXT("EmissiveBoost"), Boost);
	}
	if (LanternGlowLight && FMath::Abs(LastAppliedLanternIntensity - LightIntensity) > 0.01f)
	{
		LastAppliedLanternIntensity = LightIntensity;
		LanternGlowLight->SetIntensity(LightIntensity);
	}
}

bool ALanternHuskMonster::UseCorpsePresentation()
{
	if (bCorpseVisualPrepared || GetNetMode() == NM_DedicatedServer || !GetMesh() || !CorpseVisualMesh)
	{
		return false;
	}
	bCorpseVisualPrepared = true;
	bWantsClothSimulation = false;

	USkeletalMeshComponent* CharacterMesh = GetMesh();
	FPoseSnapshot CapturedPose;
	MonsterRagdollPhysics::CapturePose(CharacterMesh, CapturedPose);
	const FTransform World = CharacterMesh->GetComponentTransform();
	CharacterMesh->ClothBlendWeight = 0.f;
	if (!CharacterMesh->IsClothingSimulationSuspended())
	{
		CharacterMesh->SuspendClothingSimulation();
	}
	CharacterMesh->SetForcedLOD(1);
	CharacterMesh->SetSkeletalMesh(CorpseVisualMesh, false);
	CharacterMesh->SetWorldTransform(World, false, nullptr, ETeleportType::TeleportPhysics);
	CharacterMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipSimulatingBones;
	CharacterMesh->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
	CharacterMesh->bPauseAnims = false;
	if (CapturedPose.bIsValid)
	{
		if (UFatZombieAnimInstance* CorpseAnim = GetLanternAnimInstance())
		{
			CorpseAnim->HoldSnapshot(CapturedPose);
		}
		MonsterRagdollPhysics::ForceEvaluatePose(CharacterMesh);
	}
	// Rebind ArcaneCore MID on swapped corpse mesh so dimmed post-death crystal state applies cleanly
	CrystalCoreMID = nullptr;
	LastAppliedCoreBoost = -1.f;
	const TArray<FName> SlotNames = CharacterMesh->GetMaterialSlotNames();
	for (int32 i = 0; i < SlotNames.Num(); ++i)
	{
		if (SlotNames[i].ToString().Contains(TEXT("ArcaneCore")))
		{
			CrystalCoreMID = CharacterMesh->CreateDynamicMaterialInstance(i);
			break;
		}
	}
	return true;
}

void ALanternHuskMonster::UpdateClothSimulation(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || !GetMesh()) return;

	// Death owns the skeleton-driven CorpseFollow mesh; live cloth must never resume on corpses.
	if (IsMonsterDead() || bCorpseVisualPrepared)
	{
		bWantsClothSimulation = false;
		GetMesh()->ClothBlendWeight = 0.f;
		if (!GetMesh()->IsClothingSimulationSuspended()) GetMesh()->SuspendClothingSimulation();
		return;
	}

	// Frozen / Petrified: freeze Chaos Cloth in place so statues never flutter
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

	// Distance hysteresis (2000 cm resume / 2400 cm suspend) using local multiplayer viewer
	FVector ViewerLoc = FVector::ZeroVector;
	if (!GetLocalViewerLocation(ViewerLoc))
	{
		bWantsClothSimulation = false;
	}
	else
	{
		const double DistanceSquared = FVector::DistSquared(ViewerLoc, GetMesh()->GetComponentLocation());
		if (DistanceSquared <= FMath::Square(2000.f)) bWantsClothSimulation = true;
		else if (DistanceSquared >= FMath::Square(2400.f)) bWantsClothSimulation = false;
	}

	if (ClothResumeCooldown > 0.f)
	{
		ClothResumeCooldown = FMath::Max(0.f, ClothResumeCooldown - DeltaSeconds);
	}

	// Enforce LOD0 + disable URO frame-skipping while Chaos Cloth is active (per moving-npc-skirt-cloth-and-hem-envelope.md!):
	// URO frame-skipping teleports leg capsules 10-15 cm in a single step straight through cloth during sprints & melee attacks!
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

	// Runtime divergence safety guard: a normal 2.12 m LanternHusk has Bounds.BoxExtent ~ (60, 60, 112) cm.
	// If Chaos Cloth ever shoots a spike, instantly reset cleanly to skinned pose and cool down.
	const FVector Extent = GetMesh()->Bounds.BoxExtent;
	if (GetMesh()->ClothBlendWeight > 0.01f &&
		(!FMath::IsFinite(Extent.Z) || !FMath::IsFinite(Extent.X) || !FMath::IsFinite(Extent.Y) ||
		 Extent.Z > 235.f || Extent.X > 235.f || Extent.Y > 235.f))
	{
		UE_LOG(LogTemp, Warning, TEXT("LANTERNHUSK_CLOTH_GUARD reset %s abnormal bounds=(%.1f,%.1f,%.1f) lod=%d"),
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
		if (!bAllowClothNow && GetMesh()->ClothBlendWeight <= 0.f && !GetMesh()->IsClothingSimulationSuspended())
		{
			GetMesh()->SuspendClothingSimulation();
		}
	}
}

FVector ALanternHuskMonster::GetHeadOrbOrigin() const
{
	if (GetNetMode() != NM_DedicatedServer && GetMesh() && GetMesh()->DoesSocketExist(TEXT("lantern_hand")))
	{
		return GetMesh()->GetSocketLocation(TEXT("lantern_hand")) + GetActorForwardVector() * 18.f;
	}
	return GetActorLocation() + GetActorForwardVector() * 26.f + FVector(0.f, 0.f, 82.f);
}

void ALanternHuskMonster::EvaluateMeleeArc(float HitRange, float HalfArcDeg, float DamageMultiplier, float KnockbackSpeed)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	const FVector Origin = GetActorLocation();
	const FVector Forward2D = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const float CosLimit = FMath::Cos(FMath::DegreesToRadians(HalfArcDeg));
	const float RawDmg = FMath::Max(0.f, PhysicalAttack * DamageMultiplier);

	// 1. Intercept player IceWall blocking our swing (Miner-standard IceWallCombat contract)
	APawn* PrimaryTarget = Target.Get();
	if (AFPSIceWall* Wall = IceWallCombat::BlockingWall(this, PrimaryTarget, HitRange, 0.38f))
	{
		if (!MeleeHitActors.Contains(Wall))
		{
			MeleeHitActors.Add(Wall);
			IceWallCombat::ApplyMelee(this, PrimaryTarget, HitRange, RawDmg * 1.25f, 0.38f);
		}
	}

	// 2. Intercept VillageDefense barricade blocking direct contact
	if (IsValid(PrimaryTarget))
	{
		if (AVillageDefenseSection* Barricade = VillageDefenseCombat::Blocking(this, PrimaryTarget))
		{
			const FVector Aim = VillageDefenseCombat::Aim(Barricade, Origin);
			if (!MeleeHitActors.Contains(Barricade) && FVector::Dist2D(Aim, Origin) <= HitRange)
			{
				MeleeHitActors.Add(Barricade);
				const FVector Dir2D = (Aim - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, Forward2D);
				FHitResult Hit(Barricade, Cast<UPrimitiveComponent>(Barricade->GetRootComponent()), Aim, -Dir2D);
				Hit.TraceStart = Origin + FVector(0.f, 0.f, 65.f);
				Hit.TraceEnd = Aim;
				UGameplayStatics::ApplyPointDamage(Barricade, RawDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
				if (State != ELanternHuskState::Attack || IsMonsterDead()) return;
			}
		}
	}

	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, Origin, HitRange + 40.f, Candidates);
	FCollisionQueryParams OccQuery(SCENE_QUERY_STAT(LanternHuskMeleeOcc), false, this);

	for (APawn* Victim : Candidates)
	{
		if (!IsValid(Victim) || MeleeHitActors.Contains(Victim)) continue;
		const FVector ToVictim = Victim->GetActorLocation() - Origin;
		if (FMath::Abs(ToVictim.Z) > 155.f) continue;

		const float Dist2D = ToVictim.Size2D();
		if (Dist2D > HitRange) continue;

		const FVector Dir2D = ToVictim.GetSafeNormal2D(UE_SMALL_NUMBER, Forward2D);
		if (Dist2D > 65.f && FVector::DotProduct(Forward2D, Dir2D) < CosLimit) continue;

		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(World, Origin + FVector(0.f, 0.f, 70.f), Victim->GetActorLocation() + FVector(0.f, 0.f, 45.f), OccQuery, BlockHit, this))
		{
			continue;
		}

		MeleeHitActors.Add(Victim);

		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector ContactPt = Victim->GetActorLocation() + FVector(0.f, 0.f, 40.f) - Dir2D * 18.f;
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -Dir2D);
		Hit.TraceStart = Origin + FVector(0.f, 0.f, 70.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, RawDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		// Note: ApplyPointDamage can synchronously trigger player parry -> InterruptMonsterAttack!
		if (State != ELanternHuskState::Attack || IsMonsterDead()) return;

		if (Vitals ? Vitals->Health < HealthBefore : Applied > 0.f)
		{
			SoundMeleeContact(ContactPt, ActiveAttackKind == ELanternHuskAttackKind::LeftAxeCleave);
		}
		const bool bConnected = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (IsValid(Victim) && bConnected && KnockbackSpeed > 1.f)
		{
			if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
			{
				VictimChar->LaunchCharacter(Dir2D * KnockbackSpeed + FVector(0.f, 0.f, 95.f), false, false);
			}
		}
	}
}

void ALanternHuskMonster::LaunchHeadArcaneOrb()
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || bOrbLaunched) return;
	bOrbLaunched = true;

	const FVector Origin = GetHeadOrbOrigin();
	FVector AimDir = GetActorForwardVector();
	if (Target.IsValid())
	{
		const FVector TargetChest = Target->GetActorLocation() + FVector(0.f, 0.f, 42.f);
		const float Dist = FVector::Dist(Origin, TargetChest);
		const float LeadSec = FMath::Clamp(Dist / FMath::Max(300.f, OrbSpeed), 0.f, 0.35f);
		const FVector Predicted = TargetChest + Target->GetVelocity() * (LeadSec * 0.45f);
		AimDir = (Predicted - Origin).GetSafeNormal(UE_SMALL_NUMBER, AimDir);
	}

	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.Instigator = this;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (ALanternHuskArcaneOrb* Orb = World->SpawnActor<ALanternHuskArcaneOrb>(ALanternHuskArcaneOrb::StaticClass(), Origin, AimDir.Rotation(), Params))
	{
		Orb->Launch(this, AimDir, OrbSpeed, MagicAttack * OrbDamageMultiplier, OrbSlowSeconds, OrbSlowPercent);
	}
}

void ALanternHuskMonster::StepActiveAttack(float PrevTime, float CurTime, float DeltaSeconds)
{
	const uint8 StrikeSerial=ActionCue.Serial;
	// Smooth target tracking during windup only; lock commitment during active strike so player can sidestep!
	const float TrackUntil =
		(ActiveAttackKind == ELanternHuskAttackKind::LeftAxeCleave)  ? 0.46f :
		(ActiveAttackKind == ELanternHuskAttackKind::RightHookSlash) ? 0.30f :
		(OrbLaunchTime - 0.04f);

	if (HasAuthority() && CurTime <= TrackUntil && Target.IsValid())
	{
		FaceMonsterCombatTarget(Target.Get(), DeltaSeconds);
	}

	if (HasAuthority())
	{
		switch (ActiveAttackKind)
		{
		case ELanternHuskAttackKind::LeftAxeCleave:
			MonsterMeleeSpacing::Beat(this, Target.Get(), PrevTime, CurTime, LeftAxeHitStart, MonsterMeleeSpacing::EStep::Weapon, 0.f, LeftAxeHitRange-28.f);
			if (CurTime >= LeftAxeHitStart && PrevTime <= LeftAxeHitEnd)
			{
				EvaluateMeleeArc(LeftAxeHitRange, LeftAxeHalfArcDeg, LeftAxeDamageMultiplier, 360.f);
			}
			break;

		case ELanternHuskAttackKind::RightHookSlash:
			MonsterMeleeSpacing::Beat(this, Target.Get(), PrevTime, CurTime, RightHookHitStart, MonsterMeleeSpacing::EStep::Claw, 0.f, RightHookHitRange-28.f);
			if (CurTime >= RightHookHitStart && PrevTime <= RightHookHitEnd)
			{
				EvaluateMeleeArc(RightHookHitRange, RightHookHalfArcDeg, RightHookDamageMultiplier, 220.f);
			}
			break;

		case ELanternHuskAttackKind::HeadArcaneOrb:
			if (!bOrbLaunched && CurTime >= OrbLaunchTime)
			{
				LaunchHeadArcaneOrb();
			}
			break;

		default:
			break;
		}
	}

	// A parry can enter Stagger inside the last damage callback. Do not
	// feed the old strike clock into that pose or replace it with Chase.
	if (State!=ELanternHuskState::Attack || ActionCue.Serial!=StrikeSerial || IsMonsterDead()) return;
	if (UFatZombieAnimInstance* Anim = GetLanternAnimInstance())
	{
		Anim->SetCombatTime(CurTime);
	}

	if (HasAuthority() && CurTime >= GetDurationFor(ActiveAttackKind))
	{
		SetState(Target.IsValid() ? ELanternHuskState::Chase : ELanternHuskState::Idle);
	}
}

void ALanternHuskMonster::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (IsMonsterDead())
	{
		if (GetNetMode() != NM_DedicatedServer && !bDeathCorpseFrozen && GetMesh())
		{
			if (!bDeathRagdollActive && !GetMesh()->IsSimulatingPhysics())
			{
				// Keep pre-ragdoll death stagger animation grounded on slopes/steps!
				UpdatePreRagdollDeathGrounding(DeltaSeconds);
			}
			else if (bDeathRagdollActive && GetMesh()->IsSimulatingPhysics())
			{
				// Powered Ragdoll V3: live death-clip motor tracking + staged decay + ground impact cut (0.00ms once frozen!)
				MonsterRagdollPhysics::AdvancePoweredDeathAnim(GetMesh(), DeathMuscleDecay, DeltaSeconds);
				MonsterRagdollPhysics::LimitHandoffSpeed(GetMesh(), DeathRagdollHandoff, DeltaSeconds);
				if (DeathMuscleDecay.bEnabled)
				{
					const bool bTorsoOnFloor = MonsterRagdollPhysics::IsTorsoGroundedForDecay(GetMesh(), TEXT("pelvis"), DeathMuscleDecay, 34.f);
					MonsterRagdollPhysics::UpdateMuscleDecay(GetMesh(), DeathMuscleDecay, DeltaSeconds, bTorsoOnFloor);
				}
			}
		}
		UpdateClothSimulation(DeltaSeconds);
		UpdateLanternGlowVisuals(DeltaSeconds);
		return;
	}

	const bool bFrozen = IsMonsterControlled();
	if (bFrozen)
	{
		UpdateHuskAudio(true);
		if (State == ELanternHuskState::Attack)
		{
			OnAttackEndedOrInterrupted();
		}
		if (UFatZombieAnimInstance* Anim = GetLanternAnimInstance())
		{
			Anim->SetLocomotionRate(0.f);
		}
		UpdateClothSimulation(DeltaSeconds);
		UpdateLanternGlowVisuals(DeltaSeconds);
		return;
	}

	const float PrevTime = StateElapsed;
	StateElapsed += DeltaSeconds;

	switch (State)
	{
	case ELanternHuskState::Idle:
	case ELanternHuskState::Chase:
	case ELanternHuskState::Returning:
		UpdateLocomotionPresentation(DeltaSeconds);
		break;

	case ELanternHuskState::Attack:
		StepActiveAttack(PrevTime, StateElapsed, DeltaSeconds);
		break;

	case ELanternHuskState::Stagger:
		if (HasAuthority() && StateElapsed >= StaggerDuration)
		{
			FinishMonsterHitReaction();
		}
		break;

	case ELanternHuskState::Dead:
		break;
	}

	UpdateHuskAudio(false);
	UpdateClothSimulation(DeltaSeconds);
	UpdateLanternGlowVisuals(DeltaSeconds);
}

float ALanternHuskMonster::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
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

	// Capture incoming hit direction & struck bone for Miner-Standard Scheme C V2 directional & hit-zone ragdoll momentum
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
		if (Applied > 0.f && !IsMonsterDead()) SoundHuskHurt();
	}
	else
	{
		// Compute & replicate Miner-Standard death push direction & 1-byte hit zone BEFORE SetState(Dead)
		const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
		const FVector Hit2D = IncomingHitDirection.GetSafeNormal2D();
		const FVector BlendDir = (!Hit2D.IsNearlyZero() && FVector::DotProduct(BackDir, Hit2D) > -0.2f)
			? (BackDir * 0.72f + Hit2D * 0.28f).GetSafeNormal2D() : BackDir;
		ReplicatedDeathPushDir = BlendDir.IsNearlyZero() ? BackDir : BlendDir;
		ReplicatedDeathHitZone = static_cast<uint8>(MonsterRagdollPhysics::ClassifyHitZone(IncomingHitBone));

		bOrbLaunched = true;
		MeleeHitActors.Reset();
		Target.Reset();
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
		SetState(ELanternHuskState::Dead);
		SetLifeSpan(CorpseSeconds);
		ForceNetUpdate();

		ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), EventInstigator, this);
		ColdSteelSkills::AwardKillByOwner(GetGameInstance(), EventInstigator, this, ExperienceReward);
	}

	return Applied;
}

void ALanternHuskMonster::ReleaseWeaponsOnDeath(const FVector& HandoffLinearVelocity)
{
	(void)HandoffLinearVelocity;
}

void ALanternHuskMonster::ReleaseDeathRagdollBudget()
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

int32 ALanternHuskMonster::SimulatedBodyCount() const
{
	if (!bDeathRagdollActive || bDeathCorpseFrozen || !GetMesh() || !GetMesh()->IsSimulatingPhysics())
	{
		return 0;
	}
	const UPhysicsAsset* PA = GetMesh()->GetPhysicsAsset();
	return PA ? PA->SkeletalBodySetups.Num() : 18;
}

bool ALanternHuskMonster::CanReleaseCorpseBudget() const
{
	if (!bDeathRagdollActive || bDeathCorpseFrozen || !GetMesh()) return false;
	FHitResult SupportHit;
	return MonsterRagdollPhysics::FindSupport(GetMesh(), SupportHit)
		&& MonsterRagdollPhysics::IsSettled(GetMesh(), 12.f, 0.35f);
}

void ALanternHuskMonster::FreezeForBudget()
{
	if (CanReleaseCorpseBudget())
	{
		DeathFreezeRetryCount = 99;
		FreezeDeathRagdoll();
	}
}

void ALanternHuskMonster::ComputeDeathMomentum(FVector& OutExtraLinear, FVector& OutAngular) const
{
	const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
	FVector PushDir = FVector(ReplicatedDeathPushDir).GetSafeNormal2D();
	if (PushDir.IsNearlyZero())
	{
		const FVector Hit2D = IncomingHitDirection.GetSafeNormal2D();
		PushDir = !Hit2D.IsNearlyZero() ? (BackDir * 0.72f + Hit2D * 0.28f).GetSafeNormal2D() : BackDir;
	}
	if (PushDir.IsNearlyZero()) PushDir = BackDir;

	// Wall-clearance scale: prevent blasting corpses into solid walls right behind the construct.
	float WallScale = 1.f;
	if (UWorld* World = GetWorld())
	{
		FHitResult WallHit;
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternHuskDeathWallGuard), false, this);
		const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 75.f);
		if (World->LineTraceSingleByObjectType(WallHit, Start, Start + PushDir * 120.f, Objects, Query))
		{
			WallScale = FMath::Clamp((WallHit.Distance - 30.f) / 90.f, 0.15f, 1.f);
		}
	}

	OutExtraLinear = PushDir * (FMath::Clamp(RagdollImpulseSpeed, 0.f, 300.f) * WallScale);
	OutAngular = FVector::CrossProduct(FVector::UpVector, PushDir) * (1.10f * WallScale);
}

bool ALanternHuskMonster::TraceWalkableDeathFloor(const FVector& Origin, float TraceUp, float TraceDown, FHitResult& OutHit) const
{
	UWorld* World = GetWorld();
	if (!World) return false;
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternHuskWalkableDeathFloor), false, this);
	TArray<FHitResult> Hits;
	const FVector Start = Origin + FVector(0.f, 0.f, TraceUp);
	const FVector End = Origin - FVector(0.f, 0.f, TraceDown);
	if (!World->LineTraceMultiByObjectType(Hits, Start, End, Objects, Query))
	{
		return false;
	}
	const double MaxAcceptableZ = Origin.Z + 32.0;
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

bool ALanternHuskMonster::ComputeLowestDeathSurfaceZ(double& OutLowestSurfaceZ) const
{
	const USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh || !BodyMesh->GetSkeletalMeshAsset()) return false;
	struct FBoneClearance { const TCHAR* Name; float RadiusCm; };
	static const FBoneClearance CheckBones[] = {
		{TEXT("ball_l"),   3.2f},
		{TEXT("ball_r"),   3.2f},
		{TEXT("foot_l"),   5.0f},
		{TEXT("foot_r"),   5.0f},
		{TEXT("calf_l"),   6.2f},
		{TEXT("calf_r"),   6.2f},
		{TEXT("pelvis"),  11.5f},
		{TEXT("spine_02"),11.5f},
		{TEXT("spine_05"),12.5f},
		{TEXT("head"),    15.0f},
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

float ALanternHuskMonster::UpdatePreRagdollDeathGrounding(float DeltaSeconds)
{
	USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh || !GetWorld() || BodyMesh->IsSimulatingPhysics() || DeltaSeconds <= 0.f) return 0.f;
	const FVector PelvisLoc = BodyMesh->GetBoneIndex(TEXT("pelvis")) != INDEX_NONE
		? BodyMesh->GetBoneLocation(TEXT("pelvis"))
		: GetActorLocation();
	FHitResult FloorHit;
	if (!TraceWalkableDeathFloor(PelvisLoc, 52.f, 280.f, FloorHit)) return 0.f;

	double LowestSurfaceZ = 0.0;
	if (!ComputeLowestDeathSurfaceZ(LowestSurfaceZ)) return 0.f;

	const float Gap = static_cast<float>(LowestSurfaceZ - FloorHit.ImpactPoint.Z);
	float ShiftZ = 0.f;
	if (Gap > 1.2f)
	{
		const float Gravity = FMath::Abs(GetWorld()->GetGravityZ());
		DeathFallVelocityZ = FMath::Min(DeathFallVelocityZ + Gravity * DeltaSeconds, 1200.f);
		const float MaxDrop = FMath::Max(Gap > 16.f ? 0.f : 140.f * DeltaSeconds,
			DeathFallVelocityZ * DeltaSeconds + 0.5f * Gravity * DeltaSeconds * DeltaSeconds);
		ShiftZ = -FMath::Min(Gap, MaxDrop);
	}
	else
	{
		DeathFallVelocityZ = 0.f;
		if (Gap < -2.0f && Gap > -48.f)
		{
			ShiftZ = FMath::Min((-Gap) - 0.5f, 180.f * DeltaSeconds);
		}
	}

	if (FMath::Abs(ShiftZ) > 0.05f)
	{
		BodyMesh->AddWorldOffset(FVector(0.f, 0.f, ShiftZ), false, nullptr, ETeleportType::TeleportPhysics);
		BodyMesh->RefreshBoneTransforms();
	}
	return ShiftZ;
}

void ALanternHuskMonster::StartDeathPresentation()
{
	if (bDeathPresentationStarted) return;
	bDeathPresentationStarted = true;
	StopHuskAudio(true);
	DeathFallVelocityZ = 0.f;
	DeathFreezeRetryCount = 0;

	if (LanternGlowLight)
	{
		LanternGlowLight->SetIntensity(0.f);
		LanternGlowLight->SetVisibility(false);
	}

	// Dedicated server runs ZERO corpse physics/animation/weapons
	if (GetNetMode() == NM_DedicatedServer)
	{
		SetActorTickEnabled(false);
		return;
	}

	UseCorpsePresentation();
	if (USkeletalMeshComponent* BodyMesh = GetMesh())
	{
		BodyMesh->SetSimulatePhysics(false);
		BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (UFatZombieAnimInstance* CorpseAnim = GetLanternAnimInstance())
	{
		if (DeathClip)
		{
			CorpseAnim->TransitionTo(DeathClip, false, false, 0.08f);
		}
	}

	if (!bDeathRagdoll || !GetWorld())
	{
		ReleaseWeaponsOnDeath(FVector::ZeroVector);
		return;
	}

	// Airborne kill guard: if killed >14 cm above walkable floor, engage Scheme C V2 ragdoll IMMEDIATELY!
	bool bImmediateAirborneRagdoll = false;
	if (const UCapsuleComponent* Cap = GetCapsuleComponent())
	{
		const float CapBottomZ = GetActorLocation().Z - Cap->GetScaledCapsuleHalfHeight();
		FHitResult FloorHit;
		const bool bFoundFloor = TraceWalkableDeathFloor(GetActorLocation(), 40.f, 260.f, FloorHit);
		if (!bFoundFloor || (CapBottomZ - FloorHit.ImpactPoint.Z) > 14.f)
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
	// Back-wall guard: if back is right up against a wall, hand off earlier so body slumps naturally against it!
	{
		FHitResult BackHit;
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternHuskDeathBackWall), false, this);
		const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 75.f);
		const FVector BackDir = (-GetActorForwardVector()).GetSafeNormal2D();
		if (GetWorld()->LineTraceSingleByObjectType(BackHit, Start, Start + BackDir * 105.f, Objects, Query))
		{
			HandoffFrac = FMath::Lerp(0.24f, HandoffFrac, FMath::Clamp((BackHit.Distance - 25.f) / 80.f, 0.f, 1.f));
		}
	}

	ActiveDeathHandoffTime = DeathClip ? (DeathClip->GetPlayLength() * HandoffFrac) : 0.f;
	if (ActiveDeathHandoffTime > 0.01f)
	{
		GetWorld()->GetTimerManager().SetTimer(DeathRagdollTimer, this, &ALanternHuskMonster::StartDeathRagdoll, ActiveDeathHandoffTime, false);
	}
	else
	{
		StartDeathRagdoll();
	}
}

void ALanternHuskMonster::StartDeathRagdoll()
{
	if (State != ELanternHuskState::Dead || bDeathRagdollActive || GetNetMode() == NM_DedicatedServer) return;
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(DeathRagdollTimer);
	}

	USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh) return;
	const UPhysicsAsset* Physics = BodyMesh->GetPhysicsAsset();
	if (!Physics || Physics->FindBodyIndex(TEXT("pelvis")) == INDEX_NONE || Physics->ConstraintSetup.IsEmpty())
	{
		ReleaseWeaponsOnDeath(FVector::ZeroVector);
		UE_LOG(LogTemp, Error, TEXT("LANTERNHUSK_RAGDOLL_ASSET_MISSING %s: run PrepareLanternHuskPhysics"), *GetName());
		return;
	}

	// Acquire bounded corpse ragdoll budget (gracefully continues grounded DeathClip animation if budget is full!)
	if (UWorld* World = GetWorld())
	{
		if (UHumanoidRagdollBudget* Budget = World->GetSubsystem<UHumanoidRagdollBudget>())
		{
			if (!Budget->Acquire(this, Physics->SkeletalBodySetups.Num(), /*bCorpse=*/true))
			{
				ReleaseWeaponsOnDeath(FVector::ZeroVector);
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
		if (UFatZombieAnimInstance* CorpseAnim = GetLanternAnimInstance())
		{
			CorpseAnim->HoldClipAtTime(HandoffTime);
			MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
		}
	}
	BodyMesh->RefreshBoneTransforms();

	// Safe walkable-floor clearance guard (prevents underground start on uphill slopes & hovering on downhill slopes)
	const FVector PelvisLoc = BodyMesh->GetBoneLocation(TEXT("pelvis"));
	FHitResult FloorHit;
	double LowestSurfaceZ = 0.0;
	if (TraceWalkableDeathFloor(PelvisLoc, 52.f, 240.f, FloorHit) && ComputeLowestDeathSurfaceZ(LowestSurfaceZ))
	{
		const double Gap = LowestSurfaceZ - FloorHit.ImpactPoint.Z;
		if (Gap < 1.5 && Gap > -90.0)
		{
			const float LiftZ = static_cast<float>(FMath::Clamp(1.5 - Gap, 0.0, 26.0));
			BodyMesh->AddWorldOffset(FVector(0.f, 0.f, LiftZ), false, nullptr, ETeleportType::TeleportPhysics);
			BodyMesh->RefreshBoneTransforms();
		}
		else if (HandoffTime > 0.001f && Gap > 8.0 && Gap < 32.0)
		{
			const float DropZ = static_cast<float>(FMath::Min(Gap - 2.0, 26.0));
			BodyMesh->AddWorldOffset(FVector(0.f, 0.f, -DropZ), false, nullptr, ETeleportType::TeleportPhysics);
			BodyMesh->RefreshBoneTransforms();
		}
	}

	FVector ExtraLinear = FVector::ZeroVector;
	FVector ExtraAngular = FVector::ZeroVector;
	ComputeDeathMomentum(ExtraLinear, ExtraAngular);

	// Sample exact pelvis fall velocity from DeathClip just prior to handoff
	FVector HandoffVel = ExtraLinear;
	if (DeathClip && HandoffTime > 0.01f && BodyMesh->GetSkeletalMeshAsset())
	{
		const FVector CurPel = BodyMesh->GetBoneLocation(TEXT("pelvis"));
		if (UFatZombieAnimInstance* CorpseAnim = GetLanternAnimInstance())
		{
			CorpseAnim->HoldClipAtTime(FMath::Max(0.f, HandoffTime - 1.f / 30.f));
			BodyMesh->TickAnimation(0.f, false);
			BodyMesh->RefreshBoneTransforms();
			const FVector PrevPel = BodyMesh->GetBoneLocation(TEXT("pelvis"));
			CorpseAnim->HoldClipAtTime(HandoffTime);
			BodyMesh->TickAnimation(0.f, false);
			BodyMesh->RefreshBoneTransforms();

			FVector ClipVel = ((CurPel - PrevPel) * 30.f).GetClampedToMaxSize(360.f);
			ClipVel.Z = FMath::Min(0.0, ClipVel.Z);
			FVector Horiz(ClipVel.X + ExtraLinear.X, ClipVel.Y + ExtraLinear.Y, 0.0);
			Horiz = Horiz.GetClampedToMaxSize(420.0);
			HandoffVel = FVector(Horiz.X, Horiz.Y, ClipVel.Z);
		}
	}

	const EMonsterRagdollHitZone HitZone = static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone);

	// Release detached physics props (e.g. CandleHusk's 180 cm candelabra!) before enabling skeletal ragdoll
	ReleaseWeaponsOnDeath(HandoffVel);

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

	const FMonsterRagdollTuningProfile Profile = MonsterRagdollPhysics::MakeHumanoidCorpseProfile(RagdollTotalMassKg, false);
	DeathMuscleDecay = FMonsterMuscleDecayState{};
	DeathMuscleDecay.HitZone = HitZone;
	MonsterRagdollPhysics::ApplyCorpsePhysicsTuning(BodyMesh, TEXT("pelvis"), Profile, DeathMuscleDecay);
	if (DeathMuscleDecay.bEnabled)
	{
		MonsterRagdollPhysics::CaptureHandoffDriveTargets(BodyMesh, DeathMuscleDecay);
	}

	BodyMesh->SetEnableGravity(true);
	MonsterRagdollPhysics::EnablePoweredRagdollDrive(BodyMesh, DeathMuscleDecay);
	BodyMesh->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
	BodyMesh->SetAllBodiesSimulatePhysics(true);
	BodyMesh->SetSimulatePhysics(true);
	BodyMesh->SetAllBodiesPhysicsBlendWeight(1.f);
	ListenForLanternContact(true);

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
		const float FirstFreezeCheck = DeathMuscleDecay.bEnabled ? 1.45f : 2.35f;
		World->GetTimerManager().SetTimer(DeathRagdollTimer, this, &ALanternHuskMonster::FreezeDeathRagdoll, FirstFreezeCheck, false);
	}
}

void ALanternHuskMonster::FreezeDeathRagdoll()
{
	if (State != ELanternHuskState::Dead || !bDeathRagdollActive || bDeathCorpseFrozen) return;
	USkeletalMeshComponent* BodyMesh = GetMesh();
	if (!BodyMesh) return;

	// Never blindly freeze an airborne/falling corpse on a fixed wall-clock timer!
	if (DeathFreezeRetryCount < 14)
	{
		FHitResult SupportHit;
		const bool bHasSupport = MonsterRagdollPhysics::FindSupport(BodyMesh, SupportHit);
		const bool bSettled = MonsterRagdollPhysics::IsSettled(BodyMesh, 9.f, 0.28f);
		bool bPelvisRested = false;
		const FVector PelvisLoc = MonsterRagdollPhysics::BoneWorldTransform(BodyMesh, TEXT("pelvis")).GetLocation();
		FHitResult FloorHit;
		if (TraceWalkableDeathFloor(PelvisLoc, 30.f, 220.f, FloorHit) &&
			(PelvisLoc.Z - FloorHit.ImpactPoint.Z) <= 46.f)
		{
			bPelvisRested = true;
		}
		if (!bHasSupport || !bPelvisRested || (!bSettled && DeathFreezeRetryCount < 8))
		{
			++DeathFreezeRetryCount;
			if (UWorld* World = GetWorld())
			{
				World->GetTimerManager().SetTimer(DeathRagdollTimer, this, &ALanternHuskMonster::FreezeDeathRagdoll, 0.35f, false);
			}
			return;
		}
	}

	FPoseSnapshot FrozenPose;
	ListenForLanternContact(false);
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
		if (UFatZombieAnimInstance* CorpseAnim = GetLanternAnimInstance())
		{
			CorpseAnim->HoldSnapshot(FrozenPose);
		}
		MonsterRagdollPhysics::ForceEvaluatePose(BodyMesh);
	}
	BodyMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	BodyMesh->SetCollisionObjectType(ECC_Pawn);
	BodyMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	BodyMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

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

bool ALanternHuskMonster::PrepareLanternHuskPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	if (!Asset) return false;

	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	if (Ref.FindBoneIndex(TEXT("root")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE)
	{
		return false;
	}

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

	// Derive exact component-space anatomical basis from SK_LanternHusk RefSkeleton (Miner V4 Standard!)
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

	struct FBodySpec { const TCHAR* Bone; const TCHAR* End; float RadiusCm; float MassKg; float ExtraLenCm; };
	static const FBodySpec Specs[] = {
		{TEXT("pelvis"),     TEXT("spine_02"),    12.0f, 14.0f,  0.f},
		{TEXT("spine_02"),   TEXT("spine_05"),    12.5f, 11.0f,  0.f},
		{TEXT("spine_05"),   TEXT("neck_01"),     13.0f, 13.0f,  0.f},
		{TEXT("neck_01"),    TEXT("head"),         6.0f,  2.5f,  0.f},
		// Enlarged gothic iron lantern cage headshot volume (covers full cage 164..204 cm!)
		{TEXT("head"),       TEXT("head"),        16.5f,  7.5f, 26.f},
		{TEXT("upperarm_l"), TEXT("lowerarm_l"),   5.8f,  3.5f,  0.f},
		{TEXT("upperarm_r"), TEXT("lowerarm_r"),   5.8f,  3.5f,  0.f},
		{TEXT("lowerarm_l"), TEXT("hand_l"),       4.6f,  2.2f,  0.f},
		{TEXT("lowerarm_r"), TEXT("hand_r"),       4.6f,  2.2f,  0.f},
		{TEXT("hand_l"),     TEXT("middle_01_l"),  3.8f,  1.1f,  3.f},
		{TEXT("hand_r"),     TEXT("middle_01_r"),  3.8f,  1.1f,  3.f},
		{TEXT("thigh_l"),    TEXT("calf_l"),       8.5f,  9.0f,  0.f},
		{TEXT("thigh_r"),    TEXT("calf_r"),       8.5f,  9.0f,  0.f},
		{TEXT("calf_l"),     TEXT("foot_l"),       6.2f,  5.0f,  0.f},
		{TEXT("calf_r"),     TEXT("foot_r"),       6.2f,  5.0f,  0.f},
		{TEXT("foot_l"),     TEXT("ball_l"),       4.5f,  1.8f,  4.f},
		{TEXT("foot_r"),     TEXT("ball_r"),       4.5f,  1.8f,  4.f},
	};

	for (const FBodySpec& S : Specs)
	{
		if (Ref.FindBoneIndex(S.Bone) == INDEX_NONE || Ref.FindBoneIndex(S.End) == INDEX_NONE)
		{
			return false;
		}
	}

	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	struct FRefCap { FVector Center; FVector HalfAxis; double Radius; };
	TArray<FRefCap> RefCaps;

	// 1) Tiny no-collision container root body ("root") for AlignContainerRoot during ragdoll handoff!
	{
		USkeletalBodySetup* RootBody = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		RootBody->BoneName = TEXT("root");
		RootBody->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		RootBody->PhysicsType = PhysType_Default;
		RootBody->bConsiderForBounds = false;
		FKSphereElem Sphere;
		const double RootScale = FMath::Max(0.01, Frames[Ref.FindBoneIndex(TEXT("root"))].GetScale3D().GetAbsMax());
		Sphere.Radius = 1.f / RootScale;
		RootBody->AggGeom.SphereElems.Add(Sphere);
		RootBody->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		RootBody->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::NoCollision);
		RootBody->DefaultInstance.SetMassOverride(1.f);
		RootBody->InvalidatePhysicsData();
		RootBody->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(RootBody);
		RefCaps.Add({BonePos(TEXT("root")), FVector::ZeroVector, 1.0});
	}

	// 2) 17 crisp anatomical combat & ragdoll bodies (exact Miner V4 damping/solver/CCD contract)
	for (const FBodySpec& S : Specs)
	{
		const int32 BoneIdx = Ref.FindBoneIndex(S.Bone);
		const FTransform& BoneFrame = Frames[BoneIdx];
		const double BoneScale = FMath::Max(0.01, BoneFrame.GetScale3D().GetAbsMax());
		const FVector Start = BoneFrame.GetLocation();
		FVector End = Frames[Ref.FindBoneIndex(S.End)].GetLocation();
		if (Start.Equals(End))
		{
			End = Start + Upright * FMath::Max(14.f, S.ExtraLenCm);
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
		const double CylLen = FMath::Max(0.0, SegLen - ((FName(S.Bone) == TEXT("head")) ? S.RadiusCm * 0.6 : 2.0 * S.RadiusCm));
		const FVector Center = (Start + End) * 0.5;
		FKSphylElem Cap;
		Cap.Center = BoneFrame.InverseTransformPosition(Center);
		Cap.Rotation = FRotationMatrix::MakeFromZ(BoneFrame.InverseTransformVectorNoScale(Axis)).Rotator();
		Cap.Radius = S.RadiusCm / BoneScale;
		Cap.Length = CylLen / BoneScale;
		Body->AggGeom.SphylElems.Add(Cap);
		RefCaps.Add({Center, Axis * (CylLen * 0.5), S.RadiusCm});

		// Chest shoulder bar keeps upper arms outside ribcage without unstable clavicle bodies
		if (FName(S.Bone) == TEXT("spine_05") &&
			Ref.FindBoneIndex(TEXT("upperarm_l")) != INDEX_NONE &&
			Ref.FindBoneIndex(TEXT("upperarm_r")) != INDEX_NONE)
		{
			const FVector L = BonePos(TEXT("upperarm_l"));
			const FVector R = BonePos(TEXT("upperarm_r"));
			FKSphylElem Bar;
			Bar.Center = BoneFrame.InverseTransformPosition((L + R) * 0.5);
			Bar.Rotation = FRotationMatrix::MakeFromZ(BoneFrame.InverseTransformVectorNoScale((L - R).GetSafeNormal())).Rotator();
			Bar.Radius = 8.5 / BoneScale;
			Bar.Length = FMath::Max(0.0, FVector::Distance(L, R) - 17.0) / BoneScale;
			Body->AggGeom.SphylElems.Add(Bar);
		}

		FBodyInstance& Inst = Body->DefaultInstance;
		Inst.SetCollisionProfileName(TEXT("Ragdoll"));
		Inst.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Inst.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Inst.LinearDamping = 0.72f;
		Inst.AngularDamping = (FName(S.Bone) == TEXT("pelvis") || FString(S.Bone).StartsWith(TEXT("spine"))) ? 2.6f : 2.0f;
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

	// 3) 17 anatomically-aligned one-way hinge constraints (+X=Twist along shaft, +Y=Flexion plane -> Swing1 around +Z!)
	struct FJointLim { float Swing1Deg; float Swing2Deg; float TwistDeg; float HingeOffsetDeg; };
	auto LimitsFor = [](FName BoneName) -> FJointLim
	{
		const FString S = BoneName.ToString();
		if (S == TEXT("spine_02") || S == TEXT("spine_05")) return {18.f, 14.f, 12.f,  0.f};
		if (S == TEXT("neck_01"))                           return {18.f, 14.f, 14.f,  0.f};
		if (S == TEXT("head"))                              return {26.f, 20.f, 22.f,  0.f};
		if (S.StartsWith(TEXT("thigh_")))                   return {48.f, 22.f, 16.f, 24.f}; // -24..+72 deg forward hip flexion
		if (S.StartsWith(TEXT("calf_")))                    return {54.f,  6.f,  8.f, 52.f}; // -2..+106 deg backward knee ONLY
		if (S.StartsWith(TEXT("foot_")))                    return {24.f, 12.f, 10.f,  0.f};
		if (S.StartsWith(TEXT("upperarm_")))                return {66.f, 46.f, 28.f, 30.f}; // Rests down beside torso
		if (S.StartsWith(TEXT("lowerarm_")))                return {56.f,  8.f, 22.f, 54.f}; // -2..+110 deg forward-inward elbow ONLY
		if (S.StartsWith(TEXT("hand_")))                    return {24.f, 14.f, 12.f,  0.f};
		return {20.f, 14.f, 12.f, 0.f};
	};

	for (int32 I = 1; I < Asset->SkeletalBodySetups.Num(); ++I)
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
		const bool bRootJoint = (ParentName == TEXT("root"));

		FVector Shaft = RefCaps[I].HalfAxis.GetSafeNormal();
		if (Shaft.IsNearlyZero())
		{
			Shaft = (Frames[Bone].GetLocation() - Frames[Parent].GetLocation()).GetSafeNormal(UE_SMALL_NUMBER, Upright);
		}

		const FString NS = Name.ToString();
		const bool bLeft = NS.EndsWith(TEXT("_l"));
		FVector BendDir = Forward;
		if (NS.StartsWith(TEXT("calf_")))
		{
			BendDir = -Forward; // Knees bend strictly BACKWARD!
		}
		else if (NS.StartsWith(TEXT("lowerarm_")))
		{
			BendDir = (Forward * 0.85 + (bLeft ? RightDir : LeftDir) * 0.52).GetSafeNormal();
		}
		else if (NS.StartsWith(TEXT("upperarm_")))
		{
			BendDir = (Forward * 0.58 - Upright * 0.81).GetSafeNormal();
		}
		else if (NS.StartsWith(TEXT("foot_")))
		{
			BendDir = Upright;
		}
		else if (FMath::Abs(FVector::DotProduct(Shaft, Forward)) > 0.92)
		{
			BendDir = Upright;
		}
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
		Asset->ConstraintSetup.Add(Joint);
		Asset->DisableCollision(I, Asset->FindBodyIndex(ParentName));
	}

	// 4) Suppress rest-pose overlaps & tight adjacent pairs so ragdoll handoff NEVER kicks or explodes!
	for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
	{
		for (int32 J = I + 1; J < Asset->SkeletalBodySetups.Num(); ++J)
		{
			const FName NA = Asset->SkeletalBodySetups[I]->BoneName;
			const FName NB = Asset->SkeletalBodySetups[J]->BoneName;
			bool bDisable = (NA == TEXT("root") || NB == TEXT("root"));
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
				bDisable = FVector::DistSquared(NearA, NearB) < FMath::Square(CA.Radius + CB.Radius + 1.5);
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
	UE_LOG(LogTemp, Display, TEXT("LANTERNHUSK_PHYSICS_V4_MINER_STANDARD bodies=%d constraints=%d"),
		Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
	return true;
#else
	(void)InMesh;
	return false;
#endif
}
