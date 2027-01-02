#include "HedgeMazeEntranceOrb.h"

#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"

namespace
{
	TAutoConsoleVariable<int32> CVarHedgeMazeEntranceOrbVfx(
		TEXT("fps.HedgeMaze.EntranceOrbVfx"),
		1,
		TEXT("Enable visual meshes and arcane point light on AHedgeMazeEntranceOrb (1=on, 0=off)."),
		ECVF_Default);

	const TCHAR* TexTurbPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Textures/T_HM_Orb_Turbulence_RGBA.T_HM_Orb_Turbulence_RGBA");
	const TCHAR* TexTendPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Textures/T_HM_Orb_TendrilPlasma_RGBA.T_HM_Orb_TendrilPlasma_RGBA");

	const TCHAR* MeshCorePath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Meshes/SM_HM_Orb_SingularityCore.SM_HM_Orb_SingularityCore");
	const TCHAR* MeshCoronaPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Meshes/SM_HM_Orb_CoronaFlares.SM_HM_Orb_CoronaFlares");
	const TCHAR* MeshLensPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Meshes/SM_HM_Orb_GravitationalLens.SM_HM_Orb_GravitationalLens");
	const TCHAR* MeshEtherPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Meshes/SM_HM_Orb_DarkEtherSwirl.SM_HM_Orb_DarkEtherSwirl");
	const TCHAR* MeshFilamentsPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Meshes/SM_HM_Orb_EnergyFilaments.SM_HM_Orb_EnergyFilaments");
	const TCHAR* MeshSiphonPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Meshes/SM_HM_Orb_GroundSiphon.SM_HM_Orb_GroundSiphon");
	const TCHAR* MeshSparksPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Meshes/SM_HM_Orb_ConvergingSparks.SM_HM_Orb_ConvergingSparks");

	const TCHAR* MatCorePath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Materials/M_HM_Orb_SingularityCore.M_HM_Orb_SingularityCore");
	const TCHAR* MatCoronaPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Materials/M_HM_Orb_CoronaFlares.M_HM_Orb_CoronaFlares");
	const TCHAR* MatLensPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Materials/M_HM_Orb_GravitationalLens.M_HM_Orb_GravitationalLens");
	const TCHAR* MatEtherPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Materials/M_HM_Orb_DarkEtherSwirl.M_HM_Orb_DarkEtherSwirl");
	const TCHAR* MatFilamentsPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Materials/M_HM_Orb_EnergyFilaments.M_HM_Orb_EnergyFilaments");
	const TCHAR* MatSiphonPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Materials/M_HM_Orb_GroundSiphon.M_HM_Orb_GroundSiphon");
	const TCHAR* MatSparksPath = TEXT("/Game/Dungeons/HedgeMaze/EntranceOrb20261230/Materials/M_HM_Orb_ConvergingSparks.M_HM_Orb_ConvergingSparks");

	UStaticMeshComponent* CreateOrbVisualMesh(
		AActor* Owner,
		USceneComponent* Parent,
		const TCHAR* Name,
		const FVector& RelLoc,
		const FRotator& RelRot,
		const FVector& RelScale,
		float MaxDrawDistCm,
		int32 SortPriority)
	{
		auto* Comp = NewObject<UStaticMeshComponent>(Owner, FName(Name));
		Comp->SetupAttachment(Parent);
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->SetRelativeLocation(RelLoc);
		Comp->SetRelativeRotation(RelRot);
		Comp->SetRelativeScale3D(RelScale);
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetGenerateOverlapEvents(false);
		Comp->SetCanEverAffectNavigation(false);
		Comp->SetCastShadow(false);
		Comp->SetReceivesDecals(false);
		Comp->SetVisibleInRayTracing(false);
		Comp->bAffectDistanceFieldLighting = false;
		Comp->bAffectDynamicIndirectLighting = false;
		Comp->SetTranslucentSortPriority(SortPriority);
		Comp->LDMaxDrawDistance = MaxDrawDistCm;
		Comp->SetCachedMaxDrawDistance(MaxDrawDistCm);
		Comp->RegisterComponent();
		return Comp;
	}
}

const FName AHedgeMazeEntranceOrb::EntranceTag(TEXT("HedgeMaze.Entrance"));

AHedgeMazeEntranceOrb::AHedgeMazeEntranceOrb()
{
	PrimaryActorTick.bCanEverTick = false;
	PrimaryActorTick.bStartWithTickEnabled = false;

	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicateMovement(false);

	Tags.AddUnique(EntranceTag);

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
	SceneRoot->SetMobility(EComponentMobility::Movable);
	SetRootComponent(SceneRoot);

	// Server + Client authoritative interaction/focus/blocking sphere centered on the floating orb.
	InteractSphere = CreateDefaultSubobject<USphereComponent>(TEXT("InteractSphere"));
	InteractSphere->SetupAttachment(SceneRoot);
	InteractSphere->SetMobility(EComponentMobility::Movable);
	InteractSphere->SetRelativeLocation(FVector(0.0, 0.0, OrbCenterZCm));
	InteractSphere->InitSphereRadius(InteractSphereRadiusCm);
	InteractSphere->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	InteractSphere->SetCollisionObjectType(ECC_WorldStatic);
	InteractSphere->SetCollisionResponseToAllChannels(ECR_Block);
	InteractSphere->SetGenerateOverlapEvents(false);
	InteractSphere->SetCanEverAffectNavigation(false);
	InteractSphere->SetHiddenInGame(true);
}

void AHedgeMazeEntranceOrb::AddAssetPaths(TArray<FSoftObjectPath>& Out)
{
	for (const TCHAR* Path : {
		TexTurbPath, TexTendPath,
		MeshCorePath, MeshCoronaPath, MeshLensPath, MeshEtherPath, MeshFilamentsPath, MeshSiphonPath, MeshSparksPath,
		MatCorePath, MatCoronaPath, MatLensPath, MatEtherPath, MatFilamentsPath, MatSiphonPath, MatSparksPath })
	{
		Out.AddUnique(FSoftObjectPath(Path));
	}
}

bool AHedgeMazeEntranceOrb::ShouldCreateClientVisuals() const
{
	if (IsRunningDedicatedServer())
	{
		return false;
	}
	const UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return false;
	}
	if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
	{
		return false;
	}
	return CVarHedgeMazeEntranceOrbVfx.GetValueOnGameThread() != 0;
}

void AHedgeMazeEntranceOrb::BeginPlay()
{
	Super::BeginPlay();
	Tags.AddUnique(EntranceTag);

	if (!ShouldCreateClientVisuals())
	{
		return;
	}

	const FVector OrbCenter(0.0, 0.0, OrbCenterZCm);
	SingularityCoreMesh = CreateOrbVisualMesh(
		this, SceneRoot, TEXT("OrbSingularityCore"),
		OrbCenter, FRotator::ZeroRotator, FVector::OneVector, 24000.0f, 0);
	GravitationalLensMesh = CreateOrbVisualMesh(
		this, SceneRoot, TEXT("OrbGravitationalLens"),
		OrbCenter, FRotator::ZeroRotator, FVector::OneVector, 12000.0f, 1);
	GroundSiphonMesh = CreateOrbVisualMesh(
		this, SceneRoot, TEXT("OrbGroundSiphon"),
		OrbCenter, FRotator::ZeroRotator, FVector::OneVector, 11000.0f, 2);
	DarkEtherSwirlMesh = CreateOrbVisualMesh(
		this, SceneRoot, TEXT("OrbDarkEtherSwirl"),
		OrbCenter, FRotator::ZeroRotator, FVector::OneVector, 14000.0f, 3);
	CoronaFlaresMesh = CreateOrbVisualMesh(
		this, SceneRoot, TEXT("OrbCoronaFlares"),
		OrbCenter, FRotator::ZeroRotator, FVector::OneVector, 18000.0f, 4);
	EnergyFilamentsMesh = CreateOrbVisualMesh(
		this, SceneRoot, TEXT("OrbEnergyFilaments"),
		OrbCenter, FRotator::ZeroRotator, FVector::OneVector, 12000.0f, 5);
	ConvergingSparksMesh = CreateOrbVisualMesh(
		this, SceneRoot, TEXT("OrbConvergingSparks"),
		OrbCenter, FRotator::ZeroRotator, FVector::OneVector, 8500.0f, 6);

	// Practical arcane violet point light strictly matching ue5-lighting-workflow (Unitless, k=7.6, NoShadow, InvExp=0.76).
	OrbLight = NewObject<UPointLightComponent>(this, TEXT("OrbArcaneLight"));
	OrbLight->SetupAttachment(SceneRoot);
	OrbLight->SetMobility(EComponentMobility::Movable);
	OrbLight->SetRelativeLocation(OrbCenter);
	OrbLight->SetIntensityUnits(ELightUnits::Unitless);
	OrbLight->SetIntensity(3.40f);
	OrbLight->SetUseInverseSquaredFalloff(false);
	OrbLight->SetLightFalloffExponent(7.6f);
	OrbLight->SetAttenuationRadius(1060.0f);
	OrbLight->SetSourceRadius(36.0f);
	OrbLight->SetSoftSourceRadius(56.0f);
	OrbLight->SetLightColor(FLinearColor::FromSRGBColor(FColor(168, 66, 255, 255)), true);
	OrbLight->SetSpecularScale(0.20f);
	OrbLight->SetCastShadows(false);
	OrbLight->SetCastVolumetricShadow(false);
	OrbLight->SetVolumetricScatteringIntensity(0.0f);
	OrbLight->InverseExposureBlend = 0.76f;
	OrbLight->MaxDrawDistance = 5200.0f;
	OrbLight->MaxDistanceFadeRange = 950.0f;
	OrbLight->RegisterComponent();

	RequestAndApplyVisualAssets();
}

void AHedgeMazeEntranceOrb::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (VisualLoadHandle.IsValid())
	{
		VisualLoadHandle->CancelHandle();
		VisualLoadHandle.Reset();
	}
	Super::EndPlay(EndPlayReason);
}

void AHedgeMazeEntranceOrb::RequestAndApplyVisualAssets()
{
	TArray<FSoftObjectPath> Paths;
	AddAssetPaths(Paths);

	bool bAllResident = true;
	for (const FSoftObjectPath& Path : Paths)
	{
		if (!Path.ResolveObject())
		{
			bAllResident = false;
			break;
		}
	}

	if (bAllResident)
	{
		ApplyLoadedVisualAssets();
		return;
	}

	TWeakObjectPtr<AHedgeMazeEntranceOrb> WeakThis(this);
	VisualLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		MoveTemp(Paths),
		FStreamableDelegate::CreateLambda([WeakThis]()
		{
			if (AHedgeMazeEntranceOrb* Self = WeakThis.Get())
			{
				Self->ApplyLoadedVisualAssets();
			}
		}),
		FStreamableManager::AsyncLoadHighPriority);
}

void AHedgeMazeEntranceOrb::ApplyLoadedVisualAssets()
{
	if (!IsValid(this))
	{
		return;
	}

	auto BindMesh = [](UStaticMeshComponent* Comp, const TCHAR* MeshPath, const TCHAR* MatPath)
	{
		if (!IsValid(Comp))
		{
			return;
		}
		if (UStaticMesh* Mesh = Cast<UStaticMesh>(FSoftObjectPath(MeshPath).ResolveObject()))
		{
			Comp->SetStaticMesh(Mesh);
		}
		else if (UStaticMesh* SyncMesh = LoadObject<UStaticMesh>(nullptr, MeshPath))
		{
			Comp->SetStaticMesh(SyncMesh);
		}
		if (UMaterialInterface* Mat = Cast<UMaterialInterface>(FSoftObjectPath(MatPath).ResolveObject()))
		{
			Comp->SetMaterial(0, Mat);
		}
		else if (UMaterialInterface* SyncMat = LoadObject<UMaterialInterface>(nullptr, MatPath))
		{
			Comp->SetMaterial(0, SyncMat);
		}
	};

	BindMesh(SingularityCoreMesh, MeshCorePath, MatCorePath);
	BindMesh(CoronaFlaresMesh, MeshCoronaPath, MatCoronaPath);
	BindMesh(GravitationalLensMesh, MeshLensPath, MatLensPath);
	BindMesh(DarkEtherSwirlMesh, MeshEtherPath, MatEtherPath);
	BindMesh(EnergyFilamentsMesh, MeshFilamentsPath, MatFilamentsPath);
	BindMesh(GroundSiphonMesh, MeshSiphonPath, MatSiphonPath);
	BindMesh(ConvergingSparksMesh, MeshSparksPath, MatSparksPath);
}

AHedgeMazeEntranceOrb* AHedgeMazeEntranceOrb::EnsureSpawnedInForestVillage(
	UWorld* World,
	const FVector2D& WorldXY,
	double GroundZHint)
{
	if (!World)
	{
		return nullptr;
	}
	if (World->GetNetMode() == NM_Client)
	{
		return nullptr;
	}

	for (TActorIterator<AHedgeMazeEntranceOrb> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			return *It;
		}
	}

	double GroundZ = GroundZHint;
	FHitResult GroundHit;
	FCollisionQueryParams QP(SCENE_QUERY_STAT(HedgeMazeOrbGroundSnap), true);
	if (World->LineTraceSingleByChannel(
		GroundHit,
		FVector(WorldXY.X, WorldXY.Y, GroundZHint + 1600.0),
		FVector(WorldXY.X, WorldXY.Y, GroundZHint - 1600.0),
		ECC_WorldStatic,
		QP))
	{
		if (GroundHit.ImpactNormal.Z >= 0.55f)
		{
			GroundZ = GroundHit.ImpactPoint.Z;
		}
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AHedgeMazeEntranceOrb* Orb = World->SpawnActor<AHedgeMazeEntranceOrb>(
		AHedgeMazeEntranceOrb::StaticClass(),
		FVector(WorldXY.X, WorldXY.Y, GroundZ),
		FRotator::ZeroRotator,
		Params);
	if (Orb)
	{
#if WITH_EDITOR
		Orb->SetActorLabel(TEXT("HM_ForestVillage_EntranceOrb"));
#endif
		UE_LOG(LogTemp, Display, TEXT("HedgeMazeEntranceOrb: spawned at (%.1f, %.1f, %.1f)"),
			WorldXY.X, WorldXY.Y, GroundZ);
	}
	return Orb;
}
