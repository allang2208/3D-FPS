#include "HedgeMazeSpringIris.h"
#include "../Audio/ColdSteelSpatialAudio.h"

#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace HedgeMazeSpringIrisDetail
{
	struct FStalkSpec
	{
		const TCHAR* MeshPath;
		FVector RootOffsetCm;
		FVector BlossomLocalCm;
		float BlossomMinZCm;
		float BlossomMaxZCm;
	};

	// Exact 8 white flag iris stalks extracted from HM39_T3_SunkenSpring.blend (UE = (+X*100, -Y*100, +Z*100))
	static const FStalkSpec StalkTable[AHedgeMazeSpringIris::TotalStalkVariants] = {
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_01.SM_HM_T3_SpringIris_01"),
			FVector(-386.54,  212.18, 0.0),
			FVector(  -6.60,    0.66, 30.40),
			23.58f, 37.22f
		},
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_02.SM_HM_T3_SpringIris_02"),
			FVector(-375.98,  199.26, 0.0),
			FVector(  -0.66,   -6.60, 29.10),
			22.28f, 35.92f
		},
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_03.SM_HM_T3_SpringIris_03"),
			FVector(-373.62,  222.74, 0.0),
			FVector(   0.66,    6.60, 38.47),
			31.65f, 45.29f
		},
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_04.SM_HM_T3_SpringIris_04"),
			FVector(-365.02, -301.80, 0.0),
			FVector(   6.60,   -0.66,  0.31),
			-6.51f,  7.13f
		},
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_05.SM_HM_T3_SpringIris_05"),
			FVector(-363.06,  209.82, 0.0),
			FVector(   6.60,   -0.66, 42.68),
			35.87f, 49.50f
		},
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_06.SM_HM_T3_SpringIris_06"),
			FVector( -52.25,  373.62, 0.0),
			FVector(   6.60,   -0.66, -1.56),
			-8.38f,  5.26f
		},
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_07.SM_HM_T3_SpringIris_07"),
			FVector( 271.72, -372.07, 0.0),
			FVector(  -6.60,    0.66, 18.15),
			11.33f, 24.97f
		},
		{
			TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Meshes/SM_HM_T3_SpringIris_08.SM_HM_T3_SpringIris_08"),
			FVector( 290.28, -373.93, 0.0),
			FVector(   6.60,   -0.66, 23.95),
			17.13f, 30.76f
		},
	};

	static const FStalkSpec& GetSpec(uint8 Index)
	{
		return StalkTable[FMath::Clamp<int32>(Index, 0, AHedgeMazeSpringIris::TotalStalkVariants - 1)];
	}

	static UStaticMesh* LoadStalkMesh(uint8 Index)
	{
		static TWeakObjectPtr<UStaticMesh> MeshCache[AHedgeMazeSpringIris::TotalStalkVariants];
		const int32 Clamped = FMath::Clamp<int32>(Index, 0, AHedgeMazeSpringIris::TotalStalkVariants - 1);
		if (UStaticMesh* Existing = MeshCache[Clamped].Get())
		{
			return Existing;
		}
		UStaticMesh* Loaded = Cast<UStaticMesh>(FSoftObjectPath(StalkTable[Clamped].MeshPath).TryLoad());
		MeshCache[Clamped] = Loaded;
		return Loaded;
	}

	static UMaterialInterface* LoadSpringStalkMaterial()
	{
		static TWeakObjectPtr<UMaterialInterface> IrisMatCache;
		if (UMaterialInterface* Existing = IrisMatCache.Get())
		{
			return Existing;
		}
		UMaterialInterface* Loaded = Cast<UMaterialInterface>(
			FSoftObjectPath(TEXT("/Game/Dungeons/HedgeMaze/SunkenSpringIris/Materials/M_HM_SpringIris.M_HM_SpringIris")).TryLoad());
		if (!Loaded)
		{
			Loaded = Cast<UMaterialInterface>(
				FSoftObjectPath(TEXT("/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_Tideline.M_HM_A41_Tideline")).TryLoad());
		}
		IrisMatCache = Loaded;
		return Loaded;
	}
}

FVector AHedgeMazeSpringIris::GetAuthoredRootOffsetCm(int32 InStalkIndex)
{
	return HedgeMazeSpringIrisDetail::GetSpec(static_cast<uint8>(InStalkIndex)).RootOffsetCm;
}

AHedgeMazeSpringIris::AHedgeMazeSpringIris()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	bAlwaysRelevant = false;
	SetNetCullDistanceSquared(FMath::Square(9500.f));
	SetNetUpdateFrequency(4.f);
	SetMinNetUpdateFrequency(0.5f);
	SetReplicateMovement(false);

	StalkRoot = CreateDefaultSubobject<USceneComponent>(TEXT("StalkRoot"));
	SetRootComponent(StalkRoot);
	StalkRoot->SetMobility(EComponentMobility::Static);

	InteractTrigger = CreateDefaultSubobject<UCapsuleComponent>(TEXT("InteractTrigger"));
	InteractTrigger->SetupAttachment(StalkRoot);
	InteractTrigger->InitCapsuleSize(12.5f, 34.f);
	InteractTrigger->SetRelativeLocation(FVector(0.f, 0.f, 0.f));
	InteractTrigger->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractTrigger->SetCollisionObjectType(ECC_WorldDynamic);
	InteractTrigger->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractTrigger->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractTrigger->SetGenerateOverlapEvents(false);
	InteractTrigger->SetCanEverAffectNavigation(false);
	InteractTrigger->SetHiddenInGame(true);
	InteractTrigger->SetVisibility(false);
	// Never apply focus outline to the invisible interaction capsule; only the visible iris mesh glows green.
	InteractTrigger->ComponentTags.Add(TEXT("Warehouse.SkipOutline"));
}

void AHedgeMazeSpringIris::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AHedgeMazeSpringIris, StalkIndex);
	DOREPLIFETIME(AHedgeMazeSpringIris, bHarvested);
}

void AHedgeMazeSpringIris::BeginPlay()
{
	Super::BeginPlay();
	if (!bBuilt || BuiltStalkIndex != StalkIndex)
	{
		BuildVisuals();
	}
	ApplyHarvestedState();
}

void AHedgeMazeSpringIris::ConfigureStalk(uint8 InStalkIndex, bool bInEditorPreview)
{
	StalkIndex = static_cast<uint8>(FMath::Clamp<int32>(InStalkIndex, 0, TotalStalkVariants - 1));
	bEditorPreviewMode = bInEditorPreview;
	bHarvested = false;

	BuildVisuals();
	ApplyHarvestedState();
}

void AHedgeMazeSpringIris::OnRep_IrisConfig()
{
	if (!bBuilt || BuiltStalkIndex != StalkIndex)
	{
		BuildVisuals();
	}
	ApplyHarvestedState();
}

void AHedgeMazeSpringIris::OnRep_Harvested()
{
	ApplyHarvestedState();
}

void AHedgeMazeSpringIris::MarkHarvestedOnAuthority()
{
	if (!HasAuthority() || bHarvested)
	{
		return;
	}
	bHarvested = true;
	ApplyHarvestedState();
	ForceNetUpdate();
}

void AHedgeMazeSpringIris::PlayHarvestCue(const APlayerController* PC, const FVector& WorldLoc)
{
	if (!IsValid(PC) || !PC->IsLocalController() || PC->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	UWorld* World = PC->GetWorld();
	if (!World)
	{
		return;
	}
	static bool bCueResolved = false;
	static TWeakObjectPtr<USoundBase> CachedCue;
	USoundBase* Cue = CachedCue.Get();
	if (!Cue && !bCueResolved)
	{
		bCueResolved = true;
		static const TCHAR* CandidateCuePaths[] = {
			TEXT("/Game/FreeGameSoundsVol1/SFX/Gather_Strip_Bark/Gather_Strip_Bark_01.Gather_Strip_Bark_01"),
			TEXT("/Game/Audio/GamedevUI20261002/S_Button_Click.S_Button_Click"),
		};
		for (const TCHAR* Path : CandidateCuePaths)
		{
			if (USoundBase* Loaded = Cast<USoundBase>(FSoftObjectPath(Path).TryLoad()))
			{
				CachedCue = Loaded;
				Cue = Loaded;
				break;
			}
		}
	}
	if (Cue)
	{
		ColdSteelSpatialAudio::PlayAtLocation(World, Cue, WorldLoc, EColdSteelAudioTier::IntimateFoley, 0.70f, FMath::FRandRange(1.02f, 1.16f));
	}
}

void AHedgeMazeSpringIris::BuildVisuals()
{
	const auto& Spec = HedgeMazeSpringIrisDetail::GetSpec(StalkIndex);

	// Position slender interaction capsule along the above-water stalk & blossom so neighboring stalks
	// in the 4-stalk SW clump remain individually aimable without overlapping triggers.
	if (IsValid(InteractTrigger))
	{
		const float BottomZ = -34.f;
		const float TopZ = Spec.BlossomMaxZCm + 10.f;
		const float HalfH = FMath::Max(18.f, (TopZ - BottomZ) * 0.5f);
		const float MidZ = (BottomZ + TopZ) * 0.5f;
		InteractTrigger->SetCapsuleSize(12.5f, HalfH, true);
		InteractTrigger->SetRelativeLocation(FVector(Spec.BlossomLocalCm.X * 0.65, Spec.BlossomLocalCm.Y * 0.65, MidZ));
	}

	const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer)
		|| IsRunningDedicatedServer()
		|| (GetWorld() && GetWorld()->GetGameInstance() && GetWorld()->GetGameInstance()->IsDedicatedServerInstance());
	if (!bIsDedicatedServer)
	{
		if (IsValid(IrisMesh))
		{
			IrisMesh->DestroyComponent();
			IrisMesh = nullptr;
		}
		if (UStaticMesh* Mesh = HedgeMazeSpringIrisDetail::LoadStalkMesh(StalkIndex))
		{
			UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(this, TEXT("IrisStalkMesh"));
			Comp->SetupAttachment(StalkRoot);
			Comp->SetMobility(EComponentMobility::Static);
			Comp->SetStaticMesh(Mesh);
			if (UMaterialInterface* Mat = HedgeMazeSpringIrisDetail::LoadSpringStalkMaterial())
			{
				Comp->SetMaterial(0, Mat);
			}
			Comp->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			Comp->SetCollisionObjectType(ECC_WorldDynamic);
			Comp->SetCollisionResponseToAllChannels(ECR_Ignore);
			Comp->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
			Comp->SetGenerateOverlapEvents(false);
			Comp->SetCanEverAffectNavigation(false);
			Comp->SetCastShadow(true);
			Comp->SetVisibleInRayTracing(false);
			Comp->bAffectDistanceFieldLighting = false;
			Comp->bReceivesDecals = false;
			Comp->SetCullDistance(5800.f);
			Comp->RegisterComponent();
			IrisMesh = Comp;
		}
	}

	BuiltStalkIndex = StalkIndex;
	bBuilt = true;
}

void AHedgeMazeSpringIris::ApplyHarvestedState()
{
	const bool bVisible = !bHarvested;
	if (IsValid(InteractTrigger))
	{
		InteractTrigger->SetCollisionEnabled(bVisible ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}
	if (IsValid(IrisMesh))
	{
		IrisMesh->SetVisibility(bVisible, true);
		IrisMesh->SetHiddenInGame(!bVisible, true);
		IrisMesh->SetCollisionEnabled(bVisible ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}
}
