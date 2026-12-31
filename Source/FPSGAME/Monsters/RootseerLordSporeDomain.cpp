#include "RootseerSporeDomain.h"
#include "RootseerLordMonster.h"

#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "RootseerLordAnimInstance.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace RootseerSporeAssets
{
constexpr TCHAR DomainFieldMatPath[]   = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SporeDomainField.M_RootseerLord_SporeDomainField");
constexpr TCHAR DomainCurtainMatPath[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SporeDomainCurtain.M_RootseerLord_SporeDomainCurtain");
constexpr TCHAR DomainPlumeMatPath[]   = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SporeDomainPlume.M_RootseerLord_SporeDomainPlume");
constexpr TCHAR SporeDustMoteMatPath[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SporeDustMote.M_RootseerLord_SporeDustMote");
constexpr TCHAR RuptureRingMatPath[]   = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RuptureFX.M_RootseerLord_RuptureFX");

constexpr TCHAR ImpactRingMeshPath[]   = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_ImpactRing.SM_RootseerLord_ImpactRing");
constexpr TCHAR SporePlumeMeshPath[]   = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_SporePlume.SM_RootseerLord_SporePlume");
constexpr TCHAR PlaneMeshPath[]        = TEXT("/Engine/BasicShapes/Plane.Plane");
constexpr TCHAR CylinderMeshPath[]     = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
constexpr TCHAR SphereMeshPath[]       = TEXT("/Engine/BasicShapes/Sphere.Sphere");

constexpr TCHAR SporeBurstSndPath[]    = TEXT("/Game/Audio/DungeonSpawn20261213/S_DungeonMonsterSpawn.S_DungeonMonsterSpawn");
constexpr TCHAR SporeDroneSndPath[]    = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserLoop.SW_MCO_LaserLoop");
constexpr TCHAR SporeTailSndPath[]     = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail");
constexpr TCHAR SporeWoodCreakPath[]   = TEXT("/Game/Audio/FreeFootsteps/S_wood01.S_wood01");

constexpr int32 DomainPlumeCount       = 36;
constexpr int32 DomainMoteCount        = 280;
constexpr int32 CastShedMoteCount      = 144;
constexpr float VerticalDownTolerance  = 380.f;
constexpr float VerticalUpTolerance    = 720.f;
constexpr float BurstRevealSeconds     = 0.85f;

static const TCHAR* ShakeShedBones[11] = {
	TEXT("branch_l_outer_02"),
	TEXT("branch_l_upper_02"),
	TEXT("branch_center_02"),
	TEXT("branch_r_upper_02"),
	TEXT("branch_r_outer_02"),
	TEXT("root_front_l_02"),
	TEXT("root_side_l_02"),
	TEXT("root_back_l_02"),
	TEXT("root_front_r_02"),
	TEXT("root_side_r_02"),
	TEXT("root_back_r_02"),
};

static const FVector FallbackShedOffsets[11] = {
	FVector(-12.f, -124.f, 208.f),
	FVector(-20.f,  -48.f, 232.f),
	FVector( 16.f,    0.f, 236.f),
	FVector( 18.f,   48.f, 232.f),
	FVector(-14.f,  124.f, 208.f),
	FVector( 38.f,  -54.f, -72.f),
	FVector(  0.f,  -78.f, -80.f),
	FVector(-42.f,  -48.f, -74.f),
	FVector( 38.f,   54.f, -72.f),
	FVector(  0.f,   78.f, -80.f),
	FVector(-42.f,   48.f, -74.f),
};

static void ConfigureDomainVfxMesh(UStaticMeshComponent* Comp, int32 SortPriority, float CullDist = 11000.f)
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
} // namespace RootseerSporeAssets

// ============================================================================
// ARootseerSporeDomainActor — Replicated Persistent 30 m x 10 s Spore Domain
// ============================================================================

ARootseerSporeDomainActor::ARootseerSporeDomainActor()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	bAlwaysRelevant = false;
	bNetUseOwnerRelevancy = false;
	SetNetCullDistanceSquared(FMath::Square(9500.f));
	SetActorEnableCollision(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	FieldDiscMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FieldDiscMesh"));
	FieldDiscMesh->SetupAttachment(Root);
	RootseerSporeAssets::ConfigureDomainVfxMesh(FieldDiscMesh, 1);

	PerimeterCurtainMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PerimeterCurtainMesh"));
	PerimeterCurtainMesh->SetupAttachment(Root);
	RootseerSporeAssets::ConfigureDomainVfxMesh(PerimeterCurtainMesh, 2);

	BurstRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BurstRingMesh"));
	BurstRingMesh->SetupAttachment(Root);
	RootseerSporeAssets::ConfigureDomainVfxMesh(BurstRingMesh, 3);

	DomainPlumesISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DomainPlumesISM"));
	DomainPlumesISM->SetupAttachment(Root);
	RootseerSporeAssets::ConfigureDomainVfxMesh(DomainPlumesISM, 4);

	DomainMotesISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DomainMotesISM"));
	DomainMotesISM->SetupAttachment(Root);
	RootseerSporeAssets::ConfigureDomainVfxMesh(DomainMotesISM, 5);

	// Soft ue5-lighting-workflow compliant violet ambient center glow (Unitless, non-inverse-sq, k=6.8, shadow-free)
	DomainGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("DomainGlowLight"));
	DomainGlowLight->SetupAttachment(Root);
	DomainGlowLight->SetMobility(EComponentMobility::Movable);
	DomainGlowLight->SetUseInverseSquaredFalloff(false);
	DomainGlowLight->SetIntensityUnits(ELightUnits::Unitless);
	DomainGlowLight->SetLightFalloffExponent(6.8f);
	DomainGlowLight->SetCastShadows(false);
	DomainGlowLight->SetCastVolumetricShadow(false);
	DomainGlowLight->SetVolumetricScatteringIntensity(0.f);
	DomainGlowLight->SetLightColor(FLinearColor(0.68f, 0.18f, 1.0f));
	DomainGlowLight->SetIntensity(0.f);
	DomainGlowLight->SetAttenuationRadius(920.f);
	DomainGlowLight->SetSourceRadius(65.f);
	DomainGlowLight->SetSoftSourceRadius(120.f);
	DomainGlowLight->SetSpecularScale(0.24f);
	DomainGlowLight->SetInverseExposureBlend(0.72f);
	DomainGlowLight->MaxDrawDistance = 7500.f;
	DomainGlowLight->MaxDistanceFadeRange = 1200.f;
	DomainGlowLight->SetVisibility(false);
}

void ARootseerSporeDomainActor::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals) return;
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::DomainFieldMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::DomainCurtainMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::DomainPlumeMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::SporeDustMoteMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::RuptureRingMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::ImpactRingMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::SporePlumeMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::SporeBurstSndPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::SporeDroneSndPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::SporeTailSndPath));
	Out.AddUnique(FSoftObjectPath(RootseerSporeAssets::SporeWoodCreakPath));
}

void ARootseerSporeDomainActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARootseerSporeDomainActor, DomainOrigin);
	DOREPLIFETIME(ARootseerSporeDomainActor, DomainRadius);
	DOREPLIFETIME(ARootseerSporeDomainActor, DomainDuration);
	DOREPLIFETIME(ARootseerSporeDomainActor, TickInterval);
	DOREPLIFETIME(ARootseerSporeDomainActor, StartServerTime);
	DOREPLIFETIME(ARootseerSporeDomainActor, bDomainActive);
}

double ARootseerSporeDomainActor::GetServerClockSeconds() const
{
	const UWorld* W = GetWorld();
	if (!W) return 0.0;
	const AGameStateBase* GS = W->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
}

void ARootseerSporeDomainActor::BeginPlay()
{
	Super::BeginPlay();

	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (DomainGlowLight)
		{
			DomainGlowLight->SetIntensity(0.f);
			DomainGlowLight->SetVisibility(false);
		}
		return;
	}

	InitVisualsAndAudioLocal();
	if (bDomainActive)
	{
		const float Age = FMath::Max(0.f, float(GetServerClockSeconds() - StartServerTime));
		UpdateVisualsAtAgeLocal(Age);
	}
}

void ARootseerSporeDomainActor::EndPlay(const EEndPlayReason::Type Reason)
{
	StopDomainAudioLocal(false);
	Super::EndPlay(Reason);
}

void ARootseerSporeDomainActor::InitializeDomainServer(
	AActor* InSourceMonster,
	AController* InSourceController,
	const FVector& InFloorOrigin,
	float InRadiusCm,
	float InDurationSec,
	float InTickIntervalSec,
	float InMagicDamagePerSec,
	float InSanLossPercentPerSec,
	float InDrunkStacksPerSec)
{
	if (!HasAuthority()) return;

	SourceMonster = InSourceMonster;
	SourceController = InSourceController;
	DomainOrigin = InFloorOrigin;
	DomainRadius = FMath::Clamp(InRadiusCm, 300.f, 6000.f);
	DomainDuration = FMath::Clamp(InDurationSec, 1.f, 30.f);
	TickInterval = FMath::Clamp(InTickIntervalSec, 0.2f, 5.f);
	MagicDamagePerSec = FMath::Max(0.f, InMagicDamagePerSec);
	SanityLossPercentPerSec = FMath::Clamp(InSanLossPercentPerSec, 0.f, 100.f);
	DrunkStacksPerSec = FMath::Clamp(InDrunkStacksPerSec, 0.f, 50.f);
	StartServerTime = GetServerClockSeconds();
	TicksEmitted = 0;
	bDomainActive = true;

	SetActorLocation(InFloorOrigin);
	SetLifeSpan(DomainDuration + 0.65f);
	ForceNetUpdate();

	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		InitVisualsAndAudioLocal();
		UpdateVisualsAtAgeLocal(0.f);
	}
}

void ARootseerSporeDomainActor::OnRep_DomainConfig()
{
	SetActorLocation(FVector(DomainOrigin));
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

	InitVisualsAndAudioLocal();
	if (bDomainActive)
	{
		const float Age = FMath::Max(0.f, float(GetServerClockSeconds() - StartServerTime));
		UpdateVisualsAtAgeLocal(Age);
	}
	else
	{
		UpdateVisualsAtAgeLocal(DomainDuration + 1.f);
		StopDomainAudioLocal(true);
	}
}

void ARootseerSporeDomainActor::ApplyDomainPulseServer()
{
	if (!HasAuthority() || !bDomainActive) return;

	UWorld* World = GetWorld();
	if (!World) return;

	const FVector Origin = FVector(DomainOrigin);
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, Origin, DomainRadius + 450.f, Opponents);

	AActor* CauserActor = SourceMonster.IsValid() ? SourceMonster.Get() : this;
	AController* InstCtrl = SourceController.IsValid() ? SourceController.Get() : nullptr;

	for (APawn* Victim : Opponents)
	{
		if (!MonsterTargeting::IsLivingOpponent(Victim)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		if (!Body) continue;

		const FVector BodyPos = Body->GetActorLocation();
		const float BodyRadius = Body->GetSimpleCollisionRadius();
		const float DistSq2D = float(FVector::DistSquared2D(Origin, BodyPos));
		if (DistSq2D > FMath::Square(DomainRadius + BodyRadius))
		{
			continue;
		}
		const float Dz = float(BodyPos.Z - Origin.Z);
		if (Dz < -RootseerSporeAssets::VerticalDownTolerance || Dz > RootseerSporeAssets::VerticalUpTolerance)
		{
			continue;
		}

		// Respect player dodge i-frames & temporary spawn invulnerability (consistent with M10PoisonGas)
		UFPSCombatHealthComponent* HealthComp = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		if (HealthComp && (HealthComp->IsDead() || HealthComp->IsInvulnerable()))
		{
			continue;
		}

		// 1) Pure unguardable airborne spore Magic Damage (mitigated by MagicDefense & MagicVulnerability)
		if (MagicDamagePerSec > 0.f)
		{
			const FVector AwayDir = (BodyPos - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
			FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), BodyPos, -AwayDir);
			Hit.TraceStart = Origin + FVector(0.f, 0.f, 100.f);
			Hit.TraceEnd = BodyPos;
			Hit.bBlockingHit = true;

			UGameplayStatics::ApplyPointDamage(
				Victim,
				MagicDamagePerSec,
				AwayDir,
				Hit,
				InstCtrl,
				CauserActor,
				UStatusMagicDamage::StaticClass());
		}

		// 2) If still living player, drain -2% Max SAN & stack +1 layer of Drunk (Intoxication)
		if (HealthComp && HealthComp->IsDead())
		{
			continue;
		}
		if (UFPSSurvivalComponent* Survival = Victim->FindComponentByClass<UFPSSurvivalComponent>())
		{
			const float MaxSan = FMath::Max(1.f, Survival->GetState().MaxSanity);
			const float SanLoss = MaxSan * (SanityLossPercentPerSec * 0.01f);
			if (SanLoss > 0.f)
			{
				Survival->ApplySanityDamage(SanLoss, 1.f);
			}
			if (DrunkStacksPerSec > 0.f)
			{
				Survival->AddIntoxication(DrunkStacksPerSec);
			}
		}
	}
}

void ARootseerSporeDomainActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bDomainActive) return;

	const double Now = GetServerClockSeconds();
	const float Age = FMath::Max(0.f, float(Now - StartServerTime));

	if (HasAuthority())
	{
		// Exact 10 authoritative ticks across 10.0 s: t = 0.5, 1.5, 2.5, ..., 9.5 s
		const float FirstTickDelay = FMath::Min(0.5f, TickInterval * 0.5f);
		const int32 MaxTicks = FMath::Max(1, FMath::RoundToInt(DomainDuration / FMath::Max(0.1f, TickInterval)));
		const int32 DueTicks = (Age >= FirstTickDelay)
			? FMath::Min(MaxTicks, FMath::FloorToInt((Age - FirstTickDelay) / FMath::Max(0.1f, TickInterval)) + 1)
			: 0;
		while (TicksEmitted < DueTicks && bDomainActive)
		{
			++TicksEmitted;
			ApplyDomainPulseServer();
		}

		if (Age >= DomainDuration)
		{
			bDomainActive = false;
			ForceNetUpdate();
			if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
			{
				UpdateVisualsAtAgeLocal(DomainDuration + 0.1f);
				StopDomainAudioLocal(true);
			}
			SetLifeSpan(0.35f);
			return;
		}
	}

	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		if (!bVisualsInitialized)
		{
			InitVisualsAndAudioLocal();
		}
		UpdateVisualsAtAgeLocal(Age);
	}
}

void ARootseerSporeDomainActor::InitVisualsAndAudioLocal()
{
	if (bVisualsInitialized || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bVisualsInitialized = true;

	UStaticMesh* PlaneSM = LoadObject<UStaticMesh>(nullptr, RootseerSporeAssets::PlaneMeshPath);
	UStaticMesh* CylSM   = LoadObject<UStaticMesh>(nullptr, RootseerSporeAssets::CylinderMeshPath);
	UStaticMesh* SphSM   = LoadObject<UStaticMesh>(nullptr, RootseerSporeAssets::SphereMeshPath);
	UStaticMesh* RingSM  = LoadObject<UStaticMesh>(nullptr, RootseerSporeAssets::ImpactRingMeshPath);
	UStaticMesh* PlumeSM = LoadObject<UStaticMesh>(nullptr, RootseerSporeAssets::SporePlumeMeshPath);

	UMaterialInterface* FieldMat   = LoadObject<UMaterialInterface>(nullptr, RootseerSporeAssets::DomainFieldMatPath);
	UMaterialInterface* CurtainMat = LoadObject<UMaterialInterface>(nullptr, RootseerSporeAssets::DomainCurtainMatPath);
	UMaterialInterface* PlumeMat   = LoadObject<UMaterialInterface>(nullptr, RootseerSporeAssets::DomainPlumeMatPath);
	UMaterialInterface* MoteMat    = LoadObject<UMaterialInterface>(nullptr, RootseerSporeAssets::SporeDustMoteMatPath);
	UMaterialInterface* RuptureMat = LoadObject<UMaterialInterface>(nullptr, RootseerSporeAssets::RuptureRingMatPath);

	if (FieldDiscMesh && PlaneSM)
	{
		FieldDiscMesh->SetStaticMesh(PlaneSM);
		if (FieldMat) FieldDiscMID = FieldDiscMesh->CreateDynamicMaterialInstance(0, FieldMat);
	}

	if (PerimeterCurtainMesh && CylSM)
	{
		PerimeterCurtainMesh->SetStaticMesh(CylSM);
		if (CurtainMat) CurtainMID = PerimeterCurtainMesh->CreateDynamicMaterialInstance(0, CurtainMat);
	}

	if (BurstRingMesh && RingSM)
	{
		BurstRingMesh->SetStaticMesh(RingSM);
		if (RuptureMat) BurstRingMID = BurstRingMesh->CreateDynamicMaterialInstance(0, RuptureMat);
	}

	// Deterministic golden-angle spore plume distribution across the 30 m radius (1 single draw call!)
	if (DomainPlumesISM && PlumeSM)
	{
		DomainPlumesISM->SetStaticMesh(PlumeSM);
		if (PlumeMat) PlumesMID = DomainPlumesISM->CreateDynamicMaterialInstance(0, PlumeMat);

		PlumeSeeds.Reset();
		PlumePoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), RootseerSporeAssets::DomainPlumeCount);
		PlumeSeeds.Reserve(RootseerSporeAssets::DomainPlumeCount);
		for (int32 i = 0; i < RootseerSporeAssets::DomainPlumeCount; ++i)
		{
			const float T = (float(i) + 0.5f) / float(RootseerSporeAssets::DomainPlumeCount);
			const float Seed = FMath::Frac(float(i + 1) * 0.618034f);
			FDomainPlumeSeed S;
			S.AngleRad   = float(i) * 2.3999632f;
			S.RadiusFrac = FMath::Clamp(0.10f + 0.84f * FMath::Sqrt(T), 0.10f, 0.94f);
			S.BaseZ      = FMath::Lerp(-22.f, 12.f, Seed);
			S.BaseScale  = FMath::Lerp(2.1f, 3.6f, FMath::Frac(Seed * 2.71828f));
			S.YawRateDeg = ((i % 2 == 0) ? 1.f : -1.f) * FMath::Lerp(7.f, 18.f, Seed);
			S.BobPhase   = float(i) * 1.37f;
			S.BobAmp     = FMath::Lerp(10.f, 24.f, Seed);
			S.OrbitSpeed = ((i % 3 == 0) ? -1.f : 1.f) * FMath::Lerp(0.022f, 0.055f, Seed);
			PlumeSeeds.Add(S);
		}
		DomainPlumesISM->ClearInstances();
		DomainPlumesISM->AddInstances(PlumePoses, false, false, false);
	}

	// Deterministic 180 floating bioluminescent purple spore dust motes across the 30 m volume (1 single draw call!)
	if (DomainMotesISM && SphSM)
	{
		DomainMotesISM->SetStaticMesh(SphSM);
		if (MoteMat) MotesMID = DomainMotesISM->CreateDynamicMaterialInstance(0, MoteMat);

		MoteSeeds.Reset();
		MotePoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), RootseerSporeAssets::DomainMoteCount);
		MoteSeeds.Reserve(RootseerSporeAssets::DomainMoteCount);
		for (int32 i = 0; i < RootseerSporeAssets::DomainMoteCount; ++i)
		{
			const float T = (float(i) + 0.5f) / float(RootseerSporeAssets::DomainMoteCount);
			const float SeedA = FMath::Frac(float(i + 1) * 0.618034f);
			const float SeedB = FMath::Frac(float(i + 1) * 0.754878f);
			FDomainMoteSeed M;
			M.AngleRad   = float(i) * 2.3999632f;
			M.RadiusFrac = FMath::Clamp(0.04f + 0.94f * FMath::Sqrt(T), 0.04f, 0.98f);
			M.BaseZ      = FMath::Lerp(18.f, 310.f, SeedA);
			M.BaseScale  = FMath::Lerp(0.048f, 0.125f, SeedB);
			M.OrbitSpeed = ((i % 2 == 0) ? 1.f : -1.f) * FMath::Lerp(0.05f, 0.16f, SeedA);
			M.RiseSpeed  = FMath::Lerp(14.f, 44.f, SeedB);
			M.Phase      = float(i) * 0.93f;
			M.SwirlAmp   = FMath::Lerp(32.f, 88.f, SeedA);
			MoteSeeds.Add(M);
		}
		DomainMotesISM->ClearInstances();
		DomainMotesISM->AddInstances(MotePoses, false, false, false);
	}

	// Spatialized client-only audio (game worlds only, zero DS cost)
	if (GetWorld() && GetWorld()->IsGameWorld() && !DomainDroneAudio)
	{
		SporeBurstSound = LoadObject<USoundBase>(nullptr, RootseerSporeAssets::SporeBurstSndPath);
		SporeDroneSound = LoadObject<USoundBase>(nullptr, RootseerSporeAssets::SporeDroneSndPath);
		SporeTailSound  = LoadObject<USoundBase>(nullptr, RootseerSporeAssets::SporeTailSndPath);

		auto MakeVoice = [this](FName Name, float InnerExt, float Falloff) -> UAudioComponent*
		{
			UAudioComponent* V = NewObject<UAudioComponent>(this, Name);
			V->SetupAttachment(Root);
			V->bAutoActivate = false;
			V->bAutoDestroy = false;
			V->bStopWhenOwnerDestroyed = true;
			V->bAllowSpatialization = true;
			V->bOverrideAttenuation = true;
			V->AttenuationOverrides.bAttenuate = true;
			V->AttenuationOverrides.bSpatialize = true;
			V->AttenuationOverrides.AttenuationShapeExtents = FVector(InnerExt, 0.f, 0.f);
			V->AttenuationOverrides.FalloffDistance = Falloff;
			V->RegisterComponent();
			return V;
		};
		DomainDroneAudio = MakeVoice(TEXT("RootseerSporeDroneAudio"), 1800.f, 3600.f);
		DomainEdgeAudio  = MakeVoice(TEXT("RootseerSporeEdgeAudio"),  1400.f, 4200.f);
	}
}

void ARootseerSporeDomainActor::StopDomainAudioLocal(bool bPlayTail)
{
	if (DomainDroneAudio)
	{
		if (bPlayTail && bAudioStartedLocal)
		{
			DomainDroneAudio->FadeOut(0.45f, 0.f, EAudioFaderCurve::Sin);
		}
		else
		{
			DomainDroneAudio->Stop();
		}
	}
	if (bPlayTail && bAudioStartedLocal && !bAudioTailPlayedLocal && DomainEdgeAudio && SporeTailSound)
	{
		bAudioTailPlayedLocal = true;
		DomainEdgeAudio->Stop();
		DomainEdgeAudio->SetSound(SporeTailSound);
		DomainEdgeAudio->SetPitchMultiplier(0.62f);
		DomainEdgeAudio->SetVolumeMultiplier(0.65f);
		DomainEdgeAudio->FadeIn(0.05f, 0.85f, 0.f, EAudioFaderCurve::Sin);
	}
	else if (!bPlayTail && DomainEdgeAudio)
	{
		DomainEdgeAudio->Stop();
	}
	bAudioStartedLocal = false;
}

void ARootseerSporeDomainActor::UpdateVisualsAtAgeLocal(float AgeSec)
{
	const float Dur = FMath::Max(1.f, DomainDuration);
	const bool bVisibleNow = (AgeSec >= 0.f && AgeSec < Dur);

	if (!bVisibleNow)
	{
		if (FieldDiscMesh) FieldDiscMesh->SetVisibility(false);
		if (PerimeterCurtainMesh) PerimeterCurtainMesh->SetVisibility(false);
		if (BurstRingMesh) BurstRingMesh->SetVisibility(false);
		if (DomainPlumesISM) DomainPlumesISM->SetVisibility(false);
		if (DomainMotesISM) DomainMotesISM->SetVisibility(false);
		if (DomainGlowLight)
		{
			DomainGlowLight->SetIntensity(0.f);
			DomainGlowLight->SetVisibility(false);
		}
		return;
	}

	// Start client spatial audio once when domain becomes active
	if (!bAudioStartedLocal && DomainDroneAudio && DomainEdgeAudio)
	{
		bAudioStartedLocal = true;
		if (SporeBurstSound && AgeSec < 0.65f)
		{
			DomainEdgeAudio->SetSound(SporeBurstSound);
			DomainEdgeAudio->SetPitchMultiplier(0.74f);
			DomainEdgeAudio->SetVolumeMultiplier(0.78f);
			DomainEdgeAudio->FadeIn(0.02f, 1.0f, AgeSec, EAudioFaderCurve::Sin);
		}
		if (SporeDroneSound)
		{
			DomainDroneAudio->SetSound(SporeDroneSound);
			DomainDroneAudio->SetPitchMultiplier(0.48f);
			DomainDroneAudio->SetVolumeMultiplier(0.26f);
			DomainDroneAudio->FadeIn(0.35f, 1.0f, FMath::Fmod(AgeSec * 0.48f, 4.0f), EAudioFaderCurve::Sin);
		}
	}

	const float FadeIn = FMath::Clamp(AgeSec / 0.55f, 0.f, 1.f);
	const float FadeOut = FMath::Clamp((Dur - AgeSec) / 1.35f, 0.f, 1.f);
	const float Envelope = FadeIn * FadeOut;

	// Outward burst wave sweeps from center -> 30 m over the first 0.85 s!
	const float RevealU = FMath::Clamp(AgeSec / RootseerSporeAssets::BurstRevealSeconds, 0.f, 1.f);
	const float RevealEase = 1.f - FMath::Pow(1.f - RevealU, 2.4f);
	const float TickPhase = AgeSec / FMath::Max(0.1f, TickInterval);
	const float DiscScale = DomainRadius / 50.f; // Engine Plane/Cylinder base radius = 50 cm

	// 1) 30 m Floor Boundary Ring & Swirling Spore Dust Field
	if (FieldDiscMesh)
	{
		FieldDiscMesh->SetRelativeLocation(FVector(0.f, 0.f, 8.f));
		FieldDiscMesh->SetRelativeScale3D(FVector(DiscScale, DiscScale, 1.f));
		FieldDiscMesh->SetVisibility(true);
		if (FieldDiscMID)
		{
			FieldDiscMID->SetScalarParameterValue(TEXT("RevealRadius"), FMath::Max(0.04f, RevealEase));
			FieldDiscMID->SetScalarParameterValue(TEXT("TickPulse"), TickPhase);
			FieldDiscMID->SetScalarParameterValue(TEXT("Opacity"), 0.94f * FadeOut);
		}
	}

	// 2) 30 m Translucent Perimeter Mist Curtain (rises cleanly as the burst wave arrives at the 30 m rim!)
	if (PerimeterCurtainMesh)
	{
		const float RimArrive = FMath::Clamp((RevealEase - 0.58f) / 0.42f, 0.f, 1.f);
		const float CurtainH = FMath::Lerp(0.6f, 2.8f, RimArrive);
		PerimeterCurtainMesh->SetRelativeLocation(FVector(0.f, 0.f, CurtainH * 50.f));
		PerimeterCurtainMesh->SetRelativeScale3D(FVector(DiscScale, DiscScale, CurtainH));
		PerimeterCurtainMesh->SetVisibility(RimArrive > 0.02f);
		if (CurtainMID)
		{
			CurtainMID->SetScalarParameterValue(TEXT("TickPulse"), TickPhase);
			CurtainMID->SetScalarParameterValue(TEXT("Opacity"), 0.72f * RimArrive * FadeOut);
		}
	}

	// 3) Initial Outward Eruption Shockwave Ring (t = 0..1.05 s)
	if (BurstRingMesh)
	{
		const float BurstU = FMath::Clamp(AgeSec / 1.05f, 0.f, 1.f);
		const bool bShowBurst = (BurstU < 1.f);
		BurstRingMesh->SetVisibility(bShowBurst);
		if (bShowBurst)
		{
			const float Ease = 1.f - FMath::Pow(1.f - BurstU, 2.5f);
			// SM_RootseerLord_ImpactRing base radius ~60 cm -> scale ~50 reaches 30 m rim!
			const float RingS = FMath::Lerp(1.8f, DomainRadius / 60.f, Ease);
			BurstRingMesh->SetRelativeLocation(FVector(0.f, 0.f, 22.f));
			BurstRingMesh->SetRelativeRotation(FRotator(0.f, AgeSec * 28.f, 0.f));
			BurstRingMesh->SetRelativeScale3D(FVector(RingS, RingS, FMath::Lerp(1.6f, 3.2f, Ease)));
			if (BurstRingMID)
			{
				BurstRingMID->SetScalarParameterValue(TEXT("Progress"), BurstU);
				BurstRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - BurstU * BurstU, 0.f, 1.f));
			}
		}
	}

	// 4) 32 Billowing Purple Spore Plumes in 1 single ISM Draw Call
	if (DomainPlumesISM && PlumeSeeds.Num() == PlumePoses.Num() && PlumeSeeds.Num() > 0)
	{
		DomainPlumesISM->SetVisibility(true);
		if (PlumesMID)
		{
			PlumesMID->SetScalarParameterValue(TEXT("Opacity"), 0.78f * FadeOut);
		}
		for (int32 i = 0; i < PlumeSeeds.Num(); ++i)
		{
			const FDomainPlumeSeed& S = PlumeSeeds[i];
			const float LocalArrive = FMath::Clamp((RevealEase - S.RadiusFrac * 0.78f) / 0.22f, 0.f, 1.f);
			if (LocalArrive <= 0.01f)
			{
				PlumePoses[i] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
				continue;
			}
			const float Ang = S.AngleRad + AgeSec * S.OrbitSpeed;
			const float Rad = S.RadiusFrac * DomainRadius;
			const float BobZ = S.BaseZ + FMath::Sin(AgeSec * 0.95f + S.BobPhase) * S.BobAmp + LocalArrive * 24.f;
			const FVector Pos(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, BobZ);
			const float Breath = 0.88f + 0.14f * FMath::Sin(AgeSec * 1.4f + S.BobPhase);
			const float Sxy = S.BaseScale * LocalArrive * Breath * (0.55f + 0.45f * FadeOut);
			const float Sz  = Sxy * 0.44f;
			const FQuat Rot = FRotator(0.f, FMath::RadiansToDegrees(Ang) + AgeSec * S.YawRateDeg, 0.f).Quaternion();
			PlumePoses[i] = FTransform(Rot, Pos, FVector(Sxy, Sxy, Sz));
		}
		DomainPlumesISM->BatchUpdateInstancesTransforms(0, PlumePoses, false, true, true);
	}

	// 5) 180 Bioluminescent Drifting Purple Spore Dust Motes in 1 single ISM Draw Call
	if (DomainMotesISM && MoteSeeds.Num() == MotePoses.Num() && MoteSeeds.Num() > 0)
	{
		DomainMotesISM->SetVisibility(true);
		if (MotesMID)
		{
			const float TickBeat = FMath::Square(1.f - FMath::Frac(TickPhase));
			MotesMID->SetScalarParameterValue(TEXT("Intensity"), (1.15f + 0.45f * TickBeat) * Envelope);
		}
		for (int32 i = 0; i < MoteSeeds.Num(); ++i)
		{
			const FDomainMoteSeed& M = MoteSeeds[i];
			const float LocalArrive = FMath::Clamp((RevealEase - M.RadiusFrac * 0.82f) / 0.18f, 0.f, 1.f);
			if (LocalArrive <= 0.01f)
			{
				MotePoses[i] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
				continue;
			}
			const float Ang = M.AngleRad + AgeSec * M.OrbitSpeed;
			const float Rad = M.RadiusFrac * DomainRadius;
			const float SwirlX = FMath::Cos(AgeSec * 1.45f + M.Phase) * M.SwirlAmp;
			const float SwirlY = FMath::Sin(AgeSec * 1.25f + M.Phase) * M.SwirlAmp;
			// Continuous looping rise across Z = [24..360] cm so dust motes drift gently skyward without disappearing
			const float CycleZ = FMath::Fmod(M.BaseZ + AgeSec * M.RiseSpeed, 340.f);
			const float VerticalFade = FMath::Sin((CycleZ / 340.f) * PI);
			const FVector Pos(FMath::Cos(Ang) * Rad + SwirlX, FMath::Sin(Ang) * Rad + SwirlY, 22.f + CycleZ);
			const float Sc = M.BaseScale * LocalArrive * (0.45f + 0.55f * VerticalFade) * (0.4f + 0.6f * FadeOut);
			MotePoses[i] = FTransform(FQuat::Identity, Pos, FVector(Sc));
		}
		DomainMotesISM->BatchUpdateInstancesTransforms(0, MotePoses, false, true, true);
	}

	// 6) Soft center purple ambient light
	if (DomainGlowLight)
	{
		const float TickBeat = FMath::Square(1.f - FMath::Frac(TickPhase));
		const float LightI = (1.35f + 0.45f * TickBeat + 1.4f * (1.f - RevealU)) * Envelope;
		DomainGlowLight->SetRelativeLocation(FVector(0.f, 0.f, 145.f));
		DomainGlowLight->SetIntensity(LightI);
		DomainGlowLight->SetVisibility(LightI > 0.03f);
	}
}

#if WITH_EDITOR
bool ARootseerSporeDomainActor::PreviewDomainAtAge(float AgeSec, float InRadiusCm, float InDurationSec)
{
	DomainOrigin = GetActorLocation();
	DomainRadius = FMath::Clamp(InRadiusCm, 300.f, 6000.f);
	DomainDuration = FMath::Clamp(InDurationSec, 1.f, 30.f);
	TickInterval = 1.f;
	StartServerTime = GetServerClockSeconds() - double(FMath::Max(0.f, AgeSec));
	bDomainActive = (AgeSec >= 0.f && AgeSec < DomainDuration);
	InitVisualsAndAudioLocal();
	UpdateVisualsAtAgeLocal(AgeSec);
	return true;
}
#endif

// ============================================================================
// ARootseerLordMonster — Unified Multi-Skill Selector & Skill 2 Cast Pipeline
// ============================================================================

bool ARootseerLordMonster::CanCastSporeDomainAttack(APawn* Candidate, double Now) const
{
	if (!HasAuthority() || IsMonsterDead() || IsMonsterControlled() || IsMonsterBusy())
	{
		return false;
	}
	if (!MonsterTargeting::IsLivingOpponent(Candidate))
	{
		return false;
	}
	if (Now < NextSporeDomainReadyTime)
	{
		return false;
	}
	// Never stack a second overlapping domain while the previous 10 s spore field is still active
	if (ActiveSporeDomain.IsValid() && ActiveSporeDomain->IsDomainActive())
	{
		return false;
	}

	const APawn* Body = MonsterTargeting::ContactBody(Candidate);
	if (!Body) return false;

	const FVector MyLoc = GetActorLocation();
	const FVector VictimPt = Body->GetActorLocation();
	if (FMath::Abs(VictimPt.Z - MyLoc.Z) > GetMonsterVerticalTolerance() + 160.f)
	{
		return false;
	}
	// Unified lead prediction: verify BOTH current location & predicted post-windup position stay inside the 30 m domain!
	const FVector PredictedPt = MonsterSpellAim::PredictTargetPosition(this, Body, SporeCastWindup, 420.f, 0.85f);
	const float CurDistSq2D = float(FVector::DistSquared2D(MyLoc, VictimPt));
	const float PredDistSq2D = float(FVector::DistSquared2D(MyLoc, PredictedPt));
	return CurDistSq2D <= FMath::Square(SporeDomainTriggerRange)
		&& PredDistSq2D <= FMath::Square(SporeDomainRadius - 120.f);
}

ERootseerLordAttackKind ARootseerLordMonster::SelectMonsterAttackKind(APawn* Candidate, double Now) const
{
	const bool bEntangleReady = CanCastRootEntangleAttack(Candidate, Now);
	const bool bSporeReady    = CanCastSporeDomainAttack(Candidate, Now);
	const bool bSummonReady   = CanCastSummonEyesAttack(Candidate, Now);
	const bool bLaserReady    = CanCastLaserAttack(Candidate, Now);
	const int32 LivingEyes    = GetLivingSummonedEyeCount();
	const int32 MaxEyes       = GetEffectiveMaxSummonedEyes();

	const APawn* Body = MonsterTargeting::ContactBody(Candidate);
	const float DistSq2D = Body ? float(FVector::DistSquared2D(GetActorLocation(), Body->GetActorLocation())) : 0.f;

	// Phase 2 Rooted Tree Form (<= 50% HP):
	// Escalate immediately with signature Skill 5 Root Entangle (1.5s purple sigil -> 3s bind + physical DoT),
	// 4-eye crossfire crown, 15s Spore Domain, and 4.0s Void-Mycelium Laser!
	if (bIsRootedTreeForm)
	{
		if (bEntangleReady)
		{
			return ERootseerLordAttackKind::RootEntangle;
		}
		if (bSummonReady && LivingEyes < MaxEyes)
		{
			return ERootseerLordAttackKind::SummonEyes;
		}
		if (bSporeReady)
		{
			return ERootseerLordAttackKind::SporeDomain;
		}
		if (bLaserReady)
		{
			return ERootseerLordAttackKind::VoidLaser;
		}
		return ERootseerLordAttackKind::None;
	}

	// Phase 1 Floating Lord rhythm:
	// 1) Close pressure (<=1500 cm) or after opening laser -> unleash 30 m Purple Spore Dust Domain (40s CD).
	// 2) No eyes currently active & Summon ready -> conjure symmetric Twin Eyes (28s CD -> 1.5s lasers every 7s!).
	// 3) Primary 3.0s Purple Void-Laser (10s CD) with unified lead prediction.
	// 4) Replace a single destroyed eye when ready, or fall back to Spore Domain.
	if (bSporeReady && (bHasCastLaserOnce || DistSq2D <= FMath::Square(1500.f)))
	{
		return ERootseerLordAttackKind::SporeDomain;
	}
	if (bSummonReady && LivingEyes == 0)
	{
		return ERootseerLordAttackKind::SummonEyes;
	}
	if (bLaserReady)
	{
		return ERootseerLordAttackKind::VoidLaser;
	}
	if (bSummonReady)
	{
		return ERootseerLordAttackKind::SummonEyes;
	}
	if (bSporeReady)
	{
		return ERootseerLordAttackKind::SporeDomain;
	}
	return ERootseerLordAttackKind::None;
}

bool ARootseerLordMonster::CanMonsterAttack(APawn* Candidate) const
{
	if (!HasAuthority() || IsMonsterDead() || IsMonsterControlled() || IsMonsterBusy())
	{
		return false;
	}
	return SelectMonsterAttackKind(Candidate, GetServerClockSeconds()) != ERootseerLordAttackKind::None;
}

bool ARootseerLordMonster::TryStartMonsterAttack(APawn* Candidate)
{
	if (!HasAuthority()) return false;
	const double Now = GetServerClockSeconds();
	const ERootseerLordAttackKind Choice = SelectMonsterAttackKind(Candidate, Now);
	switch (Choice)
	{
	case ERootseerLordAttackKind::RootEntangle:
		return StartRootEntangleCastServer(Candidate, Now);
	case ERootseerLordAttackKind::SporeDomain:
		return StartSporeCastServer(Candidate, Now);
	case ERootseerLordAttackKind::SummonEyes:
		return StartSummonEyesCastServer(Candidate, Now);
	case ERootseerLordAttackKind::VoidLaser:
		return StartLaserAttackServer(Candidate, Now);
	default:
		return false;
	}
}

bool ARootseerLordMonster::StartSporeCastServer(APawn* Candidate, double Now)
{
	if (!HasAuthority() || !CanCastSporeDomainAttack(Candidate, Now))
	{
		return false;
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}

	TrackedTarget = Candidate;
	ActiveAttackKind = ERootseerLordAttackKind::SporeDomain;

	// Commit 40s cooldown IMMEDIATELY on windup entry (monster-ai-contract-and-anti-stuck §3.1: prevents 0-CD stun loops!)
	const float TotalSporeCast = SporeCastWindup + SporeCastRecover;
	NextSporeDomainReadyTime = Now + double(TotalSporeCast + SporeDomainCooldown);
	CachedAttackEvalTime = -100.0;

	++SporeCastState.Serial;
	SporeCastState.bActive = true;
	SporeCastState.bReleased = false;
	SporeCastState.StartServerTime = Now;

	SetState(ERootseerLordState::Attack);
	ForceNetUpdate();
	return true;
}

void ARootseerLordMonster::SpawnSporeDomainServer()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	UWorld* World = GetWorld();
	if (!World) return;

	// Anchor the 30 m spore dust cloud with subtle unified lead-drift along moving target's velocity (clamped <= 420 cm,
	// obstacle-swept so the billowing cloud catches sprinting players without ever clipping through solid dungeon walls!).
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 200.f;
	FVector AnchorXY = GetActorLocation();
	if (APawn* Target = TrackedTarget.Get(); MonsterTargeting::IsLivingOpponent(Target))
	{
		const APawn* Body = MonsterTargeting::ContactBody(Target);
		const APawn* AimBody = Body ? Body : Target;
		const FVector PredPos = MonsterSpellAim::PredictTargetPosition(this, AimBody, 1.25f, 420.f, 0.85f);
		FVector LeadDrift(PredPos.X - AimBody->GetActorLocation().X, PredPos.Y - AimBody->GetActorLocation().Y, 0.f);
		LeadDrift = LeadDrift.GetClampedToMaxSize(420.f);
		if (!LeadDrift.IsNearlyZero(10.f))
		{
			FHitResult WallHit;
			FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(RootseerSporeLeadSweep), false, this);
			const FVector SweepEnd = AnchorXY + LeadDrift;
			if (World->LineTraceSingleByChannel(WallHit, AnchorXY, SweepEnd, ECC_WorldStatic, WallQuery))
			{
				LeadDrift *= FMath::Max(0.f, WallHit.Time - 0.1f);
			}
			AnchorXY += LeadDrift;
		}
	}

	FVector FloorOrigin = AnchorXY - FVector(0.f, 0.f, HalfH);
	{
		FHitResult GroundHit;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(RootseerSporeFloor), true, this);
		const FVector Start = AnchorXY + FVector(0.f, 0.f, 40.f);
		const FVector End   = AnchorXY - FVector(0.f, 0.f, HalfH + 420.f);
		if (World->LineTraceSingleByChannel(GroundHit, Start, End, ECC_WorldStatic, Query))
		{
			FloorOrigin = GroundHit.ImpactPoint;
		}
	}

	FActorSpawnParameters SP;
	SP.Owner = this;
	SP.Instigator = this;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (ARootseerSporeDomainActor* Domain = World->SpawnActor<ARootseerSporeDomainActor>(FloorOrigin, FRotator::ZeroRotator, SP))
	{
		Domain->InitializeDomainServer(
			this,
			GetController(),
			FloorOrigin,
			SporeDomainRadius,
			GetEffectiveSporeDomainDuration(),
			SporeDomainTickInterval,
			FMath::Max(0.f, MagicAttack * SporeDomainMagicDamageMultiplier),
			SporeDomainSanLossPercentPerSec,
			SporeDomainDrunkStacksPerSec);
		ActiveSporeDomain = Domain;
	}
}

void ARootseerLordMonster::TickSporeCastServer(float DeltaSeconds)
{
	if (!HasAuthority()) return;
	const double Now = GetServerClockSeconds();

	if (!SporeCastState.bActive || IsMonsterDead() || IsMonsterControlled())
	{
		StopSporeCastServer(Now, true);
		if (!IsMonsterDead() && State == ERootseerLordState::Attack)
		{
			SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
		}
		return;
	}

	const float Age = FMath::Max(0.f, float(Now - SporeCastState.StartServerTime));
	if (TrackedTarget.IsValid() && Age < SporeCastWindup)
	{
		// Face target's predicted position while shaking left-right!
		const APawn* Body = MonsterTargeting::ContactBody(TrackedTarget.Get());
		const FVector PredPos = MonsterSpellAim::PredictTargetPosition(this, Body ? Body : TrackedTarget.Get(), FMath::Max(0.1f, SporeCastWindup - Age), 380.f, 0.85f);
		FVector ToPred = PredPos - GetActorLocation();
		ToPred.Z = 0.f;
		if (ToPred.SizeSquared() > 16.f)
		{
			const float DesiredYaw = float(ToPred.Rotation().Yaw);
			ApplyUpperOrActorYawTurn(DesiredYaw, 210.f, DeltaSeconds);
		}
	}

	if (!SporeCastState.bReleased && Age >= SporeCastWindup)
	{
		SporeCastState.bReleased = true;
		SpawnSporeDomainServer();
		ForceNetUpdate();
	}

	if (Age >= SporeCastWindup + SporeCastRecover)
	{
		StopSporeCastServer(Now, false);
		SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
	}
}

void ARootseerLordMonster::StopSporeCastServer(double Now, bool bWasInterrupted)
{
	if (!HasAuthority()) return;
	const bool bWasActive = SporeCastState.bActive;
	const bool bHadReleased = SporeCastState.bReleased;
	SporeCastState.bActive = false;
	SporeCastState.bReleased = false;
	if (ActiveAttackKind == ERootseerLordAttackKind::SporeDomain)
	{
		ActiveAttackKind = ERootseerLordAttackKind::None;
	}
	CachedAttackEvalTime = -100.0;

	if (bWasInterrupted && bWasActive && !bHadReleased)
	{
		// Reward interrupting the 1.15 s shake before spore release while preserving a strong cooldown floor!
		NextSporeDomainReadyTime = FMath::Max(NextSporeDomainReadyTime, Now + double(FMath::Max(16.0f, SporeDomainCooldown * 0.50f)));
	}
	if (bWasActive)
	{
		HideSporeCastVisualsLocal();
		ForceNetUpdate();
	}
}

void ARootseerLordMonster::StopActiveAttackServer(double Now, bool bWasInterrupted)
{
	if (!HasAuthority()) return;
	if (LaserState.bActive)
	{
		StopLaserAttackServer(Now, bWasInterrupted);
	}
	if (SporeCastState.bActive)
	{
		StopSporeCastServer(Now, bWasInterrupted);
	}
	if (SummonCastState.bActive)
	{
		StopSummonEyesCastServer(Now, bWasInterrupted);
	}
	if (RootEntangleCastState.bActive)
	{
		StopRootEntangleCastServer(Now, bWasInterrupted);
	}
	ActiveAttackKind = ERootseerLordAttackKind::None;
}

void ARootseerLordMonster::OnRep_SporeCastState()
{
	if (!SporeCastState.bActive)
	{
		HideSporeCastVisualsLocal();
	}
}

// ============================================================================
// Client-Only Skill 2 Left-Right Shake Branch Spore Shedding VFX & Audio
// ============================================================================

void ARootseerLordMonster::InitSporeCastVisualsAndAudioLocal()
{
	if (bSporeVisualsInitialized || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bSporeVisualsInitialized = true;

	UStaticMesh* SphSM = LoadObject<UStaticMesh>(nullptr, RootseerSporeAssets::SphereMeshPath);
	UMaterialInterface* MoteMat = LoadObject<UMaterialInterface>(nullptr, RootseerSporeAssets::SporeDustMoteMatPath);

	if (SporeCastMotesISM && SphSM)
	{
		SporeCastMotesISM->SetStaticMesh(SphSM);
		if (MoteMat)
		{
			SporeCastMotesMID = SporeCastMotesISM->CreateDynamicMaterialInstance(0, MoteMat);
		}
		SporeCastMotePoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), RootseerSporeAssets::CastShedMoteCount);
		SporeCastMotesISM->ClearInstances();
		SporeCastMotesISM->AddInstances(SporeCastMotePoses, false, false, false);
		SporeCastMotesISM->SetVisibility(false);
	}

	if (GetWorld() && GetWorld()->IsGameWorld() && !SporeShakeAudio)
	{
		SporeWoodSound = LoadObject<USoundBase>(nullptr, RootseerSporeAssets::SporeWoodCreakPath);
		SporeShakeAudio = NewObject<UAudioComponent>(this, TEXT("RootseerSporeShakeAudio"));
		SporeShakeAudio->SetupAttachment(GetRootComponent());
		SporeShakeAudio->bAutoActivate = false;
		SporeShakeAudio->bAutoDestroy = false;
		SporeShakeAudio->bStopWhenOwnerDestroyed = true;
		SporeShakeAudio->bAllowSpatialization = true;
		SporeShakeAudio->bOverrideAttenuation = true;
		SporeShakeAudio->AttenuationOverrides.bAttenuate = true;
		SporeShakeAudio->AttenuationOverrides.bSpatialize = true;
		SporeShakeAudio->AttenuationOverrides.AttenuationShapeExtents = FVector(480.f, 0.f, 0.f);
		SporeShakeAudio->AttenuationOverrides.FalloffDistance = 3200.f;
		SporeShakeAudio->RegisterComponent();
	}
}

void ARootseerLordMonster::HideSporeCastVisualsLocal()
{
	LiveSporeShakeAlpha = 0.f;
	LiveSporeBurstPulse = 0.f;
	SporeLastCreakHalfCycle = -1;
	if (SporeCastMotesISM && SporeCastMotesISM->IsVisible())
	{
		SporeCastMotesISM->SetVisibility(false);
	}
	if (SporeShakeAudio && SporeShakeAudio->IsPlaying())
	{
		SporeShakeAudio->Stop();
	}
	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		Anim->SetSporeShakeState(0.f, 0.f, SporeLocalVisualClock);
	}
}

void ARootseerLordMonster::UpdateBranchSporeSheddingLocal(float ShakeAlpha, float BurstAlpha, float ClockSec)
{
	if (!SporeCastMotesISM || SporeCastMotePoses.Num() < RootseerSporeAssets::CastShedMoteCount) return;

	const FVector AnchorWorld = GetActorLocation();
	const FTransform ActorTf = GetActorTransform();
	const USkeletalMeshComponent* Skel = GetMesh();

	FVector SourcePts[11];
	for (int32 b = 0; b < 11; ++b)
	{
		if (Skel && Skel->DoesSocketExist(FName(RootseerSporeAssets::ShakeShedBones[b])))
		{
			SourcePts[b] = Skel->GetSocketLocation(FName(RootseerSporeAssets::ShakeShedBones[b])) - AnchorWorld;
		}
		else
		{
			SourcePts[b] = ActorTf.TransformPosition(RootseerSporeAssets::FallbackShedOffsets[b]) - AnchorWorld;
		}
	}

	const FVector RightVec = GetActorRightVector();
	const float SwaySign = FMath::Sin(ClockSec * 16.0f);

	SporeCastMotesISM->SetWorldLocation(AnchorWorld);
	if (SporeCastMotesMID)
	{
		SporeCastMotesMID->SetScalarParameterValue(TEXT("Intensity"), 1.35f + 1.15f * ShakeAlpha + 1.45f * BurstAlpha);
	}

	for (int32 i = 0; i < RootseerSporeAssets::CastShedMoteCount; ++i)
	{
		const int32 BoneIdx = i % 11;
		const float SeedA = FMath::Frac(float(i + 1) * 0.618034f);
		const float SeedB = FMath::Frac(float(i + 1) * 0.754878f);
		const float Ang = float(i) * 2.3999632f + ClockSec * 1.4f;
		const FVector RadOut(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);

		const float Speed = 1.65f + 1.25f * SeedA;
		const float Life = FMath::Frac(ClockSec * Speed + SeedB);
		const float OutDist = (BurstAlpha > 0.05f)
			? FMath::Lerp(28.f, 440.f + 220.f * SeedA, FMath::Sqrt(Life) * (0.55f + 0.65f * BurstAlpha))
			: FMath::Lerp(10.f, 195.f + 110.f * SeedA, Life);

		// Lateral fling synchronized with left-right canopy shake direction + gentle drifting fall/rise!
		const FVector Fling = RadOut * OutDist
			+ RightVec * (-SwaySign * (42.f + 36.f * SeedB) * Life)
			+ FVector(0.f, 0.f, FMath::Lerp(28.f, -95.f, SeedA) * Life + 35.f * FMath::Sin(Life * PI));

		const FVector Pos = SourcePts[BoneIdx] + Fling;
		const float Env = FMath::Sin(Life * PI) * FMath::Max(ShakeAlpha, BurstAlpha);
		const float Sc = FMath::Lerp(0.036f, 0.095f, SeedB) * Env;
		SporeCastMotePoses[i] = FTransform(FQuat::Identity, Pos, FVector(Sc));
	}

	SporeCastMotesISM->BatchUpdateInstancesTransforms(0, SporeCastMotePoses, false, true, true);
}

void ARootseerLordMonster::UpdateSporeCastPresentationLocal(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	if (!bSporeVisualsInitialized)
	{
		InitSporeCastVisualsAndAudioLocal();
	}

	if (!SporeCastState.bActive || IsMonsterDead())
	{
		if (LiveSporeShakeAlpha > 0.f || LiveSporeBurstPulse > 0.f
			|| (SporeCastMotesISM && SporeCastMotesISM->IsVisible()))
		{
			HideSporeCastVisualsLocal();
		}
		return;
	}

	SporeLocalVisualClock += DeltaSeconds;
	const float Age = FMath::Max(0.f, float(GetServerClockSeconds() - SporeCastState.StartServerTime));
	const float Windup = FMath::Max(0.2f, SporeCastWindup);
	const float Recover = FMath::Max(0.1f, SporeCastRecover);

	float ShakeAlpha = 0.f;
	float BurstPulse = 0.f;
	if (Age < Windup)
	{
		// Ramp quickly into full-amplitude left-right shaking across the 1.15 s windup!
		const float RampIn = FMath::Clamp(Age / 0.22f, 0.f, 1.f);
		ShakeAlpha = FMath::SmoothStep(0.f, 1.f, RampIn);
		BurstPulse = FMath::Pow(FMath::Clamp((Age - Windup * 0.72f) / (Windup * 0.28f), 0.f, 1.f), 2.f) * 0.45f;
	}
	else
	{
		const float RecU = FMath::Clamp((Age - Windup) / Recover, 0.f, 1.f);
		ShakeAlpha = FMath::Pow(1.f - RecU, 1.8f) * 0.72f;
		BurstPulse = FMath::Pow(1.f - FMath::Clamp((Age - Windup) / 0.34f, 0.f, 1.f), 1.6f);
	}

	LiveSporeShakeAlpha = ShakeAlpha;
	LiveSporeBurstPulse = BurstPulse;

	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		Anim->SetSporeShakeState(ShakeAlpha, BurstPulse, Age);
	}

	if (SporeCastMotesISM)
	{
		const bool bShow = (ShakeAlpha > 0.04f || BurstPulse > 0.04f);
		SporeCastMotesISM->SetVisibility(bShow);
		if (bShow)
		{
			UpdateBranchSporeSheddingLocal(ShakeAlpha, BurstPulse, Age);
		}
	}

	// Rhythmic creaking timber rattle audio on each left-right shake reversal during windup
	if (SporeShakeAudio && SporeWoodSound && Age < Windup)
	{
		if (SporeAudioSerial != SporeCastState.Serial)
		{
			SporeAudioSerial = SporeCastState.Serial;
			SporeLastCreakHalfCycle = -1;
		}
		const int32 HalfCycle = FMath::FloorToInt((Age * 16.0f) / PI);
		if (HalfCycle != SporeLastCreakHalfCycle && HalfCycle >= 0)
		{
			SporeLastCreakHalfCycle = HalfCycle;
			SporeShakeAudio->SetSound(SporeWoodSound);
			SporeShakeAudio->SetPitchMultiplier((HalfCycle % 2 == 0) ? 0.54f : 0.62f);
			SporeShakeAudio->SetVolumeMultiplier(0.75f * ShakeAlpha);
			SporeShakeAudio->Play(0.f);
		}
	}
}

#if WITH_EDITOR
bool ARootseerLordMonster::PreviewSporeCastStage(float StageAgeSec)
{
	EnsureAssetsLoaded();
	InitSporeCastVisualsAndAudioLocal();

	LaserState.bActive = false;
	LaserState.bFiring = false;
	HideLaserVisualsLocal(false);
	SummonCastState.bActive = false;
	HideSummonCastVisualsLocal();

	const double FakeNow = GetServerClockSeconds();
	State = ERootseerLordState::Attack;
	ApplyStatePresentation(true);

	++SporeCastState.Serial;
	SporeCastState.bActive = true;
	SporeCastState.bReleased = (StageAgeSec >= SporeCastWindup);
	SporeCastState.StartServerTime = FakeNow - double(FMath::Max(0.f, StageAgeSec));
	SporeLocalVisualClock = StageAgeSec;

	UpdateSporeCastPresentationLocal(0.016f);
	UpdateDriftPresentation(0.016f);
	UpdateEyeLightVisuals(0.016f);
	if (GetMesh())
	{
		GetMesh()->TickAnimation(0.016f, false);
		GetMesh()->RefreshBoneTransforms();
		GetMesh()->MarkRenderTransformDirty();
	}
	// Refresh once more post-bone-tick so shed spore motes lock onto the live swinging antlers & roots!
	UpdateSporeCastPresentationLocal(0.016f);
	SyncRootedWaistVibrationLocal(false);
	return true;
}
#endif
