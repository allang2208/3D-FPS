#include "RootseerLordDeathFX.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "PhysicsEngine/BodyInstance.h"

namespace RootseerDeathAssets
{
constexpr TCHAR DeadMatPath[]         = TEXT("/Game/Monsters/RootseerLord/Materials/MI_RootseerLord_Dead.MI_RootseerLord_Dead");
constexpr TCHAR RuptureMatPath[]      = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RuptureFX.M_RootseerLord_RuptureFX");
constexpr TCHAR SporeCloudMatPath[]   = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_SporeCloudVFX.M_RootseerLord_SporeCloudVFX");
constexpr TCHAR GroundDustMatPath[]   = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_GroundDustVFX.M_RootseerLord_GroundDustVFX");

constexpr TCHAR ImpactRingMeshPath[]  = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_ImpactRing.SM_RootseerLord_ImpactRing");
constexpr TCHAR SporePlumeMeshPath[]  = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_SporePlume.SM_RootseerLord_SporePlume");
constexpr TCHAR SphereMeshPath[]      = TEXT("/Engine/BasicShapes/Sphere.Sphere");

struct FWoodPiece
{
	const TCHAR* MeshPath;
	const TCHAR* Bone;
	FVector RestCenter;
	float Kilograms;
};

static const FWoodPiece Pieces[] = {
#include "RootseerTimberPieces.inl"
};
static_assert(UE_ARRAY_COUNT(Pieces) == 17);
constexpr int32 FirstBark = 5;
constexpr int32 FirstRoot = 7;
constexpr int32 FirstTwig = 11;

static void ThrowPiece(UWorld* World, const FWoodPiece& Piece, UMaterialInterface* Material,
	const FVector& Position, const FQuat& Orientation, float Scale, const FVector& Velocity, float Spin, float Life)
{
	UStaticMesh* Model = Cast<UStaticMesh>(FSoftObjectPath(Piece.MeshPath).ResolveObject());
	if (!Model) Model = LoadObject<UStaticMesh>(nullptr, Piece.MeshPath);
	if (!Model) return;
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (auto* Chunk = World->SpawnActor<ARootseerDeathDebrisChunk>(Position, Orientation.Rotator(), Params))
	{
		Chunk->LaunchWoodChunk(Model, Material, Position, Orientation.Rotator(), FVector(Scale), Velocity,
			FMath::VRand() * FMath::FRandRange(Spin * .55f, Spin), Piece.Kilograms * Scale * Scale * Scale, Life);
	}
}

static void ConfigureTransientVfxMesh(UStaticMeshComponent* Comp, float CullDist = 5200.f)
{
	if (!Comp) return;
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(false);
	Comp->SetVisibleInRayTracing(false);
	Comp->bAffectDistanceFieldLighting = false;
	Comp->bReceivesDecals = false;
	Comp->SetCullDistance(CullDist);
}
} // namespace RootseerDeathAssets

// ============================================================================
// ARootseerDeathBurstVFX — Multi-Layer Arcane Rupture, Spore Plumes & Motes
// ============================================================================

ARootseerDeathBurstVFX::ARootseerDeathBurstVFX()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;
	SetActorEnableCollision(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	ShockRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShockRingMesh"));
	ShockRingMesh->SetupAttachment(Root);
	RootseerDeathAssets::ConfigureTransientVfxMesh(ShockRingMesh);
	ShockRingMesh->SetTranslucentSortPriority(3);

	CoreFlashMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CoreFlashMesh"));
	CoreFlashMesh->SetupAttachment(Root);
	RootseerDeathAssets::ConfigureTransientVfxMesh(CoreFlashMesh);
	CoreFlashMesh->SetTranslucentSortPriority(4);

	// Soft ue5-lighting-workflow compliant rupture flash light (Unitless, non-inverse-sq, k=6.8, shadow-free)
	BurstLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("BurstLight"));
	BurstLight->SetupAttachment(Root);
	BurstLight->SetMobility(EComponentMobility::Movable);
	BurstLight->SetUseInverseSquaredFalloff(false);
	BurstLight->SetIntensityUnits(ELightUnits::Unitless);
	BurstLight->SetLightFalloffExponent(6.8f);
	BurstLight->SetCastShadows(false);
	BurstLight->SetCastVolumetricShadow(false);
	BurstLight->SetVolumetricScatteringIntensity(0.f);
	BurstLight->SetAttenuationRadius(460.f);
	BurstLight->SetSourceRadius(24.f);
	BurstLight->SetSoftSourceRadius(42.f);
	BurstLight->SetSpecularScale(0.32f);
	BurstLight->SetInverseExposureBlend(0.72f);
	BurstLight->MaxDrawDistance = 4200.f;
	BurstLight->MaxDistanceFadeRange = 800.f;
}

void ARootseerDeathBurstVFX::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals) return;
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DeadMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::RuptureMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::SporeCloudMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::GroundDustMatPath));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::ImpactRingMeshPath));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::SporePlumeMeshPath));
	for (const auto& Piece : RootseerDeathAssets::Pieces)
		Out.AddUnique(FSoftObjectPath(Piece.MeshPath));
}

void ARootseerDeathBurstVFX::InitMidAirRupture(const FVector& EyeWorld)
{
	Kind = EBurstKind::MidAirRupture;
	Age = 0.f;
	TotalLife = 2.6f;
	InitialLightIntensity = 3.2f;
	SetActorLocation(EyeWorld);

	UStaticMesh* RingSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::ImpactRingMeshPath);
	UStaticMesh* PlumeSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::SporePlumeMeshPath);
	UStaticMesh* SphereSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::SphereMeshPath);
	UMaterialInterface* RuptureMat = LoadObject<UMaterialInterface>(nullptr, RootseerDeathAssets::RuptureMatPath);
	UMaterialInterface* SporeMat = LoadObject<UMaterialInterface>(nullptr, RootseerDeathAssets::SporeCloudMatPath);

	if (RingSM && RuptureMat)
	{
		ShockRingMesh->SetStaticMesh(RingSM);
		ShockRingMesh->SetRelativeRotation(FRotator(90.f, 0.f, 0.f)); // Vertical facing outward from eye!
		ShockRingMesh->SetRelativeScale3D(FVector(0.35f, 0.35f, 0.35f));
		ShockRingMID = ShockRingMesh->CreateDynamicMaterialInstance(0, RuptureMat);
		if (ShockRingMID)
		{
			ShockRingMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			ShockRingMID->SetScalarParameterValue(TEXT("Opacity"), 1.f);
		}
	}

	if (SphereSM && RuptureMat)
	{
		CoreFlashMesh->SetStaticMesh(SphereSM);
		CoreFlashMesh->SetRelativeScale3D(FVector(0.55f));
		CoreFlashMID = CoreFlashMesh->CreateDynamicMaterialInstance(0, RuptureMat);
		if (CoreFlashMID)
		{
			CoreFlashMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			CoreFlashMID->SetScalarParameterValue(TEXT("Opacity"), 1.f);
		}
	}

	if (BurstLight)
	{
		BurstLight->SetLightColor(FLinearColor(1.0f, 0.16f, 0.42f));
		BurstLight->SetIntensity(InitialLightIntensity);
		BurstLight->SetAttenuationRadius(480.f);
	}

	// 3 swirling violet mycelium mist plumes venting out of the rupturing eye & crown
	if (PlumeSM && SporeMat)
	{
		for (int32 i = 0; i < 3; ++i)
		{
			const float Ang = float(i) * (2.f * PI / 3.f) + FMath::FRandRange(-0.25f, 0.25f);
			UStaticMeshComponent* PC = NewObject<UStaticMeshComponent>(this);
			PC->SetupAttachment(Root);
			RootseerDeathAssets::ConfigureTransientVfxMesh(PC);
			PC->SetStaticMesh(PlumeSM);
			PC->SetTranslucentSortPriority(2);
			PC->RegisterComponent();

			FPlumeAnim Anim;
			Anim.Comp = PC;
			Anim.MID = PC->CreateDynamicMaterialInstance(0, SporeMat);
			Anim.StartOffset = FVector(FMath::Cos(Ang) * 28.f, FMath::Sin(Ang) * 28.f, -20.f + float(i) * 18.f);
			Anim.DriftVel = FVector(FMath::Cos(Ang) * 42.f, FMath::Sin(Ang) * 42.f, 55.f + float(i) * 12.f);
			Anim.BaseScale = 0.55f;
			Anim.MaxScale = 1.65f;
			Anim.YawRate = (i % 2 == 0 ? 34.f : -30.f);
			Anim.Delay = float(i) * 0.08f;
			Anim.Duration = 2.1f;
			PC->SetRelativeLocation(Anim.StartOffset);
			PC->SetRelativeRotation(FRotator(FMath::FRandRange(-12.f, 12.f), FMath::FRandRange(0.f, 360.f), 0.f));
			PC->SetRelativeScale3D(FVector(Anim.BaseScale));
			Plumes.Add(Anim);
		}
	}

	SetLifeSpan(TotalLife + 0.25f);
}

void ARootseerDeathBurstVFX::InitGroundSlam(const FVector& FloorOrigin, const FVector& ImpactCenter)
{
	Kind = EBurstKind::GroundSlam;
	Age = 0.f;
	TotalLife = 4.4f;
	InitialLightIntensity = 2.1f;
	SetActorLocation(FVector(ImpactCenter.X, ImpactCenter.Y, FloorOrigin.Z + 3.f));

	UStaticMesh* RingSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::ImpactRingMeshPath);
	UStaticMesh* PlumeSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::SporePlumeMeshPath);
	UStaticMesh* SphereSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::SphereMeshPath);
	UMaterialInterface* DustMat = LoadObject<UMaterialInterface>(nullptr, RootseerDeathAssets::GroundDustMatPath);
	UMaterialInterface* SporeMat = LoadObject<UMaterialInterface>(nullptr, RootseerDeathAssets::SporeCloudMatPath);
	UMaterialInterface* RuptureMat = LoadObject<UMaterialInterface>(nullptr, RootseerDeathAssets::RuptureMatPath);

	if (RingSM && DustMat)
	{
		ShockRingMesh->SetStaticMesh(RingSM);
		ShockRingMesh->SetRelativeScale3D(FVector(0.75f, 0.75f, 0.55f));
		ShockRingMID = ShockRingMesh->CreateDynamicMaterialInstance(0, DustMat);
		if (ShockRingMID)
		{
			ShockRingMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			ShockRingMID->SetScalarParameterValue(TEXT("Opacity"), 1.f);
		}
	}

	// Second inner violet shockwave ring along floor
	if (RingSM && RuptureMat)
	{
		CoreFlashMesh->SetStaticMesh(RingSM);
		CoreFlashMesh->SetRelativeLocation(FVector(0.f, 0.f, 4.f));
		CoreFlashMesh->SetRelativeScale3D(FVector(0.55f, 0.55f, 0.45f));
		CoreFlashMID = CoreFlashMesh->CreateDynamicMaterialInstance(0, RuptureMat);
		if (CoreFlashMID)
		{
			CoreFlashMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			CoreFlashMID->SetScalarParameterValue(TEXT("Opacity"), 0.85f);
		}
	}

	if (BurstLight)
	{
		BurstLight->SetRelativeLocation(FVector(0.f, 0.f, 75.f));
		BurstLight->SetLightColor(FLinearColor(0.68f, 0.28f, 1.0f));
		BurstLight->SetIntensity(InitialLightIntensity);
		BurstLight->SetAttenuationRadius(520.f);
	}

	// 6 billowing rising amethyst mycelium spore plumes across the impact zone!
	if (PlumeSM && SporeMat)
	{
		for (int32 i = 0; i < 6; ++i)
		{
			const float Ang = float(i) * (2.f * PI / 6.f) + FMath::FRandRange(-0.22f, 0.22f);
			const float Dist = (i == 0) ? 18.f : FMath::FRandRange(65.f, 155.f);
			UStaticMeshComponent* PC = NewObject<UStaticMeshComponent>(this);
			PC->SetupAttachment(Root);
			RootseerDeathAssets::ConfigureTransientVfxMesh(PC);
			PC->SetStaticMesh(PlumeSM);
			PC->SetTranslucentSortPriority(2);
			PC->RegisterComponent();

			FPlumeAnim Anim;
			Anim.Comp = PC;
			Anim.MID = PC->CreateDynamicMaterialInstance(0, SporeMat);
			Anim.StartOffset = FVector(FMath::Cos(Ang) * Dist, FMath::Sin(Ang) * Dist, -12.f);
			Anim.DriftVel = FVector(FMath::Cos(Ang) * FMath::FRandRange(28.f, 65.f), FMath::Sin(Ang) * FMath::FRandRange(28.f, 65.f), FMath::FRandRange(38.f, 68.f));
			Anim.BaseScale = FMath::FRandRange(0.70f, 1.05f);
			Anim.MaxScale = Anim.BaseScale * FMath::FRandRange(2.1f, 2.8f);
			Anim.YawRate = (i % 2 == 0 ? 1.f : -1.f) * FMath::FRandRange(18.f, 36.f);
			Anim.Delay = FMath::FRandRange(0.f, 0.22f);
			Anim.Duration = FMath::FRandRange(2.9f, 3.8f);
			PC->SetRelativeLocation(Anim.StartOffset);
			PC->SetRelativeRotation(FRotator(FMath::FRandRange(-8.f, 8.f), FMath::FRandRange(0.f, 360.f), 0.f));
			PC->SetRelativeScale3D(FVector(Anim.BaseScale));
			Plumes.Add(Anim);
		}
	}

	// 18 single-draw-call instanced bioluminescent floating spore motes drifting gently upward!
	if (SphereSM && RuptureMat)
	{
		SporeMotesISM = NewObject<UInstancedStaticMeshComponent>(this);
		SporeMotesISM->SetupAttachment(Root);
		SporeMotesISM->SetMobility(EComponentMobility::Movable);
		SporeMotesISM->SetStaticMesh(SphereSM);
		SporeMotesISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SporeMotesISM->SetCanEverAffectNavigation(false);
		SporeMotesISM->SetCastShadow(false);
		SporeMotesISM->SetVisibleInRayTracing(false);
		SporeMotesISM->bAffectDistanceFieldLighting = false;
		SporeMotesISM->SetCullDistance(4500.f);
		SporeMotesISM->RegisterComponent();

		SporeMotesMID = SporeMotesISM->CreateDynamicMaterialInstance(0, RuptureMat);
		if (SporeMotesMID)
		{
			SporeMotesMID->SetScalarParameterValue(TEXT("Progress"), 0.25f);
			SporeMotesMID->SetScalarParameterValue(TEXT("Opacity"), 0.95f);
		}

		Motes.Reserve(18);
		for (int32 i = 0; i < 18; ++i)
		{
			const float Ang = FMath::FRandRange(0.f, 2.f * PI);
			const float Rad = FMath::FRandRange(20.f, 210.f);
			FSporeMote M;
			M.Offset = FVector(FMath::Cos(Ang) * Rad, FMath::Sin(Ang) * Rad, FMath::FRandRange(10.f, 65.f));
			M.Vel = FVector(FMath::Cos(Ang) * FMath::FRandRange(18.f, 52.f), FMath::Sin(Ang) * FMath::FRandRange(18.f, 52.f), FMath::FRandRange(48.f, 118.f));
			M.Phase = FMath::FRandRange(0.f, 2.f * PI);
			M.SwirlRadius = FMath::FRandRange(14.f, 34.f);
			M.BaseScale = FMath::FRandRange(0.045f, 0.095f);
			M.Duration = FMath::FRandRange(2.8f, 4.1f);
			Motes.Add(M);
			SporeMotesISM->AddInstance(FTransform(FRotator::ZeroRotator, M.Offset, FVector(M.BaseScale)), false);
		}
	}

	SetLifeSpan(TotalLife + 0.3f);
}

void ARootseerDeathBurstVFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	if (Kind == EBurstKind::MidAirRupture)
	{
		const float RingU = FMath::Clamp(Age / 0.85f, 0.f, 1.f);
		if (ShockRingMesh && ShockRingMID)
		{
			const float Ease = 1.f - FMath::Pow(1.f - RingU, 3.f);
			const float S = FMath::Lerp(0.35f, 3.2f, Ease);
			ShockRingMesh->SetRelativeScale3D(FVector(S, S, FMath::Lerp(0.45f, 1.15f, Ease)));
			ShockRingMID->SetScalarParameterValue(TEXT("Progress"), RingU);
			ShockRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - RingU * RingU, 0.f, 1.f));
			if (RingU >= 1.f) ShockRingMesh->SetVisibility(false);
		}
		const float CoreU = FMath::Clamp(Age / 0.48f, 0.f, 1.f);
		if (CoreFlashMesh && CoreFlashMID)
		{
			const float S = FMath::Lerp(0.45f, 1.65f, FMath::Sin(CoreU * PI * 0.5f));
			CoreFlashMesh->SetRelativeScale3D(FVector(S));
			CoreFlashMID->SetScalarParameterValue(TEXT("Progress"), CoreU);
			CoreFlashMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - CoreU, 0.f, 1.f));
			if (CoreU >= 1.f) CoreFlashMesh->SetVisibility(false);
		}
		if (BurstLight)
		{
			const float LightU = FMath::Clamp(Age / 1.15f, 0.f, 1.f);
			const float Flicker = 0.78f + 0.22f * FMath::Sin(Age * 34.f);
			BurstLight->SetIntensity(InitialLightIntensity * FMath::Pow(1.f - LightU, 1.7f) * Flicker);
			if (LightU >= 1.f) BurstLight->SetVisibility(false);
		}
	}
	else
	{
		// Ground Slam expanding dust + arcane ring
		const float DustU = FMath::Clamp(Age / 1.55f, 0.f, 1.f);
		if (ShockRingMesh && ShockRingMID)
		{
			const float Ease = 1.f - FMath::Pow(1.f - DustU, 2.6f);
			const float S = FMath::Lerp(0.75f, 4.9f, Ease);
			ShockRingMesh->SetRelativeScale3D(FVector(S, S, FMath::Lerp(0.55f, 1.85f, Ease)));
			ShockRingMesh->AddRelativeRotation(FRotator(0.f, 22.f * DeltaSeconds, 0.f));
			ShockRingMID->SetScalarParameterValue(TEXT("Progress"), DustU);
			ShockRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - FMath::Pow(DustU, 1.4f), 0.f, 1.f));
			if (DustU >= 1.f) ShockRingMesh->SetVisibility(false);
		}
		const float InnerU = FMath::Clamp(Age / 0.95f, 0.f, 1.f);
		if (CoreFlashMesh && CoreFlashMID)
		{
			const float Ease = 1.f - FMath::Pow(1.f - InnerU, 3.f);
			const float S = FMath::Lerp(0.55f, 3.6f, Ease);
			CoreFlashMesh->SetRelativeScale3D(FVector(S, S, 0.55f));
			CoreFlashMID->SetScalarParameterValue(TEXT("Progress"), InnerU);
			CoreFlashMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(0.85f * (1.f - InnerU), 0.f, 1.f));
			if (InnerU >= 1.f) CoreFlashMesh->SetVisibility(false);
		}
		if (BurstLight)
		{
			const float LightU = FMath::Clamp(Age / 1.45f, 0.f, 1.f);
			BurstLight->SetIntensity(InitialLightIntensity * FMath::Pow(1.f - LightU, 2.0f));
			if (LightU >= 1.f) BurstLight->SetVisibility(false);
		}
	}

	// Update rising swirling violet mycelium spore plumes
	for (FPlumeAnim& P : Plumes)
	{
		if (!P.Comp || !P.MID) continue;
		const float LocalT = Age - P.Delay;
		if (LocalT < 0.f)
		{
			P.Comp->SetVisibility(false);
			continue;
		}
		const float U = FMath::Clamp(LocalT / P.Duration, 0.f, 1.f);
		if (U >= 1.f)
		{
			P.Comp->SetVisibility(false);
			continue;
		}
		P.Comp->SetVisibility(true);
		const float Ease = 1.f - FMath::Pow(1.f - U, 2.2f);
		const float Sxy = FMath::Lerp(P.BaseScale, P.MaxScale, Ease);
		const float Sz = FMath::Lerp(P.BaseScale * 0.65f, P.MaxScale * 1.15f, Ease);
		P.Comp->SetRelativeLocation(P.StartOffset + P.DriftVel * (LocalT * (1.f - 0.35f * U)));
		P.Comp->AddRelativeRotation(FRotator(0.f, P.YawRate * DeltaSeconds, 0.f));
		P.Comp->SetRelativeScale3D(FVector(Sxy, Sxy, Sz));

		const float FadeIn = FMath::Clamp(U / 0.14f, 0.f, 1.f);
		const float FadeOut = FMath::Clamp((1.f - U) / 0.52f, 0.f, 1.f);
		P.MID->SetScalarParameterValue(TEXT("Progress"), U);
		P.MID->SetScalarParameterValue(TEXT("Opacity"), FadeIn * FadeOut);
	}

	// Update single-draw-call bioluminescent drifting spore motes
	if (SporeMotesISM && Motes.Num() > 0)
	{
		for (int32 i = 0; i < Motes.Num(); ++i)
		{
			const FSporeMote& M = Motes[i];
			const float U = FMath::Clamp(Age / M.Duration, 0.f, 1.f);
			const float ScaleFade = FMath::Sin(U * PI) * (1.f - 0.35f * U);
			const float S = M.BaseScale * FMath::Max(0.001f, ScaleFade);
			const FVector Swirl(
				FMath::Cos(Age * 2.4f + M.Phase) * M.SwirlRadius * U,
				FMath::Sin(Age * 2.1f + M.Phase) * M.SwirlRadius * U,
				0.f);
			const FVector Pos = M.Offset + M.Vel * (Age * (1.f - 0.30f * U)) + Swirl;
			SporeMotesISM->UpdateInstanceTransform(i, FTransform(FRotator::ZeroRotator, Pos, FVector(S)), false, false, true);
		}
		SporeMotesISM->MarkRenderStateDirty();
	}

	if (Age >= TotalLife)
	{
		Destroy();
	}
}

void ARootseerDeathBurstVFX::SpawnMidAirRuptureLocal(
	UWorld* World,
	const USkeletalMeshComponent* MonsterMesh,
	const FVector& FallbackEyeWorld)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

	const FVector EyePos = (MonsterMesh && MonsterMesh->DoesSocketExist(TEXT("eye_ball")))
		? MonsterMesh->GetSocketLocation(TEXT("eye_ball"))
		: FallbackEyeWorld;

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (ARootseerDeathBurstVFX* Fx = World->SpawnActor<ARootseerDeathBurstVFX>(EyePos, FRotator::ZeroRotator, SP))
	{
		Fx->InitMidAirRupture(EyePos);
	}

	// Fling the two connected bark cuts away from opposite sides of the eye.
	using namespace RootseerDeathAssets;
	UMaterialInterface* DeadMat = LoadObject<UMaterialInterface>(nullptr, DeadMatPath);
	const FVector Right = MonsterMesh ? MonsterMesh->GetRightVector() : FVector::RightVector;
	for (int32 I = 0; I < 2; ++I)
	{
		const FVector Dir = (I == 0 ? -Right : Right);
		const FVector P = EyePos + Dir * 42.f + FVector::UpVector * FMath::FRandRange(18.f, 41.f);
		ThrowPiece(World, Pieces[FirstBark + I], DeadMat, P, Dir.Rotation().Quaternion(),
			I == 0 ? .48f : .72f, Dir * FMath::FRandRange(145.f, 210.f)
			+ FVector::UpVector * FMath::FRandRange(100.f, 170.f), 320.f, 18.f);
	}
}

void ARootseerDeathBurstVFX::SpawnGroundSlamScatterLocal(
	UWorld* World,
	const USkeletalMeshComponent* MonsterMesh,
	const FVector& FloorOrigin)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	const AActor* OwnerActor = MonsterMesh ? MonsterMesh->GetOwner() : nullptr;
	const FTransform ActorTf = OwnerActor ? OwnerActor->GetActorTransform() : FTransform(FloorOrigin);
	const FVector ImpactCenter = (MonsterMesh && MonsterMesh->DoesSocketExist(TEXT("trunk_upper")))
		? MonsterMesh->GetSocketLocation(TEXT("trunk_upper"))
		: (FloorOrigin + FVector(-45.f, 0.f, 60.f));

	UMaterialInterface* DeadMat = LoadObject<UMaterialInterface>(nullptr, RootseerDeathAssets::DeadMatPath);

	// 1) Spawn Ground Impact Dust + Violet Spore Plumes + 18 Instanced Bioluminescent Motes
	if (ARootseerDeathBurstVFX* Fx = World->SpawnActor<ARootseerDeathBurstVFX>(FloorOrigin, FRotator::ZeroRotator, SP))
	{
		Fx->InitGroundSlam(FloorOrigin, ImpactCenter);
	}

	using namespace RootseerDeathAssets;
	const USkeletalMesh* Skin = MonsterMesh ? MonsterMesh->GetSkeletalMeshAsset() : nullptr;
	const FVector Axis = MonsterMesh && MonsterMesh->DoesSocketExist(TEXT("body_hover"))
		? MonsterMesh->GetSocketLocation(TEXT("body_hover")) : ImpactCenter;
	// Place a cut by its actual rest centre and anatomical rotation. The animated
	// antler tip shrinks at the break frame, but the detached wood retains its size.
	const auto SpawnCut = [&](int32 Index, float FallbackAngle, float Size)
	{
		const FWoodPiece& Cut = Pieces[Index];
		const bool bTwig = Index >= FirstTwig;
		const bool bRoot = Index >= FirstRoot && !bTwig;
		const FVector Radial(FMath::Cos(FallbackAngle), FMath::Sin(FallbackAngle), 0.);
		FVector P = ImpactCenter + Radial * 45.f;
		FQuat Rotation = ActorTf.GetRotation();
		const int32 Bone = Skin ? MonsterMesh->GetBoneIndex(FName(Cut.Bone)) : INDEX_NONE;
		if (Bone != INDEX_NONE)
		{
			const FTransform Rest = Skin->GetRefSkeleton().GetBoneAbsoluteTransform(Bone);
			const FTransform Current = MonsterMesh->GetBoneTransform(Bone);
			Rotation = (Current.GetRotation() * Rest.GetRotation().Inverse()).GetNormalized();
			const FVector Offset = Rotation.RotateVector(Cut.RestCenter - Rest.GetLocation());
			P = Current.GetLocation() + Offset * (bRoot ? .62f : 1.f);
		}
		FVector Away = (P - Axis).GetSafeNormal2D();
		if (Away.IsNearlyZero()) Away = Radial;
		if (bRoot)
		{
			// Root cuts clear the buttress ring in different directions.
			Away = Radial;
			P += Radial * 28.f;
		}
		const FVector Dir = Away.RotateAngleAxis(FMath::FRandRange(-19.f,19.f),FVector::UpVector);
		P.Z = FMath::Max(P.Z, FloorOrigin.Z + (bTwig ? 22. : bRoot ? 38. : 47.));
		const float Speed = bTwig ? FMath::FRandRange(225.f,355.f) :
			bRoot ? FMath::FRandRange(150.f,235.f) : FMath::FRandRange(155.f,245.f);
		const float Up = bTwig ? FMath::FRandRange(110.f,215.f) :
			bRoot ? FMath::FRandRange(100.f,170.f) : FMath::FRandRange(85.f,155.f);
		ThrowPiece(World,Cut,DeadMat,P,Rotation,Size,Dir*Speed+FVector::UpVector*Up,
			bTwig ? 460.f : bRoot ? 315.f : 255.f, FMath::FRandRange(18.f,22.f));
	};

	for (int32 I = 0; I < FirstBark; ++I)
		SpawnCut(I, I * UE_TWO_PI / FirstBark, 1.f);
	for (int32 I = 0; I < 3; ++I)
	{
		const float A = .4f + I * UE_TWO_PI / 3.f;
		const FVector Dir(FMath::Cos(A), FMath::Sin(A), 0.f);
		FVector P = ImpactCenter + Dir * 36.f;
		P.Z = FMath::Max(P.Z, FloorOrigin.Z + 46.);
		const FVector V = Dir * FMath::FRandRange(135.f,235.f) + FVector::UpVector * FMath::FRandRange(80.f,170.f);
		ThrowPiece(World,Pieces[FirstBark + I % 2],DeadMat,P,Dir.Rotation().Quaternion(),
			FMath::FRandRange(.68f,.94f),V,275.f,FMath::FRandRange(17.f,22.f));
	}
	for (int32 I = 0; I < 4; ++I)
		SpawnCut(FirstRoot + I, .9f + I * UE_HALF_PI, FMath::FRandRange(.92f,1.04f));
	for (int32 I = 0; I < 6; ++I)
		SpawnCut(FirstTwig + I, .15f + I * UE_TWO_PI / 6.f, 1.f);

	// 4) Subtle local camera impact jolt when the massive 3.9m tree crashes into the floor
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->GetPawn())
		{
			const float Dist = float(FVector::Distance(PC->GetPawn()->GetActorLocation(), ImpactCenter));
			if (Dist <= 1800.f)
			{
				const float Falloff = FMath::Clamp(1.f - Dist / 1800.f, 0.f, 1.f);
				PC->AddPitchInput(-0.42f * Falloff);
			}
		}
	}
}
