#include "RootseerRootEntangle.h"
#include "RootseerLordMonster.h"

#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "RootseerLordAnimInstance.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/EnemyAttackDamage.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace RootseerPhase2Assets
{
constexpr TCHAR SigilTexPath[]              = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_RootEntangleSigil_2K.T_RootseerLord_RootEntangleSigil_2K");
constexpr TCHAR SigilMatPath[]              = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RootEntangleSigil.M_RootseerLord_RootEntangleSigil");
constexpr TCHAR RootWoodTexBC[]             = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_RootWood_BC.T_RootseerLord_RootWood_BC");
constexpr TCHAR RootWoodTexORM[]            = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_RootWood_ORM.T_RootseerLord_RootWood_ORM");
constexpr TCHAR RootWoodTexN[]              = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_RootWood_N.T_RootseerLord_RootWood_N");
constexpr TCHAR RootWoodTexEmissive[]       = TEXT("/Game/Monsters/RootseerLord/Textures/T_RootseerLord_RootWood_EmissiveMask.T_RootseerLord_RootWood_EmissiveMask");
constexpr TCHAR RootWoodMatPath[]           = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RootWood.M_RootseerLord_RootWood");

constexpr TCHAR HangingMatPath[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_HangingFollow.M_RootseerLord_HangingFollow");
constexpr TCHAR PoseWaistMatPath[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_WaistFollow.M_RootseerLord_WaistFollow");
constexpr TCHAR AnchoredRootsMeshPath[]     = TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_AnchoredRoots.SM_RootseerLord_AnchoredRoots");
constexpr TCHAR EntangleRootMeshPath[]      = TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_EntangleRoot.SM_RootseerLord_EntangleRoot");
constexpr TCHAR EntangleRootBMeshPath[]     = TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_EntangleRoot_B.SM_RootseerLord_EntangleRoot_B");
constexpr TCHAR EntangleRootCMeshPath[]     = TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_EntangleRoot_C.SM_RootseerLord_EntangleRoot_C");
constexpr TCHAR EntangleGroundWebMeshPath[] = TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_EntangleGroundWeb.SM_RootseerLord_EntangleGroundWeb");
constexpr TCHAR RootCageMeshPath[]          = TEXT("/Game/Monsters/RootseerLord/Meshes/SM_RootseerLord_RootCage.SM_RootseerLord_RootCage");

constexpr TCHAR ImpactRingMeshPath[]        = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_ImpactRing.SM_RootseerLord_ImpactRing");
constexpr TCHAR RuptureRingMatPath[]        = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RuptureFX.M_RootseerLord_RuptureFX");
constexpr TCHAR SporeDustMoteMatPath[]      = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SporeDustMote.M_RootseerLord_SporeDustMote");
constexpr TCHAR PlaneMeshPath[]             = TEXT("/Engine/BasicShapes/Plane.Plane");
constexpr TCHAR SphereMeshPath[]            = TEXT("/Engine/BasicShapes/Sphere.Sphere");

constexpr TCHAR RootWoodBurstSndPath[]      = TEXT("/Game/Audio/FreeFootsteps/S_wood01.S_wood01");
constexpr TCHAR RootWarnSndPath[]           = TEXT("/Game/Audio/DungeonSpawn20261213/S_DungeonMonsterSpawn.S_DungeonMonsterSpawn");

constexpr int32 EntangleSpireCount          = 18;
constexpr int32 EruptionDustCount           = 56;
constexpr float RetractTailSeconds          = 0.45f;

static void ConfigureTranslucentVfx(UStaticMeshComponent* Comp, int32 SortPriority, float CullDist = 7800.f)
{
	if (!Comp) return;
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetGenerateOverlapEvents(false);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(false);
	Comp->SetVisibleInRayTracing(false);
	Comp->bAffectDistanceFieldLighting = false;
	Comp->bAffectDynamicIndirectLighting = false;
	Comp->bReceivesDecals = false;
	Comp->SetCullDistance(CullDist);
	Comp->SetTranslucentSortPriority(SortPriority);
	Comp->SetVisibility(false);
}

static USoundAttenuation* MakeSpatialAttenuation(UObject* Outer, float FalloffDistanceCm = 3600.f)
{
	USoundAttenuation* Attn = NewObject<USoundAttenuation>(Outer);
	if (Attn)
	{
		Attn->Attenuation.bAttenuate = true;
		Attn->Attenuation.bSpatialize = true;
		Attn->Attenuation.AttenuationShapeExtents = FVector(420.f, 0.f, 0.f);
		Attn->Attenuation.FalloffDistance = FalloffDistanceCm;
	}
	return Attn;
}
} // namespace RootseerPhase2Assets

// ============================================================================
// ARootseerRootEntangleActor — Skill 5 Purple Briar-Eye Circle & Root Eruption
// ============================================================================

ARootseerRootEntangleActor::ARootseerRootEntangleActor()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	bAlwaysRelevant = false;
	SetNetCullDistanceSquared(FMath::Square(9000.f));
	SetReplicateMovement(false);
	SetActorEnableCollision(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	SigilMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SigilMesh"));
	SigilMesh->SetupAttachment(Root);
	SigilMesh->SetUsingAbsoluteRotation(true);
	RootseerPhase2Assets::ConfigureTranslucentVfx(SigilMesh, 3);

	ShockRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShockRingMesh"));
	ShockRingMesh->SetupAttachment(Root);
	ShockRingMesh->SetUsingAbsoluteRotation(true);
	RootseerPhase2Assets::ConfigureTranslucentVfx(ShockRingMesh, 4);

	auto ConfigureRootMeshComp = [this](UStaticMeshComponent* Comp, bool bCastShadow, float CullDist = 8200.f)
	{
		Comp->SetupAttachment(Root);
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetGenerateOverlapEvents(false);
		Comp->SetCanEverAffectNavigation(false);
		Comp->SetCastShadow(bCastShadow);
		Comp->SetVisibleInRayTracing(false);
		Comp->bAffectDistanceFieldLighting = false;
		Comp->bReceivesDecals = false;
		Comp->SetCullDistance(CullDist);
		Comp->SetVisibility(false);
	};

	EruptingRootsISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("EruptingRootsISM"));
	ConfigureRootMeshComp(EruptingRootsISM, true, 8200.f);

	EruptingRootsISM_B = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("EruptingRootsISM_B"));
	ConfigureRootMeshComp(EruptingRootsISM_B, true, 8200.f);

	EruptingRootsISM_C = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("EruptingRootsISM_C"));
	ConfigureRootMeshComp(EruptingRootsISM_C, true, 8200.f);

	// Ground-creeping entangling briar web (shadow-free: 20-ray BVH Vertex AO grounds every tendril cleanly at zero shadow cost!)
	EntangleGroundWebMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EntangleGroundWebMesh"));
	ConfigureRootMeshComp(EntangleGroundWebMesh, false, 7600.f);
	EntangleGroundWebMesh->SetBoundsScale(1.15f);

	// 1-DrawCall violet-ash eruption dust & mycelium spore motes (shadow-free, translucent)
	EruptionDustISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("EruptionDustISM"));
	EruptionDustISM->SetupAttachment(Root);
	RootseerPhase2Assets::ConfigureTranslucentVfx(EruptionDustISM, 6, 7600.f);

	// Soft ue5-lighting-workflow compliant violet ground sigil glow (Unitless, k=6.8, shadow-free, disabled on DS)
	SigilLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SigilLight"));
	SigilLight->SetupAttachment(Root);
	SigilLight->SetMobility(EComponentMobility::Movable);
	SigilLight->SetUseInverseSquaredFalloff(false);
	SigilLight->SetIntensityUnits(ELightUnits::Unitless);
	SigilLight->SetLightFalloffExponent(6.8f);
	SigilLight->SetCastShadows(false);
	SigilLight->SetCastVolumetricShadow(false);
	SigilLight->SetVolumetricScatteringIntensity(0.f);
	SigilLight->SetLightColor(FLinearColor(0.76f, 0.18f, 1.0f));
	SigilLight->SetIntensity(0.f);
	SigilLight->SetAttenuationRadius(430.f);
	SigilLight->SetSourceRadius(36.f);
	SigilLight->SetSoftSourceRadius(72.f);
	SigilLight->SetSpecularScale(0.28f);
	SigilLight->SetInverseExposureBlend(0.72f);
	SigilLight->MaxDrawDistance = 5800.f;
	SigilLight->MaxDistanceFadeRange = 900.f;
	SigilLight->SetVisibility(false);
}

void ARootseerRootEntangleActor::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::AnchoredRootsMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::EntangleRootMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::EntangleRootBMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::EntangleRootCMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::EntangleGroundWebMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootCageMeshPath));
	if (!bIncludeVisuals) return;

	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::SigilTexPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::SigilMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootWoodTexBC));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootWoodTexORM));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootWoodTexN));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootWoodTexEmissive));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootWoodMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::PoseWaistMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::HangingMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::ImpactRingMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RuptureRingMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::SporeDustMoteMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootWoodBurstSndPath));
	Out.AddUnique(FSoftObjectPath(RootseerPhase2Assets::RootWarnSndPath));
}

void ARootseerRootEntangleActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARootseerRootEntangleActor, CurrentGroundPos);
	DOREPLIFETIME(ARootseerRootEntangleActor, EntangleRadiusCm);
	DOREPLIFETIME(ARootseerRootEntangleActor, TelegraphDurationSeconds);
	DOREPLIFETIME(ARootseerRootEntangleActor, LockTimeSeconds);
	DOREPLIFETIME(ARootseerRootEntangleActor, BindDurationSeconds);
	DOREPLIFETIME(ARootseerRootEntangleActor, StartServerTime);
	DOREPLIFETIME(ARootseerRootEntangleActor, bPositionLocked);
	DOREPLIFETIME(ARootseerRootEntangleActor, bErupted);
	DOREPLIFETIME(ARootseerRootEntangleActor, bFinished);
	DOREPLIFETIME(ARootseerRootEntangleActor, bCancelled);
	DOREPLIFETIME(ARootseerRootEntangleActor, PulseFlashSerial);
	DOREPLIFETIME(ARootseerRootEntangleActor, TrappedVictims);
}

double ARootseerRootEntangleActor::GetServerClockSeconds() const
{
	const UWorld* W = GetWorld();
	if (!W) return 0.0;
	const AGameStateBase* GS = W->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
}

void ARootseerRootEntangleActor::SnapToFloor(const FVector& QueryXY, FVector& OutGroundPoint) const
{
	OutGroundPoint = QueryXY;
	const UWorld* World = GetWorld();
	if (!World) return;

	FHitResult Hit;
	FCollisionQueryParams QP(SCENE_QUERY_STAT(RootseerEntangleFloor), false, this);
	if (OwnerBoss.IsValid()) QP.AddIgnoredActor(OwnerBoss.Get());
	if (TargetPawn.IsValid()) QP.AddIgnoredActor(TargetPawn.Get());

	if (World->LineTraceSingleByChannel(Hit, QueryXY + FVector(0.f, 0.f, 260.f), QueryXY - FVector(0.f, 0.f, 540.f), ECC_WorldStatic, QP)
		&& Hit.ImpactNormal.Z >= 0.45f)
	{
		OutGroundPoint = Hit.ImpactPoint;
	}
	else if (const ACharacter* TgtChar = Cast<ACharacter>(TargetPawn.Get()))
	{
		OutGroundPoint.Z = TgtChar->GetActorLocation().Z - TgtChar->GetSimpleCollisionHalfHeight();
	}
}

void ARootseerRootEntangleActor::ConfigureAndStartServer(
	ARootseerLordMonster* InOwnerBoss,
	APawn* InTarget,
	float InTelegraphDurationSeconds,
	float InLockBeforeEruptSeconds,
	float InRadiusCm,
	float InBindDurationSeconds,
	float InPhysicalDamagePerSec,
	float InLeadMaxDistanceCm,
	float InLeadStrength)
{
	if (!HasAuthority()) return;

	OwnerBoss = InOwnerBoss;
	TargetPawn = InTarget;
	TelegraphDurationSeconds = FMath::Clamp(InTelegraphDurationSeconds, 0.50f, 3.50f);
	const float LockBefore = FMath::Clamp(InLockBeforeEruptSeconds, 0.15f, TelegraphDurationSeconds * 0.65f);
	LockTimeSeconds = FMath::Max(0.20f, TelegraphDurationSeconds - LockBefore);
	EntangleRadiusCm = FMath::Clamp(InRadiusCm, 100.f, 520.f);
	BindDurationSeconds = FMath::Clamp(InBindDurationSeconds, 0.50f, 8.0f);
	PhysicalDamagePerSec = FMath::Max(1.f, InPhysicalDamagePerSec);
	LeadMaxDistanceCm = FMath::Max(0.f, InLeadMaxDistanceCm);
	LeadStrength = FMath::Clamp(InLeadStrength, 0.f, 1.f);

	StartServerTime = GetServerClockSeconds();
	bPositionLocked = false;
	bErupted = false;
	bFinished = false;
	bCancelled = false;
	DamageTicksEmitted = 0;
	TrappedVictims.Reset();

	FVector InitPos = IsValid(InTarget) ? InTarget->GetActorLocation() : GetActorLocation();
	if (IsValid(InTarget) && LeadMaxDistanceCm > 1.f && LeadStrength > 0.01f)
	{
		const APawn* AimBody = MonsterTargeting::ContactBody(InTarget);
		const float InitHorizon = FMath::Clamp(TelegraphDurationSeconds, 0.45f, 1.15f);
		InitPos = MonsterSpellAim::PredictTargetPosition(InOwnerBoss, AimBody ? AimBody : InTarget, InitHorizon, LeadMaxDistanceCm, LeadStrength);
	}
	FVector GroundPos;
	SnapToFloor(InitPos, GroundPos);
	CurrentGroundPos = GroundPos;
	SetActorLocation(GroundPos);

	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		InitVisualsAndAudioLocal();
	}

	SetLifeSpan(TelegraphDurationSeconds + BindDurationSeconds + RootseerPhase2Assets::RetractTailSeconds + 1.15f);
	ForceNetUpdate();
}

void ARootseerRootEntangleActor::CancelBeforeEruptionServer()
{
	if (!HasAuthority() || bErupted || bCancelled) return;
	bCancelled = true;
	bFinished = true;
	ForceNetUpdate();
	SetLifeSpan(0.45f);
}

void ARootseerRootEntangleActor::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (SigilMesh) SigilMesh->SetVisibility(false, true);
		if (ShockRingMesh) ShockRingMesh->SetVisibility(false, true);
		if (EruptingRootsISM) EruptingRootsISM->SetVisibility(false, true);
		if (EruptingRootsISM_B) EruptingRootsISM_B->SetVisibility(false, true);
		if (EruptingRootsISM_C) EruptingRootsISM_C->SetVisibility(false, true);
		if (EntangleGroundWebMesh) EntangleGroundWebMesh->SetVisibility(false, true);
		if (EruptionDustISM) EruptionDustISM->SetVisibility(false, true);
		if (SigilLight) { SigilLight->SetIntensity(0.f); SigilLight->SetVisibility(false); }
		return;
	}
	if (!FVector(CurrentGroundPos).IsNearlyZero())
	{
		InitVisualsAndAudioLocal();
	}
}

void ARootseerRootEntangleActor::EndPlay(const EEndPlayReason::Type Reason)
{
	ClearVictimCagesLocal();
	Super::EndPlay(Reason);
}

void ARootseerRootEntangleActor::OnRep_State()
{
	if (PulseFlashSerial != LastSeenPulseSerial)
	{
		LastSeenPulseSerial = PulseFlashSerial;
		LocalPulseFlash = 1.0f;
	}
}

void ARootseerRootEntangleActor::EruptAndBindTargetsServer()
{
	if (!HasAuthority()) return;
	UWorld* World = GetWorld();
	if (!World) return;

	const FVector Origin = FVector(CurrentGroundPos);
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, Origin, EntangleRadiusCm + 180.f, Opponents);

	TrappedVictims.Reset();
	for (APawn* Victim : Opponents)
	{
		if (!MonsterTargeting::IsLivingOpponent(Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		if (!Body) continue;

		const FVector BodyPos = Body->GetActorLocation();
		const float BodyRadius = Body->GetSimpleCollisionRadius();
		if (FVector::DistSquared2D(Origin, BodyPos) > FMath::Square(EntangleRadiusCm + BodyRadius))
		{
			continue;
		}
		const float Dz = float(BodyPos.Z - Origin.Z);
		if (Dz < -180.f || Dz > 320.f)
		{
			continue;
		}

		// Respect player dodge i-frames & spawn invulnerability (consistent with SymbioticHeart meteor & M10 poison!)
		if (UFPSCombatHealthComponent* HealthComp = Victim->FindComponentByClass<UFPSCombatHealthComponent>())
		{
			if (HealthComp->IsDead() || HealthComp->IsInvulnerable())
			{
				continue;
			}
		}

		// Native replicated 3.0 s immobilize (`BlocksMovement()` stops movement & dodge while allowing aim/fire!)
		if (UCombatStatusFormula* Status = UCombatStatusFormula::GetOrAdd(Victim))
		{
			Status->AddBind(BindDurationSeconds);
		}
		TrappedVictims.AddUnique(Victim);
	}

	// Emit Tick #1 immediately upon violent root eruption (t = 0.0 s post-eruption; Tick #2 @ 1.0 s, Tick #3 @ 2.0 s)
	DamageTicksEmitted = 1;
	ApplyEntanglePhysicalTickServer();
}

void ARootseerRootEntangleActor::ApplyEntanglePhysicalTickServer()
{
	if (!HasAuthority() || TrappedVictims.Num() == 0) return;

	const FVector Origin = FVector(CurrentGroundPos);
	AActor* CauserActor = OwnerBoss.IsValid() ? static_cast<AActor*>(OwnerBoss.Get()) : static_cast<AActor*>(this);
	AController* InstCtrl = OwnerBoss.IsValid() ? OwnerBoss->GetController() : nullptr;

	for (const TWeakObjectPtr<APawn>& VictimPtr : TrappedVictims)
	{
		APawn* Victim = VictimPtr.Get();
		if (!MonsterTargeting::IsLivingOpponent(Victim)) continue;

		if (UFPSCombatHealthComponent* HealthComp = Victim->FindComponentByClass<UFPSCombatHealthComponent>())
		{
			if (HealthComp->IsDead() || HealthComp->IsInvulnerable())
			{
				continue;
			}
		}

		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		const FVector BodyPos = Body ? Body->GetActorLocation() : Victim->GetActorLocation();
		const FVector UpThrust = ((BodyPos - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector) * 0.45f + FVector(0.f, 0.f, 0.89f)).GetSafeNormal();

		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), BodyPos, -UpThrust);
		Hit.TraceStart = Origin + FVector(0.f, 0.f, 12.f);
		Hit.TraceEnd = BodyPos;
		Hit.bBlockingHit = true;

		// Authoritative Physical Damage (`UEnemyMeleeDamage`: mitigated by PhysicalDefense!)
		UGameplayStatics::ApplyPointDamage(
			Victim,
			PhysicalDamagePerSec,
			UpThrust,
			Hit,
			InstCtrl,
			CauserActor,
			UEnemyMeleeDamage::StaticClass());
	}
}

void ARootseerRootEntangleActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
	const float Age = (StartServerTime > 0.0)
		? FMath::Max(0.f, float(GetServerClockSeconds() - StartServerTime))
		: 0.f;

	if (HasAuthority() && !bCancelled)
	{
		const ARootseerLordMonster* Boss = OwnerBoss.Get();
		const bool bBossDead = !IsValid(Boss) || Boss->IsActorBeingDestroyed() || Boss->IsMonsterDead();
		if (!bErupted && bBossDead)
		{
			CancelBeforeEruptionServer();
		}
		else if (!bErupted)
		{
			// Phase 1 (0 .. LockTime = 1.05 s): Actively track lead-predicted target position strictly on the floor!
			if (!bPositionLocked)
			{
				if (Age >= LockTimeSeconds)
				{
					bPositionLocked = true;
					++PulseFlashSerial;
					LocalPulseFlash = 1.0f;
					ForceNetUpdate();
				}
				else if (APawn* Tgt = TargetPawn.Get(); MonsterTargeting::IsLivingOpponent(Tgt))
				{
					const APawn* AimBody = MonsterTargeting::ContactBody(Tgt);
					const APawn* QueryActor = AimBody ? AimBody : Tgt;
					FVector AimQuery = QueryActor->GetActorLocation();
					if (LeadMaxDistanceCm > 1.f && LeadStrength > 0.01f)
					{
						// Predict exact target intercept at eruption time (clamped <= 1.15 s & wall-safe via MonsterSpellAim!)
						const float Horizon = FMath::Clamp(TelegraphDurationSeconds - Age, 0.25f, 1.15f);
						AimQuery = MonsterSpellAim::PredictTargetPosition(OwnerBoss.Get(), QueryActor, Horizon, LeadMaxDistanceCm, LeadStrength);
					}
					FVector GroundPos;
					SnapToFloor(AimQuery, GroundPos);
					const FVector Next = FMath::VInterpTo(FVector(CurrentGroundPos), GroundPos, Dt, 16.f);
					CurrentGroundPos = Next;
					SetActorLocation(Next);
				}
			}

			// Phase 2 (t = 1.50 s): Erupt violently from below, bind struck victims for 3.0 s, emit Physical DoT tick #1!
			if (Age >= TelegraphDurationSeconds)
			{
				bPositionLocked = true;
				bErupted = true;
				++PulseFlashSerial;
				LocalPulseFlash = 1.0f;
				EruptAndBindTargetsServer();
				ForceNetUpdate();
			}
		}
		else if (!bFinished)
		{
			// Authoritative 1.0 s Physical Damage cadence over the 3.0 s bind duration (3 ticks total: t = 0.0, 1.0, 2.0 s)
			const float PostErupt = FMath::Max(0.f, Age - TelegraphDurationSeconds);
			const int32 TotalTicks = FMath::Max(1, FMath::RoundToInt(BindDurationSeconds));
			const int32 DueTicks = FMath::Min(TotalTicks, FMath::FloorToInt(PostErupt) + 1);
			while (DamageTicksEmitted < DueTicks && !bFinished)
			{
				++DamageTicksEmitted;
				ApplyEntanglePhysicalTickServer();
			}

			if (PostErupt >= BindDurationSeconds + RootseerPhase2Assets::RetractTailSeconds)
			{
				bFinished = true;
				ForceNetUpdate();
				SetLifeSpan(0.45f);
			}
		}
	}

	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		if (!bVisualsInit && !FVector(CurrentGroundPos).IsNearlyZero())
		{
			InitVisualsAndAudioLocal();
		}
		if (bVisualsInit)
		{
			UpdateVisualsAtAgeLocal(Age, Dt);
		}
	}
}

void ARootseerRootEntangleActor::InitVisualsAndAudioLocal()
{
	if (bVisualsInit || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bVisualsInit = true;
	SmoothedVisualGroundPos = FVector(CurrentGroundPos);
	bHasSmoothedVisualPos = true;
	SetActorLocation(SmoothedVisualGroundPos);

	UStaticMesh* PlaneSM     = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::PlaneMeshPath);
	UStaticMesh* SphereSM    = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::SphereMeshPath);
	UStaticMesh* RingSM      = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::ImpactRingMeshPath);
	UStaticMesh* SpireSMA    = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::EntangleRootMeshPath);
	UStaticMesh* SpireSMB    = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::EntangleRootBMeshPath);
	UStaticMesh* SpireSMC    = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::EntangleRootCMeshPath);
	UStaticMesh* GroundWebSM = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::EntangleGroundWebMeshPath);
	UMaterialInterface* SigilMat = LoadObject<UMaterialInterface>(nullptr, RootseerPhase2Assets::SigilMatPath);
	UMaterialInterface* RingMat  = LoadObject<UMaterialInterface>(nullptr, RootseerPhase2Assets::RuptureRingMatPath);
	UMaterialInterface* WoodMat  = LoadObject<UMaterialInterface>(nullptr, RootseerPhase2Assets::RootWoodMatPath);
	UMaterialInterface* DustMat  = LoadObject<UMaterialInterface>(nullptr, RootseerPhase2Assets::SporeDustMoteMatPath);

	if (!SpireSMB) SpireSMB = SpireSMA;
	if (!SpireSMC) SpireSMC = SpireSMA;

	if (SigilMesh && PlaneSM)
	{
		SigilMesh->SetStaticMesh(PlaneSM);
		if (SigilMat) SigilMID = SigilMesh->CreateDynamicMaterialInstance(0, SigilMat);
	}

	if (ShockRingMesh && RingSM)
	{
		ShockRingMesh->SetStaticMesh(RingSM);
		if (RingMat) ShockRingMID = ShockRingMesh->CreateDynamicMaterialInstance(0, RingMat);
	}

	if (WoodMat)
	{
		RootsWoodMID = UMaterialInstanceDynamic::Create(WoodMat, this);
		GroundWebMID = UMaterialInstanceDynamic::Create(WoodMat, this);
		CageWoodMID  = UMaterialInstanceDynamic::Create(WoodMat, this);
		if (RootsWoodMID)
		{
			RootsWoodMID->SetScalarParameterValue(TEXT("GrowthAlpha"), 1.0f);
			RootsWoodMID->SetScalarParameterValue(TEXT("WaistTorqueRad"), 0.0f);
			RootsWoodMID->SetVectorParameterValue(TEXT("WaistJitterVec"), FLinearColor(0.f, 0.f, 0.f, 0.f));
		}
		if (GroundWebMID)
		{
			GroundWebMID->SetScalarParameterValue(TEXT("GrowthAlpha"), 0.0f);
			GroundWebMID->SetScalarParameterValue(TEXT("WaistTorqueRad"), 0.0f);
			GroundWebMID->SetVectorParameterValue(TEXT("WaistJitterVec"), FLinearColor(0.f, 0.f, 0.f, 0.f));
		}
		if (CageWoodMID)
		{
			CageWoodMID->SetScalarParameterValue(TEXT("GrowthAlpha"), 0.0f);
			CageWoodMID->SetScalarParameterValue(TEXT("WaistTorqueRad"), 0.0f);
			CageWoodMID->SetVectorParameterValue(TEXT("WaistJitterVec"), FLinearColor(0.f, 0.f, 0.f, 0.f));
		}
	}

	if (EntangleGroundWebMesh && GroundWebSM)
	{
		EntangleGroundWebMesh->SetStaticMesh(GroundWebSM);
		if (GroundWebMID) EntangleGroundWebMesh->SetMaterial(0, GroundWebMID);
		EntangleGroundWebMesh->SetVisibility(false);
	}

	// Deterministic 18-spire asymmetric crooked briar formation across 3 distinct variants (6 A + 6 B + 6 C):
	//   - Variant A (6): Tall Hooked Crooked Briar Talons enclosing the outer-mid rim like dead-oak claws!
	//   - Variant B (6): Wide Sweeping Low-Mid Arching Snare Claws interleaving tangentially across the ground web!
	//   - Variant C (6): Twin-Twisted Double-Helix Spiral Fangs w/ shelf mushrooms thrusting inside-to-mid!
	SpireSeedsA.Reset(); SpireSeedsB.Reset(); SpireSeedsC.Reset();
	for (int32 i = 0; i < RootseerPhase2Assets::EntangleSpireCount; ++i)
	{
		const float SeedA = FMath::Frac(float(i + 1) * 0.618034f);
		const float SeedB = FMath::Frac(float(i + 1) * 0.754878f);
		const float SeedC = FMath::Frac(float(i + 1) * 0.465571f);
		FRootSpireSeed S;
		const int32 Variant = i % 3;
		const int32 Slot = i / 3; // 0..5 within each variant
		S.VariantIndex = static_cast<uint8>(Variant);

		if (Variant == 0)
		{
			// Variant A — Tall Hooked Enclosing Talons (outer-mid ring leaning subtly inward!)
			S.AngleRad     = (float(Slot) / 6.f) * TWO_PI + 0.18f + (SeedA - 0.5f) * 0.34f;
			S.RadiusFrac   = FMath::Lerp(0.62f, 0.91f, SeedB);
			S.PitchTiltDeg = FMath::Lerp(-17.f, -5.f, SeedA);
			S.RollTiltDeg  = FMath::Lerp(-14.f, 14.f, SeedC);
			S.YawDeg       = FMath::RadiansToDegrees(S.AngleRad) + 180.f + (SeedB - 0.5f) * 34.f;
			S.HeightScale  = FMath::Lerp(0.86f, 1.18f, SeedB);
			S.WidthScale   = FMath::Lerp(0.84f, 1.12f, SeedA);
			S.DelaySec     = 0.05f + SeedA * 0.08f;
			SpireSeedsA.Add(S);
		}
		else if (Variant == 1)
		{
			// Variant B — Wide Sweeping Low-Mid Arching Snare Claws (tangential grabbing arc!)
			S.AngleRad     = (float(Slot) / 6.f) * TWO_PI + 0.56f + (SeedA - 0.5f) * 0.38f;
			S.RadiusFrac   = FMath::Lerp(0.36f, 0.78f, SeedB);
			S.PitchTiltDeg = FMath::Lerp(-9.f, 11.f, SeedA);
			S.RollTiltDeg  = FMath::Lerp(-16.f, 16.f, SeedC);
			// Angle claw tangentially inward (+/- 42 deg off radial) so its arching arm wraps across the circle!
			const float TangSign = (Slot % 2 == 0) ? 1.f : -1.f;
			S.YawDeg       = FMath::RadiansToDegrees(S.AngleRad) + 180.f + TangSign * FMath::Lerp(28.f, 56.f, SeedC);
			S.HeightScale  = FMath::Lerp(0.84f, 1.16f, SeedB);
			S.WidthScale   = FMath::Lerp(0.88f, 1.18f, SeedA);
			S.DelaySec     = 0.02f + SeedB * 0.09f;
			SpireSeedsB.Add(S);
		}
		else
		{
			// Variant C — Twin-Twisted Double-Helix Spiral Fangs (inner-to-mid gripping heart!)
			S.AngleRad     = (float(Slot) / 6.f) * TWO_PI + 0.94f + (SeedA - 0.5f) * 0.36f;
			S.RadiusFrac   = (Slot < 3) ? FMath::Lerp(0.24f, 0.44f, SeedB) : FMath::Lerp(0.54f, 0.76f, SeedB);
			S.PitchTiltDeg = FMath::Lerp(-11.f, 14.f, SeedA);
			S.RollTiltDeg  = FMath::Lerp(-13.f, 13.f, SeedC);
			S.YawDeg       = FMath::RadiansToDegrees(S.AngleRad) + 180.f + (SeedC - 0.5f) * 60.f;
			S.HeightScale  = FMath::Lerp(0.82f, 1.16f, SeedB);
			S.WidthScale   = FMath::Lerp(0.82f, 1.10f, SeedA);
			S.DelaySec     = SeedC * 0.08f;
			SpireSeedsC.Add(S);
		}
	}

	auto InitSpireISM = [this](UInstancedStaticMeshComponent* ISM, UStaticMesh* SM, int32 Count, TArray<FTransform>& OutPoses)
	{
		if (!ISM || !SM || Count <= 0) return;
		ISM->SetStaticMesh(SM);
		if (RootsWoodMID) ISM->SetMaterial(0, RootsWoodMID);
		OutPoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Count);
		ISM->ClearInstances();
		ISM->AddInstances(OutPoses, false, false, false);
	};
	InitSpireISM(EruptingRootsISM,   SpireSMA, SpireSeedsA.Num(), SpirePosesA);
	InitSpireISM(EruptingRootsISM_B, SpireSMB, SpireSeedsB.Num(), SpirePosesB);
	InitSpireISM(EruptingRootsISM_C, SpireSMC, SpireSeedsC.Num(), SpirePosesC);

	// 1-DrawCall 56 Swirling Violet-Ash Eruption Dust Motes
	if (EruptionDustISM && SphereSM)
	{
		EruptionDustISM->SetStaticMesh(SphereSM);
		if (DustMat) EruptionDustMID = EruptionDustISM->CreateDynamicMaterialInstance(0, DustMat);

		DustSeeds.Reset();
		DustSeeds.Reserve(RootseerPhase2Assets::EruptionDustCount);
		DustPoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), RootseerPhase2Assets::EruptionDustCount);
		for (int32 i = 0; i < RootseerPhase2Assets::EruptionDustCount; ++i)
		{
			const float SeedA = FMath::Frac(float(i + 1) * 0.618034f);
			const float SeedB = FMath::Frac(float(i + 1) * 0.754878f);
			FDustMoteSeed D;
			D.AngleRad   = float(i) * 2.3999632f;
			D.RadiusFrac = FMath::Clamp(0.10f + 0.86f * FMath::Sqrt((float(i) + 0.5f) / float(RootseerPhase2Assets::EruptionDustCount)), 0.10f, 0.96f);
			D.LaunchVelZ = FMath::Lerp(95.f, 235.f, SeedA);
			D.RadialVel  = FMath::Lerp(28.f, 82.f, SeedB);
			D.SwirlRate  = ((i % 2 == 0) ? 1.f : -1.f) * FMath::Lerp(0.85f, 2.20f, SeedA);
			D.BaseScale  = FMath::Lerp(0.055f, 0.125f, SeedB);
			D.Phase      = float(i) * 1.13f;
			DustSeeds.Add(D);
		}
		EruptionDustISM->ClearInstances();
		EruptionDustISM->AddInstances(DustPoses, false, false, false);
	}

	CachedRootCageMesh = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::RootCageMeshPath);

	if (GetWorld() && GetWorld()->IsGameWorld())
	{
		EruptWoodSound = LoadObject<USoundBase>(nullptr, RootseerPhase2Assets::RootWoodBurstSndPath);
		CastWarnSound  = LoadObject<USoundBase>(nullptr, RootseerPhase2Assets::RootWarnSndPath);
		CachedRootAttenuation = RootseerPhase2Assets::MakeSpatialAttenuation(this, 3600.f);
		const float InitAge = (StartServerTime > 0.0) ? FMath::Max(0.f, float(GetServerClockSeconds() - StartServerTime)) : 0.f;
		if (CastWarnSound && !bErupted && !bFinished && !bCancelled && InitAge < 0.35f)
		{
			UGameplayStatics::PlaySoundAtLocation(this, CastWarnSound, SmoothedVisualGroundPos, 0.58f, 0.88f, 0.f, CachedRootAttenuation);
		}
	}
}

void ARootseerRootEntangleActor::ClearVictimCagesLocal()
{
	for (UStaticMeshComponent* Cage : VictimCageComps)
	{
		if (IsValid(Cage))
		{
			Cage->DestroyComponent();
		}
	}
	VictimCageComps.Reset();
}

void ARootseerRootEntangleActor::UpdateTrappedVictimCagesLocal(float PostEruptAge, float RetractAlpha)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	if (!bErupted || bFinished || bCancelled || TrappedVictims.Num() == 0 || RetractAlpha <= 0.01f)
	{
		for (UStaticMeshComponent* Cage : VictimCageComps)
		{
			if (IsValid(Cage)) Cage->SetVisibility(false);
		}
		return;
	}

	if (!CachedRootCageMesh)
	{
		CachedRootCageMesh = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::RootCageMeshPath);
	}
	UStaticMesh* CageSM = CachedRootCageMesh;
	if (!CageSM) return;

	// Ensure matching pool size for every trapped victim
	while (VictimCageComps.Num() < TrappedVictims.Num())
	{
		UStaticMeshComponent* Cage = NewObject<UStaticMeshComponent>(this);
		Cage->SetStaticMesh(CageSM);
		if (CageWoodMID)
		{
			Cage->SetMaterial(0, CageWoodMID);
		}
		else if (RootsWoodMID)
		{
			Cage->SetMaterial(0, RootsWoodMID);
		}
		Cage->SetMobility(EComponentMobility::Movable);
		Cage->SetAbsolute(true, true, true);
		Cage->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Cage->SetGenerateOverlapEvents(false);
		Cage->SetCanEverAffectNavigation(false);
		Cage->SetCastShadow(true);
		Cage->SetVisibleInRayTracing(false);
		Cage->bAffectDistanceFieldLighting = false;
		Cage->bReceivesDecals = false;
		Cage->SetCullDistance(6800.f);
		Cage->RegisterComponent();
		VictimCageComps.Add(Cage);
	}

	// Living UV1 upward briar wrap (`GrowthAlpha: 0 -> 1` in 0.28 s) instead of rigid vertical squashing!
	const float PopU = FMath::Clamp(PostEruptAge / 0.28f, 0.f, 1.f);
	const float PopCurve = 1.f - FMath::Pow(1.f - PopU, 2.6f);
	const float CageGrow = FMath::Clamp(PopCurve * RetractAlpha, 0.f, 1.f);

	if (CageWoodMID)
	{
		const float PulseBeat = FMath::Square(1.f - FMath::Frac(PostEruptAge));
		CageWoodMID->SetScalarParameterValue(TEXT("GrowthAlpha"),   CageGrow);
		CageWoodMID->SetScalarParameterValue(TEXT("MyceliumPulse"), 1.45f + 1.15f * PulseBeat);
		CageWoodMID->SetScalarParameterValue(TEXT("SapRegenGlow"),  0.95f + 1.05f * PulseBeat);
	}

	for (int32 i = 0; i < VictimCageComps.Num(); ++i)
	{
		UStaticMeshComponent* Cage = VictimCageComps[i];
		if (!IsValid(Cage)) continue;

		APawn* Victim = (i < TrappedVictims.Num()) ? TrappedVictims[i].Get() : nullptr;
		if (!MonsterTargeting::IsLivingOpponent(Victim) || CageGrow <= 0.02f)
		{
			Cage->SetVisibility(false);
			continue;
		}
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		const FVector BodyPos = Body ? Body->GetActorLocation() : Victim->GetActorLocation();
		const float HalfH = Body ? Body->GetSimpleCollisionHalfHeight() : 88.f;
		const float FootZ = float(BodyPos.Z) - HalfH;
		const float TwistYaw = float(i) * 73.f + FMath::Sin(PostEruptAge * 5.2f + float(i)) * 4.5f;
		const float TightPulse = 1.02f + 0.028f * FMath::Sin(PostEruptAge * 6.4f + float(i));

		Cage->SetWorldLocation(FVector(BodyPos.X, BodyPos.Y, FootZ));
		Cage->SetWorldRotation(FRotator(0.f, TwistYaw, 0.f));
		Cage->SetWorldScale3D(FVector(TightPulse, TightPulse, 1.02f));
		Cage->SetVisibility(true);
	}
}

void ARootseerRootEntangleActor::UpdateVisualsAtAgeLocal(float AgeSec, float DeltaSeconds)
{
	const float PostErupt = FMath::Max(0.f, AgeSec - TelegraphDurationSeconds);
	const float TotalVisibleDur = TelegraphDurationSeconds + BindDurationSeconds + RootseerPhase2Assets::RetractTailSeconds;
	const bool bDone = bFinished || bCancelled || AgeSec >= TotalVisibleDur;

	const float TargetFade = bDone ? 0.f : (bErupted
		? FMath::Lerp(0.88f, 0.22f, FMath::Clamp(PostErupt / 0.55f, 0.f, 1.f)) * FMath::Clamp(1.f - FMath::Max(0.f, PostErupt - BindDurationSeconds) / RootseerPhase2Assets::RetractTailSeconds, 0.f, 1.f)
		: 1.f);
	LocalFade = (DeltaSeconds > 0.f)
		? FMath::FInterpTo(LocalFade, TargetFade, DeltaSeconds, bDone ? 7.5f : 11.f)
		: TargetFade;
	LocalPulseFlash = FMath::Max(0.f, LocalPulseFlash - DeltaSeconds * 3.0f);

	const FVector TargetPos = FVector(CurrentGroundPos);
	if (!bHasSmoothedVisualPos || HasAuthority() || bPositionLocked || bErupted || DeltaSeconds <= 0.f
		|| FVector::DistSquared(SmoothedVisualGroundPos, TargetPos) > 160000.f)
	{
		SmoothedVisualGroundPos = TargetPos;
		bHasSmoothedVisualPos = true;
	}
	else
	{
		SmoothedVisualGroundPos = FMath::VInterpTo(SmoothedVisualGroundPos, TargetPos, DeltaSeconds, 18.f);
	}
	SetActorLocation(SmoothedVisualGroundPos);

	// 1) Strictly horizontal Royal Purple Briar-Eye Magic Circle (Pitch=0, Roll=0, +2.2 cm hugging floor BELOW root arches so it NEVER slices across root bases!)
	if (SigilMesh)
	{
		const float Scale = EntangleRadiusCm / 50.f; // Engine Plane radius = 50 cm
		SigilMesh->SetWorldLocationAndRotation(SmoothedVisualGroundPos + FVector(0.f, 0.f, 2.2f), FRotator::ZeroRotator);
		SigilMesh->SetRelativeScale3D(FVector(Scale, Scale, 1.f));
		SigilMesh->SetVisibility(LocalFade > 0.01f);
		if (SigilMID)
		{
			const float Prog = FMath::Clamp(AgeSec / FMath::Max(0.2f, TelegraphDurationSeconds), 0.f, 1.f);
			const float LockBoost = bPositionLocked ? FMath::Max(0.55f, LocalPulseFlash) : LocalPulseFlash;
			SigilMID->SetScalarParameterValue(TEXT("Progress"), Prog);
			SigilMID->SetScalarParameterValue(TEXT("Fade"), LocalFade);
			SigilMID->SetScalarParameterValue(TEXT("PulseFlash"), bErupted ? FMath::Max(0.35f, LocalPulseFlash) : LockBoost);
		}
	}

	// 2) Eruption audio & outward shockwave ring at t = 1.50 s (late-joiners >0.45s past eruption skip phantom burst audio!)
	if (bErupted && !bEruptAudioPlayedLocal && GetWorld() && GetWorld()->IsGameWorld())
	{
		bEruptAudioPlayedLocal = true;
		if (!bFinished && !bCancelled && PostErupt < 0.45f)
		{
			if (EruptWoodSound)
			{
				UGameplayStatics::PlaySoundAtLocation(this, EruptWoodSound, SmoothedVisualGroundPos, 1.0f, 0.48f, 0.f, CachedRootAttenuation);
			}
			if (CastWarnSound)
			{
				UGameplayStatics::PlaySoundAtLocation(this, CastWarnSound, SmoothedVisualGroundPos, 0.72f, 0.72f, 0.f, CachedRootAttenuation);
			}
		}
	}

	if (ShockRingMesh)
	{
		const bool bShowRing = bErupted && !bCancelled && PostErupt < 0.70f;
		ShockRingMesh->SetVisibility(bShowRing);
		if (bShowRing)
		{
			const float U = FMath::Clamp(PostErupt / 0.70f, 0.f, 1.f);
			const float Ease = 1.f - FMath::Pow(1.f - U, 2.4f);
			const float RingS = FMath::Lerp(0.95f, (EntangleRadiusCm / 56.f) * 1.15f, Ease);
			ShockRingMesh->SetWorldLocationAndRotation(
				SmoothedVisualGroundPos + FVector(0.f, 0.f, 20.f),
				FRotator(0.f, PostErupt * 45.f, 0.f));
			ShockRingMesh->SetRelativeScale3D(FVector(RingS, RingS, FMath::Lerp(1.25f, 0.42f, Ease)));
			if (ShockRingMID)
			{
				ShockRingMID->SetScalarParameterValue(TEXT("Progress"), U);
				ShockRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - U * U, 0.f, 1.f));
			}
		}
	}

	// 3) Ground-Creeping Entangling Briar Web (creeps radially during lock telegraph -> bursts across 260 cm on eruption!)
	const float RetractStart = BindDurationSeconds;
	const float RetractAlpha = (PostErupt <= RetractStart)
		? 1.f
		: FMath::Clamp(1.f - (PostErupt - RetractStart) / RootseerPhase2Assets::RetractTailSeconds, 0.f, 1.f);

	if (EntangleGroundWebMesh)
	{
		float WebGrowth = 0.f;
		if (!bCancelled)
		{
			if (bErupted)
			{
				const float BurstU = FMath::Clamp(PostErupt / 0.36f, 0.f, 1.f);
				const float BurstEase = 1.f - FMath::Pow(1.f - BurstU, 2.6f);
				WebGrowth = FMath::Lerp(0.28f, 1.0f, BurstEase) * RetractAlpha;
			}
			else if (bPositionLocked)
			{
				const float LockWin = FMath::Max(0.10f, TelegraphDurationSeconds - LockTimeSeconds);
				const float LockU = FMath::Clamp((AgeSec - LockTimeSeconds) / LockWin, 0.f, 1.f);
				WebGrowth = FMath::SmoothStep(0.f, 1.f, LockU) * 0.28f;
			}
		}
		const bool bShowWeb = (WebGrowth > 0.008f);
		EntangleGroundWebMesh->SetVisibility(bShowWeb);
		if (bShowWeb)
		{
			const float WebScale = EntangleRadiusCm / 260.f;
			EntangleGroundWebMesh->SetRelativeLocation(FVector(0.f, 0.f, 2.8f));
			EntangleGroundWebMesh->SetRelativeRotation(FRotator::ZeroRotator);
			EntangleGroundWebMesh->SetRelativeScale3D(FVector(WebScale, WebScale, 1.0f));
			if (GroundWebMID)
			{
				const float PulseBeat = bErupted ? FMath::Square(1.f - FMath::Frac(PostErupt)) : LocalPulseFlash;
				GroundWebMID->SetScalarParameterValue(TEXT("GrowthAlpha"),   WebGrowth);
				GroundWebMID->SetScalarParameterValue(TEXT("MyceliumPulse"), 1.30f + 1.25f * PulseBeat);
				GroundWebMID->SetScalarParameterValue(TEXT("SapRegenGlow"),  0.80f + 1.15f * PulseBeat);
			}
		}
	}

	// 4) 18 Asymmetric Crooked Briar Spires across 3 Variants (Hooked Talon A + Wide Arching Claw B + Twin Helix C)
	const bool bShowRoots = bErupted && !bCancelled && RetractAlpha > 0.01f;
	if (bShowRoots && RootsWoodMID)
	{
		const float PulseBeat = FMath::Square(1.f - FMath::Frac(PostErupt));
		RootsWoodMID->SetScalarParameterValue(TEXT("GrowthAlpha"),   1.0f);
		RootsWoodMID->SetScalarParameterValue(TEXT("MyceliumPulse"), 1.35f + 1.15f * PulseBeat);
		RootsWoodMID->SetScalarParameterValue(TEXT("SapRegenGlow"),  0.85f + 0.95f * PulseBeat);
	}

	auto UpdateSpireVariantISM = [&](UInstancedStaticMeshComponent* ISM, const TArray<FRootSpireSeed>& Seeds, TArray<FTransform>& Poses, float SinkBase)
	{
		if (!ISM || Seeds.Num() != Poses.Num() || Seeds.Num() == 0) return;
		ISM->SetVisibility(bShowRoots);
		if (!bShowRoots) return;

		for (int32 i = 0; i < Seeds.Num(); ++i)
		{
			const FRootSpireSeed& S = Seeds[i];
			const float LocalT = PostErupt - S.DelaySec;
			if (LocalT <= 0.f)
			{
				Poses[i] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
				continue;
			}
			const float BurstU = FMath::Clamp(LocalT / 0.25f, 0.f, 1.f);
			const float BurstPop = (BurstU < 1.f)
				? (1.f - FMath::Pow(1.f - BurstU, 2.8f) + 0.09f * FMath::Sin(BurstU * PI))
				: 1.0f;
			const float Grow = FMath::Max(0.01f, BurstPop * RetractAlpha);

			const float Rad = S.RadiusFrac * EntangleRadiusCm;
			const float ZSink = -SinkBase * (1.f - Grow);
			const FVector Pos(FMath::Cos(S.AngleRad) * Rad, FMath::Sin(S.AngleRad) * Rad, ZSink);
			const float Ph = float(i) * 1.47f + float(S.VariantIndex) * 2.1f;
			const float SwayPitch = 2.8f * FMath::Sin(PostErupt * 4.5f + Ph) * RetractAlpha;
			const float SwayRoll  = 2.2f * FMath::Cos(PostErupt * 3.7f + Ph * 1.3f) * RetractAlpha;
			const FQuat Rot = FRotator(S.PitchTiltDeg + SwayPitch, S.YawDeg, S.RollTiltDeg + SwayRoll).Quaternion();
			const FVector Sc(S.WidthScale * (0.48f + 0.52f * Grow), S.WidthScale * (0.48f + 0.52f * Grow), S.HeightScale * Grow);
			Poses[i] = FTransform(Rot, Pos, Sc);
		}
		ISM->BatchUpdateInstancesTransforms(0, Poses, false, true, true);
	};

	UpdateSpireVariantISM(EruptingRootsISM,   SpireSeedsA, SpirePosesA, 32.f);
	UpdateSpireVariantISM(EruptingRootsISM_B, SpireSeedsB, SpirePosesB, 20.f);
	UpdateSpireVariantISM(EruptingRootsISM_C, SpireSeedsC, SpirePosesC, 28.f);

	// 5) 56 Swirling Violet-Ash Eruption Dust Motes (1 single ISM draw call!)
	if (EruptionDustISM && DustSeeds.Num() == DustPoses.Num() && DustSeeds.Num() > 0)
	{
		const bool bShowDust = bErupted && !bCancelled && RetractAlpha > 0.02f;
		EruptionDustISM->SetVisibility(bShowDust);
		if (bShowDust)
		{
			if (EruptionDustMID)
			{
				const float BurstFlash = FMath::Clamp(1.f - PostErupt / 0.85f, 0.f, 1.f);
				const float PulseBeat  = FMath::Square(1.f - FMath::Frac(PostErupt));
				EruptionDustMID->SetScalarParameterValue(TEXT("Intensity"), (0.95f + 1.35f * BurstFlash + 0.45f * PulseBeat) * RetractAlpha);
			}
			for (int32 i = 0; i < DustSeeds.Num(); ++i)
			{
				const FDustMoteSeed& D = DustSeeds[i];
				// Violent initial burst over first 0.75 s transitioning into swirling ambient drift around the briar thicket!
				const float BurstT = FMath::Min(PostErupt, 0.90f);
				const float DriftT = FMath::Max(0.f, PostErupt - 0.50f);
				const float Ang = D.AngleRad + PostErupt * D.SwirlRate * 0.45f;
				const float Rad = FMath::Min(EntangleRadiusCm * 1.18f, D.RadiusFrac * EntangleRadiusCm + D.RadialVel * BurstT * (1.f - 0.35f * BurstT));
				const float RawZ = 14.f + D.LaunchVelZ * (1.f - FMath::Exp(-PostErupt * 2.4f)) + DriftT * 26.f;
				const float CycleZ = FMath::Fmod(RawZ, 265.f);
				const float VertEnv = FMath::Sin(FMath::Clamp(CycleZ / 265.f, 0.f, 1.f) * PI);
				const float SwirlX = FMath::Cos(PostErupt * 2.2f + D.Phase) * 18.f;
				const float SwirlY = FMath::Sin(PostErupt * 1.9f + D.Phase) * 18.f;
				const FVector Pos(FMath::Cos(Ang) * Rad + SwirlX, FMath::Sin(Ang) * Rad + SwirlY, 12.f + CycleZ);
				const float BurstPop = FMath::Clamp(PostErupt / 0.14f, 0.f, 1.f);
				const float Sc = D.BaseScale * BurstPop * (0.45f + 0.55f * VertEnv) * RetractAlpha;
				DustPoses[i] = FTransform(FQuat::Identity, Pos, FVector(Sc));
			}
			EruptionDustISM->BatchUpdateInstancesTransforms(0, DustPoses, false, true, true);
		}
	}

	// 6) Dynamic 3D living-wrapping crooked briar cages around every bound victim!
	UpdateTrappedVictimCagesLocal(PostErupt, RetractAlpha);

	// 5) Soft violet ground point light
	if (SigilLight)
	{
		const float Prog = FMath::Clamp(AgeSec / FMath::Max(0.2f, TelegraphDurationSeconds), 0.f, 1.f);
		float LightI = 0.f;
		if (!bDone)
		{
			LightI = bErupted
				? ((2.65f + 1.15f * LocalPulseFlash) * RetractAlpha)
				: ((0.95f + 1.55f * Prog + 1.25f * LocalPulseFlash) * LocalFade);
		}
		SigilLight->SetWorldLocation(SmoothedVisualGroundPos + FVector(0.f, 0.f, 75.f));
		SigilLight->SetIntensity(LightI);
		SigilLight->SetVisibility(LightI > 0.03f);
	}
}

#if WITH_EDITOR
bool ARootseerRootEntangleActor::PreviewRootEntangleStage(float StageAgeSec, const FVector& GroundPos, float InRadiusCm)
{
	EntangleRadiusCm = FMath::Clamp(InRadiusCm, 100.f, 520.f);
	TelegraphDurationSeconds = 1.50f;
	LockTimeSeconds = 1.05f;
	BindDurationSeconds = 3.00f;
	CurrentGroundPos = GroundPos;
	StartServerTime = GetServerClockSeconds() - double(FMath::Max(0.f, StageAgeSec));
	bPositionLocked = (StageAgeSec >= LockTimeSeconds);
	bErupted = (StageAgeSec >= TelegraphDurationSeconds);
	bFinished = (StageAgeSec >= TelegraphDurationSeconds + BindDurationSeconds + RootseerPhase2Assets::RetractTailSeconds);
	bCancelled = false;
	LocalFade = bFinished ? 0.f : 1.f;
	LocalPulseFlash = (bPositionLocked && !bErupted)
		? FMath::Clamp(1.f - (StageAgeSec - LockTimeSeconds) * 2.2f, 0.35f, 1.f)
		: (bErupted ? FMath::Clamp(1.f - (StageAgeSec - TelegraphDurationSeconds) * 2.5f, 0.f, 1.f) : 0.f);

	InitVisualsAndAudioLocal();
	SmoothedVisualGroundPos = GroundPos;
	bHasSmoothedVisualPos = true;
	UpdateVisualsAtAgeLocal(StageAgeSec, 0.f);
	return true;
}
#endif

// ============================================================================
// ARootseerLordMonster — Skill 4 Phase 2 Permanent Rooted Tree Form & Skill 5
// ============================================================================

void ARootseerLordMonster::ApplyUpperOrActorYawTurn(float DesiredYawDeg, float RateDegPerSec, float DeltaSeconds)
{
	if (bIsRootedTreeForm)
	{
		// Keep lower roots & ActorYaw strictly anchored at RootedBaseYaw while rotating upper canopy 360 deg!
		SetActorRotation(FRotator(0.f, RootedBaseYaw, 0.f));
		RootedUpperAimYaw = FMath::UnwindDegrees(FMath::FixedTurn(RootedUpperAimYaw, DesiredYawDeg, RateDegPerSec * DeltaSeconds));
		return;
	}
	const float NextYaw = FMath::FixedTurn(GetActorRotation().Yaw, DesiredYawDeg, RateDegPerSec * DeltaSeconds);
	SetActorRotation(FRotator(0.f, NextYaw, 0.f));
}

void ARootseerLordMonster::EnterRootedTreeFormServer()
{
	if (!HasAuthority() || bIsRootedTreeForm || IsMonsterDead()) return;

	const double Now = GetServerClockSeconds();
	if (LaserState.bActive || SporeCastState.bActive || SummonCastState.bActive || RootEntangleCastState.bActive)
	{
		StopActiveAttackServer(Now, true);
	}

	// Snap cleanly onto floor below capsule so the rooted tree base buries flush into ground even on slopes!
	FVector AnchorLoc = GetActorLocation();
	if (UWorld* World = GetWorld())
	{
		const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 200.f;
		FHitResult GroundHit;
		FCollisionQueryParams QP(SCENE_QUERY_STAT(RootseerRootAnchorFloor), false, this);
		if (World->LineTraceSingleByChannel(GroundHit, AnchorLoc + FVector(0.f, 0.f, 80.f), AnchorLoc - FVector(0.f, 0.f, HalfH + 240.f), ECC_WorldStatic, QP)
			&& GroundHit.ImpactNormal.Z >= 0.45f)
		{
			AnchorLoc.Z = GroundHit.ImpactPoint.Z + HalfH;
		}
	}

	bIsRootedTreeForm = true;
	RootedStartServerTime = Now;
	RootedAnchorLocation = AnchorLoc;
	RootedBaseYaw = FMath::UnwindDegrees(float(GetActorRotation().Yaw));
	RootedUpperAimYaw = RootedBaseYaw;
	RootedRegenTicksEmitted = 0;

	// Complete immobility + total displacement/knockback/knockdown immunity until killed!
	Tags.AddUnique(TEXT("KnockbackImmune"));
	Tags.AddUnique(TEXT("KnockdownImmune"));
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	SetActorLocation(RootedAnchorLocation, false, nullptr, ETeleportType::TeleportPhysics);
	SetActorRotation(FRotator(0.f, RootedBaseYaw, 0.f));

	// Prime Phase 2 signature arsenal right after the 2.20 s rooting transition finishes!
	const double PostRootReady = Now + double(RootingTransitionDuration);
	NextRootEntangleReadyTime = PostRootReady + 0.55;
	NextSummonEyesReadyTime   = FMath::Min(NextSummonEyesReadyTime, PostRootReady + 2.20);
	NextLaserReadyTime        = FMath::Max(NextLaserReadyTime, PostRootReady + 0.45);
	CachedAttackEvalTime      = -100.0;

	SetState(ERootseerLordState::Rooting);
	ForceNetUpdate();
}

void ARootseerLordMonster::TickRootedTreeFormServer(float DeltaSeconds)
{
	if (!HasAuthority() || !bIsRootedTreeForm || IsMonsterDead()) return;

	// Hard position & base-yaw lock: immune to ANY knockback, pull, launch, or pawn push!
	if (!GetActorLocation().Equals(RootedAnchorLocation, 0.5f))
	{
		SetActorLocation(RootedAnchorLocation, false, nullptr, ETeleportType::TeleportPhysics);
	}
	if (FMath::Abs(FMath::UnwindDegrees(float(GetActorRotation().Yaw) - RootedBaseYaw)) > 0.1f)
	{
		SetActorRotation(FRotator(0.f, RootedBaseYaw, 0.f));
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement(); Move && Move->MovementMode != MOVE_None)
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
	}

	const double Now = GetServerClockSeconds();
	const float RootedAge = FMath::Max(0.f, float(Now - RootedStartServerTime));

	// Authoritative Rooted Sap Regeneration:
	// First 20 s -> +2.0% MaxHealth/s (20 ticks), then permanently +0.5% MaxHealth/s until killed!
	const int32 DueTicks = FMath::FloorToInt(RootedAge);
	const int32 FastRegenTickCount = FMath::Max(1, FMath::RoundToInt(RootedFastRegenDuration));
	while (RootedRegenTicksEmitted < DueTicks && !IsMonsterDead())
	{
		++RootedRegenTicksEmitted;
		const float HealPct = (RootedRegenTicksEmitted <= FastRegenTickCount)
			? RootedFastRegenPercentPerSec
			: RootedSlowRegenPercentPerSec;
		if (HealPct > 0.f && Health < MaxHealth)
		{
			Health = FMath::Min(MaxHealth, Health + MaxHealth * (HealPct * 0.01f));
			ForceNetUpdate();
		}
	}

	// Finish the 2.20 s downward rooting animation cleanly into rooted Idle combat stance
	if (State == ERootseerLordState::Rooting)
	{
		if (TrackedTarget.IsValid())
		{
			FVector ToT = TrackedTarget->GetActorLocation() - GetActorLocation();
			ToT.Z = 0.f;
			if (ToT.SizeSquared() > 16.f)
			{
				ApplyUpperOrActorYawTurn(float(ToT.Rotation().Yaw), 135.f, DeltaSeconds);
			}
		}
		if (RootedAge >= RootingTransitionDuration)
		{
			SetState(ERootseerLordState::Idle);
			ForceNetUpdate();
		}
	}
}

void ARootseerLordMonster::OnRep_RootedTreeForm()
{
	if (bIsRootedTreeForm)
	{
		Tags.AddUnique(TEXT("KnockbackImmune"));
		Tags.AddUnique(TEXT("KnockdownImmune"));
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->DisableMovement();
		}
		InitAnchoredRootsVisualsLocal();
	}
}

void ARootseerLordMonster::InitAnchoredRootsVisualsLocal()
{
	if (bAnchoredRootsInitialized || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bAnchoredRootsInitialized = true;

	UStaticMesh* RootsSM = LoadObject<UStaticMesh>(nullptr, RootseerPhase2Assets::AnchoredRootsMeshPath);
	UMaterialInterface* WoodMat = LoadObject<UMaterialInterface>(nullptr, RootseerPhase2Assets::PoseWaistMatPath);
	bUsePoseWaist = WoodMat != nullptr;
	if (bUsePoseWaist)
	{
		if (auto* Hanging = LoadObject<UMaterialInterface>(nullptr,RootseerPhase2Assets::HangingMatPath))
			HangingMID = UMaterialInstanceDynamic::Create(Hanging, this);
	}
	if (!WoodMat) WoodMat = LoadObject<UMaterialInterface>(nullptr, RootseerPhase2Assets::RootWoodMatPath);
	if (AnchoredRootsMesh && RootsSM)
	{
		AnchoredRootsMesh->SetStaticMesh(RootsSM);
		AnchoredRootsMesh->SetBoundsScale(1.25f);
		if (WoodMat)
		{
			AnchoredRootsMID = AnchoredRootsMesh->CreateDynamicMaterialInstance(0, WoodMat);
		}
		AnchoredRootsMesh->SetVisibility(false);
	}
}

void ARootseerLordMonster::UpdateRootedTreePresentationLocal(float DeltaSeconds, float ForcedRootingAge)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

	if (!bIsRootedTreeForm)
	{
		if (AnchoredRootsMesh && AnchoredRootsMesh->IsVisible())
		{
			AnchoredRootsMesh->SetVisibility(false);
		}
		if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
		{
			Anim->SetRootedTreeState(0.f, 0.f, 0.f, 0.f);
		}
		bHasSmoothedClientUpperYaw = false;
		return;
	}

	if (IsMonsterDead() && bDeadRootedVisualsSettled && ForcedRootingAge < 0.f)
	{
		return;
	}

	if (!bAnchoredRootsInitialized)
	{
		InitAnchoredRootsVisualsLocal();
	}

	if (bUsePoseWaist && !WaistFinalized.IsValid()) BindRootedPoseLocal();

	const float RootAge = (ForcedRootingAge >= 0.f)
		? ForcedRootingAge
		: FMath::Max(0.f, float(GetServerClockSeconds() - RootedStartServerTime));
	const float TransDur = FMath::Max(0.25f, RootingTransitionDuration);
	const float NormAge  = FMath::Clamp(RootAge / TransDur, 0.f, 1.f);
	const float RootingAlpha = FMath::SmoothStep(0.f, 1.f, NormAge);

	// One-shot deep timber cracking sound right as downward-growing waist roots pierce the flagstones!
	if (!bRootedBurstPlayedLocal && NormAge >= 0.24f && RootAge < TransDur && GetWorld() && GetWorld()->IsGameWorld())
	{
		bRootedBurstPlayedLocal = true;
		if (USoundBase* WoodSnd = LoadObject<USoundBase>(nullptr, RootseerPhase2Assets::RootWoodBurstSndPath))
		{
			USoundAttenuation* Attn = RootseerPhase2Assets::MakeSpatialAttenuation(this, 3600.f);
			UGameplayStatics::PlaySoundAtLocation(this, WoodSnd, GetActorLocation() - FVector(0.f, 0.f, 160.f), 1.0f, 0.42f, 0.f, Attn);
		}
	}

	// V9 True Top-Down Organic Root Growth Animation (ZERO ugly floor-upward pancake scaling!):
	//   - NormAge 0.00..0.46: Boss descends -56 cm while crooked roots erupt DOWNWARD out of the waist (`GrowthAlpha 0.0 -> 0.42`),
	//     riding with the V10 waist along the shared descent curve until the first trunks pierce the flagstones at NormAge=0.46!
	//   - NormAge 0.46..1.00: Root base locks firmly at RelZ=-200 cm, Scale=(1,1,1), while `GrowthAlpha 0.42 -> 1.00` drives
	//     UV1 progressive reveal + living piercing spearhead WPO + writhing growing tips + Gen-1/2/3 Y-forks & shelf fungi!
	const bool bFastRegen = (RootAge <= RootedFastRegenDuration);
	const float SapPulse = 0.5f + 0.5f * FMath::Sin(RootAge * (bFastRegen ? 4.4f : 2.1f));
	const float SapAlpha = IsMonsterDead() ? 0.f : (bFastRegen ? (0.68f + 0.32f * SapPulse) : (0.28f + 0.16f * SapPulse));

	if (AnchoredRootsMesh)
	{
		const float TouchdownAlpha = URootseerLordAnimInstance::RootTouchdown(NormAge);
		const float GrowthAlpha    = FMath::SmoothStep(0.f, 1.f, FMath::Clamp((NormAge - 0.03f) / 0.97f, 0.f, 1.f));
		const float WaistFollowZ = FMath::Lerp(bUsePoseWaist ? 56.f : 24.f, 0.f, TouchdownAlpha);

		AnchoredRootsMesh->SetRelativeLocation(FVector(0.f, 0.f, -200.f + WaistFollowZ));
		AnchoredRootsMesh->SetRelativeRotation(FRotator::ZeroRotator);
		AnchoredRootsMesh->SetRelativeScale3D(FVector(1.f, 1.f, 1.f));
		AnchoredRootsMesh->SetVisibility(GrowthAlpha > 0.008f);
		if (AnchoredRootsMID)
		{
			AnchoredRootsMID->SetScalarParameterValue(TEXT("GrowthAlpha"),   GrowthAlpha);
			AnchoredRootsMID->SetScalarParameterValue(TEXT("MyceliumPulse"), IsMonsterDead() ? 0.05f : (0.95f + 0.95f * SapAlpha));
			AnchoredRootsMID->SetScalarParameterValue(TEXT("SapRegenGlow"),  IsMonsterDead() ? 0.0f  : (1.55f * SapAlpha));
		}
	}

	// The server already limits turn speed. Interpolate the shortest arc only;
	// planting must never attenuate a signed angle across its wrap point.
	if (!bHasSmoothedClientUpperYaw || DeltaSeconds <= 0.f || ForcedRootingAge >= 0.f)
	{
		SmoothedClientUpperYaw = RootedUpperAimYaw;
		SmoothedWaistTorqueRad = 0.f;
		bHasSmoothedClientUpperYaw = true;
	}
	else
	{
		const float DeltaYaw = FMath::UnwindDegrees(RootedUpperAimYaw - SmoothedClientUpperYaw);
		float StepYaw = DeltaYaw * (1.f - FMath::Exp(-15.f * DeltaSeconds));
#if WITH_EDITOR
		if (const auto* A = GetRootseerAnim(); A && A->bReferenceRootMotion)
			StepYaw = DeltaYaw * FMath::Clamp(11.f * DeltaSeconds, 0.f, 1.f);
#endif
		SmoothedClientUpperYaw = FMath::UnwindDegrees(SmoothedClientUpperYaw + StepYaw);
		const float YawVelDegSec = StepYaw / FMath::Max(0.005f, DeltaSeconds);
		const float TargetTorqueRad = FMath::Clamp(YawVelDegSec * 0.0014f, -0.26f, 0.26f) * RootingAlpha;
		SmoothedWaistTorqueRad = FMath::FInterpTo(SmoothedWaistTorqueRad, TargetTorqueRad, DeltaSeconds, 7.5f);
	}

	const float UpperOffsetDeg = FMath::UnwindDegrees(SmoothedClientUpperYaw - RootedBaseYaw);
	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		if (bUsePoseWaist && HangingMID) Anim->BindHangingMaterial(HangingMID);
		Anim->SetRootedTreeState(NormAge, UpperOffsetDeg, SapAlpha, RootAge);
		Anim->RootedTurnDrive = IsMonsterDead() ? 0.f : SmoothedWaistTorqueRad / .26f;
		Anim->RootedCastPhase = RootEntangleCastState.bActive && !IsMonsterDead()
			? FMath::Clamp(float(GetServerClockSeconds() - RootEntangleCastState.StartServerTime)
				/ FMath::Max(.2f, RootEntangleCastDuration), 0.f, 1.f) : 0.f;
		if (bUsePoseWaist && State == ERootseerLordState::Stagger) UpdateRootedReactionLocal(*Anim);
	}

	if (!bUsePoseWaist) SyncRootedWaistVibrationLocal(IsMonsterDead());
	if (IsMonsterDead() && ForcedRootingAge < 0.f)
	{
		bDeadRootedVisualsSettled = true;
	}
}

void ARootseerLordMonster::SyncRootedWaistVibrationLocal(bool bForceZero)
{
	// V10 fallback only. The dedicated material follows the final bone palette.
	if (bUsePoseWaist) return;
	if (!AnchoredRootsMID || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	auto PushWaistParams = [this](const FVector& Jitter, float TorqueRad)
	{
		if (!Jitter.Equals(LastPushedWaistJitter, 0.02f))
		{
			AnchoredRootsMID->SetVectorParameterValue(TEXT("WaistJitterVec"), FLinearColor(Jitter.X, Jitter.Y, Jitter.Z, 0.f));
			LastPushedWaistJitter = Jitter;
		}
		if (!FMath::IsNearlyEqual(TorqueRad, LastPushedWaistTorqueRad, 0.001f))
		{
			AnchoredRootsMID->SetScalarParameterValue(TEXT("WaistTorqueRad"), TorqueRad);
			LastPushedWaistTorqueRad = TorqueRad;
		}
	};

	if (bForceZero || !bIsRootedTreeForm || IsMonsterDead())
	{
		PushWaistParams(FVector::ZeroVector, 0.f);
		return;
	}

	const URootseerLordAnimInstance* Anim = GetRootseerAnim();
	const float RawAlpha = Anim ? FMath::Clamp(Anim->RootedTreeAlpha, 0.f, 1.f) : 1.f;
	const float RCurve   = FMath::SmoothStep(0.f, 1.f, RawAlpha);
	if (RCurve <= 0.005f)
	{
		PushWaistParams(FVector::ZeroVector, 0.f);
		return;
	}

	// Orient flexural displacements to the rotated upper-torso aim frame (`SmoothedClientUpperYaw`),
	// so laser recoil pushes the waist collar back along the true firing axis & spore shake whips perpendicular to the eye!
	const FRotator UpperRot(0.f, SmoothedClientUpperYaw, 0.f);
	const FVector UpperFwd   = UpperRot.Vector();
	const FVector UpperRight = FRotationMatrix(UpperRot).GetUnitAxis(EAxis::Y);
	const FVector UpperUp    = FVector::UpVector;

	float FlexFwd = 0.f;
	float FlexRight = 0.f;
	float FlexUp = 0.f;
	float DynamicTorqueRad = 0.f;

	// 1) Living Idle Breathing Sync (exact 3.20 s IdleClip period + sap pulse micro-sway so waist is never frozen!)
	const float IdleT = Anim ? Anim->IdleTime : 0.f;
	const float RootT = Anim ? Anim->RootedTreeClock : 0.f;
	const float IdleOmega = TWO_PI / 3.20f;
	FlexRight += FMath::Sin(IdleT * IdleOmega) * 1.45f + FMath::Sin(RootT * 3.1f + 0.7f) * 0.45f;
	FlexFwd   += FMath::Cos(IdleT * IdleOmega + 0.5f) * 0.95f;
	FlexUp    += FMath::Sin(IdleT * IdleOmega * 2.0f) * 1.10f;
	DynamicTorqueRad += FMath::Sin(IdleT * IdleOmega + 0.3f) * 0.024f;

	// 2) Phase 2 Rooting Ground-Pierce Tremor (exact 29/23 rad/s oscillators matching trunk_mid local +X = -UpperRight!)
	if (RawAlpha > 0.01f && RawAlpha < 0.99f)
	{
		const float TremorEnv = FMath::Sin(RawAlpha * PI);
		FlexRight -= FMath::Sin(RootT * 29.0f) * 2.1f * TremorEnv;
		FlexFwd   += FMath::Cos(RootT * 23.0f) * 1.8f * TremorEnv;
		FlexUp    += FMath::Sin(RootT * 37.0f) * 1.2f * TremorEnv;
	}

	// 3) Skill 1 Laser Charge & 4s Recoil Shudder (exact 43.0/71.3, 37.7/63.1, 29.4/54.8 rad/s + 0.25s PulseBeat!
	//    Sign-verified by D3D12 bone audit: trunk_mid -Pitch tilts upper torso +UpperFwd while +Roll/+Lat shifts -UpperRight!)
	if (Anim && (Anim->LaserChargeAlpha > 0.005f || Anim->LaserFireAlpha > 0.005f))
	{
		const float Chg   = FMath::Clamp(Anim->LaserChargeAlpha, 0.f, 1.f);
		const float Fir   = FMath::Clamp(Anim->LaserFireAlpha,   0.f, 1.f);
		const float LT    = Anim->LaserShakeClock;
		const float Beat  = FMath::Clamp(Anim->LaserPulseBeat, 0.f, 1.f);
		const float ChgSq = Chg * Chg;

		const float VibA = FMath::Sin(LT * 43.0f) * 0.55f + FMath::Sin(LT * 71.3f + 1.1f) * 0.45f;
		const float VibB = FMath::Cos(LT * 37.7f + 0.6f) * 0.52f + FMath::Sin(LT * 63.1f + 2.3f) * 0.48f;
		const float VibC = FMath::Sin(LT * 29.4f + 1.9f) * 0.50f + FMath::Cos(LT * 54.8f + 0.4f) * 0.50f;

		const float BraceFwd   = Chg * 1.4f + ChgSq * 1.6f + Fir * (4.4f + 2.2f * Beat + 2.4f * VibA);
		const float LatShudder = (ChgSq * 1.6f + Fir * (3.4f + 1.6f * Beat)) * VibC;
		const float UpStrain   = Chg * 2.0f + Fir * (1.4f + 1.6f * VibB);

		FlexFwd   += BraceFwd;
		FlexRight -= LatShudder;
		FlexUp    += UpStrain;
		DynamicTorqueRad -= (ChgSq * 0.025f + Fir * (0.055f + 0.025f * Beat)) * VibA;
	}

	// 4) Skill 2 Spore Shake Vigorous Left-Right Whip (exact 16.0 / 48.0 / 31.4 rad/s + same-sign torsional twist!
	//    Sign-verified by D3D12 bone audit: +SwayMain swings trunk_upper & eye_ball along -UpperRight & -Yaw!)
	if (Anim && (Anim->SporeShakeAlpha > 0.005f || Anim->SporeBurstPulse > 0.005f))
	{
		const float SpShk = FMath::Clamp(Anim->SporeShakeAlpha, 0.f, 1.f);
		const float SpBur = FMath::Clamp(Anim->SporeBurstPulse, 0.f, 1.f);
		const float ST    = Anim->SporeShakeClock;

		const float SwayMain  = FMath::Sin(ST * 16.0f);
		const float SwayQuick = FMath::Sin(ST * 48.0f + 0.7f) * 0.55f + FMath::Cos(ST * 31.4f + 1.3f) * 0.45f;
		const float Heave     = FMath::Abs(SwayMain);

		FlexRight -= SpShk * (8.5f * SwayMain + 2.4f * SwayQuick);
		FlexUp    += SpShk * (2.2f + 1.6f * Heave) + SpBur * 3.8f;
		FlexFwd   += SpShk * (1.8f * FMath::Cos(ST * 32.0f)) + SpBur * 2.2f;
		DynamicTorqueRad -= SpShk * FMath::DegreesToRadians(9.5f * SwayMain + 2.4f * SwayQuick);
	}

	// 5) Skill 3 Summon Eyes Ceremonial Hum (exact 18.0 / 31.0 rad/s!)
	if (Anim && Anim->SummonCastAlpha > 0.005f)
	{
		const float SumA = FMath::Clamp(Anim->SummonCastAlpha, 0.f, 1.f);
		const float CT   = Anim->SummonCastClock;
		const float Hum  = FMath::Sin(CT * 18.0f) * 0.55f + FMath::Cos(CT * 31.0f + 0.9f) * 0.45f;

		FlexRight -= SumA * 2.2f * Hum;
		FlexUp    += SumA * (3.2f + 1.1f * FMath::Sin(CT * 7.5f));
		FlexFwd   += SumA * 1.8f;
		DynamicTorqueRad -= SumA * 0.032f * Hum;
	}

	// 6) Skill 5 Root Entangle Ground Surge Tremor
	if (RootEntangleCastState.bActive)
	{
		const float CastAge = FMath::Max(0.f, float(GetServerClockSeconds() - RootEntangleCastState.StartServerTime));
		const float Env = FMath::Sin(FMath::Clamp(CastAge / FMath::Max(0.25f, RootEntangleCastDuration), 0.f, 1.f) * PI);
		FlexUp    -= 2.8f * Env;
		FlexRight += FMath::Sin(CastAge * 34.0f) * 2.2f * Env;
		FlexFwd   += FMath::Cos(CastAge * 27.0f) * 1.8f * Env;
	}

	FVector WorldJitter = (UpperFwd * FlexFwd + UpperRight * FlexRight + UpperUp * FlexUp) * RCurve;
	const float MaxMag = 14.5f;
	if (WorldJitter.SizeSquared() > MaxMag * MaxMag)
	{
		WorldJitter = WorldJitter.GetSafeNormal() * MaxMag;
	}

	const float TotalTorque = FMath::Clamp(SmoothedWaistTorqueRad + DynamicTorqueRad * RCurve, -0.34f, 0.34f);
	PushWaistParams(WorldJitter, TotalTorque);
}

// ============================================================================
// Skill 5 (Phase 2 Rooted Exclusive): Root Entangle Cast Server Pipeline
// ============================================================================

bool ARootseerLordMonster::CanCastRootEntangleAttack(APawn* Candidate, double Now) const
{
	if (!HasAuthority() || !bIsRootedTreeForm || IsMonsterDead() || IsMonsterControlled() || IsMonsterBusy())
	{
		return false;
	}
	if (!MonsterTargeting::IsLivingOpponent(Candidate))
	{
		return false;
	}
	if (Now < NextRootEntangleReadyTime)
	{
		return false;
	}
	const APawn* Body = MonsterTargeting::ContactBody(Candidate);
	if (!Body) return false;

	const FVector MyLoc = GetActorLocation();
	const FVector VictimPt = Body->GetActorLocation();
	if (FMath::Abs(VictimPt.Z - MyLoc.Z) > GetMonsterVerticalTolerance() + 200.f)
	{
		return false;
	}
	return FVector::DistSquared2D(MyLoc, VictimPt) <= FMath::Square(RootEntangleMaxRange);
}

bool ARootseerLordMonster::StartRootEntangleCastServer(APawn* Candidate, double Now)
{
	if (!HasAuthority() || !CanCastRootEntangleAttack(Candidate, Now))
	{
		return false;
	}
	UWorld* World = GetWorld();
	if (!World) return false;

	TrackedTarget = Candidate;
	ActiveAttackKind = ERootseerLordAttackKind::RootEntangle;

	// Commit 14.0 s cooldown IMMEDIATELY on cast start (prevents zero-CD interrupt loops!)
	NextRootEntangleReadyTime = Now + double(RootEntangleCastDuration + RootEntangleCooldown);
	CachedAttackEvalTime = -100.0;

	++RootEntangleCastState.Serial;
	RootEntangleCastState.bActive = true;
	RootEntangleCastState.StartServerTime = Now;

	// Spawn the replicated Purple Briar-Eye Magic Circle beneath target's predicted path!
	FActorSpawnParameters SP;
	SP.Owner = this;
	SP.Instigator = this;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	const FVector SpawnLoc = Candidate->GetActorLocation();
	if (ARootseerRootEntangleActor* Entangle = World->SpawnActor<ARootseerRootEntangleActor>(SpawnLoc, FRotator::ZeroRotator, SP))
	{
		Entangle->ConfigureAndStartServer(
			this,
			Candidate,
			RootEntangleTelegraphSec,
			RootEntangleLockBeforeEruptSec,
			RootEntangleRadiusCm,
			RootEntangleBindDurationSec,
			FMath::Max(0.f, PhysicalAttack * RootEntanglePhysicalDmgMultiplier),
			340.f,
			0.82f);
		ActiveRootEntangle = Entangle;
	}

	SetState(ERootseerLordState::Attack);
	ForceNetUpdate();
	return true;
}

void ARootseerLordMonster::TickRootEntangleCastServer(float DeltaSeconds)
{
	if (!HasAuthority()) return;
	const double Now = GetServerClockSeconds();

	if (!RootEntangleCastState.bActive || IsMonsterDead() || IsMonsterControlled())
	{
		StopRootEntangleCastServer(Now, true);
		if (!IsMonsterDead() && State == ERootseerLordState::Attack)
		{
			SetState(ERootseerLordState::Idle);
		}
		return;
	}

	const float Age = FMath::Max(0.f, float(Now - RootEntangleCastState.StartServerTime));
	if (TrackedTarget.IsValid())
	{
		FVector ToT = TrackedTarget->GetActorLocation() - GetActorLocation();
		ToT.Z = 0.f;
		if (ToT.SizeSquared() > 16.f)
		{
			ApplyUpperOrActorYawTurn(float(ToT.Rotation().Yaw), 210.f, DeltaSeconds);
		}
	}

	if (Age >= RootEntangleCastDuration)
	{
		StopRootEntangleCastServer(Now, false);
		SetState(ERootseerLordState::Idle);
	}
}

void ARootseerLordMonster::StopRootEntangleCastServer(double Now, bool bWasInterrupted)
{
	if (!HasAuthority()) return;
	const bool bWasActive = RootEntangleCastState.bActive;
	RootEntangleCastState.bActive = false;
	if (ActiveAttackKind == ERootseerLordAttackKind::RootEntangle)
	{
		ActiveAttackKind = ERootseerLordAttackKind::None;
	}
	CachedAttackEvalTime = -100.0;

	if (bWasInterrupted && bWasActive)
	{
		if (ActiveRootEntangle.IsValid())
		{
			ActiveRootEntangle->CancelBeforeEruptionServer();
		}
		NextRootEntangleReadyTime = FMath::Max(NextRootEntangleReadyTime, Now + double(FMath::Max(6.0f, RootEntangleCooldown * 0.55f)));
	}
	if (bWasActive)
	{
		ForceNetUpdate();
	}
}

void ARootseerLordMonster::OnRep_RootEntangleCastState()
{
	// Cast animation shares upper canopy glow/idle pulse; ground magic circle replicates via ARootseerRootEntangleActor.
}

#if WITH_EDITOR
bool ARootseerLordMonster::PreviewPhase2RootedStage(float RootingAgeSec, float UpperAimYawOffsetDeg)
{
	EnsureAssetsLoaded();
	InitAnchoredRootsVisualsLocal();

	LaserState.bActive = false;
	LaserState.bFiring = false;
	HideLaserVisualsLocal(false);
	SporeCastState.bActive = false;
	SporeCastState.bReleased = false;
	HideSporeCastVisualsLocal();
	SummonCastState.bActive = false;
	HideSummonCastVisualsLocal();

	bIsRootedTreeForm = true;
	RootedAnchorLocation = GetActorLocation();
	RootedBaseYaw = FMath::UnwindDegrees(float(GetActorRotation().Yaw));
	RootedUpperAimYaw = FMath::UnwindDegrees(RootedBaseYaw + UpperAimYawOffsetDeg);
	RootedStartServerTime = GetServerClockSeconds() - double(FMath::Max(0.f, RootingAgeSec));
	State = (RootingAgeSec < RootingTransitionDuration) ? ERootseerLordState::Rooting : ERootseerLordState::Idle;
	ApplyStatePresentation(true);

	UpdateRootedTreePresentationLocal(0.016f, RootingAgeSec);
	UpdateDriftPresentation(0.016f);
	UpdateEyeLightVisuals(0.016f);
	if (GetMesh())
	{
		GetMesh()->TickAnimation(0.016f, false);
		GetMesh()->RefreshBoneTransforms();
		GetMesh()->MarkRenderTransformDirty();
	}
	UpdateRootedTreePresentationLocal(0.016f, RootingAgeSec);
	return true;
}
#endif
