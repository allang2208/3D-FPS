#include "LanternHuskArcaneOrb.h"
#include "LanternHuskMonster.h"
#include "GameFramework/GameStateBase.h"

#include "FPSCombatHealthComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Particles/ParticleSystem.h"

namespace
{
constexpr TCHAR OrbSphereMeshPath[]       = TEXT("/Engine/BasicShapes/Sphere.Sphere");
constexpr TCHAR OrbCrystalMatPath[]       = TEXT("/Game/Monsters/LanternHusk/Materials/MI_LanternHusk_ArcaneCore.MI_LanternHusk_ArcaneCore");
constexpr TCHAR OrbImpactParticlePath[]   = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");

void ConfigureCosmeticOrbMesh(UStaticMeshComponent* Comp)
{
	if (!Comp) return;
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetGenerateOverlapEvents(false);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(false);
	Comp->bReceivesDecals = false;
	Comp->bAffectDistanceFieldLighting = false;
	Comp->SetVisibleInRayTracing(false);
	Comp->SetCullDistance(5500.f);
}
} // namespace

ALanternHuskArcaneOrb::ALanternHuskArcaneOrb()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(30.f);
	SetNetCullDistanceSquared(FMath::Square(6500.f));

	OrbRoot = CreateDefaultSubobject<USceneComponent>(TEXT("OrbRoot"));
	SetRootComponent(OrbRoot);

	OuterShellMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("OuterShellMesh"));
	OuterShellMesh->SetupAttachment(OrbRoot);
	ConfigureCosmeticOrbMesh(OuterShellMesh);
	OuterShellMesh->SetRelativeScale3D(FVector(0.32f));

	InnerCoreMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("InnerCoreMesh"));
	InnerCoreMesh->SetupAttachment(OrbRoot);
	ConfigureCosmeticOrbMesh(InnerCoreMesh);
	InnerCoreMesh->SetRelativeScale3D(FVector(0.20f));

	OrbLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("OrbLight"));
	OrbLight->SetupAttachment(OrbRoot);
	OrbLight->SetMobility(EComponentMobility::Movable);
	OrbLight->SetUseInverseSquaredFalloff(false);
	OrbLight->SetIntensityUnits(ELightUnits::Unitless);
	OrbLight->SetLightFalloffExponent(7.0f);
	OrbLight->SetCastShadows(false);
	OrbLight->SetCastVolumetricShadow(false);
	OrbLight->SetVolumetricScatteringIntensity(0.f);
	OrbLight->SetLightColor(FLinearColor(0.20f, 0.84f, 1.0f));
	OrbLight->SetIntensity(1.60f);
	OrbLight->SetAttenuationRadius(260.f);
	OrbLight->SetSourceRadius(10.f);
	OrbLight->SetSoftSourceRadius(18.f);
	OrbLight->SetSpecularScale(0.25f);
	OrbLight->SetInverseExposureBlend(0.75f);
	OrbLight->MaxDrawDistance = 3200.f;
	OrbLight->MaxDistanceFadeRange = 500.f;
}

void ALanternHuskArcaneOrb::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALanternHuskArcaneOrb, LaunchDir);
	DOREPLIFETIME(ALanternHuskArcaneOrb, FlightSpeed);
	DOREPLIFETIME_CONDITION(ALanternHuskArcaneOrb, HuskLaunchedAt, COND_InitialOnly);
}

void ALanternHuskArcaneOrb::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	if (HasAnyFlags(RF_ClassDefaultObject)) return;

	if (GetNetMode() == NM_DedicatedServer)
	{
		if (OuterShellMesh)
		{
			OuterShellMesh->SetVisibility(false);
			OuterShellMesh->SetComponentTickEnabled(false);
		}
		if (InnerCoreMesh)
		{
			InnerCoreMesh->SetVisibility(false);
			InnerCoreMesh->SetComponentTickEnabled(false);
		}
		if (OrbLight)
		{
			OrbLight->SetIntensity(0.f);
			OrbLight->SetVisibility(false);
			OrbLight->Deactivate();
			OrbLight->SetComponentTickEnabled(false);
		}
		return;
	}

	if (UStaticMesh* Sphere = LoadObject<UStaticMesh>(nullptr, OrbSphereMeshPath))
	{
		if (OuterShellMesh && !OuterShellMesh->GetStaticMesh()) OuterShellMesh->SetStaticMesh(Sphere);
		if (InnerCoreMesh && !InnerCoreMesh->GetStaticMesh()) InnerCoreMesh->SetStaticMesh(Sphere);
	}
	if (UMaterialInterface* ArcaneMat = LoadObject<UMaterialInterface>(nullptr, OrbCrystalMatPath))
	{
		ShellMID = UMaterialInstanceDynamic::Create(ArcaneMat, this);
		if (ShellMID)
		{
			ShellMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 9.0f);
			ShellMID->SetScalarParameterValue(TEXT("FresnelBoost"), 2.8f);
			if (OuterShellMesh) OuterShellMesh->SetMaterial(0, ShellMID);
			if (InnerCoreMesh) InnerCoreMesh->SetMaterial(0, ShellMID);
		}
	}
}

void ALanternHuskArcaneOrb::BeginPlay()
{
	Super::BeginPlay();
	SetLifeSpan(MaxLifetime + 0.25f);
}

void ALanternHuskArcaneOrb::EndPlay(const EEndPlayReason::Type Reason)
{
	StopHuskFlight();
	Super::EndPlay(Reason);
}

void ALanternHuskArcaneOrb::Launch(
	APawn* InShooter,
	const FVector& InDirection,
	float InSpeedCMPerSec,
	float InMagicDamage,
	float InSlowSeconds,
	float InSlowPercent)
{
	Shooter = InShooter;
	if (Cast<ALanternHuskMonster>(InShooter))
	{
		const AGameStateBase* GS = GetWorld()->GetGameState();
		HuskLaunchedAt = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
	}
	LaunchDir = InDirection.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	FlightSpeed = FMath::Max(300.f, InSpeedCMPerSec);
	MagicDamage = FMath::Max(1.f, InMagicDamage);
	SlowSeconds = FMath::Max(0.f, InSlowSeconds);
	SlowPercent = FMath::Clamp(InSlowPercent, 0.05f, 0.85f);
	bLaunched = true;
	bDetonated = false;
	ElapsedSeconds = 0.f;

	if (InShooter && InShooter->ActorHasTag(TEXT("DevelopmentSpawned")))
	{
		Tags.AddUnique(TEXT("DevelopmentSpawned"));
	}
	SetActorRotation(FVector(LaunchDir).Rotation());
	ForceNetUpdate();
}

void ALanternHuskArcaneOrb::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bDetonated) return;
	if (HuskLaunchedAt >= 0. && GetNetMode() != NM_DedicatedServer)
	{
		UpdateHuskFlight();
	}

	ElapsedSeconds += DeltaSeconds;

	// Client-only subtle pulse & spin
	if (GetNetMode() != NM_DedicatedServer && OuterShellMesh)
	{
		const float Pulse = 1.f + 0.09f * FMath::Sin(ElapsedSeconds * 16.f);
		OuterShellMesh->SetRelativeScale3D(FVector(0.32f * Pulse));
		OuterShellMesh->AddLocalRotation(FRotator(180.f * DeltaSeconds, 260.f * DeltaSeconds, 0.f));
	}

	if (!HasAuthority())
	{
		// Smooth client extrapolation between net updates
		const FVector StepDir = FVector(LaunchDir).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
		SetActorLocation(GetActorLocation() + StepDir * FlightSpeed * DeltaSeconds);
		return;
	}

	if (!bLaunched) return;

	if (ElapsedSeconds >= MaxLifetime)
	{
		SettleImpact(GetActorLocation(), -FVector(LaunchDir), nullptr, nullptr);
		return;
	}

	UWorld* World = GetWorld();
	if (!World) return;

	const FVector Start = GetActorLocation();
	const FVector Dir = FVector(LaunchDir).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector End = Start + Dir * (FlightSpeed * DeltaSeconds);

	FCollisionQueryParams Query(SCENE_QUERY_STAT(LanternHuskArcaneOrbSweep), false, this);
	if (Shooter.IsValid())
	{
		Query.AddIgnoredActor(Shooter.Get());
	}

	FCollisionObjectQueryParams ObjParams;
	ObjParams.AddObjectTypesToQuery(ECC_WorldStatic);
	ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
	ObjParams.AddObjectTypesToQuery(ECC_Pawn);
	ObjParams.AddObjectTypesToQuery(ECC_PhysicsBody);
	ObjParams.AddObjectTypesToQuery(ECC_Destructible);

	TArray<FHitResult> Hits;
	const bool bSwept = World->SweepMultiByObjectType(
		Hits, Start, End, FQuat::Identity, ObjParams, FCollisionShape::MakeSphere(HitRadius), Query);

	if (bSwept)
	{
		for (const FHitResult& H : Hits)
		{
			AActor* HitActor = H.GetActor();
			if (!HitActor || HitActor == this || HitActor == Shooter.Get()) continue;

			// Skip friendly monsters so orbs pass cleanly through fellow Horde allies
			if (APawn* HitPawn = Cast<APawn>(HitActor))
			{
				if (!MonsterTargeting::IsLivingOpponent(HitPawn))
				{
					continue;
				}
			}

			// Ice wall or solid world geometry or hostile pawn -> detonate!
			const FVector ImpactPt = H.bBlockingHit || !H.ImpactPoint.IsZero() ? FVector(H.ImpactPoint) : End;
			const FVector ImpactNorm = !H.ImpactNormal.IsZero() ? FVector(H.ImpactNormal) : -Dir;
			SettleImpact(ImpactPt, ImpactNorm, HitActor, &H);
			return;
		}
	}

	SetActorLocation(End);
}

void ALanternHuskArcaneOrb::ApplyOrbEffectToPawn(
	APawn* Victim,
	const FVector& ImpactPoint,
	const FVector& ImpactNormal,
	const FHitResult* DirectHit)
{
	if (!IsValid(Victim) || Victim == Shooter.Get()) return;
	if (!MonsterTargeting::IsLivingOpponent(Victim) || MonsterTargeting::IsDownedArtisan(Victim)) return;

	const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
	if (Vitals && (Vitals->IsDead() || Vitals->IsInvulnerable())) return;

	const float HealthBefore = Vitals ? Vitals->Health : 0.f;
	const float BoundedDmg = MonsterDamageBalance::Limit(MagicDamage, 68.f);

	FHitResult Hit = DirectHit
		? *DirectHit
		: FHitResult(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ImpactPoint, ImpactNormal);

	AController* Instig = Shooter.IsValid() ? Shooter->GetController() : nullptr;
	AActor* Causer = Shooter.IsValid() ? static_cast<AActor*>(Shooter.Get()) : static_cast<AActor*>(this);

	const float Applied = UGameplayStatics::ApplyPointDamage(
		Victim,
		BoundedDmg,
		FVector(LaunchDir),
		Hit,
		Instig,
		Causer,
		ULanternHuskArcaneDamage::StaticClass());

	// Respect dodge i-frames / immunity: apply 5s Slow debuff only if hit actually connected!
	const bool bConnected = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
	if (IsValid(Victim) && bConnected && SlowSeconds > 0.f)
	{
		if (UCombatStatusFormula* Status = UCombatStatusFormula::GetOrAdd(Victim))
		{
			Status->AddSlow(SlowSeconds, SlowPercent);
		}
	}
}

void ALanternHuskArcaneOrb::SettleImpact(
	const FVector& Point,
	const FVector& Normal,
	AActor* DirectHitActor,
	const FHitResult* DirectHit)
{
	if (bDetonated) return;
	bDetonated = true;

	UWorld* World = GetWorld();
	if (HasAuthority() && World)
	{
		TSet<AActor*> Processed;

		// Damage player ice walls or village defense barricades if struck directly
		if (AFPSIceWall* Wall = Cast<AFPSIceWall>(DirectHitActor))
		{
			UGameplayStatics::ApplyDamage(
				Wall,
				MagicDamage,
				Shooter.IsValid() ? Shooter->GetController() : nullptr,
				Shooter.IsValid() ? static_cast<AActor*>(Shooter.Get()) : static_cast<AActor*>(this),
				ULanternHuskArcaneDamage::StaticClass());
		}
		else if (AVillageDefenseSection* Barricade = Cast<AVillageDefenseSection>(DirectHitActor))
		{
			UGameplayStatics::ApplyDamage(
				Barricade,
				MagicDamage,
				Shooter.IsValid() ? Shooter->GetController() : nullptr,
				Shooter.IsValid() ? static_cast<AActor*>(Shooter.Get()) : static_cast<AActor*>(this),
				ULanternHuskArcaneDamage::StaticClass());
		}

		if (APawn* DirectPawn = Cast<APawn>(DirectHitActor))
		{
			Processed.Add(DirectPawn);
			ApplyOrbEffectToPawn(DirectPawn, Point, Normal, DirectHit);
		}

		// Small arcane splash radius (95 cm) so near-misses on clustered hostile units also register cleanly
		TArray<APawn*> NearbyOpponents;
		MonsterTargeting::GatherAreaOpponents(World, Point, SplashRadius, NearbyOpponents);
		FCollisionQueryParams SplashOccQ(SCENE_QUERY_STAT(LanternHuskOrbSplashOcc), false, this);
		if (Shooter.IsValid()) SplashOccQ.AddIgnoredActor(Shooter.Get());
		for (APawn* Opp : NearbyOpponents)
		{
			if (!IsValid(Opp)) continue;
			SplashOccQ.AddIgnoredActor(Opp);
			if (const APawn* OppBody = MonsterTargeting::ContactBody(Opp); OppBody && OppBody != Opp)
			{
				SplashOccQ.AddIgnoredActor(OppBody);
			}
		}
		const FVector SplashProbeOrigin = Point + Normal * 18.f;
		for (APawn* Candidate : NearbyOpponents)
		{
			if (!Candidate || Processed.Contains(Candidate)) continue;
			const APawn* Body = MonsterTargeting::ContactBody(Candidate);
			float BodyR = 0.f, BodyHalfH = 0.f;
			if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
			const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
			const float HalfAxis = FMath::Max(0.f, BodyHalfH - BodyR);
			const float ClampedZ = FMath::Clamp(float(Point.Z), float(BodyLoc.Z) - HalfAxis, float(BodyLoc.Z) + HalfAxis);
			const FVector ClosestPt(BodyLoc.X, BodyLoc.Y, ClampedZ);
			if (FVector::DistSquared(Point, ClosestPt) > FMath::Square(SplashRadius + BodyR))
			{
				continue;
			}
			FHitResult BlockHit;
			if (MagicOcclusion::TraceBlocker(World, SplashProbeOrigin, BodyLoc + FVector(0.f, 0.f, 20.f), SplashOccQ, BlockHit, Shooter.Get()))
			{
				continue;
			}
			Processed.Add(Candidate);
			ApplyOrbEffectToPawn(Candidate, Point, Normal, nullptr);
		}

		// Send the sound through the long-lived caster even when a point-blank orb has no channel yet.
		ALanternHuskMonster* Husk = Cast<ALanternHuskMonster>(Shooter.Get());
		if (Husk) Husk->NotifyHuskOrbImpact(Point);
		MulticastDetonate(Point, Normal, Husk != nullptr);
		SetActorHiddenInGame(true);
		SetLifeSpan(0.18f);
	}
}

void ALanternHuskArcaneOrb::MulticastDetonate_Implementation(
	FVector_NetQuantize ImpactPoint,
	FVector_NetQuantizeNormal ImpactNormal, bool bHuskSoundRelayed)
{
	bDetonated = true;
	StopHuskFlight();
	if (OuterShellMesh) OuterShellMesh->SetVisibility(false);
	if (InnerCoreMesh) InnerCoreMesh->SetVisibility(false);
	if (OrbLight)
	{
		OrbLight->SetIntensity(0.f);
		OrbLight->SetVisibility(false);
	}

	UWorld* World = GetWorld();
	if (GetNetMode() == NM_DedicatedServer || !World) return;

	if (UParticleSystem* BurstPS = LoadObject<UParticleSystem>(nullptr, OrbImpactParticlePath))
	{
		const FRotator Rot = FVector(ImpactNormal).Rotation();
		UGameplayStatics::SpawnEmitterAtLocation(World, BurstPS, FVector(ImpactPoint), Rot, FVector(0.85f), true);
	}
	if (!bHuskSoundRelayed) PlayOrphanImpact(ImpactPoint);
}
