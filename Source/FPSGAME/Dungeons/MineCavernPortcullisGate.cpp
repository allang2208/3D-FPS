#include "MineCavernPortcullisGate.h"

#include "DungeonSpawnAudio.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "Components/AudioComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundWave.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
constexpr TCHAR MineGateFrameMeshPath[]     = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_MineGate_Frame.SM_CAV_MineGate_Frame");
constexpr TCHAR MineGateLeafLowerMeshPath[] = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_MineGate_LeafLower.SM_CAV_MineGate_LeafLower");
constexpr TCHAR MineGateLeafMidMeshPath[]   = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_MineGate_LeafMid.SM_CAV_MineGate_LeafMid");
constexpr TCHAR MineGateLeafUpperMeshPath[] = TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes/SM_CAV_MineGate_LeafUpper.SM_CAV_MineGate_LeafUpper");

constexpr TCHAR HedgeRisingFloorSlotMeshPath[] = TEXT("/Game/Dungeons/HedgeMaze/MeshesV18/SM_HM_V18_RisingGate_FloorSlot.SM_HM_V18_RisingGate_FloorSlot");
constexpr TCHAR HedgeRisingGrilleMeshPath[]    = TEXT("/Game/Dungeons/HedgeMaze/MeshesV18/SM_HM_V18_RisingGate_Grille.SM_HM_V18_RisingGate_Grille");

constexpr double GateHalfWidthCm  = 206.0;
constexpr double GateHalfThickCm  = 20.0;
constexpr double GateClearHeightCm = 385.0;
}

AMineCavernPortcullisGate::AMineCavernPortcullisGate()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(4.0f);

	GateRoot = CreateDefaultSubobject<USceneComponent>(TEXT("GateRoot"));
	GateRoot->SetMobility(EComponentMobility::Movable);
	SetRootComponent(GateRoot);

	FrameMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FrameMesh"));
	FrameMesh->SetupAttachment(GateRoot);
	FrameMesh->SetMobility(EComponentMobility::Movable);
	FrameMesh->SetCollisionProfileName(TEXT("BlockAll"));
	FrameMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	FrameMesh->SetCastShadow(true);
	FrameMesh->bAffectDistanceFieldLighting = false;
	FrameMesh->bReceivesDecals = false;
	FrameMesh->SetCanEverAffectNavigation(false);

	auto SetupLeaf = [this](TObjectPtr<UStaticMeshComponent>& Ptr, const TCHAR* CompName)
	{
		Ptr = CreateDefaultSubobject<UStaticMeshComponent>(CompName);
		Ptr->SetupAttachment(GateRoot);
		Ptr->SetMobility(EComponentMobility::Movable);
		// Physical seal is handled deterministically by GateBarrier so animation & Entry-Only admission stay 100% glitch-free!
		Ptr->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Ptr->SetGenerateOverlapEvents(false);
		Ptr->SetCastShadow(true);
		Ptr->bAffectDistanceFieldLighting = false;
		Ptr->SetVisibleInRayTracing(false);
		Ptr->bReceivesDecals = false;
		Ptr->SetCanEverAffectNavigation(false);
	};
	SetupLeaf(LeafLowerMesh, TEXT("LeafLowerMesh"));
	SetupLeaf(LeafMidMesh, TEXT("LeafMidMesh"));
	SetupLeaf(LeafUpperMesh, TEXT("LeafUpperMesh"));

	GateBarrier = CreateDefaultSubobject<UBoxComponent>(TEXT("GateBarrier"));
	GateBarrier->SetupAttachment(GateRoot);
	GateBarrier->SetMobility(EComponentMobility::Movable);
	GateBarrier->SetRelativeLocation(FVector(0.0, 0.0, GateClearHeightCm * 0.5));
	GateBarrier->SetBoxExtent(FVector(GateHalfThickCm, GateHalfWidthCm, GateClearHeightCm * 0.5 + 12.0));
	GateBarrier->SetCollisionProfileName(TEXT("BlockAll"));
	GateBarrier->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	GateBarrier->SetGenerateOverlapEvents(false);
	GateBarrier->SetCanEverAffectNavigation(false);

	SealIndicatorLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SealIndicatorLight"));
	SealIndicatorLight->SetupAttachment(GateRoot);
	SealIndicatorLight->SetMobility(EComponentMobility::Movable);
	// Positioned at eye-level center facing slightly into the room (-X) so locked Crimson vs Amber seals read unmistakably!
	SealIndicatorLight->SetRelativeLocation(FVector(-32.0, 0.0, 205.0));
	SealIndicatorLight->SetIntensityUnits(ELightUnits::Unitless);
	SealIndicatorLight->bUseInverseSquaredFalloff = false;
	SealIndicatorLight->SetLightFalloffExponent(7.2f);
	SealIndicatorLight->SetAttenuationRadius(520.0f);
	SealIndicatorLight->SetSourceRadius(32.0f);
	SealIndicatorLight->SetSoftSourceRadius(56.0f);
	SealIndicatorLight->InverseExposureBlend = 0.72f;
	SealIndicatorLight->SpecularScale = 0.30f;
	SealIndicatorLight->SetCastShadows(false);
	SealIndicatorLight->bCastVolumetricShadow = false;
	SealIndicatorLight->SetVolumetricScatteringIntensity(0.0f);
	SealIndicatorLight->MaxDrawDistance = 2600.0f;
	SealIndicatorLight->MaxDistanceFadeRange = 600.0f;
	SealIndicatorLight->SetIntensity(0.0f);
	SealIndicatorLight->SetVisibility(false);

	GateMotionAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("GateMotionAudio"));
	GateMotionAudio->SetupAttachment(GateRoot);
	GateMotionAudio->SetRelativeLocation(FVector(0.0, 0.0, 180.0));
	GateMotionAudio->bAutoActivate = false;
	// Ensure large boss halls (R11 53m, R12 45m) clearly hear iron portcullis lift/slam from center arena while staying localized to the hall.
	GateMotionAudio->bOverrideAttenuation = true;
	GateMotionAudio->AttenuationOverrides.bAttenuate = true;
	GateMotionAudio->AttenuationOverrides.bSpatialize = true;
	GateMotionAudio->AttenuationOverrides.AttenuationShape = EAttenuationShape::Sphere;
	GateMotionAudio->AttenuationOverrides.AttenuationShapeExtents = FVector(1200.0f, 0.0f, 0.0f);
	GateMotionAudio->AttenuationOverrides.FalloffDistance = 4200.0f;
	static ConstructorHelpers::FObjectFinder<USoundWave> TownIronGateCue(TEXT("/Game/WorldGeneration/TemperateHills/VillageDefenses/GateAudio/S_VillageIronGate"));
	if (TownIronGateCue.Succeeded())
	{
		GateMotionAudio->SetSound(TownIronGateCue.Object);
	}

	Tags.Add(TEXT("MineCavern.PortcullisGate"));
}

void AMineCavernPortcullisGate::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineCavernPortcullisGate, NetRoomCode);
	DOREPLIFETIME(AMineCavernPortcullisGate, NetGateMode);
	DOREPLIFETIME(AMineCavernPortcullisGate, bNetLocked);
	DOREPLIFETIME(AMineCavernPortcullisGate, bNetEntryOnly);
	DOREPLIFETIME(AMineCavernPortcullisGate, NetTargetOpen);
	DOREPLIFETIME(AMineCavernPortcullisGate, bNetGroundRisingStyle);
}

void AMineCavernPortcullisGate::SetGroundRisingStyle(bool bEnable)
{
	if (bNetGroundRisingStyle == bEnable && bVisualsInitialized && bAppliedGroundRisingVisuals == bEnable)
	{
		return;
	}
	bNetGroundRisingStyle = bEnable;
	bVisualsInitialized = false;
	EnsureMeshesLoaded();
	LastAppliedAlpha = -1.0f;
	ApplyLeafTransforms(CurrentOpenAlpha);
	RefreshBarrierAndIndicator();
	if (HasAuthority())
	{
		ForceNetUpdate();
	}
}

void AMineCavernPortcullisGate::BeginPlay()
{
	Super::BeginPlay();
	EnsureMeshesLoaded();
	CurrentOpenAlpha = NetTargetOpen;
	LastRepTargetOpen = NetTargetOpen;
	bHadPriorRepState = true;
	ApplyLeafTransforms(CurrentOpenAlpha);
	RefreshBarrierAndIndicator();
	SetActorTickEnabled(bNetLocked && bNetEntryOnly);
}

void AMineCavernPortcullisGate::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	ClearInboundAccess();
	Super::EndPlay(EndPlayReason);
}

void AMineCavernPortcullisGate::EnsureMeshesLoaded()
{
	if (bVisualsInitialized && bAppliedGroundRisingVisuals == bNetGroundRisingStyle)
	{
		return;
	}
	bVisualsInitialized = true;
	bAppliedGroundRisingVisuals = bNetGroundRisingStyle;

	auto BindMesh = [](UStaticMeshComponent* Comp, const TCHAR* AssetPath)
	{
		if (!Comp)
		{
			return;
		}
		if (UStaticMesh* SM = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, AssetPath)))
		{
			Comp->SetStaticMesh(SM);
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("[MineCavernGate] Missing gate mesh: %s"), AssetPath);
		}
	};

	if (bNetGroundRisingStyle)
	{
		// Outdoor HedgeMaze Vine-Arch integrated portcullis: flush ground slot + single Gothic wrought-iron grille rising from underground!
		if (FrameMesh)
		{
			FrameMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			FrameMesh->SetCastShadow(false);
		}
		if (GateBarrier)
		{
			GateBarrier->SetRelativeLocation(FVector(0.0, 0.0, 220.0));
			GateBarrier->SetBoxExtent(FVector(GateHalfThickCm, 178.0, 232.0));
		}
		if (GetNetMode() != NM_DedicatedServer)
		{
			BindMesh(FrameMesh, HedgeRisingFloorSlotMeshPath);
			BindMesh(LeafLowerMesh, HedgeRisingGrilleMeshPath);
			if (LeafLowerMesh)
			{
				LeafLowerMesh->SetVisibility(true);
			}
			if (LeafMidMesh)
			{
				LeafMidMesh->SetStaticMesh(nullptr);
				LeafMidMesh->SetVisibility(false);
			}
			if (LeafUpperMesh)
			{
				LeafUpperMesh->SetStaticMesh(nullptr);
				LeafUpperMesh->SetVisibility(false);
			}
		}
		else if (FrameMesh)
		{
			FrameMesh->SetStaticMesh(nullptr);
		}
	}
	else
	{
		if (FrameMesh)
		{
			FrameMesh->SetCollisionProfileName(TEXT("BlockAll"));
			FrameMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			FrameMesh->SetCastShadow(true);
		}
		if (GateBarrier)
		{
			GateBarrier->SetRelativeLocation(FVector(0.0, 0.0, GateClearHeightCm * 0.5));
			GateBarrier->SetBoxExtent(FVector(GateHalfThickCm, GateHalfWidthCm, GateClearHeightCm * 0.5 + 12.0));
		}
		BindMesh(FrameMesh, MineGateFrameMeshPath);
		// Dedicated server physics is 100% handled by FrameMesh + GateBarrier; skip loading purely visual NoCollision leaves!
		if (GetNetMode() != NM_DedicatedServer)
		{
			BindMesh(LeafLowerMesh, MineGateLeafLowerMeshPath);
			BindMesh(LeafMidMesh, MineGateLeafMidMeshPath);
			BindMesh(LeafUpperMesh, MineGateLeafUpperMeshPath);
			if (LeafLowerMesh) LeafLowerMesh->SetVisibility(true);
			if (LeafMidMesh)   LeafMidMesh->SetVisibility(true);
			if (LeafUpperMesh) LeafUpperMesh->SetVisibility(true);
		}
	}

	if (GetNetMode() == NM_DedicatedServer && SealIndicatorLight)
	{
		SealIndicatorLight->SetVisibility(false);
		SealIndicatorLight->SetIntensity(0.0f);
	}
}

void AMineCavernPortcullisGate::ConfigureGate(
	FName InRoomCode,
	EMineCavernGateMode InMode,
	bool bInitiallyLocked,
	bool bInitiallyOpen,
	bool bInEntryOnly)
{
	EnsureMeshesLoaded();
	NetRoomCode = InRoomCode;
	NetGateMode = InMode;
	bNetLocked = bInitiallyLocked;
	bNetEntryOnly = bInEntryOnly;
	NetTargetOpen = bInitiallyOpen ? 1.0f : 0.0f;
	CurrentOpenAlpha = NetTargetOpen;
	LastRepTargetOpen = NetTargetOpen;
	LastAppliedAlpha = -1.0f;
	bHadPriorRepState = true;
	bLastInboundOpening = false;

	ApplyLeafTransforms(CurrentOpenAlpha);
	RefreshBarrierAndIndicator();
	SetActorTickEnabled(bNetLocked && bNetEntryOnly);

	if (HasAuthority())
	{
		ForceNetUpdate();
	}
}

void AMineCavernPortcullisGate::SetGateLocked(bool bLocked, bool bInstant)
{
	const bool bPrevLocked = bNetLocked;
	const float NewTarget = bLocked ? 0.0f : 1.0f;
	const bool bTargetChanged = !FMath::IsNearlyEqual(NetTargetOpen, NewTarget, 1e-3f);

	bNetLocked = bLocked;
	NetTargetOpen = NewTarget;

	if (bInstant)
	{
		CurrentOpenAlpha = NetTargetOpen;
		ApplyLeafTransforms(CurrentOpenAlpha);
	}
	else if (bTargetChanged)
	{
		PlayGateAudio(/*bOpening=*/!bLocked);
	}

	if (!bLocked)
	{
		ClearInboundAccess();
		bLastInboundOpening = false;
	}
	else if (bNetEntryOnly && !bPrevLocked)
	{
		UpdateInboundAccess(/*bStartingLock=*/true);
		bLastInboundOpening = WantsInboundOpening();
	}

	RefreshBarrierAndIndicator();
	const bool bNeedAnim = !FMath::IsNearlyEqual(CurrentOpenAlpha, NetTargetOpen, 1e-3f);
	SetActorTickEnabled(bNeedAnim || (bNetLocked && bNetEntryOnly));

	if (HasAuthority())
	{
		ForceNetUpdate();
	}
}

void AMineCavernPortcullisGate::SetGateOpenState(bool bOpen, bool bInstant)
{
	SetGateLocked(!bOpen, bInstant);
}

void AMineCavernPortcullisGate::OnRep_GateState()
{
	const bool bStyleChanged = (!bVisualsInitialized || bAppliedGroundRisingVisuals != bNetGroundRisingStyle);
	EnsureMeshesLoaded();
	if (bStyleChanged)
	{
		LastAppliedAlpha = -1.0f;
		ApplyLeafTransforms(CurrentOpenAlpha);
	}
	if (bHadPriorRepState && !FMath::IsNearlyEqual(LastRepTargetOpen, NetTargetOpen, 1e-3f))
	{
		PlayGateAudio(/*bOpening=*/NetTargetOpen > LastRepTargetOpen);
	}
	else if (!bHadPriorRepState)
	{
		CurrentOpenAlpha = NetTargetOpen;
		ApplyLeafTransforms(CurrentOpenAlpha);
	}
	LastRepTargetOpen = NetTargetOpen;
	bHadPriorRepState = true;

	if (!bNetLocked)
	{
		ClearInboundAccess();
		bLastInboundOpening = false;
	}
	else if (bNetEntryOnly)
	{
		UpdateInboundAccess(false);
		bLastInboundOpening = WantsInboundOpening();
	}

	RefreshBarrierAndIndicator();
	const bool bNeedAnim = !FMath::IsNearlyEqual(CurrentOpenAlpha, NetTargetOpen, 1e-3f);
	SetActorTickEnabled(bNeedAnim || (bNetLocked && bNetEntryOnly));
}

void AMineCavernPortcullisGate::ApplyLeafTransforms(float Alpha)
{
	Alpha = FMath::Clamp(Alpha, 0.0f, 1.0f);
	if (FMath::IsNearlyEqual(Alpha, LastAppliedAlpha, 1e-4f))
	{
		return;
	}
	LastAppliedAlpha = Alpha;
	const float Smooth = FMath::SmoothStep(0.0f, 1.0f, Alpha);

	if (bNetGroundRisingStyle)
	{
		// Ground-rising portcullis: Alpha=0 (Closed/Locked) sits risen at Z=0 inside Vine Arch; Alpha=1 (Open) sinks to Z=-475 underground!
		if (LeafLowerMesh)
		{
			LeafLowerMesh->SetRelativeLocation(FVector(0.0, 0.0, -Smooth * GroundRisingSinkCm));
			LeafLowerMesh->SetVisibility(Alpha < 0.995f);
		}
		return;
	}

	if (LeafLowerMesh)
	{
		LeafLowerMesh->SetRelativeLocation(FVector(0.0, 0.0, Smooth * LowerLiftCm));
	}
	if (LeafMidMesh)
	{
		LeafMidMesh->SetRelativeLocation(FVector(0.0, 0.0, Smooth * MidLiftCm));
	}
	if (LeafUpperMesh)
	{
		LeafUpperMesh->SetRelativeLocation(FVector(0.0, 0.0, Smooth * UpperLiftCm));
	}
}

void AMineCavernPortcullisGate::RefreshBarrierAndIndicator()
{
	if (GateBarrier)
	{
		// Keep doorway sealed while locked OR until leaves clear (85% overhead telescoping; 96% ground-sinking spikes flush!).
		const float OpenClearThreshold = bNetGroundRisingStyle ? 0.96f : 0.85f;
		const bool bBlockNow = bNetLocked || (CurrentOpenAlpha < OpenClearThreshold);
		const ECollisionEnabled::Type DesiredCol = bBlockNow ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
		if (GateBarrier->GetCollisionEnabled() != DesiredCol)
		{
			GateBarrier->SetCollisionEnabled(DesiredCol);
		}
	}

	if (SealIndicatorLight && GetNetMode() != NM_DedicatedServer)
	{
		const bool bShowGlow = bNetLocked && CurrentOpenAlpha < 0.5f;
		SealIndicatorLight->SetVisibility(bShowGlow);
		if (bShowGlow)
		{
			const bool bCrimson = (NetGateMode == EMineCavernGateMode::CrimsonEventLock);
			SealIndicatorLight->SetLightColor(bCrimson ? FColor(255, 36, 26, 255) : FColor(255, 138, 36, 255));
			SealIndicatorLight->SetIntensity(bCrimson ? 10.5f : 7.5f);
		}
		else
		{
			SealIndicatorLight->SetIntensity(0.0f);
		}
	}
}

bool AMineCavernPortcullisGate::IsSweepOccupied(const APawn* Pawn) const
{
	if (!IsValid(Pawn))
	{
		return false;
	}
	const ACharacter* Char = Cast<ACharacter>(Pawn);
	const UCapsuleComponent* Cap = Char ? Char->GetCapsuleComponent() : nullptr;
	const double Radius = Cap ? Cap->GetScaledCapsuleRadius() : 42.0;
	const double HalfHeight = Cap ? Cap->GetScaledCapsuleHalfHeight() : 92.0;
	const FVector Local = GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation());
	return FMath::Abs(Local.X) < (GateHalfThickCm + Radius + 26.0)
		&& FMath::Abs(Local.Y) < (GateHalfWidthCm + Radius)
		&& (Local.Z + HalfHeight) > -20.0
		&& (Local.Z - HalfHeight) < (GateClearHeightCm + 40.0);
}

void AMineCavernPortcullisGate::SetInboundAccess(UPrimitiveComponent* Capsule, bool bAllowed)
{
	if (!Capsule || !GateBarrier)
	{
		return;
	}
	Capsule->IgnoreComponentWhenMoving(GateBarrier, bAllowed);
	if (const ACharacter* Char = Cast<ACharacter>(Capsule->GetOwner()))
	{
		if (UCharacterMovementComponent* Move = Char->GetCharacterMovement())
		{
			if (bAllowed)
			{
				Move->AddTickPrerequisiteActor(this);
			}
			else
			{
				Move->RemoveTickPrerequisiteActor(this);
			}
		}
	}
}

void AMineCavernPortcullisGate::ClearInboundAccess()
{
	for (const TWeakObjectPtr<UPrimitiveComponent>& Cap : InboundCapsules)
	{
		SetInboundAccess(Cap.Get(), false);
	}
	InboundCapsules.Reset();
}

void AMineCavernPortcullisGate::UpdateInboundAccess(bool bStartingLock)
{
	if (!bNetEntryOnly || !bNetLocked)
	{
		ClearInboundAccess();
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// Local +X points INTO the theme room; outside tunnel is Local.X < 0.
	const double OuterFaceX = -GateHalfThickCm;
	const double InnerFaceX = GateHalfThickCm;

	TSet<TWeakObjectPtr<UPrimitiveComponent>> Allowed;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APawn* Pawn = It->Get() ? It->Get()->GetPawn() : nullptr;
		if (!IsValid(Pawn) || (!HasAuthority() && !Pawn->IsLocallyControlled()))
		{
			continue;
		}
		if (const UFPSCombatHealthComponent* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>())
		{
			if (Health->IsDead())
			{
				continue;
			}
		}
		UPrimitiveComponent* Capsule = Cast<UPrimitiveComponent>(Pawn->GetRootComponent());
		if (!Capsule)
		{
			continue;
		}
		const FVector Local = GetActorTransform().InverseTransformPosition(Pawn->GetActorLocation());
		const double Radius = Pawn->GetSimpleCollisionRadius();
		const double HalfHeight = Pawn->GetSimpleCollisionHalfHeight();
		const bool bNearOpening = FMath::Abs(Local.Y) < (GateHalfWidthCm + Radius + 40.0)
			&& Local.X > -460.0
			&& (Local.Z + HalfHeight) > -10.0
			&& (Local.Z - HalfHeight) < GateClearHeightCm;
		if (!bNearOpening)
		{
			continue;
		}
		const bool bAlreadyAdmitted = InboundCapsules.Contains(Capsule);
		const bool bMayEnter = (bAlreadyAdmitted || bStartingLock)
			? ((Local.X - Radius) < (InnerFaceX + 4.0))
			: (Local.X < (OuterFaceX - 4.0));
		if (!bMayEnter)
		{
			continue;
		}
		Allowed.Add(Capsule);
		if (!bAlreadyAdmitted)
		{
			SetInboundAccess(Capsule, true);
		}
	}

	for (const TWeakObjectPtr<UPrimitiveComponent>& Cap : InboundCapsules)
	{
		if (!Allowed.Contains(Cap))
		{
			SetInboundAccess(Cap.Get(), false);
		}
	}
	InboundCapsules = MoveTemp(Allowed);
}

void AMineCavernPortcullisGate::PlayGateAudio(bool bOpening)
{
	(void)bOpening;
	if (GetNetMode() == NM_DedicatedServer || !GetWorld() || !GetWorld()->IsGameWorld())
	{
		return;
	}
	if (GateMotionAudio)
	{
		if (!GateMotionAudio->Sound)
		{
			if (USoundWave* TownGateSfx = Cast<USoundWave>(StaticLoadObject(USoundWave::StaticClass(), nullptr, DungeonSpawnAudio::TownIronGateAssetPath())))
			{
				GateMotionAudio->SetSound(TownGateSfx);
			}
		}
		if (GateMotionAudio->Sound)
		{
			// Match Town AHighVillageGate (UVillageGateMotionAudio): play S_VillageIronGate cleanly on both open & close, replacing any active stroke.
			if (GateMotionAudio->IsPlaying())
			{
				GateMotionAudio->Stop();
			}
			GateMotionAudio->Play();
		}
	}
}

void AMineCavernPortcullisGate::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (bNetLocked && bNetEntryOnly)
	{
		UpdateInboundAccess(false);
		const bool bInboundNow = WantsInboundOpening();
		if (bInboundNow != bLastInboundOpening)
		{
			bLastInboundOpening = bInboundNow;
			PlayGateAudio(bInboundNow);
		}
	}
	else
	{
		bLastInboundOpening = false;
	}

	// An Entry-Only locked gate temporarily lifts its visible grille while an outside teammate walks in!
	const float DesiredAlpha = WantsInboundOpening() ? 1.0f : NetTargetOpen;
	const float PrevAlpha = CurrentOpenAlpha;
	CurrentOpenAlpha = FMath::FInterpConstantTo(CurrentOpenAlpha, DesiredAlpha, DeltaSeconds, 1.0f / TravelSeconds);

	if (!FMath::IsNearlyEqual(PrevAlpha, CurrentOpenAlpha, 1e-4f))
	{
		ApplyLeafTransforms(CurrentOpenAlpha);
		RefreshBarrierAndIndicator();
	}

	const bool bSettled = FMath::IsNearlyEqual(CurrentOpenAlpha, DesiredAlpha, 1e-4f);
	if (bSettled && !(bNetLocked && bNetEntryOnly))
	{
		SetActorTickEnabled(false);
	}
}
