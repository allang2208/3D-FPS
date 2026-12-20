#include "XM108FragProjectile.h"
#include "../../Monsters/ShadowPlate.h"
#include "M440IncendiaryFX.h"
#include "M84XStunFX.h"
#include "ThrowableTypes.h"
#include "XM108ExplosionFX.h"
#include "XM108FragDamage.h"

#include "../../FPSGAMECharacter.h"
#include "../../Combat/CombatStatusFormula.h"
#include "../../Combat/FPSAttackQuery.h"
#include "../../Combat/RangedAttackQuery.h"
#include "../../Dungeons/WardBreakableGlass.h"
#include "../../Monsters/ExplosiveWarningSubsystem.h"
#include "../../Monsters/FPSCombatHealthComponent.h"
#include "../../Monsters/MonsterCombatComponent.h"
#include "../../Monsters/MonsterTraits.h"
#include "../../Combat/MonsterToughnessTypes.h"
#include "../../Movement/HorseRiderComponent.h"
#include "../../Multiplayer/ColdSteelAuthorityContext.h"
#include "../../Skills/ColdSteelSpellFeedback.h"
#include "../../Skills/FPSIceWall.h"
#include "../../Skills/MagicOcclusion.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "../../WorldGeneration/TerrainDestruction.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Perception/AISense_Hearing.h"
#include "Sound/SoundBase.h"

AXM108FragProjectile::AXM108FragProjectile()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(60.f);

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	SetRootComponent(RootScene);

	GrenadeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("GrenadeMesh"));
	GrenadeMesh->SetupAttachment(RootScene);
	GrenadeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GrenadeMesh->SetGenerateOverlapEvents(false);
	GrenadeMesh->SetCanEverAffectNavigation(false);
	GrenadeMesh->SetCastShadow(false);
	GrenadeMesh->SetVisibleInRayTracing(false);
	GrenadeMesh->bAffectDistanceFieldLighting = false;
	GrenadeMesh->bReceivesDecals = false;
	GrenadeMesh->SetCullDistance(5000.f);
}

void AXM108FragProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AXM108FragProjectile, Thrower);
	DOREPLIFETIME(AXM108FragProjectile, ThrowableKind);
	DOREPLIFETIME(AXM108FragProjectile, BlastRadiusCm);
	DOREPLIFETIME(AXM108FragProjectile, TotalFuseSeconds);
	DOREPLIFETIME(AXM108FragProjectile, BurnDurationSeconds);
	DOREPLIFETIME(AXM108FragProjectile, SpawnServerTime);
	DOREPLIFETIME(AXM108FragProjectile, DetonateServerTime);
	DOREPLIFETIME(AXM108FragProjectile, DetonatedAtServerTime);
	DOREPLIFETIME(AXM108FragProjectile, IgnitionPoint);
	DOREPLIFETIME(AXM108FragProjectile, DetonatePoint);
	DOREPLIFETIME(AXM108FragProjectile, DetonateNormal);
	DOREPLIFETIME(AXM108FragProjectile, bHasGroundedFireZone);
	DOREPLIFETIME(AXM108FragProjectile, bDetonated);
	DOREPLIFETIME(AXM108FragProjectile, LastBouncePoint);
	DOREPLIFETIME(AXM108FragProjectile, LastBounceSpeed);
	DOREPLIFETIME(AXM108FragProjectile, BounceCount);
}

void AXM108FragProjectile::RefreshGrenadeMesh()
{
	if (!GrenadeMesh || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	const EThrowableKind Kind = GetThrowableKind();
	const TCHAR* BodyPath = ThrowableAssets::MeshXM108Body;
	const TCHAR* FullPath = ThrowableAssets::MeshXM108Full;
	if (Kind == EThrowableKind::Incendiary)
	{
		BodyPath = ThrowableAssets::MeshM440Body;
		FullPath = ThrowableAssets::MeshM440Full;
	}
	else if (Kind == EThrowableKind::Stun)
	{
		BodyPath = ThrowableAssets::MeshM84XBody;
		FullPath = ThrowableAssets::MeshM84XFull;
	}
	UStaticMesh* MeshAsset = LoadObject<UStaticMesh>(nullptr, BodyPath);
	if (!MeshAsset) MeshAsset = LoadObject<UStaticMesh>(nullptr, FullPath);
	if (MeshAsset && GrenadeMesh->GetStaticMesh() != MeshAsset)
	{
		GrenadeMesh->SetStaticMesh(MeshAsset);
	}
}

void AXM108FragProjectile::OnRep_ThrowableKind()
{
	RefreshGrenadeMesh();
}

void AXM108FragProjectile::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (GrenadeMesh) GrenadeMesh->SetVisibility(false);
		return;
	}

	RefreshGrenadeMesh();

	if (UWorld* World = GetWorld())
	{
		if (auto* Registry = World->GetSubsystem<UExplosiveWarningSubsystem>())
		{
			if (bDetonated == 0)
			{
				Registry->RegisterThreat(this);
			}
		}
	}

	if (bDetonated != 0 && !bDetonationPresented)
	{
		PresentDetonationLocal();
	}
	// Client flight is driven purely by movement replication + OnRep_Detonated -> disable idle client Tick!
	if (!HasAuthority())
	{
		SetActorTickEnabled(false);
	}
}

void AXM108FragProjectile::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UWorld* World = GetWorld())
	{
		if (auto* Registry = World->GetSubsystem<UExplosiveWarningSubsystem>())
		{
			Registry->UnregisterThreat(this);
		}
	}
	Super::EndPlay(Reason);
}

void AXM108FragProjectile::LaunchAuthoritative(
	APawn* InThrower,
	const FVector& StartLocation,
	const FVector& InitialVelocity,
	float InRemainingFuseSeconds,
	float InBlastRadiusCm,
	float InCenterDamage,
	float InEdgeDamageScale,
	EThrowableKind InKind,
	float InBurnDurationSeconds,
	float InBurnTickDamage,
	float InBurnTickInterval)
{
	if (!HasAuthority()) return;

	Thrower = InThrower;
	SetInstigator(InThrower);
	SetOwner(InThrower);

	ThrowableKind = static_cast<uint8>(InKind);
	BlastRadiusCm = FMath::Clamp(InBlastRadiusCm, 180.f, 1400.f);
	CenterDamage = (InKind == EThrowableKind::Stun) ? 0.f : FMath::Max(1.f, InCenterDamage);
	EdgeDamageScale = FMath::Clamp(InEdgeDamageScale, 0.1f, 1.f);
	TotalFuseSeconds = ThrowableAssets::GetFuseSeconds(InKind);
	BurnDurationSeconds = (InKind == EThrowableKind::Incendiary) ? FMath::Clamp(InBurnDurationSeconds, 1.f, 18.f) : 0.f;
	BurnTickDamage = FMath::Max(1.f, InBurnTickDamage);
	BurnTickInterval = FMath::Clamp(InBurnTickInterval, 0.15f, 2.f);
	BurnElapsed = 0.f;
	BurnTickAccum = 0.f;

	RefreshGrenadeMesh();

	const float ClampedFuse = FMath::Clamp(InRemainingFuseSeconds, 0.04f, TotalFuseSeconds);
	const UWorld* World = GetWorld();
	const double Now = (World && World->GetGameState()) ? World->GetGameState()->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	SpawnServerTime = Now - double(TotalFuseSeconds - ClampedFuse);
	DetonateServerTime = Now + double(ClampedFuse);

	Velocity = InitialVelocity;
	SpinAxis = FVector::CrossProduct(FVector::UpVector, InitialVelocity.GetSafeNormal()).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
	SpinDegPerSec = FMath::FRandRange(440.f, 680.f);
	bAtRest = false;

	SetActorLocation(StartLocation, false, nullptr, ETeleportType::TeleportPhysics);
	SetActorRotation(InitialVelocity.Rotation());
	ForceNetUpdate();
}

float AXM108FragProjectile::FuseRemaining() const
{
	if (bDetonated != 0) return 0.f;
	const UWorld* World = GetWorld();
	const double Now = (World && World->GetGameState()) ? World->GetGameState()->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	return FMath::Max(0.f, float(DetonateServerTime - Now));
}

float AXM108FragProjectile::FuseProgress() const
{
	if (bDetonated != 0) return 1.f;
	const float Total = FMath::Max(0.1f, TotalFuseSeconds);
	return FMath::Clamp(1.f - FuseRemaining() / Total, 0.f, 1.f);
}

bool AXM108FragProjectile::ExposureTo(const APawn* TargetPawn, float& OutDistance) const
{
	OutDistance = BIG_NUMBER;
	if (!TargetPawn || !GetWorld()) return false;
	const FVector Origin = GetActorLocation();
	FVector Closest = TargetPawn->GetActorLocation();
	if (const auto* RootPrim = Cast<UPrimitiveComponent>(TargetPawn->GetRootComponent()))
		RootPrim->GetClosestPointOnCollision(Origin, Closest);
	OutDistance = FVector::Dist(Origin, Closest);
	if (OutDistance > BlastRadiusCm) return false;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(XM108WarningSight), false, this);
	const FVector TraceFrom = Origin + LastFloorNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector) * 10.f;
	return MagicOcclusion::HasExposure(GetWorld(), TargetPawn, TraceFrom, Query);
}

void AXM108FragProjectile::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bDetonated != 0)
	{
		if (!bDetonationPresented && GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
		{
			PresentDetonationLocal();
		}

		// Server-authoritative M-440 Persistent Thermite Fire-Zone DoT ticks
		if (HasAuthority() && GetThrowableKind() == EThrowableKind::Incendiary && BurnDurationSeconds > 0.f)
		{
			BurnElapsed += DeltaSeconds;
			BurnTickAccum += DeltaSeconds;
			while (BurnTickAccum >= BurnTickInterval && BurnElapsed <= BurnDurationSeconds + 0.05f)
			{
				BurnTickAccum -= BurnTickInterval;
				ApplyAuthoritativeIncendiaryPulse(FVector(DetonatePoint), FVector(DetonateNormal), false);
			}
			if (BurnElapsed >= BurnDurationSeconds + 0.05f)
			{
				SetActorTickEnabled(false);
			}
		}
		return;
	}

	if (!HasAuthority())
	{
		return;
	}

	ServerStepBallistics(FMath::Min(DeltaSeconds, 0.05f));

	if (FuseRemaining() <= 0.f)
	{
		ServerDetonate(GetActorLocation(), LastFloorNormal);
	}
}

void AXM108FragProjectile::ServerStepBallistics(float DeltaSeconds)
{
	if (bAtRest) return;
	UWorld* World = GetWorld();
	if (!World) return;

	constexpr float GravityCm = ThrowableAssets::GravityCmPerSec2;
	constexpr float SphereRadiusCm = ThrowableAssets::ProjectileRadiusCm;

	Velocity.Z -= GravityCm * DeltaSeconds;
	FVector CurPos = GetActorLocation();
	FVector Step = Velocity * DeltaSeconds;

	FFPSAttackQuery Query(SCENE_QUERY_STAT(XM108Ballistics), false, Thrower.Get() ? static_cast<const AActor*>(Thrower.Get()) : static_cast<const AActor*>(this));
	Query.AddIgnoredActor(this);
	if (Thrower) Query.AddIgnoredActor(Thrower);

	const FCollisionShape Sphere = FCollisionShape::MakeSphere(SphereRadiusCm);
	FHitResult Hit;
	bool bHit = false;
	for (int32 Pass = 0; Pass < 8; ++Pass)
	{
		FHitResult StepHit;
		const bool bBlocked = IsValid(Thrower)
			? RangedAttackQuery::SweepSingle(World, Thrower.Get(), StepHit, CurPos, CurPos + Step, FQuat::Identity, ECC_Visibility, Sphere, Query)
			: World->SweepSingleByChannel(StepHit, CurPos, CurPos + Step, FQuat::Identity, ECC_Visibility, Sphere, Query);
		if (!bBlocked) break;

		const AActor* HitActor = StepHit.GetActor();
		const UPrimitiveComponent* HitComp = StepHit.GetComponent();
		const bool bSkipComp = HitComp && HitComp->bOnlyOwnerSee;
		const bool bSkipTransient = HitActor && (HitActor->IsA<AXM108DetachedPart>() || HitActor->IsA<AXM108FragProjectile>());
		const auto* Monster = IsValid(HitActor) ? HitActor->FindComponentByClass<UMonsterCombatComponent>() : nullptr;
		const bool bSkipDead = Monster && Monster->IsDead();
		if (bSkipComp || bSkipTransient || bSkipDead)
		{
			if (HitComp) Query.AddIgnoredComponent(HitComp);
			if (HitActor && (bSkipTransient || bSkipDead)) Query.AddIgnoredActor(HitActor);
			continue;
		}
		Hit = StepHit;
		bHit = true;
		break;
	}

	if (!bHit)
	{
		SetActorLocation(CurPos + Step, false, nullptr, ETeleportType::TeleportPhysics);
		if (FMath::Abs(SpinDegPerSec) > 5.f)
		{
			const FQuat SpinDelta(SpinAxis, FMath::DegreesToRadians(SpinDegPerSec * DeltaSeconds));
			SetActorRotation((SpinDelta * GetActorQuat()).Rotator());
		}
		return;
	}

    FVector Bank;
    if(IsValid(Thrower.Get())&&ShadowPlate::Intercept(Hit,Thrower.Get(),Velocity,0.f,ShadowPlate::EKind::Bounce,float(Velocity.Size()),&Bank))
    {
        // The original grenade retains its timer, ownership and eventual area payload.
        SetActorLocation(Hit.Location+Bank*2.,false,nullptr,ETeleportType::TeleportPhysics);
        Velocity=Bank*FMath::Max(340.,Velocity.Size()*.78);
        return;
    }
	const FVector N = Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector SafeLoc = Hit.Location + N * 0.45f;
	SetActorLocation(SafeLoc, false, nullptr, ETeleportType::TeleportPhysics);

	if (N.Z >= 0.55f)
	{
		LastFloorNormal = N;
	}

	// M-440 Incendiary detonates IMMEDIATELY on hard-surface / solid impact (zero bounce!)
	if (GetThrowableKind() == EThrowableKind::Incendiary)
	{
		ServerDetonate(Hit.ImpactPoint + N * 4.f, N);
		return;
	}

	const float ImpactSpeed = FMath::Max(0.f, -FVector::DotProduct(Velocity, N));
	const bool bHitPawn = Hit.GetActor() && Hit.GetActor()->IsA<APawn>();
	const float Restitution = bHitPawn ? 0.25f : (N.Z >= 0.65f ? 0.36f : 0.48f);
	const float Friction = (N.Z >= 0.65f) ? 0.64f : 0.80f;

	const FVector Vn = N * FVector::DotProduct(Velocity, N);
	const FVector Vt = Velocity - Vn;
	Velocity = Vt * Friction - Vn * Restitution;

	if (ImpactSpeed > 115.f && BounceCount < 250)
	{
		LastBouncePoint = Hit.ImpactPoint;
		LastBounceSpeed = ImpactSpeed;
		++BounceCount;
		OnRep_BounceCount();
		ForceNetUpdate();
		UAISense_Hearing::ReportNoiseEvent(this, Hit.ImpactPoint, 0.45f, Thrower.Get(), 850.f, TEXT("GrenadeBounce"));
	}

	SpinDegPerSec = FMath::Clamp(Vt.Size() * 1.65f, 0.f, 720.f);
	if (!Vt.IsNearlyZero(10.f))
	{
		SpinAxis = FVector::CrossProduct(N, Vt.GetSafeNormal()).GetSafeNormal(UE_SMALL_NUMBER, SpinAxis);
	}

	if (N.Z >= 0.65f && Velocity.SizeSquared() < FMath::Square(42.f))
	{
		Velocity = FVector::ZeroVector;
		SpinDegPerSec = 0.f;
		bAtRest = true;
		SetActorLocation(Hit.ImpactPoint + N * 4.2f, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

void AXM108FragProjectile::ServerDetonate(const FVector& InDetonatePoint, const FVector& InNormal)
{
	if (!HasAuthority() || bDetonated != 0) return;

	const EThrowableKind Kind = GetThrowableKind();
	const bool bIncendiary = (Kind == EThrowableKind::Incendiary);
	const bool bStun = (Kind == EThrowableKind::Stun);

	// Resolve exact ignition flash point + hard-surface ground projection for Incendiary fire sea!
	FVector FinalIgnition = InDetonatePoint;
	FVector FinalPoint = InDetonatePoint;
	FVector FinalNormal = InNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	bool bGroundedSurface = true;

	auto TraceSolidSurface = [&](UWorld* W, const FVector& Start, const FVector& End, FHitResult& OutHit) -> bool
	{
		if (!W) return false;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(XM108DetonateFloor), false, this);
		if (Thrower) Q.AddIgnoredActor(Thrower);
		for (int32 Pass = 0; Pass < 8; ++Pass)
		{
			FHitResult H;
			if (!W->LineTraceSingleByChannel(H, Start, End, ECC_Visibility, Q)) return false;
			const AActor* HA = H.GetActor();
			const UPrimitiveComponent* HC = H.GetComponent();
			const bool bSkip = (HC && HC->bOnlyOwnerSee)
				|| (HA && (HA->IsA<APawn>() || HA->IsA<AXM108FragProjectile>() || HA->IsA<AXM108DetachedPart>()));
			if (bSkip)
			{
				if (HC) Q.AddIgnoredComponent(HC);
				if (HA) Q.AddIgnoredActor(HA);
				continue;
			}
			OutHit = H;
			return true;
		}
		return false;
	};

	if (UWorld* World = GetWorld())
	{
		if (bIncendiary)
		{
			// 1) If we hit a vertical wall / ceiling / monster, push probe 26cm clear of the wall so fire spills down onto the floor cleanly!
			FVector ProbeOrigin = InDetonatePoint;
			if (FinalNormal.Z < 0.50f)
			{
				const FVector HorizOut = FinalNormal.GetSafeNormal2D();
				if (!HorizOut.IsNearlyZero())
				{
					FHitResult ClearHit;
					if (!TraceSolidSurface(World, InDetonatePoint, InDetonatePoint + HorizOut * 28.f, ClearHit))
					{
						ProbeOrigin = InDetonatePoint + HorizOut * 26.f;
					}
					else
					{
						ProbeOrigin = ClearHit.ImpactPoint + ClearHit.ImpactNormal * 6.f;
					}
				}
				FinalIgnition = ProbeOrigin;
			}

			// 2) Trace straight down up to 900cm (9m) to anchor molten thermite fire onto the hard floor below
			//    (fixes hand-overcook / wall-hit / airburst floating mid-air!).
			FHitResult GroundHit;
			if (TraceSolidSurface(World, ProbeOrigin + FVector(0.f, 0.f, 36.f), ProbeOrigin - FVector(0.f, 0.f, 900.f), GroundHit)
				&& GroundHit.ImpactNormal.Z >= 0.45f)
			{
				FinalNormal = GroundHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
				FinalPoint = GroundHit.ImpactPoint + FinalNormal * 2.f;
				bGroundedSurface = true;
			}
			else
			{
				// True bottomless void (>9m drop with no floor): play aerial flash burst only, NEVER spawn a floating fire pool!
				bGroundedSurface = false;
				FinalPoint = FinalIgnition;
				FinalNormal = FVector::UpVector;
			}
		}
		else
		{
			FHitResult GroundHit;
			FCollisionQueryParams Query(SCENE_QUERY_STAT(XM108DetonateFloor), false, this);
			if (World->LineTraceSingleByChannel(
				GroundHit, InDetonatePoint + FVector(0.f, 0.f, 24.f), InDetonatePoint - FVector(0.f, 0.f, 52.f), ECC_WorldStatic, Query))
			{
				FinalNormal = GroundHit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
				if (FVector::DistSquared(GroundHit.ImpactPoint, InDetonatePoint) <= FMath::Square(26.f))
				{
					FinalPoint = GroundHit.ImpactPoint + FinalNormal * 4.f;
				}
			}
		}
	}

	const UWorld* World = GetWorld();
	DetonatedAtServerTime = (World && World->GetGameState()) ? World->GetGameState()->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	IgnitionPoint = FinalIgnition;
	DetonatePoint = FinalPoint;
	DetonateNormal = FinalNormal;
	bHasGroundedFireZone = bGroundedSurface ? 1 : 0;
	bDetonated = 1;

	if (GrenadeMesh) GrenadeMesh->SetVisibility(false);
	SetActorLocation(FinalPoint, false, nullptr, ETeleportType::TeleportPhysics);

	if (bIncendiary)
	{
		// M-440 Thermite: break glass, alert AI, initial burst at IgnitionPoint, then sustain 7.0s grounded fire zone on hard floor!
		if (UWorld* W = GetWorld())
		{
			UWardBreakableGlass::BreakInRadius(W, FinalIgnition, BlastRadiusCm * 0.85f, Thrower.Get());
			UAISense_Hearing::ReportNoiseEvent(this, FinalIgnition, 0.90f, Thrower.Get(), 2200.f, TEXT("IncendiaryIgnite"));
		}
		BurnElapsed = 0.f;
		BurnTickAccum = 0.f;
		ApplyAuthoritativeIncendiaryPulse(FinalIgnition, FVector::UpVector, true);

		PresentDetonationLocal();
		ForceNetUpdate();
		if (bHasGroundedFireZone != 0)
		{
			SetActorTickEnabled(true);
			SetLifeSpan(BurnDurationSeconds + 1.25f);
		}
		else
		{
			SetActorTickEnabled(false);
			SetLifeSpan(1.0f);
		}
	}
	else if (bStun)
	{
		// M-84X Stun Grenade: shatter glass, 180 dB acoustic alert, authoritative 3.0s stun (+1.0s = 4.0s vs Humanoid monsters)!
		if (UWorld* W = GetWorld())
		{
			UWardBreakableGlass::BreakInRadius(W, FinalPoint, BlastRadiusCm, Thrower.Get());
			UAISense_Hearing::ReportNoiseEvent(this, FinalPoint, 1.0f, Thrower.Get(), 3200.f, TEXT("StunBlast"));
		}
		ApplyAuthoritativeStunBlast(FinalPoint);

		PresentDetonationLocal();
		ForceNetUpdate();
		SetActorTickEnabled(false);
		SetLifeSpan(0.85f);
	}
	else
	{
		// XM-108 Frag: glass break, crater carve, AI hearing, radial Magic Damage + knockback!
		if (UWorld* W = GetWorld())
		{
			UWardBreakableGlass::BreakInRadius(W, FinalPoint, BlastRadiusCm, Thrower.Get());
			TerrainDestruction::CarveCrater(this, FinalPoint, FinalNormal, BlastRadiusCm * 0.65f);
			UAISense_Hearing::ReportNoiseEvent(this, FinalPoint, 1.0f, Thrower.Get(), 2800.f, TEXT("GrenadeBlast"));
		}
		ApplyAuthoritativeBlastDamage(FinalPoint);

		PresentDetonationLocal();
		ForceNetUpdate();
		SetActorTickEnabled(false);
		SetLifeSpan(0.85f);
	}
}

void AXM108FragProjectile::ApplyAuthoritativeBlastDamage(const FVector& Origin)
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority()) return;

	APawn* ShooterPawn = Thrower.Get();
	AController* InstigatorCtrl = ShooterPawn ? ShooterPawn->GetController() : nullptr;

	UColdSteelStatusModel* AuthorityModel = ShooterPawn ? ColdSteelAuthority::ForPawn(ShooterPawn) : nullptr;
	TOptional<ColdSteelAuthority::FScope> AuthorityScope;
	if (AuthorityModel) AuthorityScope.Emplace(AuthorityModel);

	// 1) Damage overlapping IceWalls cleanly
	{
		TArray<FOverlapResult> WallOverlaps;
		FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(XM108BlastIceWalls), false, this);
		FCollisionObjectQueryParams WallObj;
		WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
		TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
		if (World->OverlapMultiByObjectType(WallOverlaps, Origin, FQuat::Identity, WallObj, FCollisionShape::MakeSphere(BlastRadiusCm), WallQuery))
		{
			for (const FOverlapResult& Ov : WallOverlaps)
			{
				if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
				{
					HitWalls.Add(Wall);
					UGameplayStatics::ApplyDamage(Wall, CenterDamage * 1.4f, InstigatorCtrl, this, UXM108FragMagicDamage::StaticClass());
				}
			}
		}
	}

	// 2) Gather all overlapping Pawns within BlastRadiusCm
	TArray<FOverlapResult> PawnOverlaps;
	FCollisionQueryParams BlastQuery(SCENE_QUERY_STAT(XM108BlastTargets), false, this);
	World->OverlapMultiByObjectType(
		PawnOverlaps, Origin, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
		FCollisionShape::MakeSphere(BlastRadiusCm), BlastQuery);

	TSet<AActor*> Candidates;
	for (const FOverlapResult& Ov : PawnOverlaps)
	{
		if (AActor* A = Ov.GetActor(); IsValid(A))
		{
			Candidates.Add(A);
		}
	}
	for (AActor* A : Candidates)
	{
		BlastQuery.AddIgnoredActor(A);
	}

	for (AActor* Target : Candidates)
	{
		if (!IsValid(Target)) continue;

		// A) Hostile Monsters (zero friendly-fire on village defenders / teammates!)
		if (auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>())
		{
			if (Combat->IsDead()) continue;
			if (ShooterPawn && RangedAttackQuery::IsFriendlyUnit(ShooterPawn, Target)) continue;

			float Dist = 0.f;
			if (!MagicOcclusion::BlastExposure(World, ShooterPawn, Target, Origin, BlastRadiusCm, BlastQuery, Dist))
				continue;

			const float Norm = FMath::Clamp(Dist / FMath::Max(1.f, BlastRadiusCm), 0.f, 1.f);
			const float Falloff = FMath::Lerp(1.f, EdgeDamageScale, Norm);
			const float Dmg = FMath::FloorToFloat(CenterDamage * Falloff);

			const MonsterToughness::FScopedForm ImpactForm(EMonsterAttackForm::Impact);
			const float Applied = UGameplayStatics::ApplyDamage(
				Target, Dmg, InstigatorCtrl, ShooterPawn ? static_cast<AActor*>(ShooterPawn) : static_cast<AActor*>(this), UXM108FragMagicDamage::StaticClass());

			if (Applied > 0.f)
			{
				if (ShooterPawn)
				{
					ColdSteelSpellFeedback::NotifyHit(ShooterPawn, Target, Applied, *Combat, false, true, EStaffSpellElement::Generic);
				}

				const float KbFalloff = FMath::Lerp(1.f, ThrowableAssets::DefaultKnockbackEdgeScale, Norm);
				FVector PushDir = (Target->GetActorLocation() - Origin).GetSafeNormal2D();
				if (PushDir.IsNearlyZero())
				{
					PushDir = -Target->GetActorForwardVector().GetSafeNormal2D();
				}
				if (auto* Char = Cast<ACharacter>(Target))
				{
					if (!Combat->IsDead() && !PushDir.IsNearlyZero())
					{
						Char->LaunchCharacter(
							PushDir * (ThrowableAssets::DefaultMonsterKnockbackSpeed * KbFalloff)
							+ FVector(0.f, 0.f, ThrowableAssets::DefaultMonsterKnockbackLift * KbFalloff),
							false, true);
					}
					else if (Combat->IsDead())
					{
						if (USkeletalMeshComponent* Skel = Char->GetMesh(); Skel && Skel->IsSimulatingPhysics())
						{
							Skel->AddRadialImpulse(Origin, BlastRadiusCm * 1.15f, ThrowableAssets::DefaultRagdollImpulse * Falloff, ERadialImpulseFalloff::RIF_Linear, true);
						}
					}
				}
			}
			continue;
		}

		// B) Magic blast damage + shockwave knockback for ALL players inside blast radius
		if (auto* PlayerChar = Cast<AFPSGAMECharacter>(Target))
		{
			const auto* PlayerHealth = PlayerChar->FindComponentByClass<UFPSCombatHealthComponent>();
			if (!PlayerHealth || PlayerHealth->IsDead() || PlayerHealth->IsDialogueInvulnerable()) continue;

			FVector Closest = PlayerChar->GetActorLocation();
			if (const auto* RootPrim = Cast<UPrimitiveComponent>(PlayerChar->GetRootComponent()))
				RootPrim->GetClosestPointOnCollision(Origin, Closest);
			const float PlayerDist = FVector::Dist(Origin, Closest);
			if (PlayerDist > BlastRadiusCm) continue;

			const FVector TraceFrom = Origin + LastFloorNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector) * 10.f;
			if (!MagicOcclusion::HasExposure(World, PlayerChar, TraceFrom, BlastQuery)) continue;

			const float Norm = FMath::Clamp(PlayerDist / FMath::Max(1.f, BlastRadiusCm), 0.f, 1.f);
			const float DmgFalloff = FMath::Lerp(1.f, EdgeDamageScale, Norm);
			const float PlayerCenterDmg = ThrowableAssets::ComputePlayerMagicCenterDamage(CenterDamage);
			const float PlayerDmg = FMath::FloorToFloat(PlayerCenterDmg * DmgFalloff);
			if (PlayerDmg >= 1.f)
			{
				UGameplayStatics::ApplyDamage(PlayerChar, PlayerDmg, InstigatorCtrl, this, UXM108FragMagicDamage::StaticClass());
			}

			if (!PlayerHealth->IsDead() && !PlayerChar->IsDodging() && !UHorseRiderComponent::MountOf(PlayerChar))
			{
				const float KbFalloff = FMath::Lerp(1.f, ThrowableAssets::DefaultKnockbackEdgeScale, Norm);
				FVector PushDir = (PlayerChar->GetActorLocation() - Origin).GetSafeNormal2D();
				if (PushDir.IsNearlyZero())
				{
					PushDir = -PlayerChar->GetActorForwardVector().GetSafeNormal2D();
				}
				if (!PushDir.IsNearlyZero())
				{
					const FVector LaunchVel =
						PushDir * (ThrowableAssets::DefaultPlayerKnockbackSpeed * KbFalloff)
						+ FVector(0.f, 0.f, ThrowableAssets::DefaultPlayerKnockbackLift * KbFalloff);
					PlayerChar->LaunchCharacter(LaunchVel, false, true);
				}
			}
		}
	}
}

void AXM108FragProjectile::ApplyAuthoritativeIncendiaryPulse(const FVector& Origin, const FVector& Normal, bool bInitialBurst)
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority()) return;

	APawn* ShooterPawn = Thrower.Get();
	AController* InstigatorCtrl = ShooterPawn ? ShooterPawn->GetController() : nullptr;

	UColdSteelStatusModel* AuthorityModel = ShooterPawn ? ColdSteelAuthority::ForPawn(ShooterPawn) : nullptr;
	TOptional<ColdSteelAuthority::FScope> AuthorityScope;
	if (AuthorityModel) AuthorityScope.Emplace(AuthorityModel);

	const float BasePulseDmg = bInitialBurst ? CenterDamage : BurnTickDamage;
	const FVector SafeNormal = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

	// 1) Superheated Thermite melts overlapping IceWalls rapidly (2.5x fire bonus!)
	{
		TArray<FOverlapResult> WallOverlaps;
		FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(M440ThermiteIceWalls), false, this);
		FCollisionObjectQueryParams WallObj;
		WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
		TSet<TWeakObjectPtr<AFPSIceWall>> HitWalls;
		if (World->OverlapMultiByObjectType(WallOverlaps, Origin, FQuat::Identity, WallObj, FCollisionShape::MakeSphere(BlastRadiusCm), WallQuery))
		{
			for (const FOverlapResult& Ov : WallOverlaps)
			{
				if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
				{
					HitWalls.Add(Wall);
					UGameplayStatics::ApplyDamage(
						Wall,
						BasePulseDmg * ThrowableAssets::IncendiaryIceWallMultiplier,
						InstigatorCtrl,
						this,
						UM440ThermiteMagicDamage::StaticClass());
				}
			}
		}
	}

	// 2) Gather overlapping Pawns within horizontal fire-sea radius (with vertical flame band check!)
	TArray<FOverlapResult> PawnOverlaps;
	FCollisionQueryParams FireQuery(SCENE_QUERY_STAT(M440ThermiteTargets), false, this);
	World->OverlapMultiByObjectType(
		PawnOverlaps, Origin, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
		FCollisionShape::MakeSphere(BlastRadiusCm + 60.f), FireQuery);

	TSet<AActor*> Candidates;
	for (const FOverlapResult& Ov : PawnOverlaps)
	{
		if (AActor* A = Ov.GetActor(); IsValid(A))
		{
			Candidates.Add(A);
		}
	}
	for (AActor* A : Candidates)
	{
		FireQuery.AddIgnoredActor(A);
	}

	const FVector TraceFrom = Origin + SafeNormal * 18.f;

	for (AActor* Target : Candidates)
	{
		if (!IsValid(Target)) continue;

		// Check ground-hugging fire-sea height band so floors/ceilings above or deep below are never burned!
		FVector Closest = Target->GetActorLocation();
		if (const auto* RootPrim = Cast<UPrimitiveComponent>(Target->GetRootComponent()))
		{
			RootPrim->GetClosestPointOnCollision(Origin, Closest);
		}
		const FVector Delta = Closest - Origin;
		const float Height = FVector::DotProduct(Delta, SafeNormal);
		if (Height < -85.f || Height > 185.f) continue;

		const float PlanarDist = (Delta - SafeNormal * Height).Size();
		if (PlanarDist > BlastRadiusCm) continue;

		const float Norm = FMath::Clamp(PlanarDist / FMath::Max(1.f, BlastRadiusCm), 0.f, 1.f);
		const float Falloff = FMath::Lerp(1.f, EdgeDamageScale, Norm);

		// A) Hostile Monsters (zero friendly fire on village defenders / teammates!)
		if (auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>())
		{
			if (Combat->IsDead()) continue;
			if (ShooterPawn && RangedAttackQuery::IsFriendlyUnit(ShooterPawn, Target)) continue;
			if (!MagicOcclusion::HasExposure(World, Target, TraceFrom, FireQuery)) continue;

			const float Dmg = FMath::FloorToFloat(FMath::Max(1.f, BasePulseDmg * Falloff));
			const float Applied = UGameplayStatics::ApplyDamage(
				Target,
				Dmg,
				InstigatorCtrl,
				ShooterPawn ? static_cast<AActor*>(ShooterPawn) : static_cast<AActor*>(this),
				UM440ThermiteMagicDamage::StaticClass());

			if (Applied > 0.f && ShooterPawn)
			{
				ColdSteelSpellFeedback::NotifyHit(ShooterPawn, Target, Applied, *Combat, false, true, EStaffSpellElement::Fire);
			}
			continue;
		}

		// B) Player fire hazard (38% Magic Damage, mitigated by Mdef; dodge i-frames safely roll through flames!)
		if (auto* PlayerChar = Cast<AFPSGAMECharacter>(Target))
		{
			const auto* PlayerHealth = PlayerChar->FindComponentByClass<UFPSCombatHealthComponent>();
			if (!PlayerHealth || PlayerHealth->IsDead() || PlayerHealth->IsDialogueInvulnerable()) continue;
			if (!bInitialBurst && PlayerChar->IsDodging()) continue;
			if (!MagicOcclusion::HasExposure(World, PlayerChar, TraceFrom, FireQuery)) continue;

			const float PlayerPulse = ThrowableAssets::ComputeIncendiaryPlayerDamage(BasePulseDmg);
			const float PlayerDmg = FMath::FloorToFloat(FMath::Max(1.f, PlayerPulse * Falloff));
			if (PlayerDmg >= 1.f)
			{
				UGameplayStatics::ApplyDamage(
					PlayerChar, PlayerDmg, InstigatorCtrl, this, UM440ThermiteMagicDamage::StaticClass());
			}
		}
	}
}

void AXM108FragProjectile::ApplyAuthoritativeStunBlast(const FVector& Origin)
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority()) return;

	APawn* ShooterPawn = Thrower.Get();
	UColdSteelStatusModel* AuthorityModel = ShooterPawn ? ColdSteelAuthority::ForPawn(ShooterPawn) : nullptr;
	TOptional<ColdSteelAuthority::FScope> AuthorityScope;
	if (AuthorityModel) AuthorityScope.Emplace(AuthorityModel);

	// Gather all overlapping Pawns within BlastRadiusCm
	TArray<FOverlapResult> PawnOverlaps;
	FCollisionQueryParams StunQuery(SCENE_QUERY_STAT(M84XStunTargets), false, this);
	World->OverlapMultiByObjectType(
		PawnOverlaps, Origin, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
		FCollisionShape::MakeSphere(BlastRadiusCm), StunQuery);

	TSet<AActor*> Candidates;
	for (const FOverlapResult& Ov : PawnOverlaps)
	{
		if (AActor* A = Ov.GetActor(); IsValid(A))
		{
			Candidates.Add(A);
		}
	}
	for (AActor* A : Candidates)
	{
		StunQuery.AddIgnoredActor(A);
	}

	const FVector TraceFrom = Origin + LastFloorNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector) * 14.f;

	for (AActor* Target : Candidates)
	{
		if (!IsValid(Target)) continue;

		// A) Hostile Monsters (zero friendly-fire on village defenders / teammates!)
		//    Base 3.0s stun; +1.0s (4.0s total) if the monster carries the Humanoid (类人) trait!
		if (auto* Combat = Target->FindComponentByClass<UMonsterCombatComponent>())
		{
			if (Combat->IsDead()) continue;
			if (ShooterPawn && RangedAttackQuery::IsFriendlyUnit(ShooterPawn, Target)) continue;

			float Dist = 0.f;
			if (!MagicOcclusion::BlastExposure(World, ShooterPawn, Target, Origin, BlastRadiusCm, StunQuery, Dist))
				continue;

			const bool bHumanoid = MonsterTraits::HasTrait(Target, EMonsterTrait::Humanoid);
			const float StunSec = ThrowableAssets::StunBaseSeconds
				+ (bHumanoid ? ThrowableAssets::StunHumanoidBonusSeconds : 0.f);
			if (auto* Status = UCombatStatusFormula::GetOrAdd(Target))
			{
				Status->AddStun(StunSec);
			}
			continue;
		}

		// B) Players caught in unobstructed line-of-sight inside blast radius (3.0s stun; respects dodge i-frames & stunResist!)
		if (auto* PlayerChar = Cast<AFPSGAMECharacter>(Target))
		{
			const auto* PlayerHealth = PlayerChar->FindComponentByClass<UFPSCombatHealthComponent>();
			if (!PlayerHealth || PlayerHealth->IsDead() || PlayerHealth->IsDialogueInvulnerable()) continue;
			if (PlayerChar->IsDodging()) continue;

			FVector Closest = PlayerChar->GetActorLocation();
			if (const auto* RootPrim = Cast<UPrimitiveComponent>(PlayerChar->GetRootComponent()))
				RootPrim->GetClosestPointOnCollision(Origin, Closest);
			if (FVector::Dist(Origin, Closest) > BlastRadiusCm) continue;
			if (!MagicOcclusion::HasExposure(World, PlayerChar, TraceFrom, StunQuery)) continue;

			if (auto* Status = UCombatStatusFormula::GetOrAdd(PlayerChar))
			{
				Status->AddStun(ThrowableAssets::StunBaseSeconds);
			}
			continue;
		}

		// C) Any other non-player, non-friendly combatant with UFPSCombatHealthComponent
		if (const auto* Health = Target->FindComponentByClass<UFPSCombatHealthComponent>())
		{
			if (Health->IsDead() || Health->IsDialogueInvulnerable()) continue;
			if (ShooterPawn && RangedAttackQuery::IsFriendlyUnit(ShooterPawn, Target)) continue;

			float Dist = 0.f;
			if (!MagicOcclusion::BlastExposure(World, ShooterPawn, Target, Origin, BlastRadiusCm, StunQuery, Dist))
				continue;

			const bool bHumanoid = MonsterTraits::HasTrait(Target, EMonsterTrait::Humanoid);
			const float StunSec = ThrowableAssets::StunBaseSeconds
				+ (bHumanoid ? ThrowableAssets::StunHumanoidBonusSeconds : 0.f);
			if (auto* Status = UCombatStatusFormula::GetOrAdd(Target))
			{
				Status->AddStun(StunSec);
			}
		}
	}
}

void AXM108FragProjectile::OnRep_BounceCount()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	if (BounceCount == LastPresentedBounceCount) return;
	LastPresentedBounceCount = BounceCount;

	if (auto* BounceSfx = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundBounce))
	{
		const float Vol = FMath::Clamp(LastBounceSpeed / 650.f, 0.25f, 1.0f);
		UGameplayStatics::PlaySoundAtLocation(
			this, BounceSfx, FVector(LastBouncePoint), Vol, FMath::FRandRange(0.90f, 1.12f), 0.f, ThrowableAudio::GetFoleyAttenuation());
	}
}

void AXM108FragProjectile::OnRep_Detonated()
{
	if (bDetonated != 0)
	{
		if (GrenadeMesh) GrenadeMesh->SetVisibility(false);
		if (!HasAuthority()) SetActorTickEnabled(false);
		PresentDetonationLocal();
	}
}

void AXM108FragProjectile::PresentDetonationLocal()
{
	if (bDetonationPresented) return;
	bDetonationPresented = true;

	if (GrenadeMesh) GrenadeMesh->SetVisibility(false);
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

	if (UWorld* World = GetWorld())
	{
		if (auto* Registry = World->GetSubsystem<UExplosiveWarningSubsystem>())
		{
			Registry->UnregisterThreat(this);
		}

		const double Now = World->GetGameState() ? World->GetGameState()->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
		const float Elapsed = (DetonatedAtServerTime > 0.0) ? FMath::Max(0.f, float(Now - DetonatedAtServerTime)) : 0.f;
		const EThrowableKind Kind = GetThrowableKind();
		if (Kind == EThrowableKind::Incendiary)
		{
			const float Dur = BurnDurationSeconds > 0.1f ? BurnDurationSeconds : ThrowableAssets::IncendiaryBurnDuration;
			const FVector IgnPt = FVector(IgnitionPoint).IsNearlyZero() ? FVector(DetonatePoint) : FVector(IgnitionPoint);
			AM440IncendiaryFX::SpawnFireZoneLocal(
				World, FVector(DetonatePoint), FVector(DetonateNormal), IgnPt, BlastRadiusCm, Dur, Elapsed, bHasGroundedFireZone != 0);
		}
		else if (Elapsed <= 0.65f)
		{
			// Skip replaying one-shot flash/bang/shake for late-joining or relevancy-reentering clients!
			if (Kind == EThrowableKind::Stun)
			{
				AM84XStunFX::SpawnStunBlastLocal(World, FVector(DetonatePoint), FVector(DetonateNormal), BlastRadiusCm, this);
			}
			else
			{
				AXM108ExplosionFX::SpawnBlastLocal(World, FVector(DetonatePoint), FVector(DetonateNormal), BlastRadiusCm, this);
			}
		}
	}
}
