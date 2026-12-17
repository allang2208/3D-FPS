#include "M84XStunFX.h"
#include "ThrowableTypes.h"
#include "XM108ExplosionFX.h"

#include "../../Skills/FPSFireballProjectile.h"
#include "../../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"

namespace
{
void ConfigureStunVfxMesh(UStaticMeshComponent* Comp, float CullDist = 7500.f)
{
	if (!Comp) return;
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetGenerateOverlapEvents(false);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(false);
	Comp->SetVisibleInRayTracing(false);
	Comp->bAffectDistanceFieldLighting = false;
	Comp->bReceivesDecals = false;
	Comp->SetCullDistance(CullDist);
}
} // namespace

// ============================================================================
// UM84XStunCameraShake — 180 dB Concussive Slap + Disorienting Roll Sway
// ============================================================================

UM84XStunCameraShake::UM84XStunCameraShake(const FObjectInitializer& Initializer)
	: Super(Initializer)
{
	bSingleInstance = false;
	SetRootShakePattern(CreateDefaultSubobject<UM84XStunShakePattern>(TEXT("M84XConcussionSlap")));
}

void UM84XStunShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& Info) const
{
	Info.Duration = FCameraShakeDuration(0.62f);
	Info.BlendIn = 0.004f;
	Info.BlendOut = 0.18f;
}

void UM84XStunShakePattern::UpdateShakePatternImpl(
	const FCameraShakePatternUpdateParams& Params,
	FCameraShakePatternUpdateResult& Result)
{
	Age += Params.DeltaTime;
	const float T = FMath::Clamp(Age / 0.62f, 0.f, 1.f);
	// High-frequency acoustic shock snap (0..0.12s) + slower disoriented inner-ear roll sway (0.12..0.62s)
	const float Snap = FMath::Exp(-Age * 20.f);
	const float SwayEnv = FMath::Square(1.f - T);

	const float PitchDeg = (1.85f * FMath::Sin(Age * 92.f) * Snap) + (0.55f * FMath::Sin(Age * 14.f + 0.5f) * SwayEnv);
	const float YawDeg   = (1.15f * FMath::Sin(Age * 84.f + 1.2f) * Snap) + (0.75f * FMath::Cos(Age * 11.f) * SwayEnv);
	const float RollDeg  = (2.40f * FMath::Sin(Age * 78.f + 0.4f) * Snap) + (1.65f * FMath::Sin(Age * 9.5f + 1.1f) * SwayEnv);

	Result.Rotation = FRotator(PitchDeg, YawDeg, RollDeg);
	Result.Location = FVector(
		-1.8f * FMath::Sin(Age * 70.f) * Snap,
		 1.2f * FMath::Sin(Age * 18.f) * SwayEnv,
		 1.5f * FMath::Sin(Age * 85.f) * Snap);
	Result.FOV = 3.2f * FMath::Sin(FMath::Clamp(Age / 0.10f, 0.f, 1.f) * PI) * Snap;
}

// ============================================================================
// AM84XStunFX — Client-Only AAA Blinding Magnesium Flash-Bang & Shockwave
// ============================================================================

AM84XStunFX::AM84XStunFX()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	// Per ue5-lighting-workflow: unshadowed, k=7.2 tight falloff, brilliant cool-white flash decaying in 0.30s
	FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlashLight"));
	FlashLight->SetupAttachment(Root);
	FlashLight->SetMobility(EComponentMobility::Movable);
	FlashLight->SetCastShadows(false);
	FlashLight->SetCastVolumetricShadow(false);
	FlashLight->SetUseInverseSquaredFalloff(false);
	FlashLight->SetIntensityUnits(ELightUnits::Unitless);
	FlashLight->SetLightFalloffExponent(7.2f);
	FlashLight->SetInverseExposureBlend(0.75f);
	FlashLight->SetLightColor(FLinearColor(0.88f, 0.96f, 1.0f));
	FlashLight->SetIntensity(0.f);
	FlashLight->SetSourceRadius(28.f);
	FlashLight->SetSoftSourceRadius(48.f);
	FlashLight->SetVolumetricScatteringIntensity(0.f);
	FlashLight->SetMaxDrawDistance(7500.f);
	FlashLight->SetVisibility(false);

	OuterShockDome = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("OuterShockDome"));
	OuterShockDome->SetupAttachment(Root);
	ConfigureStunVfxMesh(OuterShockDome, 8000.f);
	OuterShockDome->SetVisibility(false);

	InnerShockDome = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("InnerShockDome"));
	InnerShockDome->SetupAttachment(Root);
	ConfigureStunVfxMesh(InnerShockDome, 8000.f);
	InnerShockDome->SetVisibility(false);

	PrimaryDustRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PrimaryDustRing"));
	PrimaryDustRing->SetupAttachment(Root);
	ConfigureStunVfxMesh(PrimaryDustRing, 8000.f);
	PrimaryDustRing->SetVisibility(false);

	SecondaryDustRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SecondaryDustRing"));
	SecondaryDustRing->SetupAttachment(Root);
	ConfigureStunVfxMesh(SecondaryDustRing, 8000.f);
	SecondaryDustRing->SetVisibility(false);
}

AM84XStunFX* AM84XStunFX::SpawnStunBlastLocal(
	UWorld* World,
	const FVector& Origin,
	const FVector& SurfaceNormal,
	float BlastRadiusCM,
	const AActor* IgnoreActor)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
		return nullptr;

	const FVector UpN = SurfaceNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FRotator UpRot = FRotationMatrix::MakeFromZ(UpN).Rotator();

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto* FX = World->SpawnActor<AM84XStunFX>(AM84XStunFX::StaticClass(), Origin, UpRot, Params);
	if (FX)
	{
		FX->InitStunBlast(Origin, UpN, FMath::Max(240.f, BlastRadiusCM), IgnoreActor);
	}
	return FX;
}

void AM84XStunFX::InitStunBlast(
	const FVector& Origin,
	const FVector& SurfaceNormal,
	float BlastRadiusCM,
	const AActor* IgnoreActor)
{
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		Destroy();
		return;
	}

	BlastRadius = BlastRadiusCM;
	Age = 0.f;
	TotalLife = 3.55f;
	bInitialized = true;

	const float ScaleFactor = FMath::Clamp(BlastRadius / 720.f, 0.55f, 1.85f);
	const FRotator UpRot = GetActorRotation();
	FRandomStream Rng(FMath::Rand());

	UStaticMesh* DomeMesh  = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshShockDome);
	UStaticMesh* RingMesh  = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshShockRingDisc);
	UStaticMesh* PlumeMesh = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshSmokePlume);

	UMaterialInterface* MatStar  = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatM84XFlashStar);
	UMaterialInterface* MatDome  = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatShockwaveDome);
	UMaterialInterface* MatRing  = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatGroundMistRing);
	UMaterialInterface* MatSmoke = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatBillowSmoke);

	// 1) 8,000,000 CD Magnesium-Perchlorate Flash Light (k=7.2 unshadowed)
	if (FlashLight)
	{
		PeakLightIntensity = 38.f * ScaleFactor;
		FlashLight->SetRelativeLocation(FVector(0.f, 0.f, 44.f * ScaleFactor));
		FlashLight->SetAttenuationRadius(FMath::Clamp(BlastRadius * 2.15f, 800.f, 1850.f));
		FlashLight->SetIntensity(PeakLightIntensity);
		FlashLight->SetVisibility(true);
	}

	// 2) Tri-planar orthogonal 3D optical starburst planes (blinding flare visible from any viewing angle!)
	if (RingMesh && MatStar)
	{
		const FRotator PlaneRots[3] = {
			FRotator(0.f, 0.f, 0.f),
			FRotator(90.f, 0.f, 0.f),
			FRotator(90.f, 90.f, 0.f),
		};
		for (int32 i = 0; i < 3; ++i)
		{
			auto* Plane = NewObject<UStaticMeshComponent>(this);
			AddInstanceComponent(Plane);
			Plane->SetupAttachment(Root);
			ConfigureStunVfxMesh(Plane, 8000.f);
			Plane->SetStaticMesh(RingMesh);
			Plane->SetRelativeLocation(FVector(0.f, 0.f, 22.f));
			Plane->SetRelativeRotation(PlaneRots[i]);
			Plane->RegisterComponent();
			auto* MID = Plane->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatStar);
			if (MID) OwnedMIDs.Add(MID);
			if (MID)
			{
				MID->SetVectorParameterValue(TEXT("FlashColor"), FLinearColor(0.90f, 0.96f, 1.00f, 1.f));
				MID->SetScalarParameterValue(TEXT("EmissiveBoost"), 42.f);
				MID->SetScalarParameterValue(TEXT("Opacity"), 1.f);
			}
			FlashStarPlanes.Add(Plane);
			FlashStarMIDs.Add(MID);
		}
	}

	// 3) Dual Supersonic Overpressure Shock Domes (crisp pure-white/cool-cyan concussive shell!)
	if (OuterShockDome && DomeMesh && MatDome)
	{
		OuterShockDome->SetStaticMesh(DomeMesh);
		OuterShockDomeMID = OuterShockDome->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatDome);
		OuterShockDome->SetRelativeLocation(FVector(0.f, 0.f, -6.f));
		OuterShockDome->SetVisibility(true);
	}
	if (InnerShockDome && DomeMesh && MatDome)
	{
		InnerShockDome->SetStaticMesh(DomeMesh);
		InnerShockDomeMID = InnerShockDome->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatDome);
		InnerShockDome->SetRelativeLocation(FVector(0.f, 0.f, -2.f));
		InnerShockDome->SetRelativeRotation(FRotator(0.f, 45.f, 0.f));
		InnerShockDome->SetVisibility(true);
	}

	// 4) Dual Ground-Hugging Concussion Air-Blast Dust Rings (pale silver-white shockwave mist)
	if (PrimaryDustRing && RingMesh && MatRing)
	{
		PrimaryDustRing->SetStaticMesh(RingMesh);
		PrimaryDustRingMID = PrimaryDustRing->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatRing);
		if (PrimaryDustRingMID)
			PrimaryDustRingMID->SetVectorParameterValue(TEXT("MistColor"), FLinearColor(0.76f, 0.82f, 0.88f, 1.f));
		PrimaryDustRing->SetRelativeLocation(FVector(0.f, 0.f, 4.f));
		PrimaryDustRing->SetRelativeRotation(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f));
		PrimaryDustRing->SetVisibility(true);
	}
	if (SecondaryDustRing && RingMesh && MatRing)
	{
		SecondaryDustRing->SetStaticMesh(RingMesh);
		SecondaryDustRingMID = SecondaryDustRing->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatRing);
		if (SecondaryDustRingMID)
			SecondaryDustRingMID->SetVectorParameterValue(TEXT("MistColor"), FLinearColor(0.56f, 0.62f, 0.70f, 1.f));
		SecondaryDustRing->SetRelativeLocation(FVector(0.f, 0.f, 8.f));
		SecondaryDustRing->SetRelativeRotation(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f));
		SecondaryDustRing->SetVisibility(true);
	}

	// 5) 8 Pale Silver-White Magnesium Concussion Smoke Puffs (distinct from dark Frag smoke & orange Thermite!)
	if (PlumeMesh && MatSmoke)
	{
		constexpr int32 NumPuffs = 8;
		for (int32 i = 0; i < NumPuffs; ++i)
		{
			const float Ang = (2.f * PI * i) / float(NumPuffs) + Rng.FRandRange(-0.22f, 0.22f);
			const FVector Dir2D(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);

			auto* Comp = NewObject<UStaticMeshComponent>(this);
			AddInstanceComponent(Comp);
			Comp->SetupAttachment(Root);
			ConfigureStunVfxMesh(Comp, 6500.f);
			Comp->SetStaticMesh(PlumeMesh);
			Comp->RegisterComponent();
			auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatSmoke);
			if (MID) OwnedMIDs.Add(MID);
			if (MID)
			{
				// Crisp pale cool-white magnesium flash smoke (matches M_XM108_BillowSmoke params!)
				MID->SetVectorParameterValue(TEXT("SmokeDarkColor"), FLinearColor(0.36f, 0.40f, 0.46f, 1.f));
				MID->SetVectorParameterValue(TEXT("SmokeLightColor"), FLinearColor(0.86f, 0.90f, 0.96f, 1.f));
			}

			FSmokePuff P;
			P.Comp = Comp;
			P.MID = MID;
			P.StartLocal = Dir2D * Rng.FRandRange(12.f, 34.f) + FVector(0.f, 0.f, Rng.FRandRange(10.f, 26.f));
			P.InitVelLocal = Dir2D * Rng.FRandRange(165.f, 275.f) * ScaleFactor + FVector(0.f, 0.f, Rng.FRandRange(65.f, 135.f));
			P.ScaleRatio = FVector(Rng.FRandRange(0.95f, 1.25f), Rng.FRandRange(0.95f, 1.25f), Rng.FRandRange(0.72f, 1.02f));
			P.StartRadiusCm = Rng.FRandRange(22.f, 36.f) * ScaleFactor;
			P.EndRadiusCm = Rng.FRandRange(115.f, 168.f) * ScaleFactor;
			P.DragRate = Rng.FRandRange(2.1f, 2.8f);
			P.BuoyancyCmPerSec = Rng.FRandRange(34.f, 58.f);
			P.Delay = Rng.FRandRange(0.01f, 0.08f);
			P.Duration = Rng.FRandRange(2.35f, 3.25f);
			P.PeakOpacity = Rng.FRandRange(0.46f, 0.64f);
			P.InitYaw = Rng.FRandRange(0.f, 360.f);
			P.YawRate = Rng.FRandRange(-42.f, 42.f);
			P.PitchRate = Rng.FRandRange(-28.f, 28.f);
			P.Seed = Rng.FRandRange(0.f, 100.f);
			SmokePuffs.Add(P);
		}
	}

	// 6) White-Hot Magnesium Spark Shower + Heat-Refraction Pressure Pulse + Grass Blast Wave
	if (auto* NiagaraSparks = LoadObject<UNiagaraSystem>(nullptr, ThrowableAssets::NiagaraSparkBurst))
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, NiagaraSparks, Origin + SurfaceNormal * 18.f, UpRot,
			FVector(1.55f * ScaleFactor), true, true, ENCPoolMethod::AutoRelease);
	}
	if (auto* HeatMat = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatHeatShockwave))
	{
		if (auto* Wave = World->SpawnActor<AFireballShockwave>(Origin + SurfaceNormal * 8.f, UpRot))
		{
			Wave->Setup(HeatMat, BlastRadius * 1.25f, true);
		}
	}
	if (auto* GrassDeform = World->GetSubsystem<UGrassDeformSubsystem>())
	{
		GrassDeform->AddImpulse(Origin, BlastRadius * 1.30f, 1.15f, 1100.f);
	}

	// 7) 48kHz / 24-bit 180 dB Concussion Detonation Audio (3D Distance-Attenuated — never map-wide in MP!)
	USoundAttenuation* BlastAtten = ThrowableAudio::GetBlastAttenuation();
	if (auto* BangSfx = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundStunDetonate))
	{
		UGameplayStatics::PlaySoundAtLocation(World, BangSfx, Origin, 1.30f, FMath::FRandRange(0.96f, 1.05f), 0.f, BlastAtten);
	}
	else if (auto* FallbackCrack = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundBlastCrack))
	{
		UGameplayStatics::PlaySoundAtLocation(World, FallbackCrack, Origin, 1.15f, 1.18f, 0.f, BlastAtten);
	}

	// 8) Local Player Directional Blinding Flash Glare + Concussion Shake + Fading Tinnitus Ring!
	const float FlashMaxRange = BlastRadius * 1.65f; // ~11.9 m optical glare reach (strictly LOS-occluded!)
	const float ShakeMaxRange = 1750.f;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* PC = It->Get();
		APawn* PlayerPawn = PC ? PC->GetPawn() : nullptr;
		if (!PC || !PC->IsLocalController() || !PlayerPawn || !PC->PlayerCameraManager) continue;

		const FVector CamLoc = PC->PlayerCameraManager->GetCameraLocation();
		const FVector CamFwd = PC->PlayerCameraManager->GetCameraRotation().Vector();
		const float Dist = FVector::Dist(Origin, CamLoc);

		// Concussion camera shake (passes lightly through close walls, strongest with LOS)
		if (Dist < ShakeMaxRange)
		{
			const float Norm = FMath::Clamp(1.f - Dist / ShakeMaxRange, 0.f, 1.f);
			PC->PlayerCameraManager->StartCameraShake(UM84XStunCameraShake::StaticClass(), FMath::Pow(Norm, 1.45f) * 1.35f);
		}

		// Directional blinding white flash + fading tinnitus (strictly requires unobstructed LOS!)
		if (Dist < FlashMaxRange)
		{
			FCollisionQueryParams LosQuery(SCENE_QUERY_STAT(M84XFlashLOS), false, IgnoreActor);
			LosQuery.AddIgnoredActor(PlayerPawn);
			LosQuery.AddIgnoredActor(this);
			FHitResult LosHit;
			const bool bBlocked = World->LineTraceSingleByChannel(
				LosHit, Origin + SurfaceNormal * 16.f, CamLoc, ECC_Visibility, LosQuery);
			if (!bBlocked)
			{
				const FVector ToBlast = (Origin - CamLoc).GetSafeNormal();
				const float FacingDot = FVector::DotProduct(CamFwd, ToBlast);
				const float FacingFactor = FMath::Clamp(FMath::GetMappedRangeValueClamped(FVector2D(-0.25f, 0.80f), FVector2D(0.28f, 1.0f), FacingDot), 0.28f, 1.0f);
				const float DistFactor = FMath::Clamp(1.f - (Dist / FlashMaxRange), 0.f, 1.f);
				const float Intensity = FMath::Clamp(FMath::Pow(DistFactor, 0.65f) * FacingFactor, 0.f, 1.f);

				if (Intensity > 0.14f)
				{
					const float PeakAlpha = FMath::Clamp(Intensity * 0.94f, 0.18f, 0.94f);
					const float FadeDur = FMath::Lerp(0.65f, 2.55f, Intensity);
					PC->PlayerCameraManager->StartCameraFade(
						PeakAlpha, 0.f, FadeDur, FLinearColor(0.96f, 0.985f, 1.0f), false, false);

					if (Intensity > 0.30f)
					{
						if (auto* RingSfx = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundTinnitusRing))
						{
							UGameplayStatics::PlaySound2D(World, RingSfx, FMath::Clamp(Intensity * 0.55f, 0.12f, 0.52f), 1.0f);
						}
					}
				}
			}
		}
	}

	EvaluateAtAge(0.f);
	SetActorTickEnabled(true);
	SetLifeSpan(TotalLife + 0.25f);
}

void AM84XStunFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bInitialized) return;

	Age += FMath::Max(0.f, DeltaSeconds);
	EvaluateAtAge(Age);

	if (Age >= TotalLife)
	{
		SetActorTickEnabled(false);
		Destroy();
	}
}

void AM84XStunFX::EvaluateAtAge(float T)
{
	const float ScaleFactor = FMath::Clamp(BlastRadius / 720.f, 0.55f, 1.85f);

	// 1) Blinding Cool-White Magnesium Strobe Flash Light (0.00 -> 0.30s)
	if (FlashLight)
	{
		if (T < 0.30f)
		{
			const float Decay = FMath::Exp(-T * 12.5f) * FMath::Clamp((0.30f - T) / 0.08f, 0.f, 1.f);
			FlashLight->SetIntensity(PeakLightIntensity * Decay);
			FlashLight->SetLightColor(FMath::Lerp(
				FLinearColor(0.92f, 0.97f, 1.00f),
				FLinearColor(0.65f, 0.85f, 1.00f),
				FMath::Clamp(T / 0.25f, 0.f, 1.f)));
			FlashLight->SetVisibility(true);
		}
		else if (FlashLight->IsVisible())
		{
			FlashLight->SetIntensity(0.f);
			FlashLight->SetVisibility(false);
		}
	}

	// 2) Tri-planar Blinding 3D Starburst Core (0.00 -> 0.28s)
	{
		constexpr float StarDur = 0.28f;
		for (int32 i = 0; i < FlashStarPlanes.Num(); ++i)
		{
			UStaticMeshComponent* Plane = FlashStarPlanes[i];
			UMaterialInstanceDynamic* MID = FlashStarMIDs.IsValidIndex(i) ? FlashStarMIDs[i] : nullptr;
			if (!Plane || !MID) continue;
			if (T < StarDur)
			{
				const float U = FMath::Clamp(T / StarDur, 0.f, 1.f);
				const float Grow = 1.f - FMath::Pow(1.f - U, 4.2f);
				const float RadCm = FMath::Lerp(60.f, 290.f * ScaleFactor, Grow);
				const float S = RadCm / 100.f;
				Plane->SetRelativeScale3D(FVector(S, S, S));
				MID->SetScalarParameterValue(TEXT("Opacity"), FMath::Pow(1.f - U, 2.2f));
				MID->SetScalarParameterValue(TEXT("EmissiveBoost"), FMath::Lerp(48.f, 4.f, U));
				Plane->SetVisibility(true);
			}
			else if (Plane->IsVisible())
			{
				Plane->SetVisibility(false);
			}
		}
	}

	// 3) Dual Supersonic Overpressure Shock Domes (0.00 -> 0.20s)
	if (OuterShockDome && OuterShockDomeMID)
	{
		constexpr float DomeDur = 0.20f;
		if (T < DomeDur)
		{
			const float U = FMath::Clamp(T / DomeDur, 0.f, 1.f);
			const float EaseOut = 1.f - FMath::Pow(1.f - U, 3.6f);
			const float RadCm = FMath::Lerp(42.f, BlastRadius * 1.15f, EaseOut);
			const float S = RadCm / 100.f;
			OuterShockDome->SetRelativeScale3D(FVector(S, S, S * 0.90f));
			OuterShockDomeMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Pow(1.f - U, 1.45f) * 0.44f);
			OuterShockDomeMID->SetScalarParameterValue(TEXT("RimPower"), FMath::Lerp(3.8f, 7.2f, U));
			OuterShockDomeMID->SetScalarParameterValue(TEXT("WarmFlash"), 0.f);
			OuterShockDomeMID->SetScalarParameterValue(TEXT("PanPhase"), T * 4.0f);
			OuterShockDome->SetVisibility(true);
		}
		else if (OuterShockDome->IsVisible())
		{
			OuterShockDome->SetVisibility(false);
		}
	}
	if (InnerShockDome && InnerShockDomeMID)
	{
		constexpr float InnerDur = 0.14f;
		if (T < InnerDur)
		{
			const float U = FMath::Clamp(T / InnerDur, 0.f, 1.f);
			const float EaseOut = 1.f - FMath::Pow(1.f - U, 3.2f);
			const float RadCm = FMath::Lerp(30.f, BlastRadius * 0.68f, EaseOut);
			const float S = RadCm / 100.f;
			InnerShockDome->SetRelativeScale3D(FVector(S, S, S * 0.92f));
			InnerShockDomeMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Pow(1.f - U, 1.35f) * 0.56f);
			InnerShockDomeMID->SetScalarParameterValue(TEXT("RimPower"), FMath::Lerp(2.8f, 6.0f, U));
			InnerShockDomeMID->SetScalarParameterValue(TEXT("WarmFlash"), 0.f);
			InnerShockDomeMID->SetScalarParameterValue(TEXT("PanPhase"), T * 5.2f);
			InnerShockDome->SetVisibility(true);
		}
		else if (InnerShockDome->IsVisible())
		{
			InnerShockDome->SetVisibility(false);
		}
	}

	// 4) Dual Ground-Hugging Supersonic Air-Blast Dust Rings (0.00 -> 0.52s)
	if (PrimaryDustRing && PrimaryDustRingMID)
	{
		constexpr float RingDur = 0.52f;
		if (T < RingDur)
		{
			const float U = FMath::Clamp(T / RingDur, 0.f, 1.f);
			const float EaseOut = 1.f - FMath::Pow(1.f - U, 3.4f);
			const float RadCm = FMath::Lerp(48.f, BlastRadius * 1.15f, EaseOut);
			const float S = RadCm / 100.f;
			const float Sz = FMath::Lerp(0.75f, 2.2f, FMath::Pow(U, 0.65f)) * ScaleFactor;
			PrimaryDustRing->SetRelativeScale3D(FVector(S, S, Sz));
			PrimaryDustRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(T / 0.03f, 0.f, 1.f) * FMath::Pow(1.f - U, 1.55f) * 0.68f);
			PrimaryDustRingMID->SetScalarParameterValue(TEXT("CoreGlow"), FMath::Exp(-T * 6.5f) * 1.45f);
			PrimaryDustRingMID->SetScalarParameterValue(TEXT("ScrollPhase"), T * 2.15f);
			PrimaryDustRing->SetVisibility(true);
		}
		else if (PrimaryDustRing->IsVisible())
		{
			PrimaryDustRing->SetVisibility(false);
		}
	}
	if (SecondaryDustRing && SecondaryDustRingMID)
	{
		constexpr float Ring2Dur = 0.38f;
		if (T < Ring2Dur)
		{
			const float U = FMath::Clamp(T / Ring2Dur, 0.f, 1.f);
			const float EaseOut = 1.f - FMath::Pow(1.f - U, 3.6f);
			const float RadCm = FMath::Lerp(32.f, BlastRadius * 0.78f, EaseOut);
			const float S = RadCm / 100.f;
			const float Sz = FMath::Lerp(0.95f, 2.6f, FMath::Pow(U, 0.70f)) * ScaleFactor;
			SecondaryDustRing->SetRelativeScale3D(FVector(S, S, Sz));
			SecondaryDustRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(T / 0.04f, 0.f, 1.f) * FMath::Pow(1.f - U, 1.45f) * 0.54f);
			SecondaryDustRingMID->SetScalarParameterValue(TEXT("CoreGlow"), FMath::Exp(-T * 7.5f) * 1.15f);
			SecondaryDustRingMID->SetScalarParameterValue(TEXT("ScrollPhase"), T * 1.65f + 0.35f);
			SecondaryDustRing->SetVisibility(true);
		}
		else if (SecondaryDustRing->IsVisible())
		{
			SecondaryDustRing->SetVisibility(false);
		}
	}

	// 5) Pale Silver-White Magnesium Concussion Smoke Puffs (smooth rise + progressive caustic Dissolve 0.06 -> 0.92!)
	for (const FSmokePuff& P : SmokePuffs)
	{
		if (!P.Comp || !P.MID) continue;
		const float LocalT = T - P.Delay;
		if (LocalT < 0.f || LocalT >= P.Duration)
		{
			if (P.Comp->IsVisible()) P.Comp->SetVisibility(false);
			continue;
		}
		const float U = FMath::Clamp(LocalT / P.Duration, 0.f, 1.f);
		const float ExpTerm = (1.f - FMath::Exp(-P.DragRate * LocalT)) / FMath::Max(0.1f, P.DragRate);
		const FVector Pos = P.StartLocal + P.InitVelLocal * ExpTerm + FVector(0.f, 0.f, P.BuoyancyCmPerSec * LocalT * (0.45f + 0.55f * U));

		const float Grow = FMath::Pow(U, 0.52f);
		const float RadCm = FMath::Lerp(P.StartRadiusCm, P.EndRadiusCm, Grow);
		const float S = RadCm / 100.f;
		P.Comp->SetRelativeLocation(Pos);
		P.Comp->SetRelativeRotation(FRotator(P.PitchRate * LocalT, P.InitYaw + P.YawRate * LocalT, 0.f));
		P.Comp->SetRelativeScale3D(P.ScaleRatio * S);

		const float FadeIn = FMath::Clamp(LocalT / 0.14f, 0.f, 1.f);
		const float FadeOut = FMath::Pow(FMath::Clamp(1.f - U, 0.f, 1.f), 1.35f);
		const float Opacity = P.PeakOpacity * FadeIn * FadeOut;
		const float Dissolve = FMath::Lerp(0.06f, 0.92f, FMath::Pow(U, 1.15f));
		const float CoreGlow = FMath::Clamp(1.f - LocalT / 0.24f, 0.f, 1.f) * 1.4f;

		P.MID->SetScalarParameterValue(TEXT("Opacity"), Opacity);
		P.MID->SetScalarParameterValue(TEXT("Dissolve"), Dissolve);
		P.MID->SetScalarParameterValue(TEXT("CoreGlow"), CoreGlow);
		P.MID->SetScalarParameterValue(TEXT("PanPhase"), P.Seed + LocalT * 0.45f);
		P.Comp->SetVisibility(true);
	}
}
