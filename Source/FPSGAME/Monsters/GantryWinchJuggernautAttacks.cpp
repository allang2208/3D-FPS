#include "GantryWinchJuggernautAttacks.h"
#include "../Audio/ColdSteelSpatialAudio.h"

#include "DemolisherBombProjectile.h"
#include "FPSCombatHealthComponent.h"
#include "GantryWinchJuggernautBoss.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/FPSFireballProjectile.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/FireMagicDamage.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "../Skills/MeteorAssets.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "../WorldGeneration/VillageHotOil.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"

#if WITH_EDITOR
#include "AssetCompilingManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkyLightComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/TextureCube.h"
#include "Engine/TextureRenderTarget2D.h"
#include "FXSystem.h"
#include "GameFramework/WorldSettings.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "NiagaraGpuComputeDispatchInterface.h"
#include "NiagaraSystemInstanceController.h"
#include "NiagaraWorldManager.h"
#include "RenderingThread.h"
#include "SceneInterface.h"
#include "TextureResource.h"
#endif

namespace GantryAttackAssets
{
constexpr const TCHAR* WarningZoneMatPath =
	TEXT("/Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone.M_ExplosiveWarningZone");

// V4 Bespoke Boss Slag Boulder & Empowered Fireball assets (AlwaysCook /Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/)
constexpr const TCHAR* SlagBoulderMeshPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/SM_GantrySlagBoulder.SM_GantrySlagBoulder");
constexpr const TCHAR* SlagBoulderMatPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/M_GantrySlagBoulder.M_GantrySlagBoulder");
constexpr const TCHAR* SlagBoulderVFXPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/NS_GantrySlagBoulderVFX.NS_GantrySlagBoulderVFX");
constexpr const TCHAR* FireballChargeVortexPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/NS_JuggernautFireballCharge.NS_JuggernautFireballCharge");
constexpr const TCHAR* FireballTrailPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/NS_JuggernautFireballTrail.NS_JuggernautFireballTrail");

// Approved AlwaysCook Player Fireball volumetric Niagara & Audio assets
constexpr const TCHAR* FireballCorePath =
	TEXT("/Game/Skills/Fireball/NS_FireballSlowBurnCore.NS_FireballSlowBurnCore");
constexpr const TCHAR* FireballImpactPath =
	TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic");
constexpr const TCHAR* FireballWaveMatPath =
	TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave");
constexpr const TCHAR* FireballImpactSfxPath =
	TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered");
constexpr const TCHAR* FireballMoltenUpgradePath =
	TEXT("/Game/Skills/Fireball/MoltenCore20261128/NS_FireballMoltenUpgrade.NS_FireballMoltenUpgrade");

// Village Hot Oil AlwaysCook assets reused for 8s burning slag ground
constexpr const TCHAR* HotOilFilmMatPath =
	TEXT("/Game/WorldGeneration/TemperateHills/HotOil/FlowR2/M_OilFilm.M_OilFilm");
constexpr const TCHAR* HotOilSeaOfFirePath =
	TEXT("/Game/WorldGeneration/TemperateHills/HotOil/SeaOfFireV3/NS_OilSeaOfFire.NS_OilSeaOfFire");

constexpr float FireballBaselineRadiusCm = 210.375f;
constexpr float FireballSweepRadiusCm    = 36.0f;  // 2.57x player fireball's 14 cm sphere!
constexpr float FireballCoreVisualScale  = 2.05f;  // Lush organic roiling 8x8 fireball heart framed by wild flame tongues!
constexpr float FireballSpeedCmS         = 1900.f;

void TriggerLocalCameraShake(UWorld* World, const FVector& Origin, float RangeCm, float Scale)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
		{
			if (const APawn* P = PC->GetPawn(); P && FVector::Dist(P->GetActorLocation(), Origin) <= RangeCm)
			{
				PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), Scale);
			}
		}
	}
}
} // namespace GantryAttackAssets

// ============================================================================
// AGantrySlagBoulderProjectile (Furnace Barrage: Red Circle -> Arc -> Burn + 8s Hot Oil Ground)
// ============================================================================
AGantrySlagBoulderProjectile::AGantrySlagBoulderProjectile()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(false); // Deterministic analytic parabola synced via replicated timestamps (zero move spam!)
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(12.f);
	SetCanBeDamaged(false);

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	BoulderMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BoulderMesh"));
	BoulderMesh->SetupAttachment(RootScene);
	BoulderMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BoulderMesh->SetGenerateOverlapEvents(false);
	BoulderMesh->SetCanEverAffectNavigation(false);
	BoulderMesh->SetCastShadow(false);
	BoulderMesh->bReceivesDecals = false;
	BoulderMesh->bAffectDistanceFieldLighting = false;
	BoulderMesh->SetVisibleInRayTracing(false);
	BoulderMesh->SetCullDistance(6000.f);
	BoulderMesh->SetRelativeScale3D(FVector(0.92f));
	BoulderMesh->SetVisibility(false);

	WarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("WarningRing"));
	WarningRing->SetupAttachment(RootScene);
	WarningRing->SetAbsolute(true, true, true);
	WarningRing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WarningRing->SetGenerateOverlapEvents(false);
	WarningRing->SetCanEverAffectNavigation(false);
	WarningRing->SetCastShadow(false);
	WarningRing->bReceivesDecals = false;
	WarningRing->bAffectDistanceFieldLighting = false;
	WarningRing->SetVisibleInRayTracing(false);
	WarningRing->SetCullDistance(6000.f);
	WarningRing->SetVisibility(false);

	TrailVFX = CreateDefaultSubobject<UNiagaraComponent>(TEXT("TrailVFX"));
	TrailVFX->SetupAttachment(RootScene);
	TrailVFX->SetAutoActivate(false);
	TrailVFX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TrailVFX->SetCanEverAffectNavigation(false);
	TrailVFX->SetCastShadow(false);
	TrailVFX->bAffectDistanceFieldLighting = false;
	TrailVFX->SetVisibleInRayTracing(false);
	TrailVFX->SetCullDistance(6500.f);
	TrailVFX->SetBoundsScale(3.0f);

	BoulderLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("BoulderLight"));
	BoulderLight->SetupAttachment(RootScene);
	BoulderLight->SetMobility(EComponentMobility::Movable);
	BoulderLight->SetCastShadows(false);
	BoulderLight->SetCastVolumetricShadow(false);
	BoulderLight->SetUseInverseSquaredFalloff(false);
	BoulderLight->SetIntensityUnits(ELightUnits::Unitless);
	BoulderLight->SetLightFalloffExponent(7.2f);
	BoulderLight->SetInverseExposureBlend(0.76f);
	BoulderLight->SetIntensity(3.8f);
	BoulderLight->SetLightColor(FLinearColor(1.0f, 0.42f, 0.08f));
	BoulderLight->SetAttenuationRadius(520.f);
	BoulderLight->SetSourceRadius(16.f);
	BoulderLight->SetSoftSourceRadius(28.f);
	BoulderLight->SetSpecularScale(0.22f);
	BoulderLight->SetVolumetricScatteringIntensity(0.f);
	BoulderLight->SetMaxDrawDistance(4200.f);
	BoulderLight->SetVisibility(false);
}

void AGantrySlagBoulderProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, LaunchOrigin);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, LandingPoint);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, LandingNormal);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, TelegraphStartTime);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, LaunchTime);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, ImpactTime);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, BlastRadiusCm);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, ArcPeakHeightCm);
	DOREPLIFETIME(AGantrySlagBoulderProjectile, bDetonated);
}

void AGantrySlagBoulderProjectile::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	auto AddPath = [&Out](const TCHAR* P)
	{
		const FSoftObjectPath SP(P);
		if (SP.IsValid()) Out.AddUnique(SP);
	};
	AddPath(GantryAttackAssets::WarningZoneMatPath);
	AddPath(GantryAttackAssets::SlagBoulderMeshPath);
	AddPath(GantryAttackAssets::SlagBoulderMatPath);
	AddPath(GantryAttackAssets::SlagBoulderVFXPath);
	AddPath(MeteorSpellAssets::Impact);
	AddPath(MeteorSpellAssets::Scorch);
	AddPath(MeteorSpellAssets::HeatMaterial);
	AddPath(MeteorSpellAssets::CastSound);
	AddPath(MeteorSpellAssets::LandSound);
	AddPath(GantryAttackAssets::HotOilFilmMatPath);
	AddPath(GantryAttackAssets::HotOilSeaOfFirePath);
}

double AGantrySlagBoulderProjectile::ServerClock() const
{
	const UWorld* World = GetWorld();
	if (!World) return 0.0;
	const AGameStateBase* GS = World->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

FVector AGantrySlagBoulderProjectile::EvaluateArcPosition(float Alpha) const
{
	const float U = FMath::Clamp(Alpha, 0.f, 1.f);
	FVector Pos = FMath::Lerp(FVector(LaunchOrigin), FVector(LandingPoint), U);
	Pos.Z += ArcPeakHeightCm * 4.0f * U * (1.0f - U);
	return Pos;
}

FVector AGantrySlagBoulderProjectile::EvaluateArcVelocity(float Alpha, float DurationSec) const
{
	const float U = FMath::Clamp(Alpha, 0.f, 1.f);
	const float InvDur = 1.f / FMath::Max(0.15f, DurationSec);
	FVector Vel = (FVector(LandingPoint) - FVector(LaunchOrigin)) * InvDur;
	Vel.Z += ArcPeakHeightCm * 4.0f * (1.0f - 2.0f * U) * InvDur;
	return Vel;
}

void AGantrySlagBoulderProjectile::InitSlagBoulder(
	APawn* InBoss,
	const FVector& InLaunchOrigin,
	const FVector& InLandingPoint,
	const FVector& InLandingNormal,
	float InTelegraphLeadSec,
	float InFlightDurationSec,
	float InBlastRadiusCm,
	float InImpactDamage,
	float InBurnMagicAttack,
	float InOilRadiusCm,
	float InOilDurationSec)
{
	BossPawn = InBoss;
	BossController = InBoss ? InBoss->GetController() : nullptr;
	SetOwner(InBoss);
	SetInstigator(InBoss);
	if (InBoss && InBoss->ActorHasTag(TEXT("DevelopmentSpawned")))
	{
		Tags.AddUnique(TEXT("DevelopmentSpawned"));
	}

	LaunchOrigin = InLaunchOrigin;
	LandingPoint = InLandingPoint;
	LandingNormal = InLandingNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	BlastRadiusCm = FMath::Clamp(InBlastRadiusCm, 120.f, 460.f);
	ImpactDamage = FMath::Max(1.f, InImpactDamage);
	BurnMagicAttack = FMath::Max(1.f, InBurnMagicAttack);
	OilRadiusCm = FMath::Clamp(InOilRadiusCm, 120.f, 450.f);
	OilDurationSec = FMath::Max(1.0f, InOilDurationSec);

	const float Dist2D = FVector::Dist2D(InLaunchOrigin, InLandingPoint);
	ArcPeakHeightCm = FMath::Clamp(Dist2D * 0.38f + 190.f, 240.f, 520.f);

	const double Now = ServerClock();
	TelegraphStartTime = Now;
	LaunchTime = Now + FMath::Max(0.15f, InTelegraphLeadSec);
	ImpactTime = LaunchTime + FMath::Max(0.35f, InFlightDurationSec);
	bDetonated = false;

	SetActorLocation(InLaunchOrigin, false, nullptr, ETeleportType::TeleportPhysics);
	SetLifeSpan(FMath::Max(2.5f, InTelegraphLeadSec + InFlightDurationSec + 2.2f));
	SpinRate = FRotator(
		FMath::FRandRange(180.f, 320.f),
		FMath::FRandRange(-240.f, 240.f),
		FMath::FRandRange(-200.f, 200.f));
	ForceNetUpdate();
}

void AGantrySlagBoulderProjectile::EnsureVisualAssetsLoadedLocal()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	if (!RockMeshAsset)     RockMeshAsset     = LoadObject<UStaticMesh>(nullptr, GantryAttackAssets::SlagBoulderMeshPath);
	if (!RockMatAsset)      RockMatAsset      = LoadObject<UMaterialInterface>(nullptr, GantryAttackAssets::SlagBoulderMatPath);
	if (!WarningMatAsset)   WarningMatAsset   = ADemolisherBombProjectile::ResolveWarningZoneMaterial();
	if (!TrailSystemAsset)  TrailSystemAsset  = LoadObject<UNiagaraSystem>(nullptr, GantryAttackAssets::SlagBoulderVFXPath);
	if (!ImpactSystemAsset) ImpactSystemAsset = LoadObject<UNiagaraSystem>(nullptr, MeteorSpellAssets::Impact);
	if (!ShockwaveMatAsset) ShockwaveMatAsset = LoadObject<UMaterialInterface>(nullptr, MeteorSpellAssets::HeatMaterial);
	if (!LaunchSfxAsset)    LaunchSfxAsset    = LoadObject<USoundBase>(nullptr, MeteorSpellAssets::CastSound);
	if (!ImpactSfxAsset)    ImpactSfxAsset    = LoadObject<USoundBase>(nullptr, MeteorSpellAssets::LandSound);

	if (BoulderMesh)
	{
		if (RockMeshAsset && BoulderMesh->GetStaticMesh() != RockMeshAsset)
		{
			BoulderMesh->SetStaticMesh(RockMeshAsset);
		}
		if (RockMatAsset)
		{
			if (!BoulderMID)
			{
				BoulderMID = UMaterialInstanceDynamic::Create(RockMatAsset, this);
			}
			BoulderMesh->SetMaterial(0, BoulderMID ? static_cast<UMaterialInterface*>(BoulderMID) : RockMatAsset.Get());
		}
	}
	if (WarningRing && WarningMatAsset)
	{
		WarningRing->SetMaterial(0, WarningMatAsset);
	}
	if (TrailVFX && TrailSystemAsset && TrailVFX->GetAsset() != TrailSystemAsset)
	{
		TrailVFX->SetAsset(TrailSystemAsset);
	}
}

void AGantrySlagBoulderProjectile::UpdateFlightFXParamsLocal(const FVector& PrevPos, const FVector& CurPos, const FVector& Velocity, float DeltaSeconds)
{
	const FVector FlightDir = Velocity.GetSafeNormal(UE_SMALL_NUMBER, FVector(1.f, 0.f, -0.35f));
	const float Speed = FMath::Max(250.f, float(Velocity.Size()));
	if (BoulderMID)
	{
		BoulderMID->SetScalarParameterValue(TEXT("Heat"), 1.0f);
		BoulderMID->SetVectorParameterValue(TEXT("FlightDir"), FLinearColor(FlightDir.X, FlightDir.Y, FlightDir.Z, 0.f));
	}
	if (TrailVFX)
	{
		TrailVFX->SetVariableFloat(TEXT("User.Fade"), 1.0f);
		TrailVFX->SetVariableVec3(TEXT("User.FlightDirection"), FlightDir);
		TrailVFX->SetVariableFloat(TEXT("User.FlightSpeed"), Speed);
		TrailVFX->SetVariablePosition(TEXT("User.PreviousPosition"), PrevPos);
		TrailVFX->SetVariablePosition(TEXT("User.CurrentPosition"), CurPos);
	}
	if (BoulderMesh && DeltaSeconds > 0.f)
	{
		BoulderMesh->AddLocalRotation(SpinRate * DeltaSeconds);
	}
}

void AGantrySlagBoulderProjectile::EnsureWarningRingBuiltLocal()
{
	if (bWarningBuilt || !WarningRing || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	EnsureVisualAssetsLoadedLocal();
	if (!WarningMatAsset || LandingPoint.IsNearlyZero())
	{
		return;
	}
	bWarningBuilt = true;
	ADemolisherBombProjectile::BuildGroundWarningSurface(
		GetWorld(),
		this,
		FVector(LandingPoint),
		FVector(LandingNormal),
		true,
		BlastRadiusCm,
		WarningRing);
}

void AGantrySlagBoulderProjectile::SetupVisualPreviewForQA(const FVector& InLandingPoint, float InBlastRadiusCm, float InProgress, bool bShowFlyingBoulder)
{
	bQAPreviewMode = true;
	LandingPoint = InLandingPoint;
	LandingNormal = FVector::UpVector;
	BlastRadiusCm = InBlastRadiusCm;
	bWarningBuilt = false;
	EnsureVisualAssetsLoadedLocal();
	EnsureWarningRingBuiltLocal();
	if (WarningRing && WarningRing->IsVisible())
	{
		ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningRing, FMath::Clamp(InProgress, 0.f, 1.f), 0.72f, BlastRadiusCm);
	}
	if (bShowFlyingBoulder)
	{
		if (BoulderMesh)
		{
			BoulderMesh->SetVisibility(true);
			BoulderMesh->SetRelativeScale3D(FVector(0.92f));
		}
		if (BoulderLight)
		{
			BoulderLight->SetVisibility(true);
		}
		if (TrailVFX && TrailSystemAsset)
		{
			const FVector Pos = GetActorLocation();
			const FVector Dir = (InLandingPoint - Pos).GetSafeNormal(UE_SMALL_NUMBER, FVector(1.f, 0.f, -0.35f));
			TrailVFX->SetAsset(TrailSystemAsset);
			TrailVFX->SetAllowScalability(false);
			UpdateFlightFXParamsLocal(Pos - Dir * 24.f, Pos, Dir * 980.f, 0.f);
			TrailVFX->Activate(true);
		}
	}
}

void AGantrySlagBoulderProjectile::StepLivePreviewArcForQA(
	const FVector& InLaunchOrigin,
	const FVector& InLandingPoint,
	float InPeakHeightCm,
	float InAlpha,
	float InDeltaSeconds,
	float InBlastRadiusCm)
{
	bQAPreviewMode = true;
	LaunchOrigin = InLaunchOrigin;
	LandingPoint = InLandingPoint;
	LandingNormal = FVector::UpVector;
	ArcPeakHeightCm = InPeakHeightCm;
	BlastRadiusCm = InBlastRadiusCm;
	EnsureVisualAssetsLoadedLocal();
	EnsureWarningRingBuiltLocal();

	const FVector CurPos = EvaluateArcPosition(InAlpha);
	const FVector Vel = EvaluateArcVelocity(InAlpha, 0.92f);
	const FVector PrevPos = PrevFlightPos.IsNearlyZero() ? (CurPos - Vel * FMath::Max(InDeltaSeconds, 0.016f)) : PrevFlightPos;
	SetActorLocation(CurPos, false, nullptr, ETeleportType::TeleportPhysics);

	if (WarningRing && WarningRing->IsVisible())
	{
		const float RingProgress = FMath::Clamp(0.28f + InAlpha * 0.72f, 0.f, 1.f);
		ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningRing, RingProgress, 0.82f, BlastRadiusCm);
	}
	if (BoulderMesh)
	{
		BoulderMesh->SetVisibility(true);
		BoulderMesh->SetRelativeScale3D(FVector(0.92f));
	}
	if (BoulderLight)
	{
		BoulderLight->SetVisibility(true);
	}
	if (TrailVFX && TrailSystemAsset)
	{
		if (TrailVFX->GetAsset() != TrailSystemAsset)
		{
			TrailVFX->SetAsset(TrailSystemAsset);
		}
		TrailVFX->SetAllowScalability(false);
		UpdateFlightFXParamsLocal(PrevPos, CurPos, Vel, InDeltaSeconds);
		if (!TrailVFX->IsActive())
		{
			TrailVFX->Activate(true);
		}
	}
	PrevFlightPos = CurPos;
}

void AGantrySlagBoulderProjectile::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (BoulderMesh)  BoulderMesh->SetVisibility(false);
		if (WarningRing)  WarningRing->SetVisibility(false);
		if (TrailVFX)     { TrailVFX->DeactivateImmediate(); TrailVFX->SetVisibility(false); }
		if (BoulderLight) { BoulderLight->SetVisibility(false); BoulderLight->SetComponentTickEnabled(false); }
		return;
	}
	EnsureVisualAssetsLoadedLocal();
}

void AGantrySlagBoulderProjectile::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bQAPreviewMode)
	{
		return;
	}

	const double Now = ServerClock();

	// Authority detonation at exact scheduled ImpactTime
	if (HasAuthority() && !bDetonated && ImpactTime > 0.0 && Now >= ImpactTime)
	{
		DetonateAuthority();
		return;
	}

	if (bDetonated)
	{
		if (!bDetonationPresented)
		{
			PresentDetonationLocal();
		}
		return;
	}

	// Update live belly furnace origin right up to launch so boulders always erupt cleanly from winch_core!
	const bool bInFlight = (LaunchTime > 0.0 && ImpactTime > LaunchTime && Now >= LaunchTime);
	if (HasAuthority() && !bInFlight && LaunchTime > 0.0)
	{
		if (const ACharacter* BossChar = Cast<ACharacter>(BossPawn.Get()))
		{
			if (const USkeletalMeshComponent* Skel = BossChar->GetMesh(); Skel && Skel->DoesSocketExist(FName(TEXT("winch_core"))))
			{
				LaunchOrigin = Skel->GetSocketLocation(FName(TEXT("winch_core"))) + BossChar->GetActorForwardVector().GetSafeNormal2D() * 28.f;
				SetActorLocation(FVector(LaunchOrigin), false, nullptr, ETeleportType::TeleportPhysics);
			}
		}
	}
	if (bInFlight)
	{
		const float Alpha = FMath::Clamp(float((Now - LaunchTime) / (ImpactTime - LaunchTime)), 0.f, 1.f);
		const FVector CurPos = EvaluateArcPosition(Alpha);
		SetActorLocation(CurPos, false, nullptr, ETeleportType::TeleportPhysics);
	}

	// Client-only ground red circle + flying burning slag rock visuals
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}

	EnsureWarningRingBuiltLocal();
	if (WarningRing && WarningRing->IsVisible() && ImpactTime > TelegraphStartTime)
	{
		const float Progress = FMath::Clamp(float((Now - TelegraphStartTime) / (ImpactTime - TelegraphStartTime)), 0.f, 1.f);
		const float Urgency = bInFlight ? FMath::Lerp(0.45f, 0.95f, Progress) : 0.20f;
		ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningRing, Progress, Urgency, BlastRadiusCm);
	}

	if (bInFlight)
	{
		const float DurationSec = FMath::Max(0.20f, float(ImpactTime - LaunchTime));
		const float Alpha = FMath::Clamp(float((Now - LaunchTime) / DurationSec), 0.f, 1.f);
		const FVector CurPos = EvaluateArcPosition(Alpha);
		const FVector Vel = EvaluateArcVelocity(Alpha, DurationSec);
		const FVector PrevPos = PrevFlightPos.IsNearlyZero() ? CurPos : PrevFlightPos;
		if (!bLaunchPresented)
		{
			bLaunchPresented = true;
			if (BoulderMesh) BoulderMesh->SetVisibility(true);
			if (BoulderLight) BoulderLight->SetVisibility(true);
			if (TrailVFX && TrailSystemAsset)
			{
				TrailVFX->SetAsset(TrailSystemAsset);
				TrailVFX->SetRelativeScale3D(FVector(1.0f));
				UpdateFlightFXParamsLocal(CurPos, CurPos, Vel, 0.f);
				TrailVFX->Activate(true);
			}
			if (LaunchSfxAsset && (Now - LaunchTime) < 0.35)
			{
				ColdSteelSpatialAudio::PlayAtLocation(this, LaunchSfxAsset, FVector(LaunchOrigin), EColdSteelAudioTier::HeavyDefense, 0.78f, FMath::FRandRange(0.76f, 0.86f));
			}
		}
		UpdateFlightFXParamsLocal(PrevPos, CurPos, Vel, DeltaSeconds);
		PrevFlightPos = CurPos;
	}
}

void AGantrySlagBoulderProjectile::DetonateAuthority()
{
	if (!HasAuthority() || bDetonated)
	{
		return;
	}
	bDetonated = true;
	UWorld* World = GetWorld();
	const FVector GroundPos = FVector(LandingPoint);
	const FVector GroundNorm = FVector(LandingNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	SetActorLocation(GroundPos, false, nullptr, ETeleportType::TeleportPhysics);

	if (World)
	{
		APawn* Boss = BossPawn.Get();
		AActor* DamageCauser = Boss ? static_cast<AActor*>(Boss) : static_cast<AActor*>(this);

		// 1. Break or damage any player ice walls overlapping the molten crater
		TArray<FOverlapResult> WallHits;
		FCollisionQueryParams WallQ(SCENE_QUERY_STAT(GantrySlagIceWall), false, this);
		if (Boss) WallQ.AddIgnoredActor(Boss);
		World->OverlapMultiByChannel(WallHits, GroundPos, FQuat::Identity, ECC_WorldDynamic, FCollisionShape::MakeSphere(BlastRadiusCm), WallQ);
		TSet<AFPSIceWall*> SeenWalls;
		for (const FOverlapResult& Ov : WallHits)
		{
			if (AFPSIceWall* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !SeenWalls.Contains(Wall))
			{
				SeenWalls.Add(Wall);
				UGameplayStatics::ApplyDamage(Wall, ImpactDamage * 1.4f, BossController.Get(), DamageCauser, UFireMagicDamage::StaticClass());
			}
		}

		// 2. AoE Fire Magic Damage + 1 stack of Burn to living opponents inside the red warning circle!
		TArray<APawn*> Candidates;
		MonsterTargeting::GatherAreaOpponents(World, GroundPos, BlastRadiusCm + 45.f, Candidates);
		for (APawn* Victim : Candidates)
		{
			if (!IsValid(Victim) || Victim == Boss || !MonsterTargeting::IsLivingOpponent(Victim))
			{
				continue;
			}
			const FVector VicLoc = Victim->GetActorLocation();
			const float Dist2D = FVector::Dist2D(GroundPos, VicLoc);
			if (Dist2D > BlastRadiusCm || FMath::Abs(VicLoc.Z - GroundPos.Z) > 195.f)
			{
				continue;
			}
			const float DistAlpha = FMath::Clamp((Dist2D - BlastRadiusCm * 0.55f) / FMath::Max(1.f, BlastRadiusCm * 0.45f), 0.f, 1.f);
			const float ScaledDmg = ImpactDamage * FMath::Lerp(1.0f, 0.70f, DistAlpha);
			UGameplayStatics::ApplyDamage(
				Victim,
				ScaledDmg,
				BossController.Get(),
				DamageCauser,
				UFireMagicDamage::StaticClass());

			// Always apply exact 1 stack of Burn on boulder impact (unless status-immune)!
			if (MonsterTargeting::IsLivingOpponent(Victim))
			{
				UCombatStatusFormula::GetOrAdd(Victim)->AddBurn(DamageCauser, BurnMagicAttack, 1, 5.f);
			}
		}

		// 3. Spawn approved 8.0s Village Hot Oil burning ground (reusing M_OilFilm + NS_OilSeaOfFire + audio)!
		//    Players/allies stepping on it receive +1 stack of Burn every 0.5s!
		const FTransform OilSpawnT(FRotator::ZeroRotator, GroundPos);
		if (AVillageOilField* OilField = World->SpawnActorDeferred<AVillageOilField>(
			AVillageOilField::StaticClass(),
			OilSpawnT,
			Boss ? Boss->GetOwner() : GetOwner(),
			Boss,
			ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			OilField->ConfigureBossSlagBurnField(
				GroundPos,
				OilRadiusCm,
				OilDurationSec,
				10.f,   // Light fire contact tick alongside Burn DoT
				0.5f,   // Exact 0.5s per Burn stack!
				1,      // +1 Burn stack per 0.5s!
				BurnMagicAttack,
				Boss);
			if (ActorHasTag(TEXT("DevelopmentSpawned")))
			{
				OilField->Tags.AddUnique(TEXT("DevelopmentSpawned"));
			}
			UGameplayStatics::FinishSpawningActor(OilField, OilSpawnT);
		}
	}

	PresentDetonationLocal();
	SetLifeSpan(1.35f);
	ForceNetUpdate();
}

void AGantrySlagBoulderProjectile::OnRep_Detonated()
{
	if (bDetonated && !bDetonationPresented)
	{
		PresentDetonationLocal();
	}
}

void AGantrySlagBoulderProjectile::PresentDetonationLocal()
{
	if (bDetonationPresented)
	{
		return;
	}
	bDetonationPresented = true;

	if (BoulderMesh)  BoulderMesh->SetVisibility(false);
	if (WarningRing)  WarningRing->SetVisibility(false);
	if (BoulderLight) BoulderLight->SetVisibility(false);
	if (TrailVFX)
	{
		TrailVFX->SetVariableFloat(TEXT("User.Fade"), 0.0f);
		TrailVFX->Deactivate();
	}

	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}

	UWorld* World = GetWorld();
	if (!World || World->bIsTearingDown)
	{
		return;
	}
	// Late-joining clients arriving well after impact suppress stale explosion audio/shake/burst!
	if (ImpactTime > 0.0 && (ServerClock() - ImpactTime) > 0.50)
	{
		return;
	}
	EnsureVisualAssetsLoadedLocal();

	const FVector Origin = FVector(LandingPoint);
	const FVector Normal = FVector(LandingNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FRotator Rot = FRotationMatrix::MakeFromZ(Normal).Rotator();

	if (ImpactSystemAsset)
	{
		const float Scale = FMath::Clamp(BlastRadiusCm / 260.f, 0.55f, 1.35f) * 0.72f;
		if (UNiagaraComponent* FX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, ImpactSystemAsset, Origin + Normal * 8.f, Rot, FVector(Scale), true, true, ENCPoolMethod::AutoRelease))
		{
			UThermalTargetSubsystem::RegisterFire(FX, FVector(45.f, 45.f, 65.f) * Scale, FVector(0.f, 0.f, 22.f), 0.75f);
		}
	}
	if (ShockwaveMatAsset)
	{
		if (AFireballShockwave* Wave = World->SpawnActor<AFireballShockwave>(Origin + Normal * 4.f, Rot))
		{
			Wave->Setup(ShockwaveMatAsset, BlastRadiusCm, true);
		}
	}
	if (ADemolisherScorchMark* Scorch = World->SpawnActor<ADemolisherScorchMark>(Origin, FRotator::ZeroRotator))
	{
		Scorch->InitScorch(Origin, Normal, BlastRadiusCm, false);
	}
	if (auto* GrassDeform = World->GetSubsystem<UGrassDeformSubsystem>())
	{
		GrassDeform->AddImpulse(Origin, BlastRadiusCm * 1.1f, 0.85f, 900.f);
	}
	if (ImpactSfxAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSfxAsset, Origin, EColdSteelAudioTier::HeavyDefense, 0.95f, FMath::FRandRange(0.84f, 0.96f));
	}
	GantryAttackAssets::TriggerLocalCameraShake(World, Origin, 760.f, 0.58f);
}

// ============================================================================
// AGantryEmpoweredFireball (1.50s Pure-Volumetric Left-Hand Charge -> Giant Fireball + 3 Burn!)
// ============================================================================
AGantryEmpoweredFireball::AGantryEmpoweredFireball()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(40.f);
	SetCanBeDamaged(false);

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	CoreVFX = CreateDefaultSubobject<UNiagaraComponent>(TEXT("CoreVFX"));
	CoreVFX->SetupAttachment(RootScene);
	CoreVFX->SetAutoActivate(false);
	CoreVFX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CoreVFX->SetCastShadow(false);
	CoreVFX->bAffectDistanceFieldLighting = false;
	CoreVFX->SetVisibleInRayTracing(false);
	CoreVFX->SetCullDistance(7000.f);
	CoreVFX->SetBoundsScale(4.0f);

	ChargeVortexVFX = CreateDefaultSubobject<UNiagaraComponent>(TEXT("ChargeVortexVFX"));
	ChargeVortexVFX->SetupAttachment(RootScene);
	ChargeVortexVFX->SetAutoActivate(false);
	ChargeVortexVFX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ChargeVortexVFX->SetCastShadow(false);
	ChargeVortexVFX->bAffectDistanceFieldLighting = false;
	ChargeVortexVFX->SetVisibleInRayTracing(false);
	ChargeVortexVFX->SetCullDistance(7000.f);
	ChargeVortexVFX->SetBoundsScale(4.0f);

	TrailVFX = CreateDefaultSubobject<UNiagaraComponent>(TEXT("TrailVFX"));
	TrailVFX->SetupAttachment(RootScene);
	TrailVFX->SetAutoActivate(false);
	TrailVFX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TrailVFX->SetCastShadow(false);
	TrailVFX->bAffectDistanceFieldLighting = false;
	TrailVFX->SetVisibleInRayTracing(false);
	TrailVFX->SetCullDistance(7000.f);
	TrailVFX->SetBoundsScale(4.0f);

	OrbLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("OrbLight"));
	OrbLight->SetupAttachment(RootScene);
	OrbLight->SetMobility(EComponentMobility::Movable);
	OrbLight->SetCastShadows(false);
	OrbLight->SetCastVolumetricShadow(false);
	OrbLight->SetUseInverseSquaredFalloff(false);
	OrbLight->SetIntensityUnits(ELightUnits::Unitless);
	OrbLight->SetLightFalloffExponent(7.0f);
	OrbLight->SetInverseExposureBlend(0.76f);
	OrbLight->SetLightColor(FLinearColor(1.0f, 0.44f, 0.09f));
	OrbLight->SetAttenuationRadius(520.f);
	OrbLight->SetSourceRadius(24.f);
	OrbLight->SetSoftSourceRadius(42.f);
	OrbLight->SetSpecularScale(0.24f);
	OrbLight->SetIntensity(0.f);
	OrbLight->SetVolumetricScatteringIntensity(0.f);
	OrbLight->SetMaxDrawDistance(4800.f);
	OrbLight->MaxDistanceFadeRange = 600.f;

	ChargeAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("ChargeAudio"));
	ChargeAudio->SetupAttachment(RootScene);
	ChargeAudio->bAutoActivate = false;
	ChargeAudio->bAutoDestroy = false;
	ChargeAudio->bOverrideAttenuation = true;
	ChargeAudio->AttenuationOverrides.bAttenuate = true;
	ChargeAudio->AttenuationOverrides.bSpatialize = true;
	ChargeAudio->AttenuationOverrides.FalloffDistance = 2400.f;
}

void AGantryEmpoweredFireball::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AGantryEmpoweredFireball, ShooterBoss);
	DOREPLIFETIME(AGantryEmpoweredFireball, MuzzleSocketName);
	DOREPLIFETIME(AGantryEmpoweredFireball, ChargeStartServerTime);
	DOREPLIFETIME(AGantryEmpoweredFireball, ChargeDurationSec);
	DOREPLIFETIME(AGantryEmpoweredFireball, LaunchServerTime);
	DOREPLIFETIME(AGantryEmpoweredFireball, LaunchOrigin);
	DOREPLIFETIME(AGantryEmpoweredFireball, LaunchVelocity);
	DOREPLIFETIME(AGantryEmpoweredFireball, GravityCmS2);
	DOREPLIFETIME(AGantryEmpoweredFireball, MaxRangeCm);
	DOREPLIFETIME(AGantryEmpoweredFireball, ExplosionRadiusCm);
	DOREPLIFETIME(AGantryEmpoweredFireball, NetExplodePoint);
	DOREPLIFETIME(AGantryEmpoweredFireball, NetExplodeNormal);
	DOREPLIFETIME(AGantryEmpoweredFireball, bNetSurfaceHit);
	DOREPLIFETIME(AGantryEmpoweredFireball, bLaunched);
	DOREPLIFETIME(AGantryEmpoweredFireball, bFinished);
}

void AGantryEmpoweredFireball::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	auto AddPath = [&Out](const TCHAR* P)
	{
		const FSoftObjectPath SP(P);
		if (SP.IsValid()) Out.AddUnique(SP);
	};
	AddPath(GantryAttackAssets::FireballChargeVortexPath);
	AddPath(GantryAttackAssets::FireballCorePath);
	AddPath(GantryAttackAssets::FireballTrailPath);
	AddPath(GantryAttackAssets::FireballImpactPath);
	AddPath(GantryAttackAssets::FireballWaveMatPath);
	AddPath(GantryAttackAssets::FireballImpactSfxPath);
	AddPath(GantryAttackAssets::FireballMoltenUpgradePath);
	AddPath(MeteorSpellAssets::BurnSound);
	AddPath(MeteorSpellAssets::CastSound);
	AddPath(MeteorSpellAssets::Scorch);
}

double AGantryEmpoweredFireball::ServerClock() const
{
	const UWorld* World = GetWorld();
	if (!World) return 0.0;
	const AGameStateBase* GS = World->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

FVector AGantryEmpoweredFireball::ResolveMuzzleWorldLocation() const
{
	const APawn* Boss = ShooterBoss.Get();
	if (!Boss)
	{
		return GetActorLocation();
	}
	const FVector Fwd = Boss->GetActorForwardVector().GetSafeNormal2D();
	if (const ACharacter* BossChar = Cast<ACharacter>(Boss))
	{
		if (const USkeletalMeshComponent* Skel = BossChar->GetMesh(); Skel && Skel->DoesSocketExist(MuzzleSocketName))
		{
			return Skel->GetSocketLocation(MuzzleSocketName) + Fwd * 34.f;
		}
	}
	return Boss->GetActorLocation() + Fwd * 195.f + FVector(0.f, 0.f, 52.f);
}

FRotator AGantryEmpoweredFireball::ResolveMuzzleWorldRotation() const
{
	if (const APawn* Boss = ShooterBoss.Get())
	{
		return Boss->GetActorForwardVector().GetSafeNormal2D().Rotation();
	}
	return GetActorRotation();
}

void AGantryEmpoweredFireball::EnsureVisualAssetsLoadedLocal()
{
	if (bAssetsAttached || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bAssetsAttached = true;

	CoreSystemAsset      = LoadObject<UNiagaraSystem>(nullptr, GantryAttackAssets::FireballCorePath);
	ChargeVortexAsset    = LoadObject<UNiagaraSystem>(nullptr, GantryAttackAssets::FireballChargeVortexPath);
	UpgradeFlareAsset    = LoadObject<UNiagaraSystem>(nullptr, GantryAttackAssets::FireballMoltenUpgradePath);
	TrailSystemAsset     = LoadObject<UNiagaraSystem>(nullptr, GantryAttackAssets::FireballTrailPath);
	ExplosionSystemAsset = LoadObject<UNiagaraSystem>(nullptr, GantryAttackAssets::FireballImpactPath);
	ShockwaveMatAsset    = LoadObject<UMaterialInterface>(nullptr, GantryAttackAssets::FireballWaveMatPath);
	ChargeLoopSfxAsset   = LoadObject<USoundBase>(nullptr, MeteorSpellAssets::BurnSound);
	LaunchCastSfxAsset   = LoadObject<USoundBase>(nullptr, MeteorSpellAssets::CastSound);
	ImpactSfxAsset       = LoadObject<USoundBase>(nullptr, GantryAttackAssets::FireballImpactSfxPath);

	if (CoreVFX && CoreSystemAsset)
	{
		CoreVFX->SetAsset(CoreSystemAsset);
		CoreVFX->SetVariableFloat(TEXT("User.Flight"), bLaunched ? 1.f : 0.f);
		CoreVFX->SetVariableFloat(TEXT("User.FlightAge"), 0.f);
		CoreVFX->SetRelativeScale3D(FVector(0.45f));
		if (!bFinished)
		{
			CoreVFX->Activate(true);
			UThermalTargetSubsystem::RegisterFire(CoreVFX, FVector(52.f));
		}
	}
	if (ChargeVortexVFX && ChargeVortexAsset)
	{
		ChargeVortexVFX->SetAsset(ChargeVortexAsset);
		ChargeVortexVFX->SetRelativeScale3D(FVector(1.0f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.ChargeAlpha"), 0.15f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Flight"), bLaunched ? 1.f : 0.f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Scale"), 1.05f);
		if (!bFinished)
		{
			ChargeVortexVFX->Activate(true);
		}
	}
	if (TrailVFX && TrailSystemAsset)
	{
		TrailVFX->SetAsset(TrailSystemAsset);
		TrailVFX->SetRelativeScale3D(FVector(1.0f));
	}
	if (ChargeAudio && ChargeLoopSfxAsset && !bLaunched && !bFinished && !bQAPreviewMode)
	{
		ChargeAudio->SetSound(ChargeLoopSfxAsset);
		ChargeAudio->SetVolumeMultiplier(0.75f);
		ChargeAudio->SetPitchMultiplier(0.85f);
		ChargeAudio->Play();
	}
}

void AGantryEmpoweredFireball::BeginChargeAttached(
	APawn* InBoss,
	FName InMuzzleSocket,
	float InChargeDurationSec,
	float InMagicDamage,
	float InExplosionRadiusCm,
	float InBurnMagicAttack,
	int32 InBurnStacks)
{
	ShooterBoss = InBoss;
	BossController = InBoss ? InBoss->GetController() : nullptr;
	MuzzleSocketName = InMuzzleSocket;
	ChargeDurationSec = FMath::Max(0.25f, InChargeDurationSec);
	MagicDamage = FMath::Max(1.f, InMagicDamage);
	ExplosionRadiusCm = FMath::Clamp(InExplosionRadiusCm, 160.f, 520.f);
	BurnMagicAttack = FMath::Max(1.f, InBurnMagicAttack);
	BurnStacks = FMath::Clamp(InBurnStacks, 1, 6);
	ChargeStartServerTime = ServerClock();
	bLaunched = false;
	bFinished = false;

	SetOwner(InBoss);
	SetInstigator(InBoss);
	if (InBoss)
	{
		AddTickPrerequisiteActor(InBoss);
		if (InBoss->ActorHasTag(TEXT("DevelopmentSpawned")))
		{
			Tags.AddUnique(TEXT("DevelopmentSpawned"));
		}
	}

	const FVector MuzzleLoc = ResolveMuzzleWorldLocation();
	SetActorLocation(MuzzleLoc, false, nullptr, ETeleportType::TeleportPhysics);
	SetLifeSpan(ChargeDurationSec + 6.0f);
	ForceNetUpdate();
}

void AGantryEmpoweredFireball::LaunchAtTargetAuthority(APawn* TargetPawn)
{
	if (!HasAuthority() || bLaunched || bFinished)
	{
		return;
	}
	const FVector Origin = ResolveMuzzleWorldLocation();
	SetActorLocation(Origin, false, nullptr, ETeleportType::TeleportPhysics);

	APawn* Boss = ShooterBoss.Get();
	FVector AimPoint = Origin + (Boss ? Boss->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector) * 1400.f;
	if (IsValid(TargetPawn))
	{
		FVector ChestTarget = TargetPawn->GetActorLocation();
		if (const ACharacter* TargetChar = Cast<ACharacter>(TargetPawn))
		{
			ChestTarget.Z += 12.f;
		}
		AimPoint = Boss
			? MonsterSpellAim::LaunchAim(Boss, TargetPawn, Origin, ChestTarget, GantryAttackAssets::FireballSpeedCmS, MaxRangeCm, GravityCmS2)
			: ChestTarget;
	}

	// Solve ballistic launch direction from Origin -> AimPoint under gentle GravityCmS2
	const FVector Delta = AimPoint - Origin;
	const float Dist = FMath::Max(80.f, float(Delta.Size()));
	const float EstFlightT = FMath::Clamp(Dist / GantryAttackAssets::FireballSpeedCmS, 0.05f, 2.2f);
	FVector AimDir = (Delta + FVector(0.f, 0.f, 0.5f * GravityCmS2 * EstFlightT * EstFlightT)).GetSafeNormal();
	if (AimDir.IsNearlyZero())
	{
		AimDir = Boss ? Boss->GetActorForwardVector() : FVector::ForwardVector;
	}

	LaunchOrigin = Origin;
	LaunchVelocity = AimDir * GantryAttackAssets::FireballSpeedCmS;
	LaunchServerTime = ServerClock();
	DistanceTravelled = 0.f;
	FlightAge = 0.f;
	bLaunched = true;

	SetActorRotation(AimDir.Rotation());
	PresentLaunchLocal();
	ForceNetUpdate();
}

void AGantryEmpoweredFireball::CancelBeforeLaunchAuthority()
{
	if (!HasAuthority() || bLaunched)
	{
		return;
	}
	Destroy();
}

void AGantryEmpoweredFireball::SetupVisualPreviewForQA(const FVector& InLocation, float InChargeAlpha)
{
	bQAPreviewMode = true;
	SetActorLocation(InLocation, false, nullptr, ETeleportType::TeleportPhysics);
	EnsureVisualAssetsLoadedLocal();
	UpdateChargeVisualsLocal(0.016f, FMath::Clamp(InChargeAlpha, 0.f, 1.f));
	for (UNiagaraComponent* FX : { CoreVFX.Get(), ChargeVortexVFX.Get() })
	{
		if (FX)
		{
			FX->SetAllowScalability(false);
			if (!FX->IsActive())
			{
				FX->Activate(true);
			}
		}
	}
}

void AGantryEmpoweredFireball::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (CoreVFX)         { CoreVFX->DeactivateImmediate(); CoreVFX->SetVisibility(false); }
		if (ChargeVortexVFX) { ChargeVortexVFX->DeactivateImmediate(); ChargeVortexVFX->SetVisibility(false); }
		if (TrailVFX)        { TrailVFX->DeactivateImmediate(); TrailVFX->SetVisibility(false); }
		if (OrbLight)        { OrbLight->SetVisibility(false); OrbLight->SetComponentTickEnabled(false); }
		if (ChargeAudio)     ChargeAudio->Stop();
		return;
	}
	EnsureVisualAssetsLoadedLocal();
	ClientPrevPos = GetActorLocation();
	if (bFinished)
	{
		bExplosionPresented = true;
		if (CoreVFX)         CoreVFX->DeactivateImmediate();
		if (ChargeVortexVFX) ChargeVortexVFX->DeactivateImmediate();
		if (TrailVFX)        TrailVFX->DeactivateImmediate();
		if (OrbLight)        OrbLight->SetVisibility(false);
		if (ChargeAudio)     ChargeAudio->Stop();
	}
	else if (bLaunched && !bLaunchPresented)
	{
		PresentLaunchLocal();
	}
}

void AGantryEmpoweredFireball::EndPlay(const EEndPlayReason::Type Reason)
{
	if (ChargeAudio)
	{
		ChargeAudio->Stop();
	}
	Super::EndPlay(Reason);
}

void AGantryEmpoweredFireball::UpdateChargeVisualsLocal(float DeltaSeconds, float ChargeAlpha)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	const float Smooth = ChargeAlpha * ChargeAlpha * (3.0f - 2.0f * ChargeAlpha);
	const float Pulse = 1.0f + 0.05f * FMath::Sin(float(ServerClock()) * 20.0f) * ChargeAlpha;
	const float CoreScale = FMath::Lerp(0.42f, GantryAttackAssets::FireballCoreVisualScale, Smooth) * Pulse;

	if (CoreVFX)
	{
		CoreVFX->SetRelativeScale3D(FVector(CoreScale));
		CoreVFX->SetVariableFloat(TEXT("User.Flight"), 0.f);
		CoreVFX->SetVariableFloat(TEXT("User.FlightAge"), 0.f);
	}
	if (ChargeVortexVFX)
	{
		ChargeVortexVFX->SetRelativeScale3D(FVector(1.0f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.ChargeAlpha"), FMath::Clamp(Smooth, 0.08f, 1.0f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Flight"), 0.f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Scale"), 1.18f * Pulse);
	}
	if (OrbLight)
	{
		OrbLight->SetVisibility(true);
		OrbLight->SetAttenuationRadius(FMath::Lerp(320.f, 540.f, Smooth));
		OrbLight->SetIntensity(FMath::Lerp(1.4f, 5.0f, Smooth) * Pulse);
	}
	if (ChargeAudio && ChargeAudio->IsPlaying())
	{
		ChargeAudio->SetPitchMultiplier(FMath::Lerp(0.85f, 1.48f, ChargeAlpha));
		ChargeAudio->SetVolumeMultiplier(FMath::Lerp(0.55f, 1.05f, ChargeAlpha));
	}

	// Late-charge warning surge at 75% (0.375s before launch!) so players see the imminent release!
	if (!bLateChargeFlareFired && !bQAPreviewMode && ChargeAlpha >= 0.75f)
	{
		bLateChargeFlareFired = true;
		if (UpgradeFlareAsset)
		{
			if (UNiagaraComponent* Flare = UNiagaraFunctionLibrary::SpawnSystemAttached(
				UpgradeFlareAsset, RootScene, NAME_None, FVector::ZeroVector, FRotator::ZeroRotator,
				EAttachLocation::KeepRelativeOffset, true, true, ENCPoolMethod::AutoRelease))
			{
				Flare->SetVariableFloat(TEXT("User.Scale"), 1.65f);
			}
		}
	}
}

void AGantryEmpoweredFireball::UpdateFlightVisualsLocal(float DeltaSeconds, const FVector& PrevPos, const FVector& CurPos, const FVector& Vel)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	const float Pulse = 1.0f + 0.04f * FMath::Sin(FlightAge * 24.0f);
	const float FullCoreScale = GantryAttackAssets::FireballCoreVisualScale * 1.06f * Pulse;
	if (CoreVFX)
	{
		CoreVFX->SetRelativeScale3D(FVector(FullCoreScale));
		CoreVFX->SetVariableFloat(TEXT("User.Flight"), 1.f);
		CoreVFX->SetVariableFloat(TEXT("User.FlightAge"), FlightAge);
	}
	if (ChargeVortexVFX)
	{
		ChargeVortexVFX->SetRelativeScale3D(FVector(1.0f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.ChargeAlpha"), 1.0f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Flight"), 1.f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Scale"), 1.24f * Pulse);
	}
	if (TrailVFX && TrailVFX->IsActive())
	{
		TrailVFX->SetVariableFloat(TEXT("User.Fade"), 1.0f);
		TrailVFX->SetVariableVec3(TEXT("User.FlightDirection"), Vel.GetSafeNormal());
		TrailVFX->SetVariableFloat(TEXT("User.FlightSpeed"), float(Vel.Size()));
		TrailVFX->SetVariablePosition(TEXT("User.PreviousPosition"), PrevPos);
		TrailVFX->SetVariablePosition(TEXT("User.CurrentPosition"), CurPos);
	}
	if (OrbLight)
	{
		OrbLight->SetIntensity(5.8f * Pulse);
	}
}

void AGantryEmpoweredFireball::PresentLaunchLocal()
{
	if (bLaunchPresented)
	{
		return;
	}
	bLaunchPresented = true;
	if (ChargeAudio)
	{
		ChargeAudio->Stop();
	}
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	EnsureVisualAssetsLoadedLocal();

	const FVector Pos = GetActorLocation();
	if (TrailVFX && TrailSystemAsset)
	{
		TrailVFX->SetAsset(TrailSystemAsset);
		TrailVFX->SetVariableFloat(TEXT("User.Fade"), 1.0f);
		TrailVFX->SetVariableVec3(TEXT("User.FlightDirection"), GetActorForwardVector());
		TrailVFX->SetVariableFloat(TEXT("User.FlightSpeed"), GantryAttackAssets::FireballSpeedCmS);
		TrailVFX->SetVariablePosition(TEXT("User.PreviousPosition"), Pos);
		TrailVFX->SetVariablePosition(TEXT("User.CurrentPosition"), Pos);
		TrailVFX->Activate(true);
	}
	if (UpgradeFlareAsset && GetWorld())
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			GetWorld(), UpgradeFlareAsset, Pos, GetActorRotation(), FVector(1.65f), true, true, ENCPoolMethod::AutoRelease);
	}
	if (LaunchCastSfxAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, LaunchCastSfxAsset, Pos, EColdSteelAudioTier::HeavyDefense, 1.15f, 0.72f);
	}
	if (ImpactSfxAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSfxAsset, Pos, EColdSteelAudioTier::HeavyDefense, 0.58f, 0.76f);
	}
	ClientPrevPos = Pos;
}

void AGantryEmpoweredFireball::OnRep_Launched()
{
	if (bLaunched && !bLaunchPresented)
	{
		PresentLaunchLocal();
	}
}

void AGantryEmpoweredFireball::OnRep_Finished()
{
	if (bFinished && !bExplosionPresented)
	{
		PresentExplosionLocal();
	}
}

void AGantryEmpoweredFireball::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bQAPreviewMode)
	{
		return;
	}

	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);

	// Post-explosion brief light fade
	if (bFinished)
	{
		if (!bExplosionPresented)
		{
			PresentExplosionLocal();
		}
		if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer() && OrbLight)
		{
			ImpactAge += Dt;
			const float Fade = FMath::Exp(-ImpactAge * 16.f) * FMath::Clamp((0.28f - ImpactAge) / 0.07f, 0.f, 1.f);
			OrbLight->SetIntensity(ImpactLightPeak * Fade);
			if (ImpactAge >= 0.30f)
			{
				OrbLight->SetIntensity(0.f);
				OrbLight->SetVisibility(false);
				SetActorTickEnabled(false);
			}
		}
		return;
	}

	// Phase 1: 1.50s Attached Aim & Charge on Boss's Left Crusher Muzzle!
	if (!bLaunched)
	{
		if (HasAuthority() && !IsValid(ShooterBoss.Get()))
		{
			Destroy();
			return;
		}
		const FVector MuzzleLoc = ResolveMuzzleWorldLocation();
		const FRotator MuzzleRot = ResolveMuzzleWorldRotation();
		SetActorLocationAndRotation(MuzzleLoc, MuzzleRot, false, nullptr, ETeleportType::TeleportPhysics);
		if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
		{
			EnsureVisualAssetsLoadedLocal();
			const float ChargeAlpha = FMath::Clamp(float((ServerClock() - ChargeStartServerTime) / FMath::Max(0.1f, ChargeDurationSec)), 0.f, 1.f);
			UpdateChargeVisualsLocal(Dt, ChargeAlpha);
		}
		return;
	}

	// Phase 2: Flying Giant Empowered Fireball
	FlightAge += Dt;
	if (!HasAuthority())
	{
		if (!bLaunchPresented)
		{
			PresentLaunchLocal();
		}
		const FVector CurPos = GetActorLocation();
		const FVector PrevPos = ClientPrevPos.IsNearlyZero() ? CurPos : ClientPrevPos;
		const FVector Vel = (Dt > 1e-4f && (CurPos - PrevPos).SizeSquared() > 1.f)
			? ((CurPos - PrevPos) / Dt)
			: FVector(LaunchVelocity);
		if (!Vel.IsNearlyZero())
		{
			SetActorRotation(Vel.Rotation());
		}
		UpdateFlightVisualsLocal(Dt, PrevPos, CurPos, Vel);
		ClientPrevPos = CurPos;
		return;
	}

	// Server Authoritative Ballistic Sweep (34 cm collision sphere!)
	UWorld* World = GetWorld();
	if (!World)
	{
		Destroy();
		return;
	}

	const FVector PrevPos = GetActorLocation();
	const FVector Vel = FVector(LaunchVelocity) + FVector(0.f, 0.f, -GravityCmS2 * FlightAge);
	const FVector NextPos = FVector(LaunchOrigin)
		+ FVector(LaunchVelocity) * FlightAge
		+ FVector(0.f, 0.f, -0.5f * GravityCmS2 * FlightAge * FlightAge);

	FCollisionQueryParams Query(SCENE_QUERY_STAT(GantryEmpoweredFireballSweep), false, this);
	if (ShooterBoss) Query.AddIgnoredActor(ShooterBoss);
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	Objects.AddObjectTypesToQuery(ECC_Pawn);
	Objects.AddObjectTypesToQuery(ECC_PhysicsBody);

	TArray<FHitResult> Hits;
	RangedAttackQuery::SweepObjects(
		World,
		ShooterBoss.Get(),
		Hits,
		PrevPos,
		NextPos,
		FQuat::Identity,
		Objects,
		FCollisionShape::MakeSphere(GantryAttackAssets::FireballSweepRadiusCm),
		Query);

	FHitResult BestHit;
	bool bBlocked = false;
	for (const FHitResult& H : Hits)
	{
		const UPrimitiveComponent* Comp = H.GetComponent();
		const AActor* HitActor = H.GetActor();
		if (!Comp || !HitActor || HitActor == this || HitActor == ShooterBoss.Get())
		{
			continue;
		}
		if (const APawn* HitPawn = Cast<APawn>(HitActor))
		{
			// Ignore allied monsters so trash mobs never prematurely block Boss's giant fireball!
			if (!MonsterTargeting::IsOpponentPawn(HitPawn))
			{
				continue;
			}
		}
		else if (const AFPSIceWall* Wall = Cast<AFPSIceWall>(HitActor))
		{
			if (!Wall->IsSolid())
			{
				continue;
			}
		}
		else if (Comp->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block)
		{
			continue;
		}

		if (!bBlocked || H.Time < BestHit.Time)
		{
			BestHit = H;
			bBlocked = true;
		}
	}

	const FVector FinalPos = bBlocked ? FVector(BestHit.Location) : NextPos;
	SetActorLocation(FinalPos, false, nullptr, ETeleportType::TeleportPhysics);
	if (!Vel.IsNearlyZero())
	{
		SetActorRotation(Vel.Rotation());
	}
	DistanceTravelled += FVector::Dist(PrevPos, FinalPos);
	UpdateFlightVisualsLocal(Dt, PrevPos, FinalPos, Vel);

	if (bBlocked)
	{
		ExplodeAuthority(&BestHit);
	}
	else if (DistanceTravelled >= MaxRangeCm || FlightAge >= 3.2f)
	{
		ExplodeAuthority(nullptr);
	}
}

void AGantryEmpoweredFireball::ExplodeAuthority(const FHitResult* Hit)
{
	if (!HasAuthority() || bFinished)
	{
		return;
	}
	bFinished = true;
	const FVector Contact = Hit ? FVector(Hit->ImpactPoint) : GetActorLocation();
	const FVector Normal = Hit ? FVector(Hit->ImpactNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector) : FVector::UpVector;
	NetExplodePoint = Contact;
	NetExplodeNormal = Normal;
	bNetSurfaceHit = (Hit != nullptr);

	if (UWorld* World = GetWorld())
	{
		APawn* Boss = ShooterBoss.Get();
		AActor* DamageCauser = Boss ? static_cast<AActor*>(Boss) : static_cast<AActor*>(this);

		// 1. Blast any blocking player Ice Wall inside explosion radius
		TArray<FOverlapResult> WallHits;
		FCollisionQueryParams WallQ(SCENE_QUERY_STAT(GantryFireballIceWall), false, this);
		if (Boss) WallQ.AddIgnoredActor(Boss);
		World->OverlapMultiByChannel(WallHits, Contact, FQuat::Identity, ECC_WorldDynamic, FCollisionShape::MakeSphere(ExplosionRadiusCm), WallQ);
		TSet<AFPSIceWall*> SeenWalls;
		for (const FOverlapResult& Ov : WallHits)
		{
			if (AFPSIceWall* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !SeenWalls.Contains(Wall))
			{
				SeenWalls.Add(Wall);
				UGameplayStatics::ApplyDamage(Wall, MagicDamage * 1.6f, BossController.Get(), DamageCauser, UFireMagicDamage::StaticClass());
			}
		}

		// 2. Massive Fire Magic AoE Damage (`UFireMagicDamage`) + exact 3 stacks of Burn!
		TArray<APawn*> Candidates;
		MonsterTargeting::GatherAreaOpponents(World, Contact, ExplosionRadiusCm + 60.f, Candidates);
		for (APawn* Victim : Candidates)
		{
			if (!IsValid(Victim) || Victim == Boss || !MonsterTargeting::IsLivingOpponent(Victim))
			{
				continue;
			}
			const FVector VicLoc = Victim->GetActorLocation();
			const float Dist3D = FVector::Dist(Contact, VicLoc);
			if (Dist3D > ExplosionRadiusCm + 42.f)
			{
				continue;
			}
			const bool bDirectHit = (Hit && Hit->GetActor() == Victim);
			if (!bDirectHit)
			{
				FCollisionQueryParams LosQ(SCENE_QUERY_STAT(GantryFireballSplashLoS), false, this);
				if (Boss) LosQ.AddIgnoredActor(Boss);
				LosQ.AddIgnoredActor(Victim);
				FHitResult BlockHit;
				if (World->LineTraceSingleByChannel(BlockHit, Contact + Normal * 24.f, VicLoc + FVector(0.f, 0.f, 20.f), ECC_Visibility, LosQ))
				{
					const AActor* Blocker = BlockHit.GetActor();
					if (Blocker && Blocker != Victim && !Blocker->IsA<APawn>())
					{
						continue;
					}
				}
			}
			const float DistAlpha = bDirectHit
				? 0.f
				: FMath::Clamp((Dist3D - ExplosionRadiusCm * 0.45f) / FMath::Max(1.f, ExplosionRadiusCm * 0.55f), 0.f, 1.f);
			const float ScaledDmg = MagicDamage * FMath::Lerp(1.0f, 0.65f, DistAlpha);

			UGameplayStatics::ApplyDamage(
				Victim,
				ScaledDmg,
				BossController.Get(),
				DamageCauser,
				UFireMagicDamage::StaticClass());

			if (MonsterTargeting::IsLivingOpponent(Victim))
			{
				// Exact 3 stacks of Burn on Empowered Fireball hit!
				UCombatStatusFormula::GetOrAdd(Victim)->AddBurn(DamageCauser, BurnMagicAttack, BurnStacks, 5.f);

				if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
				{
					const FVector Away = (VicLoc - Contact).GetSafeNormal2D();
					const FVector KnockDir = Away.IsNearlyZero() ? FVector(LaunchVelocity).GetSafeNormal2D() : Away;
					VictimChar->LaunchCharacter(KnockDir * 480.f + FVector(0.f, 0.f, 180.f), true, true);
				}
			}
		}
	}

	PresentExplosionLocal();
	SetLifeSpan(1.45f);
	ForceNetUpdate();
}

void AGantryEmpoweredFireball::PresentExplosionLocal()
{
	if (bExplosionPresented)
	{
		return;
	}
	bExplosionPresented = true;

	if (CoreVFX)         CoreVFX->DeactivateImmediate();
	if (ChargeVortexVFX) ChargeVortexVFX->DeactivateImmediate();
	if (TrailVFX)        { TrailVFX->SetVariableFloat(TEXT("User.Fade"), 0.0f); TrailVFX->Deactivate(); }
	if (ChargeAudio)     ChargeAudio->Stop();

	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		SetActorTickEnabled(false);
		return;
	}

	UWorld* World = GetWorld();
	if (!World || World->bIsTearingDown)
	{
		return;
	}
	EnsureVisualAssetsLoadedLocal();

	const FVector Contact = FVector(NetExplodePoint);
	const FVector Normal = FVector(NetExplodeNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FRotator Rot = FRotationMatrix::MakeFromZ(Normal).Rotator();
	const float EffectScale = FMath::Max(1.25f, ExplosionRadiusCm / GantryAttackAssets::FireballBaselineRadiusCm);

	if (ExplosionSystemAsset)
	{
		if (UNiagaraComponent* FX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, ExplosionSystemAsset, Contact + Normal * 10.f, Rot, FVector(EffectScale * 0.85f), true, false, ENCPoolMethod::AutoRelease))
		{
			FX->SetVariableFloat(TEXT("User.SurfaceHit"), bNetSurfaceHit ? 1.f : 0.f);
			FX->SetVariableVec3(TEXT("User.LocalUp"), Rot.UnrotateVector(FVector::UpVector));
			FX->SetVariableFloat(TEXT("User.ImpactGrowth"), EffectScale - 1.f);
			UThermalTargetSubsystem::RegisterFire(FX, FVector(52.f, 52.f, 75.f) * EffectScale, FVector(0.f, 0.f, 26.f), 0.9f);
			if (auto* Budget = World->GetSubsystem<UFluidPresentationSubsystem>())
			{
				Budget->ConfigureSmoke(FX, 9, false);
			}
			FX->Activate(true);
		}
	}
	if (UpgradeFlareAsset)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, UpgradeFlareAsset, Contact + Normal * 12.f, Rot, FVector(EffectScale * 1.45f), true, true, ENCPoolMethod::AutoRelease);
	}
	if (ShockwaveMatAsset)
	{
		if (AFireballShockwave* Wave = World->SpawnActor<AFireballShockwave>(Contact + Normal * 4.f, Rot))
		{
			Wave->Setup(ShockwaveMatAsset, ExplosionRadiusCm, bNetSurfaceHit);
		}
	}
	if (bNetSurfaceHit)
	{
		if (ADemolisherScorchMark* Scorch = World->SpawnActor<ADemolisherScorchMark>(Contact, FRotator::ZeroRotator))
		{
			Scorch->InitScorch(Contact, Normal, ExplosionRadiusCm, true);
		}
	}
	if (auto* GrassDeform = World->GetSubsystem<UGrassDeformSubsystem>())
	{
		GrassDeform->AddImpulse(Contact, ExplosionRadiusCm * 1.25f, 1.15f, 1050.f);
	}
	if (OrbLight)
	{
		OrbLight->SetWorldLocation(Contact + Normal * 28.f);
		OrbLight->SetCastShadows(false); // Keep shadow-budget clean inside cave boss room!
		OrbLight->SetLightColor(FLinearColor(1.0f, 0.52f, 0.14f));
		OrbLight->SetAttenuationRadius(580.f * EffectScale);
		ImpactAge = 0.f;
		ImpactLightPeak = 9.5f * EffectScale;
		OrbLight->SetIntensity(ImpactLightPeak);
		OrbLight->SetVisibility(true);
	}
	if (ImpactSfxAsset)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, ImpactSfxAsset, Contact, EColdSteelAudioTier::HeavyDefense, 1.15f, FMath::FRandRange(0.78f, 0.86f));
	}
	GantryAttackAssets::TriggerLocalCameraShake(World, Contact, 1000.f, 0.92f);
}

FString AGantryEmpoweredFireball::CaptureV4VFXShowcaseD3D12(const FString& OutDir)
{
#if WITH_EDITOR
	IFileManager::Get().MakeDirectory(*OutDir, true);
	FMath::RandInit(20261213);

	// 1. Preload and finish compiling every Boss, Boulder, and Fireball Niagara/Material asset!
	TArray<FSoftObjectPath> AssetPaths;
	AGantryWinchJuggernautBoss::GatherAssetPaths(AssetPaths, true);
	AGantrySlagBoulderProjectile::GatherAssetPaths(AssetPaths, true);
	AGantryEmpoweredFireball::GatherAssetPaths(AssetPaths, true);
	TArray<UObject*> Pinned;
	for (const FSoftObjectPath& SP : AssetPaths)
	{
		if (UObject* Obj = SP.TryLoad())
		{
			Obj->AddToRoot();
			Pinned.Add(Obj);
			if (UNiagaraSystem* Sys = Cast<UNiagaraSystem>(Obj))
			{
				Sys->RequestCompile(false);
				Sys->WaitForCompilationComplete();
			}
		}
	}
	FAssetCompilingManager::Get().FinishAllCompilation();

	// 2. Create real ticking GamePreview UWorld with live FXSystem (exact proven MeteorVisualCaptureCommandlet pattern!)
	auto Settings = UWorld::InitializationValues()
		.AllowAudioPlayback(false)
		.CreatePhysicsScene(true)
		.RequiresHitProxies(false)
		.CreateNavigation(false)
		.CreateAISystem(false)
		.ShouldSimulatePhysics(false)
		.SetTransactional(false);
	UWorld* World = UWorld::CreateWorld(EWorldType::GamePreview, false, TEXT("JuggernautV4VFXQA"), nullptr, true, ERHIFeatureLevel::Num, &Settings);
	if (!World || !World->Scene)
	{
		for (UObject* Obj : Pinned) Obj->RemoveFromRoot();
		return TEXT("{\"error\":\"Failed to create GamePreview UWorld\"}");
	}
	World->FXSystem = FFXSystemInterface::Create(World->GetFeatureLevel(), World->Scene);
	World->Scene->SetFXSystem(World->FXSystem.Get());
	World->InitializeActorsForPlay(FURL());
	FlushRenderingCommands();

	// 3. Foundry arena floor + calibrated dark-mine dramatic lighting so glowing fire & dark obsidian basalt pop naturally
	AStaticMeshActor* Floor = World->SpawnActor<AStaticMeshActor>();
	Floor->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
	Floor->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Floor->SetActorLocation(FVector(450.f, 0.f, -25.f));
	Floor->SetActorScale3D(FVector(50.f, 50.f, 0.5f));
	Floor->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));

	AActor* Studio = World->SpawnActor<AActor>();
	UDirectionalLightComponent* KeyLight = NewObject<UDirectionalLightComponent>(Studio);
	Studio->AddInstanceComponent(KeyLight);
	KeyLight->SetMobility(EComponentMobility::Movable);
	KeyLight->SetIntensity(3.8f);
	KeyLight->SetLightColor(FLinearColor(0.95f, 0.88f, 0.78f));
	KeyLight->SetWorldRotation(FRotator(-38.f, 42.f, 0.f));
	KeyLight->RegisterComponent();

	USkyLightComponent* Sky = NewObject<USkyLightComponent>(Studio);
	Studio->AddInstanceComponent(Sky);
	Sky->SourceType = SLS_SpecifiedCubemap;
	Sky->SetCubemap(LoadObject<UTextureCube>(nullptr, TEXT("/Engine/MapTemplates/Sky/DaylightAmbientCubemap.DaylightAmbientCubemap")));
	Sky->SetIntensity(0.42f);
	Sky->SetMobility(EComponentMobility::Movable);
	Sky->RegisterComponent();
	USkyLightComponent::UpdateSkyCaptureContents(World);

	// 4. D3D12 SceneCapture2D (1280x720, manual exposure so fiery emitters match true gameplay brightness!)
	constexpr int32 W = 1280;
	constexpr int32 H = 720;
	UTextureRenderTarget2D* RT = NewObject<UTextureRenderTarget2D>();
	RT->AddToRoot();
	RT->RenderTargetFormat = RTF_RGBA8;
	RT->ClearColor = FLinearColor(0.018f, 0.022f, 0.030f, 1.f);
	RT->InitAutoFormat(W, H);
	RT->UpdateResourceImmediate(true);

	USceneCaptureComponent2D* Cam = NewObject<USceneCaptureComponent2D>(Studio);
	Studio->AddInstanceComponent(Cam);
	Cam->bAlwaysPersistRenderingState = true;
	Cam->bCaptureEveryFrame = false;
	Cam->bCaptureOnMovement = false;
	Cam->RegisterComponent();
	Cam->TextureTarget = RT;
	Cam->CaptureSource = SCS_FinalColorLDR;
	Cam->FOVAngle = 46.f;
	Cam->ShowFlags.SetTemporalAA(false);
	Cam->ShowFlags.SetAntiAliasing(false);
	Cam->ShowFlags.SetMotionBlur(false);
	Cam->ShowFlags.SetAtmosphere(false);
	Cam->ShowFlags.SetFog(false);
	Cam->PostProcessSettings.bOverride_AutoExposureMethod = true;
	Cam->PostProcessSettings.AutoExposureMethod = AEM_Manual;
	Cam->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	Cam->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
	Cam->PostProcessSettings.bOverride_AutoExposureBias = true;
	Cam->PostProcessSettings.AutoExposureBias = 1.35f;
	Cam->PostProcessSettings.bOverride_BloomIntensity = true;
	Cam->PostProcessSettings.BloomIntensity = 0.55f;
	Cam->PostProcessSettings.AmbientCubemap = Sky->Cubemap;
	Cam->PostProcessSettings.bOverride_AmbientCubemapIntensity = true;
	Cam->PostProcessSettings.AmbientCubemapIntensity = 0.45f;

	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay();
	World->GetWorldSettings()->NotifyMatchStarted();

	auto KeepAllNiagaraAlive = [&]()
	{
		const float NowT = World->GetTimeSeconds();
		for (TObjectIterator<UNiagaraComponent> It; It; ++It)
		{
			UNiagaraComponent* NC = *It;
			if (NC && NC->GetWorld() == World && NC->IsActive())
			{
				NC->SetAllowScalability(false);
				if (const auto Inst = NC->GetSystemInstanceController())
				{
					Inst->SetLastRenderTime(NowT);
				}
			}
		}
	};

	auto StepWorld60Hz = [&](const FVector& Eye, const FVector& LookAt, float Fov = 46.f)
	{
		Cam->FOVAngle = Fov;
		Cam->SetWorldLocationAndRotation(Eye, (LookAt - Eye).Rotation());
		KeepAllNiagaraAlive();
		++GFrameCounter;
		World->Tick(LEVELTICK_All, 1.f / 60.f);
		if (FNiagaraWorldManager* NWM = FNiagaraWorldManager::Get(World))
		{
			NWM->FlushComputeAndDeferredQueues(true);
		}
		World->SendAllEndOfFrameUpdates();
		if (FNiagaraGpuComputeDispatchInterface* Dispatch = FNiagaraGpuComputeDispatchInterface::Get(World))
		{
			Dispatch->FlushAndWait_GameThread();
		}
		Cam->CaptureScene();
		FlushRenderingCommands();
	};

	auto SaveShot = [&](const FString& FileName, const FVector& Eye, const FVector& LookAt, float Fov, float ExpBias) -> bool
	{
		Cam->FOVAngle = Fov;
		Cam->PostProcessSettings.AutoExposureBias = ExpBias;
		Cam->SetWorldLocationAndRotation(Eye, (LookAt - Eye).Rotation());
		Cam->CaptureScene();
		FlushRenderingCommands();
		TArray<FColor> Pixels;
		if (!RT->GameThread_GetRenderTargetResource()->ReadPixels(Pixels) || Pixels.Num() != W * H)
		{
			return false;
		}
		for (FColor& P : Pixels) P.A = 255;
		TArray64<uint8> PNG;
		FImageUtils::PNGCompressImageArray(W, H, Pixels, PNG);
		return FFileHelper::SaveArrayToFile(PNG, *(OutDir / FileName));
	};

	// Spawn Boss at (0, 0, CapsuleHalfHeight) facing +X (disable actor AI tick so QA attack poses stay frozen while Niagara ticks at 60Hz!)
	AGantryWinchJuggernautBoss* Boss = World->SpawnActor<AGantryWinchJuggernautBoss>(
		FVector(0.f, 0.f, AGantryWinchJuggernautBoss::CapsuleHalfHeight),
		FRotator::ZeroRotator);
	if (Boss)
	{
		Boss->SetActorTickEnabled(false);
	}
	int32 Saved = 0;

	// =========================================================================
	// SCENE A: FurnaceBarrage — 3 Live Flying Volcanic Slag Boulders + Red Circles
	// =========================================================================
	if (Boss)
	{
		Boss->SetDebugAnimPoseForQA(EGantryJuggernautState::FurnaceBarrage, 0.56f);
		FVector BellyOrigin(115.f, 0.f, 192.f);
		if (USkeletalMeshComponent* Skel = Boss->GetMesh(); Skel && Skel->DoesSocketExist(FName(TEXT("winch_core"))))
		{
			BellyOrigin = Skel->GetSocketLocation(FName(TEXT("winch_core"))) + FVector(34.f, 0.f, 0.f);
		}

		struct FBoulderSpec { FVector Land; float Peak; float StartA; float EndA; };
		const FBoulderSpec Specs[3] = {
			{ FVector(760.f,   0.f, 0.f), 320.f, 0.14f, 0.54f },
			{ FVector(650.f, -260.f, 0.f), 290.f, 0.08f, 0.44f },
			{ FVector(690.f,  255.f, 0.f), 305.f, 0.10f, 0.48f },
		};
		TArray<AGantrySlagBoulderProjectile*> Boulders;
		for (int32 I = 0; I < 3; ++I)
		{
			AGantrySlagBoulderProjectile* B = World->SpawnActor<AGantrySlagBoulderProjectile>(BellyOrigin, FRotator::ZeroRotator);
			if (B) Boulders.Add(B);
		}

		const FVector OverviewEye(540.f, -1180.f, 430.f);
		const FVector OverviewLook(355.f, 0.f, 230.f);
		constexpr int32 BarrageFrames = 38;
		for (int32 F = 0; F < BarrageFrames; ++F)
		{
			const float T = float(F) / float(BarrageFrames - 1);
			for (int32 I = 0; I < Boulders.Num(); ++I)
			{
				const float Alpha = FMath::Lerp(Specs[I].StartA, Specs[I].EndA, T);
				Boulders[I]->StepLivePreviewArcForQA(BellyOrigin, Specs[I].Land, Specs[I].Peak, Alpha, 1.f / 60.f, 225.f);
			}
			StepWorld60Hz(OverviewEye, OverviewLook, 48.f);
		}

		if (SaveShot(TEXT("01_FurnaceBarrage_Overview_V4.png"), OverviewEye, OverviewLook, 48.f, 1.30f)) ++Saved;
		if (Boulders.Num() > 0)
		{
			const FVector HeroPos = Boulders[0]->GetActorLocation();
			const FVector CloseEye = HeroPos + FVector(120.f, -205.f, 45.f);
			const FVector CloseLook = HeroPos + FVector(-48.f, 0.f, 8.f);
			if (SaveShot(TEXT("01b_SlagBoulder_HeroCloseup_V4.png"), CloseEye, CloseLook, 40.f, 1.25f)) ++Saved;
		}
		for (AGantrySlagBoulderProjectile* B : Boulders)
		{
			if (B) B->Destroy();
		}
		StepWorld60Hz(OverviewEye, OverviewLook, 48.f);

		// =====================================================================
		// SCENE B: FireballCast — 1.25s Live Pure-Volumetric Left-Crusher Charge
		// =====================================================================
		Boss->SetDebugAnimPoseForQA(EGantryJuggernautState::FireballCast, 0.56f);
		FVector MuzzleLoc = Boss->GetActorLocation() + FVector(185.f, -55.f, 45.f);
		if (USkeletalMeshComponent* Skel = Boss->GetMesh(); Skel && Skel->DoesSocketExist(FName(TEXT("crusher_socket_l"))))
		{
			MuzzleLoc = Skel->GetSocketLocation(FName(TEXT("crusher_socket_l"))) + FVector(34.f, 0.f, 0.f);
		}
		AGantryEmpoweredFireball* FB = World->SpawnActor<AGantryEmpoweredFireball>(MuzzleLoc, FRotator::ZeroRotator);
		if (FB)
		{
			FB->SetupVisualPreviewForQA(MuzzleLoc, 0.15f);
			const FVector CastEye(440.f, -640.f, 255.f);
			const FVector CastLook(115.f, -32.f, 178.f);
			constexpr int32 ChargeFrames = 64;
			for (int32 F = 0; F < ChargeFrames; ++F)
			{
				const float ChargeAlpha = FMath::Lerp(0.18f, 0.96f, float(F) / float(ChargeFrames - 1));
				FB->SetActorLocationAndRotation(MuzzleLoc, FRotator::ZeroRotator, false, nullptr, ETeleportType::TeleportPhysics);
				FB->UpdateChargeVisualsLocal(1.f / 60.f, ChargeAlpha);
				StepWorld60Hz(CastEye, CastLook, 44.f);
			}
			if (SaveShot(TEXT("02_FireballCast_Overview_V4.png"), CastEye, CastLook, 44.f, 1.25f)) ++Saved;

			// Tight hero close-up matching user crop 1 (left hydraulic crusher jaws + giant pure-volumetric fireball!)
			const FVector HeroEye = MuzzleLoc + FVector(155.f, -210.f, 38.f);
			const FVector HeroLook = MuzzleLoc + FVector(-14.f, 0.f, 4.f);
			if (SaveShot(TEXT("02b_FireballCharge_HeroCloseup_V4.png"), HeroEye, HeroLook, 42.f, 1.15f)) ++Saved;

			// =================================================================
			// SCENE C: Fireball In-Flight — Blazing Volumetric Core + Comet Trail
			// =================================================================
			FB->PresentLaunchLocal();
			if (FB->TrailVFX)
			{
				FB->TrailVFX->SetAllowScalability(false);
			}
			FVector FlightPos = MuzzleLoc + FVector(80.f, 0.f, 0.f);
			const FVector FlightVel(1650.f, 0.f, -80.f);
			constexpr int32 FlightFrames = 26;
			for (int32 F = 0; F < FlightFrames; ++F)
			{
				const FVector PrevP = FlightPos;
				FlightPos += FlightVel * (1.f / 60.f);
				FB->FlightAge += 1.f / 60.f;
				FB->SetActorLocationAndRotation(FlightPos, FlightVel.Rotation(), false, nullptr, ETeleportType::TeleportPhysics);
				FB->UpdateFlightVisualsLocal(1.f / 60.f, PrevP, FlightPos, FlightVel);
				StepWorld60Hz(FlightPos + FVector(140.f, -380.f, 68.f), FlightPos + FVector(-95.f, 0.f, 0.f), 44.f);
			}
			if (SaveShot(TEXT("02c_FireballFlight_Hero_V4.png"), FlightPos + FVector(140.f, -430.f, 75.f), FlightPos + FVector(-120.f, 0.f, 0.f), 44.f, 1.15f)) ++Saved;
			FB->Destroy();
		}
		Boss->Destroy();
	}

	FlushRenderingCommands();
	World->DestroyWorld(false);
	FlushRenderingCommands();
	RT->RemoveFromRoot();
	for (UObject* Obj : Pinned) Obj->RemoveFromRoot();

	return FString::Printf(TEXT("{\"saved\":%d,\"out_dir\":\"%s\"}"), Saved, *OutDir.Replace(TEXT("\\"), TEXT("/")));
#else
	return TEXT("{\"saved\":0,\"error\":\"EditorOnly\"}");
#endif
}
