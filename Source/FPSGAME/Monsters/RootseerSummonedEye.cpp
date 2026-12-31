#include "RootseerSummonedEye.h"

#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "RootseerLordAnimInstance.h"
#include "RootseerLordDeathFX.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/MagicOcclusion.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace RootseerEyeAssets
{
constexpr TCHAR EyeMeshPath[]         = TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_SummonEye.SM_RootseerLord_SummonEye");
constexpr TCHAR EyeMatPath[]          = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SummonEye.M_RootseerLord_SummonEye");
constexpr TCHAR EyeTexBC[]            = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_BC.T_RootseerLord_BC");
constexpr TCHAR EyeTexORM[]           = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_ORM.T_RootseerLord_ORM");
constexpr TCHAR EyeTexN[]             = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_N.T_RootseerLord_N");
constexpr TCHAR EyeTexEmissive[]      = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_EmissiveMask.T_RootseerLord_EmissiveMask");

constexpr TCHAR VoidLaserMatPath[]    = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidLaser.M_RootseerLord_VoidLaser");
constexpr TCHAR VoidOrbMatPath[]      = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidOrb.M_RootseerLord_VoidOrb");
constexpr TCHAR VoidTendrilMatPath[]  = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidTendril.M_RootseerLord_VoidTendril");
constexpr TCHAR RuptureRingMatPath[]  = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RuptureFX.M_RootseerLord_RuptureFX");
constexpr TCHAR ImpactRingMeshPath[]  = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_ImpactRing.SM_RootseerLord_ImpactRing");
constexpr TCHAR EnergyLineMeshPath[]  = TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine");
constexpr TCHAR CylinderMeshPath[]    = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
constexpr TCHAR SphereMeshPath[]      = TEXT("/Engine/BasicShapes/Sphere.Sphere");

constexpr TCHAR LaserAttackSndPath[]  = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserAttack.SW_MCO_LaserAttack");
constexpr TCHAR LaserLoopSndPath[]    = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserLoop.SW_MCO_LaserLoop");
constexpr TCHAR LaserTailSndPath[]    = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail");
constexpr float LaserLoopSeconds      = 4.0f;

constexpr int32 TotalEyeStreamCount   = 48;
constexpr int32 FireHelixCount        = 20;

static void ConfigureEyeVfxMesh(UStaticMeshComponent* Comp, int32 SortPriority)
{
	if (!Comp) return;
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
}
} // namespace RootseerEyeAssets

// ============================================================================
// ARootseerSummonedEye — Independent Destroyable Twin Floating Eye Totem
// ============================================================================

ARootseerSummonedEye::ARootseerSummonedEye()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	bNetUseOwnerRelevancy = false;
	SetNetCullDistanceSquared(FMath::Square(9000.f));

	// Clean 34 cm spherical combat hitbox matching the Ø 59 cm living eyeball + bark calyx:
	// blocks ECC_Visibility (hitscan guns, crosshair HP bar) and responds as ECC_Pawn (melee, arrows, AoE spells, shatter/lightning!)
	// while ignoring physical world/pawn push so it glides freely alongside Rootseer without wedging.
	HitSphere = CreateDefaultSubobject<USphereComponent>(TEXT("HitSphere"));
	SetRootComponent(HitSphere);
	HitSphere->InitSphereRadius(34.f);
	HitSphere->SetMobility(EComponentMobility::Movable);
	HitSphere->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	HitSphere->SetCollisionObjectType(ECC_Pawn);
	HitSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	HitSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	HitSphere->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	HitSphere->SetGenerateOverlapEvents(true);
	HitSphere->SetCanEverAffectNavigation(false);

	EyeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EyeMesh"));
	EyeMesh->SetupAttachment(HitSphere);
	EyeMesh->SetMobility(EComponentMobility::Movable);
	EyeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	EyeMesh->SetGenerateOverlapEvents(false);
	EyeMesh->SetCanEverAffectNavigation(false);
	EyeMesh->SetCastShadow(true);
	EyeMesh->SetVisibleInRayTracing(false);
	EyeMesh->bAffectDistanceFieldLighting = false;
	EyeMesh->bReceivesDecals = false;
	EyeMesh->SetCullDistance(8000.f);

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	// Soft ue5-lighting-workflow compliant crimson/violet ocular glow (Unitless, k=7.0, shadow-free, disabled on DS)
	EyeLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("EyeLight"));
	EyeLight->SetupAttachment(HitSphere);
	EyeLight->SetRelativeLocation(FVector(24.f, 0.f, 0.f));
	EyeLight->SetMobility(EComponentMobility::Movable);
	EyeLight->SetUseInverseSquaredFalloff(false);
	EyeLight->SetIntensityUnits(ELightUnits::Unitless);
	EyeLight->SetLightFalloffExponent(7.0f);
	EyeLight->SetCastShadows(false);
	EyeLight->SetCastVolumetricShadow(false);
	EyeLight->SetVolumetricScatteringIntensity(0.f);
	EyeLight->SetLightColor(FLinearColor(0.84f, 0.18f, 0.96f));
	EyeLight->SetIntensity(0.f);
	EyeLight->SetAttenuationRadius(250.f);
	EyeLight->SetSourceRadius(16.f);
	EyeLight->SetSoftSourceRadius(30.f);
	EyeLight->SetSpecularScale(0.24f);
	EyeLight->SetInverseExposureBlend(0.70f);
	EyeLight->MaxDrawDistance = 4200.f;
	EyeLight->MaxDistanceFadeRange = 700.f;
	EyeLight->SetVisibility(false);

	StreamsISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("StreamsISM"));
	StreamsISM->SetupAttachment(HitSphere);
	RootseerEyeAssets::ConfigureEyeVfxMesh(StreamsISM, 6);

	BeamMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BeamMesh"));
	BeamMesh->SetupAttachment(HitSphere);
	RootseerEyeAssets::ConfigureEyeVfxMesh(BeamMesh, 5);

	EyeOrbMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EyeOrbMesh"));
	EyeOrbMesh->SetupAttachment(HitSphere);
	RootseerEyeAssets::ConfigureEyeVfxMesh(EyeOrbMesh, 7);

	ImpactOrbMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ImpactOrbMesh"));
	ImpactOrbMesh->SetupAttachment(HitSphere);
	RootseerEyeAssets::ConfigureEyeVfxMesh(ImpactOrbMesh, 7);

	ImpactRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ImpactRingMesh"));
	ImpactRingMesh->SetupAttachment(HitSphere);
	RootseerEyeAssets::ConfigureEyeVfxMesh(ImpactRingMesh, 4);

	Tags.Add(TEXT("Enemy"));
	Tags.Add(TEXT("RootseerSummonedEye"));
}

void ARootseerSummonedEye::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(RootseerEyeAssets::EyeMeshPath));
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(RootseerEyeAssets::EyeMatPath));
		Out.AddUnique(FSoftObjectPath(RootseerEyeAssets::EyeTexBC));
		Out.AddUnique(FSoftObjectPath(RootseerEyeAssets::EyeTexORM));
		Out.AddUnique(FSoftObjectPath(RootseerEyeAssets::EyeTexN));
		Out.AddUnique(FSoftObjectPath(RootseerEyeAssets::EyeTexEmissive));
	}
}

void ARootseerSummonedEye::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARootseerSummonedEye, MaxHealth);
	DOREPLIFETIME(ARootseerSummonedEye, Health);
	DOREPLIFETIME(ARootseerSummonedEye, OwnerBoss);
	DOREPLIFETIME(ARootseerSummonedEye, SideSign);
	DOREPLIFETIME(ARootseerSummonedEye, SlotIndex);
	DOREPLIFETIME(ARootseerSummonedEye, SummonServerTime);
	DOREPLIFETIME(ARootseerSummonedEye, bDead);
	DOREPLIFETIME(ARootseerSummonedEye, bSilentDismiss);
	DOREPLIFETIME(ARootseerSummonedEye, HitFlashSerial);
	DOREPLIFETIME(ARootseerSummonedEye, LaserState);
}

double ARootseerSummonedEye::GetServerClockSeconds() const
{
	const UWorld* W = GetWorld();
	if (!W) return 0.0;
	const AGameStateBase* GS = W->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
}

void ARootseerSummonedEye::BeginPlay()
{
	Super::BeginPlay();

	if (Combat)
	{
		if (UCombatStatusFormula* StatusComp = FindComponentByClass<UCombatStatusFormula>())
		{
			Combat->CacheStatusComponent(StatusComp);
		}
	}

	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (EyeLight)
		{
			EyeLight->SetIntensity(0.f);
			EyeLight->SetVisibility(false);
		}
		return;
	}

	InitVisualsAndAudioLocal();
}

void ARootseerSummonedEye::EndPlay(const EEndPlayReason::Type Reason)
{
	StopLaserAudioLocal(false);
	Super::EndPlay(Reason);
}

void ARootseerSummonedEye::InitializeSummonedEyeServer(
	ARootseerLordMonster* InOwnerBoss,
	int8 InSideSign,
	float InMaxHealth,
	float InLaserFireDuration,
	float InLaserCooldown,
	float InInitialFireDelay,
	uint8 InSlotIndex)
{
	if (!HasAuthority()) return;

	OwnerBoss = InOwnerBoss;
	SideSign = (InSideSign >= 0) ? 1 : -1;
	SlotIndex = FMath::Clamp<uint8>(InSlotIndex, 0, 3);
	MaxHealth = FMath::Max(1.f, InMaxHealth * float(MonsterCoreStats::HealthMultiplier()));
	Health = MaxHealth;
	SecondaryLaserFireDuration = FMath::Max(0.5f, InLaserFireDuration);
	SecondaryLaserCooldown = FMath::Max(1.0f, InLaserCooldown);
	bDead = false;

	const double Now = GetServerClockSeconds();
	SummonServerTime = Now;
	NextLaserReadyTime = Now + double(MaterializeDuration) + double(FMath::Max(0.25f, InInitialFireDelay));

	const FVector InitPos = ComputeDesiredAnchorWorld(0.f);
	SetActorLocation(InitPos);
	if (InOwnerBoss)
	{
		ServerAimDir = InOwnerBoss->GetUpperAimForwardVector();
		SetActorRotation(ServerAimDir.Rotation());
	}

	ForceNetUpdate();
	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		InitVisualsAndAudioLocal();
	}
}

bool ARootseerSummonedEye::IsManifested() const
{
	if (bDead || SummonServerTime <= 0.0) return false;
	return (GetServerClockSeconds() - SummonServerTime) >= double(MaterializeDuration);
}

FVector ARootseerSummonedEye::GetCorneaMuzzleLocation() const
{
	FVector Dir = GetActorForwardVector();
	if (LaserState.bActive && !FVector(LaserState.AimDir).IsNearlyZero())
	{
		Dir = FVector(LaserState.AimDir).GetSafeNormal();
	}
	return GetActorLocation() + Dir * 31.f;
}

bool ARootseerSummonedEye::IsMonsterControlled() const
{
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : FindComponentByClass<UCombatStatusFormula>())
	{
		if (Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()) return true;
	}
	return false;
}

bool ARootseerSummonedEye::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = Health;
	OutMaxHealth = MaxHealth;
	OutName = DisplayName;
	return true;
}

void ARootseerSummonedEye::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || bDead) return;
	if (LaserState.bActive)
	{
		StopSecondaryLaserServer(GetServerClockSeconds(), true);
	}
	NextLaserReadyTime = FMath::Max(NextLaserReadyTime, GetServerClockSeconds() + double(FMath::Max(1.5f, Seconds)));
}

void ARootseerSummonedEye::CancelMonsterAttack()
{
	if (!HasAuthority() || bDead) return;
	if (LaserState.bActive)
	{
		StopSecondaryLaserServer(GetServerClockSeconds(), true);
	}
}

FVector ARootseerSummonedEye::ComputeDesiredAnchorWorld(float TimeSec) const
{
	const ARootseerLordMonster* Boss = OwnerBoss.Get();
	if (!Boss) return GetActorLocation();

	// Symmetric upper-crown floating formation orbiting Boss's live upper-body aim yaw!
	// Phase 1 (2 eyes): Left/Right crown flanks; Phase 2 Rooted (4 eyes): symmetric 4-eye crescent crown!
	const float PhaseOffset = float(SlotIndex) * 1.57f + ((SideSign < 0) ? 0.f : 0.45f);
	const float BobZ = 11.f * FMath::Sin(TimeSec * 2.2f + PhaseOffset);
	const float SwayY = 7.f * FMath::Cos(TimeSec * 1.6f + PhaseOffset);

	FVector LocalOff;
	if (Boss->IsRootedTreeForm() || SlotIndex >= 2)
	{
		static const FVector FourEyeOffsets[4] = {
			FVector(48.f, -148.f, 162.f), // Slot 0: Inner-Left crown eye
			FVector(48.f,  148.f, 162.f), // Slot 1: Inner-Right crown eye
			FVector(16.f, -278.f,  98.f), // Slot 2: Outer-Left flank eye
			FVector(16.f,  278.f,  98.f), // Slot 3: Outer-Right flank eye
		};
		const int32 ClampedSlot = FMath::Clamp(int32(SlotIndex), 0, 3);
		LocalOff = FourEyeOffsets[ClampedSlot] + FVector(0.f, SwayY, BobZ);
	}
	else
	{
		LocalOff = FVector(FollowForwardOffset, float(SideSign) * FollowLateralOffset + SwayY, FollowHeightOffset + BobZ);
	}

	const FRotator UpperYawRot(0.f, Boss->GetUpperAimYaw(), 0.f);
	const FVector Desired = Boss->GetActorLocation() + UpperYawRot.RotateVector(LocalOff);

	// Soft obstacle clearance check from Rootseer's upper trunk so floating eyes never clip into boss room walls or ceilings!
	if (UWorld* World = GetWorld())
	{
		const FVector AnchorRoot = Boss->GetActorLocation() + FVector(0.f, 0.f, Boss->IsRootedTreeForm() ? 65.f : 110.f);
		FHitResult WallHit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(RootseerEyeFollowWall), false, this);
		Q.AddIgnoredActor(Boss);
		if (World->SweepSingleByChannel(WallHit, AnchorRoot, Desired, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeSphere(34.f), Q))
		{
			return FMath::Lerp(AnchorRoot, Desired, FMath::Max(0.25f, WallHit.Time - 0.05f));
		}
	}
	return Desired;
}

FVector ARootseerSummonedEye::TraceMagicBeam(const FVector& From, const FVector& To) const
{
	UWorld* World = GetWorld();
	if (!World) return To;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(RootseerEyeLaserSight), true, this);
	if (const ARootseerLordMonster* Boss = OwnerBoss.Get())
	{
		Query.AddIgnoredActor(Boss);
	}
	for (int32 Pass = 0; Pass < 24; ++Pass)
	{
		FHitResult Block;
		if (!MagicOcclusion::TraceBlocker(World, From, To, Query, Block, this))
		{
			return To;
		}
		if (!Cast<APawn>(Block.GetActor()) && !Cast<ARootseerSummonedEye>(Block.GetActor()))
		{
			return Block.ImpactPoint;
		}
		Query.AddIgnoredActor(Block.GetActor());
	}
	return From;
}

FVector ARootseerSummonedEye::ComputeLedAimPoint(
	const APawn* Target,
	const FVector& EyePos,
	float LeadSec,
	float MaxLeadCm,
	float LeadStrength) const
{
	if (!Target) return EyePos + GetActorForwardVector() * 500.f;
	const APawn* Body = MonsterTargeting::ContactBody(Target);
	const APawn* AimActor = Body ? Body : Target;
	const FVector BasePt = AimActor->GetActorLocation();
	const APawn* CasterPawn = OwnerBoss.Get();

	const FVector FullLed = MonsterSpellAim::PredictTargetPosition(CasterPawn, AimActor, LeadSec, MaxLeadCm, LeadStrength);
	const FVector LeadDelta = FullLed - BasePt;
	if (LeadDelta.IsNearlyZero(1.f))
	{
		return BasePt;
	}
	// Official 3-tier cover-safe lead fallback (1.0x -> 0.5x -> 0.0x)
	for (int32 Tier = 0; Tier < 3; ++Tier)
	{
		const float Scale = 1.f - 0.5f * float(Tier);
		const FVector Cand = BasePt + LeadDelta * Scale;
		if (Scale <= 0.01f || TraceMagicBeam(EyePos, Cand).Equals(Cand, 2.0))
		{
			return Cand;
		}
	}
	return BasePt;
}

APawn* ARootseerSummonedEye::ResolveCombatTargetServer() const
{
	const FVector MyLoc = GetActorLocation();
	if (const ARootseerLordMonster* Boss = OwnerBoss.Get())
	{
		if (APawn* BossTarget = Boss->TrackedTarget.Get(); MonsterTargeting::CanAcquireOpponent(BossTarget))
		{
			const APawn* Body = MonsterTargeting::ContactBody(BossTarget);
			const FVector Pt = Body ? Body->GetActorLocation() : BossTarget->GetActorLocation();
			if (FVector::DistSquared(MyLoc, Pt) <= FMath::Square(SecondaryLaserMaxRange)
				&& TraceMagicBeam(MyLoc, Pt).Equals(Pt, 2.0))
			{
				return BossTarget;
			}
		}
	}

	UWorld* World = GetWorld();
	if (!World) return nullptr;
	// The boss's exposed target still wins. A direct hit supplies a fallback
	// before nearest-player selection, never a laser through cover.
	if (APawn* Source = RecentAttacker.Get(); World->GetNumPlayerControllers()<2 && Source && GetServerClockSeconds() < AttackerUntil &&
		MonsterTargeting::CanAcquireOpponent(Source))
	{
		const FVector Point = MonsterTargeting::ContactBody(Source)->GetActorLocation();
		if (FVector::DistSquared(MyLoc, Point) <= FMath::Square(SecondaryLaserMaxRange) &&
			TraceMagicBeam(MyLoc, Point).Equals(Point, 2.0)) return Source;
	}
	return Combat->Threat.SelectExposed(this,MyLoc,SecondaryLaserMaxRange,[&](const FVector& Pt)
	{
		return TraceMagicBeam(MyLoc,Pt).Equals(Pt,2.);
	});
}

void ARootseerSummonedEye::StartSecondaryLaserServer(APawn* Target, double Now)
{
	if (!HasAuthority() || bDead || !IsValid(Target)) return;

	const FVector EyePos = GetActorLocation();
	const FVector LedPt = ComputeLedAimPoint(Target, EyePos, 0.38f, 280.f, 0.85f);
	const FVector InitDir = (LedPt - EyePos).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());

	ActiveTarget = Target;
	ServerAimDir = InitDir;
	LastVisibleAimPoint = LedPt;
	bHasLastVisibleAimPoint = true;
	LaserDamageTicksEmitted = 0;

	// Commit 7.0s CD immediately on charge entry (zero-CD interrupt spam impossible!)
	const float TotalCycle = SecondaryLaserChargeDuration + SecondaryLaserFireDuration + SecondaryLaserRecoverDuration;
	NextLaserReadyTime = Now + double(TotalCycle + SecondaryLaserCooldown);

	++LaserState.Serial;
	LaserState.bActive = true;
	LaserState.bFiring = false;
	LaserState.StartServerTime = Now;
	LaserState.AimDir = InitDir;
	LaserState.BeamEnd = GetCorneaMuzzleLocation();
	ForceNetUpdate();
}

void ARootseerSummonedEye::StopSecondaryLaserServer(double Now, bool bWasInterrupted)
{
	if (!HasAuthority()) return;
	const bool bWasActive = LaserState.bActive;
	LaserState.bActive = false;
	LaserState.bFiring = false;
	bHasLastVisibleAimPoint = false;
	LaserDamageTicksEmitted = 0;
	if (bWasInterrupted && bWasActive)
	{
		NextLaserReadyTime = FMath::Max(NextLaserReadyTime, Now + double(FMath::Max(4.0f, SecondaryLaserCooldown * 0.70f)));
	}
	if (bWasActive)
	{
		HideLaserVisualsLocal(!bWasInterrupted && !bDead);
		ForceNetUpdate();
	}
}

void ARootseerSummonedEye::ApplySecondaryLaserDamageTick(const FVector& From, const FVector& To)
{
	if (!HasAuthority() || bDead || From.Equals(To, 1.0)) return;
	UWorld* World = GetWorld();
	if (!World) return;

	TArray<APawn*> Victims;
	MonsterTargeting::GatherAreaOpponents(World, From, SecondaryLaserMaxRange + SecondaryLaserBeamRadius + 80.f, Victims);
	const FVector Dir = (To - From).GetSafeNormal();
	AController* BossCtrl = OwnerBoss.IsValid() ? OwnerBoss->GetController() : nullptr;

	for (APawn* Victim : Victims)
	{
		if (bDead || !LaserState.bActive) return;
		if (!MonsterTargeting::IsLivingOpponent(Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		if (!Body) continue;

		const FVector Center = Body->GetActorLocation();
		const float CapR = Body->GetSimpleCollisionRadius();
		const float HalfAxis = FMath::Max(0.f, Body->GetSimpleCollisionHalfHeight() - CapR);
		const FVector Axis(0.f, 0.f, HalfAxis);

		FVector BeamPt = FVector::ZeroVector;
		FVector BodyPt = FVector::ZeroVector;
		FMath::SegmentDistToSegmentSafe(From, To, Center - Axis, Center + Axis, BeamPt, BodyPt);
		if (FVector::DistSquared(BeamPt, BodyPt) > FMath::Square(CapR + SecondaryLaserBeamRadius))
		{
			continue;
		}
		if (!TraceMagicBeam(From, BodyPt).Equals(BodyPt, 2.0))
		{
			continue;
		}

		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), BeamPt, -Dir);
		Hit.TraceStart = From;
		Hit.TraceEnd = To;
		Hit.bBlockingHit = true;

		// Pure Magic Damage (`UStatusMagicDamage`) = MagicAttack * SecondaryLaserDamageMultiplier
		UGameplayStatics::ApplyPointDamage(
			Victim,
			FMath::Max(0.f, MagicAttack * SecondaryLaserDamageMultiplier),
			Dir,
			Hit,
			BossCtrl,
			this,
			UStatusMagicDamage::StaticClass());
	}
}

void ARootseerSummonedEye::TickSecondaryLaserServer(float DeltaSeconds, double Now)
{
	if (!LaserState.bActive || bDead || IsMonsterControlled())
	{
		StopSecondaryLaserServer(Now, true);
		return;
	}

	const float Age = FMath::Max(0.f, float(Now - LaserState.StartServerTime));
	const float FireEndAge = SecondaryLaserChargeDuration + SecondaryLaserFireDuration;
	const float TotalAge = FireEndAge + SecondaryLaserRecoverDuration;

	APawn* Target = ActiveTarget.Get();
	if (!MonsterTargeting::CanAcquireOpponent(Target))
	{
		Target = ResolveCombatTargetServer();
		ActiveTarget = Target;
	}

	const bool bInCharge = (Age < SecondaryLaserChargeDuration);
	const bool bInFire   = (Age >= SecondaryLaserChargeDuration && Age < FireEndAge);

	if ((bInCharge || bInFire) && IsValid(Target))
	{
		const APawn* Body = MonsterTargeting::ContactBody(Target);
		const FVector TargetCenter = Body ? Body->GetActorLocation() : Target->GetActorLocation();
		const FVector EyeNow = GetActorLocation();
		const bool bVisible = TraceMagicBeam(EyeNow, TargetCenter).Equals(TargetCenter, 2.0);
		FVector DesiredPt = TargetCenter;
		if (bVisible)
		{
			// Unified lead prediction during BOTH Charge & 1.5s Fire sweep!
			const float LeadTime = bInCharge
				? FMath::Clamp(SecondaryLaserChargeDuration - Age + 0.12f, 0.14f, 0.52f)
				: 0.22f;
			const float MaxLead = bInCharge ? 280.f : 190.f;
			const float LeadStr = bInCharge ? 0.85f : 0.82f;
			DesiredPt = ComputeLedAimPoint(Target, EyeNow, LeadTime, MaxLead, LeadStr);
			LastVisibleAimPoint = DesiredPt;
			bHasLastVisibleAimPoint = true;
		}
		else if (bHasLastVisibleAimPoint)
		{
			DesiredPt = LastVisibleAimPoint;
		}

		const FVector DesiredDir = (DesiredPt - EyeNow).GetSafeNormal(UE_SMALL_NUMBER, ServerAimDir);
		const float TurnRate = bInCharge
			? ((Age > SecondaryLaserChargeDuration - 0.18f) ? SecondaryLaserChargeTurnRateDeg * 0.58f : SecondaryLaserChargeTurnRateDeg)
			: SecondaryLaserFireTrackRateDeg;
		ServerAimDir = FMath::RInterpConstantTo(
			ServerAimDir.Rotation(), DesiredDir.Rotation(), DeltaSeconds, TurnRate).Vector().GetSafeNormal();
		SetActorRotation(ServerAimDir.Rotation());
	}

	LaserState.AimDir = ServerAimDir;

	if (bInCharge)
	{
		LaserState.bFiring = false;
		LaserState.BeamEnd = GetCorneaMuzzleLocation();
		return;
	}

	if (bInFire)
	{
		const FVector From = GetCorneaMuzzleLocation();
		const FVector To = TraceMagicBeam(From, From + ServerAimDir * SecondaryLaserMaxRange);
		LaserState.BeamEnd = To;
		if (!LaserState.bFiring)
		{
			LaserState.bFiring = true;
			ForceNetUpdate();
		}

		// Exact 0.25s damage cadence across the 1.50 s secondary beam (6 authoritative magic-damage pulses!)
		const float FireElapsed = FMath::Clamp(Age - SecondaryLaserChargeDuration, 0.f, SecondaryLaserFireDuration);
		const int32 MaxTicks = FMath::Max(1, FMath::RoundToInt(SecondaryLaserFireDuration / FMath::Max(0.05f, SecondaryLaserTickInterval)));
		const int32 DueTicks = FMath::Min(MaxTicks, FMath::FloorToInt(FireElapsed / FMath::Max(0.05f, SecondaryLaserTickInterval)) + 1);
		while (LaserDamageTicksEmitted < DueTicks && !bDead && LaserState.bActive)
		{
			++LaserDamageTicksEmitted;
			ApplySecondaryLaserDamageTick(From, To);
		}
		return;
	}

	if (LaserState.bFiring)
	{
		LaserState.bFiring = false;
		ForceNetUpdate();
	}
	if (Age >= TotalAge)
	{
		StopSecondaryLaserServer(Now, false);
	}
}

void ARootseerSummonedEye::TickFollowAndCombatServer(float DeltaSeconds)
{
	ARootseerLordMonster* Boss = OwnerBoss.Get();
	if (!IsValid(Boss) || Boss->IsMonsterDead())
	{
		DismissWithOwnerServer(true);
		return;
	}

	const double Now = GetServerClockSeconds();
	const float AgeSinceSummon = FMath::Max(0.f, float(Now - SummonServerTime));
	const FVector DesiredPos = ComputeDesiredAnchorWorld(AgeSinceSummon);
	const float InterpRate = LaserState.bFiring ? (FollowInterpSpeed * 0.55f) : FollowInterpSpeed;
	SetActorLocation(FMath::VInterpTo(GetActorLocation(), DesiredPos, DeltaSeconds, InterpRate));

	if (IsMonsterControlled())
	{
		if (LaserState.bActive)
		{
			StopSecondaryLaserServer(Now, true);
		}
		return;
	}

	if (!IsManifested())
	{
		// Orient iris smoothly toward Boss's target while coalescing out of purple particles
		if (APawn* T = Boss->TrackedTarget.Get(); IsValid(T))
		{
			const FVector ToT = (T->GetActorLocation() + FVector(0.f, 0.f, 45.f) - GetActorLocation()).GetSafeNormal();
			SetActorRotation(FMath::RInterpTo(GetActorRotation(), ToT.Rotation(), DeltaSeconds, 5.f));
		}
		else
		{
			SetActorRotation(FMath::RInterpTo(GetActorRotation(), Boss->GetActorRotation(), DeltaSeconds, 5.f));
		}
		return;
	}

	if (LaserState.bActive)
	{
		TickSecondaryLaserServer(DeltaSeconds, Now);
		return;
	}

	// Idle predatory gaze tracking toward combat target between 7.0 s laser cooldowns!
	APawn* Target = ResolveCombatTargetServer();
	if (IsValid(Target))
	{
		const FVector LookPt = ComputeLedAimPoint(Target, GetActorLocation(), 0.16f, 140.f, 0.70f);
		const FVector LookDir = (LookPt - GetActorLocation()).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), LookDir.Rotation(), DeltaSeconds, 7.5f));

		if (Now >= NextLaserReadyTime)
		{
			StartSecondaryLaserServer(Target, Now);
		}
	}
	else
	{
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), Boss->GetActorRotation(), DeltaSeconds, 4.5f));
	}
}

float ARootseerSummonedEye::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
	if (!HasAuthority() || bDead || Damage <= 0.f) return 0.f;

	// Never take friendly fire from parent Rootseer or sibling summoned eyes
	if (Causer == this || Causer == OwnerBoss.Get() || Cast<ARootseerSummonedEye>(Causer))
	{
		return 0.f;
	}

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

	++HitFlashSerial;
	HitFlashTimer = 0.14f;

	if (APawn* Source = MonsterTargeting::DamageSourcePawn(EventInstigator, Causer);
		Applied > 0.f && MonsterTargeting::CanAcquireOpponent(Source))
	{
		RecentAttacker = Source;
		Combat->Threat.Record(this,Source,Applied);
		AttackerUntil = GetServerClockSeconds() + 12.;
		// The eye remains attached. Its owner, not the eye, can break a return.
		if (auto* Boss = OwnerBoss.Get(); Boss && !Boss->IsMonsterDead())
			if (auto* AI = Cast<AMonsterAIController>(Boss->GetController()); AI && AI->IsReturningHome())
				AI->RememberDamage(Source);
	}

	if (Health <= 0.f)
	{
		HandleDeathServer(EventInstigator, true);
	}
	else
	{
		ForceNetUpdate();
	}
	return Applied;
}

void ARootseerSummonedEye::HandleDeathServer(AController* KillerController, bool bShowRuptureBurst)
{
	if (!HasAuthority() || bDead) return;
	bDead = true;
	bSilentDismiss = !bShowRuptureBurst;
	Health = 0.f;
	if (LaserState.bActive)
	{
		StopSecondaryLaserServer(GetServerClockSeconds(), true);
	}
	if (HitSphere)
	{
		HitSphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (OwnerBoss.IsValid())
	{
		OwnerBoss->OnSummonedEyeDestroyed(this);
	}
	if (KillerController)
	{
		ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), KillerController, this);
	}
	ForceNetUpdate();

	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		HideLaserVisualsLocal(false);
		if (EyeMesh) EyeMesh->SetVisibility(false);
		if (EyeLight) { EyeLight->SetIntensity(0.f); EyeLight->SetVisibility(false); }
		if (bShowRuptureBurst)
		{
			SpawnRuptureBurstLocal();
		}
	}
	SetLifeSpan(0.35f);
}

void ARootseerSummonedEye::DismissWithOwnerServer(bool bShowRuptureBurst)
{
	if (!HasAuthority() || bDead) return;
	HandleDeathServer(nullptr, bShowRuptureBurst);
}

void ARootseerSummonedEye::OnRep_Dead()
{
	if (!bDead) return;
	if (HitSphere) HitSphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	HideLaserVisualsLocal(false);
	if (EyeMesh) EyeMesh->SetVisibility(false);
	if (EyeLight) { EyeLight->SetIntensity(0.f); EyeLight->SetVisibility(false); }
	if (!bSilentDismiss)
	{
		SpawnRuptureBurstLocal();
	}
}

void ARootseerSummonedEye::OnRep_HitFlash()
{
	HitFlashTimer = 0.14f;
}

void ARootseerSummonedEye::OnRep_LaserState()
{
	if (!LaserState.bActive)
	{
		HideLaserVisualsLocal(!bDead);
	}
	else if (!LaserState.bFiring)
	{
		bHasSmoothedBeamEnd = false;
	}
}

void ARootseerSummonedEye::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bDead) return;

	if (HasAuthority())
	{
		TickFollowAndCombatServer(DeltaSeconds);
	}
	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		UpdatePresentationLocal(DeltaSeconds);
	}
}

// ============================================================================
// Client-Only Purple-Particle Coalesce Fade-In, Secondary Laser VFX & Audio
// ============================================================================

void ARootseerSummonedEye::InitVisualsAndAudioLocal()
{
	if (bVisualsInitialized || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	bVisualsInitialized = true;

	UStaticMesh* EyeSM   = LoadObject<UStaticMesh>(nullptr, RootseerEyeAssets::EyeMeshPath);
	UStaticMesh* LineSM  = LoadObject<UStaticMesh>(nullptr, RootseerEyeAssets::EnergyLineMeshPath);
	UStaticMesh* CylSM   = LoadObject<UStaticMesh>(nullptr, RootseerEyeAssets::CylinderMeshPath);
	UStaticMesh* SphSM   = LoadObject<UStaticMesh>(nullptr, RootseerEyeAssets::SphereMeshPath);
	UStaticMesh* RingSM  = LoadObject<UStaticMesh>(nullptr, RootseerEyeAssets::ImpactRingMeshPath);

	UMaterialInterface* EyeMat     = LoadObject<UMaterialInterface>(nullptr, RootseerEyeAssets::EyeMatPath);
	UMaterialInterface* BeamMat    = LoadObject<UMaterialInterface>(nullptr, RootseerEyeAssets::VoidLaserMatPath);
	UMaterialInterface* OrbMat     = LoadObject<UMaterialInterface>(nullptr, RootseerEyeAssets::VoidOrbMatPath);
	UMaterialInterface* TendrilMat = LoadObject<UMaterialInterface>(nullptr, RootseerEyeAssets::VoidTendrilMatPath);
	UMaterialInterface* RingMat    = LoadObject<UMaterialInterface>(nullptr, RootseerEyeAssets::RuptureRingMatPath);

	if (EyeMesh && EyeSM)
	{
		EyeMesh->SetStaticMesh(EyeSM);
		if (EyeMat)
		{
			EyeMeshMID = EyeMesh->CreateDynamicMaterialInstance(0, EyeMat);
		}
		EyeMesh->SetVisibility(!bDead);
	}
	if (StreamsISM && (LineSM || CylSM))
	{
		StreamsISM->SetStaticMesh(LineSM ? LineSM : CylSM);
		if (TendrilMat) StreamsMID = StreamsISM->CreateDynamicMaterialInstance(0, TendrilMat);
		StreamPoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), RootseerEyeAssets::TotalEyeStreamCount);
		StreamsISM->ClearInstances();
		StreamsISM->AddInstances(StreamPoses, false, false, false);
		StreamsISM->SetVisibility(false);
	}
	if (BeamMesh && CylSM)
	{
		BeamMesh->SetStaticMesh(CylSM);
		if (BeamMat) BeamMID = BeamMesh->CreateDynamicMaterialInstance(0, BeamMat);
		BeamMesh->SetVisibility(false);
	}
	if (EyeOrbMesh && SphSM)
	{
		EyeOrbMesh->SetStaticMesh(SphSM);
		if (OrbMat) EyeOrbMID = EyeOrbMesh->CreateDynamicMaterialInstance(0, OrbMat);
		EyeOrbMesh->SetVisibility(false);
	}
	if (ImpactOrbMesh && SphSM)
	{
		ImpactOrbMesh->SetStaticMesh(SphSM);
		if (OrbMat) ImpactOrbMID = ImpactOrbMesh->CreateDynamicMaterialInstance(0, OrbMat);
		ImpactOrbMesh->SetVisibility(false);
	}
	if (ImpactRingMesh && RingSM)
	{
		ImpactRingMesh->SetStaticMesh(RingSM);
		if (RingMat) ImpactRingMID = ImpactRingMesh->CreateDynamicMaterialInstance(0, RingMat);
		ImpactRingMesh->SetVisibility(false);
	}

	if (GetWorld() && GetWorld()->IsGameWorld() && !LaserSustainAudio)
	{
		LaserAttackSound = LoadObject<USoundBase>(nullptr, RootseerEyeAssets::LaserAttackSndPath);
		LaserLoopSound   = LoadObject<USoundBase>(nullptr, RootseerEyeAssets::LaserLoopSndPath);
		LaserTailSound   = LoadObject<USoundBase>(nullptr, RootseerEyeAssets::LaserTailSndPath);

		auto MakeVoice = [this](FName Name) -> UAudioComponent*
		{
			UAudioComponent* V = NewObject<UAudioComponent>(this, Name);
			V->SetupAttachment(GetRootComponent());
			V->bAutoActivate = false;
			V->bAutoDestroy = false;
			V->bStopWhenOwnerDestroyed = true;
			V->bAllowSpatialization = true;
			V->bOverrideAttenuation = true;
			V->AttenuationOverrides.bAttenuate = true;
			V->AttenuationOverrides.bSpatialize = true;
			V->AttenuationOverrides.AttenuationShapeExtents = FVector(420.f, 0.f, 0.f);
			V->AttenuationOverrides.FalloffDistance = 3400.f;
			V->RegisterComponent();
			return V;
		};
		LaserSustainAudio = MakeVoice(TEXT("RootseerEyeLaserSustain"));
		LaserEdgeAudio    = MakeVoice(TEXT("RootseerEyeLaserEdge"));
	}
}

void ARootseerSummonedEye::SpawnRuptureBurstLocal()
{
	if (bRuptureSpawnedLocal || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	bRuptureSpawnedLocal = true;
	ARootseerDeathBurstVFX::SpawnMidAirRuptureLocal(GetWorld(), nullptr, GetActorLocation());
}

void ARootseerSummonedEye::HideLaserVisualsLocal(bool bPlayTailAudio)
{
	bHasSmoothedBeamEnd = false;
	if (BeamMesh && BeamMesh->IsVisible()) BeamMesh->SetVisibility(false);
	if (EyeOrbMesh && EyeOrbMesh->IsVisible()) EyeOrbMesh->SetVisibility(false);
	if (ImpactOrbMesh && ImpactOrbMesh->IsVisible()) ImpactOrbMesh->SetVisibility(false);
	if (ImpactRingMesh && ImpactRingMesh->IsVisible()) ImpactRingMesh->SetVisibility(false);
	if (StreamsISM && StreamsISM->IsVisible()) StreamsISM->SetVisibility(false);
	StopLaserAudioLocal(bPlayTailAudio);
}

void ARootseerSummonedEye::StopLaserAudioLocal(bool bWithTail)
{
	if (!LaserSustainAudio || !LaserEdgeAudio)
	{
		bAudioChargeActive = false;
		bAudioFireActive = false;
		return;
	}
	const bool bHad = bAudioChargeActive || bAudioFireActive;
	bAudioChargeActive = false;
	bAudioFireActive = false;
	if (!bWithTail || bDead || !bHad)
	{
		if (LaserSustainAudio->IsPlaying()) LaserSustainAudio->Stop();
		if (LaserEdgeAudio->IsPlaying()) LaserEdgeAudio->Stop();
		return;
	}
	LaserSustainAudio->FadeOut(0.15f, 0.f, EAudioFaderCurve::Sin);
	if (LaserTailSound)
	{
		LaserEdgeAudio->Stop();
		LaserEdgeAudio->SetSound(LaserTailSound);
		LaserEdgeAudio->SetPitchMultiplier(1.18f);
		LaserEdgeAudio->SetVolumeMultiplier(0.58f);
		LaserEdgeAudio->FadeIn(0.02f, 0.9f, 0.f, EAudioFaderCurve::Sin);
	}
}

void ARootseerSummonedEye::UpdateLaserAudioLocal(bool bCharging, bool bFiring, float ChargeAlpha, float FireElapsed, const FVector& Muzzle)
{
	if (!LaserSustainAudio || !LaserEdgeAudio || bDead) return;
	LaserSustainAudio->SetWorldLocation(Muzzle);
	LaserEdgeAudio->SetWorldLocation(Muzzle);

	if (bFiring)
	{
		if (!bAudioFireActive || LaserAudioSerial != LaserState.Serial)
		{
			LaserAudioSerial = LaserState.Serial;
			bAudioChargeActive = false;
			bAudioFireActive = true;
			constexpr float Pitch = 1.18f; // Higher crystalline harmonic contrasting Rootseer's deep 0.84x primary beam
			LaserSustainAudio->SetPitchMultiplier(Pitch);
			LaserSustainAudio->SetVolumeMultiplier(0.58f);
			LaserEdgeAudio->SetPitchMultiplier(Pitch);
			LaserEdgeAudio->SetVolumeMultiplier(0.64f);
			const float Cursor = FMath::Max(0.f, FireElapsed) * Pitch;
			const bool bOnset = LaserAttackSound && Cursor < 0.20f;
			if (bOnset)
			{
				LaserEdgeAudio->SetSound(LaserAttackSound);
				LaserEdgeAudio->FadeIn(0.01f, 1.0f, Cursor, EAudioFaderCurve::Sin);
			}
			if (LaserLoopSound)
			{
				LaserSustainAudio->SetSound(LaserLoopSound);
				LaserSustainAudio->FadeIn(bOnset ? 0.22f : 0.05f, 1.0f, FMath::Fmod(Cursor, RootseerEyeAssets::LaserLoopSeconds), EAudioFaderCurve::Sin);
			}
		}
		return;
	}
	if (bCharging)
	{
		if (!bAudioChargeActive || LaserAudioSerial != LaserState.Serial)
		{
			LaserAudioSerial = LaserState.Serial;
			bAudioChargeActive = true;
			bAudioFireActive = false;
			if (LaserLoopSound)
			{
				LaserSustainAudio->SetSound(LaserLoopSound);
				LaserSustainAudio->FadeIn(0.20f, 0.28f, 0.f, EAudioFaderCurve::Sin);
			}
		}
		LaserSustainAudio->SetPitchMultiplier(FMath::Lerp(0.82f, 1.24f, ChargeAlpha * ChargeAlpha));
		LaserSustainAudio->SetVolumeMultiplier(FMath::Lerp(0.18f, 0.48f, ChargeAlpha));
		return;
	}
	if (bAudioChargeActive || bAudioFireActive)
	{
		StopLaserAudioLocal(bAudioFireActive);
	}
}

void ARootseerSummonedEye::UpdateCoalesceVortexLocal(const FVector& Center, float MatAlpha, float ClockSec)
{
	if (!StreamsISM || StreamPoses.Num() < RootseerEyeAssets::TotalEyeStreamCount) return;

	StreamsISM->SetWorldLocation(Center);
	if (StreamsMID)
	{
		StreamsMID->SetScalarParameterValue(TEXT("Intensity"), 1.35f + 1.45f * FMath::Sin(MatAlpha * PI));
	}

	// 48 swirling violet energy filaments spiraling radially INWARD from R=155 cm -> R=10 cm to coalesce the eyeball!
	// First 12 streams ALSO arc directly from Rootseer's matching outer crown branch into this floating eye!
	FVector BossBranchOff = FVector::ZeroVector;
	bool bHasBossLink = false;
	if (const ARootseerLordMonster* Boss = OwnerBoss.Get())
	{
		const FName BoneName = (SideSign < 0) ? FName(TEXT("branch_l_outer_02")) : FName(TEXT("branch_r_outer_02"));
		if (Boss->GetMesh() && Boss->GetMesh()->DoesSocketExist(BoneName))
		{
			BossBranchOff = Boss->GetMesh()->GetSocketLocation(BoneName) - Center;
		}
		else
		{
			BossBranchOff = Boss->GetActorLocation() + FVector(0.f, float(SideSign) * 110.f, 180.f) - Center;
		}
		bHasBossLink = true;
	}

	const float FadeEnv = FMath::Clamp((1.f - MatAlpha) / 0.22f, 0.f, 1.f);
	for (int32 i = 0; i < RootseerEyeAssets::TotalEyeStreamCount; ++i)
	{
		const float SeedA = FMath::Frac(float(i + 1) * 0.618034f);
		const float SeedB = FMath::Frac(float(i + 1) * 0.754878f);

		if (bHasBossLink && i < 12)
		{
			const float T = FMath::Frac(ClockSec * (1.85f + 0.95f * SeedA) + SeedB);
			const float U = T * T;
			const float InvU = 1.f - U;
			const FVector P1 = BossBranchOff * 0.50f + FVector(0.f, float(SideSign) * 24.f, 45.f + 22.f * SeedA);
			const FVector Pos = (InvU * InvU) * BossBranchOff + (2.f * InvU * U) * P1;
			const FVector Tang = (2.f * InvU) * (P1 - BossBranchOff) - (2.f * U) * P1;
			const FVector Axis = Tang.GetSafeNormal(UE_SMALL_NUMBER, -BossBranchOff.GetSafeNormal());
			const float Env = FMath::Sin(T * PI) * FadeEnv;
			StreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Pos, FVector(34.f * Env, 0.85f * Env, 0.85f * Env));
		}
		else
		{
			// 3D spherical spiral inward coalesce particles condensing straight into the eye core!
			const float Phase = FMath::Frac(ClockSec * (1.65f + 1.10f * SeedA) + SeedB);
			const float InU = FMath::Pow(Phase, 1.35f);
			const float Az = float(i) * 2.39996f + ClockSec * 4.6f + InU * 3.2f;
			const float El = FMath::Lerp(-1.15f, 1.15f, SeedB);
			const float CosEl = FMath::Cos(El);
			const FVector OutDir(FMath::Cos(Az) * CosEl, FMath::Sin(Az) * CosEl, FMath::Sin(El));
			const FVector SwirlDir = FVector::CrossProduct(FVector::UpVector, OutDir).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
			const float Rad = FMath::Lerp(155.f - 45.f * MatAlpha, 12.f, InU);
			const FVector Dir = (-OutDir * 0.72f + SwirlDir * 0.69f).GetSafeNormal();
			const float Env = FMath::Sin(Phase * PI) * FadeEnv;
			const float Len = FMath::Lerp(28.f, 12.f, InU) * Env;
			const float Wid = (0.75f + 0.65f * SeedA) * Env;
			StreamPoses[i] = FTransform(Dir.ToOrientationQuat(), OutDir * Rad, FVector(Len, Wid, Wid));
		}
	}
	StreamsISM->BatchUpdateInstancesTransforms(0, StreamPoses, false, true, true);
}

void ARootseerSummonedEye::UpdateChargeStreamsLocal(const FVector& Muzzle, const FVector& Dir, float ChargeAlpha, float ClockSec)
{
	if (!StreamsISM || StreamPoses.Num() < RootseerEyeAssets::TotalEyeStreamCount) return;

	const FVector Up = FVector::CrossProduct(Dir, FVector::RightVector).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Right = FVector::CrossProduct(Up, Dir).GetSafeNormal();
	StreamsISM->SetWorldLocation(Muzzle);
	if (StreamsMID)
	{
		StreamsMID->SetScalarParameterValue(TEXT("Intensity"), 1.05f + 1.35f * ChargeAlpha * ChargeAlpha);
	}

	for (int32 i = 0; i < RootseerEyeAssets::TotalEyeStreamCount; ++i)
	{
		const float Seed = FMath::Frac(float(i + 1) * 0.618034f);
		const float T = FMath::Frac(ClockSec * (2.6f + 1.2f * Seed) + float(i) * 0.417f);
		const float U = T * T;
		const float Ang = float(i) * 2.39996f + ClockSec * 5.8f + U * 2.4f;
		const FVector Radial = Right * FMath::Cos(Ang) + Up * FMath::Sin(Ang);
		// Siphon smoothly from rear mycelium tendrils (-55 cm) forward around the eye into the cornea muzzle!
		const FVector P0 = -Dir * (56.f + 22.f * Seed) + Radial * (36.f + 14.f * Seed);
		const FVector P1 = -Dir * 14.f + Radial * (44.f - 18.f * ChargeAlpha);
		const float InvU = 1.f - U;
		const FVector Pos = (InvU * InvU) * P0 + (2.f * InvU * U) * P1;
		const FVector Tang = (2.f * InvU) * (P1 - P0) - (2.f * U) * P1;
		const FVector Axis = Tang.GetSafeNormal(UE_SMALL_NUMBER, Dir);
		const float Env = FMath::Sin(T * PI);
		const float Wid = (0.58f + 0.72f * ChargeAlpha) * Env;
		StreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Pos, FVector(24.f * Env, Wid, Wid));
	}
	StreamsISM->BatchUpdateInstancesTransforms(0, StreamPoses, false, true, true);
}

void ARootseerSummonedEye::UpdateFireStreamsLocal(const FVector& Muzzle, const FVector& Dir, float Length, float FireElapsed, bool bHitSolid)
{
	if (!StreamsISM || StreamPoses.Num() < RootseerEyeAssets::TotalEyeStreamCount) return;

	const FVector Up = FVector::CrossProduct(Dir, FVector::RightVector).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Right = FVector::CrossProduct(Up, Dir).GetSafeNormal();
	StreamsISM->SetWorldLocation(Muzzle);
	if (StreamsMID)
	{
		StreamsMID->SetScalarParameterValue(TEXT("Intensity"), 2.0f);
	}

	for (int32 i = 0; i < RootseerEyeAssets::TotalEyeStreamCount; ++i)
	{
		const float Seed = FMath::Frac(float(i + 1) * 0.618034f);
		if (i < RootseerEyeAssets::FireHelixCount)
		{
			const float P = FMath::Frac(FireElapsed * (2.5f + 1.0f * Seed) + float(i) * 0.371f);
			const float Ang = float(i) * 2.39996f + P * 10.5f - FireElapsed * 8.5f;
			float S, C;
			FMath::SinCos(&S, &C, Ang);
			const FVector RadDir = Right * C + Up * S;
			const FVector TanDir = Up * C - Right * S;
			const float Rad = SecondaryLaserBeamRadius * (0.82f + 0.30f * Seed);
			const float DistAlong = FMath::Lerp(16.f, FMath::Max(32.f, Length - 16.f), P);
			const FVector Axis = (Dir * 0.94f + TanDir * 0.32f).GetSafeNormal();
			const float Env = FMath::Sin(P * PI);
			const float Span = FMath::Clamp(Length * 0.08f, 24.f, 52.f) * Env;
			const float Wid = (0.72f + 0.55f * Seed) * Env;
			StreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Dir * DistAlong + RadDir * Rad, FVector(Span, Wid, Wid));
		}
		else if (bHitSolid)
		{
			const int32 SIdx = i - RootseerEyeAssets::FireHelixCount;
			const float P = FMath::Frac(FireElapsed * (3.2f + 1.4f * Seed) + float(SIdx) * 0.523f);
			const float Ang = float(SIdx) * 2.39996f + FireElapsed * 1.6f;
			float S, C;
			FMath::SinCos(&S, &C, Ang);
			const FVector RadDir = Right * C + Up * S;
			const float SplashR = 12.f + (48.f + 38.f * Seed) * P;
			const float BackOff = 8.f + (18.f + 34.f * Seed) * P;
			const FVector Axis = (RadDir - Dir * (0.35f + 0.40f * Seed)).GetSafeNormal();
			const float Env = FMath::Sin(P * PI);
			const float Span = (16.f + 20.f * Seed) * (1.f - 0.35f * P);
			const float Wid = (0.75f + 0.65f * Seed) * Env;
			StreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Dir * FMath::Max(10.f, Length - BackOff) + RadDir * SplashR, FVector(Span, Wid, Wid));
		}
		else
		{
			StreamPoses[i] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
		}
	}
	StreamsISM->BatchUpdateInstancesTransforms(0, StreamPoses, false, true, true);
}

void ARootseerSummonedEye::UpdatePresentationLocal(float DeltaSeconds, float ForcedSummonAge, float ForcedLaserAge)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	if (!bVisualsInitialized)
	{
		InitVisualsAndAudioLocal();
	}

	LocalVisualClock += DeltaSeconds;
	HitFlashTimer = FMath::Max(0.f, HitFlashTimer - DeltaSeconds);

	const float SummonAge = (ForcedSummonAge >= 0.f)
		? ForcedSummonAge
		: ((SummonServerTime > 0.0) ? FMath::Max(0.f, float(GetServerClockSeconds() - SummonServerTime)) : MaterializeDuration);
	const float MatU = FMath::Clamp(SummonAge / FMath::Max(0.15f, MaterializeDuration), 0.f, 1.f);
	const float MatEase = FMath::SmoothStep(0.f, 1.f, MatU);

	// 1) Smooth purple-particle materialize scale & dissolve fade-in (`MaterializeAlpha: 0 -> 1`)
	if (EyeMesh)
	{
		const float ScaleFactor = FMath::Lerp(0.42f, 1.0f, FMath::Pow(MatEase, 0.72f));
		// Subtle structural recoil shudder during secondary laser fire!
		FVector RecoilOff = FVector::ZeroVector;
		if (LaserState.bActive && LaserState.bFiring)
		{
			RecoilOff = FVector(
				-4.5f - 2.2f * FMath::Sin(LocalVisualClock * 46.f),
				1.8f * FMath::Cos(LocalVisualClock * 39.f),
				1.8f * FMath::Sin(LocalVisualClock * 51.f));
		}
		EyeMesh->SetRelativeLocation(RecoilOff);
		EyeMesh->SetRelativeScale3D(FVector(ScaleFactor));
		EyeMesh->SetVisibility(!bDead && MatU > 0.06f);
	}

	// 2) Materialize purple-particle coalesce phase (0..1.35 s)
	if (MatU < 1.f && !LaserState.bActive)
	{
		const FVector Center = GetActorLocation();
		if (StreamsISM)
		{
			StreamsISM->SetVisibility(true);
			UpdateCoalesceVortexLocal(Center, MatEase, SummonAge);
		}
		if (EyeOrbMesh)
		{
			const float OrbEnv = FMath::Sin(MatEase * PI);
			const float OrbS = FMath::Lerp(0.14f, 0.72f, OrbEnv);
			EyeOrbMesh->SetWorldLocation(Center);
			EyeOrbMesh->SetWorldScale3D(FVector(FMath::Max(0.02f, OrbS)));
			EyeOrbMesh->SetVisibility(OrbEnv > 0.04f);
			if (EyeOrbMID) EyeOrbMID->SetScalarParameterValue(TEXT("Intensity"), 1.35f * OrbEnv);
		}
		if (ImpactRingMesh)
		{
			const float RingU = FMath::Clamp((MatU - 0.55f) / 0.45f, 0.f, 1.f);
			ImpactRingMesh->SetVisibility(RingU > 0.02f && RingU < 0.98f);
			if (RingU > 0.02f && RingU < 0.98f)
			{
				const float RS = FMath::Lerp(0.42f, 1.12f, RingU);
				ImpactRingMesh->SetWorldLocation(Center);
				ImpactRingMesh->SetWorldRotation(FRotationMatrix::MakeFromZ(GetActorForwardVector()).ToQuat() * FQuat(FVector::UpVector, SummonAge * 4.f));
				ImpactRingMesh->SetWorldScale3D(FVector(RS, RS, 0.36f));
				if (ImpactRingMID)
				{
					ImpactRingMID->SetScalarParameterValue(TEXT("Progress"), RingU);
					ImpactRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Sin(RingU * PI) * 0.62f);
				}
			}
		}
		if (BeamMesh) BeamMesh->SetVisibility(false);
		if (ImpactOrbMesh) ImpactOrbMesh->SetVisibility(false);
		if (EyeMeshMID)
		{
			EyeMeshMID->SetScalarParameterValue(TEXT("MaterializeAlpha"), MatEase);
			EyeMeshMID->SetScalarParameterValue(TEXT("EyeGlowIntensity"), 1.65f + 1.45f * MatEase);
			EyeMeshMID->SetScalarParameterValue(TEXT("MyceliumPulse"), 1.45f + 1.25f * (1.f - MatEase));
			EyeMeshMID->SetScalarParameterValue(TEXT("ChargeViolet"), 1.0f - MatEase * 0.65f);
			EyeMeshMID->SetScalarParameterValue(TEXT("HitFlash"), HitFlashTimer / 0.14f);
		}
		if (EyeLight)
		{
			EyeLight->SetVisibility(true);
			EyeLight->SetLightColor(FLinearColor(0.76f, 0.16f, 1.0f));
			EyeLight->SetIntensity(0.65f + 1.75f * FMath::Sin(MatEase * PI));
		}
		return;
	}

	// 3) Post-manifestation: Secondary 1.5s Purple Laser Presentation (or Idle hovering gaze)
	float ChgAlpha = 0.f;
	float FireAlpha = 0.f;
	float PulseBeat = 0.f;
	const FVector Muzzle = GetCorneaMuzzleLocation();

	if (LaserState.bActive && !bDead)
	{
		const float Age = (ForcedLaserAge >= 0.f)
			? ForcedLaserAge
			: FMath::Max(0.f, float(GetServerClockSeconds() - LaserState.StartServerTime));
		const float FireEndAge = SecondaryLaserChargeDuration + SecondaryLaserFireDuration;
		const bool bInCharge = (Age < SecondaryLaserChargeDuration) || (!LaserState.bFiring && Age < SecondaryLaserChargeDuration + 0.2f);
		const bool bInFire   = LaserState.bFiring && (Age >= SecondaryLaserChargeDuration) && (Age < FireEndAge);
		const bool bInRec    = !bInCharge && !bInFire;

		ChgAlpha = bInCharge ? FMath::Clamp(Age / FMath::Max(0.1f, SecondaryLaserChargeDuration), 0.f, 1.f) : 0.f;
		const float FireElapsed = bInFire ? FMath::Max(0.f, Age - SecondaryLaserChargeDuration) : 0.f;
		const float RecAlpha = bInRec ? FMath::Clamp(1.f - (Age - FireEndAge) / FMath::Max(0.1f, SecondaryLaserRecoverDuration), 0.f, 1.f) : 0.f;
		PulseBeat = bInFire ? FMath::Square(1.f - FMath::Frac(FireElapsed / FMath::Max(0.05f, SecondaryLaserTickInterval))) : 0.f;
		FireAlpha = bInFire ? 1.f : (bInRec ? RecAlpha * 0.45f : 0.f);

		UpdateLaserAudioLocal(bInCharge, bInFire, ChgAlpha, FireElapsed, Muzzle);

		if (EyeOrbMesh)
		{
			const float OrbS = bInCharge ? FMath::Lerp(0.12f, 0.62f, ChgAlpha * ChgAlpha)
				: (bInFire ? (0.68f + 0.16f * PulseBeat) : (0.50f * RecAlpha));
			EyeOrbMesh->SetWorldLocation(Muzzle);
			EyeOrbMesh->SetWorldScale3D(FVector(FMath::Max(0.02f, OrbS)));
			EyeOrbMesh->SetVisibility(OrbS > 0.03f);
			if (EyeOrbMID) EyeOrbMID->SetScalarParameterValue(TEXT("Intensity"), bInFire ? (2.1f + 0.7f * PulseBeat) : (0.9f + 1.4f * ChgAlpha));
		}

		const FVector AimDir = FVector(LaserState.AimDir).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
		if (bInCharge)
		{
			if (BeamMesh) BeamMesh->SetVisibility(false);
			if (ImpactOrbMesh) ImpactOrbMesh->SetVisibility(false);
			if (ImpactRingMesh) ImpactRingMesh->SetVisibility(false);
			if (StreamsISM)
			{
				StreamsISM->SetVisibility(true);
				UpdateChargeStreamsLocal(Muzzle, AimDir, ChgAlpha, LocalVisualClock);
			}
		}
		else if (bInFire)
		{
			const FVector TargetEnd = FVector(LaserState.BeamEnd);
			if (!bHasSmoothedBeamEnd)
			{
				SmoothedClientBeamEnd = TargetEnd;
				bHasSmoothedBeamEnd = true;
			}
			else
			{
				SmoothedClientBeamEnd = FMath::VInterpTo(SmoothedClientBeamEnd, TargetEnd, DeltaSeconds, 28.f);
			}
			const FVector Seg = SmoothedClientBeamEnd - Muzzle;
			const float Len = float(Seg.Size());
			const bool bLit = Len > 10.f;
			const bool bHitSolid = bLit && (Len < SecondaryLaserMaxRange - 6.f);

			if (BeamMesh)
			{
				BeamMesh->SetVisibility(bLit);
				if (bLit)
				{
					const FVector Dir = Seg / Len;
					// Slimmer secondary beam matching 24 cm gameplay radius (vs Rootseer's 38 cm primary beam!)
					const float Thick = ((SecondaryLaserBeamRadius * 1.15f) / 50.f) * (1.f + 0.14f * PulseBeat);
					BeamMesh->SetWorldTransform(FTransform(
						FRotationMatrix::MakeFromZ(Dir).ToQuat(),
						Muzzle + Seg * 0.5f,
						FVector(Thick, Thick, Len / 100.f)));
					if (BeamMID)
					{
						BeamMID->SetScalarParameterValue(TEXT("PulseOffset"), Len * 0.5f - FireElapsed * 840.f);
						BeamMID->SetScalarParameterValue(TEXT("Intensity"), 1.05f + 0.38f * PulseBeat);
					}
					if (StreamsISM)
					{
						StreamsISM->SetVisibility(true);
						UpdateFireStreamsLocal(Muzzle, Dir, Len, FireElapsed, bHitSolid);
					}
					if (ImpactOrbMesh)
					{
						ImpactOrbMesh->SetVisibility(bHitSolid);
						if (bHitSolid)
						{
							ImpactOrbMesh->SetWorldLocation(SmoothedClientBeamEnd - Dir * 6.f);
							ImpactOrbMesh->SetWorldScale3D(FVector(0.72f + 0.22f * PulseBeat));
							if (ImpactOrbMID) ImpactOrbMID->SetScalarParameterValue(TEXT("Intensity"), 1.85f + 0.75f * PulseBeat);
						}
					}
					if (ImpactRingMesh)
					{
						ImpactRingMesh->SetVisibility(bHitSolid);
						if (bHitSolid)
						{
							const float RCyc = FMath::Frac(FireElapsed / FMath::Max(0.05f, SecondaryLaserTickInterval));
							const float RSc = FMath::Lerp(0.32f, 1.25f, 1.f - FMath::Pow(1.f - RCyc, 2.2f));
							ImpactRingMesh->SetWorldLocation(SmoothedClientBeamEnd - Dir * 5.f);
							ImpactRingMesh->SetWorldRotation(FRotationMatrix::MakeFromZ(-Dir).ToQuat() * FQuat(FVector::UpVector, FireElapsed * 5.f));
							ImpactRingMesh->SetWorldScale3D(FVector(RSc, RSc, 0.45f));
							if (ImpactRingMID)
							{
								ImpactRingMID->SetScalarParameterValue(TEXT("Progress"), RCyc);
								ImpactRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - RCyc * RCyc, 0.f, 1.f));
							}
						}
					}
				}
			}
		}
		else
		{
			if (BeamMesh) BeamMesh->SetVisibility(false);
			if (StreamsISM) StreamsISM->SetVisibility(false);
			if (ImpactOrbMesh) ImpactOrbMesh->SetVisibility(false);
			if (ImpactRingMesh) ImpactRingMesh->SetVisibility(false);
		}
	}
	else
	{
		HideLaserVisualsLocal(false);
	}

	const float VioletMix = FMath::Clamp(FMath::Max(ChgAlpha, FireAlpha), 0.f, 1.f);
	if (EyeMeshMID)
	{
		auto PushEyeScalar = [this](FName Name, float Value, float& Cached)
		{
			if (!FMath::IsNearlyEqual(Value, Cached, 0.005f))
			{
				EyeMeshMID->SetScalarParameterValue(Name, Value);
				Cached = Value;
			}
		};
		PushEyeScalar(TEXT("MaterializeAlpha"), 1.0f, LastPushedMatAlpha);
		PushEyeScalar(TEXT("EyeGlowIntensity"), 1.25f + 2.45f * VioletMix + 0.65f * PulseBeat + 0.18f * FMath::Sin(LocalVisualClock * 3.2f), LastPushedEyeGlow);
		PushEyeScalar(TEXT("MyceliumPulse"), 0.85f + 1.65f * VioletMix + 0.15f * FMath::Cos(LocalVisualClock * 2.5f), LastPushedMycelium);
		PushEyeScalar(TEXT("ChargeViolet"), VioletMix, LastPushedChargeViolet);
		PushEyeScalar(TEXT("HitFlash"), HitFlashTimer / 0.14f, LastPushedHitFlash);
	}
	if (EyeLight)
	{
		EyeLight->SetVisibility(true);
		EyeLight->SetLightColor(FMath::Lerp(FLinearColor(0.95f, 0.16f, 0.34f), FLinearColor(0.76f, 0.16f, 1.0f), VioletMix));
		EyeLight->SetIntensity(0.72f + 1.85f * VioletMix + 0.75f * PulseBeat);
	}
}

#if WITH_EDITOR
bool ARootseerSummonedEye::PreviewSummonedEyeStage(float SummonAgeSec, float LaserAgeSec, const FVector& TargetWorldPos)
{
	InitVisualsAndAudioLocal();
	bDead = false;
	const double FakeNow = GetServerClockSeconds();
	SummonServerTime = FakeNow - double(FMath::Max(0.f, SummonAgeSec));

	const FVector Dir = (TargetWorldPos - GetActorLocation()).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
	SetActorRotation(Dir.Rotation());

	if (LaserAgeSec >= 0.f && SummonAgeSec >= MaterializeDuration)
	{
		++LaserState.Serial;
		LaserState.bActive = true;
		LaserState.StartServerTime = FakeNow - double(LaserAgeSec);
		LaserState.AimDir = Dir;
		LaserState.bFiring = (LaserAgeSec >= SecondaryLaserChargeDuration && LaserAgeSec < (SecondaryLaserChargeDuration + SecondaryLaserFireDuration));
		LaserState.BeamEnd = LaserState.bFiring ? TargetWorldPos : GetCorneaMuzzleLocation();
		bHasSmoothedBeamEnd = false;
	}
	else
	{
		LaserState.bActive = false;
		LaserState.bFiring = false;
	}

	LocalVisualClock = FMath::Max(SummonAgeSec, FMath::Max(0.f, LaserAgeSec));
	UpdatePresentationLocal(0.016f, SummonAgeSec, LaserAgeSec);
	return true;
}
#endif

// ============================================================================
// ARootseerLordMonster — Skill 3: Summon Twin Floating Eyes (CD 28s)
// ============================================================================

int32 ARootseerLordMonster::GetLivingSummonedEyeCount() const
{
	int32 Count = 0;
	for (int32 i = 0; i < 4; ++i)
	{
		if (const ARootseerSummonedEye* Eye = SummonedEyes[i].Get(); IsValid(Eye) && !Eye->IsMonsterDead())
		{
			++Count;
		}
	}
	return Count;
}

void ARootseerLordMonster::OnSummonedEyeDestroyed(ARootseerSummonedEye* Eye)
{
	for (int32 i = 0; i < 4; ++i)
	{
		if (SummonedEyes[i].Get() == Eye)
		{
			SummonedEyes[i].Reset();
		}
	}
}

void ARootseerLordMonster::DismissSummonedEyesServer(bool bOnlyUnmanifested, bool bShowRuptureBurst)
{
	if (!HasAuthority()) return;
	for (int32 i = 0; i < 4; ++i)
	{
		if (ARootseerSummonedEye* Eye = SummonedEyes[i].Get(); IsValid(Eye) && !Eye->IsMonsterDead())
		{
			if (!bOnlyUnmanifested || !Eye->IsManifested())
			{
				Eye->DismissWithOwnerServer(bShowRuptureBurst);
				SummonedEyes[i].Reset();
			}
		}
	}
}

bool ARootseerLordMonster::CanCastSummonEyesAttack(APawn* Candidate, double Now) const
{
	if (!HasAuthority() || IsMonsterDead() || IsMonsterControlled() || IsMonsterBusy())
	{
		return false;
	}
	if (!MonsterTargeting::IsLivingOpponent(Candidate))
	{
		return false;
	}
	if (Now < NextSummonEyesReadyTime)
	{
		return false;
	}
	// Only cast Skill 3 when at least one symmetric eye slot is open (2 max in Phase 1, 4 max in Phase 2 Rooted!)
	if (GetLivingSummonedEyeCount() >= GetEffectiveMaxSummonedEyes())
	{
		return false;
	}

	const APawn* Body = MonsterTargeting::ContactBody(Candidate);
	if (!Body) return false;
	const FVector MyLoc = GetActorLocation();
	const FVector VictimPt = Body->GetActorLocation();
	if (FMath::Abs(VictimPt.Z - MyLoc.Z) > GetMonsterVerticalTolerance() + 180.f)
	{
		return false;
	}
	return FVector::DistSquared2D(MyLoc, VictimPt) <= FMath::Square(SummonEyesTriggerRange);
}

bool ARootseerLordMonster::StartSummonEyesCastServer(APawn* Candidate, double Now)
{
	if (!HasAuthority() || !CanCastSummonEyesAttack(Candidate, Now))
	{
		return false;
	}
	UWorld* World = GetWorld();
	if (!World) return false;

	if (!bIsRootedTreeForm)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
		}
	}

	TrackedTarget = Candidate;
	ActiveAttackKind = ERootseerLordAttackKind::SummonEyes;

	// Commit 28s cooldown IMMEDIATELY on cast start (prevents 0-CD interrupt spam!)
	NextSummonEyesReadyTime = Now + double(SummonEyesCastDuration + SummonEyesCooldown);
	CachedAttackEvalTime = -100.0;

	++SummonCastState.Serial;
	SummonCastState.bActive = true;
	SummonCastState.StartServerTime = Now;

	// Spawn symmetric floating eyes (2 in Phase 1, 4 in Phase 2 Rooted!) in their 1.35 s purple-particle coalesce fade-in!
	// Natural staggered fire cadence weaves clean crossfire pressure instead of simultaneous single-frame bursts.
	FActorSpawnParameters SP;
	SP.Owner = this;
	SP.Instigator = this;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	const int32 MaxSlots = GetEffectiveMaxSummonedEyes();
	const FRotator UpperYawRot(0.f, GetUpperAimYaw(), 0.f);
	static const float StaggerDelays[4] = { 0.85f, 1.55f, 2.25f, 2.95f };
	static const FVector FourEyeInitOffs[4] = {
		FVector(48.f, -148.f, 162.f),
		FVector(48.f,  148.f, 162.f),
		FVector(16.f, -278.f,  98.f),
		FVector(16.f,  278.f,  98.f),
	};

	for (int32 Slot = 0; Slot < MaxSlots; ++Slot)
	{
		if (IsValid(SummonedEyes[Slot].Get()) && !SummonedEyes[Slot]->IsMonsterDead())
		{
			continue;
		}
		const int8 Side = (Slot % 2 == 0) ? -1 : 1;
		const FVector LocalInit = (MaxSlots >= 4 || bIsRootedTreeForm)
			? FourEyeInitOffs[Slot]
			: FVector(38.f, float(Side) * 195.f, 170.f);
		const FVector SpawnPos = GetActorLocation() + UpperYawRot.RotateVector(LocalInit);
		if (ARootseerSummonedEye* NewEye = World->SpawnActor<ARootseerSummonedEye>(SpawnPos, UpperYawRot, SP))
		{
			NewEye->InitializeSummonedEyeServer(
				this,
				Side,
				SummonEyeMaxHealth,
				SummonEyeLaserDuration,
				SummonEyeLaserCooldown,
				StaggerDelays[Slot],
				uint8(Slot));
			SummonedEyes[Slot] = NewEye;
		}
	}

	SetState(ERootseerLordState::Attack);
	ForceNetUpdate();
	return true;
}

void ARootseerLordMonster::TickSummonEyesCastServer(float DeltaSeconds)
{
	if (!HasAuthority()) return;
	const double Now = GetServerClockSeconds();

	if (!SummonCastState.bActive || IsMonsterDead() || IsMonsterControlled())
	{
		StopSummonEyesCastServer(Now, true);
		if (!IsMonsterDead() && State == ERootseerLordState::Attack)
		{
			SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
		}
		return;
	}

	const float Age = FMath::Max(0.f, float(Now - SummonCastState.StartServerTime));
	if (TrackedTarget.IsValid())
	{
		// Face target's predicted position smoothly during ceremonial summon levitation
		const FVector PredPt = ComputeCoverSafeLeadPoint(TrackedTarget.Get(), GetMagicEyeLocation(), 0.45f, 300.f, 0.80f);
		FVector ToPred = PredPt - GetActorLocation();
		ToPred.Z = 0.f;
		if (ToPred.SizeSquared() > 16.f)
		{
			ApplyUpperOrActorYawTurn(float(ToPred.Rotation().Yaw), 220.f, DeltaSeconds);
		}
	}

	if (Age >= SummonEyesCastDuration)
	{
		StopSummonEyesCastServer(Now, false);
		SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
	}
}

void ARootseerLordMonster::StopSummonEyesCastServer(double Now, bool bWasInterrupted)
{
	if (!HasAuthority()) return;
	const bool bWasActive = SummonCastState.bActive;
	SummonCastState.bActive = false;
	if (ActiveAttackKind == ERootseerLordAttackKind::SummonEyes)
	{
		ActiveAttackKind = ERootseerLordAttackKind::None;
	}
	CachedAttackEvalTime = -100.0;

	if (bWasInterrupted && bWasActive)
	{
		// Cancel any eye still mid-materialize if Rootseer was stunned/frozen/interrupted before summon completed!
		DismissSummonedEyesServer(true, true);
		NextSummonEyesReadyTime = FMath::Max(NextSummonEyesReadyTime, Now + double(FMath::Max(12.0f, SummonEyesCooldown * 0.50f)));
	}
	if (bWasActive)
	{
		HideSummonCastVisualsLocal();
		ForceNetUpdate();
	}
}

void ARootseerLordMonster::OnRep_SummonCastState()
{
	if (!SummonCastState.bActive)
	{
		HideSummonCastVisualsLocal();
	}
}

void ARootseerLordMonster::HideSummonCastVisualsLocal()
{
	LiveSummonCastAlpha = 0.f;
	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		Anim->SetSummonCastState(0.f, SummonLocalVisualClock);
	}
}

void ARootseerLordMonster::UpdateSummonCastPresentationLocal(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	if (!SummonCastState.bActive || IsMonsterDead())
	{
		if (LiveSummonCastAlpha > 0.f)
		{
			HideSummonCastVisualsLocal();
		}
		return;
	}

	SummonLocalVisualClock += DeltaSeconds;
	const float Age = FMath::Max(0.f, float(GetServerClockSeconds() - SummonCastState.StartServerTime));
	const float Dur = FMath::Max(0.2f, SummonEyesCastDuration);
	const float RampIn = FMath::Clamp(Age / 0.28f, 0.f, 1.f);
	const float RampOut = FMath::Clamp((Dur - Age) / 0.24f, 0.f, 1.f);
	LiveSummonCastAlpha = FMath::SmoothStep(0.f, 1.f, RampIn) * FMath::SmoothStep(0.f, 1.f, RampOut);

	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		Anim->SetSummonCastState(LiveSummonCastAlpha, Age);
	}
}

#if WITH_EDITOR
bool ARootseerLordMonster::PreviewSummonCastStage(float StageAgeSec)
{
	EnsureAssetsLoaded();
	LaserState.bActive = false;
	LaserState.bFiring = false;
	HideLaserVisualsLocal(false);
	SporeCastState.bActive = false;
	SporeCastState.bReleased = false;
	HideSporeCastVisualsLocal();

	const double FakeNow = GetServerClockSeconds();
	State = ERootseerLordState::Attack;
	ApplyStatePresentation(true);

	++SummonCastState.Serial;
	SummonCastState.bActive = true;
	SummonCastState.StartServerTime = FakeNow - double(FMath::Max(0.f, StageAgeSec));
	SummonLocalVisualClock = StageAgeSec;

	UpdateSummonCastPresentationLocal(0.016f);
	UpdateDriftPresentation(0.016f);
	UpdateEyeLightVisuals(0.016f);
	if (GetMesh())
	{
		GetMesh()->TickAnimation(0.016f, false);
		GetMesh()->RefreshBoneTransforms();
		GetMesh()->MarkRenderTransformDirty();
	}
	return true;
}
#endif
