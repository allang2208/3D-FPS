#include "RootseerLordDeathFX.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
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

constexpr TCHAR DebrisAntlerOuterL[]  = TEXT("/Game/Monsters/RootseerLord/DeathDebris/SM_RootseerLord_Debris_AntlerOuterL.SM_RootseerLord_Debris_AntlerOuterL");
constexpr TCHAR DebrisAntlerUpperL[]  = TEXT("/Game/Monsters/RootseerLord/DeathDebris/SM_RootseerLord_Debris_AntlerUpperL.SM_RootseerLord_Debris_AntlerUpperL");
constexpr TCHAR DebrisAntlerCenter[]  = TEXT("/Game/Monsters/RootseerLord/DeathDebris/SM_RootseerLord_Debris_AntlerCenter.SM_RootseerLord_Debris_AntlerCenter");
constexpr TCHAR DebrisAntlerUpperR[]  = TEXT("/Game/Monsters/RootseerLord/DeathDebris/SM_RootseerLord_Debris_AntlerUpperR.SM_RootseerLord_Debris_AntlerUpperR");
constexpr TCHAR DebrisAntlerOuterR[]  = TEXT("/Game/Monsters/RootseerLord/DeathDebris/SM_RootseerLord_Debris_AntlerOuterR.SM_RootseerLord_Debris_AntlerOuterR");
constexpr TCHAR DebrisBarkFungi[]     = TEXT("/Game/Monsters/RootseerLord/DeathDebris/SM_RootseerLord_Debris_BarkFungiSlab.SM_RootseerLord_Debris_BarkFungiSlab");
constexpr TCHAR DebrisMyceliumRoot[]  = TEXT("/Game/Monsters/RootseerLord/DeathDebris/SM_RootseerLord_Debris_MyceliumRootClump.SM_RootseerLord_Debris_MyceliumRootClump");

struct FAntlerBreakSpec
{
	const TCHAR* MeshPath;
	const TCHAR* BoneName;
	FVector RadialDirLocal; // In Actor space (+X forward, +Y right, +Z up)
	float OutSpeedMin;
	float OutSpeedMax;
	float UpSpeedMin;
	float UpSpeedMax;
};

static const FAntlerBreakSpec AntlerBreakSpecs[] = {
	{ DebrisAntlerOuterL, TEXT("branch_l_outer_02"), FVector(-0.35f, -0.92f, 0.f), 190.f, 290.f, 150.f, 235.f },
	{ DebrisAntlerUpperL, TEXT("branch_l_upper_02"), FVector(-0.62f, -0.78f, 0.f), 175.f, 270.f, 170.f, 255.f },
	{ DebrisAntlerCenter, TEXT("branch_center_02"),  FVector(-0.96f,  0.08f, 0.f), 205.f, 310.f, 190.f, 280.f },
	{ DebrisAntlerUpperR, TEXT("branch_r_upper_02"), FVector(-0.62f,  0.78f, 0.f), 175.f, 270.f, 170.f, 255.f },
	{ DebrisAntlerOuterR, TEXT("branch_r_outer_02"), FVector(-0.35f,  0.92f, 0.f), 190.f, 290.f, 150.f, 235.f },
};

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
// ARootseerDeathDebrisChunk — Heavy Wood/Bark Chaos Debris with Auto-Sleep Freeze
// ============================================================================

ARootseerDeathDebrisChunk::ARootseerDeathDebrisChunk()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = false;

	ChunkMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChunkMesh"));
	SetRootComponent(ChunkMesh);
	ChunkMesh->SetMobility(EComponentMobility::Movable);
	ChunkMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	ChunkMesh->SetCollisionObjectType(ECC_PhysicsBody);
	ChunkMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	ChunkMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	ChunkMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	ChunkMesh->SetCanEverAffectNavigation(false);
	ChunkMesh->SetCastShadow(true);
	ChunkMesh->SetVisibleInRayTracing(false);
	ChunkMesh->bAffectDistanceFieldLighting = false;
	ChunkMesh->bReceivesDecals = false;
	ChunkMesh->SetCullDistance(4800.f);
	// Heavy timber/bark damping prevents rubbery jitter & settles crisply onto dungeon stone floors!
	ChunkMesh->SetLinearDamping(0.52f);
	ChunkMesh->SetAngularDamping(1.05f);
}

void ARootseerDeathDebrisChunk::LaunchWoodChunk(
	UStaticMesh* MeshAsset,
	UMaterialInterface* OverrideMat,
	const FVector& WorldPos,
	const FRotator& WorldRot,
	const FVector& Scale3D,
	const FVector& LinearVel,
	const FVector& AngularVelDeg,
	float LifeSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || !ChunkMesh || !MeshAsset)
	{
		Destroy();
		return;
	}

	PendingLinVel = LinearVel;
	PendingAngVelDeg = AngularVelDeg;
	bPendingLaunch = true;
	bPhysicsFrozen = false;
	SimAge = 0.f;
	ProbeAccum = 0.f;
	StableAccum = 0.f;

	SetActorLocationAndRotation(WorldPos, WorldRot, false, nullptr, ETeleportType::TeleportPhysics);
	ChunkMesh->SetStaticMesh(MeshAsset);
	if (OverrideMat)
	{
		ChunkMesh->SetMaterial(0, OverrideMat);
	}
	ChunkMesh->SetWorldScale3D(Scale3D);
	ChunkMesh->SetSimulatePhysics(true);
	ChunkMesh->WakeAllRigidBodies();

	if (FBodyInstance* BI = ChunkMesh->GetBodyInstance(); BI && BI->IsValidBodyInstance() && BI->IsInstanceSimulatingPhysics())
	{
		BI->bUseCCD = true;
		BI->SetMaxAngularVelocityInRadians(11.f, false);
		BI->SetMaxDepenetrationVelocity(120.f);
		BI->ClearForces();
		BI->ClearTorques();
		BI->SetLinearVelocity(LinearVel, false);
		BI->SetAngularVelocityInRadians(FMath::DegreesToRadians(AngularVelDeg), false);
		bPendingLaunch = false;
	}

	SetActorTickEnabled(true);
	SetLifeSpan(FMath::Clamp(LifeSeconds, 6.f, 24.f));
}

void ARootseerDeathDebrisChunk::FreezePhysicsSettled()
{
	if (bPhysicsFrozen || !ChunkMesh) return;
	bPhysicsFrozen = true;
	ChunkMesh->PutAllRigidBodiesToSleep();
	ChunkMesh->SetSimulatePhysics(false);
	ChunkMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetActorTickEnabled(false);
}

void ARootseerDeathDebrisChunk::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bPhysicsFrozen || !ChunkMesh)
	{
		SetActorTickEnabled(false);
		return;
	}

	if (bPendingLaunch)
	{
		if (FBodyInstance* BI = ChunkMesh->GetBodyInstance(); BI && BI->IsValidBodyInstance() && BI->IsInstanceSimulatingPhysics())
		{
			BI->bUseCCD = true;
			BI->SetMaxAngularVelocityInRadians(11.f, false);
			BI->SetMaxDepenetrationVelocity(120.f);
			BI->ClearForces();
			BI->ClearTorques();
			BI->SetLinearVelocity(PendingLinVel, false);
			BI->SetAngularVelocityInRadians(FMath::DegreesToRadians(PendingAngVelDeg), false);
			bPendingLaunch = false;
		}
		return;
	}

	SimAge += DeltaSeconds;
	if (SimAge >= 3.2f)
	{
		FreezePhysicsSettled();
		return;
	}

	ProbeAccum += DeltaSeconds;
	if (SimAge < 0.75f || ProbeAccum < 0.22f)
	{
		return;
	}
	const float ProbeDt = ProbeAccum;
	ProbeAccum = 0.f;

	if (const FBodyInstance* BI = ChunkMesh->GetBodyInstance(); BI && BI->IsValidBodyInstance())
	{
		const float LinSpdSq = float(BI->GetUnrealWorldVelocity().SizeSquared());
		const float AngSpdSq = float(BI->GetUnrealWorldAngularVelocityInRadians().SizeSquared());
		if (LinSpdSq <= FMath::Square(14.f) && AngSpdSq <= FMath::Square(0.45f))
		{
			StableAccum += ProbeDt;
			if (StableAccum >= 0.42f)
			{
				FreezePhysicsSettled();
			}
		}
		else
		{
			StableAccum = 0.f;
		}
	}
}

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
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DebrisAntlerOuterL));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DebrisAntlerUpperL));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DebrisAntlerCenter));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DebrisAntlerUpperR));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DebrisAntlerOuterR));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DebrisBarkFungi));
	Out.AddUnique(FSoftObjectPath(RootseerDeathAssets::DebrisMyceliumRoot));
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

	// 2 early splintered bark/fungi shards flung off during mid-air convulsion
	UStaticMesh* BarkSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::DebrisBarkFungi);
	UMaterialInterface* DeadMat = LoadObject<UMaterialInterface>(nullptr, RootseerDeathAssets::DeadMatPath);
	if (BarkSM)
	{
		for (int32 i = 0; i < 2; ++i)
		{
			const float Side = (i == 0) ? -1.f : 1.f;
			const FVector Pos = EyePos + FVector(FMath::FRandRange(-25.f, 25.f), Side * 42.f, FMath::FRandRange(20.f, 60.f));
			const FVector Vel(FMath::FRandRange(-130.f, 130.f), Side * FMath::FRandRange(160.f, 260.f), FMath::FRandRange(110.f, 200.f));
			const FVector Ang(FMath::FRandRange(-240.f, 240.f), FMath::FRandRange(-240.f, 240.f), FMath::FRandRange(-240.f, 240.f));
			if (ARootseerDeathDebrisChunk* Chunk = World->SpawnActor<ARootseerDeathDebrisChunk>(Pos, FRotator::ZeroRotator, SP))
			{
				Chunk->LaunchWoodChunk(BarkSM, DeadMat, Pos, FRotator(FMath::FRandRange(-30.f, 30.f), FMath::FRandRange(0.f, 360.f), 0.f), FVector(FMath::FRandRange(0.45f, 0.62f)), Vel, Ang, 18.f);
			}
		}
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

	// 2) Launch ALL 5 real fractured crown antler pieces directly from their live branch_*_02 bone transforms!
	for (const auto& Spec : RootseerDeathAssets::AntlerBreakSpecs)
	{
		UStaticMesh* AntlerSM = LoadObject<UStaticMesh>(nullptr, Spec.MeshPath);
		if (!AntlerSM) continue;

		FVector SpawnPos = ImpactCenter + ActorTf.TransformVectorNoScale(Spec.RadialDirLocal * 65.f) + FVector(0.f, 0.f, 48.f);
		FRotator SpawnRot = ActorTf.GetRotation().Rotator();
		if (MonsterMesh && MonsterMesh->DoesSocketExist(FName(Spec.BoneName)))
		{
			const FTransform BTf = MonsterMesh->GetSocketTransform(FName(Spec.BoneName), RTS_World);
			SpawnPos = BTf.GetLocation();
			SpawnRot = BTf.GetRotation().Rotator();
		}
		SpawnPos.Z = FMath::Max(SpawnPos.Z, FloorOrigin.Z + 44.f);

		FVector OutDir = ActorTf.TransformVectorNoScale(Spec.RadialDirLocal).GetSafeNormal2D();
		if (OutDir.IsNearlyZero()) OutDir = FVector(1.f, 0.f, 0.f);
		const FVector Vel = OutDir * FMath::FRandRange(Spec.OutSpeedMin, Spec.OutSpeedMax)
			+ FVector(0.f, 0.f, FMath::FRandRange(Spec.UpSpeedMin, Spec.UpSpeedMax));
		const FVector Ang(
			FMath::FRandRange(-210.f, 210.f),
			FMath::FRandRange(-210.f, 210.f),
			FMath::FRandRange(-210.f, 210.f));

		if (ARootseerDeathDebrisChunk* Chunk = World->SpawnActor<ARootseerDeathDebrisChunk>(SpawnPos, SpawnRot, SP))
		{
			Chunk->LaunchWoodChunk(AntlerSM, DeadMat, SpawnPos, SpawnRot, FVector::OneVector, Vel, Ang, FMath::FRandRange(18.f, 22.f));
		}
	}

	// 3) Launch 3 torn gnarled bark/shelf-fungi slabs + 4 severed mycelium root clumps + 6 small splinter twigs!
	UStaticMesh* BarkSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::DebrisBarkFungi);
	UStaticMesh* RootSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::DebrisMyceliumRoot);
	UStaticMesh* TwigSM = LoadObject<UStaticMesh>(nullptr, RootseerDeathAssets::DebrisAntlerOuterL);

	auto LaunchRadial = [&](UStaticMesh* SM, int32 Count, float ScaleMin, float ScaleMax, float SpdMin, float SpdMax, float UpMin, float UpMax, float BaseAngOffset)
	{
		if (!SM) return;
		for (int32 i = 0; i < Count; ++i)
		{
			const float Ang = BaseAngOffset + float(i) * (2.f * PI / float(Count)) + FMath::FRandRange(-0.28f, 0.28f);
			const FVector Dir(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
			const FVector Pos(
				ImpactCenter.X + Dir.X * FMath::FRandRange(35.f, 95.f),
				ImpactCenter.Y + Dir.Y * FMath::FRandRange(35.f, 95.f),
				FloorOrigin.Z + FMath::FRandRange(36.f, 88.f));
			const FRotator Rot(FMath::FRandRange(-45.f, 45.f), FMath::FRandRange(0.f, 360.f), FMath::FRandRange(-45.f, 45.f));
			const FVector Vel = Dir * FMath::FRandRange(SpdMin, SpdMax) + FVector(0.f, 0.f, FMath::FRandRange(UpMin, UpMax));
			const FVector AngVel(FMath::FRandRange(-260.f, 260.f), FMath::FRandRange(-260.f, 260.f), FMath::FRandRange(-260.f, 260.f));
			const float S = FMath::FRandRange(ScaleMin, ScaleMax);
			if (ARootseerDeathDebrisChunk* Chunk = World->SpawnActor<ARootseerDeathDebrisChunk>(Pos, Rot, SP))
			{
				Chunk->LaunchWoodChunk(SM, DeadMat, Pos, Rot, FVector(S), Vel, AngVel, FMath::FRandRange(17.f, 22.f));
			}
		}
	};

	LaunchRadial(BarkSM, 3, 0.72f, 1.05f, 165.f, 285.f, 155.f, 250.f, 0.4f);
	LaunchRadial(RootSM, 4, 0.68f, 1.02f, 140.f, 250.f, 120.f, 210.f, 0.9f);
	LaunchRadial(TwigSM, 6, 0.34f, 0.54f, 210.f, 370.f, 170.f, 290.f, 0.15f);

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
