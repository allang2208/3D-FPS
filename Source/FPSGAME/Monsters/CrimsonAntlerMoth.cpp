#include "CrimsonAntlerMoth.h"

#include "CrimsonAntlerMothAnimInstance.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterContextSteering.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "MonsterToughnessProfiles.h"
#include "MonsterTraits.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Movement/EntityBodyContact.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "MothFilament.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "UObject/Package.h"
#if WITH_EDITOR
#include "../FPSGAMECharacter.h"
#include "BrainComponent.h"
#include "Components/BoxComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMeshLODSettings.h"
#include "GameFramework/WorldSettings.h"
#include "Misc/App.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshModel.h"
#endif

namespace
{
constexpr TCHAR MothMeshPath[]        = TEXT("/Game/Monsters/CrimsonAntlerMoth/SK_CrimsonAntlerMoth.SK_CrimsonAntlerMoth");
constexpr TCHAR MothFxMaterial[] = TEXT("/Game/Monsters/CrimsonAntlerMoth/VFX/M_Moth_Filament_R6.M_Moth_Filament_R6");

constexpr const TCHAR* MothAllAnimPaths[13] = {
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Idle.AS_CrimsonAntlerMoth_Idle"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_FlyForward.AS_CrimsonAntlerMoth_FlyForward"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Hit.AS_CrimsonAntlerMoth_Hit"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Stun.AS_CrimsonAntlerMoth_Stun"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Death.AS_CrimsonAntlerMoth_Death"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Knockdown.AS_CrimsonAntlerMoth_Knockdown"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_DownedLoop.AS_CrimsonAntlerMoth_DownedLoop"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_KnockdownRecover.AS_CrimsonAntlerMoth_KnockdownRecover"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_Dive.AS_CrimsonAntlerMoth_Attack_Dive"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_WingGust.AS_CrimsonAntlerMoth_Attack_WingGust"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Skill_Lullaby.AS_CrimsonAntlerMoth_Skill_Lullaby"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_AntlerRam.AS_CrimsonAntlerMoth_Attack_AntlerRam"),
	TEXT("/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_Attack_MeleeSweep.AS_CrimsonAntlerMoth_Attack_MeleeSweep"),
};

bool IsMothDedicatedServerRuntime(const AActor* Actor)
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

template <typename TAsset>
TAsset* TryLoadMothAsset(const TCHAR* AssetPath)
{
	const FString Pkg = FPackageName::ObjectPathToPackageName(FString(AssetPath));
	if (!FPackageName::DoesPackageExist(Pkg))
	{
		return nullptr;
	}
	return LoadObject<TAsset>(nullptr, AssetPath);
}

ECrimsonAntlerMothAnimState ToMothAnimState(ECrimsonAntlerMothState S)
{
	switch (S)
	{
	case ECrimsonAntlerMothState::Idle:             return ECrimsonAntlerMothAnimState::Idle;
	case ECrimsonAntlerMothState::Chase:
	case ECrimsonAntlerMothState::Returning:        return ECrimsonAntlerMothAnimState::FlyForward;
	case ECrimsonAntlerMothState::Hit:              return ECrimsonAntlerMothAnimState::Hit;
	case ECrimsonAntlerMothState::Stun:             return ECrimsonAntlerMothAnimState::Stun;
	case ECrimsonAntlerMothState::Knockdown:        return ECrimsonAntlerMothAnimState::Knockdown;
	case ECrimsonAntlerMothState::DownedLoop:       return ECrimsonAntlerMothAnimState::DownedLoop;
	case ECrimsonAntlerMothState::KnockdownRecover: return ECrimsonAntlerMothAnimState::KnockdownRecover;
	case ECrimsonAntlerMothState::AttackAntlerRam:  return ECrimsonAntlerMothAnimState::AttackAntlerRam;
	case ECrimsonAntlerMothState::AttackMeleeSweep: return ECrimsonAntlerMothAnimState::AttackMeleeSweep;
	case ECrimsonAntlerMothState::AttackDive:       return ECrimsonAntlerMothAnimState::AttackDive;
	case ECrimsonAntlerMothState::AttackWingGust:   return ECrimsonAntlerMothAnimState::AttackWingGust;
	case ECrimsonAntlerMothState::SkillLullaby:     return ECrimsonAntlerMothAnimState::SkillLullaby;
	case ECrimsonAntlerMothState::Dead:             return ECrimsonAntlerMothAnimState::Death;
	default:                                        return ECrimsonAntlerMothAnimState::Idle;
	}
}
} // namespace

ACrimsonAntlerMoth::ACrimsonAntlerMoth(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetCullDistanceSquared(FMath::Square(14000.f));

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	AIControllerClass = AMonsterAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	// Giant 3x Moth root capsule (62 x 148 = 296 cm) paired with HandBrain (62x204) NavAgentProps;
	// 3-bead giant thorax + wing-shoulder mutual exclusion is owned by UEntityContactSubsystem!
	GetCapsuleComponent()->InitCapsuleSize(MothStroke::CapsuleRadius, MothStroke::CapsuleHalfHeight);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	BaseEyeHeight = 130.f;

	// SK_CrimsonAntlerMoth native orientation: +X forward, ±Y wingspan (190.1 cm * 3 = 570.3 cm), rest floor plane Z = -58.3 cm.
	// Relative Z = +24.7 cm seats 3x scaled local Z=-58.3 at -150.2 cm (-148 half-height - 2.2 UE floor cushion) -> Knockdown/Death sit 100% flush!
	// Airborne hover lift (+60 cm world = +20 cm mesh-local) is applied dynamically in UCrimsonAntlerMothAnimInstance!
	GetMesh()->SetRelativeScale3D(FVector(BodyScale));
	GetMesh()->SetRelativeLocation(FVector(0.f, 0.f, MothStroke::MeshBaseRelativeZ));
	GetMesh()->SetRelativeRotation(FRotator::ZeroRotator);
	GetMesh()->BoundsScale = 1.35f;
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GetMesh()->SetCollisionObjectType(ECC_Pawn);
	GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GetMesh()->SetAnimInstanceClass(UCrimsonAntlerMothAnimInstance::StaticClass());
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	GetMesh()->bEnableUpdateRateOptimizations = true;
	GetMesh()->LDMaxDrawDistance = 18000.f;
	GetMesh()->bReceivesDecals = false;
	GetMesh()->bVisibleInRayTracing = false;
	GetMesh()->bAffectDistanceFieldLighting = false;

	bUseControllerRotationYaw = false;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bOrientRotationToMovement = true;
		Move->RotationRate = FRotator(0.f, 260.f, 0.f);
		Move->MaxWalkSpeed = ChaseMoveSpeed;
		Move->MaxAcceleration = 1200.f;
		Move->BrakingDecelerationWalking = 1150.f;
		Move->bRunPhysicsWithNoController = true;
		Move->SetWalkableFloorAngle(48.f);
		Move->bCanWalkOffLedges = false;
		if (UMonsterCharacterMovementComponent* MonsterMove = Cast<UMonsterCharacterMovementComponent>(Move))
		{
			MonsterMove->ConfigureWideBodyStairs(62.f, 204.f);
		}
		else
		{
			Move->MaxStepHeight = 40.f;
		}
	}

	Tags.AddUnique(TEXT("CrimsonAntlerMoth"));
}

void ACrimsonAntlerMoth::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACrimsonAntlerMoth, MaxHealth);
	DOREPLIFETIME(ACrimsonAntlerMoth, Health);
	DOREPLIFETIME(ACrimsonAntlerMoth, StateRep);
	DOREPLIFETIME(ACrimsonAntlerMoth, TrackedTarget);
	DOREPLIFETIME(ACrimsonAntlerMoth, Front);
	DOREPLIFETIME(ACrimsonAntlerMoth, Pollen);
}

void ACrimsonAntlerMoth::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	auto AddUnique = [&Out](const TCHAR* PathStr)
	{
		FSoftObjectPath P(PathStr);
		if (P.IsValid()) Out.AddUnique(MoveTemp(P));
	};
	AddUnique(MothMeshPath);
	for (const TCHAR* AnimPath : MothAllAnimPaths)
	{
		AddUnique(AnimPath);
	}
	if (bIncludeVisuals)
	{
		AddUnique(MothFxMaterial);
		GatherAudioPaths(Out);
	}
}

void ACrimsonAntlerMoth::EnsureAssetsLoaded()
{
	if (bAssetsLoaded) return;
	bAssetsLoaded = true;

	if (!LoadedMesh)
	{
		LoadedMesh = TryLoadMothAsset<USkeletalMesh>(MothMeshPath);
	}
	if (LoadedMesh && GetMesh() && GetMesh()->GetSkeletalMeshAsset() != LoadedMesh)
	{
		GetMesh()->SetSkeletalMeshAsset(LoadedMesh);
	}
	if (!IsMothDedicatedServerRuntime(this))
	{
		if (UMaterialInterface* Mat=TryLoadMothAsset<UMaterialInterface>(MothFxMaterial))
		{
			Filament=NewObject<UMothFilament>(this);
			Filament->SetupAttachment(GetRootComponent());
			Filament->SetMaterial(0,Mat);
			Filament->RegisterComponent();
			Filament->AddTickPrerequisiteComponent(GetMesh());
		}
	}
}

UCrimsonAntlerMothAnimInstance* ACrimsonAntlerMoth::GetMothAnim() const
{
	return GetMesh() ? Cast<UCrimsonAntlerMothAnimInstance>(GetMesh()->GetAnimInstance()) : nullptr;
}

FVector ACrimsonAntlerMoth::GetPawnViewLocation() const
{
	if (GetMesh() && GetMesh()->GetNumComponentSpaceTransforms() > 0 && GetMesh()->DoesSocketExist(TEXT("head")))
	{
		return GetMesh()->GetSocketLocation(TEXT("head"));
	}
	return GetActorLocation() + GetActorForwardVector() * (18.f * BodyScale) + FVector(0.f, 0.f, BaseEyeHeight);
}

float ACrimsonAntlerMoth::ActionRateForState(ECrimsonAntlerMothState InState) const
{
	switch (InState)
	{
	case ECrimsonAntlerMothState::AttackAntlerRam:
	case ECrimsonAntlerMothState::AttackMeleeSweep:
	case ECrimsonAntlerMothState::AttackDive:
	case ECrimsonAntlerMothState::AttackWingGust:
	case ECrimsonAntlerMothState::SkillLullaby:
	case ECrimsonAntlerMothState::Knockdown:
	case ECrimsonAntlerMothState::DownedLoop:
	case ECrimsonAntlerMothState::KnockdownRecover:
	case ECrimsonAntlerMothState::Dead:
		return FMath::Clamp(ActionPlayRate, 0.45f, 1.5f);
	case ECrimsonAntlerMothState::Hit:
	case ECrimsonAntlerMothState::Stun:
		return FMath::Clamp(ControlReactPlayRate, 0.50f, 1.5f);
	default:
		return 1.0f;
	}
}

bool ACrimsonAntlerMoth::IsLullabyChestExposed() const
{
	const float ClipAge = MotionAge();
	return State == ECrimsonAntlerMothState::SkillLullaby
		&& ClipAge >= LullabyVfxTime
		&& ClipAge < LullabyReleaseTime;
}

bool ACrimsonAntlerMoth::IsWeakpointHit(const FHitResult& Hit) const
{
	const FName Bone = Hit.BoneName;
	if (Bone == TEXT("head") || Bone == TEXT("antenna_l_01") || Bone == TEXT("antenna_r_01"))
	{
		return true;
	}
	// Exposed glowing amber chest weakpoint during Skill_Lullaby channeling!
	if (IsLullabyChestExposed() && (Bone == TEXT("thorax") || Bone == TEXT("root")))
	{
		return true;
	}
	// Fallback spatial head/thorax check if hit bone was collapsed (strictly guarded for valid bone transforms!)
	if (Bone.IsNone() && GetMesh() && GetMesh()->GetNumComponentSpaceTransforms() > 0)
	{
		const float ScaleMul = FMath::Max(1.f, BodyScale);
		if (GetMesh()->DoesSocketExist(TEXT("head")))
		{
			const FVector HeadLoc = GetMesh()->GetSocketLocation(TEXT("head"));
			if (FVector::DistSquared(Hit.ImpactPoint, HeadLoc) <= FMath::Square(26.f * ScaleMul))
			{
				return true;
			}
		}
		if (IsLullabyChestExposed() && GetMesh()->DoesSocketExist(TEXT("thorax")))
		{
			const FVector ThoraxLoc = GetMesh()->GetSocketLocation(TEXT("thorax"));
			if (FVector::DistSquared(Hit.ImpactPoint, ThoraxLoc) <= FMath::Square(32.f * ScaleMul))
			{
				return true;
			}
		}
	}
	return false;
}

double ACrimsonAntlerMoth::CurrentSyncedServerTime() const
{
	const UWorld* World = GetWorld();
	if (!World) return 0.0;
	if (const AGameStateBase* GS = World->GetGameState())
	{
		const double ServerTime = GS->GetServerWorldTimeSeconds();
		if (ServerTime > 0.0) return ServerTime;
	}
	return World->GetTimeSeconds();
}

void ACrimsonAntlerMoth::BeginPlay()
{
	EnsureAssetsLoaded();
	Super::BeginPlay();

	HomeLocation = GetActorLocation();
	if (!IsMothDedicatedServerRuntime(this)) StartMothAudio();
	PrevYawDeg = float(GetActorRotation().Yaw);
	bHasPrevYaw = true;

	// Authority keeps bone hitboxes synchronized on Dedicated Server & off-screen Listen Server;
	// non-authoritative clients tick poses strictly when rendered.
	if (GetMesh())
	{
		GetMesh()->VisibilityBasedAnimTickOption = HasAuthority()
			? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
			: EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	}

	if (HasAuthority())
	{
		MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Health = MaxHealth;
		MonsterCoreStats::ApplyToughnessProfile(this);
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->MemorySeconds = FMath::Max(AI->MemorySeconds, 18.f);
			AI->WanderRadius = 900.f;
			AI->GroupAlertRadius = 1800.f;
		}
		ApplyStatePresentation(true, 0.f);
	}
	else
	{
		MonsterTraits::ApplyActorTraitTags(this);
		State = StateRep.State;
		const float InitialAge = StateRep.PausedAge>=0.f ? StateRep.PausedAge : (StateRep.Serial != 0)
			? FMath::Clamp(float(CurrentSyncedServerTime() - StateRep.StartServerTime), 0.f, 15.f)
			: 0.f;
		StateElapsed = InitialAge;
		ApplyStatePresentation(true, MotionAge());
	}

	if (Combat)
	{
		if (UCombatStatusFormula* StatusComp = FindComponentByClass<UCombatStatusFormula>())
		{
			Combat->CacheStatusComponent(StatusComp);
		}
	}
}

void ACrimsonAntlerMoth::EndPlay(const EEndPlayReason::Type Reason)
{
	StopMothAudio();
	if (Filament) Filament->DestroyComponent();
	if (UEntityContactSubsystem* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
	{
		ContactSub->UnregisterEntity(this);
	}
	Super::EndPlay(Reason);
}

void ACrimsonAntlerMoth::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	if (HasAuthority())
	{
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(NewController))
		{
			AI->MemorySeconds = FMath::Max(AI->MemorySeconds, 18.f);
			AI->WanderRadius = 900.f;
			AI->GroupAlertRadius = 1800.f;
		}
	}
}

// ============================================================================
// IMonsterAIContract & Target Sight
// ============================================================================
bool ACrimsonAntlerMoth::IsMonsterControlled() const
{
	if (State == ECrimsonAntlerMothState::Stun
		|| State == ECrimsonAntlerMothState::Knockdown
		|| State == ECrimsonAntlerMothState::DownedLoop
		|| State == ECrimsonAntlerMothState::KnockdownRecover)
	{
		return true;
	}
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
	{
		if (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned())
		{
			return true;
		}
	}
	return Combat && (Combat->bStunned || Combat->IsImmobileReaction());
}

bool ACrimsonAntlerMoth::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = Health;
	OutMaxHealth = MaxHealth;
	OutName = DisplayName;
	return true;
}

void ACrimsonAntlerMoth::SetMonsterTarget(APawn* NewTarget)
{
	TrackedTarget = NewTarget;
}

void ACrimsonAntlerMoth::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
	if (!HasAuthority() || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bOrientRotationToMovement = true;
		const float BaseSpeed = bReturning ? PatrolWalkSpeed : ChaseMoveSpeed;
		const float MoveMul = [&]()
		{
			if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
			{
				return Status->BlocksMovement() ? 0.f : FMath::Clamp(Status->MovementMultiplier(), 0.15f, 1.5f);
			}
			return 1.f;
		}();
		Move->MaxWalkSpeed = MoveMul<=0.f ? 0.f : FMath::Max(60.f, BaseSpeed * MoveMul);
	}

	const ECrimsonAntlerMothState Desired = bReturning
		? ECrimsonAntlerMothState::Returning
		: (bMoving ? ECrimsonAntlerMothState::Chase : ECrimsonAntlerMothState::Idle);
	if (State != Desired)
	{
		SetState(Desired, false);
	}
}

float ACrimsonAntlerMoth::GetMonsterStopRange() const
{
	float BlockedStopCm = 168.f;
	if (const UEntityContactSubsystem* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
	{
		if (ContactSub->IsEntityRegistered(this))
		{
			BlockedStopCm = ContactSub->ComputeMinCombatStopRange(this, 14.f);
		}
	}
	// Shrink safely to envelope floor when cover/pillar blocks LoS so Moth sidesteps cleanly!
	if (APawn* TargetPawn = TrackedTarget.Get(); IsValid(TargetPawn) && !HasMonsterCloseSight(TargetPawn))
	{
		return BlockedStopCm;
	}
	const bool bCloseReady = (NormalAttackIntervalLeft <= 0.f)
		&& (AntlerRamCooldownLeft <= 0.f || MeleeSweepCooldownLeft <= 0.f);
	// Leave room for the stop capsule and the actual stationary contact distance.
	const float ReadyStop = FMath::Min(StopRange,CanAdvance()?AntlerRamTriggerRange-45.f:AntlerRamHitRange);
	return FMath::Max(BlockedStopCm, bCloseReady ? ReadyStop : FMath::Max(BlockedStopCm + 16.f, ReadyStop - 18.f));
}

float ACrimsonAntlerMoth::GetMonsterStopHoldGrace() const
{
	const bool bCloseReady = (NormalAttackIntervalLeft <= 0.f)
		&& (AntlerRamCooldownLeft <= 0.f || MeleeSweepCooldownLeft <= 0.f);
	return bCloseReady ? 0.f : 20.f;
}

void ACrimsonAntlerMoth::OnMonsterReachedHome()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	Health = MaxHealth;
	TrackedTarget.Reset();
	if (Combat)
	{
		Combat->ResetToughnessOnReturnHome();
	}
	if (!IsMonsterBusy())
	{
		SetState(ECrimsonAntlerMothState::Idle, false);
	}
}

void ACrimsonAntlerMoth::NotifyAIResumedFromActionAuthority()
{
	if (!HasAuthority()) return;
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->UpdateKnowledge();
	}
}

FVector ACrimsonAntlerMoth::ResolveAimPoint(const APawn* Target, float LeadSeconds, float MaxLeadCm, float LeadStrength) const
{
	if (!IsValid(Target)) return GetActorLocation() + GetActorForwardVector() * 200.f;
	const FVector DirectAim = VillageDefenseCombat::Aim(Target, GetActorLocation());
	if (LeadSeconds <= 0.005f || MaxLeadCm <= 1.f || LeadStrength <= 0.f)
	{
		return DirectAim;
	}
	const FVector TargetLoc = Target->GetActorLocation();
	const FVector Predicted = MonsterSpellAim::PredictTargetPosition(this, Target, LeadSeconds, MaxLeadCm, LeadStrength);
	const FVector Lead = Predicted - TargetLoc;
	if (Lead.IsNearlyZero()) return DirectAim;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MothAimCover),false,this);
	Query.AddIgnoredActor(Target);
	if (const APawn* Body=MonsterTargeting::ContactBody(Target)) Query.AddIgnoredActor(Body);
	for (const float Strength : {1.f,.5f})
	{
		const FVector Aim=DirectAim+Lead*Strength;
		FHitResult Hit;
		if (!MagicOcclusion::TraceBlocker(GetWorld(),GetActorLocation()+FVector(0,0,60),Aim+FVector(0,0,24),Query,Hit,this)) return Aim;
	}
	return DirectAim;
}

FVector ACrimsonAntlerMoth::ResolveStrokeAim(const APawn* Target,bool bDive) const
{
	if (!IsValid(Target)) return GetActorLocation()+GetActorForwardVector()*300.f;
	const FVector Self=GetActorLocation();
	const FVector Aim=VillageDefenseCombat::Aim(Target,Self);
	const float Rate = FMath::Max(0.25f, ActionRateForState(bDive ? ECrimsonAntlerMothState::AttackDive : ECrimsonAntlerMothState::AttackAntlerRam));
	const auto Stroke=bDive ? MothStroke::Dive(DiveLungeSpeed) : MothStroke::Ram(AntlerRamLungeSpeed);
	const float ClipLead=Stroke.LeadTime(MotionAge(),bDive?DiveHitStart:AntlerRamHitStart,
		bDive?DiveHitEnd:AntlerRamHitEnd,bDive?DiveHitRange:AntlerRamHitRange,Aim-Self,Target->GetVelocity()/Rate);
	return ResolveAimPoint(Target,ClipLead/Rate,bDive?340.f:240.f,bDive?.80f:.72f);
}

void ACrimsonAntlerMoth::FaceAimPoint2D(const FVector& AimPoint, float DeltaSeconds, float TurnRateDegPerSec)
{
	FVector Delta = AimPoint - GetActorLocation();
	Delta.Z = 0.f;
	if (Delta.SizeSquared() < 16.f) return;
	const FRotator Cur = GetActorRotation();
	SetActorRotation(FMath::RInterpConstantTo(Cur, FRotator(0.f, float(Delta.Rotation().Yaw), 0.f), DeltaSeconds, TurnRateDegPerSec));
}

bool ACrimsonAntlerMoth::HasUnobstructedCombatSight(const APawn* Target, const TArray<APawn*>* IgnoredOpponents) const
{
	UWorld* World = GetWorld();
	if (!World || !IsValid(Target)) return false;

	const APawn* Body = MonsterTargeting::ContactBody(Target);
	const FVector BodyLoc = VillageDefenseCombat::Aim(Target, GetActorLocation());
	const FVector SelfLoc = GetActorLocation();
	const FVector TraceStart(SelfLoc.X, SelfLoc.Y, SelfLoc.Z + 60.f);
	const FVector TraceEnd(BodyLoc.X, BodyLoc.Y, BodyLoc.Z + 24.f);

	FCollisionQueryParams Q(SCENE_QUERY_STAT(CrimsonAntlerMothSight), false, this);
	Q.AddIgnoredActor(Target);
	if (Body && Body != Target) Q.AddIgnoredActor(Body);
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

bool ACrimsonAntlerMoth::CanAdvance() const
{
	const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr;
	return !Status || !Status->BlocksMovement();
}

float ACrimsonAntlerMoth::AvailableStroke(const APawn* Candidate,const FVector& Direction,float Travel,bool bCheckCeiling) const
{
	const auto* World=GetWorld();
	const auto* Capsule=GetCapsuleComponent();
	const auto* Move=GetCharacterMovement();
	if (!World || !Capsule || !Move || !CanAdvance() || Direction.IsNearlyZero() || Travel<=0.f) return 0.f;
	const FVector Start=GetActorLocation();
	const float Half=Capsule->GetScaledCapsuleHalfHeight();
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MothStroke),false,this);
	if (Candidate)
	{
		Query.AddIgnoredActor(Candidate);
		if (const APawn* Body=MonsterTargeting::ContactBody(Candidate)) Query.AddIgnoredActor(Body);
	}
	FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
	// Actors use the contact subsystem, the World sweep checks physical scenery.
	Response.CollisionResponse.SetResponse(ECC_Pawn,ECR_Ignore);
	const auto Channel=Capsule->GetCollisionObjectType();
	const auto Shape=FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),Half);
	FHitResult Hit;
	if (bCheckCeiling && World->SweepSingleByChannel(Hit,Start,Start+FVector(0,0,220),FQuat::Identity,Channel,Shape,Query,Response))
		return 0.f;
	float Available=Travel;
	if (World->SweepSingleByChannel(Hit,Start,Start+Direction*Travel,FQuat::Identity,Channel,Shape,Query,Response))
		Available=FMath::Max(0.f,float(Hit.Distance)-1.f);
	// Do not bridge pits or step the capsule past a ledge. Leave larger changes
	// in floor height to normal walking and the shared pursuit controller.
	const int32 Steps=FMath::Max(1,FMath::CeilToInt(Available/48.f));
	for(int32 I=1;I<=Steps;++I)
	{
		const FVector P=Start+Direction*(Available*I/Steps);
		if (!World->LineTraceSingleByChannel(Hit,P,P-FVector(0,0,Half+Move->MaxStepHeight+4.f),Channel,Query,Response)
			|| !Move->IsWalkable(Hit))
			return Available*(I-1)/Steps;
	}
	return Available;
}

bool ACrimsonAntlerMoth::CanCloseGap(const APawn* Candidate,float Reach,float MaxStep) const
{
	const FVector To=VillageDefenseCombat::Aim(Candidate,GetActorLocation())-GetActorLocation();
	const float Gap=float(To.Size2D())-Reach;
	if (Gap<=0.f) return true;
	if (Gap>MaxStep || !CanAdvance()) return false;
	const FVector Direction=To.GetSafeNormal2D();
	if (const UEntityContactSubsystem* Contact=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
		MaxStep=Contact->ClampMeleeLungeDelta(this,Candidate,Direction,MaxStep,12.f);
	return AvailableStroke(Candidate,Direction,MaxStep,false)+.01f>=Gap;
}

bool ACrimsonAntlerMoth::HasDiveCorridorClearance(const APawn* Candidate,const FVector& Direction) const
{
	if (!CanAdvance() || !IsValid(Candidate)) return false;
	const auto Stroke=MothStroke::Dive(DiveLungeSpeed);
	float Distance=Stroke.Length;
	if (const auto* Contact=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
		Distance=Contact->ClampMeleeLungeDelta(this,Candidate,Direction,Distance,12.f);
	if (Distance<1.f) return false;
	if (AvailableStroke(Candidate,Direction,Distance,true)+.01f<Distance) return false;
	const FVector To=VillageDefenseCombat::Aim(Candidate,GetActorLocation())-GetActorLocation();
	return To.Size2D()<=DiveHitRange+FMath::Min(Distance,Stroke.At(DiveHitEnd));
}

bool ACrimsonAntlerMoth::HasMonsterCloseSight(APawn* Target) const
{
	if (!HasUnobstructedCombatSight(Target)) return false;
	// A low obstruction may block the charge without blocking the eye ray.
	// Veto the BT stop so NavigateTo can route around it, even on cooldown.
	if (!CanAdvance()) return true;
	return CanCloseGap(Target,AntlerRamHitRange,MothStroke::Ram(AntlerRamLungeSpeed).Length);
}

bool ACrimsonAntlerMoth::CanAntlerRamTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (AntlerRamCooldownLeft > 0.f || NormalAttackIntervalLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;

	if (IceWallCombat::BlockingWall(this,Candidate,CanAdvance()?AntlerRamTriggerRange:AntlerRamHitRange,.35f)) return true;

	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(Candidate, SelfLoc);
	const float DistSq2D = float(FVector::DistSquared2D(SelfLoc, TargetLoc));
	if (DistSq2D > FMath::Square(AntlerRamTriggerRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > GetMonsterVerticalTolerance()) return false;

	// Require target loosely in front hemisphere when beyond point-blank (flankers trigger MeleeSweep instead!)
	if (DistSq2D > FMath::Square(260.f))
	{
		const FVector ToTarget2D = (TargetLoc - SelfLoc).GetSafeNormal2D();
		if (!ToTarget2D.IsNearlyZero() && FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), ToTarget2D) < 0.30f)
		{
			return false;
		}
	}
	return HasUnobstructedCombatSight(Candidate) &&
		CanCloseGap(Candidate,AntlerRamHitRange,MothStroke::Ram(AntlerRamLungeSpeed).At(AntlerRamHitEnd));
}

bool ACrimsonAntlerMoth::CanMeleeSweepTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (MeleeSweepCooldownLeft > 0.f || NormalAttackIntervalLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;

	if (IceWallCombat::BlockingWall(this,Candidate,CanAdvance()?MeleeSweepTriggerRange:MeleeSweepHitRange,.35f)) return true;

	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(Candidate, SelfLoc);
	if (FVector::DistSquared2D(SelfLoc, TargetLoc) > FMath::Square(MeleeSweepTriggerRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > GetMonsterVerticalTolerance()) return false;
	return HasUnobstructedCombatSight(Candidate) &&
		CanCloseGap(Candidate,MeleeSweepHitRange,MothStroke::Left.At(MeleeSweepHit1Time));
}

bool ACrimsonAntlerMoth::CanDiveTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (DiveCooldownLeft > 0.f || NormalAttackIntervalLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr)
	{
		if (Status->BlocksMovement()) return false;
	}

	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(Candidate, SelfLoc);
	const float DistSq2D = float(FVector::DistSquared2D(SelfLoc, TargetLoc));
	// Close fallback is only valid if there is physical travel left.
	const bool bBothCloseCooling = (AntlerRamCooldownLeft > 0.f && MeleeSweepCooldownLeft > 0.f);
	const float EffectiveMin = bBothCloseCooling ? 0.f : DiveMinRange;
	if (DistSq2D < FMath::Square(EffectiveMin) || DistSq2D > FMath::Square(DiveMaxRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > GetMonsterVerticalTolerance()) return false;
	return HasUnobstructedCombatSight(Candidate) &&
		HasDiveCorridorClearance(Candidate,(TargetLoc-SelfLoc).GetSafeNormal2D());
}

bool ACrimsonAntlerMoth::CanWingGustTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (WingGustCooldownLeft > 0.f || SkillGlobalCooldownLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;

	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(Candidate, SelfLoc);
	const float DistSq2D = float(FVector::DistSquared2D(SelfLoc, TargetLoc));
	if (DistSq2D < FMath::Square(WingGustMinRange) || DistSq2D > FMath::Square(WingGustMaxRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > GetMonsterVerticalTolerance() + 80.f) return false;
	return HasUnobstructedCombatSight(Candidate);
}

bool ACrimsonAntlerMoth::CanLullabyTarget(APawn* Candidate) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	if (LullabyCooldownLeft > 0.f || SkillGlobalCooldownLeft > 0.f) return false;
	if (!MonsterTargeting::IsLivingOpponent(Candidate)) return false;

	const FVector SelfLoc = GetActorLocation();
	const FVector TargetLoc = VillageDefenseCombat::Aim(Candidate, SelfLoc);
	const float DistSq2D = float(FVector::DistSquared2D(SelfLoc, TargetLoc));
	if (DistSq2D < FMath::Square(LullabyMinRange) || DistSq2D > FMath::Square(LullabyMaxRange)) return false;
	if (FMath::Abs(TargetLoc.Z - SelfLoc.Z) > 420.f) return false;
	return HasUnobstructedCombatSight(Candidate);
}

bool ACrimsonAntlerMoth::CanMonsterAttack(APawn* Candidate) const
{
	const UWorld* World = GetWorld();
	const double Now = World ? World->GetTimeSeconds() : 0.0;
	const FVector SelfLoc = GetActorLocation();
	const FVector CandLoc = IsValid(Candidate) ? Candidate->GetActorLocation() : FVector::ZeroVector;
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	const bool bCanAdvance=CanAdvance();
	if (World && bCanAdvance==bCachedCanAdvance && CachedCanAttackCandidate.Get() == Candidate && (Now - CachedCanAttackTime) < 0.05
		&& FVector::DistSquared2D(SelfLoc, CachedCanAttackSelfLoc) <= FMath::Square(35.f)
		&& FVector::DistSquared2D(CandLoc, CachedCanAttackTargetLoc) <= FMath::Square(35.f))
	{
		return bCachedCanAttackResult;
	}
	const bool bRes = CanAntlerRamTarget(Candidate)
		|| CanMeleeSweepTarget(Candidate)
		|| CanWingGustTarget(Candidate)
		|| CanLullabyTarget(Candidate)
		|| CanDiveTarget(Candidate);
	CachedCanAttackTime = Now;
	CachedCanAttackCandidate = Candidate;
	bCachedCanAdvance = bCanAdvance;
	CachedCanAttackSelfLoc = SelfLoc;
	CachedCanAttackTargetLoc = CandLoc;
	bCachedCanAttackResult = bRes;
	return bRes;
}

void ACrimsonAntlerMoth::BeginAttackCommonAuthority(APawn* Candidate, ECrimsonAntlerMothState AttackState)
{
	ActiveAttackTarget = Candidate;
	TrackedTarget = Candidate;
	bHit1Consumed = false;
	bHit2Consumed = false;
	bIceWallHitThisSwing = false;
	LastStrokeAge = 0.f;
	bStrokeLocked = false;
	LullabyWeakpointDamageTaken = 0.f;
	PendingMistZoneForwardDist = 560.f;
	ActiveSwingHitSet.Reset();
	CachedCanAttackTime = -10.0;

	const FVector TargetAim = IsValid(Candidate) ? VillageDefenseCombat::Aim(Candidate, GetActorLocation()) : (GetActorLocation() + GetActorForwardVector() * 200.f);
	FVector ToTarget = TargetAim - GetActorLocation();
	ToTarget.Z = 0.f;
	LockedAttackDir2D = ToTarget.IsNearlyZero() ? GetActorForwardVector().GetSafeNormal2D() : ToTarget.GetSafeNormal();
	if (LockedAttackDir2D.IsNearlyZero()) LockedAttackDir2D = FVector::ForwardVector;

	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->bOrientRotationToMovement = false;
	}
	SetState(AttackState, true);
	ForceNetUpdate();
}

void ACrimsonAntlerMoth::FinishAttackCommonAuthority(bool bWasNormalAttack)
{
	ActiveAttackTarget.Reset();
	ActiveSwingHitSet.Reset();
	CachedCanAttackTime = -10.0;
	if (bWasNormalAttack)
	{
		NormalAttackIntervalLeft = FMath::Max(NormalAttackIntervalLeft, NormalAttackInterval);
		// Brief 0.75s combat breather before chaining a special skill after normal melee
		SkillGlobalCooldownLeft = FMath::Max(SkillGlobalCooldownLeft, 0.75f);
	}
	else
	{
		// Brief 0.65s recovery breather after casting a special skill before melee follow-up
		NormalAttackIntervalLeft = FMath::Max(NormalAttackIntervalLeft, 0.65f);
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bOrientRotationToMovement = true;
	}
	SetState(TrackedTarget.IsValid() ? ECrimsonAntlerMothState::Chase : ECrimsonAntlerMothState::Idle, false);
	ForceNetUpdate();
	NotifyAIResumedFromActionAuthority();
}

bool ACrimsonAntlerMoth::TryStartMonsterAttack(APawn* Candidate)
{
	if (!HasAuthority() || !IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled())
	{
		return false;
	}

	// 1. Close attacks use the shared unarmed and tool distances.
	//    AntlerRam (frontal heavy gore) vs MeleeSweep (wide ±82° anti-flank 2-hit combo)
	const bool bCanRam   = CanAntlerRamTarget(Candidate);
	const bool bCanSweep = CanMeleeSweepTarget(Candidate);
	if (bCanRam || bCanSweep)
	{
		bool bFlanked = false;
		const FVector ToTarget2D = (VillageDefenseCombat::Aim(Candidate, GetActorLocation()) - GetActorLocation()).GetSafeNormal2D();
		if (!ToTarget2D.IsNearlyZero())
		{
			bFlanked = FVector::DotProduct(GetActorForwardVector().GetSafeNormal2D(), ToTarget2D) < 0.35f;
		}
		const bool bPickSweep = bCanSweep && (!bCanRam || bFlanked || bPreferSweepNext);
		if (bPickSweep)
		{
			bPreferSweepNext = false;
			// Commit CD + normal attack interval immediately ON START (zero-CD interrupt guard!)
			MeleeSweepCooldownLeft = MeleeSweepCooldown;
			NormalAttackIntervalLeft = NormalAttackInterval;
			BeginAttackCommonAuthority(Candidate, ECrimsonAntlerMothState::AttackMeleeSweep);
			return true;
		}
		bPreferSweepNext = true;
		AntlerRamCooldownLeft = AntlerRamCooldown;
		NormalAttackIntervalLeft = NormalAttackInterval;
		BeginAttackCommonAuthority(Candidate, ECrimsonAntlerMothState::AttackAntlerRam);
		return true;
	}

	// 2. Signature Skills (strict per-skill CD + shared SkillGlobalCooldown committed ON START):
	//    Prefer WingGust at mid range (520..1180 cm), Lullaby at mid-long range (760..1950 cm)!
	const bool bCanGust    = CanWingGustTarget(Candidate);
	const bool bCanLullaby = CanLullabyTarget(Candidate);
	if (bCanGust || bCanLullaby)
	{
		const float Dist2D = float(FVector::Dist2D(GetActorLocation(), VillageDefenseCombat::Aim(Candidate, GetActorLocation())));
		const bool bPickLullaby = bCanLullaby && (!bCanGust || Dist2D >= 1100.f);
		if (bPickLullaby)
		{
			LullabyCooldownLeft = LullabyCooldown;
			SkillGlobalCooldownLeft = SkillGlobalCooldown;
			BeginAttackCommonAuthority(Candidate, ECrimsonAntlerMothState::SkillLullaby);
			return true;
		}
		WingGustCooldownLeft = WingGustCooldown;
		SkillGlobalCooldownLeft = SkillGlobalCooldown;
		BeginAttackCommonAuthority(Candidate, ECrimsonAntlerMothState::AttackWingGust);
		return true;
	}

	// 3. Long-melee fallback with a bounded dive approach.
	if (CanDiveTarget(Candidate))
	{
		DiveCooldownLeft = DiveCooldown;
		NormalAttackIntervalLeft = NormalAttackInterval;
		BeginAttackCommonAuthority(Candidate, ECrimsonAntlerMothState::AttackDive);
		return true;
	}

	return false;
}

void ACrimsonAntlerMoth::FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds)
{
	if (!HasAuthority() || !IsValid(Candidate) || IsMonsterDead() || IsMonsterControlled() || IsAttackingState()) return;
	FaceAimPoint2D(VillageDefenseCombat::Aim(Candidate, GetActorLocation()), DeltaSeconds, 280.f);
}

void ACrimsonAntlerMoth::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	ActiveAttackTarget.Reset();
	ActiveSwingHitSet.Reset();
	CachedCanAttackTime = -10.0;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->bOrientRotationToMovement = false;
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}

	// Don't override an active Knockdown / DownedLoop with a shorter Hit/Stun
	if (IsMonsterKnockedDown())
	{
		ExtendMonsterKnockdownControl(Seconds);
		return;
	}

	const bool bStunReaction = (Seconds >= 0.85f)
		|| (Combat && (Combat->bStunned || Combat->StunSecondsRemaining() > 0.f || Combat->IsToughnessBroken()));
	ActiveControlDuration = FMath::Max(Seconds, bStunReaction ? 0.90f : HitReactDuration);
	SetState(bStunReaction ? ECrimsonAntlerMothState::Stun : ECrimsonAntlerMothState::Hit, true);
	ForceNetUpdate();
}

void ACrimsonAntlerMoth::CancelMonsterAttack()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	ActiveAttackTarget.Reset();
	ActiveSwingHitSet.Reset();
	CachedCanAttackTime = -10.0;
	if (IsAttackingState())
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->bOrientRotationToMovement = true;
		}
		SetState(TrackedTarget.IsValid() ? ECrimsonAntlerMothState::Chase : ECrimsonAntlerMothState::Idle, false);
		ForceNetUpdate();
	}
}

void ACrimsonAntlerMoth::FinishMonsterHitReaction()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (State == ECrimsonAntlerMothState::Hit || State == ECrimsonAntlerMothState::Stun)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->bOrientRotationToMovement = true;
		}
		SetState(TrackedTarget.IsValid() ? ECrimsonAntlerMothState::Chase : ECrimsonAntlerMothState::Idle, false);
		ForceNetUpdate();
		NotifyAIResumedFromActionAuthority();
	}
}

bool ACrimsonAntlerMoth::TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds)
{
	if (!HasAuthority() || IsMonsterDead()) return false;
	// Already knocked down / downed: smoothly extend remaining floor time instead of popping back to frame 0!
	if (IsMonsterKnockedDown())
	{
		ExtendMonsterKnockdownControl(DownSeconds > 0.f ? DownSeconds : DefaultDownLoopSeconds);
		return true;
	}
	ActiveAttackTarget.Reset();
	ActiveSwingHitSet.Reset();
	CachedCanAttackTime = -10.0;
	if (IsValid(Attacker)) TrackedTarget = Attacker;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->bOrientRotationToMovement = false;
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}

	const FVector HorizontalPush = FVector(LaunchVelocity.X, LaunchVelocity.Y, 0.f).GetClampedToMaxSize(280.f);
	if (!HorizontalPush.IsNearlyZero())
	{
		LaunchCharacter(HorizontalPush, true, false);
	}

	PendingDownSeconds = FMath::Clamp(DownSeconds > 0.f ? DownSeconds : DefaultDownLoopSeconds, 0.80f, 6.0f);
	ActiveControlDuration = KnockdownFallDuration;
	SetState(ECrimsonAntlerMothState::Knockdown, true);
	ForceNetUpdate();
	return true;
}

void ACrimsonAntlerMoth::ExtendMonsterKnockdownControl(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead() || Seconds <= 0.f) return;
	if (State == ECrimsonAntlerMothState::Knockdown)
	{
		PendingDownSeconds = FMath::Max(PendingDownSeconds, Seconds);
	}
	else if (State == ECrimsonAntlerMothState::DownedLoop)
	{
		ActiveControlDuration = FMath::Max(ActiveControlDuration, StateElapsed + Seconds);
	}
}

void ACrimsonAntlerMoth::TriggerStateForAudit(ECrimsonAntlerMothState DesiredState, APawn* InTarget, float DurationSeconds)
{
	if (!HasAuthority()) return;
	if (IsValid(InTarget))
	{
		TrackedTarget = InTarget;
		ActiveAttackTarget = InTarget;
	}
	if (DesiredState == ECrimsonAntlerMothState::Knockdown)
	{
		TryStartMonsterKnockdown(InTarget, FVector::ZeroVector, DurationSeconds);
		return;
	}
	if (DesiredState == ECrimsonAntlerMothState::Dead)
	{
		Health = 0.f;
		SetState(ECrimsonAntlerMothState::Dead, true);
		ForceNetUpdate();
		return;
	}
	if (DesiredState == ECrimsonAntlerMothState::AttackAntlerRam
		|| DesiredState == ECrimsonAntlerMothState::AttackMeleeSweep
		|| DesiredState == ECrimsonAntlerMothState::AttackDive
		|| DesiredState == ECrimsonAntlerMothState::AttackWingGust
		|| DesiredState == ECrimsonAntlerMothState::SkillLullaby)
	{
		BeginAttackCommonAuthority(InTarget ? InTarget : TrackedTarget.Get(), DesiredState);
		return;
	}
	ActiveControlDuration = FMath::Clamp(DurationSeconds, 0.5f, 8.0f);
	SetState(DesiredState, true);
	ForceNetUpdate();
}

// ============================================================================
// Combat Execution (Envelope-Aware Melee, Bounded Lunge, WingGust & Lullaby)
// ============================================================================
void ACrimsonAntlerMoth::StepBoundedMeleeLunge(const FVector& Direction,float Distance)
{
	if (!HasAuthority() || Distance<=KINDA_SMALL_NUMBER || !CanAdvance()) return;
	if (const auto* Sub = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
		Distance=Sub->ClampMeleeLungeDelta(this,ActiveAttackTarget.Get(),Direction,Distance,12.f);
	// Re-check moving barriers and edges between wind-up and contact. Never
	// accumulate blocked movement for a catch-up teleport on the next tick.
	const float Safe=AvailableStroke(ActiveAttackTarget.Get(),Direction,Distance,false);
	if (Safe>KINDA_SMALL_NUMBER) AddActorWorldOffset(Direction*Safe,true);
}

void ACrimsonAntlerMoth::ExecuteConeMeleeHit(
	float BaseReachCm,
	float MinSurfaceSwingCm,
	float HalfArcDeg,
	float DamageMultiplier,
	float DamageCap,
	float KnockbackSpeed,
	float KnockbackLift,
	bool bApplyBleed,
	uint8 SoundKind,
	TSet<TWeakObjectPtr<AActor>>& HitSet)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || IsMonsterDead()) return;

	const ECrimsonAntlerMothState EntryState = State;
	const FVector SelfLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	const float CosHalfArc = FMath::Cos(FMath::DegreesToRadians(FMath::Clamp(HalfArcDeg, 15.f, 175.f)));
	const UEntityContactSubsystem* ContactSub = World->GetSubsystem<UEntityContactSubsystem>();
	(void)DamageCap;
	const float RawDmg = FMath::Max(0.f, PhysicalAttack * DamageMultiplier);

	// Smash blocking player Ice Walls cleanly (once per swing — never multi-tick delete on multi-frame windows!)
	if (!bIceWallHitThisSwing)
	{
		if (APawn* Primary = ActiveAttackTarget.IsValid() ? ActiveAttackTarget.Get() : TrackedTarget.Get(); IsValid(Primary))
		{
			if (IceWallCombat::ApplyMelee(this, Primary, BaseReachCm, RawDmg, 0.35f))
			{
				bIceWallHitThisSwing = true;
				return;
			}
		}
	}

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, SelfLoc, BaseReachCm + 140.f, Opponents);

	for (APawn* Victim : Opponents)
	{
		if (!IsValid(Victim) || HitSet.Contains(Victim) || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		float BodyRadius = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyRadius, BodyHalfH);
		const FVector BodyLoc = VillageDefenseCombat::Aim(Victim, SelfLoc);

		const FVector ToV = BodyLoc - SelfLoc;
		if (FMath::Abs(ToV.Z) > GetMonsterVerticalTolerance()) continue;

		const float CenterDist2D = float(FVector::Dist2D(SelfLoc, BodyLoc));
		const float EffectiveReach = ContactSub
			? ContactSub->ComputeEnvelopeAwareHitReach(this, Victim, BaseReachCm, MinSurfaceSwingCm)
			: BaseReachCm;
		if (CenterDist2D > EffectiveReach) continue;

		const float EnvelopeGap = ContactSub
			? ContactSub->ComputeEnvelopeSurfaceGap(this, Victim)
			: FMath::Max(0.f, CenterDist2D - BodyRadius - 110.f);
		const FVector Dir2D = FVector(ToV.X, ToV.Y, 0.f).GetSafeNormal();
		if (EnvelopeGap > 85.f && !Dir2D.IsNearlyZero() && FVector::DotProduct(Fwd, Dir2D) < CosHalfArc)
		{
			continue;
		}
		if (!HasUnobstructedCombatSight(Victim, &Opponents)) continue;

		HitSet.Add(Victim);

		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector PushDir = Dir2D.IsNearlyZero() ? Fwd : Dir2D;
		const FVector ContactPt = BodyLoc + FVector(0.f, 0.f, 24.f) - PushDir * FMath::Min(22.f, BodyRadius * 0.5f);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -PushDir);
		Hit.TraceStart = SelfLoc + FVector(0.f, 0.f, 65.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, RawDmg, PushDir, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
		// Synchronous parry, stun, or death may interrupt our attack inside ApplyPointDamage!
		if (State != EntryState || IsMonsterDead()) return;

		// A lethal hit also makes contact. Preserve the living-target guard for bleed and knockback.
		if (Vitals ? Vitals->Health < HealthBefore : Applied > 0.f)
			NotifyMothContact(ContactPt, SoundKind);
		const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (bLanded)
		{
			if (IsValid(Victim) && !MonsterTargeting::IsDownedArtisan(Victim))
			{
				if (bApplyBleed && !CombatControl::IsImmune(Victim))
				{
					if (UCombatStatusFormula* VStatus = UCombatStatusFormula::GetOrAdd(Victim))
					{
						VStatus->AddBleeding(this, 1);
					}
				}
				if (KnockbackSpeed > 0.f && !CombatControl::IsImmune(Victim))
				{
					if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
					{
						VictimChar->LaunchCharacter(PushDir * KnockbackSpeed + FVector(0.f, 0.f, KnockbackLift), true, KnockbackLift > 10.f);
					}
				}
			}
		}
	}
}

bool ACrimsonAntlerMoth::ClearFieldPath(const FVector& Origin, APawn* Victim, const TArray<APawn*>& Others) const
{
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MothFieldVisibility),false,this);
	for (APawn* Other : Others)
	{
		Query.AddIgnoredActor(Other);
		if (const APawn* Body = MonsterTargeting::ContactBody(Other)) Query.AddIgnoredActor(Body);
	}
	FHitResult Hit;
	return !MagicOcclusion::TraceBlocker(GetWorld(), Origin, VillageDefenseCombat::Aim(Victim,Origin), Query, Hit, this);
}

void ACrimsonAntlerMoth::ReleaseFront(uint8 Kind, float EventTime)
{
	const bool bSong = Kind == 3;
	const double Now = CurrentSyncedServerTime();
	const float Rate = FMath::Max(0.25f, ActionRateForState(State));
	Front.Kind = Kind;
	Front.Start = Now - FMath::Max(0.f, (MotionAge() - EventTime) / Rate);
	Front.Origin = GetActorLocation();
	Front.Yaw = GetActorRotation().Yaw;
	Front.Radius = bSong ? LullabyWaveRange : WingGustConeRange * (Kind==2 ? .90f : 1.f);
	Front.HalfAngle = bSong ? LullabyHalfArcDeg : WingGustHalfArcDeg * (Kind==2 ? .92f : 1.f);
	Front.Duration = bSong ? MothStroke::SongTravel : MothStroke::GustTravel;
	LastWaveReach = -1.f;
	WaveHits.Reset();

	if (Kind == 1)
	{
		// Pin the field once, on the same bearing as the released wind. Obstructions
		// between the caster and the prediction stop the cloud on the near side.
		const FVector Direction = FRotator(0,Front.Yaw,0).Vector();
		float Distance = FMath::Clamp(PendingMistZoneForwardDist,0.f,Front.Radius);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(MothPollenCast),false,this);
		TArray<APawn*> Others;
		MonsterTargeting::GatherAreaOpponents(GetWorld(),Front.Origin,Distance+140.f,Others);
		for (APawn* Other : Others)
		{
			Query.AddIgnoredActor(Other);
			if (const APawn* Body = MonsterTargeting::ContactBody(Other)) Query.AddIgnoredActor(Body);
		}
		FHitResult Block;
		if (MagicOcclusion::TraceBlocker(GetWorld(),Front.Origin,Front.Origin+Direction*Distance,Query,Block,this))
			Distance = FMath::Max(0.f,float(Block.Distance)-15.f);
		FVector Center = Front.Origin+Direction*Distance;
		FHitResult Floor;
		if (GetWorld()->LineTraceSingleByObjectType(Floor,Center+FVector(0,0,60),Center-FVector(0,0,380),
			FCollisionObjectQueryParams(ECC_WorldStatic),Query) && Floor.ImpactNormal.Z > .5f)
			Center.Z = Floor.ImpactPoint.Z+115.f;
		Pollen.Kind = 4;
		Pollen.Origin = Center;
		Pollen.Start = Front.Start + Front.Duration*Distance/FMath::Max(1.f,Front.Radius);
		Pollen.Duration = WingGustMistDuration;
		Pollen.Radius = WingGustMistRadius;
		MistTicks = 0;
	}
	ForceNetUpdate();
	TickFrontAuthority();
}

void ACrimsonAntlerMoth::TickFrontAuthority()
{
	if (!Front.Kind || IsMonsterDead()) return;
	const bool bSong = Front.Kind==3;
	const bool bReturn = Front.Kind==2;
	const float Reach = Front.Reach(CurrentSyncedServerTime());
	if (Reach <= LastWaveReach) return;
	const float Previous = LastWaveReach;
	LastWaveReach = Reach;
	const FVector Source = Front.Origin;
	const FVector Forward = FRotator(0,Front.Yaw,0).Vector();
	const float CosArc = FMath::Cos(FMath::DegreesToRadians(Front.HalfAngle));
	const float Multiplier = bSong ? LullabyDamageMultiplier :
		(bReturn ? WingGustFollowupDamageMultiplier : WingGustPrimaryDamageMultiplier);
	const float RawDamage = FMath::Max(0.f, MagicAttack * Multiplier);
	TArray<APawn*> Targets;
	MonsterTargeting::GatherAreaOpponents(GetWorld(),Source,Reach+120.f,Targets);
	for (APawn* Victim : Targets)
	{
		if (!MonsterTargeting::IsLivingOpponent(Victim) || WaveHits.Contains(Victim)) continue;
		const FVector P = VillageDefenseCombat::Aim(Victim,Source);
		const FVector Delta = P-Source;
		const float Distance = float(Delta.Size2D());
		// Sweep the entire newly travelled band. Allow a pawn radius on the
		// trailing edge to catch movement toward the wave between server ticks.
		if (Distance>Reach || Distance+52.f<Previous || FMath::Abs(Delta.Z)>(bSong?420.f:GetMonsterVerticalTolerance()+80.f)) continue;
		const FVector Dir = Distance>1.f ? Delta.GetSafeNormal2D() : Forward;
		if (FVector::DotProduct(Forward,Dir)<CosArc || !ClearFieldPath(Source,Victim,Targets)) continue;
		WaveHits.Add(Victim);
		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float Before = Vitals ? Vitals->Health : 0.f;
		FHitResult Hit(Victim,Cast<UPrimitiveComponent>(Victim->GetRootComponent()),P+FVector(0,0,26),-Dir);
		Hit.TraceStart=Source;
		Hit.TraceEnd=P;
		const float Applied = UGameplayStatics::ApplyPointDamage(Victim,RawDamage,Dir,Hit,GetController(),this,UStatusMagicDamage::StaticClass());
		if (IsMonsterDead()) return;
		if (!IsValid(Victim) || (Vitals ? (Vitals->IsDead() || Vitals->Health>=Before) : Applied<=0.f)
			|| MonsterTargeting::IsDownedArtisan(Victim) || CombatControl::IsImmune(Victim)) continue;
		if (UCombatStatusFormula* Status=UCombatStatusFormula::GetOrAdd(Victim))
		{
			if (bSong)
			{
				Status->AddStun(LullabyStunSeconds);
				Status->AddSlow(LullabySlowSeconds,LullabySlowPercent);
				Status->AddWeakness(2);
				if (Victim->IsPlayerControlled()) MulticastMothExposure(Victim,true);
			}
			else Status->AddSlow(WingGustSlowSeconds,WingGustSlowPercent);
		}
		if (ACharacter* Character=Cast<ACharacter>(Victim))
		{
			const float Push = bSong ? 290.f : WingGustKnockbackSpeed*(bReturn?.50f:1.f);
			Character->LaunchCharacter(Dir*Push+FVector(0,0,bSong?80:110),true,!bSong);
		}
	}
	if (Reach>=Front.Radius)
	{
		Front.Kind=0;
		WaveHits.Reset();
	}
}

void ACrimsonAntlerMoth::TickMistZoneAuthority(float DeltaSeconds)
{
	if (!Pollen.Kind || IsMonsterDead()) return;
	const float Age=Pollen.Age(CurrentSyncedServerTime());
	if (Age>=Pollen.Duration) { Pollen.Kind=0; return; }
	if (Age < (MistTicks+1)*FMath::Max(.1f,WingGustMistTickInterval)) return;
	++MistTicks;
	const FVector Center=Pollen.Origin;
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(),Center,Pollen.Radius,Opponents);
	for (APawn* Victim : Opponents)
	{
		if (!MonsterTargeting::IsLivingOpponent(Victim) || MonsterTargeting::IsDownedArtisan(Victim) || CombatControl::IsImmune(Victim)) continue;
		const FVector Delta=VillageDefenseCombat::Aim(Victim,Center)-Center;
		if (FMath::Abs(Delta.Z)>220.f || Delta.SizeSquared2D()>FMath::Square(Pollen.Radius) || !ClearFieldPath(Center,Victim,Opponents)) continue;
		if (UCombatStatusFormula* Status=UCombatStatusFormula::GetOrAdd(Victim))
		{
			Status->AddSlow(1.8f,.30f);
			Status->AddWeakness(1);
			if (Victim->IsPlayerControlled()) MulticastMothExposure(Victim,false);
		}
		const float MistTickDmg = FMath::Max(0.f, MagicAttack * WingGustMistTickDamageMultiplier);
		if (MistTickDmg > 0.f)
			UGameplayStatics::ApplyDamage(Victim, MistTickDmg, GetController(), this, UStatusMagicDamage::StaticClass());
	}
}

void ACrimsonAntlerMoth::TickAttackAntlerRam(float DeltaSeconds)
{
	const float ClipAge = MotionAge();
	APawn* AimTarget = ActiveAttackTarget.IsValid() ? ActiveAttackTarget.Get() : TrackedTarget.Get();
	// Lock at the start of the accelerating stroke.
	if (ClipAge < 0.36f && IsValid(AimTarget))
	{
		const FVector InterceptPt = ResolveStrokeAim(AimTarget,false);
		FaceAimPoint2D(InterceptPt, DeltaSeconds, 260.f);
		LockedAttackDir2D = GetActorForwardVector().GetSafeNormal2D();
	}
	const float Previous = LastStrokeAge;
	LastStrokeAge = ClipAge;
	const auto Stroke=MothStroke::Ram(AntlerRamLungeSpeed);
	StepBoundedMeleeLunge(LockedAttackDir2D,Stroke.At(ClipAge)-Stroke.At(Previous));
	if (ClipAge >= AntlerRamHitStart && Previous < AntlerRamHitEnd)
	{
		ExecuteConeMeleeHit(
			AntlerRamHitRange, 140.f, AntlerRamHalfArcDeg,
			AntlerRamDamageMultiplier, 54.f,
			AntlerRamKnockbackSpeed, AntlerRamKnockbackLift,
			false, 0, ActiveSwingHitSet);
		if (State != ECrimsonAntlerMothState::AttackAntlerRam) return;
	}
	if (ClipAge >= AntlerRamDuration)
	{
		FinishAttackCommonAuthority(true);
	}
}

void ACrimsonAntlerMoth::TickAttackMeleeSweep(float DeltaSeconds)
{
	const float ClipAge = MotionAge();
	const float Rate = FMath::Max(0.25f, ActionRateForState(State));
	APawn* AimTarget = ActiveAttackTarget.IsValid() ? ActiveAttackTarget.Get() : TrackedTarget.Get();
	if (ClipAge < 0.30f && IsValid(AimTarget))
	{
		const FVector PredAim = ResolveAimPoint(AimTarget,FMath::Max(0.f,MeleeSweepHit1Time-ClipAge)/Rate,150.f,.65f);
		FaceAimPoint2D(PredAim, DeltaSeconds, 310.f);
		LockedAttackDir2D = GetActorForwardVector().GetSafeNormal2D();
	}
	else if (ClipAge >= 0.52f && ClipAge < 0.70f && IsValid(AimTarget))
	{
		// Re-track with short velocity lead between sweep 1 and sweep 2
		const FVector PredAim = ResolveAimPoint(AimTarget,FMath::Max(0.f,MeleeSweepHit2Time-ClipAge)/Rate,170.f,.68f);
		FaceAimPoint2D(PredAim, DeltaSeconds, 290.f);
		LockedAttackDir2D = GetActorForwardVector().GetSafeNormal2D();
	}

	// Mild forward glide into Hit 1 (~45 cm) and bounded follow-up step before Hit 2 (~85 cm) so Hit 1 never breaks combo reach!
	const float Previous=LastStrokeAge;
	LastStrokeAge=ClipAge;
	const auto Step=[](float Age){return MothStroke::Left.At(Age)+MothStroke::Right.At(Age);};
	StepBoundedMeleeLunge(LockedAttackDir2D,Step(ClipAge)-Step(Previous));

	if (!bHit1Consumed && ClipAge >= MeleeSweepHit1Time)
	{
		bHit1Consumed = true;
		bIceWallHitThisSwing = false;
		ActiveSwingHitSet.Reset();
		// Gentle Hit 1 stagger push (150 cm/s) keeps victim inside Hit 2 finisher range!
		ExecuteConeMeleeHit(
			MeleeSweepHitRange, 220.f, MeleeSweepHalfArcDeg,
			MeleeSweepHit1DamageMultiplier, 44.f,
			150.f, 55.f, false, 1, ActiveSwingHitSet);
		if (State != ECrimsonAntlerMothState::AttackMeleeSweep) return;
	}
	if (!bHit2Consumed && ClipAge >= MeleeSweepHit2Time)
	{
		bHit2Consumed = true;
		bIceWallHitThisSwing = false;
		ActiveSwingHitSet.Reset();
		ExecuteConeMeleeHit(
			MeleeSweepHitRange + 30.f, 250.f, MeleeSweepHalfArcDeg,
			MeleeSweepHit2DamageMultiplier, 52.f,
			440.f, 135.f, false, 2, ActiveSwingHitSet);
		if (State != ECrimsonAntlerMothState::AttackMeleeSweep) return;
	}
	if (ClipAge >= MeleeSweepDuration)
	{
		FinishAttackCommonAuthority(true);
	}
}

void ACrimsonAntlerMoth::TickAttackDive(float DeltaSeconds)
{
	const float ClipAge = MotionAge();
	APawn* AimTarget = ActiveAttackTarget.IsValid() ? ActiveAttackTarget.Get() : TrackedTarget.Get();
	// Wall-clamped intercept. Commit to the descent at 0.40 s clip time.
	if (ClipAge < 0.40f && IsValid(AimTarget))
	{
		const FVector InterceptPt = ResolveStrokeAim(AimTarget,true);
		FaceAimPoint2D(InterceptPt, DeltaSeconds, 260.f);
		LockedAttackDir2D = GetActorForwardVector().GetSafeNormal2D();
	}
	// Integrate the contact stroke, not speed * whole frames. Crest at f20,
	// accelerate into the rake and brake progressively over the wing flare.
	const float Previous=LastStrokeAge;
	LastStrokeAge=ClipAge;
	const auto Stroke=MothStroke::Dive(DiveLungeSpeed);
	if (!CanAdvance() && Previous<DiveHitEnd)
	{
		CancelMonsterAttack();
		NotifyAIResumedFromActionAuthority();
		return;
	}
	if (!bStrokeLocked && ClipAge>=Stroke.Start)
	{
		bStrokeLocked=true;
		if (!HasDiveCorridorClearance(AimTarget,LockedAttackDir2D))
		{
			// No silent turn toward a dodging player. Abort and let the BT route
			// around new scenery instead of attacking into a wall.
			CancelMonsterAttack();
			NotifyAIResumedFromActionAuthority();
			return;
		}
		ForceNetUpdate();
	}
	const float ContactAge=FMath::Min(ClipAge,DiveHitEnd);
	if(Previous<DiveHitEnd)
		StepBoundedMeleeLunge(LockedAttackDir2D,Stroke.At(ContactAge)-Stroke.At(Previous));
	if (ClipAge >= DiveHitStart && Previous < DiveHitEnd)
	{
		ExecuteConeMeleeHit(
			DiveHitRange, 210.f, DiveHalfArcDeg,
			DiveDamageMultiplier, 56.f,
			380.f, 125.f, true, 0, ActiveSwingHitSet);
		if (State != ECrimsonAntlerMothState::AttackDive) return;
	}
	if (ClipAge>DiveHitEnd)
		StepBoundedMeleeLunge(LockedAttackDir2D,Stroke.At(ClipAge)-Stroke.At(FMath::Max(Previous,DiveHitEnd)));
	if (ClipAge >= DiveDuration)
	{
		FinishAttackCommonAuthority(true);
	}
}

void ACrimsonAntlerMoth::TickAttackWingGust(float DeltaSeconds)
{
	const float ClipAge = MotionAge();
	const float Rate = FMath::Max(0.25f, ActionRateForState(State));
	APawn* AimTarget = ActiveAttackTarget.IsValid() ? ActiveAttackTarget.Get() : TrackedTarget.Get();
	// Lock both wind fronts and the pollen bearing before release.
	if (ClipAge < WingGustPrimaryHitTime-MothStroke::GustDodge && IsValid(AimTarget))
	{
		const float Travel = MothStroke::GustTravel*float(FVector::Dist2D(GetActorLocation(),AimTarget->GetActorLocation()))/FMath::Max(1.f,WingGustConeRange);
		const float LeadSec = FMath::Clamp((WingGustPrimaryHitTime-ClipAge)/Rate+Travel, .12f, 1.0f);
		const FVector PredAim = ResolveAimPoint(AimTarget, LeadSec, 340.f, 0.80f);
		FaceAimPoint2D(PredAim, DeltaSeconds, 240.f);
		PendingMistZoneForwardDist = FMath::Clamp(
			float(FVector::Dist2D(GetActorLocation(), PredAim)),
			380.f,
			FMath::Max(420.f, WingGustConeRange - 180.f));
	}
	if (!bHit1Consumed && ClipAge >= WingGustPrimaryHitTime)
	{
		bHit1Consumed = true;
		ReleaseFront(1,WingGustPrimaryHitTime);
		if (State != ECrimsonAntlerMothState::AttackWingGust) return;
	}
	if (!bHit2Consumed && ClipAge >= WingGustFollowupHitTime)
	{
		bHit2Consumed = true;
		ReleaseFront(2,WingGustFollowupHitTime);
		if (State != ECrimsonAntlerMothState::AttackWingGust) return;
	}
	if (ClipAge >= WingGustDuration)
	{
		FinishAttackCommonAuthority(false);
	}
}

void ACrimsonAntlerMoth::TickSkillLullaby(float DeltaSeconds)
{
	const float ClipAge = MotionAge();
	const float Rate = FMath::Max(0.25f, ActionRateForState(State));
	APawn* AimTarget = ActiveAttackTarget.IsValid() ? ActiveAttackTarget.Get() : TrackedTarget.Get();
	// Smooth velocity-lead tracking during channel, locking direction 0.21s clip time before shockwave release for fair player sidestepping!
	if (ClipAge < (LullabyReleaseTime - 0.21f) && IsValid(AimTarget))
	{
		const float Travel = MothStroke::SongTravel*float(FVector::Dist2D(GetActorLocation(),AimTarget->GetActorLocation()))/FMath::Max(1.f,LullabyWaveRange);
		const float LeadSec = FMath::Clamp((LullabyReleaseTime-ClipAge)/Rate+Travel,.20f,1.15f);
		const FVector PredAim = ResolveAimPoint(AimTarget, LeadSec, 380.f, 0.72f);
		FaceAimPoint2D(PredAim, DeltaSeconds, 180.f);
	}
	if (!bHit1Consumed && ClipAge >= LullabyReleaseTime)
	{
		bHit1Consumed = true;
		ReleaseFront(3,LullabyReleaseTime);
		if (State != ECrimsonAntlerMothState::SkillLullaby) return;
	}
	if (ClipAge >= LullabyDuration)
	{
		FinishAttackCommonAuthority(false);
	}
}

void ACrimsonAntlerMoth::TickAuthorityState(float DeltaSeconds)
{
	// Decrement all per-attack CDs & global cadence intervals; invalidate CanMonsterAttack cache on any CD expiry!
	auto TickCD = [&](float& CD)
	{
		if (CD > 0.f)
		{
			CD = FMath::Max(0.f, CD - DeltaSeconds);
			if (CD <= 0.f) CachedCanAttackTime = -10.0;
		}
	};
	TickCD(NormalAttackIntervalLeft);
	TickCD(SkillGlobalCooldownLeft);
	TickCD(AntlerRamCooldownLeft);
	TickCD(MeleeSweepCooldownLeft);
	TickCD(DiveCooldownLeft);
	TickCD(WingGustCooldownLeft);
	TickCD(LullabyCooldownLeft);

	TickFrontAuthority();
	TickMistZoneAuthority(DeltaSeconds);

	if (IsMonsterDead()) return;

	const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr;
	const bool bBound=Status && Status->BlocksMovement();
	if (bBound!=bBoundLastTick)
	{
		bBoundLastTick=bBound;
		CachedCanAttackTime=-10.;
		if (auto* Move=GetCharacterMovement())
		{
			if (bBound)
			{
				if (auto* AI=Cast<AMonsterAIController>(GetController())) AI->StopMovement();
				Move->StopMovementImmediately();
				Move->MaxWalkSpeed=0.f;
				ConsumeMovementInputVector();
			}
			else
			{
				Move->MaxWalkSpeed=(State==ECrimsonAntlerMothState::Returning?PatrolWalkSpeed:ChaseMoveSpeed)*
					(Status?FMath::Clamp(Status->MovementMultiplier(),.15f,1.5f):1.f);
				NotifyAIResumedFromActionAuthority();
			}
		}
	}
	// A root blocks travel but retains in-place attacks. Freeze pauses the action.
	if (Status && (Status->IsFrozen() || Status->IsPetrified()))
	{
		return;
	}

	switch (State)
	{
	case ECrimsonAntlerMothState::AttackAntlerRam:  TickAttackAntlerRam(DeltaSeconds);  break;
	case ECrimsonAntlerMothState::AttackMeleeSweep: TickAttackMeleeSweep(DeltaSeconds); break;
	case ECrimsonAntlerMothState::AttackDive:       TickAttackDive(DeltaSeconds);       break;
	case ECrimsonAntlerMothState::AttackWingGust:   TickAttackWingGust(DeltaSeconds);   break;
	case ECrimsonAntlerMothState::SkillLullaby:     TickSkillLullaby(DeltaSeconds);     break;
	case ECrimsonAntlerMothState::Hit:
	case ECrimsonAntlerMothState::Stun:
		{
			const bool bStillControlled = (Combat && (Combat->StunSecondsRemaining() > 0.f || Combat->IsImmobileReaction()))
				|| (Status && Status->IsStunned());
			if (StateElapsed >= ActiveControlDuration && !bStillControlled)
			{
				FinishMonsterHitReaction();
			}
		}
		break;
	case ECrimsonAntlerMothState::Knockdown:
		if (MotionAge() >= KnockdownFallDuration)
		{
			ActiveControlDuration = PendingDownSeconds;
			SetState(ECrimsonAntlerMothState::DownedLoop, true);
			ForceNetUpdate();
		}
		break;
	case ECrimsonAntlerMothState::DownedLoop:
		if (StateElapsed >= ActiveControlDuration)
		{
			ActiveControlDuration = KnockdownRecoverDuration;
			SetState(ECrimsonAntlerMothState::KnockdownRecover, true);
			ForceNetUpdate();
		}
		break;
	case ECrimsonAntlerMothState::KnockdownRecover:
		if (MotionAge() >= KnockdownRecoverDuration)
		{
			if (UCharacterMovementComponent* Move = GetCharacterMovement())
			{
				Move->bOrientRotationToMovement = true;
			}
			SetState(TrackedTarget.IsValid() ? ECrimsonAntlerMothState::Chase : ECrimsonAntlerMothState::Idle, false);
			ForceNetUpdate();
			NotifyAIResumedFromActionAuthority();
		}
		break;
	default:
		break;
	}
}

// ============================================================================
// State Replication, Client VFX & Tick
// ============================================================================
void ACrimsonAntlerMoth::SetState(ECrimsonAntlerMothState NewState, bool bForceRestart)
{
	if (State == NewState && !bForceRestart) return;

	// Death has an airborne entry and a grounded tail in the same sequence.
	// Replicate its adjusted origin (converted from clip seconds via ActionRate) so a joining client never replays the fall.
	float EntryClipAge = 0.f;
	if (NewState == ECrimsonAntlerMothState::Dead)
	{
		if (State == ECrimsonAntlerMothState::DownedLoop)
			EntryClipAge = .94f;
		else if (State == ECrimsonAntlerMothState::Knockdown)
		{
			const float Fall = MotionAge() / FMath::Max(.01f, KnockdownFallDuration);
			EntryClipAge = Fall >= 29.f / 72.f ? .94f : Fall * (72.f / 29.f) * .60f;
		}
		else if (State == ECrimsonAntlerMothState::KnockdownRecover)
		{
			const float Rise = MotionAge() / FMath::Max(.01f, KnockdownRecoverDuration);
			EntryClipAge = Rise <= .20f ? .94f : .60f * (1.f - FMath::SmoothStep(.20f, .48f, Rise));
		}
	}
	const float EntryRealAge = EntryClipAge / FMath::Max(0.25f, ActionRateForState(NewState));
	StateRep.bBrokenSong = NewState==ECrimsonAntlerMothState::Knockdown && IsLullabyChestExposed()
		&& LullabyWeakpointDamageTaken>=LullabyInterruptDamageThreshold;
	State = NewState;
	StateRep.State = NewState;
	++StateRep.Serial;
	SoundedStrikes = 0;
	StateRep.StartServerTime = CurrentSyncedServerTime() - EntryRealAge;
	StateElapsed = EntryRealAge;
	StateRep.PausedAge=-1.f;
	ApplyStatePresentation(bForceRestart, EntryClipAge);
	if (NewState == ECrimsonAntlerMothState::Hit && HasAuthority()) NotifyMothHurt();
}

void ACrimsonAntlerMoth::OnRep_StateRep()
{
	const bool bTransition = StateRep.Serial != LastAppliedStateSerial || State != StateRep.State;
	State = StateRep.State;
	StateElapsed = StateRep.PausedAge>=0.f ? StateRep.PausedAge : StateRep.Serial ?
		FMath::Clamp(float(CurrentSyncedServerTime()-StateRep.StartServerTime),0.f,15.f) : 0.f;
	if (bTransition) ApplyStatePresentation(true, MotionAge());
}

void ACrimsonAntlerMoth::MulticastMothExposure_Implementation(APawn* Victim,bool bSong)
{
	if (IsMothDedicatedServerRuntime(this) || !IsValid(Victim) || !Victim->IsLocallyControlled()) return;
	const auto* PC=Cast<APlayerController>(Victim->GetController());
	APlayerCameraManager* Manager=PC ? PC->PlayerCameraManager.Get() : nullptr;
	if (!Manager || Manager->GetViewTarget()!=Victim) return;
	auto* Effect=Manager->FindCameraModifierByClass(UMothExposure::StaticClass());
	if (!Effect) Effect=Manager->AddNewCameraModifier(UMothExposure::StaticClass());
	if (auto* Cue=Cast<UMothExposure>(Effect)) Cue->Pulse(Victim,bSong);
}

void ACrimsonAntlerMoth::ApplyStatePresentation(bool bForceRestart, float InitialAgeSeconds)
{
	LastAppliedStateSerial = StateRep.Serial;
	// Keep short contact beats at the mesh tick rate. Distant meshes still
	// use the monster budget and clients retain visibility-based evaluation.
	if (USkeletalMeshComponent* Body = GetMesh())
	{
		const bool bContact = State == ECrimsonAntlerMothState::Knockdown
			|| State == ECrimsonAntlerMothState::KnockdownRecover
			|| State == ECrimsonAntlerMothState::Dead;
		Body->bEnableUpdateRateOptimizations = !bContact && !IsAttackingState();
	}

	if (State == ECrimsonAntlerMothState::Dead)
	{
		StartDeathPresentation(InitialAgeSeconds);
		return;
	}

	// Drive AnimInstance on BOTH clients and Authority (so Dedicated Server PhysicsAsset hitboxes track Knockdown / Lullaby!)
	if (UCrimsonAntlerMothAnimInstance* Anim = GetMothAnim())
	{
		const bool bGroundSeam = State == ECrimsonAntlerMothState::DownedLoop || State == ECrimsonAntlerMothState::KnockdownRecover;
		const float BlendSec = (InitialAgeSeconds > 0.25f)
			? 0.f
			: (bGroundSeam ? .065f : (State == ECrimsonAntlerMothState::Hit || State == ECrimsonAntlerMothState::Knockdown) ? .09f : .14f);
		Anim->TransitionToState(ToMothAnimState(State), BlendSec, InitialAgeSeconds);
	}
}

void ACrimsonAntlerMoth::StartDeathPresentation(float InitialAgeSeconds)
{
	if (bDeathPresentationStarted) return;
	bDeathPresentationStarted = true;
	Front.Kind=Pollen.Kind=0;
	WaveHits.Reset();
	if (Filament) Filament->Clear();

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

	if (IsMothDedicatedServerRuntime(this))
	{
		if (GetMesh())
		{
			GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			GetMesh()->SetComponentTickEnabled(false);
		}
		SetActorTickEnabled(false);
		return;
	}

	if (GetMesh())
	{
		GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (UCrimsonAntlerMothAnimInstance* Anim = GetMothAnim())
	{
		Anim->SetControlFrozen(false);
		const bool bLateSettledCorpse = InitialAgeSeconds >= 2.15f;
		const float DeathLen = Anim->GetStateClipLength(ECrimsonAntlerMothAnimState::Death);
		Anim->TransitionToState(
			ECrimsonAntlerMothAnimState::Death,
			bLateSettledCorpse ? 0.f : (InitialAgeSeconds >= .60f ? .19f : .105f),
			bLateSettledCorpse ? FMath::Max(0.f, DeathLen - 0.002f) : InitialAgeSeconds);
		if (bLateSettledCorpse && GetMesh())
		{
			// Late-join settled corpse: evaluate final floor pose once then freeze tick immediately!
			GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			GetMesh()->TickAnimation(0.f, false);
			GetMesh()->RefreshBoneTransforms();
			GetMesh()->bPauseAnims = true;
			GetMesh()->SetComponentTickEnabled(false);
			SetActorTickEnabled(false);
		}
	}
}

void ACrimsonAntlerMoth::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);

	const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : nullptr;
	// Never freeze a dead Moth mid-air if killed while Frozen / Petrified!
	// Late observers also need the anchored pause age while falling, struggling or
	// rising. Keep authoritative reaction durations on the original bounded delta.
	const bool bAttackClock = IsAttackingState();
	const bool bPoseClock = bAttackClock || State == ECrimsonAntlerMothState::Hit ||
		State == ECrimsonAntlerMothState::Stun || State == ECrimsonAntlerMothState::Knockdown ||
		State == ECrimsonAntlerMothState::DownedLoop || State == ECrimsonAntlerMothState::KnockdownRecover;
	const bool bFrozenControl = !HasAuthority() && bPoseClock && StateRep.Serial
		? StateRep.PausedAge>=0.f : !IsMonsterDead() && Status && (Status->IsFrozen() || Status->IsPetrified());

	if (HasAuthority() && bPoseClock)
	{
		const bool bPaused=StateRep.PausedAge>=0.f;
		if (bPaused!=bFrozenControl)
		{
			StateRep.PausedAge=bFrozenControl?StateElapsed:-1.f;
			StateRep.StartServerTime=CurrentSyncedServerTime()-StateElapsed;
			ForceNetUpdate();
		}
		if (!bFrozenControl)
		{
			// Integrate at most one bounded step across a hitch, then rebase
			// the remote clock rather than letting clients run ahead forever.
			const float Age=float(CurrentSyncedServerTime()-StateRep.StartServerTime);
			StateElapsed = bAttackClock ? FMath::Clamp(Age,StateElapsed,StateElapsed+.10f) : StateElapsed + Dt;
			if (bAttackClock ? Age-StateElapsed>.001f : FMath::Abs(Age-StateElapsed) > .05f)
			{
				StateRep.StartServerTime=CurrentSyncedServerTime()-StateElapsed;
				ForceNetUpdate();
			}
		}
	}
	else if (!HasAuthority() && bPoseClock && StateRep.Serial)
	{
		// The replicated action clock owns the pose. A status update can
		// arrive on a different packet from the pause or resume.
		StateElapsed=StateRep.PausedAge>=0.f ? StateRep.PausedAge :
			FMath::Clamp(float(CurrentSyncedServerTime()-StateRep.StartServerTime),0.f,15.f);
	}
	else if (!bFrozenControl) StateElapsed+=Dt;

	if (HasAuthority())
	{
		TickAuthorityState(Dt);
		if (!bFrozenControl && !IsMonsterDead()) UpdateMothAlert();
	}

	if (IsMothDedicatedServerRuntime(this))
	{
		// Keep Freeze/Petrify pause synchronized on Dedicated Server hitboxes without running client VFX/procedural overlays
		if (UCrimsonAntlerMothAnimInstance* Anim = GetMothAnim())
		{
			Anim->SetControlFrozen(bFrozenControl);
		}
		return;
	}

	if (Filament && !Filament->IsComponentTickEnabled() && !IsMonsterDead())
	{
		const bool FieldActive=(Front.Kind && Front.Alive(CurrentSyncedServerTime())) ||
			(Pollen.Kind && Pollen.Alive(CurrentSyncedServerTime()));
		if (IsAttackingState() || FieldActive || (StateRep.bBrokenSong && MotionAge()<.35f))
			Filament->SetComponentTickEnabled(true);
	}

	// Freeze / Petrify presentation sync (always restores seamlessly once control expires — never sticks at play rate 0!)
	if (UCrimsonAntlerMothAnimInstance* Anim = GetMothAnim())
	{
		Anim->SetControlFrozen(bFrozenControl);

		const float Speed2D = float(GetVelocity().Size2D());
		SmoothedSpeed2D = FMath::FInterpTo(SmoothedSpeed2D, Speed2D, Dt, 10.f);
		const float CurYaw = float(GetActorRotation().Yaw);
		const float YawRate = (bHasPrevYaw && Dt > KINDA_SMALL_NUMBER)
			? (FMath::FindDeltaAngleDegrees(PrevYawDeg, CurYaw) / Dt)
			: 0.f;
		PrevYawDeg = CurYaw;
		bHasPrevYaw = true;

		Anim->UpdateLocomotionMetrics(SmoothedSpeed2D, YawRate, State == ECrimsonAntlerMothState::Chase, Dt);
		if (TrackedTarget.IsValid() && !IsMonsterDead())
		{
			Anim->SetGazeTargetWorld(true, TrackedTarget->GetActorLocation() + FVector(0.f, 0.f, 55.f));
		}
		else
		{
			Anim->SetGazeTargetWorld(false, FVector::ZeroVector);
		}
	}

	TickMothAudio(Dt, bFrozenControl && !IsMonsterDead());

	// Freeze animation tick cleanly after Death clip completes (zero post-death animation CPU!)
	if (State == ECrimsonAntlerMothState::Dead && MotionAge() >= 2.15f)
	{
		if (GetMesh())
		{
			// An off-camera client may not have evaluated even one death frame.
			// Settle the actual last pose before disabling the component.
			GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			if (UCrimsonAntlerMothAnimInstance* Anim = GetMothAnim())
			{
				Anim->TransitionToState(ECrimsonAntlerMothAnimState::Death, 0.f,
					FMath::Max(0.f, Anim->GetStateClipLength(ECrimsonAntlerMothAnimState::Death) - .001f));
				GetMesh()->TickAnimation(0.f, false);
				GetMesh()->RefreshBoneTransforms();
			}
			GetMesh()->bPauseAnims = true;
			GetMesh()->SetComponentTickEnabled(false);
		}
		SetActorTickEnabled(false);
	}
}

float ACrimsonAntlerMoth::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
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

	APawn* AttackerPawn = EventInstigator ? EventInstigator->GetPawn().Get() : Cast<APawn>(Causer);

	if (Health > 0.f)
	{
		// Tactical FPS counterplay: landing weakpoint shots on the exposed amber chest / skull during Skill_Lullaby
		// shatters the channel and slams the moth flush to the floor into Knockdown!
		bool bTriggeredLullabyKnockdown = false;
		if (IsLullabyChestExposed() && Event.IsOfType(FPointDamageEvent::ClassID))
		{
			const auto& PtEv = static_cast<const FPointDamageEvent&>(Event);
			if (IsWeakpointHit(PtEv.HitInfo))
			{
				LullabyWeakpointDamageTaken += Applied;
				if (LullabyWeakpointDamageTaken >= LullabyInterruptDamageThreshold)
				{
					bTriggeredLullabyKnockdown = TryStartMonsterKnockdown(AttackerPawn, PtEv.ShotDirection * 180.f, LullabyInterruptDownSeconds);
				}
			}
		}

		if (!bTriggeredLullabyKnockdown && Combat)
		{
			Combat->ReceiveHit(Applied, AttackerPawn, MonsterToughness::FormOf(Event.DamageTypeClass));
		}
		if (Applied > 0.f && !bTriggeredLullabyKnockdown && !IsMonsterDead()) NotifyMothHurt();
	}
	else
	{
		SetState(ECrimsonAntlerMothState::Dead, true);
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

bool ACrimsonAntlerMoth::PrepareMothPhysics(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	if (!InMesh) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	if (!Asset)
	{
		Asset = LoadObject<UPhysicsAsset>(nullptr, TEXT("/Game/Monsters/CrimsonAntlerMoth/SK_CrimsonAntlerMoth_PhysicsAsset.SK_CrimsonAntlerMoth_PhysicsAsset"));
		if (Asset) InMesh->SetPhysicsAsset(Asset);
	}
	if (!Asset) return false;

	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	const int32 NumBones = Ref.GetNum();
	if (NumBones <= 0) return false;

	TArray<FTransform> RestCS = Ref.GetRefBonePose();
	for (int32 i = 1; i < NumBones; ++i)
	{
		const int32 P = Ref.GetParentIndex(i);
		if (P >= 0) RestCS[i] = RestCS[i] * RestCS[P];
	}

	// Map each LOD0 vertex to its dominant bone (rolling minor leg tips into thorax/abdomen or keeping core/wing/head/antenna bones)
	static const TArray<FName> HitBones = {
		TEXT("head"),
		TEXT("thorax"),
		TEXT("abdomen_01"), TEXT("abdomen_02"), TEXT("abdomen_03"),
		TEXT("antenna_l_01"), TEXT("antenna_l_02"),
		TEXT("antenna_r_01"), TEXT("antenna_r_02"),
		TEXT("wing_l_01"), TEXT("wing_l_02"), TEXT("wing_l_03"), TEXT("wing_l_04"),
		TEXT("wing_r_01"), TEXT("wing_r_02"), TEXT("wing_r_03"), TEXT("wing_r_04"),
	};
	TMap<FName, FBox> BoneLocalBounds;
	for (const FName BN : HitBones) BoneLocalBounds.Add(BN, FBox(ForceInit));

	auto ResolveHitBone = [&](int32 BoneIdx) -> FName
	{
		while (BoneIdx != INDEX_NONE)
		{
			const FName N = Ref.GetBoneName(BoneIdx);
			if (BoneLocalBounds.Contains(N)) return N;
			BoneIdx = Ref.GetParentIndex(BoneIdx);
		}
		return TEXT("thorax");
	};

	if (const FSkeletalMeshModel* Imported = InMesh->GetImportedModel(); Imported && Imported->LODModels.Num() > 0)
	{
		const FSkeletalMeshLODModel& LOD0 = Imported->LODModels[0];
		for (const FSkelMeshSection& Sec : LOD0.Sections)
		{
			for (const FSoftSkinVertex& V : Sec.SoftVertices)
			{
				int32 BestSlot = 0;
				for (int32 k = 1; k < MAX_TOTAL_INFLUENCES; ++k)
				{
					if (V.InfluenceWeights[k] > V.InfluenceWeights[BestSlot]) BestSlot = k;
				}
				const int32 RawBone = Sec.BoneMap[V.InfluenceBones[BestSlot]];
				const FName HitBone = ResolveHitBone(RawBone);
				const int32 HitBoneIdx = Ref.FindBoneIndex(HitBone);
				if (HitBoneIdx != INDEX_NONE)
				{
					const FVector LocalPt = RestCS[HitBoneIdx].InverseTransformPosition(FVector(V.Position));
					BoneLocalBounds[HitBone] += LocalPt;
				}
			}
		}
	}

	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	int32 AuthoredCount = 0;
	for (const FName BN : HitBones)
	{
		const int32 BIdx = Ref.FindBoneIndex(BN);
		if (BIdx == INDEX_NONE) continue;
		const FBox& LocalBox = BoneLocalBounds[BN];
		const bool bIsWing = BN.ToString().StartsWith(TEXT("wing_"));
		const bool bIsHead = (BN == TEXT("head"));
		const bool bIsThorax = (BN == TEXT("thorax"));

		USkeletalBodySetup* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = BN;
		Body->bConsiderForBounds = true;
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->PhysicsType = PhysType_Kinematic;

		if (LocalBox.IsValid)
		{
			const FVector Center = LocalBox.GetCenter();
			const FVector Extent = LocalBox.GetExtent();
			if (bIsHead)
			{
				// Crisp headshot weakpoint sphere/capsule padded by +2.5 cm for fair FPS aim feel
				FKSphereElem Sph;
				Sph.Center = Center;
				Sph.Radius = FMath::Clamp(float(Extent.GetMax()) + 2.5f, 13.f, 22.f);
				Body->AggGeom.SphereElems.Add(Sph);
			}
			else if (bIsWing)
			{
				// Tight wing slab box (min thickness 5.5 cm so thin wings never suffer grazing complex-ray misses!)
				FKBoxElem Box;
				Box.Center = Center;
				Box.Rotation = FRotator::ZeroRotator;
				Box.X = FMath::Max(11.f, float(Extent.X) * 2.f + 3.f);
				Box.Y = FMath::Max(11.f, float(Extent.Y) * 2.f + 3.f);
				Box.Z = FMath::Max(11.f, float(Extent.Z) * 2.f + 3.f);
				Body->AggGeom.BoxElems.Add(Box);
			}
			else
			{
				// Thorax / Abdomen / Antennae: tight box/capsule fitted to skinned vertices
				FKBoxElem Box;
				Box.Center = Center;
				Box.Rotation = FRotator::ZeroRotator;
				const float Pad = bIsThorax ? 4.0f : 3.0f;
				Box.X = FMath::Max(12.f, float(Extent.X) * 2.f + Pad);
				Box.Y = FMath::Max(12.f, float(Extent.Y) * 2.f + Pad);
				Box.Z = FMath::Max(12.f, float(Extent.Z) * 2.f + Pad);
				Body->AggGeom.BoxElems.Add(Box);
			}
		}
		else
		{
			FKSphereElem Fallback;
			Fallback.Center = FVector::ZeroVector;
			Fallback.Radius = bIsHead ? 16.f : (bIsThorax ? 24.f : 12.f);
			Body->AggGeom.SphereElems.Add(Fallback);
		}

		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
		++AuthoredCount;
	}

	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->PostEditChange();
	Asset->MarkPackageDirty();

	// Ensure 3-LOD screen sizes are explicitly non-zero & strictly decreasing (1.0 / 0.35 / 0.14).
	// NOTE: Never call InMesh->PostEditChange() AFTER setting ScreenSize.Default (matches FleshHandMonster/WitchRebuilt),
	// because USkeletalMesh::PostEditChange() resets manual per-LOD ScreenSize back to 0.000!
	InMesh->Modify();
	InMesh->SetPhysicsAsset(Asset);
	const float TargetSS[3] = { 1.0f, 0.35f, 0.14f };
	for (int32 i = 0; i < InMesh->GetLODNum() && i < 3; ++i)
	{
		if (FSkeletalMeshLODInfo* Info = InMesh->GetLODInfo(i))
		{
			Info->ScreenSize.Default = TargetSS[i];
			Info->LODHysteresis = 0.02f;
			UE_LOG(LogTemp, Display, TEXT("[MOTH-PHYSICS] LOD%d ScreenSize=%.3f"), i, Info->ScreenSize.Default);
		}
	}
	InMesh->MarkPackageDirty();

	UE_LOG(LogTemp, Display, TEXT("[MOTH-PHYSICS] Authored %d CTF_UseSimpleAsComplex gunfire/weakpoint bodies on %s (LODs=%d)"),
		AuthoredCount, *Asset->GetName(), InMesh->GetLODNum());
	return AuthoredCount >= 12;
#else
	return false;
#endif
}

bool ACrimsonAntlerMoth::RunHeadlessGameplayAudit()
{
#if WITH_EDITOR
	TStrongObjectPtr<UGameInstance> GI(NewObject<UGameInstance>(GEngine));
	GI->InitializeStandalone(TEXT("CrimsonAntlerMothAudit"));
	UWorld* World = GI->GetWorld();
	if (!World)
	{
		GI->Shutdown();
		return false;
	}

	FURL EmptyURL;
	World->SetGameMode(EmptyURL);
	World->InitializeActorsForPlay(EmptyURL);
	if (AWorldSettings* WS = World->GetWorldSettings())
	{
		WS->NotifyBeginPlay();
		WS->NotifyMatchStarted();
	}
	World->BeginPlay();

	bool bAllPassed = true;
	auto Check = [&](bool bCond, const TCHAR* Label)
	{
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] %s : %s"), bCond ? TEXT("PASS") : TEXT("FAIL"), Label);
		if (!bCond) bAllPassed = false;
	};

	// Flat walkable collision floor (top at Z = 0)
	AActor* Arena = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator);
	if (Arena)
	{
		UBoxComponent* FloorCol = NewObject<UBoxComponent>(Arena, TEXT("AuditFloor"));
		Arena->SetRootComponent(FloorCol);
		Arena->AddInstanceComponent(FloorCol);
		FloorCol->SetMobility(EComponentMobility::Static);
		FloorCol->SetBoxExtent(FVector(4000.f, 4000.f, 50.f));
		FloorCol->SetCollisionProfileName(TEXT("BlockAll"));
		FloorCol->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		FloorCol->SetWorldLocation(FVector(0.f, 0.f, -50.f));
		FloorCol->RegisterComponent();
	}

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	constexpr float MothZ = MothStroke::CapsuleHalfHeight + 2.5f;
	constexpr float PlayerZ = 98.5f; // AFPSGAMECharacter capsule half-height is 96 cm (+2.5 cm UE floor cushion)
	ACrimsonAntlerMoth* Moth = World->SpawnActor<ACrimsonAntlerMoth>(FVector(0.f, 0.f, MothZ), FRotator::ZeroRotator, SP);
	AFPSGAMECharacter* Player = World->SpawnActor<AFPSGAMECharacter>(FVector(380.f, 0.f, PlayerZ), FRotator(0.f, 180.f, 0.f), SP);
	if (Moth && Moth->GetCharacterMovement())
	{
		Moth->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		Moth->GetCharacterMovement()->bForceNextFloorCheck = true;
	}
	if (Player && Player->GetCharacterMovement())
	{
		Player->GetCharacterMovement()->bRunPhysicsWithNoController = true;
		Player->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		Player->GetCharacterMovement()->bForceNextFloorCheck = true;
	}
	// Mark player as living opponent target (spawn a transient PlayerController so MonsterTargeting::IsLivingOpponent sees a real living player!)
	APlayerController* FakePC = World->SpawnActor<APlayerController>(FVector::ZeroVector, FRotator::ZeroRotator, SP);
	if (FakePC && Player)
	{
		FakePC->Possess(Player);
	}

	auto StepWorld = [&](float TotalSec, float Dt = 1.f / 30.f)
	{
		const int32 Steps = FMath::Max(1, FMath::RoundToInt(TotalSec / Dt));
		for (int32 i = 0; i < Steps; ++i)
		{
			++GFrameCounter;
			FApp::SetDeltaTime(Dt);
			World->Tick(LEVELTICK_All, Dt);
		}
	};

	StepWorld(0.20f);

	Check(IsValid(Moth) && IsValid(Player), TEXT("Spawned ACrimsonAntlerMoth & AFPSGAMECharacter"));
	if (Moth && Player)
	{
		// 1. Components, AIController + BT_Monster, AnimInstance (13 clips), CoreStats, Traits, Toughness
		AMonsterAIController* AI = Cast<AMonsterAIController>(Moth->GetController());
		Check(AI != nullptr && AI->Behavior != nullptr, TEXT("Possessed by AMonsterAIController with BT_Monster"));
		Check(Cast<UMonsterCharacterMovementComponent>(Moth->GetCharacterMovement()) != nullptr, TEXT("Uses UMonsterCharacterMovementComponent"));

		// Pause autonomous BT ticks during deterministic per-skill/CD assertions (after confirming BT_Monster initialized!)
		if (AI && AI->GetBrainComponent())
		{
			AI->GetBrainComponent()->StopLogic(TEXT("DeterministicAudit"));
		}

		auto ResetPlayerVitals = [&]()
		{
			if (UFPSCombatHealthComponent* PH = Player->FindComponentByClass<UFPSCombatHealthComponent>())
			{
				PH->Health = PH->MaxHealth;
			}
			if (UCombatStatusFormula* PS = Player->FindComponentByClass<UCombatStatusFormula>())
			{
				PS->ClearAllDebuffs();
			}
			if (UCharacterMovementComponent* PM = Player->GetCharacterMovement())
			{
				PM->StopMovementImmediately();
			}
		};

		UCrimsonAntlerMothAnimInstance* Anim = Moth->GetMothAnim();
		const bool bAll13Clips = Anim && Anim->IdleClip && Anim->FlyForwardClip && Anim->HitClip && Anim->StunClip
			&& Anim->KnockdownClip && Anim->DownedLoopClip && Anim->KnockdownRecoverClip
			&& Anim->AttackDiveClip && Anim->AttackWingGustClip && Anim->SkillLullabyClip
			&& Anim->AttackAntlerRamClip && Anim->AttackMeleeSweepClip && Anim->DeathClip;
		Check(bAll13Clips, TEXT("UCrimsonAntlerMothAnimInstance loaded all 13x60fps AnimSequences"));

		FMonsterCoreStats Stats;
		Check(MonsterCoreStats::Get(Moth, Stats) && Stats.Level == 10 && Stats.Rank == EMonsterRank::Lord, TEXT("MonsterCoreStats registered Lv10 Lord"));
		Check(EnumHasAnyFlags(MonsterTraits::GetTraits(Moth), EMonsterTrait::Beast), TEXT("MonsterTraits registered Beast"));
		Check(Moth->Combat && Moth->Combat->DisplayToughness() >= 599.f, TEXT("MonsterToughnessProfiles applied 600 Lord toughness bar"));

		// 1B. Verify Authority AlwaysTickPoseAndRefreshBones + 3-LOD screen sizes + PhysicsAsset CTF_UseSimpleAsComplex gunfire hitscan!
		Check(Moth->GetMesh() && Moth->GetMesh()->VisibilityBasedAnimTickOption == EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones,
			TEXT("Authority keeps AlwaysTickPoseAndRefreshBones so DS/offscreen hitboxes stay accurate"));
		USkeletalMesh* MothSK = Moth->GetMesh() ? Moth->GetMesh()->GetSkeletalMeshAsset() : nullptr;
		const int32 NumLODs = MothSK ? MothSK->GetLODNum() : 0;
		const USkeletalMeshLODSettings* LODPolicy = MothSK ? MothSK->GetLODSettings() : nullptr;
		const float SS0 = (MothSK && NumLODs >= 1 && MothSK->GetLODInfo(0)) ? MothSK->GetLODInfo(0)->ScreenSize.Default : -1.f;
		const float SS1 = (MothSK && NumLODs >= 2 && MothSK->GetLODInfo(1)) ? MothSK->GetLODInfo(1)->ScreenSize.Default : -1.f;
		const float SS2 = (MothSK && NumLODs >= 3 && MothSK->GetLODInfo(2)) ? MothSK->GetLODInfo(2)->ScreenSize.Default : -1.f;
		const float PS0 = LODPolicy ? LODPolicy->GetSettingsForLODLevel(0).ScreenSize.Default : -1.f;
		const float PS1 = LODPolicy ? LODPolicy->GetSettingsForLODLevel(1).ScreenSize.Default : -1.f;
		const float PS2 = LODPolicy ? LODPolicy->GetSettingsForLODLevel(2).ScreenSize.Default : -1.f;
		const float Eff0 = (SS0 > 0.01f) ? SS0 : PS0;
		const float Eff1 = (SS1 > 0.01f) ? SS1 : PS1;
		const float Eff2 = (SS2 > 0.01f) ? SS2 : PS2;
		const bool bValidLODScreenSizes = (NumLODs == 3) && (Eff0 > Eff1) && (Eff1 > Eff2) && (Eff2 > 0.01f);
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] LODScreenSizes: NumLODs=%d Info=(%.3f,%.3f,%.3f) Policy=%s(%.3f,%.3f,%.3f)"),
			NumLODs, SS0, SS1, SS2, *GetNameSafe(LODPolicy), PS0, PS1, PS2);
		Check(bValidLODScreenSizes, TEXT("SK_CrimsonAntlerMoth has 3 strictly decreasing non-zero LOD screen sizes"));

		UPhysicsAsset* MothPA = Moth->GetMesh() ? Moth->GetMesh()->GetPhysicsAsset() : nullptr;
		int32 SimpleAsComplexBodies = 0;
		bool bHasHeadBody = false, bHasThoraxBody = false;
		if (MothPA)
		{
			for (const USkeletalBodySetup* BS : MothPA->SkeletalBodySetups)
			{
				if (!BS) continue;
				if (BS->CollisionTraceFlag == CTF_UseSimpleAsComplex) ++SimpleAsComplexBodies;
				if (BS->BoneName == TEXT("head"))   bHasHeadBody = true;
				if (BS->BoneName == TEXT("thorax")) bHasThoraxBody = true;
			}
		}
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] PhysicsAsset: total=%d simpleAsComplex=%d head=%d thorax=%d"),
			MothPA ? MothPA->SkeletalBodySetups.Num() : 0, SimpleAsComplexBodies, bHasHeadBody ? 1 : 0, bHasThoraxBody ? 1 : 0);
		Check(SimpleAsComplexBodies >= 12 && bHasHeadBody && bHasThoraxBody,
			TEXT("SK_CrimsonAntlerMoth_PhysicsAsset has >=12 CTF_UseSimpleAsComplex bodies incl. head & thorax"));

		// Real complex gunfire raycast against 3x scaled Moth head & wing!
		Check(Moth->GetMesh() && Moth->GetMesh()->GetRelativeScale3D().Equals(FVector(MothStroke::BodyScale), 0.01f),
			TEXT("R8: Moth skeletal mesh scaled 3.0x"));
		Moth->GetMesh()->TickAnimation(0.016f, false);
		Moth->GetMesh()->RefreshBoneTransforms();
		Moth->GetMesh()->UpdateKinematicBonesToAnim(Moth->GetMesh()->GetComponentSpaceTransforms(), ETeleportType::TeleportPhysics, false, EAllowKinematicDeferral::DisallowDeferral);
		{
			const FVector HeadLoc = Moth->GetMesh()->GetSocketLocation(TEXT("head"));
			FCollisionQueryParams GunQ(SCENE_QUERY_STAT(MothGunAudit), true, Player);
			FHitResult GunHit;
			const bool bHitHead = World->LineTraceSingleByChannel(GunHit, HeadLoc + FVector(340.f, 0.f, 0.f), HeadLoc - FVector(120.f, 0.f, 0.f), ECC_Visibility, GunQ);
			UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] RealGunHeadTrace: hit=%d actor=%s bone=%s headZ=%.1f weak=%d"),
				bHitHead ? 1 : 0, *GetNameSafe(GunHit.GetActor()), *GunHit.BoneName.ToString(), HeadLoc.Z,
				(bHitHead && GunHit.GetActor() == Moth && Moth->IsWeakpointHit(GunHit)) ? 1 : 0);
			Check(bHitHead && GunHit.GetActor() == Moth && Moth->IsWeakpointHit(GunHit),
				TEXT("Real complex ECC_Visibility gunfire trace hits 3x Moth head & triggers weakpoint critical"));

			const FVector WingLoc = Moth->GetMesh()->GetSocketLocation(TEXT("wing_l_02"));
			FHitResult WingHit;
			const bool bHitWing = World->LineTraceSingleByChannel(WingHit, WingLoc + FVector(320.f, 0.f, 0.f), WingLoc - FVector(320.f, 0.f, 0.f), ECC_Visibility, GunQ);
			Check(bHitWing && WingHit.GetActor() == Moth, TEXT("Real complex ECC_Visibility gunfire trace hits 3x Moth wing_l_02"));
		}

		// 2. Player <-> Monster Volume Mutual Exclusion (UEntityContactSubsystem) + Bone Camera Shields
		UEntityContactSubsystem* ContactSub = World->GetSubsystem<UEntityContactSubsystem>();
		Check(ContactSub && ContactSub->IsEntityRegistered(Moth) && ContactSub->IsEntityRegistered(Player),
			TEXT("UEntityContactSubsystem registered both 3x Moth (3-bead Heavy) & Player"));
		bool bHasHeadCamShield = false, bHasTorsoCamShield = false;
		for (UActorComponent* Comp : Moth->GetComponents())
		{
			if (Comp && Comp->GetName().Contains(TEXT("HeadCamShield")))  bHasHeadCamShield = true;
			if (Comp && Comp->GetName().Contains(TEXT("TorsoCamShield"))) bHasTorsoCamShield = true;
		}
		Check(bHasHeadCamShield && bHasTorsoCamShield, TEXT("EntityContactSubsystem spawned HeadCamShield & TorsoCamShield on Moth"));
		const float MinStop = ContactSub ? ContactSub->ComputeMinCombatStopRange(Moth, 14.f) : 0.f;
		const float StopRng = Moth->GetMonsterStopRange();
		const float EnvReach = ContactSub ? ContactSub->ComputeEnvelopeAwareHitReach(Moth, Player, Moth->AntlerRamHitRange, 140.f) : 0.f;
		const float ClampedLunge = ContactSub ? ContactSub->ClampMeleeLungeDelta(Moth, Player, FVector::ForwardVector, 280.f, 12.f) : 999.f;
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] ContactMetrics: MinStop=%.1f StopRange=%.1f EnvReach=%.1f ClampedLunge(280)=%.1f"),
			MinStop, StopRng, EnvReach, ClampedLunge);
		Check(MinStop > 140.f && StopRng >= MinStop && StopRng < Moth->AntlerRamTriggerRange, TEXT("Standard StopRange outside 3x envelope & inside AntlerRam trigger"));
		Check(EnvReach >= Moth->AntlerRamHitRange && ClampedLunge < 220.f, TEXT("Envelope-aware hit reach & ClampMeleeLungeDelta prevent player clipping"));

		// Verify strict mathematical reach invariants across all 5 attacks (no trigger > reach bugs!)
		const float DiveMaxLungeCm = MothStroke::Dive(Moth->DiveLungeSpeed).At(Moth->DiveHitEnd);
		Check(Moth->DiveMaxRange - DiveMaxLungeCm < Moth->DiveHitRange - 30.f,
			TEXT("Math invariant: Dive max trigger minus physical lunge strictly inside DiveHitRange"));
		Check(Moth->WingGustMaxRange < Moth->WingGustConeRange - 40.f,
			TEXT("Math invariant: WingGustMaxRange strictly inside WingGustConeRange (zero air-whiff band)"));
		Check(Moth->LullabyMaxRange < Moth->LullabyWaveRange - 80.f,
			TEXT("Math invariant: LullabyMaxRange strictly inside LullabyWaveRange"));

		const float InvRate = 1.f / FMath::Max(0.25f, Moth->ActionPlayRate);

		// 3. Close Normal Attack 1 (AntlerRam) -> CD & NormalAttackInterval committed AT START!
		Player->SetActorLocation(FVector(380.f, 0.f, PlayerZ));
		Moth->SetActorLocationAndRotation(FVector(0.f, 0.f, MothZ), FRotator::ZeroRotator);
		Check(Moth->CanMonsterAttack(Player), TEXT("CanMonsterAttack true at 3x close range (380 cm)"));
		const bool bStartedRam = Moth->TryStartMonsterAttack(Player);
		Check(bStartedRam && Moth->State == ECrimsonAntlerMothState::AttackAntlerRam, TEXT("TryStartMonsterAttack started AttackAntlerRam"));
		Check(Moth->GetNormalAttackIntervalLeft() > 1.0f, TEXT("NormalAttackInterval committed immediately on attack START"));

		// Step through AntlerRam completion -> re-seat Player at 380 cm & verify NormalAttackInterval blocks immediate spam!
		StepWorld(.53f * InvRate);
		Check(Moth->ActiveSwingHitSet.Contains(Player),TEXT("Antler hit coincides with forward stroke"));
		StepWorld(.77f * InvRate);
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(380.f, 0.f, PlayerZ));
		Moth->SetActorLocationAndRotation(FVector(0.f, 0.f, MothZ), FRotator::ZeroRotator);
		Check(Moth->State != ECrimsonAntlerMothState::AttackAntlerRam && Moth->GetNormalAttackIntervalLeft() > 0.5f,
			TEXT("NormalAttackInterval active right after AntlerRam finishes"));
		Check(!Moth->CanMonsterAttack(Player), TEXT("NormalAttackInterval blocks zero-gap basic attack spam"));

		// Wait out normal attack interval + flank behind Moth -> verify MeleeSweep anti-flank trigger!
		StepWorld(1.80f);
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(-340.f, 110.f, PlayerZ));
		Moth->SetActorLocationAndRotation(FVector(0.f, 0.f, MothZ), FRotator::ZeroRotator);
		const bool bStartedSweep = Moth->TryStartMonsterAttack(Player);
		Check(bStartedSweep && Moth->State == ECrimsonAntlerMothState::AttackMeleeSweep, TEXT("Flanked target prioritizes AttackMeleeSweep (+-84 deg anti-flank)"));
		StepWorld(.43f * InvRate);
		Check(Moth->bHit1Consumed && !Moth->bHit2Consumed && Moth->ActiveSwingHitSet.Contains(Player),TEXT("First wing contacts at the left sweep"));
		StepWorld(.40f * InvRate);
		Check(Moth->bHit2Consumed && Moth->ActiveSwingHitSet.Contains(Player),TEXT("Second wing contacts after re-tracking"));
		StepWorld(.67f * InvRate);

		// Wait out 0.75s post-normal-attack skill breather -> test Mid-Range Skill 1 (WingGust) at 920 cm with lateral strafe lead!
		StepWorld(0.90f);
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(920.f, 0.f, PlayerZ));
		Moth->SetActorLocationAndRotation(FVector(0.f, 0.f, MothZ), FRotator::ZeroRotator);
		const bool bStartedGust = Moth->TryStartMonsterAttack(Player);
		Check(bStartedGust && Moth->State == ECrimsonAntlerMothState::AttackWingGust, TEXT("Mid range (920 cm) triggers Skill WingGust"));
		Check(Moth->GetWingGustCooldownLeft() > 8.5f && Moth->GetSkillGlobalCooldownLeft() > 2.5f,
			TEXT("WingGust CD (9.5s) & SkillGlobalCooldown (3.0s) committed ON START"));
		// Simulate lateral strafing player (+Y 400 cm/s) during windup -> verify MonsterSpellAim lead rotates Moth yaw > +3 deg!
		for (int32 s = 0; s < 14; ++s)
		{
			Player->SetActorLocation(FVector(920.f, 0.f, PlayerZ));
			if (UCharacterMovementComponent* PM = Player->GetCharacterMovement())
			{
				PM->Velocity = FVector(0.f, 400.f, 0.f);
			}
			StepWorld(1.f / 30.f);
		}
		const float GustLeadYaw = float(Moth->GetActorRotation().Yaw);
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] WingGustLead: Yaw=%.1f deg (strafing +Y 400 cm/s)"), GustLeadYaw);
		Check(GustLeadYaw > 3.0f, TEXT("WingGust applies MonsterSpellAim velocity lead against strafing target"));
		StepWorld(0.28f);
		Check(Moth->Front.Kind==1 && Moth->Pollen.Kind==4 && !Moth->HasActiveMistZone(),
			TEXT("Wind front precedes pollen arrival, no instant distant damage"));
		StepWorld(.26f);
		const float MistDistFromMoth = float(FVector::Dist2D(Moth->GetActorLocation(), Moth->GetMistZoneCenter()));
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] WingGustMistDist=%.1f cm"), MistDistFromMoth);
		Check(Moth->HasActiveMistZone() && MistDistFromMoth > 680.f,
			TEXT("WingGust primary blast spawned Sleep-Pollen MistZone dynamically over predicted target distance"));
		StepWorld(0.85f);
		// Right after WingGust ends, SkillGlobalCooldownLeft still > 0.5s -> Lullaby must wait!
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(1680.f, 0.f, PlayerZ));
		Check(Moth->GetSkillGlobalCooldownLeft() > 0.5f && !Moth->CanMonsterAttack(Player),
			TEXT("SkillGlobalCooldown prevents instant back-to-back WingGust -> Lullaby spam"));

		// 4. Mid-Close Normal Attack 3 (AttackDive) at MAX trigger edge (760 cm): verify pounce physically closes inside DiveHitRange & never clips!
		StepWorld(0.75f);
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(760.f, 0.f, PlayerZ));
		Moth->SetActorLocationAndRotation(FVector(0.f, 0.f, MothZ), FRotator::ZeroRotator);
		const bool bStartedDive = Moth->TryStartMonsterAttack(Player);
		Check(bStartedDive && Moth->State == ECrimsonAntlerMothState::AttackDive, TEXT("Max mid-close range (760 cm, skills cooling) triggers AttackDive pounce"));
		StepWorld(0.75f * InvRate);
		Check(Moth->ActiveSwingHitSet.Contains(Player),TEXT("Descending rake contacts at 760 cm"));
		const float DiveMothX = float(Moth->GetActorLocation().X);
		const float PostDiveDist2D = float(FVector::Dist2D(Moth->GetActorLocation(), Player->GetActorLocation()));
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] DiveLunge(760cm): MothX=%.1f PostDiveDist2D=%.1f DiveHitRange=%.1f"), DiveMothX, PostDiveDist2D, Moth->DiveHitRange);
		Check(DiveMothX > 220.f && PostDiveDist2D <= Moth->DiveHitRange && PostDiveDist2D >= 150.f,
			TEXT("AttackDive from 760 cm reaches inside DiveHitRange without clipping Player"));
		StepWorld(0.65f * InvRate); // Complete Dive

		// 5. Mid-Long Skill 2 (Lullaby) at 1680 cm -> verify velocity lead + chest weakpoint exposure + >=120 dmg Knockdown + re-knockdown extend!
		StepWorld(1.20f);
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(1680.f, 0.f, PlayerZ));
		Moth->SetActorLocationAndRotation(FVector(0.f, 0.f, MothZ), FRotator::ZeroRotator);
		const bool bStartedLullaby = Moth->TryStartMonsterAttack(Player);
		Check(bStartedLullaby && Moth->State == ECrimsonAntlerMothState::SkillLullaby, TEXT("Long-mid range (1680 cm) triggers SkillLullaby"));
		Check(Moth->GetLullabyCooldownLeft() > 13.5f, TEXT("Lullaby CD (14.5s) committed ON START"));
		for (int32 s = 0; s < 16; ++s)
		{
			Player->SetActorLocation(FVector(1680.f, 0.f, PlayerZ));
			if (UCharacterMovementComponent* PM = Player->GetCharacterMovement())
			{
				PM->Velocity = FVector(0.f, 400.f, 0.f);
			}
			StepWorld(1.f / 30.f);
		}
		const float LullabyLeadYaw = float(Moth->GetActorRotation().Yaw);
		UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] LullabyLead: Yaw=%.1f deg (strafing +Y 400 cm/s)"), LullabyLeadYaw);
		Check(LullabyLeadYaw > 2.5f, TEXT("SkillLullaby applies MonsterSpellAim velocity lead during channel"));
		Check(Moth->IsLullabyChestExposed(), TEXT("SkillLullaby exposes glowing amber thorax weakpoint"));

		FHitResult ChestHit;
		ChestHit.BoneName = TEXT("thorax");
		ChestHit.HitObjectHandle = FActorInstanceHandle(Moth);
		Check(Moth->IsWeakpointHit(ChestHit), TEXT("IsWeakpointHit returns TRUE on thorax during Lullaby channel"));

		FPointDamageEvent WeakpointDmg(260.f, ChestHit, FVector(-1.f, 0.f, 0.f), UCombatDirectDamage::StaticClass());
		Moth->TakeDamage(260.f, WeakpointDmg, FakePC, Player);
		Check(Moth->State == ECrimsonAntlerMothState::Knockdown && Moth->IsMonsterKnockedDown(),
			TEXT("Weakpoint damage during Lullaby shatters channel & triggers Knockdown!"));
		Check(Moth->StateRep.bBrokenSong && !Moth->Front.Kind,TEXT("Interrupted song only shatters, no phantom pulse"));

		// Step into DownedLoop -> verify repeated TryStartMonsterKnockdown extends cleanly without popping back to Knockdown!
		StepWorld(1.30f * InvRate);
		Check(Moth->State == ECrimsonAntlerMothState::DownedLoop, TEXT("Knockdown transitions cleanly into DownedLoop"));
		const bool bExtended = Moth->TryStartMonsterKnockdown(Player, FVector::ZeroVector, 1.0f);
		Check(bExtended && Moth->State == ECrimsonAntlerMothState::DownedLoop,
			TEXT("Repeated Knockdown while downed extends DownedLoop cleanly without animation pop"));
		StepWorld(2.55f);
		Check(Moth->State == ECrimsonAntlerMothState::KnockdownRecover, TEXT("DownedLoop transitions cleanly into KnockdownRecover"));
		StepWorld(1.50f * InvRate);
		Check(!Moth->IsMonsterKnockedDown() && !Moth->IsMonsterBusy(), TEXT("KnockdownRecover returns cleanly to combat ready state"));

		// Deterministic open-field travel, saved wire data at a late join and cover.
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(1650,0,PlayerZ));
		Moth->SetActorLocationAndRotation(FVector(0,0,MothZ), FRotator::ZeroRotator);
		Moth->TriggerStateForAudit(ECrimsonAntlerMothState::SkillLullaby,Player,2.f);
		StepWorld(1.55f * InvRate,1.f/60.f);
		const auto Snapshot=Moth->Front;
		Check(Snapshot.Kind==3 && !Moth->WaveHits.Contains(Player),TEXT("Lullaby is not instant at 16.5m"));
		Check(FMath::IsNearlyEqual(Snapshot.Reach(Snapshot.Start + MothStroke::SongTravel * 0.5), Moth->LullabyWaveRange * 0.5f, 1.f)
			&& !Snapshot.Alive(Snapshot.Start + MothStroke::SongTravel + 0.01), TEXT("Late presentation reconstructs midpoint and expires without replay"));
		StepWorld(.42f,1.f/60.f);
		Check(Moth->WaveHits.Contains(Player), TEXT("Lullaby reaches the player on the travelling band"));
		StepWorld(.30f);
		// Recreate a delayed and a paused attack presentation without running an attack on the recipient.
		const auto LiveState=Moth->StateRep;
		Moth->StateRep.State=ECrimsonAntlerMothState::AttackDive;
		++Moth->StateRep.Serial;
		Moth->StateRep.StartServerTime=Moth->CurrentSyncedServerTime() - (.62 * InvRate);
		Moth->OnRep_StateRep();
		Check(FMath::IsNearlyEqual(Moth->MotionAge(),.62f,.004f) && Moth->State==ECrimsonAntlerMothState::AttackDive,
			TEXT("Delayed dive notify enters mid stroke without replaying the climb"));
		Moth->StateRep.PausedAge=.32f * InvRate;
		Moth->OnRep_StateRep();
		Check(FMath::IsNearlyEqual(Moth->MotionAge(),.32f,.002f),TEXT("Paused attack packet holds exact pose across late relevance"));
		Moth->StateRep=LiveState;
		Moth->OnRep_StateRep();
		ResetPlayerVitals();
		Player->SetActorLocation(FVector(920,0,PlayerZ));
		TArray<APawn*> TestTargets{Player};
		const FVector TestOrigin(680,0,MothZ);
		Check(Moth->ClearFieldPath(TestOrigin,Player,TestTargets),TEXT("Unblocked pollen reaches nearby pawn"));
		if (Arena)
		{
			auto* Wall=NewObject<UBoxComponent>(Arena,TEXT("PollenBarrier"));
			Arena->AddInstanceComponent(Wall);
			Wall->SetBoxExtent(FVector(12,260,260));
			Wall->SetCollisionProfileName(TEXT("BlockAll"));
			Wall->SetWorldLocation(FVector(800,0,170));
			Wall->RegisterComponent();
			Check(!Moth->ClearFieldPath(TestOrigin,Player,TestTargets),TEXT("Wall blocks pollen damage and status"));
			Wall->DestroyComponent();
		}
#include "MothCombatR7Checks.inl"

		// Frozen + lethal damage must leave the previous R5 landing path intact.
		if (UCombatStatusFormula* MStatus = UCombatStatusFormula::GetOrAdd(Moth))
		{
			MStatus->AddFreeze(4.0f);
		}
		FHitResult HeadHit;
		HeadHit.BoneName = TEXT("head");
		HeadHit.HitObjectHandle = FActorInstanceHandle(Moth);
		Check(Moth->IsWeakpointHit(HeadHit), TEXT("Head bone always counts as weakpoint"));
		FPointDamageEvent LethalDmg(9999.f, HeadHit, FVector(-1.f, 0.f, 0.f), UCombatDirectDamage::StaticClass());
		Moth->TakeDamage(9999.f, LethalDmg, FakePC, Player);
		Check(Moth->IsMonsterDead() && Moth->State == ECrimsonAntlerMothState::Dead, TEXT("Lethal damage enters Dead state cleanly"));
		Check(ContactSub && !ContactSub->IsEntityRegistered(Moth), TEXT("Death immediately unregisters Moth from UEntityContactSubsystem"));
		StepWorld(2.30f * InvRate);
		Check(Moth->GetMesh() && Moth->GetMesh()->bPauseAnims && !Moth->IsActorTickEnabled(),
			TEXT("Killed while Frozen still completes Death clip & freezes corpse tick (zero mid-air freeze)"));
	}

	if (IsValid(FakePC)) FakePC->UnPossess();
	if (IsValid(Moth)) Moth->Destroy();
	if (IsValid(Player)) Player->Destroy();
	if (IsValid(FakePC)) FakePC->Destroy();
	if (IsValid(Arena)) Arena->Destroy();
	if (World->HasBegunPlay()) World->EndPlay(EEndPlayReason::Quit);
	GI->Shutdown();
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	GI.Reset();
	CollectGarbage(RF_NoFlags, true);
	UE_LOG(LogTemp, Display, TEXT("[MOTH-AUDIT] FINAL_RESULT=%s"), bAllPassed ? TEXT("ALL_PASS") : TEXT("FAILED"));
	return bAllPassed;
#else
	return false;
#endif
}
