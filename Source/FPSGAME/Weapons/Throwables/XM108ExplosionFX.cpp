#include "XM108ExplosionFX.h"
#include "ThrowableTypes.h"

#include "../../Monsters/DemolisherBombProjectile.h"
#include "../../Skills/FPSFireballProjectile.h"
#include "../../WorldGeneration/FluidPresentationSubsystem.h"
#include "../../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "Animation/AnimSequence.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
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
#include "UObject/StrongObjectPtr.h"

namespace ThrowableAudio
{
USoundAttenuation* GetBlastAttenuation()
{
	static TStrongObjectPtr<USoundAttenuation> Cached;
	if (!Cached.IsValid())
	{
		USoundAttenuation* Atten = NewObject<USoundAttenuation>(GetTransientPackage(), TEXT("ThrowableBlastAttenuation"));
		Atten->Attenuation.bAttenuate = true;
		Atten->Attenuation.bSpatialize = true;
		Atten->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::Logarithmic;
		Atten->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		Atten->Attenuation.AttenuationShapeExtents = FVector(650.f, 0.f, 0.f);
		Atten->Attenuation.FalloffDistance = 4800.f;
		Cached.Reset(Atten);
	}
	return Cached.Get();
}

USoundAttenuation* GetFoleyAttenuation()
{
	static TStrongObjectPtr<USoundAttenuation> Cached;
	if (!Cached.IsValid())
	{
		USoundAttenuation* Atten = NewObject<USoundAttenuation>(GetTransientPackage(), TEXT("ThrowableFoleyAttenuation"));
		Atten->Attenuation.bAttenuate = true;
		Atten->Attenuation.bSpatialize = true;
		Atten->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::Logarithmic;
		Atten->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		Atten->Attenuation.AttenuationShapeExtents = FVector(240.f, 0.f, 0.f);
		Atten->Attenuation.FalloffDistance = 2000.f;
		Cached.Reset(Atten);
	}
	return Cached.Get();
}
} // namespace ThrowableAudio

namespace
{
void ConfigureBlastVfxMesh(UStaticMeshComponent* Comp, float CullDist = 7500.f)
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
// UXM108BlastCameraShake — Visceral Shockwave Concussion Impulse + Pressure Rumble
// ============================================================================

UXM108BlastCameraShake::UXM108BlastCameraShake(const FObjectInitializer& Initializer)
	: Super(Initializer)
{
	bSingleInstance = false;
	SetRootShakePattern(CreateDefaultSubobject<UXM108BlastShakePattern>(TEXT("XM108ConcussionImpulse")));
}

void UXM108BlastShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& Info) const
{
	Info.Duration = FCameraShakeDuration(0.52f);
	Info.BlendIn = 0.005f;
	Info.BlendOut = 0.14f;
}

void UXM108BlastShakePattern::UpdateShakePatternImpl(
	const FCameraShakePatternUpdateParams& Params,
	FCameraShakePatternUpdateResult& Result)
{
	Age += Params.DeltaTime;
	const float T = FMath::Clamp(Age / 0.52f, 0.f, 1.f);
	// Sharp violent shock impulse (0..0.14s) + heavy rolling pressure tremor (0.14..0.52s)
	const float ShockSpike = FMath::Exp(-Age * 16.f);
	const float RumbleEnv = FMath::Square(1.f - T);

	const float PitchDeg = (2.15f * FMath::Sin(Age * 72.f) * ShockSpike) + (0.85f * FMath::Sin(Age * 31.f + 0.7f) * RumbleEnv);
	const float YawDeg   = (0.95f * FMath::Sin(Age * 58.f + 1.4f) * ShockSpike) + (0.42f * FMath::Cos(Age * 26.f) * RumbleEnv);
	const float RollDeg  = (1.65f * FMath::Sin(Age * 64.f + 0.5f) * ShockSpike) + (0.65f * FMath::Sin(Age * 29.f + 2.1f) * RumbleEnv);

	Result.Rotation = FRotator(PitchDeg, YawDeg, RollDeg);
	Result.Location = FVector(
		-2.4f * FMath::Sin(Age * 54.f) * (0.6f * ShockSpike + 0.4f * RumbleEnv),
		 1.1f * FMath::Sin(Age * 47.f + 1.1f) * RumbleEnv,
		 1.8f * FMath::Sin(Age * 68.f) * (0.65f * ShockSpike + 0.35f * RumbleEnv));
	// Brief supersonic air-pressure FOV kick!
	Result.FOV = 2.6f * FMath::Sin(FMath::Clamp(Age / 0.12f, 0.f, 1.f) * PI) * ShockSpike;
}

// ============================================================================
// AXM108DetachedPart — Tumbling Safety Spoon / Hex Pull-Ring (Client-Only)
// ============================================================================

AXM108DetachedPart::AXM108DetachedPart()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = false;

	PartMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PartMesh"));
	SetRootComponent(PartMesh);
	PartMesh->SetMobility(EComponentMobility::Movable);
	PartMesh->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
	PartMesh->SetCollisionObjectType(ECC_PhysicsBody);
	PartMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	PartMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	PartMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	PartMesh->SetCanEverAffectNavigation(false);
	PartMesh->SetCastShadow(false);
	PartMesh->SetVisibleInRayTracing(false);
	PartMesh->bAffectDistanceFieldLighting = false;
	PartMesh->bReceivesDecals = false;
	PartMesh->SetCullDistance(2800.f);
	PartMesh->SetLinearDamping(0.25f);
	PartMesh->SetAngularDamping(0.35f);
}

void AXM108DetachedPart::SpawnLocal(
	UWorld* World,
	UStaticMesh* MeshAsset,
	const FTransform& WorldTransform,
	const FVector& LinearVel,
	const FVector& AngularVelDeg,
	float LifeSeconds)
{
	if (!World || !MeshAsset || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
		return;

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto* Actor = World->SpawnActor<AXM108DetachedPart>(AXM108DetachedPart::StaticClass(), WorldTransform, Params);
	if (!Actor || !Actor->PartMesh) return;

	Actor->PartMesh->SetStaticMesh(MeshAsset);
	Actor->PartMesh->SetMassOverrideInKg(NAME_None, 0.045f, true);
	Actor->PartMesh->SetUseCCD(true);
	Actor->PartMesh->SetSimulatePhysics(true);
	Actor->PartMesh->SetPhysicsLinearVelocity(LinearVel);
	Actor->PartMesh->SetPhysicsAngularVelocityInDegrees(AngularVelDeg);
	Actor->SetLifeSpan(FMath::Clamp(LifeSeconds, 1.5f, 8.f));
}

// ============================================================================
// AXM108ExplosionFX — AAA Shockwave + Ground Mist/Dust Curtain + Volumetric Smoke
// ============================================================================

AXM108ExplosionFX::AXM108ExplosionFX()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	// Per ue5-lighting-workflow: unshadowed, tight k=7.2 non-inverse-square falloff, rapid 0.25s fade
	BlastFlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("BlastFlashLight"));
	BlastFlashLight->SetupAttachment(Root);
	BlastFlashLight->SetMobility(EComponentMobility::Movable);
	BlastFlashLight->SetCastShadows(false);
	BlastFlashLight->SetCastVolumetricShadow(false);
	BlastFlashLight->SetUseInverseSquaredFalloff(false);
	BlastFlashLight->SetIntensityUnits(ELightUnits::Unitless);
	BlastFlashLight->SetLightFalloffExponent(7.2f);
	BlastFlashLight->SetInverseExposureBlend(0.72f);
	BlastFlashLight->SetLightColor(FLinearColor(1.0f, 0.86f, 0.58f));
	BlastFlashLight->SetIntensity(0.f);
	BlastFlashLight->SetSourceRadius(24.f);
	BlastFlashLight->SetSoftSourceRadius(42.f);
	BlastFlashLight->SetVolumetricScatteringIntensity(0.f);
	BlastFlashLight->SetMaxDrawDistance(6500.f);
	BlastFlashLight->SetVisibility(false);

	OuterShockDome = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("OuterShockDome"));
	OuterShockDome->SetupAttachment(Root);
	ConfigureBlastVfxMesh(OuterShockDome, 8000.f);
	OuterShockDome->SetVisibility(false);

	InnerShockDome = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("InnerShockDome"));
	InnerShockDome->SetupAttachment(Root);
	ConfigureBlastVfxMesh(InnerShockDome, 8000.f);
	InnerShockDome->SetVisibility(false);

	PrimaryMistRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PrimaryMistRing"));
	PrimaryMistRing->SetupAttachment(Root);
	ConfigureBlastVfxMesh(PrimaryMistRing, 8000.f);
	PrimaryMistRing->SetVisibility(false);

	SecondaryMistRing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SecondaryMistRing"));
	SecondaryMistRing->SetupAttachment(Root);
	ConfigureBlastVfxMesh(SecondaryMistRing, 8000.f);
	SecondaryMistRing->SetVisibility(false);

	DebrisISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DebrisISM"));
	DebrisISM->SetupAttachment(Root);
	DebrisISM->SetMobility(EComponentMobility::Movable);
	DebrisISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DebrisISM->SetGenerateOverlapEvents(false);
	DebrisISM->SetCanEverAffectNavigation(false);
	DebrisISM->SetCastShadow(false);
	DebrisISM->SetVisibleInRayTracing(false);
	DebrisISM->bAffectDistanceFieldLighting = false;
	DebrisISM->bReceivesDecals = false;
	DebrisISM->SetCullDistance(5500.f);
}

AXM108ExplosionFX* AXM108ExplosionFX::SpawnBlastLocal(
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
	auto* FX = World->SpawnActor<AXM108ExplosionFX>(AXM108ExplosionFX::StaticClass(), Origin, UpRot, Params);
	if (FX)
	{
		FX->InitBlast(Origin, UpN, FMath::Max(200.f, BlastRadiusCM), IgnoreActor);
	}
	return FX;
}

AXM108ExplosionFX* AXM108ExplosionFX::SpawnBlastForQA(UObject* WorldContext, FVector Origin, FVector SurfaceNormal, float BlastRadiusCM)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return SpawnBlastLocal(World, Origin, SurfaceNormal, BlastRadiusCM, nullptr);
}

void AXM108ExplosionFX::PoseSkeletalMeshForQA(USkeletalMeshComponent* Comp, UAnimSequence* Anim, float TimeSec)
{
	if (!Comp || !Anim) return;
	Comp->SetUpdateAnimationInEditor(true);
	Comp->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	Comp->PlayAnimation(Anim, false);
	Comp->SetPosition(FMath::Clamp(TimeSec, 0.f, Anim->GetPlayLength()), false);
	Comp->TickAnimation(0.f, false);
	Comp->RefreshBoneTransforms();
	Comp->UpdateComponentToWorld();
	Comp->RecreateRenderState_Concurrent();
}

void AXM108ExplosionFX::InitBlast(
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
	TotalLife = 5.6f;
	bInitialized = true;

	const float ScaleFactor = FMath::Clamp(BlastRadius / 680.f, 0.55f, 1.85f);
	const FRotator UpRot = GetActorRotation();
	FRandomStream Rng(FMath::Rand());

	// Load custom AAA VFX meshes & SM6 materials
	UStaticMesh* DomeMesh  = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshShockDome);
	UStaticMesh* RingMesh  = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshShockRingDisc);
	UStaticMesh* PlumeMesh = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshSmokePlume);
	UStaticMesh* ChunkMesh = LoadObject<UStaticMesh>(nullptr, ThrowableAssets::MeshDebrisChunk);

	UMaterialInterface* MatFire   = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatBlastFireball);
	UMaterialInterface* MatDome   = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatShockwaveDome);
	UMaterialInterface* MatRing   = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatGroundMistRing);
	UMaterialInterface* MatSmoke  = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatBillowSmoke);
	UMaterialInterface* MatDebris = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatDebrisChunk);

	// 1) Blinding transient flash light (k=7.2 unshadowed)
	if (BlastFlashLight)
	{
		PeakLightIntensity = 22.f * ScaleFactor;
		BlastFlashLight->SetRelativeLocation(FVector(0.f, 0.f, 62.f * ScaleFactor));
		BlastFlashLight->SetAttenuationRadius(FMath::Clamp(BlastRadius * 1.95f, 650.f, 1650.f));
		BlastFlashLight->SetIntensity(PeakLightIntensity);
		BlastFlashLight->SetVisibility(true);
	}

	// 2) Single Razor-Thin Supersonic Mach Condensation Shockwave Dome (InnerShockDome stays hidden to avoid double glass-bubble look)
	if (OuterShockDome && DomeMesh && MatDome)
	{
		OuterShockDome->SetStaticMesh(DomeMesh);
		OuterShockDomeMID = OuterShockDome->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatDome);
		OuterShockDome->SetRelativeLocation(FVector(0.f, 0.f, -8.f));
		OuterShockDome->SetVisibility(true);
	}

	// 3) Dual Ground-Hugging Supersonic Smoke/Dust/Mist Blast Curtain Rings
	if (PrimaryMistRing && RingMesh && MatRing)
	{
		PrimaryMistRing->SetStaticMesh(RingMesh);
		PrimaryMistRingMID = PrimaryMistRing->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatRing);
		if (PrimaryMistRingMID)
			PrimaryMistRingMID->SetVectorParameterValue(TEXT("MistColor"), FLinearColor(0.24f, 0.22f, 0.20f, 1.f));
		PrimaryMistRing->SetRelativeLocation(FVector(0.f, 0.f, 4.f));
		PrimaryMistRing->SetRelativeRotation(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f));
		PrimaryMistRing->SetVisibility(true);
	}
	if (SecondaryMistRing && RingMesh && MatRing)
	{
		SecondaryMistRing->SetStaticMesh(RingMesh);
		SecondaryMistRingMID = SecondaryMistRing->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatRing);
		if (SecondaryMistRingMID)
			SecondaryMistRingMID->SetVectorParameterValue(TEXT("MistColor"), FLinearColor(0.16f, 0.15f, 0.14f, 1.f));
		SecondaryMistRing->SetRelativeLocation(FVector(0.f, 0.f, 8.f));
		SecondaryMistRing->SetRelativeRotation(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f));
		SecondaryMistRing->SetVisibility(true);
	}

	// 4) Incandescent Turbulent Fireball Cores (3 overlapping boiling fire lobes for volumetric depth)
	if (PlumeMesh && MatFire)
	{
		struct FFireSpec { FVector Off; float S0; float S1; float Rise; float Delay; float Dur; };
		const FFireSpec Specs[3] = {
			{ FVector(0.f, 0.f, 38.f),    0.32f, 2.05f, 82.f,  0.00f, 0.42f },
			{ FVector(28.f, -22.f, 52.f), 0.25f, 1.65f, 118.f, 0.02f, 0.36f },
			{ FVector(-24.f, 26.f, 46.f), 0.25f, 1.58f, 105.f, 0.03f, 0.34f },
		};
		for (int32 I = 0; I < 3; ++I)
		{
			auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("FireLobe_%d"), I));
			AddInstanceComponent(Comp);
			Comp->SetupAttachment(Root);
			ConfigureBlastVfxMesh(Comp, 7500.f);
			Comp->SetStaticMesh(PlumeMesh);
			Comp->RegisterComponent();
			auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatFire);
			if (MID) OwnedMIDs.Add(MID);
			Comp->SetRelativeRotation(FRotator(Rng.FRandRange(-25.f, 25.f), Rng.FRandRange(0.f, 360.f), Rng.FRandRange(-25.f, 25.f)));

			FFireLobe Lobe;
			Lobe.Comp = Comp;
			Lobe.MID = MID;
			Lobe.OffsetLocal = Specs[I].Off * ScaleFactor;
			Lobe.StartScale = Specs[I].S0 * ScaleFactor;
			Lobe.EndScale = Specs[I].S1 * ScaleFactor;
			Lobe.RiseCm = Specs[I].Rise * ScaleFactor;
			Lobe.Delay = Specs[I].Delay;
			Lobe.Duration = Specs[I].Dur;
			Lobe.Seed = Rng.FRandRange(0.f, 10.f);
			FireLobes.Add(Lobe);
		}
	}

	// 5) 14 Ground-Hugging Radial Rolling Dust/Mist Shockwave Billows + 10 Rising Dark Charcoal Tactical Smoke Plumes
	if (PlumeMesh && MatSmoke)
	{
		// A. 14 Radial ground-hugging mist & dust shock billows whipping outward along the blast wave!
		constexpr int32 GroundMistCount = 14;
		for (int32 I = 0; I < GroundMistCount; ++I)
		{
			const float BaseAngle = (2.f * PI * I) / GroundMistCount + Rng.FRandRange(-0.14f, 0.14f);
			const FVector Dir(FMath::Cos(BaseAngle), FMath::Sin(BaseAngle), 0.f);
			const bool bOuterFast = (I % 2 == 0);

			auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("GroundMist_%d"), I));
			AddInstanceComponent(Comp);
			Comp->SetupAttachment(Root);
			ConfigureBlastVfxMesh(Comp, 7500.f);
			Comp->SetStaticMesh(PlumeMesh);
			Comp->RegisterComponent();
			auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatSmoke);
			if (MID) OwnedMIDs.Add(MID);
			if (MID)
			{
				// Gritty ash-tan & dusty battlefield mist shockwave billows (NOT pale white!)
				MID->SetVectorParameterValue(TEXT("SmokeDarkColor"),
					bOuterFast ? FLinearColor(0.065f, 0.060f, 0.054f, 1.f) : FLinearColor(0.042f, 0.038f, 0.035f, 1.f));
				MID->SetVectorParameterValue(TEXT("SmokeLightColor"),
					bOuterFast ? FLinearColor(0.28f, 0.26f, 0.23f, 1.f) : FLinearColor(0.21f, 0.195f, 0.175f, 1.f));
			}
			Comp->SetRelativeRotation(FRotator(Rng.FRandRange(-15.f, 15.f), FMath::RadiansToDegrees(BaseAngle), Rng.FRandRange(-15.f, 15.f)));

			FSmokeBillow B;
			B.Comp = Comp;
			B.MID = MID;
			B.StartLocal = Dir * (32.f * ScaleFactor) + FVector(0.f, 0.f, (bOuterFast ? 28.f : 42.f) * ScaleFactor);
			B.InitVelLocal = Dir * (Rng.FRandRange(bOuterFast ? 680.f : 440.f, bOuterFast ? 960.f : 640.f) * ScaleFactor)
				+ FVector(0.f, 0.f, Rng.FRandRange(45.f, 115.f) * ScaleFactor);
			B.ScaleRatio = FVector(1.18f, 1.18f, bOuterFast ? 0.56f : 0.68f); // Ground-hugging mist curtain silhouette!
			B.StartRadiusCm = Rng.FRandRange(48.f, 68.f) * ScaleFactor;
			B.EndRadiusCm = Rng.FRandRange(185.f, 255.f) * ScaleFactor;
			B.DragRate = bOuterFast ? 2.45f : 1.95f;
			B.BuoyancyCmPerSec = Rng.FRandRange(12.f, 28.f) * ScaleFactor;
			B.Delay = Rng.FRandRange(0.01f, 0.06f);
			B.Duration = Rng.FRandRange(2.4f, 3.8f);
			B.PeakOpacity = bOuterFast ? 0.72f : 0.84f;
			B.YawRateDeg = Rng.FRandRange(-32.f, 32.f);
			B.PitchRateDeg = Rng.FRandRange(18.f, 44.f);
			B.Seed = Rng.FRandRange(0.f, 12.f);
			B.bGroundMist = true;
			Billows.Add(B);
		}

		// B. 12 Rising multi-lobe heavy dark-charcoal military Comp-B tactical smoke column plumes (including dense center stem)!
		constexpr int32 RisingPlumeCount = 12;
		for (int32 I = 0; I < RisingPlumeCount; ++I)
		{
			const float Frac = float(I) / float(RisingPlumeCount - 1);
			const float Ang = Rng.FRandRange(0.f, 2.f * PI);
			const float Rad = (I < 4 ? Rng.FRandRange(6.f, 38.f) : Rng.FRandRange(32.f, 115.f)) * ScaleFactor;

			auto* Comp = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("SmokePlume_%d"), I));
			AddInstanceComponent(Comp);
			Comp->SetupAttachment(Root);
			ConfigureBlastVfxMesh(Comp, 7500.f);
			Comp->SetStaticMesh(PlumeMesh);
			Comp->RegisterComponent();
			auto* MID = Comp->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatSmoke);
			if (MID) OwnedMIDs.Add(MID);
			if (MID)
			{
				// Heavy military Comp-B dark soot-charcoal smoke + gritty warm-ash sunlit ridges!
				MID->SetVectorParameterValue(TEXT("SmokeDarkColor"), FLinearColor(0.012f, 0.013f, 0.015f, 1.f));
				MID->SetVectorParameterValue(TEXT("SmokeLightColor"), FLinearColor(0.145f, 0.140f, 0.138f, 1.f));
			}
			Comp->SetRelativeRotation(FRotator(Rng.FRandRange(-30.f, 30.f), Rng.FRandRange(0.f, 360.f), Rng.FRandRange(-30.f, 30.f)));

			FSmokeBillow B;
			B.Comp = Comp;
			B.MID = MID;
			B.StartLocal = FVector(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, FMath::Lerp(34.f, 125.f, Frac) * ScaleFactor);
			B.InitVelLocal = FVector(
				FMath::Cos(Ang) * Rng.FRandRange(80.f, 220.f) * ScaleFactor,
				FMath::Sin(Ang) * Rng.FRandRange(80.f, 220.f) * ScaleFactor,
				Rng.FRandRange(220.f, 480.f) * ScaleFactor);
			B.ScaleRatio = FVector(1.0f, 1.0f, FMath::Lerp(1.12f, 0.86f, Frac));
			B.StartRadiusCm = Rng.FRandRange(58.f, 88.f) * ScaleFactor;
			B.EndRadiusCm = Rng.FRandRange(180.f, 295.f) * ScaleFactor;
			B.DragRate = 1.65f;
			B.BuoyancyCmPerSec = Rng.FRandRange(32.f, 68.f) * ScaleFactor;
			B.Delay = 0.04f + Frac * 0.14f;
			B.Duration = Rng.FRandRange(3.8f, 5.3f);
			B.PeakOpacity = Rng.FRandRange(0.78f, 0.94f);
			B.YawRateDeg = Rng.FRandRange(-24.f, 24.f);
			B.PitchRateDeg = Rng.FRandRange(-16.f, 16.f);
			B.Seed = Rng.FRandRange(0.f, 20.f);
			B.bGroundMist = false;
			Billows.Add(B);
		}
	}

	// 6) Single-DrawCall ISM Ballistic Debris / Charred Dirt & Shrapnel Fountain (32 fragments)
	if (DebrisISM && ChunkMesh && MatDebris)
	{
		DebrisISM->SetStaticMesh(ChunkMesh);
		DebrisMID = DebrisISM->CreateAndSetMaterialInstanceDynamicFromMaterial(0, MatDebris);
		constexpr int32 DebrisCount = 32;
		Debris.Reserve(DebrisCount);
		for (int32 I = 0; I < DebrisCount; ++I)
		{
			const float Ang = Rng.FRandRange(0.f, 2.f * PI);
			const float HorizSpd = Rng.FRandRange(280.f, 920.f) * ScaleFactor;
			const float UpSpd = Rng.FRandRange(420.f, 1080.f) * ScaleFactor;
			FDebrisParticle P;
			P.PosLocal = FVector(FMath::Cos(Ang) * 18.f, FMath::Sin(Ang) * 18.f, 16.f);
			P.VelLocal = FVector(FMath::Cos(Ang) * HorizSpd, FMath::Sin(Ang) * HorizSpd, UpSpd);
			P.Rot = FRotator(Rng.FRandRange(0.f, 360.f), Rng.FRandRange(0.f, 360.f), Rng.FRandRange(0.f, 360.f));
			P.AngVel = FRotator(Rng.FRandRange(-720.f, 720.f), Rng.FRandRange(-720.f, 720.f), Rng.FRandRange(-720.f, 720.f));
			const float S = Rng.FRandRange(0.22f, 0.62f) * ScaleFactor;
			P.Scale = FVector(S * Rng.FRandRange(0.75f, 1.35f), S * Rng.FRandRange(0.70f, 1.25f), S * Rng.FRandRange(0.55f, 1.05f));
			P.Life = Rng.FRandRange(1.25f, 2.35f);
			Debris.Add(P);
			DebrisISM->AddInstance(FTransform(P.Rot, P.PosLocal, P.Scale), false);
		}
		DebrisISM->MarkRenderStateDirty();
	}

	// 7) Layer Epic Volumetric 6DOF ExplosionRoil + Dirt Fountain + Shrapnel Sparks + Heat Refraction
	if (auto* NiagaraExp = LoadObject<UNiagaraSystem>(nullptr, ThrowableAssets::NiagaraExplosion))
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, NiagaraExp, Origin + SurfaceNormal * 14.f, UpRot,
			FVector(1.05f * ScaleFactor), true, true, ENCPoolMethod::AutoRelease);
	}
	if (auto* NiagaraDirt = LoadObject<UNiagaraSystem>(nullptr, ThrowableAssets::NiagaraDirtBurst))
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, NiagaraDirt, Origin + SurfaceNormal * 6.f, UpRot,
			FVector(1.15f * ScaleFactor), true, true, ENCPoolMethod::AutoRelease);
	}
	if (auto* NiagaraSparks = LoadObject<UNiagaraSystem>(nullptr, ThrowableAssets::NiagaraSparkBurst))
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, NiagaraSparks, Origin + SurfaceNormal * 18.f, UpRot,
			FVector(1.45f * ScaleFactor), true, true, ENCPoolMethod::AutoRelease);
	}
	if (auto* HeatMat = LoadObject<UMaterialInterface>(nullptr, ThrowableAssets::MatHeatShockwave))
	{
		if (auto* Wave = World->SpawnActor<AFireballShockwave>(Origin + SurfaceNormal * 6.f, UpRot))
			Wave->Setup(HeatMat, BlastRadius * 1.15f, true);
	}

	// 8) Grass Blast Wave Impulse (slams foliage outward radially!)
	if (auto* GrassDeform = World->GetSubsystem<UGrassDeformSubsystem>())
	{
		GrassDeform->AddImpulse(Origin, BlastRadius * 1.35f, 1.45f, 1250.f);
	}

	// 9) Ground Blast Scorch Crater Decal (hot cooling embers + radial char)
	FHitResult GroundHit;
	FCollisionQueryParams DecalQuery(SCENE_QUERY_STAT(XM108BlastScorch), false, IgnoreActor);
	if (World->LineTraceSingleByChannel(
		GroundHit, Origin + SurfaceNormal * 42.f, Origin - SurfaceNormal * 165.f, ECC_WorldStatic, DecalQuery))
	{
		FActorSpawnParameters ScorchParams;
		ScorchParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (auto* Scorch = World->SpawnActor<ADemolisherScorchMark>(GroundHit.ImpactPoint, FRotator::ZeroRotator, ScorchParams))
		{
			Scorch->InitScorch(GroundHit.ImpactPoint, GroundHit.ImpactNormal, BlastRadius * 0.62f, true);
			// AXM108ExplosionFX already owns the single calibrated k=7.2 unshadowed flash light — disable Scorch's duplicate light!
			if (auto* DupLight = Scorch->FindComponentByClass<UPointLightComponent>())
			{
				DupLight->SetIntensity(0.f);
				DupLight->SetVisibility(false);
			}
		}
	}

	// 10) Distance-Attenuated Visceral Concussion Camera Shake for Local Players (up to 18m)
	constexpr float ShakeMaxRange = 1850.f;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* PC = It->Get();
		APawn* PlayerPawn = PC ? PC->GetPawn() : nullptr;
		if (!PC || !PC->IsLocalController() || !PlayerPawn || !PC->PlayerCameraManager) continue;
		const float Dist = FVector::Dist(Origin, PlayerPawn->GetActorLocation());
		if (Dist < ShakeMaxRange)
		{
			const float Norm = FMath::Clamp(1.f - Dist / ShakeMaxRange, 0.f, 1.f);
			const float ShakeScale = FMath::Pow(Norm, 1.55f) * 1.45f;
			PC->PlayerCameraManager->StartCameraShake(UXM108BlastCameraShake::StaticClass(), ShakeScale);
		}
	}

	// 11) Layered Tactical Military Frag Detonation Audio (3D Distance-Attenuated — never map-wide blast in MP!)
	USoundAttenuation* BlastAtten = ThrowableAudio::GetBlastAttenuation();
	if (auto* CrackSfx = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundBlastCrack))
	{
		UGameplayStatics::PlaySoundAtLocation(World, CrackSfx, Origin, 1.25f, FMath::FRandRange(0.95f, 1.06f), 0.f, BlastAtten);
	}
	if (auto* SubSfx = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundBlastSubLayer))
	{
		UGameplayStatics::PlaySoundAtLocation(World, SubSfx, Origin, 0.55f, FMath::FRandRange(0.92f, 1.02f), 0.f, BlastAtten);
	}

	EvaluateAtAge(0.f);
	SetActorTickEnabled(true);
	SetLifeSpan(TotalLife + 0.25f);
}

void AXM108ExplosionFX::AdvanceVisualTime(float NewAgeSeconds)
{
	if (!bInitialized) return;
	Age = FMath::Max(0.f, NewAgeSeconds);
	EvaluateAtAge(Age);
}

void AXM108ExplosionFX::Tick(float DeltaSeconds)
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

void AXM108ExplosionFX::EvaluateAtAge(float T)
{
	const float ScaleFactor = FMath::Clamp(BlastRadius / 680.f, 0.55f, 1.85f);

	// 1) Blinding Ignition Flash Light (0.00 -> 0.26s)
	if (BlastFlashLight)
	{
		if (T < 0.26f)
		{
			const float Decay = FMath::Exp(-T * 14.5f) * FMath::Clamp((0.26f - T) / 0.06f, 0.f, 1.f);
			BlastFlashLight->SetIntensity(PeakLightIntensity * Decay);
			BlastFlashLight->SetLightColor(FMath::Lerp(
				FLinearColor(1.0f, 0.90f, 0.68f),
				FLinearColor(1.0f, 0.36f, 0.06f),
				FMath::Clamp(T / 0.18f, 0.f, 1.f)));
			BlastFlashLight->SetVisibility(true);
		}
		else if (BlastFlashLight->IsVisible())
		{
			BlastFlashLight->SetIntensity(0.f);
			BlastFlashLight->SetVisibility(false);
		}
	}

	// 2) Razor-Thin Supersonic Mach Condensation Shockwave Ripple (0.00 -> 0.17s — fast realistic air-blast snap, NOT a glass bubble!)
	if (OuterShockDome && OuterShockDomeMID)
	{
		constexpr float DomeDur = 0.17f;
		if (T < DomeDur)
		{
			const float U = FMath::Clamp(T / DomeDur, 0.f, 1.f);
			const float EaseOut = 1.f - FMath::Pow(1.f - U, 3.8f);
			const float RadCm = FMath::Lerp(45.f, BlastRadius * 1.48f, EaseOut);
			const float S = RadCm / 100.f;
			OuterShockDome->SetRelativeScale3D(FVector(S, S, S * 0.85f));
			OuterShockDomeMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Pow(1.f - U, 1.55f) * 0.34f);
			OuterShockDomeMID->SetScalarParameterValue(TEXT("RimPower"), FMath::Lerp(4.8f, 7.6f, U));
			OuterShockDomeMID->SetScalarParameterValue(TEXT("WarmFlash"), FMath::Clamp(1.f - U * 2.4f, 0.f, 1.f));
			OuterShockDomeMID->SetScalarParameterValue(TEXT("PanPhase"), T * 3.2f);
			OuterShockDome->SetVisibility(true);
		}
		else if (OuterShockDome->IsVisible())
		{
			OuterShockDome->SetVisibility(false);
		}
	}

	// Keep InnerShockDome hidden (replaces double glass-bubble look with crisp single Mach condensation ripple + heat refraction!)
	if (InnerShockDome && InnerShockDome->IsVisible())
	{
		InnerShockDome->SetVisibility(false);
	}

	// 3) Primary Ground-Hugging Radial Smoke/Dust/Mist Blast Curtain (0.01 -> 1.85s)
	if (PrimaryMistRing && PrimaryMistRingMID)
	{
		const float LT = T - 0.01f;
		constexpr float RingDur = 1.85f;
		if (LT >= 0.f && LT < RingDur)
		{
			const float U = FMath::Clamp(LT / RingDur, 0.f, 1.f);
			const float FastOut = 1.f - FMath::Pow(1.f - U, 4.2f);
			const float RadCm = FMath::Lerp(55.f, BlastRadius * 1.42f, FastOut);
			const float Sxy = RadCm / 100.f; // SM_XM108_ShockRingDisc R=100 cm
			const float Sz = FMath::Lerp(0.85f, 3.2f, FMath::Pow(U, 0.65f)) * ScaleFactor;
			PrimaryMistRing->SetRelativeScale3D(FVector(Sxy, Sxy, Sz));
			const float FadeIn = FMath::Clamp(LT / 0.05f, 0.f, 1.f);
			const float FadeOut = FMath::Pow(1.f - U, 1.35f);
			PrimaryMistRingMID->SetScalarParameterValue(TEXT("Opacity"), FadeIn * FadeOut * 0.96f);
			PrimaryMistRingMID->SetScalarParameterValue(TEXT("CoreGlow"), FMath::Exp(-LT * 4.8f) * 1.15f);
			PrimaryMistRingMID->SetScalarParameterValue(TEXT("ScrollPhase"), LT * 1.55f);
			PrimaryMistRing->SetVisibility(true);
		}
		else if (PrimaryMistRing->IsVisible())
		{
			PrimaryMistRing->SetVisibility(false);
		}
	}

	// Secondary Rolling Ground Dust-Mist Wave (0.05 -> 2.55s)
	if (SecondaryMistRing && SecondaryMistRingMID)
	{
		const float LT = T - 0.05f;
		constexpr float RingDur = 2.50f;
		if (LT >= 0.f && LT < RingDur)
		{
			const float U = FMath::Clamp(LT / RingDur, 0.f, 1.f);
			const float FastOut = 1.f - FMath::Pow(1.f - U, 3.2f);
			const float RadCm = FMath::Lerp(48.f, BlastRadius * 1.18f, FastOut);
			const float Sxy = RadCm / 100.f;
			const float Sz = FMath::Lerp(1.1f, 3.8f, FMath::Pow(U, 0.72f)) * ScaleFactor;
			SecondaryMistRing->SetRelativeScale3D(FVector(Sxy, Sxy, Sz));
			const float FadeIn = FMath::Clamp(LT / 0.09f, 0.f, 1.f);
			const float FadeOut = FMath::Pow(1.f - U, 1.25f);
			SecondaryMistRingMID->SetScalarParameterValue(TEXT("Opacity"), FadeIn * FadeOut * 0.85f);
			SecondaryMistRingMID->SetScalarParameterValue(TEXT("CoreGlow"), FMath::Exp(-LT * 4.0f) * 0.85f);
			SecondaryMistRingMID->SetScalarParameterValue(TEXT("ScrollPhase"), LT * 1.10f + 0.35f);
			SecondaryMistRing->SetVisibility(true);
		}
		else if (SecondaryMistRing->IsVisible())
		{
			SecondaryMistRing->SetVisibility(false);
		}
	}

	// 4) Turbulent Incandescent Fireball Cores (0.00 -> 0.45s)
	for (FFireLobe& Lobe : FireLobes)
	{
		if (!Lobe.Comp || !Lobe.MID) continue;
		const float LT = T - Lobe.Delay;
		if (LT >= 0.f && LT < Lobe.Duration)
		{
			const float U = FMath::Clamp(LT / Lobe.Duration, 0.f, 1.f);
			const float Grow = 1.f - FMath::Pow(1.f - U, 3.2f);
			const float S = FMath::Lerp(Lobe.StartScale, Lobe.EndScale, Grow);
			Lobe.Comp->SetRelativeLocation(Lobe.OffsetLocal + FVector(0.f, 0.f, Lobe.RiseCm * Grow));
			Lobe.Comp->SetRelativeScale3D(FVector(S, S, S * FMath::Lerp(0.95f, 1.18f, U)));
			Lobe.MID->SetScalarParameterValue(TEXT("PanPhase"), LT * 2.4f + Lobe.Seed);
			Lobe.MID->SetScalarParameterValue(TEXT("FireTemp"), FMath::Lerp(1.05f, 0.14f, FMath::Pow(U, 0.85f)));
			Lobe.MID->SetScalarParameterValue(TEXT("EmissiveBoost"), FMath::Lerp(28.f, 0.4f, FMath::Pow(U, 0.72f)));
			Lobe.MID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(LT / 0.03f, 0.f, 1.f) * FMath::Pow(1.f - U, 1.15f));
			Lobe.Comp->SetVisibility(true);
		}
		else if (Lobe.Comp->IsVisible())
		{
			Lobe.Comp->SetVisibility(false);
		}
	}

	// 5) Ground-Hugging Radial Rolling Mist/Dust Billows & Rising Tactical Charcoal Smoke Plumes
	const float GlobalCoreGlow = FMath::Exp(-T * 3.6f);
	for (FSmokeBillow& B : Billows)
	{
		if (!B.Comp || !B.MID) continue;
		const float LT = T - B.Delay;
		if (LT >= 0.f && LT < B.Duration)
		{
			const float U = FMath::Clamp(LT / B.Duration, 0.f, 1.f);
			// Analytic exponential drag integration: p(t) = p0 + v0 * (1 - exp(-k*t)) / k + (0,0,buoyancy*t)
			const float DragDisp = (1.f - FMath::Exp(-B.DragRate * LT)) / FMath::Max(0.1f, B.DragRate);
			FVector Pos = B.StartLocal + B.InitVelLocal * DragDisp + FVector(0.f, 0.f, B.BuoyancyCmPerSec * LT);
			if (B.bGroundMist)
			{
				// Keep rolling mist billows grounded cleanly as they expand outward
				Pos.Z = FMath::Max(Pos.Z, B.StartLocal.Z * 0.85f);
			}
			const float Expand = 1.f - FMath::Pow(1.f - U, 2.6f);
			const float RadCm = FMath::Lerp(B.StartRadiusCm, B.EndRadiusCm, Expand);
			const float S = RadCm / 100.f; // SM_XM108_SmokePlumeMesh R=100 cm

			B.Comp->SetRelativeLocation(Pos);
			B.Comp->SetRelativeScale3D(B.ScaleRatio * S);
			B.Comp->SetRelativeRotation(FRotator(
				B.PitchRateDeg * LT,
				B.YawRateDeg * LT + B.Seed * 30.f,
				0.f));

			const float FadeIn = FMath::Clamp(LT / (B.bGroundMist ? 0.09f : 0.14f), 0.f, 1.f);
			const float FadeOut = FMath::Pow(1.f - U, B.bGroundMist ? 1.25f : 1.10f);
			B.MID->SetScalarParameterValue(TEXT("Opacity"), FadeIn * FadeOut * B.PeakOpacity);
			B.MID->SetScalarParameterValue(TEXT("Dissolve"), FMath::Lerp(0.05f, 0.86f, FMath::Pow(U, 1.35f)));
			B.MID->SetScalarParameterValue(TEXT("CoreGlow"), GlobalCoreGlow * (B.bGroundMist ? 0.65f : 1.15f));
			B.MID->SetScalarParameterValue(TEXT("PanPhase"), LT * (B.bGroundMist ? 0.85f : 0.55f) + B.Seed);
			B.Comp->SetVisibility(true);
		}
		else if (B.Comp->IsVisible())
		{
			B.Comp->SetVisibility(false);
		}
	}

	// 6) Single-DrawCall ISM Ballistic Debris / Shrapnel Fountain (analytic ballistic + ground bounce)
	if (DebrisISM && Debris.Num() > 0)
	{
		if (T < 2.5f)
		{
			if (DebrisMID)
			{
				DebrisMID->SetScalarParameterValue(TEXT("EmberGlow"), FMath::Exp(-T * 9.5f) * 0.95f);
			}
			constexpr float GravityCm = 1180.f;
			for (int32 I = 0; I < Debris.Num(); ++I)
			{
				const FDebrisParticle& P = Debris[I];
				if (T >= P.Life)
				{
					DebrisISM->UpdateInstanceTransform(I, FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector::ZeroVector), false, false, true);
					continue;
				}
				FVector Pos = P.PosLocal + P.VelLocal * T + FVector(0.f, 0.f, -0.5f * GravityCm * T * T);
				if (Pos.Z < 6.f)
				{
					// Ground bounce attenuation
					const float GroundT = FMath::Max(0.f, T - (P.VelLocal.Z + FMath::Sqrt(FMath::Max(0.f, P.VelLocal.Z * P.VelLocal.Z + 2.f * GravityCm * P.PosLocal.Z))) / GravityCm);
					Pos.Z = FMath::Max(5.f, 6.f + (P.VelLocal.Z * 0.28f) * GroundT - 0.5f * GravityCm * GroundT * GroundT);
				}
				const float FadeScale = FMath::Clamp((P.Life - T) / 0.25f, 0.f, 1.f);
				const FRotator Rot = P.Rot + P.AngVel * T;
				DebrisISM->UpdateInstanceTransform(I, FTransform(Rot, Pos, P.Scale * FadeScale), false, false, true);
			}
			DebrisISM->MarkRenderStateDirty();
		}
		else if (DebrisISM->IsVisible())
		{
			DebrisISM->SetVisibility(false);
		}
	}
}
