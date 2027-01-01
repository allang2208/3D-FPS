#include "MineCavernBoleteCluster.h"
#include "../Audio/ColdSteelSpatialAudio.h"

#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"

namespace MineCavernMushroomDetail
{
	struct FVariantSpec
	{
		const TCHAR* MeshPath;
		float CapRadiusCm;
		float StemProbeRadiusCm;
		bool bIsBaby;
		bool bCastShadow;
	};

	struct FSpeciesPoolEntry
	{
		EMineCavernMushroomSpecies Species;
		float Weight;
	};

	// Weighted random pool shared across all cavern water-room forageable spawn spots.
	// Add new cavern mushroom species here + in GetSpeciesProfile() to expand the random pool automatically.
	static const FSpeciesPoolEntry RandomPool[] = {
		{ EMineCavernMushroomSpecies::Bolete,      1.0f }, // 牛肝菌 (50%)
		{ EMineCavernMushroomSpecies::WhiteButton, 1.0f }, // 双孢菇 (50%)
	};

	// 8 intact upright secondary-developed Quixel Megascans Bolete Mushroom variants (pdvcB + qdzrT)
	// (each has Z=0 groundline collar + closed -5.2 cm subterranean mycelium root skirt).
	static const FVariantSpec BoleteVariants[8] = {
		// V01..V05 (pdvcB pack)
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V01.SM_BoleteMushroom_V01"), 10.3f, 5.5f, false, true  }, // Hero tall porcini
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V02.SM_BoleteMushroom_V02"),  8.2f, 5.0f, false, true  }, // Mid-tall
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V03.SM_BoleteMushroom_V03"),  8.1f, 4.8f, false, true  }, // Squat plump
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V04.SM_BoleteMushroom_V04"),  3.8f, 3.4f, true,  false }, // Baby sprout A
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V05.SM_BoleteMushroom_V05"),  3.4f, 3.2f, true,  false }, // Baby sprout B
		// V06..V08 (qdzrT pack)
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V06.SM_BoleteMushroom_V06"), 12.1f, 5.5f, false, true  }, // Broad mature dome A
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V07.SM_BoleteMushroom_V07"), 11.6f, 5.5f, false, true  }, // Broad mature dome B
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/BoleteMushrooms/Meshes/SM_BoleteMushroom_V08.SM_BoleteMushroom_V08"), 10.8f, 5.2f, false, true  }, // Mid-broad
	};
	static const int32 BoleteHeroPool[] = { 0, 1, 5, 6 };
	static const int32 BoleteMidPool[]  = { 1, 2, 5, 6, 7, 0 };
	static const int32 BoleteBabyPool[] = { 3, 4 };

	// 6 intact upright secondary-developed Quixel Megascans White Button Mushroom variants (pdww2)
	// (each has Z=0 groundline collar + closed -5.2 cm subterranean mycelium root skirt).
	static const FVariantSpec WhiteButtonVariants[6] = {
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms/Meshes/SM_WhiteButtonMushroom_V01.SM_WhiteButtonMushroom_V01"), 8.6f, 4.2f, false, true  }, // Hero broad mature
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms/Meshes/SM_WhiteButtonMushroom_V02.SM_WhiteButtonMushroom_V02"), 6.9f, 3.8f, false, true  }, // Hero tall open
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms/Meshes/SM_WhiteButtonMushroom_V03.SM_WhiteButtonMushroom_V03"), 7.8f, 4.5f, false, true  }, // Mid stout fleshy
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms/Meshes/SM_WhiteButtonMushroom_V04.SM_WhiteButtonMushroom_V04"), 5.6f, 3.8f, false, true  }, // Classic domed button
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms/Meshes/SM_WhiteButtonMushroom_V05.SM_WhiteButtonMushroom_V05"), 3.4f, 3.0f, true,  false }, // Snowy closed tall baby
		{ TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Forageables/WhiteButtonMushrooms/Meshes/SM_WhiteButtonMushroom_V06.SM_WhiteButtonMushroom_V06"), 3.6f, 3.2f, true,  false }, // Plump baby button
	};
	static const int32 WhiteButtonHeroPool[] = { 0, 1, 2, 3 };
	static const int32 WhiteButtonMidPool[]  = { 1, 2, 3, 0, 3 };
	static const int32 WhiteButtonBabyPool[] = { 4, 5 };

	struct FSpeciesProfile
	{
		const TCHAR* SpeciesCode;
		const TCHAR* ItemId;
		const TCHAR* DisplayName;
		const TCHAR* ClusterTitle;
		const TCHAR* HarvestActionText;
		const TCHAR* GridSizeLabel;
		const TCHAR* GridSizeDesc;
		const FVariantSpec* Variants;
		int32 VariantCount;
		const int32* HeroPool;
		int32 HeroPoolCount;
		const int32* MidPool;
		int32 MidPoolCount;
		const int32* BabyPool;
		int32 BabyPoolCount;
		float BabyMinRadiusCm;
		float BabyMaxRadiusCm;
		float MatureMinRadiusCm;
		float MatureMaxRadiusCm;
		int32 SeedSalt;
	};

	static const FSpeciesProfile& GetSpeciesProfile(EMineCavernMushroomSpecies Species)
	{
		static const FSpeciesProfile BoleteProfile = {
			TEXT("bolete"),
			TEXT("bolete_mushroom"),
			TEXT("牛肝菌"),
			TEXT("野生牛肝菌簇"),
			TEXT("采集牛肝菌"),
			TEXT("1×2"),
			TEXT("默认竖直 1×2"),
			BoleteVariants,
			UE_ARRAY_COUNT(BoleteVariants),
			BoleteHeroPool,
			UE_ARRAY_COUNT(BoleteHeroPool),
			BoleteMidPool,
			UE_ARRAY_COUNT(BoleteMidPool),
			BoleteBabyPool,
			UE_ARRAY_COUNT(BoleteBabyPool),
			12.5f, 27.5f,
			16.5f, 35.5f,
			0x5B01E7E
		};

		static const FSpeciesProfile WhiteButtonProfile = {
			TEXT("white_button"),
			TEXT("white_button_mushroom"),
			TEXT("双孢菇"),
			TEXT("野生双孢菇簇"),
			TEXT("采集双孢菇"),
			TEXT("1×1"),
			TEXT("占 1×1 格"),
			WhiteButtonVariants,
			UE_ARRAY_COUNT(WhiteButtonVariants),
			WhiteButtonHeroPool,
			UE_ARRAY_COUNT(WhiteButtonHeroPool),
			WhiteButtonMidPool,
			UE_ARRAY_COUNT(WhiteButtonMidPool),
			WhiteButtonBabyPool,
			UE_ARRAY_COUNT(WhiteButtonBabyPool),
			9.5f, 22.5f,
			13.0f, 28.5f,
			0x2B770A3
		};

		switch (Species)
		{
		case EMineCavernMushroomSpecies::WhiteButton:
			return WhiteButtonProfile;
		case EMineCavernMushroomSpecies::Bolete:
		default:
			return BoleteProfile;
		}
	}

	static UStaticMesh* LoadVariantMesh(EMineCavernMushroomSpecies Species, int32 VariantIdx)
	{
		const FSpeciesProfile& Profile = GetSpeciesProfile(Species);
		if (VariantIdx < 0 || VariantIdx >= Profile.VariantCount)
		{
			return nullptr;
		}
		static TMap<FString, TWeakObjectPtr<UStaticMesh>> MeshCache;
		const FString PathStr(Profile.Variants[VariantIdx].MeshPath);
		if (const TWeakObjectPtr<UStaticMesh>* Found = MeshCache.Find(PathStr))
		{
			if (UStaticMesh* Existing = Found->Get())
			{
				return Existing;
			}
		}
		UStaticMesh* Loaded = Cast<UStaticMesh>(FSoftObjectPath(PathStr).TryLoad());
		MeshCache.Add(PathStr, Loaded);
		return Loaded;
	}
}

EMineCavernMushroomSpecies AMineCavernBoleteCluster::RollRandomSpecies(FRandomStream& Rng)
{
	float TotalWeight = 0.f;
	for (const MineCavernMushroomDetail::FSpeciesPoolEntry& Entry : MineCavernMushroomDetail::RandomPool)
	{
		TotalWeight += FMath::Max(0.f, Entry.Weight);
	}
	if (TotalWeight <= KINDA_SMALL_NUMBER)
	{
		return EMineCavernMushroomSpecies::Bolete;
	}
	float Pick = Rng.FRandRange(0.f, TotalWeight);
	for (const MineCavernMushroomDetail::FSpeciesPoolEntry& Entry : MineCavernMushroomDetail::RandomPool)
	{
		const float W = FMath::Max(0.f, Entry.Weight);
		if (Pick <= W)
		{
			return Entry.Species;
		}
		Pick -= W;
	}
	return MineCavernMushroomDetail::RandomPool[UE_ARRAY_COUNT(MineCavernMushroomDetail::RandomPool) - 1].Species;
}

AMineCavernBoleteCluster::AMineCavernBoleteCluster()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	bAlwaysRelevant = false;
	SetNetCullDistanceSquared(FMath::Square(9500.f));
	SetNetUpdateFrequency(4.f);
	SetMinNetUpdateFrequency(0.5f);
	SetReplicateMovement(false);

	ClusterRoot = CreateDefaultSubobject<USceneComponent>(TEXT("ClusterRoot"));
	SetRootComponent(ClusterRoot);
	ClusterRoot->SetMobility(EComponentMobility::Static);

	InteractTrigger = CreateDefaultSubobject<USphereComponent>(TEXT("InteractTrigger"));
	InteractTrigger->SetupAttachment(ClusterRoot);
	InteractTrigger->SetRelativeLocation(FVector(0.f, 0.f, 14.f));
	InteractTrigger->InitSphereRadius(46.f);
	InteractTrigger->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractTrigger->SetCollisionObjectType(ECC_WorldDynamic);
	InteractTrigger->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractTrigger->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractTrigger->SetGenerateOverlapEvents(false);
	InteractTrigger->SetCanEverAffectNavigation(false);
	InteractTrigger->SetHiddenInGame(true);
	InteractTrigger->SetVisibility(false);
	// Never apply focus outline to the invisible interaction sphere; only visible mushroom meshes glow green.
	InteractTrigger->ComponentTags.Add(TEXT("Warehouse.SkipOutline"));
}

void AMineCavernBoleteCluster::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMineCavernBoleteCluster, RoomCode);
	DOREPLIFETIME(AMineCavernBoleteCluster, ClusterSeed);
	DOREPLIFETIME(AMineCavernBoleteCluster, Species);
	DOREPLIFETIME(AMineCavernBoleteCluster, MushroomCount);
	DOREPLIFETIME(AMineCavernBoleteCluster, YieldCount);
	DOREPLIFETIME(AMineCavernBoleteCluster, bHarvested);
}

FName AMineCavernBoleteCluster::GetSpeciesCode() const
{
	return FName(MineCavernMushroomDetail::GetSpeciesProfile(Species).SpeciesCode);
}

FName AMineCavernBoleteCluster::GetHarvestItemId() const
{
	return FName(MineCavernMushroomDetail::GetSpeciesProfile(Species).ItemId);
}

FString AMineCavernBoleteCluster::GetDisplayName() const
{
	return FString(MineCavernMushroomDetail::GetSpeciesProfile(Species).DisplayName);
}

FString AMineCavernBoleteCluster::GetClusterTitle() const
{
	return FString(MineCavernMushroomDetail::GetSpeciesProfile(Species).ClusterTitle);
}

FString AMineCavernBoleteCluster::GetHarvestActionText() const
{
	return FString(MineCavernMushroomDetail::GetSpeciesProfile(Species).HarvestActionText);
}

FString AMineCavernBoleteCluster::GetHarvestActionMeta() const
{
	const auto& P = MineCavernMushroomDetail::GetSpeciesProfile(Species);
	return FString::Printf(TEXT("%s ×%d · %s"), P.DisplayName, GetYieldCount(), P.GridSizeLabel);
}

FString AMineCavernBoleteCluster::GetGridSizeDesc() const
{
	return FString(MineCavernMushroomDetail::GetSpeciesProfile(Species).GridSizeDesc);
}

void AMineCavernBoleteCluster::BeginPlay()
{
	Super::BeginPlay();
	if (ClusterSeed != 0 && (!bBuilt || BuiltSeed != ClusterSeed || BuiltSpecies != Species))
	{
		BuildCluster();
	}
	else if (bBuilt && !bFloorSnapped)
	{
		SnapAllMushroomsToFloor();
	}
	ApplyHarvestedState();
}

void AMineCavernBoleteCluster::ConfigureCluster(
	FName InRoomCode,
	int32 InClusterSeed,
	uint8 InMushroomCount,
	uint8 InYieldCount,
	const FString& InAnchorKind,
	const FVector& InAnchorWorldPos,
	float InNearestWaterDistCm,
	bool bInEditorPreview,
	EMineCavernMushroomSpecies InSpecies)
{
	RoomCode = InRoomCode;
	ClusterSeed = (InClusterSeed != 0) ? InClusterSeed : 1337;
	Species = InSpecies;
	// Strictly multi-mushroom cluster (NEVER single mushroom), yielding exactly 1 item per harvest
	MushroomCount = static_cast<uint8>(FMath::Clamp<int32>(InMushroomCount, 4, 7));
	YieldCount = 1;
	AnchorKind = InAnchorKind;
	AnchorWorldPos = InAnchorWorldPos;
	NearestWaterDistCm = InNearestWaterDistCm;
	bEditorPreviewMode = bInEditorPreview;
	bHarvested = false;

	BuildCluster();
	ApplyHarvestedState();
}

void AMineCavernBoleteCluster::OnRep_ClusterConfig()
{
	if (ClusterSeed != 0 && (!bBuilt || BuiltSeed != ClusterSeed || BuiltSpecies != Species))
	{
		BuildCluster();
	}
	ApplyHarvestedState();
}

void AMineCavernBoleteCluster::OnRep_Harvested()
{
	ApplyHarvestedState();
}

void AMineCavernBoleteCluster::RebuildFloorSnapIfNeeded()
{
	if (ClusterSeed != 0 && (!bBuilt || BuiltSeed != ClusterSeed || BuiltSpecies != Species))
	{
		BuildCluster();
		ApplyHarvestedState();
		return;
	}
	if (bBuilt && !bFloorSnapped)
	{
		SnapAllMushroomsToFloor();
	}
	ApplyHarvestedState();
}

void AMineCavernBoleteCluster::MarkHarvestedOnAuthority()
{
	if (!HasAuthority() || bHarvested)
	{
		return;
	}
	bHarvested = true;
	ApplyHarvestedState();
	ForceNetUpdate();
}

void AMineCavernBoleteCluster::PlayHarvestCue(const APlayerController* PC, const FVector& WorldLoc)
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
		ColdSteelSpatialAudio::PlayAtLocation(World, Cue, WorldLoc, EColdSteelAudioTier::IntimateFoley, 0.72f, FMath::FRandRange(0.94f, 1.08f));
	}
}

void AMineCavernBoleteCluster::BuildCluster()
{
	for (TObjectPtr<UStaticMeshComponent>& Comp : MushroomMeshes)
	{
		if (IsValid(Comp))
		{
			Comp->DestroyComponent();
		}
	}
	MushroomMeshes.Reset();
	Mushrooms.Reset();
	bBuilt = false;
	bFloorSnapped = false;

	const auto& Profile = MineCavernMushroomDetail::GetSpeciesProfile(Species);
	const int32 TargetCount = FMath::Clamp<int32>(MushroomCount, 4, 7);
	FRandomStream Rng(ClusterSeed ^ Profile.SeedSalt);
	const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer);

	// 1. Deterministically author a multi-tier natural clump (NEVER single mushroom):
	//    Slot 0 = Hero mature center; Slots 1..N-1 = mix of mature, mid, and 1-2 baby sprouts
	//    arranged with golden-angle spiral + organic non-overlapping cap clearance.
	const int32 NumBabies = (TargetCount >= 6) ? 2 : 1;
	const float BaseAngleRad = Rng.FRandRange(0.f, UE_TWO_PI);
	constexpr float GoldenAngleRad = 2.39996323f;

	for (int32 i = 0; i < TargetCount; ++i)
	{
		FSpawnedMushroom Spec;
		const bool bSlotIsBaby = (i >= TargetCount - NumBabies);

		if (i == 0)
		{
			Spec.VariantIndex = Profile.HeroPool[Rng.RandRange(0, Profile.HeroPoolCount - 1)];
			Spec.UniformScale = Rng.FRandRange(0.95f, 1.14f);
		}
		else if (bSlotIsBaby)
		{
			Spec.VariantIndex = Profile.BabyPool[Rng.RandRange(0, Profile.BabyPoolCount - 1)];
			Spec.UniformScale = Rng.FRandRange(0.90f, 1.18f);
		}
		else
		{
			Spec.VariantIndex = Profile.MidPool[Rng.RandRange(0, Profile.MidPoolCount - 1)];
			// Encourage visual diversity so adjacent mature caps don't all share the exact same scan
			if (i == 1 && Spec.VariantIndex == Mushrooms[0].VariantIndex && Profile.MidPoolCount > 1)
			{
				for (int32 k = 0; k < Profile.MidPoolCount; ++k)
				{
					const int32 Alt = Profile.MidPool[(k + Rng.RandRange(0, Profile.MidPoolCount - 1)) % Profile.MidPoolCount];
					if (Alt != Mushrooms[0].VariantIndex && !Profile.Variants[Alt].bIsBaby)
					{
						Spec.VariantIndex = Alt;
						break;
					}
				}
			}
			Spec.UniformScale = Rng.FRandRange(0.84f, 1.08f);
		}

		const MineCavernMushroomDetail::FVariantSpec& VSpec = Profile.Variants[Spec.VariantIndex];
		Spec.CapRadiusCm = VSpec.CapRadiusCm * Spec.UniformScale;
		Spec.StemProbeRadiusCm = VSpec.StemProbeRadiusCm * Spec.UniformScale;
		Spec.bIsBaby = VSpec.bIsBaby;
		Spec.YawDeg = Rng.FRandRange(0.f, 360.f);

		if (i == 0)
		{
			const float TinyR = Rng.FRandRange(0.f, 3.2f);
			const float TinyA = Rng.FRandRange(0.f, UE_TWO_PI);
			Spec.LocalOffsetXY = FVector2D(FMath::Cos(TinyA) * TinyR, FMath::Sin(TinyA) * TinyR);
			Spec.OutwardSplayDeg = Rng.FRandRange(1.5f, 4.5f);
		}
		else
		{
			FVector2D BestPos = FVector2D::ZeroVector;
			bool bPlaced = false;
			const float MinR = Spec.bIsBaby ? Profile.BabyMinRadiusCm : Profile.MatureMinRadiusCm;
			const float MaxR = Spec.bIsBaby ? Profile.BabyMaxRadiusCm : Profile.MatureMaxRadiusCm;
			for (int32 Attempt = 0; Attempt < 18; ++Attempt)
			{
				const float Ang = BaseAngleRad + static_cast<float>(i) * GoldenAngleRad + Rng.FRandRange(-0.42f, 0.42f);
				const float Radius = FMath::Lerp(MinR, MaxR, FMath::Clamp((static_cast<float>(i) / static_cast<float>(TargetCount)) * 0.65f + Rng.FRandRange(0.f, 0.45f), 0.f, 1.f));
				const FVector2D Cand(FMath::Cos(Ang) * Radius, FMath::Sin(Ang) * Radius);

				bool bClear = true;
				for (const FSpawnedMushroom& Prev : Mushrooms)
				{
					const float MinSep = FMath::Max(6.5f, 0.62f * (Spec.CapRadiusCm + Prev.CapRadiusCm));
					if (FVector2D::Distance(Cand, Prev.LocalOffsetXY) < MinSep)
					{
						bClear = false;
						break;
					}
				}
				if (bClear)
				{
					BestPos = Cand;
					bPlaced = true;
					break;
				}
			}
			if (!bPlaced)
			{
				const float FallbackAng = BaseAngleRad + static_cast<float>(i) * GoldenAngleRad;
				const float FallbackR = 0.5f * (MinR + MaxR);
				BestPos = FVector2D(FMath::Cos(FallbackAng) * FallbackR, FMath::Sin(FallbackAng) * FallbackR);
			}
			Spec.LocalOffsetXY = BestPos;
			Spec.OutwardSplayDeg = Spec.bIsBaby ? Rng.FRandRange(6.f, 13.f) : Rng.FRandRange(4.f, 10.f);
		}

		Mushrooms.Add(Spec);
	}

	// Size interaction trigger tightly around actual cluster spread
	float MaxSpreadCm = 22.f;
	for (const FSpawnedMushroom& M : Mushrooms)
	{
		MaxSpreadCm = FMath::Max(MaxSpreadCm, M.LocalOffsetXY.Size() + M.CapRadiusCm);
	}
	if (InteractTrigger)
	{
		InteractTrigger->SetSphereRadius(FMath::Clamp(MaxSpreadCm + 12.f, 36.f, 64.f));
	}

	// 2. Spawn visual StaticMeshComponents (skipped on Dedicated Server or late-joined already-harvested clusters)
	if (!bIsDedicatedServer && (!bHarvested || bEditorPreviewMode))
	{
		const EComponentMobility::Type MeshMobility = EComponentMobility::Movable;
		for (int32 i = 0; i < Mushrooms.Num(); ++i)
		{
			const FSpawnedMushroom& Spec = Mushrooms[i];
			UStaticMesh* Mesh = MineCavernMushroomDetail::LoadVariantMesh(Species, Spec.VariantIndex);
			if (!Mesh)
			{
				continue;
			}

			UStaticMeshComponent* SMC = NewObject<UStaticMeshComponent>(
				this,
				*FString::Printf(TEXT("MushroomMesh_%s_%02d"), Profile.SpeciesCode, i),
				RF_Transient);
			AddInstanceComponent(SMC);
			SMC->SetupAttachment(ClusterRoot);
			SMC->SetStaticMesh(Mesh);
			SMC->SetMobility(MeshMobility);

			// QueryOnly on Visibility so aiming directly at any mushroom triggers native green outline;
			// Pawn ignores mushrooms so walking/fighting never catches on small fungi.
			SMC->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			SMC->SetCollisionObjectType(ECC_WorldDynamic);
			SMC->SetCollisionResponseToAllChannels(ECR_Ignore);
			SMC->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
			SMC->SetGenerateOverlapEvents(false);
			SMC->SetCanEverAffectNavigation(false);

			// Performance hygiene: low-poly LODs, no RT/DF/decals, cull outside cavern room range
			const MineCavernMushroomDetail::FVariantSpec& VSpec = Profile.Variants[Spec.VariantIndex];
			SMC->SetCastShadow(VSpec.bCastShadow);
			SMC->SetVisibleInRayTracing(false);
			SMC->bAffectDistanceFieldLighting = false;
			SMC->bReceivesDecals = false;
			SMC->LDMaxDrawDistance = 4200.f;
			SMC->SetCachedMaxDrawDistance(4200.f);

			SMC->SetRelativeLocation(FVector(Spec.LocalOffsetXY.X, Spec.LocalOffsetXY.Y, -2.0f));
			SMC->SetRelativeRotation(FRotator(0.f, Spec.YawDeg, 0.f));
			SMC->SetRelativeScale3D(FVector(Spec.UniformScale));
			SMC->RegisterComponent();

			MushroomMeshes.Add(SMC);
		}
	}

	BuiltSeed = ClusterSeed;
	BuiltSpecies = Species;
	bBuilt = true;
	SnapAllMushroomsToFloor();
}

void AMineCavernBoleteCluster::SnapAllMushroomsToFloor()
{
	UWorld* World = GetWorld();
	if (!World || Mushrooms.IsEmpty())
	{
		return;
	}

	const FVector RootWorld = GetActorLocation();
	FCollisionQueryParams Query(SCENE_QUERY_STAT(MineCavernMushroomFloorSnap), true);
	Query.AddIgnoredActor(this);
	for (TActorIterator<APawn> It(World); It; ++It)
	{
		if (const APawn* P = *It)
		{
			Query.AddIgnoredActor(P);
		}
	}

	int32 SnappedCount = 0;
	for (int32 i = 0; i < Mushrooms.Num(); ++i)
	{
		FSpawnedMushroom& Spec = Mushrooms[i];
		const FVector StemWorldXY(RootWorld.X + Spec.LocalOffsetXY.X, RootWorld.Y + Spec.LocalOffsetXY.Y, RootWorld.Z);

		// Tree-style 5-point perimeter floor trace: Center + 4 cardinal points around the stem collar
		FHitResult CenterHit;
		const bool bCenterOk = World->LineTraceSingleByChannel(
			CenterHit,
			StemWorldXY + FVector(0.f, 0.f, 75.f),
			StemWorldXY - FVector(0.f, 0.f, 115.f),
			ECC_Visibility,
			Query);

		if (!bCenterOk)
		{
			continue;
		}

		double LowZ = CenterHit.ImpactPoint.Z;
		double HighZ = CenterHit.ImpactPoint.Z;
		FVector AvgNormal = CenterHit.ImpactNormal;
		int32 NormalSamples = 1;

		const float ProbeR = FMath::Clamp(Spec.StemProbeRadiusCm, 2.8f, 6.5f);
		const FVector2D Offsets[4] = {
			FVector2D(ProbeR, 0.f),
			FVector2D(-ProbeR, 0.f),
			FVector2D(0.f, ProbeR),
			FVector2D(0.f, -ProbeR),
		};

		for (const FVector2D& Off : Offsets)
		{
			FHitResult EdgeHit;
			const FVector EdgeXY(StemWorldXY.X + Off.X, StemWorldXY.Y + Off.Y, StemWorldXY.Z);
			if (World->LineTraceSingleByChannel(
				EdgeHit,
				EdgeXY + FVector(0.f, 0.f, 75.f),
				EdgeXY - FVector(0.f, 0.f, 115.f),
				ECC_Visibility,
				Query))
			{
				// Reject vertical boulder-side hits far above the floor center so stems never climb walls
				if (EdgeHit.ImpactPoint.Z <= CenterHit.ImpactPoint.Z + 24.0
					&& EdgeHit.ImpactPoint.Z >= CenterHit.ImpactPoint.Z - 32.0)
				{
					LowZ = FMath::Min(LowZ, EdgeHit.ImpactPoint.Z);
					HighZ = FMath::Max(HighZ, EdgeHit.ImpactPoint.Z);
					if (EdgeHit.ImpactNormal.Z > 0.55f)
					{
						AvgNormal += EdgeHit.ImpactNormal;
						++NormalSamples;
					}
				}
			}
		}

		AvgNormal = (NormalSamples > 0) ? AvgNormal.GetSafeNormal() : FVector::UpVector;
		if (AvgNormal.Z < 0.72f)
		{
			AvgNormal = FVector::UpVector;
		}

		// Embed the Z=0 groundline collar below LowZ (every mesh carries a closed -5.2 cm subterranean root skirt!)
		const float ReliefCm = static_cast<float>(FMath::Max(0.0, HighZ - LowZ));
		const float BurialCm = FMath::Clamp(1.9f + 0.38f * ReliefCm, 1.9f, 3.4f);
		const double CollarWorldZ = LowZ - static_cast<double>(BurialCm);

		Spec.bGroundSnapped = true;
		Spec.MeasuredReliefCm = ReliefCm;
		Spec.MeasuredBurialCm = BurialCm;
		Spec.MeasuredStemGapCm = static_cast<float>(FMath::Max(0.0, CollarWorldZ - LowZ));
		++SnappedCount;

		if (MushroomMeshes.IsValidIndex(i) && IsValid(MushroomMeshes[i]))
		{
			const FQuat SurfaceTiltFull = FQuat::FindBetweenNormals(FVector::UpVector, AvgNormal);
			FVector TiltAxis = FVector::UpVector;
			float TiltAngleRad = 0.f;
			SurfaceTiltFull.ToAxisAndAngle(TiltAxis, TiltAngleRad);
			const FQuat DampedSurfaceTilt(TiltAxis, FMath::Min(TiltAngleRad, FMath::DegreesToRadians(11.f)));

			FQuat OutwardSplay = FQuat::Identity;
			if (Spec.LocalOffsetXY.SizeSquared() > 1.f && Spec.OutwardSplayDeg > 0.1f)
			{
				const FVector RadialDir(Spec.LocalOffsetXY.X, Spec.LocalOffsetXY.Y, 0.f);
				const FVector SplayAxis = FVector::CrossProduct(FVector::UpVector, RadialDir.GetSafeNormal()).GetSafeNormal();
				if (!SplayAxis.IsNearlyZero())
				{
					OutwardSplay = FQuat(SplayAxis, FMath::DegreesToRadians(Spec.OutwardSplayDeg));
				}
			}

			const FQuat YawQ(FVector::UpVector, FMath::DegreesToRadians(Spec.YawDeg));
			const FQuat FinalRot = DampedSurfaceTilt * OutwardSplay * YawQ;

			MushroomMeshes[i]->SetWorldLocationAndRotation(
				FVector(StemWorldXY.X, StemWorldXY.Y, CollarWorldZ),
				FinalRot);
		}
	}

	if (SnappedCount == Mushrooms.Num())
	{
		bFloorSnapped = true;
	}
}

void AMineCavernBoleteCluster::ApplyHarvestedState()
{
	const bool bVisible = !bHarvested;
	if (InteractTrigger)
	{
		InteractTrigger->SetCollisionEnabled(bVisible ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}
	for (TObjectPtr<UStaticMeshComponent>& SMC : MushroomMeshes)
	{
		if (!IsValid(SMC))
		{
			continue;
		}
		SMC->SetHiddenInGame(!bVisible);
		SMC->SetVisibility(bVisible, true);
		SMC->SetCollisionEnabled(bVisible ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
		if (!bVisible)
		{
			SMC->SetOverlayMaterial(nullptr);
		}
	}
}

FString AMineCavernBoleteCluster::GetClusterAuditJson() const
{
	const auto& Profile = MineCavernMushroomDetail::GetSpeciesProfile(Species);
	const FVector Loc = GetActorLocation();
	float MaxStemGapCm = 0.f;
	float MinBurialCm = 999.f;
	float MaxReliefCm = 0.f;
	int32 SnappedCount = 0;
	TSet<int32> DistinctVariants;
	FString VariantsStr;

	for (int32 i = 0; i < Mushrooms.Num(); ++i)
	{
		const FSpawnedMushroom& M = Mushrooms[i];
		MaxStemGapCm = FMath::Max(MaxStemGapCm, M.MeasuredStemGapCm);
		if (M.bGroundSnapped)
		{
			MinBurialCm = FMath::Min(MinBurialCm, M.MeasuredBurialCm);
			MaxReliefCm = FMath::Max(MaxReliefCm, M.MeasuredReliefCm);
			++SnappedCount;
		}
		DistinctVariants.Add(M.VariantIndex);
		if (i > 0) { VariantsStr += TEXT(","); }
		VariantsStr += FString::FromInt(M.VariantIndex + 1);
	}
	if (SnappedCount == 0)
	{
		MinBurialCm = 0.f;
	}

	const float AnchorDistCm = AnchorWorldPos.IsNearlyZero()
		? -1.f
		: static_cast<float>(FVector::Dist2D(Loc, AnchorWorldPos));

	return FString::Printf(
		TEXT("{\"room\":\"%s\",\"species\":\"%s\",\"item_id\":\"%s\",\"anchor\":\"%s\",\"anchor_dist_cm\":%.1f,\"water_dist_cm\":%.1f,"
		     "\"mushroom_count\":%d,\"distinct_variants\":%d,\"variants\":[%s],\"yield\":%d,"
		     "\"snapped\":%d,\"max_stem_gap_cm\":%.2f,\"min_burial_cm\":%.2f,\"max_relief_cm\":%.2f,"
		     "\"pos\":[%.1f,%.1f,%.1f]}"),
		*RoomCode.ToString(),
		Profile.SpeciesCode,
		Profile.ItemId,
		*AnchorKind,
		AnchorDistCm,
		NearestWaterDistCm,
		Mushrooms.Num(),
		DistinctVariants.Num(),
		*VariantsStr,
		GetYieldCount(),
		SnappedCount,
		MaxStemGapCm,
		MinBurialCm,
		MaxReliefCm,
		Loc.X, Loc.Y, Loc.Z);
}
