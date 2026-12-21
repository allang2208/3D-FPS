#include "M440IncendiaryFX.h"
#include "ThrowableTypes.h"
#include "XM108ExplosionFX.h"

#include "../../Monsters/DemolisherBombProjectile.h"
#include "../../Skills/FPSFireballProjectile.h"
#include "../../Weapons/ThermalTargetSubsystem.h"
#include "../../WorldGeneration/FluidPresentationSubsystem.h"
#include "../../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "../../WorldGeneration/VillagePresentationView.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
bool IsM440DedicatedServerRuntime(const UWorld* World)
{
	if (!World) return IsRunningDedicatedServer();
	if (World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return true;
	}
	if (const UGameInstance* GI = World->GetGameInstance())
	{
		if (GI->IsDedicatedServerInstance())
		{
			return true;
		}
	}
	return false;
}

void ConfigureThermiteMesh(UStaticMeshComponent* Comp, float CullDist = 6800.f)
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

AM440IncendiaryFX::AM440IncendiaryFX()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	// Per ue5-lighting-workflow: unshadowed, zero volumetric shadow, tight k=7.2 non-inverse-square falloff
	FireLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ThermiteFireLight"));
	FireLight->SetupAttachment(Root);
	FireLight->SetMobility(EComponentMobility::Movable);
	FireLight->SetCastShadows(false);
	FireLight->SetCastVolumetricShadow(false);
	FireLight->SetVolumetricScatteringIntensity(0.f);
	FireLight->SetUseInverseSquaredFalloff(false);
	FireLight->SetIntensityUnits(ELightUnits::Unitless);
	FireLight->SetLightFalloffExponent(7.2f);
	FireLight->SetInverseExposureBlend(0.72f);
	FireLight->SetSourceRadius(18.f);
	FireLight->SetSoftSourceRadius(34.f);
	FireLight->SetSpecularScale(0.28f);
	FireLight->SetMaxDrawDistance(3200.f);
	FireLight->SetMaxDistanceFadeRange(520.f);
	FireLight->SetLightColor(FLinearColor(1.0f, 0.88f, 0.62f));
	FireLight->SetIntensity(0.f);
	FireLight->SetAttenuationRadius(480.f);

	MoltenPoolMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MoltenPoolMesh"));
	MoltenPoolMesh->SetupAttachment(Root);
	ConfigureThermiteMesh(MoltenPoolMesh, 6800.f);
	MoltenPoolMesh->SetVisibility(false);

	GroundMistRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ThermiteGroundMistRing"));
	GroundMistRing->SetupAttachment(Root);
	ConfigureThermiteMesh(GroundMistRing, 7200.f);
	GroundMistRing->SetVisibility(false);

	SparkISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("ThermiteSparkISM"));
	SparkISM->SetupAttachment(Root);
	ConfigureThermiteMesh(SparkISM, 5500.f);
}

AM440IncendiaryFX* AM440IncendiaryFX::SpawnFireZoneLocal(
	UWorld* World,
	const FVector& GroundOrigin,
	const FVector& GroundNormal,
	const FVector& IgnitionOrigin,
	float RadiusCm,
	float BurnDurationSeconds,
	float InitialElapsedSeconds,
	bool bHasGroundedFireZone)
{
	if (!World || IsM440DedicatedServerRuntime(World))
	{
		return nullptr;
	}

	const FVector SafeNormal = GroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FRotator GroundRot = FRotationMatrix::MakeFromZ(SafeNormal).Rotator();

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto* FX = World->SpawnActor<AM440IncendiaryFX>(AM440IncendiaryFX::StaticClass(), GroundOrigin, GroundRot, Params);
	if (FX)
	{
		FX->InitFireZone(
			GroundOrigin,
			SafeNormal,
			IgnitionOrigin,
			FMath::Clamp(RadiusCm, 180.f, 900.f),
			FMath::Clamp(BurnDurationSeconds, 1.5f, 18.f),
			FMath::Max(0.f, InitialElapsedSeconds),
			bHasGroundedFireZone);
	}
	return FX;
}

AM440IncendiaryFX* AM440IncendiaryFX::SpawnTrailPatchLocal(
	UWorld* World,
	const FVector& GroundOrigin,
	const FVector& GroundNormal,
	float RadiusCm,
	float BurnDurationSeconds,
	float InitialElapsedSeconds,
	bool bAllowLight,
	bool bAllowIgniteAudio,
	bool bAllowLoopAudio,
	bool bAllowCameraShake)
{
	if (!World || IsM440DedicatedServerRuntime(World))
	{
		return nullptr;
	}

	const FVector SafeNormal = GroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FRotator GroundRot = FRotationMatrix::MakeFromZ(SafeNormal).Rotator();

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto* FX = World->SpawnActor<AM440IncendiaryFX>(AM440IncendiaryFX::StaticClass(), GroundOrigin, GroundRot, Params);
	if (FX)
	{
		FX->InitFireZone(
			GroundOrigin,
			SafeNormal,
			GroundOrigin + SafeNormal * 10.f,
			FMath::Clamp(RadiusCm, 140.f, 460.f),
			FMath::Clamp(BurnDurationSeconds, 1.5f, 18.f),
			FMath::Max(0.f, InitialElapsedSeconds),
			/*bInHasGroundedFireZone=*/true,
			/*bInTrailPatchMode=*/true,
			bAllowLight,
			bAllowIgniteAudio,
			bAllowLoopAudio,
			bAllowCameraShake);
	}
	return FX;
}

void AM440IncendiaryFX::EndPlay(const EEndPlayReason::Type Reason)
{
	if (FireLoopAudio)
	{
		FireLoopAudio->Stop();
		FireLoopAudio = nullptr;
	}
	if (GroundFireNiagara)
	{
		GroundFireNiagara->Deactivate();
		GroundFireNiagara = nullptr;
	}
	Super::EndPlay(Reason);
}

void AM440IncendiaryFX::InitFireZone(
	const FVector& GroundOrigin,
	const FVector& GroundNormal,
	const FVector& IgnitionOrigin,
	float RadiusCm,
	float BurnDurationSeconds,
	float InitialElapsedSeconds,
	bool bInHasGroundedFireZone,
	bool bInTrailPatchMode,
	bool bInAllowLight,
	bool bInAllowIgniteAudio,
	bool bInAllowLoopAudio,
	bool bInAllowCameraShake)
{
	UWorld* World = GetWorld();
	if (!World || IsM440DedicatedServerRuntime(World))
	{
		Destroy();
		return;
	}

	ZoneOrigin = GroundOrigin;
	ZoneNormal = GroundNormal;
	IgnitionPoint = IgnitionOrigin;
	ZoneRadius = RadiusCm;
	bGroundedZone = bInHasGroundedFireZone;
	bTrailPatchMode = bInTrailPatchMode;
	bAllowLightLocal = bInAllowLight;
	BurnDuration = bGroundedZone ? BurnDurationSeconds : 0.85f;
	TotalLife = bGroundedZone ? (BurnDuration + (bTrailPatchMode ? 3.2f : 4.3f)) : 2.8f;
	Age = FMath::Clamp(InitialElapsedSeconds, 0.f, TotalLife);
	bInitialized = true;
	bLoopAudioFaded = false;

	if (Age >= TotalLife)
	{
		Destroy();
		return;
	}

	const float ScaleFactor = FMath::Clamp(ZoneRadius / 460.f, 0.55f, 1.75f);
	const FRotator UpRot = GetActorRotation();
	FRandomStream Rng(FMath::Rand());

	UStaticMesh* PoolMesh  = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM440MoltenDisc);
	UStaticMesh* RingMesh  = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshShockRingDisc);
	UStaticMesh* SparkMesh = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshM440SparkShard);
	UStaticMesh* PlumeMesh = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshSmokePlume);

	UMaterialInterface* MatPool  = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatM440MoltenPool);
	UMaterialInterface* MatRing  = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatGroundMistRing);
	UMaterialInterface* MatSpark = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatM440SparkShard);
	UMaterialInterface* MatFire  = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatBlastFireball);
	UMaterialInterface* MatSmoke = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatBillowSmoke);

	// 1) V1 Dynamic Firelight (tight k=7.2 unshadowed, white-gold flash -> flickering orange fire sea)
	if (FireLight)
	{
		if (bAllowLightLocal)
		{
			const float LightBudgetMul = bTrailPatchMode ? 0.58f : 1.0f;
			BaseFireLightIntensity = (bGroundedZone ? 9.5f : 0.f) * LightBudgetMul * FMath::Clamp(ScaleFactor, 0.75f, 1.35f);
			FireLight->SetRelativeLocation(FVector(0.f, 0.f, 44.f * ScaleFactor));
			FireLight->SetAttenuationRadius(FMath::Clamp(ZoneRadius * (bTrailPatchMode ? 1.85f : 1.15f), 320.f, 560.f));
			FireLight->SetVisibility(true);
		}
		else
		{
			BaseFireLightIntensity = 0.f;
			FireLight->SetIntensity(0.f);
			FireLight->SetVisibility(false);
		}
	}

	// 2) V1 Ground-Hugging Molten Thermite Slag & Cracked Ember Pool (SM_M440_MoltenDisc unit radius = 100 cm)
	if (bGroundedZone && MoltenPoolMesh && PoolMesh && MatPool)
	{
		MoltenPoolMesh->SetStaticMesh(PoolMesh);
		MoltenPoolMID = MoltenPoolMesh->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatPool);
		MoltenPoolMesh->SetRelativeLocation(FVector(0.f, 0.f, 1.5f));
		MoltenPoolMesh->SetRelativeRotation(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f));
		MoltenPoolMesh->SetVisibility(true);
	}

	// 3) V1 Single Unified Roaring Realistic Ground Fire Sea (NS_MeteorGroundFireR8 + Thermal Optics Heat Registration!)
	if (bGroundedZone)
	{
		if (auto* GroundSys = LoadObject<UNiagaraSystem>(nullptr, ThrowableAssets::NiagaraGroundFire))
		{
			GroundFireNiagara = UNiagaraFunctionLibrary::SpawnSystemAttached(
				GroundSys, Root, NAME_None,
				GroundOrigin + GroundNormal * 2.f, UpRot,
				EAttachLocation::KeepWorldPosition, false, false, ENCPoolMethod::None);
			if (GroundFireNiagara)
			{
				GroundFireNiagara->SetVariableFloat(TEXT("User.Radius"), ZoneRadius * 0.96f);
				GroundFireNiagara->SetVariableFloat(TEXT("User.FuelLevel"), 1.f);
				GroundFireNiagara->SetVariableFloat(TEXT("User.VisualFade"), 1.f);
				GroundFireNiagara->SetVariableFloat(TEXT("User.FieldAge"), Age);
				GroundFireNiagara->SetVariableFloat(TEXT("User.FieldDuration"), BurnDuration);
				GroundFireNiagara->SetVariableVec3(TEXT("User.Wind"), FVector::ZeroVector);
				GroundFireNiagara->SetVariableVec4(TEXT("User.ViewEye"), FVector4(900.f, -1200.f, 430.f, 0.25f));
				GroundFireNiagara->SetCastShadow(false);
				GroundFireNiagara->SetSystemFixedBounds(FBox(
					FVector(-ZoneRadius * 1.35f, -ZoneRadius * 1.35f, -120.f),
					FVector(ZoneRadius * 1.35f, ZoneRadius * 1.35f, 460.f)));
				GroundFireNiagara->Activate(true);
				UThermalTargetSubsystem::RegisterFire(
					GroundFireNiagara,
					FVector(ZoneRadius, ZoneRadius, 125.f),
					FVector(0.f, 0.f, 62.f));
			}
		}
	}

	// 4) V1 Initial Blinding Magnesium-Thermite Ignition Lobes at IgnitionPoint (0.00 -> 0.52s only!)
	if (Age < 0.55f && PlumeMesh && MatFire)
	{
		struct FFlashSpec { FVector Off; float S0; float S1; float Rise; float Delay; float Dur; };
		const FFlashSpec Specs[3] = {
			{ FVector(0.f, 0.f, 26.f),    0.26f, 1.72f, 92.f,  0.00f, 0.52f },
			{ FVector(34.f, -24.f, 34.f), 0.20f, 1.35f, 128.f, 0.02f, 0.44f },
			{ FVector(-30.f, 28.f, 30.f), 0.20f, 1.28f, 112.f, 0.03f, 0.42f },
		};
		const int32 LobeCount = bTrailPatchMode ? 2 : 3;
		for (int32 I = 0; I < LobeCount; ++I)
		{
			auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("ThermiteFlash_%d"), I));
			AddInstanceComponent(Comp);
			Comp->SetupAttachment(Root);
			ConfigureThermiteMesh(Comp, 6500.f);
			Comp->SetStaticMesh(PlumeMesh);
			Comp->RegisterComponent();
			auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatFire);
			if (MID) OwnedMIDs.Add(MID);
			Comp->SetWorldRotation(FRotator(Rng.FRandRange(-20.f, 20.f), Rng.FRandRange(0.f, 360.f), Rng.FRandRange(-20.f, 20.f)));

			FThermiteFlashLobe Lobe;
			Lobe.Comp = Comp;
			Lobe.MID = MID;
			Lobe.WorldBase = IgnitionPoint + Specs[I].Off * ScaleFactor;
			Lobe.StartScale = Specs[I].S0 * ScaleFactor;
			Lobe.EndScale = Specs[I].S1 * ScaleFactor;
			Lobe.RiseCm = Specs[I].Rise * ScaleFactor;
			Lobe.Delay = Specs[I].Delay;
			Lobe.Duration = Specs[I].Dur;
			Lobe.Seed = Rng.FRandRange(0.f, 10.f);
			FlashLobes.Add(Lobe);
		}
	}

	// 4B) V2 XM-108-Caliber Ignition Smoke/Mist Curtain + 8 Outward-Surging Ground-Hugging Mist Billows
	if (Age < 0.55f && bGroundedZone)
	{
		if (GroundMistRing && RingMesh && MatRing)
		{
			GroundMistRing->SetStaticMesh(RingMesh);
			GroundMistRingMID = GroundMistRing->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatRing);
			if (GroundMistRingMID)
			{
				GroundMistRingMID->SetVectorParameterValue(TEXT("MistColor"), FLinearColor(0.20f, 0.16f, 0.13f, 1.f));
			}
			GroundMistRing->SetWorldLocation(ZoneOrigin + ZoneNormal * 4.f);
			GroundMistRing->SetWorldRotation((FQuat(ZoneNormal, Rng.FRandRange(0.f, 2.f * PI)) * FRotationMatrix::MakeFromZ(ZoneNormal).ToQuat()).Rotator());
			GroundMistRing->SetVisibility(true);
		}

		if (PlumeMesh && MatSmoke)
		{
			FVector TanX, TanY;
			ZoneNormal.FindBestAxisVectors(TanX, TanY);
			const int32 MistCount = bTrailPatchMode ? 3 : 8;
			for (int32 I = 0; I < MistCount; ++I)
			{
				const float Ang = (2.f * PI * I) / float(MistCount) + Rng.FRandRange(-0.18f, 0.18f);
				const FVector Dir = (TanX * FMath::Cos(Ang) + TanY * FMath::Sin(Ang)).GetSafeNormal();

				auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("ImpactMist_%d"), I));
				AddInstanceComponent(Comp);
				Comp->SetupAttachment(Root);
				ConfigureThermiteMesh(Comp, 7200.f);
				Comp->SetStaticMesh(PlumeMesh);
				Comp->RegisterComponent();
				auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatSmoke);
				if (MID) OwnedMIDs.Add(MID);
				if (MID)
				{
					MID->SetVectorParameterValue(TEXT("SmokeDarkColor"), FLinearColor(0.030f, 0.026f, 0.024f, 1.f));
					MID->SetVectorParameterValue(TEXT("SmokeLightColor"), FLinearColor(0.22f, 0.19f, 0.16f, 1.f));
				}

				FMistBillow B;
				B.Comp = Comp;
				B.MID = MID;
				B.StartWorld = ZoneOrigin + Dir * (24.f * ScaleFactor) + ZoneNormal * (28.f * ScaleFactor);
				B.InitVelWorld = Dir * (Rng.FRandRange(340.f, 540.f) * ScaleFactor)
					+ ZoneNormal * (Rng.FRandRange(45.f, 95.f) * ScaleFactor);
				B.ScaleRatio = FVector(1.16f, 1.16f, 0.60f);
				B.StartRadiusCm = Rng.FRandRange(44.f, 64.f) * ScaleFactor;
				B.EndRadiusCm = Rng.FRandRange(155.f, 225.f) * ScaleFactor;
				B.DragRate = 2.25f;
				B.BuoyancyCmPerSec = Rng.FRandRange(16.f, 34.f) * ScaleFactor;
				B.Delay = Rng.FRandRange(0.01f, 0.07f);
				B.Duration = Rng.FRandRange(2.4f, 3.6f);
				B.PeakOpacity = Rng.FRandRange(0.68f, 0.82f);
				B.YawRateDeg = Rng.FRandRange(-30.f, 30.f);
				B.PitchRateDeg = Rng.FRandRange(16.f, 38.f);
				B.Seed = Rng.FRandRange(0.f, 14.f);
				ImpactMistBillows.Add(B);
			}
		}
	}

	// 5) V2 XM-108-Caliber Dark Billowing Smoke (10 Continuous Rising + 6 Dedicated Finale Dissipation Wisps; compact 3+2 in trail mode!)
	if (PlumeMesh && MatSmoke)
	{
		const int32 ContinuousCount = bGroundedZone ? (bTrailPatchMode ? 3 : 10) : 4;
		for (int32 I = 0; I < ContinuousCount; ++I)
		{
			auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("ThermiteSmoke_%d"), I));
			AddInstanceComponent(Comp);
			Comp->SetupAttachment(Root);
			ConfigureThermiteMesh(Comp, 7200.f);
			Comp->SetStaticMesh(PlumeMesh);
			Comp->RegisterComponent();
			auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatSmoke);
			if (MID) OwnedMIDs.Add(MID);
			if (MID)
			{
				MID->SetVectorParameterValue(TEXT("SmokeDarkColor"), FLinearColor(0.012f, 0.013f, 0.015f, 1.f));
				MID->SetVectorParameterValue(TEXT("SmokeLightColor"), FLinearColor(0.155f, 0.148f, 0.140f, 1.f));
			}

			const float Ang = (2.f * PI * I) / float(ContinuousCount) + Rng.FRandRange(-0.30f, 0.30f);
			const float RadFrac = (I == 0) ? 0.08f : Rng.FRandRange(0.18f, 0.58f);
			FRisingSmoke S;
			S.Comp = Comp;
			S.MID = MID;
			S.BaseLocal = FVector(FMath::Cos(Ang) * ZoneRadius * RadFrac, FMath::Sin(Ang) * ZoneRadius * RadFrac, Rng.FRandRange(28.f, 52.f));
			S.DriftVelLocal = FVector(Rng.FRandRange(-42.f, 42.f), Rng.FRandRange(-42.f, 42.f), 0.f);
			S.CycleOffset = (float(I) / float(ContinuousCount)) * 3.1f;
			S.CycleDuration = Rng.FRandRange(2.9f, 3.9f);
			S.RiseVelCm = Rng.FRandRange(135.f, 225.f) * ScaleFactor;
			S.DragRate = 1.20f;
			S.BuoyancyCm = Rng.FRandRange(34.f, 64.f) * ScaleFactor;
			S.StartRadiusCm = Rng.FRandRange(48.f, 72.f) * ScaleFactor;
			S.EndRadiusCm = Rng.FRandRange(165.f, 255.f) * ScaleFactor;
			S.PeakOpacity = Rng.FRandRange(0.68f, 0.86f);
			S.YawRateDeg = Rng.FRandRange(-26.f, 26.f);
			S.PitchRateDeg = Rng.FRandRange(-18.f, 18.f);
			S.Seed = Rng.FRandRange(0.f, 20.f);
			S.bFinaleDissipation = false;
			SmokeColumns.Add(S);
		}

		// Dedicated Finale Smoldering Dissipation Plumes (recreates XM-108's graceful slow smoke shred & fade!)
		if (bGroundedZone)
		{
			const int32 FinaleCount = bTrailPatchMode ? 2 : 6;
			for (int32 I = 0; I < FinaleCount; ++I)
			{
				auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("FinaleSmoke_%d"), I));
				AddInstanceComponent(Comp);
				Comp->SetupAttachment(Root);
				ConfigureThermiteMesh(Comp, 7200.f);
				Comp->SetStaticMesh(PlumeMesh);
				Comp->RegisterComponent();
				auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatSmoke);
				if (MID) OwnedMIDs.Add(MID);
				if (MID)
				{
					MID->SetVectorParameterValue(TEXT("SmokeDarkColor"), FLinearColor(0.018f, 0.019f, 0.022f, 1.f));
					MID->SetVectorParameterValue(TEXT("SmokeLightColor"), FLinearColor(0.185f, 0.178f, 0.172f, 1.f));
				}

				const float Ang = (2.f * PI * I) / float(FinaleCount) + Rng.FRandRange(-0.25f, 0.25f);
				const float RadFrac = (I == 0) ? 0.06f : Rng.FRandRange(0.20f, 0.56f);
				FRisingSmoke S;
				S.Comp = Comp;
				S.MID = MID;
				S.BaseLocal = FVector(FMath::Cos(Ang) * ZoneRadius * RadFrac, FMath::Sin(Ang) * ZoneRadius * RadFrac, Rng.FRandRange(22.f, 44.f));
				S.DriftVelLocal = FVector(Rng.FRandRange(-36.f, 36.f), Rng.FRandRange(-36.f, 36.f), 0.f);
				S.FinaleStartAge = FMath::Max(0.f, BurnDuration - 0.95f) + float(I) * 0.16f;
				S.CycleDuration = Rng.FRandRange(3.6f, 4.4f);
				S.RiseVelCm = Rng.FRandRange(95.f, 155.f) * ScaleFactor;
				S.DragRate = 1.05f;
				S.BuoyancyCm = Rng.FRandRange(28.f, 52.f) * ScaleFactor;
				S.StartRadiusCm = Rng.FRandRange(56.f, 82.f) * ScaleFactor;
				S.EndRadiusCm = Rng.FRandRange(185.f, 275.f) * ScaleFactor;
				S.PeakOpacity = Rng.FRandRange(0.62f, 0.78f);
				S.YawRateDeg = Rng.FRandRange(-20.f, 20.f);
				S.PitchRateDeg = Rng.FRandRange(-14.f, 14.f);
				S.Seed = Rng.FRandRange(0.f, 20.f);
				S.bFinaleDissipation = true;
				SmokeColumns.Add(S);
			}
		}
	}

	// 6) V1 Single-DrawCall ISM White-Hot Popping Thermite Spark Fountain (48 full / 18 trail patch!)
	if (bGroundedZone && SparkISM && SparkMesh && MatSpark)
	{
		SparkISM->SetStaticMesh(SparkMesh);
		SparkISM->SetMaterial(0, MatSpark);
		const int32 SparkCount = bTrailPatchMode ? 18 : 48;
		SparkParticles.Reserve(SparkCount);
		for (int32 I = 0; I < SparkCount; ++I)
		{
			const float SpawnAng = Rng.FRandRange(0.f, 2.f * PI);
			const float SpawnR = ZoneRadius * FMath::Sqrt(Rng.FRandRange(0.01f, 0.68f));
			const float FlyAng = SpawnAng + Rng.FRandRange(-0.95f, 0.95f);
			const float HorizSpd = Rng.FRandRange(75.f, 340.f) * ScaleFactor;
			const float UpSpd = Rng.FRandRange(165.f, 440.f) * ScaleFactor;

			FSparkParticle P;
			P.SpawnLocal = FVector(FMath::Cos(SpawnAng) * SpawnR, FMath::Sin(SpawnAng) * SpawnR, Rng.FRandRange(6.f, 22.f));
			P.VelocityLocal = FVector(FMath::Cos(FlyAng) * HorizSpd, FMath::Sin(FlyAng) * HorizSpd, UpSpd);
			P.CycleOffset = Rng.FRandRange(0.f, 1.35f);
			P.CycleLife = Rng.FRandRange(0.55f, 1.25f);
			P.Scale = Rng.FRandRange(0.45f, 1.15f);
			SparkParticles.Add(P);
			SparkISM->AddInstance(FTransform(FRotator::ZeroRotator, P.SpawnLocal, FVector(0.001f)), false);
		}
		SparkISM->MarkRenderStateDirty();
	}

	// 7) V1 Ignition Burst Transients (skipped on late join!)
	if (Age < 0.35f)
	{
		if (auto* NiagaraSparks = LoadObject<UNiagaraSystem>(nullptr, ThrowableAssets::NiagaraSparkBurst))
		{
			UNiagaraFunctionLibrary::SpawnSystemAtLocation(
				World, NiagaraSparks, IgnitionPoint + FVector(0.f, 0.f, 16.f), UpRot,
				FVector(1.85f * ScaleFactor), true, true, ENCPoolMethod::AutoRelease);
		}
		if (!bTrailPatchMode)
		{
			if (auto* HeatMat = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatHeatShockwave))
			{
				if (auto* Wave = World->SpawnActor<AFireballShockwave>(IgnitionPoint + FVector(0.f, 0.f, 8.f), UpRot))
				{
					Wave->Setup(HeatMat, ZoneRadius * 1.15f, true);
				}
			}
		}
		if (bGroundedZone)
		{
			if (auto* GrassDeform = World->GetSubsystem<UGrassDeformSubsystem>())
			{
				GrassDeform->AddImpulse(GroundOrigin, ZoneRadius * 1.10f, 0.85f, 920.f);
			}

			// V1 Ground Scorch Crater Decal (disable duplicate point light since AM440IncendiaryFX owns calibrated k=7.2 FireLight!)
			FHitResult GroundHit;
			FCollisionQueryParams DecalQuery(SCENE_QUERY_STAT(M440ThermiteScorch), false, this);
			if (World->LineTraceSingleByChannel(
				GroundHit, GroundOrigin + GroundNormal * 42.f, GroundOrigin - GroundNormal * 150.f, ECC_WorldStatic, DecalQuery))
			{
				FActorSpawnParameters ScorchParams;
				ScorchParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				if (auto* Scorch = World->SpawnActor<ADemolisherScorchMark>(GroundHit.ImpactPoint, FRotator::ZeroRotator, ScorchParams))
				{
					Scorch->InitScorch(GroundHit.ImpactPoint, GroundHit.ImpactNormal, ZoneRadius * 0.92f, true);
					if (auto* DupLight = Scorch->FindComponentByClass<UPointLightComponent>())
					{
						DupLight->SetIntensity(0.f);
						DupLight->SetVisibility(false);
					}
				}
			}
		}

		// Mild thermal boom shake for nearby local players
		if (bInAllowCameraShake)
		{
			constexpr float ShakeMaxRange = 1250.f;
			const float ShakeMul = bTrailPatchMode ? 0.45f : 1.0f;
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				APlayerController* PC = It->Get();
				APawn* PlayerPawn = PC ? PC->GetPawn() : nullptr;
				if (!PC || !PC->IsLocalController() || !PlayerPawn || !PC->PlayerCameraManager) continue;
				const float Dist = FVector::Dist(IgnitionPoint, PlayerPawn->GetActorLocation());
				if (Dist < ShakeMaxRange)
				{
					const float Norm = FMath::Clamp(1.f - Dist / ShakeMaxRange, 0.f, 1.f);
					const float ShakeScale = FMath::Pow(Norm, 1.65f) * 0.52f * ShakeMul;
					PC->PlayerCameraManager->StartCameraShake(UXM108BlastCameraShake::StaticClass(), ShakeScale);
				}
			}
		}

		// Blistering 48kHz Thermite Canister Ignition FWOOSH-HISS-CRACK (3D attenuated!)
		if (bInAllowIgniteAudio)
		{
			USoundAttenuation* FireAtten = LoadObject<USoundAttenuation>(nullptr, ThrowableAssets::SoundAttenFire);
			if (!FireAtten) FireAtten = ThrowableAudio::GetBlastAttenuation();
			if (auto* IgniteSfx = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundThermiteIgnite))
			{
				UGameplayStatics::PlaySoundAtLocation(
					World, IgniteSfx, IgnitionPoint + FVector(0.f, 0.f, 18.f),
					bTrailPatchMode ? 0.88f : 1.18f, FMath::FRandRange(0.95f, 1.06f), 0.f, FireAtten);
			}
		}
	}

	// 8) Looping Chemical Fire-Sea Roar & Sizzle Audio (3D attenuated!)
	if (bInAllowLoopAudio && bGroundedZone && Age < BurnDuration - 0.3f)
	{
		USoundAttenuation* FireAtten = LoadObject<USoundAttenuation>(nullptr, ThrowableAssets::SoundAttenFire);
		if (!FireAtten) FireAtten = ThrowableAudio::GetFoleyAttenuation();
		if (auto* LoopSfx = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundFireZoneLoop))
		{
			FireLoopAudio = UGameplayStatics::SpawnSoundAtLocation(
				World, LoopSfx, GroundOrigin + GroundNormal * 20.f, FRotator::ZeroRotator,
				0.72f, FMath::FRandRange(0.96f, 1.04f), 0.f, FireAtten, nullptr, false);
		}
	}

	AdvanceVisualTime(Age);
	SetActorTickEnabled(true);
	SetLifeSpan(FMath::Max(0.25f, TotalLife - Age + 0.25f));
}

void AM440IncendiaryFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bInitialized) return;

	WindAccum += DeltaSeconds;
	AdvanceVisualTime(Age + DeltaSeconds);

	if (Age >= TotalLife)
	{
		Destroy();
	}
}

void AM440IncendiaryFX::AdvanceVisualTime(float NewAgeSeconds)
{
	Age = FMath::Max(0.f, NewAgeSeconds);
	const float RemainingBurn = FMath::Max(0.f, BurnDuration - Age);
	const float Fuel = bGroundedZone ? FMath::SmoothStep(0.f, 1.35f, RemainingBurn) : 0.f;
	const float VisualFade = bGroundedZone ? FMath::Clamp(RemainingBurn / 0.45f, 0.f, 1.f) : 0.f;
	const float EmberCool = bGroundedZone ? FMath::Clamp(1.f - FMath::Max(0.f, Age - BurnDuration) / 3.4f, 0.f, 1.f) : 0.f;
	const float ScaleFactor = FMath::Clamp(ZoneRadius / 460.f, 0.55f, 1.75f);

	// 1) V1 Firelight: blinding magnesium-white ignition spike -> flickering roaring orange firelight -> cooling red ember
	if (FireLight && bAllowLightLocal)
	{
		const float FlashPulse = FMath::Exp(-Age * 6.8f) * (bTrailPatchMode ? 0.38f : 1.0f);
		const float Flicker = 0.88f + 0.08f * FMath::Sin(Age * 15.7f) + 0.05f * FMath::Sin(Age * 29.3f + 1.4f);
		const float Intensity = (FlashPulse * 24.f) + (BaseFireLightIntensity * Fuel * Flicker) + ((bTrailPatchMode ? 0.9f : 1.6f) * EmberCool * (1.f - Fuel));
		const FLinearColor FlashCol(1.0f, 0.95f, 0.80f);
		const FLinearColor BurnCol(1.0f, 0.42f, 0.08f);
		const FLinearColor EmberCol(0.90f, 0.18f, 0.03f);
		FLinearColor Col = FMath::Lerp(EmberCol, BurnCol, Fuel);
		Col = FMath::Lerp(Col, FlashCol, FMath::Clamp(FlashPulse * 1.4f, 0.f, 1.f));
		FireLight->SetLightColor(Col);
		FireLight->SetIntensity(Intensity);
	}

	// 2) V1 Organic Glowing Molten Thermite Slag Pool
	if (MoltenPoolMesh && MoltenPoolMID)
	{
		const float SpreadAlpha = 1.f - FMath::Exp(-Age * 11.5f);
		const float TargetScale = (ZoneRadius / 100.f) * FMath::Lerp(0.28f, 1.04f, SpreadAlpha);
		MoltenPoolMesh->SetRelativeScale3D(FVector(TargetScale, TargetScale, 1.f));

		const float PoolHeat = FMath::Lerp(0.28f * EmberCool, 1.08f + 0.35f * FMath::Exp(-Age * 3.5f), Fuel);
		const float PoolOpacity = FMath::Clamp(FMath::Min(SpreadAlpha * 2.5f, 1.f) * FMath::Lerp(EmberCool, 0.96f, Fuel), 0.f, 0.96f);
		MoltenPoolMID->SetScalarParameterValue(TEXT("Heat"), PoolHeat);
		MoltenPoolMID->SetScalarParameterValue(TEXT("Opacity"), PoolOpacity);
		MoltenPoolMID->SetScalarParameterValue(TEXT("PulsePhase"), Age);
		MoltenPoolMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 16.5f);
		MoltenPoolMesh->SetVisibility(PoolOpacity > 0.01f);
	}

	// 3) V1 Single Unified Roaring Realistic Niagara Ground Fire Sea (NS_MeteorGroundFireR8)
	if (GroundFireNiagara)
	{
		if (WindAccum >= 0.20f)
		{
			WindAccum = 0.f;
			if (UWorld* World = GetWorld())
			{
				auto* Budget = World->GetSubsystem<UFluidPresentationSubsystem>();
				const FVector Wind = Budget ? Budget->WindAt(ZoneOrigin).GetClampedToMaxSize(120.f) : FVector::ZeroVector;
				GroundFireNiagara->SetVariableVec3(TEXT("User.Wind"), Wind);
				FVector Eye;
				double FovScale = 1.0;
				if (VillagePresentationView::ClosestEye(*World, ZoneOrigin, ZoneRadius, Eye, FovScale))
				{
					const FVector LocalEye = GroundFireNiagara->GetComponentTransform().InverseTransformPosition(Eye);
					GroundFireNiagara->SetVariableVec4(TEXT("User.ViewEye"), FVector4(LocalEye, 0.25 * FovScale));
				}
			}
		}
		GroundFireNiagara->SetVariableFloat(TEXT("User.FieldAge"), Age);
		GroundFireNiagara->SetVariableFloat(TEXT("User.FieldDuration"), BurnDuration);
		GroundFireNiagara->SetVariableFloat(TEXT("User.FuelLevel"), Fuel);
		GroundFireNiagara->SetVariableFloat(TEXT("User.VisualFade"), VisualFade);
	}

	// 4) V1 Initial Magnesium-White Thermite Ignition Lobes
	for (FThermiteFlashLobe& Lobe : FlashLobes)
	{
		if (!Lobe.Comp || !Lobe.MID) continue;
		const float LocalT = (Age - Lobe.Delay) / FMath::Max(0.05f, Lobe.Duration);
		if (LocalT < 0.f || LocalT >= 1.f)
		{
			Lobe.Comp->SetVisibility(false);
			continue;
		}
		Lobe.Comp->SetVisibility(true);
		const float EaseOut = 1.f - FMath::Pow(1.f - LocalT, 2.6f);
		const float Sc = FMath::Lerp(Lobe.StartScale, Lobe.EndScale, EaseOut);
		Lobe.Comp->SetWorldLocation(Lobe.WorldBase + FVector(0.f, 0.f, Lobe.RiseCm * EaseOut));
		Lobe.Comp->SetWorldScale3D(FVector(Sc, Sc, Sc * 1.18f));
		Lobe.MID->SetScalarParameterValue(TEXT("PanPhase"), Age * 2.4f + Lobe.Seed);
		Lobe.MID->SetScalarParameterValue(TEXT("FireTemp"), FMath::Lerp(1.65f, 0.45f, LocalT));
		Lobe.MID->SetScalarParameterValue(TEXT("Opacity"), FMath::Sin(LocalT * PI) * 0.92f);
		Lobe.MID->SetScalarParameterValue(TEXT("EmissiveBoost"), FMath::Lerp(34.f, 12.f, LocalT));
	}

	// 4B) V2 Ground-Hugging Radial Thermal Soot/Heat-Mist Blast Curtain (XM-108 signature!)
	if (GroundMistRing && GroundMistRingMID)
	{
		const float LT = Age - 0.01f;
		constexpr float RingDur = 1.75f;
		if (LT >= 0.f && LT < RingDur)
		{
			const float U = FMath::Clamp(LT / RingDur, 0.f, 1.f);
			const float FastOut = 1.f - FMath::Pow(1.f - U, 4.0f);
			const float RadCm = FMath::Lerp(45.f, ZoneRadius * 1.15f, FastOut);
			const float Sxy = RadCm / 100.f;
			const float Sz = FMath::Lerp(0.75f, 2.6f, FMath::Pow(U, 0.65f)) * ScaleFactor;
			GroundMistRing->SetWorldScale3D(FVector(Sxy, Sxy, Sz));
			const float FadeIn = FMath::Clamp(LT / 0.05f, 0.f, 1.f);
			const float FadeOut = FMath::Pow(1.f - U, 1.35f);
			GroundMistRingMID->SetScalarParameterValue(TEXT("Opacity"), FadeIn * FadeOut * 0.90f);
			GroundMistRingMID->SetScalarParameterValue(TEXT("CoreGlow"), FMath::Exp(-LT * 3.8f) * 1.45f);
			GroundMistRingMID->SetScalarParameterValue(TEXT("ScrollPhase"), LT * 1.50f);
			GroundMistRing->SetVisibility(true);
		}
		else if (GroundMistRing->IsVisible())
		{
			GroundMistRing->SetVisibility(false);
		}
	}

	// 4C) V2 8 Outward-Surging Ground-Hugging Thermal Mist Billows (XM-108 exponential drag + caustic dissolve!)
	const float IgnitionGlow = FMath::Exp(-Age * 3.2f);
	for (FMistBillow& B : ImpactMistBillows)
	{
		if (!B.Comp || !B.MID) continue;
		const float LT = Age - B.Delay;
		if (LT >= 0.f && LT < B.Duration)
		{
			const float U = FMath::Clamp(LT / B.Duration, 0.f, 1.f);
			const float DragDisp = (1.f - FMath::Exp(-B.DragRate * LT)) / FMath::Max(0.1f, B.DragRate);
			const FVector Pos = B.StartWorld + B.InitVelWorld * DragDisp + FVector(0.f, 0.f, B.BuoyancyCmPerSec * LT);
			const float Expand = 1.f - FMath::Pow(1.f - U, 2.6f);
			const float S = FMath::Lerp(B.StartRadiusCm, B.EndRadiusCm, Expand) / 100.f;

			B.Comp->SetWorldLocation(Pos);
			B.Comp->SetWorldScale3D(B.ScaleRatio * S);
			B.Comp->SetWorldRotation(FRotator(B.PitchRateDeg * LT, B.YawRateDeg * LT + B.Seed * 30.f, 0.f));

			const float FadeIn = FMath::Clamp(LT / 0.09f, 0.f, 1.f);
			const float FadeOut = FMath::Pow(1.f - U, 1.25f);
			B.MID->SetScalarParameterValue(TEXT("Opacity"), FadeIn * FadeOut * B.PeakOpacity);
			B.MID->SetScalarParameterValue(TEXT("Dissolve"), FMath::Lerp(0.05f, 0.86f, FMath::Pow(U, 1.35f)));
			B.MID->SetScalarParameterValue(TEXT("CoreGlow"), FMath::Max(IgnitionGlow * 1.05f, Fuel * 0.55f));
			B.MID->SetScalarParameterValue(TEXT("PanPhase"), LT * 0.85f + B.Seed);
			B.Comp->SetVisibility(true);
		}
		else if (B.Comp->IsVisible())
		{
			B.Comp->SetVisibility(false);
		}
	}

	// 5) V2 XM-108-Caliber Billowing Dark Smoke & Slow Finale Caustic-Dissolve Wisps
	for (FRisingSmoke& S : SmokeColumns)
	{
		if (!S.Comp || !S.MID) continue;

		float LT = 0.f;
		float U = 0.f;
		float Op = 0.f;
		float Glow = 0.f;
		if (S.bFinaleDissipation)
		{
			LT = Age - S.FinaleStartAge;
			if (LT < 0.f || LT >= S.CycleDuration)
			{
				S.Comp->SetVisibility(false);
				continue;
			}
			U = FMath::Clamp(LT / S.CycleDuration, 0.f, 1.f);
			const float FadeIn = FMath::Clamp(LT / 0.32f, 0.f, 1.f);
			const float FadeOut = FMath::Pow(1.f - U, 1.18f);
			Op = S.PeakOpacity * FadeIn * FadeOut;
			Glow = (Fuel * 0.65f + EmberCool * 0.22f) * FMath::Pow(1.f - U, 1.3f);
		}
		else
		{
			const float TotalAge = Age + S.CycleOffset;
			const float CycleIdx = FMath::FloorToFloat(TotalAge / S.CycleDuration);
			const float CycleStartAge = CycleIdx * S.CycleDuration - S.CycleOffset;
			if (CycleStartAge > BurnDuration - 0.35f || Age < 0.04f)
			{
				S.Comp->SetVisibility(false);
				continue;
			}
			LT = FMath::Fmod(TotalAge, S.CycleDuration);
			U = FMath::Clamp(LT / S.CycleDuration, 0.f, 1.f);
			const float FadeIn = FMath::Clamp(LT / 0.22f, 0.f, 1.f);
			const float FadeOut = FMath::Pow(1.f - U, 1.12f);
			const float Master = bGroundedZone ? FMath::Clamp(Age / 0.25f, 0.f, 1.f) : FMath::Clamp(1.f - Age / TotalLife, 0.f, 1.f);
			Op = S.PeakOpacity * FadeIn * FadeOut * Master;
			Glow = Fuel * FMath::Pow(1.f - U, 1.3f) * 1.25f;
		}

		if (Op <= 0.01f)
		{
			S.Comp->SetVisibility(false);
			continue;
		}

		const float DragDisp = (1.f - FMath::Exp(-S.DragRate * LT)) / FMath::Max(0.1f, S.DragRate);
		const FVector Pos = S.BaseLocal
			+ S.DriftVelLocal * DragDisp
			+ FVector(0.f, 0.f, S.RiseVelCm * DragDisp + S.BuoyancyCm * LT);
		const float Expand = 1.f - FMath::Pow(1.f - U, 2.5f);
		const float Radius = FMath::Lerp(S.StartRadiusCm, S.EndRadiusCm, Expand);
		const float ScaleU = Radius / 100.f;

		S.Comp->SetVisibility(true);
		S.Comp->SetRelativeLocation(Pos);
		S.Comp->SetRelativeRotation(FRotator(S.PitchRateDeg * LT, S.Seed * 30.f + S.YawRateDeg * LT, 0.f));
		S.Comp->SetRelativeScale3D(FVector(ScaleU, ScaleU, ScaleU * FMath::Lerp(1.12f, 0.90f, U)));
		S.MID->SetScalarParameterValue(TEXT("PanPhase"), LT * 0.58f + S.Seed);
		S.MID->SetScalarParameterValue(TEXT("Opacity"), Op);
		S.MID->SetScalarParameterValue(TEXT("Dissolve"), FMath::Lerp(0.05f, S.bFinaleDissipation ? 0.92f : 0.88f, FMath::Pow(U, 1.32f)));
		S.MID->SetScalarParameterValue(TEXT("CoreGlow"), Glow);
	}

	// 6) V1 48-Particle Single-DrawCall ISM White-Hot Thermite Spark Fountain
	if (SparkISM && !SparkParticles.IsEmpty())
	{
		constexpr float Gravity = 760.f;
		const int32 Count = SparkParticles.Num();
		for (int32 I = 0; I < Count; ++I)
		{
			const FSparkParticle& P = SparkParticles[I];
			const float TAge = Age + P.CycleOffset;
			const float CycleIdx = FMath::FloorToFloat(TAge / P.CycleLife);
			const float CycleStart = CycleIdx * P.CycleLife - P.CycleOffset;
			if (CycleStart > BurnDuration - 0.15f || Age < 0.01f)
			{
				SparkISM->UpdateInstanceTransform(I, FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(0.0001f)), false, false, true);
				continue;
			}

			const float LocalT = FMath::Fmod(TAge, P.CycleLife);
			const float Norm = LocalT / P.CycleLife;

			const float CycleYaw = CycleIdx * 1.6180339f * 2.f * PI;
			const FVector SpPos = P.SpawnLocal.RotateAngleAxis(FMath::RadiansToDegrees(CycleYaw), FVector::UpVector);
			const FVector InitV = P.VelocityLocal.RotateAngleAxis(FMath::RadiansToDegrees(CycleYaw), FVector::UpVector);

			FVector Pos = SpPos + InitV * LocalT + FVector(0.f, 0.f, -0.5f * Gravity * LocalT * LocalT);
			FVector Vel = InitV + FVector(0.f, 0.f, -Gravity * LocalT);
			if (Pos.Z < 3.f)
			{
				Pos.Z = 3.f + FMath::Abs(Pos.Z - 3.f) * 0.42f;
				Vel.Z = FMath::Abs(Vel.Z) * 0.45f;
			}

			const float Fade = (1.f - Norm) * FMath::Clamp(Fuel * 1.25f, 0.f, 1.f);
			const float Sc = P.Scale * Fade;
			const FRotator StreakRot = Vel.IsNearlyZero() ? FRotator::ZeroRotator : Vel.Rotation();
			const float StretchX = FMath::Clamp(Vel.Size() / 220.f, 0.55f, 2.4f);
			SparkISM->UpdateInstanceTransform(
				I,
				FTransform(StreakRot, Pos, FVector(Sc * StretchX, Sc, Sc)),
				false, false, true);
		}
		SparkISM->MarkRenderStateDirty();
	}

	// 7) Smooth Audio Fade-Out at end of fire burn
	if (FireLoopAudio && !bLoopAudioFaded && RemainingBurn <= 0.45f)
	{
		bLoopAudioFaded = true;
		FireLoopAudio->FadeOut(0.65f, 0.f);
		FireLoopAudio = nullptr;
	}
}
