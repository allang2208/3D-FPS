#include "MineCavernCampStation.h"
#include "DungeonRunSubsystem.h"
#include "RandomShrine.h"
#include "../Building/ColdSteelCampfire.h"
#include "../Building/VoxelBuildWorld.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Misc/DateTime.h"
#include "Net/UnrealNetwork.h"

// =============================================================================
// AMineCavernCampStation
// =============================================================================
AMineCavernCampStation::AMineCavernCampStation()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	if (UStaticMeshComponent* Mesh = Body())
	{
		Mesh->SetReceivesDecals(false);
	}
}

bool AMineCavernCampStation::IsSceneStationAvailable() const
{
	if (IsHidden() || IsFalling())
	{
		return false;
	}
	const FName Kind = PrefabId();
	return Kind == VoxelWorkbenchId || Kind == FName(TEXT("campfire"));
}

void AMineCavernCampStation::InitializeCampWorkbench(AVoxelBuildWorld* InBuildWorld, UStaticMesh* InWorkbenchMesh)
{
	if (!HasAuthority() || !IsValid(InBuildWorld))
	{
		return;
	}
	if (!InWorkbenchMesh)
	{
		InWorkbenchMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Building/Workbench/Meshes/SM_WBStandalone_Workbench.SM_WBStandalone_Workbench"));
	}
	const FVector ExactLoc = GetActorLocation();
	const FRotator ExactRot = GetActorRotation();
	const FIntVector BenchCell = AVoxelBuildWorld::ToCell(ExactLoc);
	const int32 QTurns = FMath::RoundToInt(ExactRot.Yaw / 90.0f) & 3;

	SetOwner(InBuildWorld);
	Configure(VoxelWorkbenchId, BenchCell, QTurns, InWorkbenchMesh, nullptr, InBuildWorld->ContactMaterial());
	SetActorLocationAndRotation(ExactLoc, ExactRot);
	if (UStaticMeshComponent* Mesh = Body())
	{
		Mesh->SetVisibility(true, true);
		Mesh->SetHiddenInGame(false, true);
		Mesh->SetCollisionProfileName(TEXT("BlockAll"));
		Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Mesh->SetReceivesDecals(false);
		Mesh->SetCastShadow(GetNetMode() != NM_DedicatedServer);
	}
	Tags.AddUnique(TEXT("DungeonStart.Workbench"));
	Tags.AddUnique(TEXT("QuarryCavern.CampWorkbench"));
	SyncStationRegistration();
	ForceNetUpdate();
}

void AMineCavernCampStation::InitializeCampCampfire(AVoxelBuildWorld* InBuildWorld, double InitialFuelSeconds)
{
	if (!HasAuthority() || !IsValid(InBuildWorld))
	{
		return;
	}
	const FVector ExactLoc = GetActorLocation();
	const FRotator ExactRot = GetActorRotation();
	const FIntVector FireCell = AVoxelBuildWorld::ToCell(ExactLoc);
	const int32 QTurns = FMath::RoundToInt(ExactRot.Yaw / 90.0f) & 3;

	SetOwner(InBuildWorld);
	Configure(FName(TEXT("campfire")), FireCell, QTurns, nullptr, nullptr, nullptr);
	SetActorLocationAndRotation(ExactLoc, ExactRot);
	ApplyCampfireHostVisualPolicy();
	SyncStationRegistration();

	AColdSteelCampfire* Fire = Cast<AColdSteelCampfire>(Logic());
	if (!IsValid(Fire))
	{
		FActorSpawnParameters SP;
		SP.Owner = this;
		SP.OverrideLevel = GetLevel();
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Fire = GetWorld()->SpawnActor<AColdSteelCampfire>(AColdSteelCampfire::StaticClass(), ExactLoc, ExactRot, SP);
		if (Fire)
		{
			Fire->bAlwaysRelevant = true;
			Fire->AttachToActor(this, FAttachmentTransformRules::KeepWorldTransform);
			AttachLogicActor(Fire);
		}
	}

	if (IsValid(Fire))
	{
		double CurrentFuel = InBuildWorld->FuelAt(FireCell);
		if (InitialFuelSeconds > 0.0 && CurrentFuel <= 0.0 && !InBuildWorld->FindSmelting(FireCell))
		{
			CurrentFuel = InitialFuelSeconds;
			InBuildWorld->SetFuel(FireCell, CurrentFuel);
			InBuildWorld->SetFurnaceFireTicks(FireCell, FDateTime::UtcNow().GetTicks());
		}
		Fire->SetFuelSeconds(CurrentFuel);
		Fire->PublishSharedState(true);
		Fire->ForceNetUpdate();
	}
	ForceNetUpdate();
}

void AMineCavernCampStation::ApplyCampfireHostVisualPolicy()
{
	if (PrefabId() != FName(TEXT("campfire")))
	{
		return;
	}
	if (UStaticMeshComponent* Mesh = Body())
	{
		Mesh->SetStaticMesh(nullptr);
		Mesh->SetVisibility(false, true);
		Mesh->SetHiddenInGame(true, true);
		Mesh->SetCollisionProfileName(TEXT("NoCollision"));
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCastShadow(false);
	}
}

void AMineCavernCampStation::SyncStationRegistration()
{
	ApplyCampfireHostVisualPolicy();
	if (AVoxelBuildWorld* BuildWorld = Cast<AVoxelBuildWorld>(GetOwner()))
	{
		if (IsSceneStationAvailable())
		{
			BuildWorld->RegisterSceneStation(this);
		}
		else
		{
			BuildWorld->UnregisterSceneStation(this);
		}
	}
}

void AMineCavernCampStation::BeginPlay()
{
	Super::BeginPlay();
	SyncStationRegistration();
}

void AMineCavernCampStation::OnRep_Owner()
{
	Super::OnRep_Owner();
	SyncStationRegistration();
}

void AMineCavernCampStation::OnRep_Configuration()
{
	Super::OnRep_Configuration();
	SyncStationRegistration();
}

void AMineCavernCampStation::EndPlay(const EEndPlayReason::Type Reason)
{
	if (AVoxelBuildWorld* BuildWorld = Cast<AVoxelBuildWorld>(GetOwner()))
	{
		BuildWorld->UnregisterSceneStation(this);
	}
	if (HasAuthority())
	{
		if (AActor* Child = Logic(); IsValid(Child))
		{
			Child->Destroy();
		}
	}
	Super::EndPlay(Reason);
}

// =============================================================================
// AMineCavernCampShrineActor
// =============================================================================
AMineCavernCampShrineActor::AMineCavernCampShrineActor()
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

	Tags.AddUnique(TEXT("DungeonStart.Shrine"));
	Tags.AddUnique(TEXT("DungeonStart.ShrineStatue"));
	Tags.AddUnique(TEXT("QuarryCavern.CampShrine"));
}

void AMineCavernCampShrineActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineCavernCampShrineActor, Identity);
}

void AMineCavernCampShrineActor::InitializeAuthoritative(FGuid InRunId, int32 InSeed, const FVector& InFaceTarget, double InStatueScale)
{
	if (!HasAuthority())
	{
		return;
	}
	Identity.RunId = InRunId;
	Identity.ShrineSeed = (InSeed == 0) ? 1 : InSeed;
	Identity.FaceTarget = InFaceTarget;
	Identity.StatueScale = static_cast<float>(FMath::Clamp(InStatueScale, 0.5, 2.5));
	ForceNetUpdate();
	BeginLoadAndBind();
}

void AMineCavernCampShrineActor::BeginPlay()
{
	Super::BeginPlay();
	if (Identity.RunId.IsValid() && Identity.ShrineSeed != 0)
	{
		BeginLoadAndBind();
	}
}

void AMineCavernCampShrineActor::EndPlay(const EEndPlayReason::Type Reason)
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

void AMineCavernCampShrineActor::OnRep_ShrineIdentity()
{
	if (HasActorBegunPlay() || IsActorBeginningPlay())
	{
		BeginLoadAndBind();
	}
}

void AMineCavernCampShrineActor::BeginLoadAndBind()
{
	if (bBound || !Identity.RunId.IsValid() || Identity.ShrineSeed == 0 || MeshLoadHandle.IsValid())
	{
		return;
	}
	FRandomStream Random(static_cast<int32>(static_cast<uint32>(Identity.ShrineSeed) ^ DungeonRunDomains::ShrineSelection));
	const TSharedPtr<FJsonObject> Choice = RandomShrine::Choose(Random);
	if (!Choice)
	{
		UE_LOG(LogTemp, Error, TEXT("MineCavernCampShrine: RandomShrine pool empty (shrines.json unavailable)"));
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
		FStreamableDelegate::CreateUObject(this, &AMineCavernCampShrineActor::FinishBindShrine));
	if (MeshLoadHandle && MeshLoadHandle->HasLoadCompleted())
	{
		FinishBindShrine();
	}
}

void AMineCavernCampShrineActor::FinishBindShrine()
{
	if (bBound || !Identity.RunId.IsValid() || Identity.ShrineSeed == 0)
	{
		return;
	}
	FRandomStream Random(static_cast<int32>(static_cast<uint32>(Identity.ShrineSeed) ^ DungeonRunDomains::ShrineSelection));
	const TSharedPtr<FJsonObject> Choice = RandomShrine::Choose(Random);
	if (!Choice)
	{
		return;
	}
	auto* Run = UDungeonRunSubsystem::Get(GetWorld());
	if (!Run || !Run->BindExternalDungeonShrine(this, Identity.RunId, Identity.ShrineSeed, Choice, TEXT("MineCavern.")))
	{
		return;
	}
	bBound = true;

	// Seat the rolled Goddess Statue cleanly on top of the stone pedestal via relative transform
	// (actor stays pinned at PedestalTopZ so Authority & Clients never double-apply BaseOffsetZ).
	if (UStaticMesh* Mesh = StatueMesh ? StatueMesh->GetStaticMesh() : nullptr)
	{
		const FBox Bounds = Mesh->GetBoundingBox();
		const double S = FMath::Clamp(static_cast<double>(Identity.StatueScale), 0.5, 2.5);
		const FVector AnchorLoc = GetActorLocation();

		double MeshFrontYaw = 90.0;
		Choice->TryGetNumberField(TEXT("front_local_yaw_deg"), MeshFrontYaw);
		double FinalYaw = 112.0;
		const FVector Outward(Identity.FaceTarget.X - AnchorLoc.X, Identity.FaceTarget.Y - AnchorLoc.Y, 0.0);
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

		// Keep collision active on Dedicated Server for authoritative interact trace; skip shadow overhead.
		StatueMesh->SetCastShadow(GetNetMode() != NM_DedicatedServer);
	}

	UE_LOG(LogTemp, Display, TEXT("MineCavernCampShrine: rolled '%s' (%s, seed=%d, run=%s)"),
		*Choice->GetStringField(TEXT("name")),
		*Choice->GetStringField(TEXT("blessing_name")),
		Identity.ShrineSeed,
		*Identity.RunId.ToString(EGuidFormats::Digits));
}
