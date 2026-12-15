#include "HedgeMazeCampController.h"
#include "DungeonRunSubsystem.h"
#include "RandomShrine.h"
#include "../Building/ColdSteelCampfire.h"
#include "../Building/VoxelBuildPalette.h"
#include "../Building/VoxelBuildTypes.h"
#include "../Building/VoxelBuildWorld.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"

namespace HedgeMazeCampAssets
{
	constexpr TCHAR PalettePath[] =
		TEXT("/Game/Building/Voxels/Rounded/DA_VoxelBuildPalette.DA_VoxelBuildPalette");
	constexpr TCHAR WorkbenchMeshPath[] =
		TEXT("/Game/Building/Workbench/Meshes/SM_WBStandalone_Workbench.SM_WBStandalone_Workbench");
	constexpr TCHAR PedestalMeshPath[] =
		TEXT("/Game/Dungeons/ShrineV2_20260927/Meshes/SM_ShrineV2_Pedestal.SM_ShrineV2_Pedestal");
}

// =============================================================================
// AHedgeMazeCampStation
// =============================================================================
AHedgeMazeCampStation::AHedgeMazeCampStation()
{
	bAlwaysRelevant = true;
}

void AHedgeMazeCampStation::BeginPlay()
{
	Super::BeginPlay();
	SyncStationRegistration();
}

void AHedgeMazeCampStation::EndPlay(const EEndPlayReason::Type Reason)
{
	if (auto* Building = Cast<AVoxelBuildWorld>(GetOwner()))
	{
		Building->UnregisterSceneStation(this);
	}
	Super::EndPlay(Reason);
}

void AHedgeMazeCampStation::OnRep_Owner()
{
	Super::OnRep_Owner();
	SyncStationRegistration();
}

void AHedgeMazeCampStation::OnRep_Configuration()
{
	Super::OnRep_Configuration();
	SyncStationRegistration();
}

void AHedgeMazeCampStation::SyncStationRegistration()
{
	if (auto* Building = Cast<AVoxelBuildWorld>(GetOwner()))
	{
		if (IsSceneStationAvailable())
		{
			Building->RegisterSceneStation(this);
		}
		else
		{
			Building->UnregisterSceneStation(this);
		}
	}
	// Campfire wrapper delegates visuals & collision to its attached AColdSteelCampfire logic actor.
	if (PrefabId() == FName(TEXT("campfire")))
	{
		if (UStaticMeshComponent* MeshComp = Body())
		{
			MeshComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			MeshComp->SetVisibility(false, false);
		}
	}
}

// =============================================================================
// AHedgeMazeShrineActor
// =============================================================================
AHedgeMazeShrineActor::AHedgeMazeShrineActor()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = false;

	ShrineRoot = CreateDefaultSubobject<USceneComponent>(TEXT("ShrineRoot"));
	SetRootComponent(ShrineRoot);
	ShrineRoot->SetMobility(EComponentMobility::Movable);

	StatueMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StatueMesh"));
	StatueMesh->SetupAttachment(ShrineRoot);
	StatueMesh->SetMobility(EComponentMobility::Movable);
	StatueMesh->SetCollisionProfileName(TEXT("BlockAll"));
	StatueMesh->SetGenerateOverlapEvents(false);
	StatueMesh->SetReceivesDecals(false);
	StatueMesh->SetCanEverAffectNavigation(true);
}

void AHedgeMazeShrineActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AHedgeMazeShrineActor, RunId);
	DOREPLIFETIME(AHedgeMazeShrineActor, ShrineSeed);
	DOREPLIFETIME(AHedgeMazeShrineActor, FaceTarget);
	DOREPLIFETIME(AHedgeMazeShrineActor, StatueScale);
}

void AHedgeMazeShrineActor::InitializeAuthoritative(FGuid InRunId, int32 InSeed, const FVector& InFaceTarget, double InStatueScale)
{
	if (!HasAuthority())
	{
		return;
	}
	RunId = InRunId;
	ShrineSeed = InSeed;
	FaceTarget = InFaceTarget;
	StatueScale = FMath::Clamp(InStatueScale, 0.5, 2.5);
	ForceNetUpdate();
	BeginLoadAndBind();
}

void AHedgeMazeShrineActor::BeginPlay()
{
	Super::BeginPlay();
	if (RunId.IsValid())
	{
		BeginLoadAndBind();
	}
}

void AHedgeMazeShrineActor::EndPlay(const EEndPlayReason::Type Reason)
{
	if (auto* Run = UDungeonRunSubsystem::Get(GetWorld()))
	{
		Run->UnbindExternalDungeonShrine(this);
	}
	if (MeshLoadHandle)
	{
		MeshLoadHandle->CancelHandle();
		MeshLoadHandle.Reset();
	}
	bBound = false;
	Super::EndPlay(Reason);
}

void AHedgeMazeShrineActor::OnRep_ShrineIdentity()
{
	if (HasActorBegunPlay() || IsActorBeginningPlay())
	{
		BeginLoadAndBind();
	}
}

void AHedgeMazeShrineActor::BeginLoadAndBind()
{
	if (bBound || !RunId.IsValid() || MeshLoadHandle.IsValid())
	{
		return;
	}
	FRandomStream Random(static_cast<int32>(static_cast<uint32>(ShrineSeed) ^ DungeonRunDomains::ShrineSelection));
	const TSharedPtr<FJsonObject> Choice = RandomShrine::Choose(Random);
	if (!Choice)
	{
		UE_LOG(LogTemp, Error, TEXT("HedgeMazeShrine: RandomShrine pool empty (shrines.json unavailable)"));
		return;
	}
	const FSoftObjectPath MeshPath(Choice->GetStringField(TEXT("mesh")));
	if (MeshPath.ResolveObject())
	{
		FinishBindShrine();
		return;
	}
	MeshLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		TArray<FSoftObjectPath>{ MeshPath },
		FStreamableDelegate::CreateUObject(this, &AHedgeMazeShrineActor::FinishBindShrine));
	if (MeshLoadHandle && MeshLoadHandle->HasLoadCompleted())
	{
		FinishBindShrine();
	}
}

void AHedgeMazeShrineActor::FinishBindShrine()
{
	if (bBound || !RunId.IsValid())
	{
		return;
	}
	FRandomStream Random(static_cast<int32>(static_cast<uint32>(ShrineSeed) ^ DungeonRunDomains::ShrineSelection));
	const TSharedPtr<FJsonObject> Choice = RandomShrine::Choose(Random);
	if (!Choice)
	{
		return;
	}
	auto* Run = UDungeonRunSubsystem::Get(GetWorld());
	if (!Run || !Run->BindExternalDungeonShrine(this, RunId, ShrineSeed, Choice))
	{
		return;
	}
	bBound = true;

	// Seat the rolled Goddess Statue cleanly on top of the pedestal via relative transform
	// (actor stays pinned at PedestalTopZ so Authority & Clients never double-apply BaseOffsetZ!).
	if (UStaticMesh* Mesh = StatueMesh ? StatueMesh->GetStaticMesh() : nullptr)
	{
		const FBox Bounds = Mesh->GetBoundingBox();
		const double S = FMath::Clamp(StatueScale, 0.5, 2.5);
		const FVector AnchorLoc = GetActorLocation();

		double MeshFrontYaw = 90.0;
		Choice->TryGetNumberField(TEXT("front_local_yaw_deg"), MeshFrontYaw);
		double FinalYaw = -MeshFrontYaw;
		const FVector Outward = FVector(FaceTarget.X - AnchorLoc.X, FaceTarget.Y - AnchorLoc.Y, 0.0);
		if (!Outward.IsNearlyZero())
		{
			FinalYaw = Outward.Rotation().Yaw - MeshFrontYaw;
		}
		const FRotator RelRot(0.0, FinalYaw, 0.0);
		const FVector LocalBase(-Bounds.GetCenter().X * S, -Bounds.GetCenter().Y * S, -Bounds.Min.Z * S - 1.5);
		const FVector RotatedBase = RelRot.RotateVector(FVector(LocalBase.X, LocalBase.Y, 0.0));

		StatueMesh->SetRelativeScale3D(FVector(S));
		StatueMesh->SetRelativeRotation(RelRot);
		StatueMesh->SetRelativeLocation(FVector(RotatedBase.X, RotatedBase.Y, LocalBase.Z));

		// Keep collision active on Dedicated Server for authoritative interact trace; skip shadow/VFX overhead.
		StatueMesh->SetCastShadow(GetNetMode() != NM_DedicatedServer);
	}

	UE_LOG(LogTemp, Display, TEXT("HedgeMazeShrine: rolled '%s' (seed=%d, run=%s)"),
		*Choice->GetStringField(TEXT("name")), ShrineSeed, *RunId.ToString(EGuidFormats::Digits));
}

// =============================================================================
// AHedgeMazeCampController
// =============================================================================
AHedgeMazeCampController::AHedgeMazeCampController()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = false;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("CampRoot"));
	SetRootComponent(Root);
	Root->SetMobility(EComponentMobility::Static);

	PedestalMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ShrinePedestal"));
	PedestalMesh->SetupAttachment(Root);
	PedestalMesh->SetMobility(EComponentMobility::Movable);
	PedestalMesh->SetCollisionProfileName(TEXT("BlockAll"));
	PedestalMesh->SetGenerateOverlapEvents(false);
	PedestalMesh->SetReceivesDecals(false);
	PedestalMesh->SetCanEverAffectNavigation(true);
}

void AHedgeMazeCampController::SeatPedestal()
{
	UStaticMesh* PedMesh = LoadObject<UStaticMesh>(nullptr, HedgeMazeCampAssets::PedestalMeshPath);
	if (!PedMesh || !PedestalMesh)
	{
		return;
	}
	PedestalMesh->SetStaticMesh(PedMesh);
	PedestalMesh->SetCastShadow(GetNetMode() != NM_DedicatedServer);
	const FBox Bounds = PedMesh->GetBoundingBox();
	// Place pedestal base flush (-2 cm buried into stone dais top) at ShrineAnchorLocation
	const FVector PedLoc(
		ShrineAnchorLocation.X - Bounds.GetCenter().X,
		ShrineAnchorLocation.Y - Bounds.GetCenter().Y,
		ShrineAnchorLocation.Z - Bounds.Min.Z - 2.0);
	PedestalMesh->SetWorldLocation(PedLoc);
}

void AHedgeMazeCampController::BeginPlay()
{
	Super::BeginPlay();
	SeatPedestal();

	if (!HasAuthority())
	{
		return;
	}

	// 1) Roll a fresh random Goddess Statue from shrines.json every time the dungeon is entered.
	double PedestalTopZ = ShrineAnchorLocation.Z + 82.0;
	if (PedestalMesh && PedestalMesh->GetStaticMesh())
	{
		const FBox Bounds = PedestalMesh->GetStaticMesh()->GetBoundingBox();
		PedestalTopZ = PedestalMesh->GetComponentLocation().Z + Bounds.Max.Z;
	}

	const FGuid FreshRunId = FGuid::NewGuid();
	const int32 FreshSeed = static_cast<int32>((FPlatformTime::Cycles64() ^ static_cast<uint64>(FMath::Rand())) & 0x7FFFFFFFu);

	FActorSpawnParameters ShrineParams;
	ShrineParams.Owner = this;
	ShrineParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SpawnedShrine = GetWorld()->SpawnActor<AHedgeMazeShrineActor>(
		AHedgeMazeShrineActor::StaticClass(),
		FVector(ShrineAnchorLocation.X, ShrineAnchorLocation.Y, PedestalTopZ),
		FRotator::ZeroRotator,
		ShrineParams);
	if (SpawnedShrine)
	{
		SpawnedShrine->InitializeAuthoritative(FreshRunId, FreshSeed, ShrineFaceTarget, ShrineStatueScale);
	}

	// 2) Spawn transient dungeon-camp VoxelBuildWorld + Interactive Workbench & Campfire.
	SpawnCampStationsAuthority();
}

void AHedgeMazeCampController::SpawnCampStationsAuthority()
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	UVoxelBuildPalette* Palette = LoadObject<UVoxelBuildPalette>(nullptr, HedgeMazeCampAssets::PalettePath);
	if (!Palette)
	{
		UE_LOG(LogTemp, Error, TEXT("HedgeMazeCamp: failed to load VoxelBuildPalette (%s)"), HedgeMazeCampAssets::PalettePath);
		return;
	}

	FActorSpawnParameters WorldParams;
	WorldParams.Owner = this;
	WorldParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	CampBuildWorld = World->SpawnActor<AVoxelBuildWorld>(AVoxelBuildWorld::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, WorldParams);
	if (!CampBuildWorld)
	{
		return;
	}

	CampBuildWorld->SetTransientDungeonMode(true);
	const FString TransientKey = FString::Printf(TEXT("HedgeMazeCamp_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits));
	if (!CampBuildWorld->Initialize(TransientKey, Palette))
	{
		UE_LOG(LogTemp, Error, TEXT("HedgeMazeCamp: transient VoxelBuildWorld Initialize failed: %s"), *CampBuildWorld->ResultMessage());
		return;
	}

	// --- A. Interactive Workbench inside Workshop Tent 1 ---
	UStaticMesh* BenchMesh = LoadObject<UStaticMesh>(nullptr, HedgeMazeCampAssets::WorkbenchMeshPath);
	FVector BenchLoc = WorkbenchAnchorLocation;
	if (BenchMesh)
	{
		const FBox B = BenchMesh->GetBoundingBox();
		BenchLoc.Z = WorkbenchAnchorLocation.Z - B.Min.Z;
	}
	const FIntVector BenchCell = AVoxelBuildWorld::ToCell(BenchLoc);

	FActorSpawnParameters BenchParams;
	BenchParams.Owner = CampBuildWorld;
	BenchParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	WorkbenchStation = World->SpawnActor<AHedgeMazeCampStation>(
		AHedgeMazeCampStation::StaticClass(), BenchLoc, WorkbenchAnchorRotation, BenchParams);
	if (WorkbenchStation)
	{
		const int32 QTurns = FMath::RoundToInt(WorkbenchAnchorRotation.Yaw / 90.0f) & 3;
		WorkbenchStation->Configure(VoxelWorkbenchId, BenchCell, QTurns, BenchMesh, nullptr, CampBuildWorld->ContactMaterial());
		WorkbenchStation->SetActorLocationAndRotation(BenchLoc, WorkbenchAnchorRotation);
		WorkbenchStation->SyncStationRegistration();
		WorkbenchStation->ForceNetUpdate();
	}

	// --- B. Interactive Campfire beside the Central Goddess Statue ---
	const FIntVector FireCell = AVoxelBuildWorld::ToCell(CampfireAnchorLocation);
	FActorSpawnParameters FireStationParams;
	FireStationParams.Owner = CampBuildWorld;
	FireStationParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	CampfireStation = World->SpawnActor<AHedgeMazeCampStation>(
		AHedgeMazeCampStation::StaticClass(), CampfireAnchorLocation, CampfireAnchorRotation, FireStationParams);
	if (CampfireStation)
	{
		const int32 QTurns = FMath::RoundToInt(CampfireAnchorRotation.Yaw / 90.0f) & 3;
		CampfireStation->Configure(FName(TEXT("campfire")), FireCell, QTurns, nullptr, nullptr, nullptr);
		CampfireStation->SetActorLocationAndRotation(CampfireAnchorLocation, CampfireAnchorRotation);
		CampfireStation->SyncStationRegistration();

		FActorSpawnParameters FireParams;
		FireParams.Owner = CampfireStation;
		FireParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		CampfireActor = World->SpawnActor<AColdSteelCampfire>(
			AColdSteelCampfire::StaticClass(), CampfireAnchorLocation, CampfireAnchorRotation, FireParams);
		if (CampfireActor)
		{
			CampfireActor->AttachToActor(CampfireStation, FAttachmentTransformRules::KeepWorldTransform);
			CampfireStation->AttachLogicActor(CampfireActor);
			if (InitialCampfireFuelSeconds > 0.0)
			{
				CampBuildWorld->SetFuel(FireCell, InitialCampfireFuelSeconds);
				CampBuildWorld->SetFurnaceFireTicks(FireCell, FDateTime::UtcNow().GetTicks());
				CampfireActor->SetFuelSeconds(InitialCampfireFuelSeconds);
			}
			CampfireActor->PublishSharedState(true);
			CampfireActor->ForceNetUpdate();
		}
		CampfireStation->ForceNetUpdate();
	}

	UE_LOG(LogTemp, Display, TEXT("HedgeMazeCamp: interactive Workbench @(%s) & Campfire @(%s, fuel=%.0fs) ready"),
		*BenchLoc.ToCompactString(), *CampfireAnchorLocation.ToCompactString(), InitialCampfireFuelSeconds);
}

void AHedgeMazeCampController::EndPlay(const EEndPlayReason::Type Reason)
{
	if (IsValid(CampfireActor))
	{
		CampfireActor->Destroy();
		CampfireActor = nullptr;
	}
	if (IsValid(CampfireStation))
	{
		CampfireStation->Destroy();
		CampfireStation = nullptr;
	}
	if (IsValid(WorkbenchStation))
	{
		WorkbenchStation->Destroy();
		WorkbenchStation = nullptr;
	}
	if (IsValid(CampBuildWorld))
	{
		CampBuildWorld->Destroy();
		CampBuildWorld = nullptr;
	}
	if (IsValid(SpawnedShrine))
	{
		SpawnedShrine->Destroy();
		SpawnedShrine = nullptr;
	}
	Super::EndPlay(Reason);
}
