#include "HedgeMazeDungeonGenerator.h"
#include "HedgeBriarCourt.h"
#include "HedgeConfluenceSilk.h"
#include "HedgeThornBell.h"
#include "HedgeWhisperStele.h"
#include "../Water/ClearwaterSamples.h"
#include "../Water/ClearwaterRain.h"
#include "../Water/GardenWeather.h"
#include "../Water/WaterLocalView.h"
#include "HedgeMazeGardenArt.h"
#include "HedgeWhisperOvergrowth.h"
#include "HedgeMazeLeafLitter.h"
#include "HedgeMazeNursery.h"
#include "HedgeMazeUnderstory.h"
#include "HedgeMazeProgressionSubsystem.h"
#include "../FPSWeatherManager.h"
#include "../WorldGeneration/VillageInteriorLighting.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "DungeonRandomEventNode.h"
#include "../Building/ColdSteelFountain.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"

#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/Crc.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

DEFINE_LOG_CATEGORY_STATIC(LogHedgeMazeGen, Log, All);

namespace HedgeMazeGrade
{
	static const FName Tag(TEXT("HM.Maze.LocalGrade"));

	static UPostProcessComponent* Find(AActor* Owner)
	{
		if (!Owner) return nullptr;
		TInlineComponentArray<UPostProcessComponent*> Components(Owner);
		for (auto* Item : Components)
			if (IsValid(Item) && Item->ComponentHasTag(Tag)) return Item;
		return nullptr;
	}

	static void Add(AActor* Owner, USceneComponent* Root, const FBox& MazeBounds)
	{
		// One bounded grade for the full layout. The blend starts outside the
		// playable area, so crossing a portal never modulates the approved look.
		if (!MazeBounds.IsValid) return;
		constexpr float Feather = 180.f;
		auto* Box = NewObject<UBoxComponent>(Owner);
		Box->SetupAttachment(Root);
		Box->SetMobility(EComponentMobility::Movable);
		Box->SetWorldLocation(MazeBounds.GetCenter());
		Box->InitBoxExtent(MazeBounds.GetExtent());
		Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetGenerateOverlapEvents(false);
		Box->SetCanEverAffectNavigation(false);
		Box->SetHiddenInGame(true);
		Box->RegisterComponent();
		auto* Grade = NewObject<UPostProcessComponent>(Owner);
		Grade->SetupAttachment(Box);
		Grade->ComponentTags.Add(Tag);
		Grade->bUnbound = false;
		Grade->BlendWeight = 1.f;
		Grade->BlendRadius = Feather;
		Grade->Priority = 11.f;
		auto& PP = Grade->Settings;
		PP.bOverride_ColorSaturation = true;
		PP.ColorSaturation = FVector4(1.01,1.015,.985,1.115);
		PP.bOverride_ColorContrast = true;
		PP.ColorContrast = FVector4(1.,1.,1.,1.092);
		PP.bOverride_ColorGain = true;
		PP.ColorGain = FVector4(1.027,1.017,1.,1.034);
		PP.bOverride_ColorGammaShadows = true;
		PP.ColorGammaShadows = FVector4(1.,1.012,1.017,1.022);
		PP.bOverride_ColorGainHighlights = true;
		PP.ColorGainHighlights = FVector4(1.042,1.014,.979,1.);
		Grade->RegisterComponent();
	}
}

namespace HedgeCourtLight
{
	// Match the town's softened lamps without bringing the shop's indoor exposure volume outside.
	static TAutoConsoleVariable<int32> CVarCourtLight(
		TEXT("fps.HedgeMaze.CourtLighting"), 1,
		TEXT("Courtyard lamps: 1 = daylight-aware pools, 0 = original fixed lighting."));

	struct FLook
	{
		FColor Tint;
		float Intensity;
		float Radius;
		float Falloff;
	};
	struct FProfile
	{
		FName Tag;
		FLook Original;
		FLook Local;
		float Source;
		float SoftSource;
		float Specular;
		float NoonScale;
		float OriginalScatter = 0.f;
	};
	using FIndoor = UVillageInteriorLighting;
	const FProfile Lantern{TEXT("HM.Court.Lantern"),
		{{116,224,212},7.6f,940.f,5.2f}, {{159,214,209},5.15f,815.f,FIndoor::InteriorFalloffExponent},
		FIndoor::InteriorSourceRadiusCm,FIndoor::InteriorSoftSourceRadiusCm,FIndoor::InteriorSpecularScale,.72f,.25f};
	const FProfile Bounce{TEXT("HM.Court.Bounce"),
		{{98,192,184},1.75f,640.f,5.6f}, {{183,193,205},.86f,435.f,5.5f}, 42.f,66.f,.055f,.57f};
	const FProfile Votives{TEXT("HM.Court.Votives"),
		{{255,163,82},2.8f,94.f,3.6f}, {{255,187,116},2.65f,151.f,6.5f}, 6.f,11.f,.15f,.72f};
	const FProfile Brazier{TEXT("HM.Court.Brazier"),
		{{255,168,92},5.6f,840.f,6.8f}, {{255,191,127},4.45f,757.f,6.8f}, 19.f,34.f,.18f,.76f};
	const FProfile Urn{TEXT("HM.Court.Urn"),
		{{255,168,92},4.6f,780.f,6.8f}, {{255,193,132},4.35f,754.f,6.8f}, 18.f,33.f,.18f,.76f};

	static float Daylight(float Hour)
	{
		if (Hour < 0.f) return .5f;
		return FMath::SmoothStep(6.1f,8.1f,Hour) * (1.f - FMath::SmoothStep(16.f,17.95f,Hour));
	}

	static void Apply(UPointLightComponent& Light, const FProfile& Profile, float Day, bool bInitial)
	{
		const bool bTuned = CVarCourtLight.GetValueOnGameThread() != 0;
		const FLook& Look = bTuned ? Profile.Local : Profile.Original;
		// Each pair has two distinct ranges. Only reconfigure the source on creation or a profile switch.
		const bool bSetup = bInitial || !FMath::IsNearlyEqual(Light.AttenuationRadius, Look.Radius);
		if (bSetup)
		{
			Light.SetLightFalloffExponent(Look.Falloff);
			Light.SetAttenuationRadius(Look.Radius);
			Light.SetLightColor(FLinearColor::FromSRGBColor(Look.Tint));
			Light.SetSourceRadius(bTuned ? Profile.Source : 0.f);
			Light.SetSoftSourceRadius(bTuned ? Profile.SoftSource : 0.f);
			Light.SetSpecularScale(bTuned ? Profile.Specular : 1.f);
			Light.SetVolumetricScatteringIntensity(bTuned ? 0.f : Profile.OriginalScatter);
		}
		const float Intensity = Look.Intensity * (bTuned ? FMath::Lerp(1.f,Profile.NoonScale,Day) : 1.f);
		if (bSetup || !FMath::IsNearlyEqual(Light.Intensity, Intensity, .001f))
		{
			Light.SetInverseExposureBlend(bTuned ? FMath::Lerp(.78f,.56f,Day) : 0.f);
			Light.SetIntensity(Intensity);
		}
	}

	static void Bind(UPointLightComponent& Light, const FProfile& Profile, float Hour)
	{
		Light.ComponentTags.AddUnique(Profile.Tag);
		Apply(Light, Profile, Daylight(Hour), true);
	}

	static void Update(UPointLightComponent& Light, float Day)
	{
		if (Light.ComponentTags.IsEmpty()) return;
		for (const FProfile* Profile : {&Lantern, &Bounce, &Votives, &Brazier, &Urn})
		{
			if (Light.ComponentHasTag(Profile->Tag))
			{
				Apply(Light, *Profile, Day, false);
				return;
			}
		}
	}
}

AHedgeMazeDungeonGenerator::AHedgeMazeDungeonGenerator()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.25f;
	bReplicates = true;
	bAlwaysRelevant = true;

	GeneratorRoot = CreateDefaultSubobject<USceneComponent>(TEXT("GeneratorRoot"));
	GeneratorRoot->SetMobility(EComponentMobility::Static);
	SetRootComponent(GeneratorRoot);
}

void AHedgeMazeDungeonGenerator::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AHedgeMazeDungeonGenerator, NetworkSeed);
	DOREPLIFETIME(AHedgeMazeDungeonGenerator, RepLockedEncounterRooms);
}

void AHedgeMazeDungeonGenerator::SyncReplicatedLockedRooms()
{
	if (!HasAuthority())
	{
		return;
	}
	TArray<FName> Sorted = LockedEncounterRooms.Array();
	Sorted.Sort(FNameLexicalLess());
	if (RepLockedEncounterRooms != Sorted)
	{
		RepLockedEncounterRooms = MoveTemp(Sorted);
		ForceNetUpdate();
	}
}

void AHedgeMazeDungeonGenerator::BeginPlay()
{
	Super::BeginPlay();

	if (GetNetMode() == NM_DedicatedServer) SetActorTickEnabled(false);
	if (GetNetMode() != NM_DedicatedServer)
	{
		GardenLightParameters = LoadObject<UMaterialParameterCollection>(nullptr,
			TEXT("/Game/Dungeons/HedgeMaze/PlanA30/MPC_HM_GardenLight.MPC_HM_GardenLight"));
		LastGardenHour = -1.f;
		NextGardenWeatherSearch = 0.;
		UpdateGardenHour();
	}

	if (HasAuthority())
	{
		if (NetworkSeed == 0)
		{
#if WITH_EDITOR
			if (FParse::Param(FCommandLine::Get(),TEXT("CWReview"))) NetworkSeed=73109;
			else
#endif
			if (bRandomizeOnEntry)
			{
				const int32 Rolled = FMath::RandRange(10001, 9999999);
				NetworkSeed = Rolled;
			}
			else
			{
				NetworkSeed = (PreviewSeed != 0) ? PreviewSeed : 73109;
			}
		}
		if (GeneratedSeed != NetworkSeed || !bLayoutReady)
		{
			GenerateWithSeed(NetworkSeed);
		}
		ForceNetUpdate();
	}
	else if (NetworkSeed != 0 && (GeneratedSeed != NetworkSeed || !bLayoutReady))
	{
		GenerateWithSeed(NetworkSeed);
	}
}

void AHedgeMazeDungeonGenerator::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UHedgeMazeProgressionSubsystem* ProgSub = UHedgeMazeProgressionSubsystem::Get(GetWorld()))
	{
		ProgSub->UnbindGenerator(this);
	}
	ClearGenerated();
	Super::EndPlay(Reason);
}

void AHedgeMazeDungeonGenerator::OnRep_NetworkSeed()
{
	// Initial replication can precede BeginPlay. Its client branch consumes the
	// seed after components and level services are ready.
	if (HasActorBegunPlay() && NetworkSeed != 0 && (GeneratedSeed != NetworkSeed || !bLayoutReady))
	{
		GenerateWithSeed(NetworkSeed);
	}
}

void AHedgeMazeDungeonGenerator::UpdateGardenHour()
{
	UWorld* World = GetWorld();
	if (!World || !GardenLightParameters) return;
	if (!GardenWeather.IsValid())
	{
		if (World->GetTimeSeconds() < NextGardenWeatherSearch) return;
		NextGardenWeatherSearch = World->GetTimeSeconds() + 2.;
		for (TActorIterator<AFPSWeatherManager> It(World); It; ++It)
		{
			GardenWeather = *It;
			break;
		}
	}
	if (const AFPSWeatherManager* Weather = GardenWeather.Get())
	{
		const float Hour = FMath::Clamp(Weather->NormalizedDayTime, 0.f, 1.f) * 24.f;
		if (FMath::IsNearlyEqual(LastGardenHour, Hour, .002f)) return;
		if (auto* Params = World->GetParameterCollectionInstance(GardenLightParameters))
		{
			static const FName GardenHourName(TEXT("HM_GardenHour"));
			Params->SetScalarParameterValue(GardenHourName, Hour);
			LastGardenHour = Hour;
		}
	}
}

void AHedgeMazeDungeonGenerator::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (GetNetMode() == NM_DedicatedServer) return;
	UpdateGardenHour();
	if (ManagedSconceLights.IsEmpty() && ManagedFireVfx.IsEmpty() && ManagedFlameVolumes.IsEmpty())
	{
		return;
	}
	LightHibernationAccum += DeltaTime;
	if (LightHibernationAccum >= 0.25f)
	{
		LightHibernationAccum = 0.0f;
		UpdateClientLightHibernation();
	}
}

void AHedgeMazeDungeonGenerator::UpdateClientLightHibernation()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	FVector ViewerLoc = DockWorldOrigin;
	APlayerController* LocalPC = nullptr;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* Candidate = It->Get(); Candidate && Candidate->IsLocalController())
		{
			LocalPC = Candidate;
			break;
		}
	}
	if (LocalPC)
	{
		if (APawn* P = LocalPC->GetPawn())
		{
			ViewerLoc = P->GetActorLocation();
		}
		else if (LocalPC->PlayerCameraManager)
		{
			ViewerLoc = LocalPC->PlayerCameraManager->GetCameraLocation();
		}
	}

	// Keep hibernation slightly beyond MaxDrawDistance (4800 cm, FadeRange 800 cm) so lights fade smoothly with zero pop.
	constexpr double ActiveRadiusSq = 5100.0 * 5100.0;
	const float CourtDay = HedgeCourtLight::Daylight(LastGardenHour);
	for (UPointLightComponent* Light : ManagedSconceLights)
	{
		if (!IsValid(Light))
		{
			continue;
		}
		const double DistSq = FVector::DistSquared(ViewerLoc, Light->GetComponentLocation());
		const bool bShouldBeVisible = (DistSq <= ActiveRadiusSq);
		if (bShouldBeVisible)
		{
			HedgeCourtLight::Update(*Light, CourtDay);
		}
		if (Light->IsVisible() != bShouldBeVisible)
		{
			Light->SetVisibility(bShouldBeVisible);
		}
	}

	constexpr double FireActiveRadiusSq = 4400.0 * 4400.0;
	for (UNiagaraComponent* FireComp : ManagedFireVfx)
	{
		if (!IsValid(FireComp))
		{
			continue;
		}
		const double DistSq = FVector::DistSquared(ViewerLoc, FireComp->GetComponentLocation());
		const bool bShouldBeVisible = (DistSq <= FireActiveRadiusSq);
		if (FireComp->IsVisible() != bShouldBeVisible)
		{
			FireComp->SetVisibility(bShouldBeVisible);
			FireComp->SetPaused(!bShouldBeVisible);
		}
	}

	for (UStaticMeshComponent* FlameVol : ManagedFlameVolumes)
	{
		if (!IsValid(FlameVol))
		{
			continue;
		}
		const double DistSq = FVector::DistSquared(ViewerLoc, FlameVol->GetComponentLocation());
		const bool bShouldBeVisible = (DistSq <= FireActiveRadiusSq);
		if (FlameVol->IsVisible() != bShouldBeVisible)
		{
			FlameVol->SetVisibility(bShouldBeVisible);
		}
	}
}

FVector AHedgeMazeDungeonGenerator::GridPointToWorld(double GX, double GY, double Z) const
{
	return DockWorldOrigin + FVector(GX * GridUnitCm, GY * GridUnitCm, Z);
}

FVector AHedgeMazeDungeonGenerator::GridCellCenterWorld(int32 GX, int32 GY, double Z) const
{
	return DockWorldOrigin + FVector((double(GX) + 0.5) * GridUnitCm, (double(GY) + 0.5) * GridUnitCm, Z);
}

bool AHedgeMazeDungeonGenerator::EnsureCatalogLoaded()
{
	if (bCatalogLoaded)
	{
		return true;
	}

	CatalogTransitionSizes.Reset();
	CatalogThemes.Reset();
	CatalogMeshPaths.Reset();
	CatalogLeafLitter.Reset();
	CatalogMaterialPaths.Reset();

	const FString FullPath = FPaths::Combine(FPaths::ProjectContentDir(), CatalogRelativePath);
	FString JsonStr;
	if (FFileHelper::LoadFileToString(JsonStr, *FullPath))
	{
		TSharedPtr<FJsonObject> RootObj;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
		if (FJsonSerializer::Deserialize(Reader, RootObj) && RootObj.IsValid())
		{
			const TArray<TSharedPtr<FJsonValue>>* SizesArr = nullptr;
			if (RootObj->TryGetArrayField(TEXT("transition_room_sizes_cells"), SizesArr))
			{
				for (const TSharedPtr<FJsonValue>& Val : *SizesArr)
				{
					const TArray<TSharedPtr<FJsonValue>>* Pair = nullptr;
					if (Val.IsValid() && Val->TryGetArray(Pair) && Pair->Num() >= 2)
					{
						const int32 W = FMath::Max(4, FMath::RoundToInt((*Pair)[0]->AsNumber()));
						const int32 H = FMath::Max(4, FMath::RoundToInt((*Pair)[1]->AsNumber()));
						CatalogTransitionSizes.Add(FIntPoint(W, H));
					}
				}
			}

			const TArray<TSharedPtr<FJsonValue>>* ThemesArr = nullptr;
			if (RootObj->TryGetArrayField(TEXT("theme_rooms"), ThemesArr))
			{
				int32 ThemeOrdinal = 0;
				for (const TSharedPtr<FJsonValue>& Val : *ThemesArr)
				{
					const TSharedPtr<FJsonObject>* Obj = nullptr;
					if (Val.IsValid() && Val->TryGetObject(Obj) && Obj->IsValid())
					{
						ThemeOrdinal++;
						FThemeSpec Spec;
						(*Obj)->TryGetStringField(TEXT("code"), Spec.Code);
						if (Spec.Code.IsEmpty())
						{
							Spec.Code = FString::Printf(TEXT("T%d"), ThemeOrdinal);
						}
						(*Obj)->TryGetStringField(TEXT("id"), Spec.Id);
						(*Obj)->TryGetStringField(TEXT("display_name"), Spec.DisplayName);
						(*Obj)->TryGetStringField(TEXT("centerpiece"), Spec.Centerpiece);
						const TArray<TSharedPtr<FJsonValue>>* CellArr = nullptr;
						if ((*Obj)->TryGetArrayField(TEXT("cells"), CellArr) && CellArr->Num() >= 2)
						{
							Spec.Cells.X = FMath::Max(6, FMath::RoundToInt((*CellArr)[0]->AsNumber()));
							Spec.Cells.Y = FMath::Max(6, FMath::RoundToInt((*CellArr)[1]->AsNumber()));
						}
						CatalogThemes.Add(MoveTemp(Spec));
					}
				}
			}

			const TSharedPtr<FJsonObject>* Leaves = nullptr;
			if (RootObj->TryGetObjectField(TEXT("leaf_litter"), Leaves))
			{
				CatalogLeafLitter = *Leaves;
			}
			const TSharedPtr<FJsonObject>* MeshesObj = nullptr;
			if (RootObj->TryGetObjectField(TEXT("meshes"), MeshesObj) && MeshesObj->IsValid())
			{
				for (const auto& Pair : (*MeshesObj)->Values)
				{
					FString PathStr;
					if (Pair.Value.IsValid() && Pair.Value->TryGetString(PathStr))
					{
						CatalogMeshPaths.Add(FString(Pair.Key.ToView()), PathStr);
					}
				}
			}

			const TSharedPtr<FJsonObject>* MatsObj = nullptr;
			if (RootObj->TryGetObjectField(TEXT("materials"), MatsObj) && MatsObj->IsValid())
			{
				for (const auto& Pair : (*MatsObj)->Values)
				{
					FString PathStr;
					if (Pair.Value.IsValid() && Pair.Value->TryGetString(PathStr))
					{
						CatalogMaterialPaths.Add(FString(Pair.Key.ToView()), PathStr);
					}
				}
			}
		}
	}

	// Safe built-in defaults if catalog is absent or partial (guarantees solver never fails!)
	if (CatalogTransitionSizes.IsEmpty())
	{
		CatalogTransitionSizes = {
			FIntPoint(4, 4), FIntPoint(5, 4), FIntPoint(4, 5),
			FIntPoint(5, 5), FIntPoint(6, 4), FIntPoint(6, 5), FIntPoint(6, 6)
		};
	}
	// The authored themes are roster identities, not branch or table-row numbers.
	// Repair a partial/duplicate roster before shuffling, without spending any RNG draws.
	const FThemeSpec BuiltIns[] = {
		{ TEXT("T1"), TEXT("HM_Theme_Ossuary"),        TEXT("月光骸骨庭院"), FIntPoint(8, 6), TEXT("ossuary_pavilion") },
		{ TEXT("T2"), TEXT("HM_Theme_BriarCloister"),  TEXT("哭泣荆棘回廊"), FIntPoint(10, 8), TEXT("briar_cloister") },
		{ TEXT("T3"), TEXT("HM_Theme_SunkenFountain"), TEXT("沉陷圣泉迷苑"), FIntPoint(8, 8), TEXT("font") },
		{ TEXT("T4"), TEXT("HM_Theme_ThornBell"),      TEXT("棘钟石碑广场"), FIntPoint(10, 8), TEXT("monument_pair") },
		{ TEXT("T5"), TEXT("HM_Theme_WhisperGarden"),  TEXT("低语界碑花园"), FIntPoint(8, 8), TEXT("stele_ring") },
		{ TEXT("T6"), TEXT("HM_Theme_ObsidianSundial"),TEXT("黑曜日晷中庭"), FIntPoint(8, 8), TEXT("sundial_hero") },
		{ TEXT("T7"), TEXT("HM_Theme_BrokenWingCourt"),TEXT("断翼鸦庭"), FIntPoint(8, 8), TEXT("broken_wing") },
		{ TEXT("T8"), TEXT("HM_Theme_CanopyRest"),     TEXT("沉眠之庭"), FIntPoint(10, 8), TEXT("canopy_rest") },
	};
	const TArray<FThemeSpec> Configured = MoveTemp(CatalogThemes);
	for (const FThemeSpec& BuiltIn : BuiltIns)
	{
		const FThemeSpec* Entry = Configured.FindByPredicate([&](const FThemeSpec& Item)
		{
			return Item.Id.Equals(BuiltIn.Id, ESearchCase::IgnoreCase)
				|| (Item.Id.IsEmpty() && Item.Code.Equals(BuiltIn.Code, ESearchCase::IgnoreCase));
		});
		FThemeSpec Spec = BuiltIn;
		if (Entry)
		{
			if (!Entry->DisplayName.IsEmpty()) Spec.DisplayName = Entry->DisplayName;
			Spec.Cells = FIntPoint(FMath::Max(Entry->Cells.X, BuiltIn.Cells.X), FMath::Max(Entry->Cells.Y, BuiltIn.Cells.Y));
			if (!Entry->Centerpiece.IsEmpty() && Entry->Centerpiece != TEXT("obelisk"))
				Spec.Centerpiece = Entry->Centerpiece;
		}
		// Older catalogs only named the temporary obelisk and two urns.
		if (Spec.Id == TEXT("HM_Theme_BriarCloister")) Spec.Centerpiece = TEXT("briar_cloister");
		if (Spec.Id == TEXT("HM_Theme_ObsidianSundial")) Spec.Centerpiece = TEXT("sundial_hero");
		CatalogThemes.Add(MoveTemp(Spec));
	}
	// Leave the pool open for additional authored themes, once per identity and code.
	for (const FThemeSpec& Extra : Configured)
	{
		if (Extra.Id.IsEmpty() || Extra.Code.IsEmpty()) continue;
		if (!CatalogThemes.ContainsByPredicate([&](const FThemeSpec& Item)
		{
			return Item.Code.Equals(Extra.Code, ESearchCase::IgnoreCase)
				|| Item.Id.Equals(Extra.Id, ESearchCase::IgnoreCase);
		}))
		{
			CatalogThemes.Add(Extra);
		}
	}

	bCatalogLoaded = true;
	return true;
}

bool AHedgeMazeDungeonGenerator::SolveLayout(int32 Seed, FSolvedLayout& OutLayout) const
{
	OutLayout = FSolvedLayout();
	OutLayout.Seed = Seed;

	FRandomStream Rng(Seed != 0 ? Seed : 73109);

	auto AddAdjacency = [&](int32 A, int32 B)
	{
		if (OutLayout.Rooms.IsValidIndex(A) && OutLayout.Rooms.IsValidIndex(B) && A != B)
		{
			OutLayout.Rooms[A].AdjacentNodeIds.AddUnique(B);
			OutLayout.Rooms[B].AdjacentNodeIds.AddUnique(A);
		}
	};

	auto RegisterRoom = [&](
		const FString& Code,
		const FString& DisplayName,
		const FString& InRole,
		const FString& BranchTag,
		const FString& Centerpiece,
		int32 LaneIdx,
		int32 SegOrder,
		const FGridRect& Rect,
		bool bBuiltByGen) -> int32
	{
		const int32 Id = OutLayout.Rooms.Num();
		FMazeRoom R;
		R.NodeId = Id;
		R.Code = Code;
		R.DisplayName = DisplayName;
		R.Role = InRole;
		R.BranchTag = BranchTag;
		R.Centerpiece = Centerpiece;
		R.LaneIndex = LaneIdx;
		R.SegOrder = SegOrder;
		R.Rect = Rect;
		R.bBuiltByGenerator = bBuiltByGen;
		OutLayout.Rooms.Add(MoveTemp(R));

		if (bBuiltByGen)
		{
			for (int32 gx = Rect.X0; gx < Rect.X1; ++gx)
			{
				for (int32 gy = Rect.Y0; gy < Rect.Y1; ++gy)
				{
					const FIntPoint Key(gx, gy);
					if (OutLayout.CellOwner.Contains(Key))
					{
						OutLayout.OverlapCount++;
					}
					OutLayout.CellOwner.Add(Key, Id);
				}
			}
		}
		return Id;
	};

	const int32 EnforcedMinGap = FMath::Max(3, MinCorridorCells);
	const int32 TargetMaxStraightGap = FMath::Clamp(MaxStraightCorridorCells, EnforcedMinGap, 6);

	// Helper: carve a mandatory 2-cell-wide orthogonal polyline corridor between RoomA & RoomB.
	// Enforces strict >= EnforcedMinGap linear cells (never 0/1/2-cell room-to-room stubs!).
	auto CarveCorridor2Wide = [&](
		int32 FromId,
		int32 ToId,
		const TArray<FIntPoint>& StampPath,
		const FVector& PortalAPos, const FVector2D& PortalANorm,
		const FVector& PortalBPos, const FVector2D& PortalBNorm,
		bool bCrossRoute,
		bool bShortcutGate,
		bool bDryRunCheckOnly) -> bool
	{
		TArray<FIntPoint> NewCells;
		TSet<FIntPoint> Seen;

		auto CollectStamp = [&](int32 sx, int32 sy)
		{
			for (int32 dx = 0; dx < 2; ++dx)
			{
				for (int32 dy = 0; dy < 2; ++dy)
				{
					const FIntPoint C(sx + dx, sy + dy);
					if (!Seen.Contains(C))
					{
						Seen.Add(C);
						NewCells.Add(C);
					}
				}
			}
		};

		if (StampPath.Num() < 2)
		{
			return false;
		}

		for (int32 i = 0; i + 1 < StampPath.Num(); ++i)
		{
			const FIntPoint A = StampPath[i];
			const FIntPoint B = StampPath[i + 1];
			if (A.X != B.X && A.Y != B.Y)
			{
				return false; // must be orthogonal
			}
			const int32 StepX = (B.X > A.X) ? 1 : ((B.X < A.X) ? -1 : 0);
			const int32 StepY = (B.Y > A.Y) ? 1 : ((B.Y < A.Y) ? -1 : 0);
			FIntPoint Cur = A;
			CollectStamp(Cur.X, Cur.Y);
			while (Cur != B)
			{
				Cur.X += StepX;
				Cur.Y += StepY;
				CollectStamp(Cur.X, Cur.Y);
			}
		}

		// Filter out cells already belonging to FromId or ToId (stamps start right on boundary!),
		// and verify ZERO collision with any OTHER room or existing corridor!
		TArray<FIntPoint> CorridorCells;
		for (const FIntPoint& C : NewCells)
		{
			if (const int32* ExistingOwner = OutLayout.CellOwner.Find(C))
			{
				if (*ExistingOwner == FromId || *ExistingOwner == ToId)
				{
					continue;
				}
				return false; // overlaps another room or corridor!
			}
			// Keep >= 1 empty cell buffer from unrelated rooms/corridors so walls never merge unintentionally
			for (int32 nx = -1; nx <= 1; ++nx)
			{
				for (int32 ny = -1; ny <= 1; ++ny)
				{
					if (nx == 0 && ny == 0) continue;
					const FIntPoint Nb(C.X + nx, C.Y + ny);
					if (const int32* NbOwner = OutLayout.CellOwner.Find(Nb))
					{
						if (*NbOwner != FromId && *NbOwner != ToId)
						{
							return false;
						}
					}
				}
			}
			CorridorCells.Add(C);
		}

		// Mandatory corridor length gate: 2-wide corridor MUST have at least EnforcedMinGap * 2 floor cells!
		if (CorridorCells.Num() < EnforcedMinGap * 2)
		{
			return false;
		}
		if (bDryRunCheckOnly)
		{
			return true;
		}

		const int32 CorrId = OutLayout.Corridors.Num();
		const int32 CorrOwnerTag = -(CorrId + 2);
		FMazeCorridor Corr;
		Corr.CorridorId = CorrId;
		Corr.FromNodeId = FromId;
		Corr.ToNodeId = ToId;
		Corr.bCrossRoute = bCrossRoute;
		Corr.bShortcutGate = bShortcutGate;
		Corr.LengthCells = CorridorCells.Num() / 2;
		Corr.Cells = CorridorCells;

		for (const FIntPoint& C : CorridorCells)
		{
			OutLayout.CellOwner.Add(C, CorrOwnerTag);
			const FVector WMin = GridPointToWorld(C.X, C.Y, -60.0);
			const FVector WMax = GridPointToWorld(C.X + 1, C.Y + 1, 420.0);
			Corr.SegmentBoxes.Add(FBox(WMin, WMax));
		}

		// Build crisp centerline points for Cold Steel Dungeon Map & War Fog rendering
		Corr.CenterlinePoints.Add(PortalAPos);
		for (const FIntPoint& S : StampPath)
		{
			Corr.CenterlinePoints.Add(GridPointToWorld(double(S.X) + 1.0, double(S.Y) + 1.0, 0.0));
		}
		Corr.CenterlinePoints.Add(PortalBPos);
		OutLayout.Corridors.Add(MoveTemp(Corr));

		FMazePortal PA;
		PA.RoomNodeId = FromId;
		PA.OtherRoomNodeId = ToId;
		PA.CorridorId = CorrId;
		PA.WorldCenter = PortalAPos;
		PA.OutwardNormal = PortalANorm;
		PA.bIsRoomEntry = false;
		PA.bCrossRoute = bCrossRoute;
		PA.bShortcutGate = bShortcutGate;
		OutLayout.Portals.Add(PA);

		FMazePortal PB;
		PB.RoomNodeId = ToId;
		PB.OtherRoomNodeId = FromId;
		PB.CorridorId = CorrId;
		PB.WorldCenter = PortalBPos;
		PB.OutwardNormal = PortalBNorm;
		PB.bIsRoomEntry = true;
		PB.bCrossRoute = bCrossRoute;
		PB.bShortcutGate = bShortcutGate;
		OutLayout.Portals.Add(PB);

		AddAdjacency(FromId, ToId);
		return true;
	};

	// =========================================================================
	// 1) REGISTER EXISTING ENTRY SPINE (Camp00 + Warmup Transition Room HM_Warmup)
	// =========================================================================
	const int32 CampId = RegisterRoom(TEXT("HM_Camp00"), TEXT("树篱迷宫营地"), TEXT("camp"), TEXT("Entry"), TEXT("shrine"), -1, -2, FGridRect{-18, -4, -10, 4}, false);
	const int32 T1Id   = RegisterRoom(TEXT("HM_Warmup"), TEXT("迷宫初入回廊"), TEXT("small_transition"), TEXT("Entry"), TEXT("cloister"), -1, -1, FGridRect{-8, -2, -2, 2}, false);
	AddAdjacency(CampId, T1Id);

	// =========================================================================
	// 2) PLACE DIVERGENCE HUB (Hub_Split, 8x8 = 25.6 x 25.6 m) DOCKED AT X=4660, Y=0
	// =========================================================================
	const int32 HubSplitId = RegisterRoom(TEXT("HM_HubSplit"), TEXT("三路分流庭院"), TEXT("divergence_hub"), TEXT("Entry"), TEXT("font"), -1, 0, FGridRect{0, -4, 8, 4}, true);
	AddAdjacency(T1Id, HubSplitId);

	// Entry threshold portal on Hub_Split West face (gx=0, gy in {-1,0} -> aligns with T1 North Exit Stub!)
	{
		FMazePortal DockPortal;
		DockPortal.RoomNodeId = HubSplitId;
		DockPortal.CorridorId = -1;
		DockPortal.WorldCenter = GridPointToWorld(0.0, 0.0, 0.0);
		DockPortal.OutwardNormal = FVector2D(-1.0, 0.0);
		OutLayout.Portals.Add(DockPortal);
	}

	// =========================================================================
	// 3) DRAW 6 DISTINCT ROOMS FROM THE SHUFFLED THEME POOL -> ASSIGN 2 UNIQUE THEMES TO EACH OF 3 LANES
	// =========================================================================
	TArray<int32> ThemeOrder;
	for (int32 i = 0; i < CatalogThemes.Num(); ++i)
	{
		ThemeOrder.Add(i);
	}
	for (int32 i = ThemeOrder.Num() - 1; i > 0; --i)
	{
		const int32 j = Rng.RandRange(0, i);
		ThemeOrder.Swap(i, j);
	}

	// Compact non-overlapping Y-bands (strictly >= 3 empty cells = >= 9.6 m between adjacent lanes,
	// even when two 8x8 Theme Rooms sit across from each other -> crisp 3..6 cell cross-route corridors!):
	//   Lane 0 (Left):   gy center = -11  (band [-16 .. -7])
	//   Lane 1 (Center): gy center =   0  (band [ -4 .. +4])
	//   Lane 2 (Right):  gy center = +11  (band [ +7 .. +16])
	static constexpr int32 LaneCenters[3] = { -11, 0, 11 };
	const auto UsesAxialApproach = [](const FString& ThemeId)
	{
		return ThemeId == TEXT("HM_Theme_BriarCloister") || ThemeId == TEXT("HM_Theme_ThornBell")
			|| ThemeId == TEXT("HM_Theme_WhisperGarden") || ThemeId == TEXT("HM_Theme_BrokenWingCourt")
			|| ThemeId == TEXT("HM_Theme_CanopyRest");
	};
	static constexpr int32 LaneMinY[3]    = { -16, -4,  7 };
	static constexpr int32 LaneMaxY[3]    = {  -7,  4, 16 };
	const TCHAR* LaneNames[3]             = { TEXT("Left"), TEXT("Center"), TEXT("Right") };
	const TCHAR* LaneCnPrefix[3]          = { TEXT("左路"), TEXT("中路"), TEXT("右路") };

	// Pre-plan all 3 lanes' rooms & dimensions FIRST so we can auto-balance forward gaps
	// (strictly >= 3 cells = 9.6 m everywhere, compact 3..4 cells intra-lane, zero long empty tails into Hub_Conv!).
	struct FPlannedRoomSlot
	{
		bool bIsTheme = false;
		int32 ThemeIdx = -1;
		int32 SegOrder = 0;
		int32 W = 4;
		int32 H = 4;
		FString Code;
		FString ThemeId;
		FString Disp;
		FString RoomRole;
		FString Centerpiece;
		bool bEventAmbush = false;
		bool bCrimsonEvent = false;
	};
	TArray<FPlannedRoomSlot> LanePlans[3];
	int32 MinLaneEndX[3] = { 0, 0, 0 };
	int32 GlobalTargetEndX = 0;

	// V15 Uniform Elastic Spacing:
	// Keep all 3 lanes within <= 1 room of each other (still strictly honoring Seg1=[2..3], Seg2=[2..3], Seg3=[1..2]),
	// bias shorter lane widths slightly wider, then spread total gap budget evenly via exact Euclidean floor/ceil
	// so ALL 3 lanes terminate at EXACTLY GlobalTargetEndX (ZERO long empty tail corridors!).
	const int32 LoLaneTrans = Rng.RandRange(5, 7);
	int32 LaneTargetTrans[3] = { LoLaneTrans, LoLaneTrans, LoLaneTrans };
	int32 MaxLaneTrans = LoLaneTrans;
	for (int32 Lane = 0; Lane < 3; ++Lane)
	{
		LaneTargetTrans[Lane] = FMath::Clamp(LoLaneTrans + Rng.RandRange(0, 1), 5, 8);
		MaxLaneTrans = FMath::Max(MaxLaneTrans, LaneTargetTrans[Lane]);
	}

	int32 LaneSumW[3] = { 0, 0, 0 };
	for (int32 Lane = 0; Lane < 3; ++Lane)
	{
		int32 NSeg1 = Rng.RandRange(2, 3);
		int32 NSeg2 = Rng.RandRange(2, 3);
		int32 NSeg3 = Rng.RandRange(1, 2);
		const int32 TargetTrans = LaneTargetTrans[Lane];
		int32 SumT = NSeg1 + NSeg2 + NSeg3;
		while (SumT < TargetTrans)
		{
			if (NSeg1 < 3) { NSeg1++; SumT++; }
			else if (NSeg2 < 3) { NSeg2++; SumT++; }
			else if (NSeg3 < 2) { NSeg3++; SumT++; }
			else break;
		}
		while (SumT > TargetTrans)
		{
			if (NSeg3 > 1) { NSeg3--; SumT--; }
			else if (NSeg2 > 2) { NSeg2--; SumT--; }
			else if (NSeg1 > 2) { NSeg1--; SumT--; }
			else break;
		}

		const bool bShorterLane = (TargetTrans < MaxLaneTrans);
		auto PushTrans = [&](int32 SegOrd, int32& TransCounter, int32 SegLocalIdx, int32 SegCount)
		{
			TransCounter++;
			const FIntPoint Sz = CatalogTransitionSizes[Rng.RandRange(0, CatalogTransitionSizes.Num() - 1)];
			FPlannedRoomSlot S;
			S.bIsTheme = false;
			S.SegOrder = SegOrd;
			S.W = FMath::Max(4, Sz.X);
			// Gently widen 4-cell rooms on the 1-room-shorter lane so raw lane widths match within <= 4 cells!
			if (bShorterLane && S.W < 5)
			{
				S.W = 5;
			}
			S.H = FMath::Max(4, Sz.Y);
			S.Code = FString::Printf(TEXT("HM_%s_T%02d"), LaneNames[Lane], TransCounter);
			S.Disp = FString::Printf(TEXT("%s庭院 %d"), LaneCnPrefix[Lane], TransCounter);
			S.RoomRole = TEXT("small_transition");
			S.Centerpiece = (TransCounter % 3 == 0) ? TEXT("bench_pair") : ((TransCounter % 3 == 1) ? TEXT("stele") : TEXT("urn_quad"));
			// Deterministically designate 1 event-ambush room per segment (pre-spawns lockable portcullis gates!)
			S.bEventAmbush = (SegLocalIdx == (SegCount - 1));
			S.bCrimsonEvent = (S.bEventAmbush && SegOrd == 2); // Mid-lane ambush carries crimson event lock semantics
			LanePlans[Lane].Add(MoveTemp(S));
		};
		auto PushTheme = [&](int32 SegOrd, int32 ThemeIdx)
		{
			const FThemeSpec& TSpec = CatalogThemes[ThemeIdx];
			FPlannedRoomSlot S;
			S.bIsTheme = true;
			S.ThemeIdx = ThemeIdx;
			S.SegOrder = SegOrd;
			S.W = FMath::Max(6, TSpec.Cells.X);
			S.H = FMath::Clamp(TSpec.Cells.Y, 6, 8);
			// MineCavern-parity canonical theme code ("T1" .. "T8") independent of which branch node it rolled onto!
			S.Code = !TSpec.Code.IsEmpty() ? TSpec.Code : FString::Printf(TEXT("T%d"), ThemeIdx + 1);
			S.ThemeId = TSpec.Id;
			S.Disp = TSpec.DisplayName;
			S.RoomRole = (SegOrd == 1) ? TEXT("fixed_theme_1") : TEXT("fixed_theme_2");
			S.Centerpiece = TSpec.Centerpiece;
			S.bEventAmbush = true; // All 6 Theme rooms are full combat lock arenas!
			LanePlans[Lane].Add(MoveTemp(S));
		};

		int32 TransCounter = 0;
		for (int32 k = 0; k < NSeg1; ++k) PushTrans(0, TransCounter, k, NSeg1);
		PushTheme(1, ThemeOrder[Lane * 2 + 0]);
		for (int32 k = 0; k < NSeg2; ++k) PushTrans(2, TransCounter, k, NSeg2);
		PushTheme(3, ThemeOrder[Lane * 2 + 1]);
		for (int32 k = 0; k < NSeg3; ++k) PushTrans(4, TransCounter, k, NSeg3);

		// Include the full 10-cell bell court before balancing. The shared endpoint
		// only moves if the existing lane cannot fit it at the minimum separation.
		int32 SumW = 0;
		for (const FPlannedRoomSlot& S : LanePlans[Lane]) SumW += S.W;
		LaneSumW[Lane] = SumW;
		const int32 NumGaps = FMath::Max(0, LanePlans[Lane].Num() - 1);
		// Start strictly >= 8 + EnforcedMinGap (= 11, guaranteeing >= 3 cells = 9.6m corridor out of Hub_Split!)
		MinLaneEndX[Lane] = (8 + EnforcedMinGap) + SumW + (NumGaps * EnforcedMinGap);
		GlobalTargetEndX = FMath::Max(GlobalTargetEndX, MinLaneEndX[Lane]);
	}

	// Secondary V15 elastic balancing: if any lane would average > 4 cells per intra-lane gap to reach GlobalTargetEndX,
	// gently widen its transition rooms (capped at 6 cells = standard large transition courtyard) so ALL intra-lane
	// corridors stay strictly compact (3..4 cells = 9.6..12.8 m) with ZERO long gaps!
	for (int32 Lane = 0; Lane < 3; ++Lane)
	{
		TArray<FPlannedRoomSlot>& Plan = LanePlans[Lane];
		const int32 NumGaps = FMath::Max(1, Plan.Num() - 1);
		const int32 BaseStartX = 8 + EnforcedMinGap;
		int32 Guard = 0;
		while ((GlobalTargetEndX - BaseStartX - LaneSumW[Lane]) > (NumGaps * 4 + 1) && Guard < 16)
		{
			Guard++;
			bool bWidenedAny = false;
			for (FPlannedRoomSlot& S : Plan)
			{
				if (!S.bIsTheme && S.W < 6 && (GlobalTargetEndX - BaseStartX - LaneSumW[Lane]) > (NumGaps * 4 + 1))
				{
					S.W += 1;
					LaneSumW[Lane] += 1;
					bWidenedAny = true;
				}
			}
			if (!bWidenedAny) break;
		}
	}

	TArray<int32> LaneRoomIds[3];
	int32 MaxBranchX1 = 8 + EnforcedMinGap;
	int32 MinBranchX1 = INT32_MAX;

	for (int32 Lane = 0; Lane < 3; ++Lane)
	{
		const TArray<FPlannedRoomSlot>& Plan = LanePlans[Lane];
		const int32 NumGaps = FMath::Max(1, Plan.Num() - 1);

		// Exact Euclidean uniform spacing across ALL intra-lane gaps so EVERY lane ends at GlobalTargetEndX!
		const int32 BaseStartX = 8 + EnforcedMinGap; // 11
		int32 TotalGapBudget = FMath::Max(NumGaps * EnforcedMinGap, GlobalTargetEndX - BaseStartX - LaneSumW[Lane]);
		int32 StartOffset = 0;
		if (TotalGapBudget > NumGaps * (EnforcedMinGap + 1))
		{
			// Absorb 1 cell at start (StartX=12) before letting any intra-lane gap exceed 4 cells
			StartOffset = 1;
			TotalGapBudget -= 1;
		}

		TArray<int32> Gaps;
		Gaps.SetNum(NumGaps);
		const int32 BaseG = TotalGapBudget / NumGaps;
		const int32 RemG  = TotalGapBudget % NumGaps;
		for (int32 g = 0; g < NumGaps; ++g)
		{
			// Bresenham-even spread of +1 remainder across the lane (uniform rhythm, ZERO tail dumping!)
			Gaps[g] = BaseG + ((((g + 1) * RemG) / NumGaps) - ((g * RemG) / NumGaps));
		}

		int32 CurX = BaseStartX + StartOffset;
		int32 PrevRoomId = HubSplitId;

		for (int32 s = 0; s < Plan.Num(); ++s)
		{
			const FPlannedRoomSlot& Slot = Plan[s];
			const int32 W = Slot.W;
			const int32 H = Slot.H;

			// Organic lateral jitter strictly inside the lane's non-overlapping Y band;
			// outer-lane entry/exit rooms gently hug the inner hub shoulder so Hub_Split & Hub_Conv L-turns stay <= 11 cells!
			const int32 MinY0 = LaneMinY[Lane];
			const int32 MaxY0 = FMath::Max(MinY0, LaneMaxY[Lane] - H);
			const int32 IdealY0 = FMath::Clamp(LaneCenters[Lane] - (H / 2), MinY0, MaxY0);
			int32 Y0 = IdealY0;
			if (Lane != 1 && (s == 0 || s == Plan.Num() - 1))
			{
				Y0 = (Lane == 0) ? MaxY0 : MinY0;
			}
			else
			{
				const int32 Jitter = Rng.RandRange(-1, 1);
				// Centre the T2/T4/T5 aisle while preserving the random draw for later rooms.
				Y0 = UsesAxialApproach(Slot.ThemeId) ? IdealY0
					: FMath::Clamp(IdealY0 + Jitter, MinY0, MaxY0);
			}
			const FGridRect Rect{ CurX, Y0, CurX + W, Y0 + H };

			const int32 NewRoomId = RegisterRoom(Slot.Code, Slot.Disp, Slot.RoomRole, LaneNames[Lane], Slot.Centerpiece, Lane, Slot.SegOrder, Rect, true);
			OutLayout.Rooms[NewRoomId].ThemeId = Slot.ThemeId;
			OutLayout.Rooms[NewRoomId].bEventAmbushRoom = Slot.bEventAmbush;
			OutLayout.Rooms[NewRoomId].bCrimsonEventSeal = Slot.bCrimsonEvent;
			LaneRoomIds[Lane].Add(NewRoomId);

			// Connect PrevRoomId -> NewRoomId via mandatory >= 3-cell enclosed 2-wide orthogonal hedge corridor!
			if (s == 0)
			{
				const FGridRect& HubR = OutLayout.Rooms[HubSplitId].Rect;
				if (Lane == 1)
				{
					// Center lane exits Hub_Split East face (gx=8, gy in {-1,0}) -> straight/L into NewRoom West face
					const int32 DoorY = FMath::Clamp(-1, Rect.Y0 + 1, Rect.Y1 - 3);
					TArray<FIntPoint> Path;
					Path.Add(FIntPoint(HubR.X1 - 1, -1));
					if (DoorY == -1)
					{
						Path.Add(FIntPoint(Rect.X0 - 1, -1));
					}
					else
					{
						const int32 MidX = (HubR.X1 + Rect.X0 - 2) / 2;
						Path.Add(FIntPoint(MidX, -1));
						Path.Add(FIntPoint(MidX, DoorY));
						Path.Add(FIntPoint(Rect.X0 - 1, DoorY));
					}
					CarveCorridor2Wide(
						HubSplitId, NewRoomId, Path,
						GridPointToWorld(HubR.X1, 0.0, 0.0), FVector2D(1.0, 0.0),
						GridPointToWorld(Rect.X0, double(DoorY) + 1.0, 0.0), FVector2D(-1.0, 0.0),
						false, false, false);
				}
				else
				{
					// Left (-Y) / Right (+Y) lanes exit Hub_Split South/North face at ExitX=5 (gx in {5,6}) -> compact 90-deg L-turn!
					const int32 ExitX = 5;
					const int32 TargetY = FMath::Clamp(Rect.Y0 + (Rect.Height() / 2) - 1, Rect.Y0 + 1, Rect.Y1 - 3);
					const int32 HubEdgeY = (Lane == 0) ? HubR.Y0 : HubR.Y1;
					const double HubNormY = (Lane == 0) ? -1.0 : 1.0;
					TArray<FIntPoint> Path = {
						FIntPoint(ExitX, (Lane == 0) ? (HubR.Y0 - 1) : (HubR.Y1 - 1)),
						FIntPoint(ExitX, TargetY),
						FIntPoint(Rect.X0 - 1, TargetY)
					};
					CarveCorridor2Wide(
						HubSplitId, NewRoomId, Path,
						GridPointToWorld(double(ExitX) + 1.0, double(HubEdgeY), 0.0), FVector2D(0.0, HubNormY),
						GridPointToWorld(Rect.X0, double(TargetY) + 1.0, 0.0), FVector2D(-1.0, 0.0),
						false, false, false);
				}
			}
			else
			{
				// Intra-lane mandatory corridor (>= 3 cells = 9.6..12.8 m) from PrevRoom East face -> NewRoom West face
				const FGridRect& PrevR = OutLayout.Rooms[PrevRoomId].Rect;
				const int32 OvMinY = FMath::Max(PrevR.Y0 + 1, Rect.Y0 + 1);
				const int32 OvMaxY = FMath::Min(PrevR.Y1 - 3, Rect.Y1 - 3);
				if (OvMinY <= OvMaxY)
				{
					// Prefer a straight view down the aisle, respecting the two-cell
					// socket and both shoulders of the neighbouring transition room.
					int32 SharedY = (OvMinY + OvMaxY) / 2;
					if (UsesAxialApproach(Slot.ThemeId) || UsesAxialApproach(OutLayout.Rooms[PrevRoomId].ThemeId))
					{
						SharedY = FMath::Clamp(LaneCenters[Lane] - 1, OvMinY, OvMaxY);
					}
					TArray<FIntPoint> Path = {
						FIntPoint(PrevR.X1 - 1, SharedY),
						FIntPoint(Rect.X0 - 1, SharedY)
					};
					CarveCorridor2Wide(
						PrevRoomId, NewRoomId, Path,
						GridPointToWorld(PrevR.X1, double(SharedY) + 1.0, 0.0), FVector2D(1.0, 0.0),
						GridPointToWorld(Rect.X0, double(SharedY) + 1.0, 0.0), FVector2D(-1.0, 0.0),
						false, false, false);
				}
				else
				{
					const int32 YPrev = FMath::Clamp(PrevR.Y0 + (PrevR.Height() / 2) - 1, PrevR.Y0 + 1, PrevR.Y1 - 3);
					const int32 YNext = FMath::Clamp(Rect.Y0 + (Rect.Height() / 2) - 1, Rect.Y0 + 1, Rect.Y1 - 3);
					const int32 MidX = (PrevR.X1 + Rect.X0 - 2) / 2;
					TArray<FIntPoint> Path = {
						FIntPoint(PrevR.X1 - 1, YPrev),
						FIntPoint(MidX, YPrev),
						FIntPoint(MidX, YNext),
						FIntPoint(Rect.X0 - 1, YNext)
					};
					CarveCorridor2Wide(
						PrevRoomId, NewRoomId, Path,
						GridPointToWorld(PrevR.X1, double(YPrev) + 1.0, 0.0), FVector2D(1.0, 0.0),
						GridPointToWorld(Rect.X0, double(YNext) + 1.0, 0.0), FVector2D(-1.0, 0.0),
						false, false, false);
				}
			}

			PrevRoomId = NewRoomId;
			if (s < NumGaps)
			{
				CurX = Rect.X1 + Gaps[s];
			}
			else
			{
				MaxBranchX1 = FMath::Max(MaxBranchX1, Rect.X1);
				MinBranchX1 = FMath::Min(MinBranchX1, Rect.X1);
			}
		}

		if (Lane == 0) OutLayout.LeftBranchCount = LaneRoomIds[0].Num();
		else if (Lane == 1) OutLayout.CenterBranchCount = LaneRoomIds[1].Num();
		else OutLayout.RightBranchCount = LaneRoomIds[2].Num();
	}
	OutLayout.MaxLaneEndDeltaX = (MinBranchX1 == INT32_MAX) ? 0 : (MaxBranchX1 - MinBranchX1);

	// =========================================================================
	// 4) CROSS-ROUTE INTERCONNECTIONS (Left <-> Center AND Center <-> Right!)
	//    Creates 3..5 clean orthogonal cross-lane corridors (mix of open maze passages & shortcut gates)
	//    distributed across early (Seg1/ThemeA) & late (Seg2/Seg3) depths!
	// =========================================================================
	auto TryConnectCrossLanePair = [&](int32 IdA, int32 IdB, bool bShortcutGate) -> bool
	{
		const FGridRect& RA = OutLayout.Rooms[IdA].Rect; // lower Y lane
		const FGridRect& RB = OutLayout.Rooms[IdB].Rect; // higher Y lane (RB.Y0 > RA.Y1)
		if (RB.Y0 - RA.Y1 < 2)
		{
			return false;
		}

		// Case 1: Direct straight +Y corridor where X ranges overlap cleanly (preferred — razor-clean!)
		const int32 OvMinX = FMath::Max(RA.X0 + 1, RB.X0 + 1);
		const int32 OvMaxX = FMath::Min(RA.X1 - 3, RB.X1 - 3);
		if (OvMinX <= OvMaxX)
		{
			const int32 CrossX = (OvMinX + OvMaxX) / 2;
			TArray<FIntPoint> Path = {
				FIntPoint(CrossX, RA.Y1 - 1),
				FIntPoint(CrossX, RB.Y0 - 1)
			};
			if (CarveCorridor2Wide(
				IdA, IdB, Path,
				GridPointToWorld(double(CrossX) + 1.0, RA.Y1, 0.0), FVector2D(0.0, 1.0),
				GridPointToWorld(double(CrossX) + 1.0, RB.Y0, 0.0), FVector2D(0.0, -1.0),
				true, bShortcutGate, true))
			{
				return CarveCorridor2Wide(
					IdA, IdB, Path,
					GridPointToWorld(double(CrossX) + 1.0, RA.Y1, 0.0), FVector2D(0.0, 1.0),
					GridPointToWorld(double(CrossX) + 1.0, RB.Y0, 0.0), FVector2D(0.0, -1.0),
					true, bShortcutGate, false);
			}
		}

		// Case 2: Clean 1-bend L-corridor across the inter-lane buffer strip if rooms are offset in X!
		const int32 XA = FMath::Clamp(RA.X0 + (RA.Width() / 2) - 1, RA.X0 + 1, RA.X1 - 3);
		const int32 XB = FMath::Clamp(RB.X0 + (RB.Width() / 2) - 1, RB.X0 + 1, RB.X1 - 3);
		if (FMath::Abs(XA - XB) <= 7 && (RB.Y0 - RA.Y1) >= 3)
		{
			const int32 MidY = (RA.Y1 + RB.Y0 - 2) / 2;
			TArray<FIntPoint> Path = {
				FIntPoint(XA, RA.Y1 - 1),
				FIntPoint(XA, MidY),
				FIntPoint(XB, MidY),
				FIntPoint(XB, RB.Y0 - 1)
			};
			if (CarveCorridor2Wide(
				IdA, IdB, Path,
				GridPointToWorld(double(XA) + 1.0, RA.Y1, 0.0), FVector2D(0.0, 1.0),
				GridPointToWorld(double(XB) + 1.0, RB.Y0, 0.0), FVector2D(0.0, -1.0),
				true, bShortcutGate, true))
			{
				return CarveCorridor2Wide(
					IdA, IdB, Path,
					GridPointToWorld(double(XA) + 1.0, RA.Y1, 0.0), FVector2D(0.0, 1.0),
					GridPointToWorld(double(XB) + 1.0, RB.Y0, 0.0), FVector2D(0.0, -1.0),
					true, bShortcutGate, false);
			}
		}
		return false;
	};

	const int32 TargetLinksPerPair = Rng.RandRange(2, 2); // 2 Left<->Center + 2 Center<->Right = 4 rich cross-links!
	for (int32 PairIdx = 0; PairIdx < 2; ++PairIdx)
	{
		const TArray<int32>& LaneA = LaneRoomIds[PairIdx];
		const TArray<int32>& LaneB = LaneRoomIds[PairIdx + 1];
		int32 MadeForPair = 0;

		// Search two depth bands: Early band (first half) & Late band (second half) for even exploration rhythm
		for (int32 Band = 0; Band < 2 && MadeForPair < TargetLinksPerPair; ++Band)
		{
			struct FCandPair { int32 IdA; int32 IdB; int32 DistX; };
			TArray<FCandPair> Cands;

			const int32 StartA = (Band == 0) ? 0 : (LaneA.Num() / 2);
			const int32 EndA   = (Band == 0) ? (LaneA.Num() / 2) : LaneA.Num();
			for (int32 ia = StartA; ia < EndA; ++ia)
			{
				const int32 IdA = LaneA[ia];
				const FMazeRoom& RoomA = OutLayout.Rooms[IdA];
				// Prefer connecting transition rooms so themed boss-mini-arenas preserve dramatic entry
				if (RoomA.Role != TEXT("small_transition")) continue;

				const int32 CenterXA = (RoomA.Rect.X0 + RoomA.Rect.X1) / 2;
				for (int32 IdB : LaneB)
				{
					const FMazeRoom& RoomB = OutLayout.Rooms[IdB];
					if (RoomB.Role != TEXT("small_transition")) continue;
					if (RoomA.AdjacentNodeIds.Contains(IdB)) continue;
					const int32 CenterXB = (RoomB.Rect.X0 + RoomB.Rect.X1) / 2;
					const int32 DX = FMath::Abs(CenterXA - CenterXB);
					if (DX <= 6)
					{
						Cands.Add({ IdA, IdB, DX });
					}
				}
			}

			Cands.Sort([](const FCandPair& P1, const FCandPair& P2) { return P1.DistX < P2.DistX; });
			for (const FCandPair& C : Cands)
			{
				const bool bShortcut = ((Band + PairIdx) % 2 == 1);
				if (TryConnectCrossLanePair(C.IdA, C.IdB, bShortcut))
				{
					OutLayout.CrossRouteLinkCount++;
					MadeForPair++;
					break;
				}
			}
		}
	}

	// =========================================================================
	// 5) PLACE CONVERGENCE HUB (8x8) -> STAGE BOSS ARENA (10x10) -> TREASURE VAULT (6x6)
	//    Every spine step strictly enforces >= EnforcedMinGap (3 cells = 9.6 m) corridor!
	// =========================================================================
	const int32 ConvX0 = MaxBranchX1 + EnforcedMinGap;
	const FGridRect ConvRect{ ConvX0, -4, ConvX0 + 8, 4 };
	const int32 HubConvId = RegisterRoom(TEXT("HM_HubConv"), TEXT("三路汇聚中庭"), TEXT("convergence_hub"), TEXT("Convergence"), TEXT("obelisk"), -1, 5, ConvRect, true);

	// Connect all 3 branch ends cleanly into Hub_Conv (Left -> South face, Center -> West face, Right -> North face)
	for (int32 Lane = 0; Lane < 3; ++Lane)
	{
		const int32 LastId = LaneRoomIds[Lane].Last();
		const FGridRect& LastR = OutLayout.Rooms[LastId].Rect;
		const int32 ExitY = FMath::Clamp(LastR.Y0 + (LastR.Height() / 2) - 1, LastR.Y0 + 1, LastR.Y1 - 3);

		if (Lane == 1)
		{
			const int32 EntryY = FMath::Clamp(ExitY, ConvRect.Y0 + 1, ConvRect.Y1 - 3);
			TArray<FIntPoint> Path;
			Path.Add(FIntPoint(LastR.X1 - 1, ExitY));
			if (ExitY == EntryY)
			{
				Path.Add(FIntPoint(ConvRect.X0 - 1, EntryY));
			}
			else
			{
				const int32 MidX = (LastR.X1 + ConvRect.X0 - 2) / 2;
				Path.Add(FIntPoint(MidX, ExitY));
				Path.Add(FIntPoint(MidX, EntryY));
				Path.Add(FIntPoint(ConvRect.X0 - 1, EntryY));
			}
			CarveCorridor2Wide(
				LastId, HubConvId, Path,
				GridPointToWorld(LastR.X1, double(ExitY) + 1.0, 0.0), FVector2D(1.0, 0.0),
				GridPointToWorld(ConvRect.X0, double(EntryY) + 1.0, 0.0), FVector2D(-1.0, 0.0),
				false, false, false);
		}
		else
		{
			// Enter Hub_Conv near its West shoulder (ConvX0 + 1, gx in {ConvX0+1, ConvX0+2}) -> compact 4-cell horizontal leg!
			const int32 EntryX = ConvRect.X0 + 1;
			const int32 ConvEdgeY = (Lane == 0) ? ConvRect.Y0 : ConvRect.Y1;
			const double ConvNormY = (Lane == 0) ? -1.0 : 1.0;
			TArray<FIntPoint> Path = {
				FIntPoint(LastR.X1 - 1, ExitY),
				FIntPoint(EntryX, ExitY),
				FIntPoint(EntryX, (Lane == 0) ? (ConvRect.Y0 - 1) : (ConvRect.Y1 - 1))
			};
			CarveCorridor2Wide(
				LastId, HubConvId, Path,
				GridPointToWorld(LastR.X1, double(ExitY) + 1.0, 0.0), FVector2D(1.0, 0.0),
				GridPointToWorld(double(EntryX) + 1.0, double(ConvEdgeY), 0.0), FVector2D(0.0, ConvNormY),
				false, false, false);
		}
	}

	// Stage Boss Arena (+56% Area Redesign: 13x12 cells = 41.6 x 38.4 m = 1,597 m^2 vs old 10x10 = 1,024 m^2!)
	// Features Main God Space Fountain (AColdSteelFountain, 9.6x9.6x7.21 m) dead-center with >= 14.4..16.0 m fighting lanes all around!
	const int32 BossX0 = ConvRect.X1 + EnforcedMinGap;
	const FGridRect BossRect{ BossX0, -6, BossX0 + 13, 6 };
	const int32 BossId = RegisterRoom(TEXT("HM_Boss"), TEXT("荆棘圣泉王庭"), TEXT("stage_boss"), TEXT("Boss"), TEXT("godspace_fountain"), -1, 6, BossRect, true);
	OutLayout.Rooms[BossId].bEventAmbushRoom = true;
	CarveCorridor2Wide(
		HubConvId, BossId,
		{ FIntPoint(ConvRect.X1 - 1, -1), FIntPoint(BossRect.X0 - 1, -1) },
		GridPointToWorld(ConvRect.X1, 0.0, 0.0), FVector2D(1.0, 0.0),
		GridPointToWorld(BossRect.X0, 0.0, 0.0), FVector2D(-1.0, 0.0),
		false, false, false);

	// Treasure Vault (6x6 = 19.2 x 19.2 m) separated by mandatory >= 3-cell (9.6 m) locked reward corridor!
	const int32 VaultX0 = BossRect.X1 + EnforcedMinGap;
	const FGridRect VaultRect{ VaultX0, -3, VaultX0 + 6, 3 };
	const int32 VaultId = RegisterRoom(TEXT("HM_TreasureVault"), TEXT("迷宫秘宝库"), TEXT("treasure_vault"), TEXT("Vault"), TEXT("treasure_vault"), -1, 7, VaultRect, true);
	CarveCorridor2Wide(
		BossId, VaultId,
		{ FIntPoint(BossRect.X1 - 1, -1), FIntPoint(VaultRect.X0 - 1, -1) },
		GridPointToWorld(BossRect.X1, 0.0, 0.0), FVector2D(1.0, 0.0),
		GridPointToWorld(VaultRect.X0, 0.0, 0.0), FVector2D(-1.0, 0.0),
		false, true, false);

	// =========================================================================
	// 5.5) ACCESS-CONTROL GATE PLANNING (事件刷怪关门门禁规划)
	//      Every portal on Theme Rooms, Boss Arena & Transition Rooms receives a clean
	//      gate role so events/encounters can seal 100% of doorways (Entry/CrossRoute = Entry-Only!).
	// =========================================================================
	for (FMazePortal& P : OutLayout.Portals)
	{
		if (!OutLayout.Rooms.IsValidIndex(P.RoomNodeId))
		{
			continue;
		}
		const FMazeRoom& R = OutLayout.Rooms[P.RoomNodeId];
		if (!R.bBuiltByGenerator)
		{
			continue;
		}

		if (R.Role == TEXT("stage_boss"))
		{
			if (P.bIsRoomEntry)
			{
				P.PlannedGateRole = EHedgeMazeGateRole::BossEntry;
				P.bInitiallyLocked = false;
			}
			else
			{
				P.PlannedGateRole = EHedgeMazeGateRole::BossVaultLock;
				P.bInitiallyLocked = true; // Locked closed until Stage Boss defeated!
			}
		}
		else if (R.Role == TEXT("fixed_theme_1") || R.Role == TEXT("fixed_theme_2"))
		{
			P.PlannedGateRole = (P.bIsRoomEntry || P.bCrossRoute) ? EHedgeMazeGateRole::ThemeEntry : EHedgeMazeGateRole::ThemeExit;
			P.bInitiallyLocked = false; // Enter-to-lock combat room (slams shut with monster spawn!)
		}
		else if (R.Role == TEXT("small_transition"))
		{
			P.PlannedGateRole = (P.bIsRoomEntry || P.bCrossRoute) ? EHedgeMazeGateRole::EventAmbushEntry : EHedgeMazeGateRole::EventAmbushExit;
			P.bInitiallyLocked = false; // Ready to slam shut when event/ambush spawns!
		}

		if (P.PlannedGateRole != EHedgeMazeGateRole::None)
		{
			OutLayout.PlannedGateSocketCount++;
			if (R.bEventAmbushRoom)
			{
				OutLayout.PreSpawnGateCount++;
			}
		}
	}

	// =========================================================================
	// 6) BFS REACHABILITY, MANDATORY CORRIDOR & ROOM-GAP INTEGRITY VERIFICATION
	// =========================================================================
	TSet<int32> Visited;
	TArray<int32> Queue;
	Queue.Add(CampId);
	Visited.Add(CampId);
	for (int32 q = 0; q < Queue.Num(); ++q)
	{
		const int32 Cur = Queue[q];
		for (int32 Nb : OutLayout.Rooms[Cur].AdjacentNodeIds)
		{
			if (!Visited.Contains(Nb))
			{
				Visited.Add(Nb);
				Queue.Add(Nb);
			}
		}
	}

	// Verify EVERY pair of distinct built rooms is separated by >= EnforcedMinGap cells (ZERO rooms touching!)
	for (int32 i = 0; i < OutLayout.Rooms.Num(); ++i)
	{
		if (!OutLayout.Rooms[i].bBuiltByGenerator) continue;
		const FGridRect& A = OutLayout.Rooms[i].Rect;
		for (int32 j = i + 1; j < OutLayout.Rooms.Num(); ++j)
		{
			if (!OutLayout.Rooms[j].bBuiltByGenerator) continue;
			const FGridRect& B = OutLayout.Rooms[j].Rect;
			const int32 GapX = FMath::Max(A.X0 - B.X1, B.X0 - A.X1);
			const int32 GapY = FMath::Max(A.Y0 - B.Y1, B.Y0 - A.Y1);
			const int32 AxisGap = FMath::Max(GapX, GapY);
			OutLayout.MinRoomGapCells = FMath::Min(OutLayout.MinRoomGapCells, AxisGap);
		}
	}
	if (OutLayout.MinRoomGapCells == INT32_MAX) OutLayout.MinRoomGapCells = 0;

	// Verify EVERY corridor meets minimum length >= EnforcedMinGap AND zero overly long corridors exist!
	for (const FMazeCorridor& C : OutLayout.Corridors)
	{
		OutLayout.MinCorridorLenCells = FMath::Min(OutLayout.MinCorridorLenCells, C.LengthCells);
		OutLayout.MaxAnyCorridorLenCells = FMath::Max(OutLayout.MaxAnyCorridorLenCells, C.LengthCells);
		if (!C.bCrossRoute && C.CenterlinePoints.Num() <= 4)
		{
			OutLayout.MaxStraightCorridorLenCells = FMath::Max(OutLayout.MaxStraightCorridorLenCells, C.LengthCells);
		}
	}
	if (OutLayout.MinCorridorLenCells == INT32_MAX) OutLayout.MinCorridorLenCells = 0;

	OutLayout.bAllReachable = (Visited.Num() == OutLayout.Rooms.Num());
	const bool bCorridorsOK = (
		OutLayout.MinRoomGapCells >= EnforcedMinGap
		&& OutLayout.MinCorridorLenCells >= EnforcedMinGap
		&& OutLayout.MaxStraightCorridorLenCells <= 6
		&& OutLayout.MaxAnyCorridorLenCells <= 13
		&& OutLayout.MaxLaneEndDeltaX <= 1);
	OutLayout.bValid = (OutLayout.OverlapCount == 0 && OutLayout.bAllReachable && OutLayout.CrossRouteLinkCount >= 2 && bCorridorsOK);
	if (!OutLayout.bValid)
	{
		OutLayout.ErrorReason = FString::Printf(
			TEXT("Overlap=%d Reachable=%d/%d CrossLinks=%d MinRoomGap=%d MinCorr=%d MaxStraight=%d MaxAny=%d LaneEndDelta=%d"),
			OutLayout.OverlapCount, Visited.Num(), OutLayout.Rooms.Num(),
			OutLayout.CrossRouteLinkCount, OutLayout.MinRoomGapCells, OutLayout.MinCorridorLenCells,
			OutLayout.MaxStraightCorridorLenCells, OutLayout.MaxAnyCorridorLenCells, OutLayout.MaxLaneEndDeltaX);
		return false;
	}

	// -------------------------------------------------------------------------
	// 5.6) EXCLUSIVE EVENT #1: HIDDEN PASSAGE (隐藏通道 — Outer Lane Random Transition Room!)
	//      Picks 1 random transition room on Left (LaneIndex==0, -Y outward) or Right (LaneIndex==2, +Y outward),
	//      verifies 100% zero-overlap outward clearance (9 cells outward x 6 cells wide), and anchors the
	//      Stone Sentinel Portal + Descending Ashlar Staircase + Enclosed v3.2 Crypt Room 1 perpendicular to main road!
	// -------------------------------------------------------------------------
	{
		struct FHiddenPassageCandidate
		{
			int32 RoomIdx = INDEX_NONE;
			int32 DoorX0 = 0;
			int32 EdgeCellY = 0;
			double OutwardYawDeg = 0.0;
			int32 OutwardDirY = 0;
		};

		auto CollectCandidates = [&](int32 MarginX, int32 OutwardDepthCells) -> TArray<FHiddenPassageCandidate>
		{
			TArray<FHiddenPassageCandidate> List;
			for (int32 ri = 0; ri < OutLayout.Rooms.Num(); ++ri)
			{
				const FMazeRoom& R = OutLayout.Rooms[ri];
				if (!R.bBuiltByGenerator || R.Role != TEXT("small_transition"))
				{
					continue;
				}
				if (R.LaneIndex != 0 && R.LaneIndex != 2)
				{
					continue;
				}
				if (R.Rect.Width() < 4 || R.Rect.Height() < 4)
				{
					continue;
				}

				const int32 DoorX0 = R.Rect.X0 + (R.Rect.Width() - 2) / 2;
				const int32 OutDirY = (R.LaneIndex == 0) ? -1 : +1;
				const int32 EdgeY = (R.LaneIndex == 0) ? R.Rect.Y0 : (R.Rect.Y1 - 1);

				bool bClear = true;
				// Stage 1: Portal + Descent + Room 1 + Corridor 2 (steps 1..11 outward, +-MarginX wide)
				for (int32 gx = DoorX0 - MarginX; gx <= DoorX0 + 1 + MarginX && bClear; ++gx)
				{
					for (int32 step = 1; step <= 11; ++step)
					{
						const int32 gy = EdgeY + OutDirY * step;
						if (OutLayout.CellOwner.Contains(FIntPoint(gx, gy)))
						{
							bClear = false;
							break;
						}
					}
				}
				// Stage 2: Hidden Boss Arena (40.8 x 38.4 m) + Iron Gate Throat + Treasure Vault (steps 11..OutwardDepthCells, +-7 cells wide!)
				for (int32 gx = DoorX0 - 7; gx <= DoorX0 + 8 && bClear; ++gx)
				{
					for (int32 step = 11; step <= OutwardDepthCells; ++step)
					{
						const int32 gy = EdgeY + OutDirY * step;
						if (OutLayout.CellOwner.Contains(FIntPoint(gx, gy)))
						{
							bClear = false;
							break;
						}
					}
				}
				if (bClear)
				{
					FHiddenPassageCandidate Cand;
					Cand.RoomIdx = ri;
					Cand.DoorX0 = DoorX0;
					Cand.EdgeCellY = EdgeY;
					Cand.OutwardYawDeg = (OutDirY < 0) ? -90.0 : 90.0;
					Cand.OutwardDirY = OutDirY;
					List.Add(Cand);
				}
			}
			return List;
		};

		TArray<FHiddenPassageCandidate> Candidates = CollectCandidates(3, 33);
		if (Candidates.IsEmpty())
		{
			Candidates = CollectCandidates(2, 32);
		}
		if (!Candidates.IsEmpty())
		{
			FRandomStream HpRng(Seed ^ 0x48504556); // deterministic "HPEV" salt independent of core maze RNG
			const FHiddenPassageCandidate& Pick = Candidates[HpRng.RandRange(0, Candidates.Num() - 1)];
			const FMazeRoom& Host = OutLayout.Rooms[Pick.RoomIdx];

			const double EdgeLineY = (Pick.OutwardDirY < 0) ? double(Host.Rect.Y0) : double(Host.Rect.Y1);
			const FVector PortalLoc = GridPointToWorld(double(Pick.DoorX0) + 1.0, EdgeLineY, 0.0);
			const FTransform PortalXform(FRotator(0.0, Pick.OutwardYawDeg, 0.0), PortalLoc);

			FHedgeMazeHiddenPassagePlacement& HP = OutLayout.HiddenPassage;
			HP.bValid = true;
			HP.HostRoomNodeId = Host.NodeId;
			HP.HostRoomCode = FName(*Host.Code);
			HP.HostBranchTag = Host.BranchTag;
			HP.LaneIndex = Host.LaneIndex;
			HP.DoorX0 = Pick.DoorX0;
			HP.EdgeCellY = Pick.EdgeCellY;
			HP.PortalWorldLocation = PortalLoc;
			HP.OutwardYawDeg = Pick.OutwardYawDeg;
			// Subterranean V3 anchors in exact portal-local space (1:1 matched to hidden_passage_meta.json!)
			HP.Room01WorldCenter             = PortalXform.TransformPosition(FVector(1820.0, 0.0, -360.0));
			HP.Room01PedestalWorldLocation   = PortalXform.TransformPosition(FVector(1820.0, 0.0, -238.0));
			HP.BossEntryGateWorldLocation    = PortalXform.TransformPosition(FVector(3620.0, 0.0, -360.0));
			HP.BossArenaWorldCenter          = PortalXform.TransformPosition(FVector(5780.0, 0.0, -360.0));
			HP.VaultIronGateWorldLocation    = PortalXform.TransformPosition(FVector(8060.0, 0.0, -360.0));
			HP.VaultWorldCenter              = PortalXform.TransformPosition(FVector(9140.0, 0.0, -360.0));
			HP.VaultChestPlinthWorldLocation = PortalXform.TransformPosition(FVector(9500.0, 0.0, -280.0));
		}
	}

	return true;
}

UHierarchicalInstancedStaticMeshComponent* AHedgeMazeDungeonGenerator::GetOrCreateHism(
	FName PoolKey,
	const FString& MeshCatalogKey,
	bool bHasCollision,
	bool bCastShadow,
	bool bDecorativeClientOnly,
	float MaxDrawDistance,
	const FString& MaterialOverrideKey)
{
	if (bDecorativeClientOnly && GetNetMode() == NM_DedicatedServer)
	{
		return nullptr;
	}

	if (TObjectPtr<UHierarchicalInstancedStaticMeshComponent>* Found = HismPools.Find(PoolKey))
	{
		return Found->Get();
	}

	const FString* MeshPath = CatalogMeshPaths.Find(MeshCatalogKey);
	if (!MeshPath || MeshPath->IsEmpty())
	{
		return nullptr;
	}
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, **MeshPath);
	if (!Mesh)
	{
		UE_LOG(LogHedgeMazeGen, Warning, TEXT("[HedgeMazeGen] Missing mesh '%s' -> %s"), *MeshCatalogKey, **MeshPath);
		return nullptr;
	}

#if WITH_EDITOR
	// A cold editor DDC may return the two solids before their body setups exist.
	// Complete just these meshes before allocating instances and trimming the floor.
	if (bHasCollision && (MeshCatalogKey.StartsWith(TEXT("spring_")) || MeshCatalogKey.StartsWith(TEXT("bc1_")) || MeshCatalogKey.StartsWith(TEXT("rest8_")) || MeshCatalogKey == TEXT("hc3_spire") || MeshCatalogKey.StartsWith(TEXT("raven7_")) || MeshCatalogKey == TEXT("wall_sentinel53")) && Mesh->IsCompiling())
	{
		FStaticMeshCompilingManager::Get().FinishCompilation({ Mesh });
	}
#endif
	UHierarchicalInstancedStaticMeshComponent* Comp = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, PoolKey);
	// Character movement serializes its base even for procedural floors.
	// Both peers build these collision pools under the same replicated owner and key.
	// Do not replicate instance buffers or expose client-only scenery by name.
	if (bHasCollision && !bDecorativeClientOnly)
		Comp->SetNetAddressable();
	Comp->SetupAttachment(GeneratorRoot);
	Comp->SetStaticMesh(Mesh);
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetCastShadow(bCastShadow);
	Comp->bAffectDistanceFieldLighting = false;
	Comp->bVisibleInRayTracing = false;
	Comp->bReceivesDecals = false;
	Comp->SetCullDistances(0, FMath::RoundToInt(MaxDrawDistance));

	if (bHasCollision)
	{
		Comp->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
		Comp->SetCanEverAffectNavigation(true);
	}
	else
	{
		Comp->SetCollisionProfileName(UCollisionProfile::NoCollision_ProfileName);
		Comp->SetCanEverAffectNavigation(false);
	}

	if (GetNetMode()!=NM_DedicatedServer && !MaterialOverrideKey.IsEmpty())
	{
		if (const FString* MatPath = CatalogMaterialPaths.Find(MaterialOverrideKey))
		{
			if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, **MatPath))
			{
				const int32 NumMats = Comp->GetNumMaterials();
				for (int32 si = 0; si < NumMats; ++si)
				{
					Comp->SetMaterial(si, Mat);
				}
			}
		}
	}

	if (ClearwaterSamples::Enabled() && MeshCatalogKey.StartsWith(TEXT("spring_")) && GetNetMode()!=NM_DedicatedServer)
	{
		if (MaterialOverrideKey==TEXT("spring_limestone"))
		{
			if (auto* Stone=ClearwaterSamples::Load(TEXT("M_CW2_Stone"))) Comp->SetMaterial(0,Stone);
		}
		else if (MeshCatalogKey==TEXT("spring_flow"))
		{
			if (auto* Jets=ClearwaterSamples::Load(TEXT("M_CW2_Jets")))
			{
				if (auto* Flow=ClearwaterSamples::JetMesh())
				{
					Comp->SetStaticMesh(Flow);
					Comp->SetMaterial(0,Jets);
					Comp->SetCullDistances(0,16100);
				}
			}
		}
		else if (MeshCatalogKey==TEXT("spring_autumn"))
		{
			if (auto* Drift=ClearwaterSamples::Load(TEXT("M_CW2_Drift"))) Comp->SetMaterial(0,Drift);
		}
	}
	Comp->RegisterComponent();
	if(GetNetMode()!=NM_DedicatedServer) ::GardenWeather::Apply(Comp);
	if (MeshCatalogKey==TEXT("cloister_font") && GetNetMode()!=NM_DedicatedServer)
	{
		ClearwaterRain::Apply(Comp,2);
	}
	HismPools.Add(PoolKey, Comp);
	return Comp;
}

bool AHedgeMazeDungeonGenerator::BuildGeometryFromLayout(const FSolvedLayout& Layout)
{
	const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer);
	FRandomStream DecorRng(Layout.Seed ^ 0x5EED13);

	// Prepare HISM Pools
	auto* HFloorFlag  = GetOrCreateHism(TEXT("HISM_FloorFlagstone"),  TEXT("floor_flagstone_320"),  true,  false, false, 18000.f);
	auto* SpringSteps = GetOrCreateHism(TEXT("HISM_SpringSteps"), TEXT("spring_steps"), true, true, false, 18000.f, TEXT("spring_limestone"));
	auto* SpringFont = GetOrCreateHism(TEXT("HISM_SpringFont"), TEXT("spring_font"), true, true, false, 18000.f, TEXT("spring_limestone"));
	auto* SpringPaving = !bIsDedicatedServer && CatalogMaterialPaths.Contains(TEXT("spring_paving"))
		? GetOrCreateHism(TEXT("HISM_SpringPaving"), TEXT("floor_flagstone_320"), true, false, true, 18000.f, TEXT("spring_paving"))
		: nullptr;
	// The structural meshes stay separate from the non-colliding skin. Only
	// the latter is client-only; return cut lengths are solved from topology.
	auto SkinPool = [&](const FString& Key, float DrawCm, bool bShadow=false)
	{
		FString Finish;
		if (Key.StartsWith(TEXT("wall49_leaf_"))) Finish=TEXT("wall_sprigs49");
		else if (Key.StartsWith(TEXT("ivy50_"))) Finish=TEXT("ivy50_finish");
		else if (Key.StartsWith(TEXT("wall_crown46_")) || Key.StartsWith(TEXT("wall_spray46_"))) Finish=TEXT("wall_sprigs46");
		else if (Key.EndsWith(TEXT("46"))) Finish=TEXT("wall_plane46");
		auto* Pool = GetOrCreateHism(FName(*Key), Key, false, bShadow, true, DrawCm, Finish);
		if (Pool) Pool->bAutoRebuildTreeOnInstanceChanges = false;
		return Pool;
	};
	bool bCompareWalls = false;
#if WITH_EDITOR
	bCompareWalls = FParse::Param(FCommandLine::Get(),TEXT("HM49Compare")) && !bIsDedicatedServer;
#endif
	HedgeMazeGardenArt::FWallCover Cover;
	Cover.Seed = Layout.Seed;
	if (!bIsDedicatedServer)
	{
		for (int32 I=0; I<HedgeMazeGardenArt::FWallCover::NumStyles; ++I)
		{
			Cover.Body[I] = SkinPool(FString::Printf(TEXT("wall49_body_%d"), I),20700.f);
			// PlanA53/ranges.py: 40 / 52 / 64 m mesh tiers. After the 66-74 m
			// retreat leave another six metres for the tall instance bounds.
			Cover.Leaf[I] = SkinPool(FString::Printf(TEXT("wall49_leaf_%d"), I),8000.f);
		}
	}
	const bool bCoverReady = Cover.Ready();
	const bool bKeepReference = !bCoverReady || bCompareWalls;
	if (!bIsDedicatedServer && !bCoverReady)
	{
		UE_LOG(LogHedgeMazeGen, Warning, TEXT("[HedgeMazeGen] Incomplete all-wall kit. Retaining V48."));
	}
	HedgeMazeGardenArt::FVineRuns Vines;
	HedgeWhisperOvergrowth::FWalls RoseWalls;
	Vines.Seed = Layout.Seed;
	if (!bIsDedicatedServer)
	{
		Vines.bEnabled = true;
		for (int32 I=0; I<HedgeMazeGardenArt::FVineRuns::Styles; ++I)
		{
			Vines.Pools[I] = SkinPool(FString::Printf(TEXT("ivy50_%d"), I), I>=12 ? 7800.f : 9200.f);
			Vines.bEnabled &= Vines.Pools[I]!=nullptr;
		}
	}
	// Keep the lower wall and all collision unchanged. Only V49 opaque wall
	// faces receive the footprint atlas. Doors and arches keep their materials.
	if (Vines.bEnabled && bCoverReady)
	{
		if (const FString* Path=CatalogMaterialPaths.Find(TEXT("wall51_receiver")))
		{
			if (UMaterialInterface* Receiver=LoadObject<UMaterialInterface>(nullptr,**Path))
			{
				Vines.bShade=true;
				for (auto* Body : Cover.Body)
				{
					Body->SetNumCustomDataFloats(HedgeMazeGardenArt::FVineRuns::DataCount);
					Body->SetMaterial(0,Receiver);
				}
			}
		}
	}
	HedgeMazeGardenArt::FWallFoliage Layered;
	Layered.Seed=Layout.Seed;
	for (int32 I=0; I<4; ++I)
	{
		if (!Vines.bEnabled) Layered.Curtains[I]=SkinPool(FString::Printf(TEXT("wall_curtain_%d"),I),7200.f);
		if (I<3 && bKeepReference) Layered.Leaves[I]=SkinPool(FString::Printf(TEXT("wall_spray46_%d"),I),8000.f);
		if (I<2) Layered.Crown[I]=SkinPool(FString::Printf(TEXT("wall_crown46_%d"),I),11200.f);
	}
	auto* WallRun = bKeepReference ? SkinPool(TEXT("wall_run46"),20700.f) : nullptr;
	if (bKeepReference && !WallRun && !bIsDedicatedServer) WallRun=SkinPool(TEXT("wall_yew"),20700.f);
	auto* InsideTurn = SkinPool(TEXT("wall_inside46"),20700.f);
	auto* OutsideTurn = SkinPool(TEXT("wall_outside46"),20700.f);
	auto* OpenPortal = SkinPool(TEXT("wall_open46"),20700.f);
	auto* ClosedPortal = SkinPool(TEXT("wall_closed46"),20700.f);
	auto* DockPortalSkin = SkinPool(TEXT("wall_dock46"),20700.f,true);
	UHierarchicalInstancedStaticMeshComponent* BoundaryWall = nullptr;
	auto* SpringIvy = GetOrCreateHism(TEXT("HISM_SpringIvy"), TEXT("spring_ivy"), false, false, true, 7800.f,TEXT("wall_broadleaf"));
	const auto IsSpring = [SpringSteps, SpringFont](const FMazeRoom& Room)
	{
		// The branch, segment and world position change independently on every reroll.
		// Keep a walkable courtyard if an older content installation lacks the new kit.
		return SpringSteps && SpringFont && Room.ThemeId == TEXT("HM_Theme_SunkenFountain");
	};
	auto* HFloorMud   = GetOrCreateHism(TEXT("HISM_FloorGardenMud"),  TEXT("floor_garden_mud_320"), true,  false, false, 16000.f);
	// Solid 40 cm thick invisible Box sub-slab backing every CTF_UseComplexAsSimple Nursery Soil Bed (0 draw calls, 0 visual change)
	// so heavy ragdoll corpses and projectiles NEVER tunnel through thin open perimeter soil sheets!
	auto* HFloorSoilSubSlab = GetOrCreateHism(TEXT("HISM_GardenSoilSubSlab"), TEXT("floor_garden_mud_320"), true, false, false, 16000.f);
	if (HFloorSoilSubSlab)
	{
		HFloorSoilSubSlab->SetHiddenInGame(true);
		HFloorSoilSubSlab->SetVisibility(false);
		HFloorSoilSubSlab->SetCastShadow(false);
		HFloorSoilSubSlab->SetCanEverAffectNavigation(false);
	}
	UHierarchicalInstancedStaticMeshComponent* HFloorSoil[3] = {
		GetOrCreateHism(TEXT("HISM_GardenSoilBedA"), TEXT("garden_soil_bed_a"), true, false, false, 16000.f),
		GetOrCreateHism(TEXT("HISM_GardenSoilBedB"), TEXT("garden_soil_bed_b"), true, false, false, 16000.f),
		GetOrCreateHism(TEXT("HISM_GardenSoilBedC"), TEXT("garden_soil_bed_c"), true, false, false, 16000.f),
	};
	for (int32 si = 0; si < 3; ++si)
	{
		if (!HFloorSoil[si])
		{
			HFloorSoil[si] = HFloorMud;
		}
	}
	auto* HWallCore   = GetOrCreateHism(TEXT("HISM_WallCore"),        TEXT("wall_core_320x960"),    true,  true,  false, 22000.f);
	auto* HCornerCore = GetOrCreateHism(TEXT("HISM_CornerCore"),      TEXT("corner_core_160x960"),  true,  true,  false, 22000.f);
	auto* HCheekCore  = GetOrCreateHism(TEXT("HISM_PortalCheekCore"), TEXT("portal_cheek_68x960"),  true,  true,  false, 16000.f);
	auto* HCurb       = GetOrCreateHism(TEXT("HISM_Curb"),            TEXT("curb_320"),             true,  false, false, 11000.f);

	auto* HCladA      = GetOrCreateHism(TEXT("HISM_WallCladA"),       TEXT("wall_clad_a"),          false, false, true,  11500.f, TEXT("wall_plane46"));
	auto* HCladB      = GetOrCreateHism(TEXT("HISM_WallCladB"),       TEXT("wall_clad_b"),          false, false, true,  11500.f, TEXT("wall_plane46"));
	auto* HWallTop    = GetOrCreateHism(TEXT("HISM_WallTop"), TEXT("wall_top_320"), false, false, true, 16500.f, TEXT("wall_plane46"));

	auto* HPillar     = GetOrCreateHism(TEXT("HISM_GatePillar"),      TEXT("gate_pillar"),          true,  true,  false, 14000.f);
	auto* HPilaster   = GetOrCreateHism(TEXT("HISM_Pilaster960"),     TEXT("pilaster_960"),         true,  false, false, 14000.f);
	auto* HVineArch   = GetOrCreateHism(TEXT("HISM_VineArch"),        TEXT("vine_arch"),            false, false, true,  12000.f);
	auto* HVineIvy    = GetOrCreateHism(TEXT("HISM_VineArchIvy"),     TEXT("vine_arch_ivy"),        false, false, true,  10500.f);
	auto* HBracket    = GetOrCreateHism(TEXT("HISM_LanternBracket"),  TEXT("lantern_bracket"),      false, false, true,   8500.f);
	auto* HLanternLit = GetOrCreateHism(TEXT("HISM_LanternLit"),      TEXT("lantern_studio"),       false, false, true,   8500.f, TEXT("lantern_lit"));

	auto* HMonument   = GetOrCreateHism(TEXT("HISM_RuneMonument"),    TEXT("rune_monument"),        true,  true,  false, 11000.f);
	auto* HUrn        = GetOrCreateHism(TEXT("HISM_StoneUrn"),        TEXT("stone_urn"),            true,  false, false, 10000.f);
	auto* HUrnEmber   = GetOrCreateHism(TEXT("HISM_StoneUrnEmber"),   TEXT("urn_ember_bed"),        false, false, true,   9000.f);
	auto* HBench      = GetOrCreateHism(TEXT("HISM_StoneBench"),      TEXT("stone_bench"),          true,  false, false, 10000.f);
	auto* HObelisk    = GetOrCreateHism(TEXT("HISM_StoneObelisk"),    TEXT("stone_obelisk"),        true,  true,  false, 12000.f);
	auto* HFont       = GetOrCreateHism(TEXT("HISM_CloisterFont"),    TEXT("cloister_font"),        true,  true,  false, 11000.f);
	auto* HStele      = GetOrCreateHism(TEXT("HISM_WeatheredStele"),  TEXT("weathered_stele"),      true,  false, false, 10000.f);
	auto* HGoldMound  = GetOrCreateHism(TEXT("HISM_GoldCoinMound"),   TEXT("vault_gold_mound"),     false, false, true,   9000.f);

	// Exclusive Event #1 (Hidden Passage V5.5 Full Complex): Portal + Contour-Fitted Seamless Hedge Surround Wall + Descent + Room 1 + Corridor 2 + 40.8x38.4m Boss Arena + 16.8x14.4m Treasure Vault!
	auto* HHP_PortalFrame    = GetOrCreateHism(TEXT("HISM_HP_SentinelPortalFrame"), TEXT("hidden_passage_portal_frame"),        true,  true,  false, 16000.f);
	// One full-height solid per event. Older catalogs still need the two short upper cores.
	auto* HHP_Return = Layout.HiddenPassage.bValid
		? GetOrCreateHism(TEXT("HISM_HP_SentinelReturn"), TEXT("wall_sentinel53"), true, true, false, 22000.f, TEXT("wall_plane46"))
		: nullptr;
	auto* HHP_HedgeSurround = HHP_Return ? HHP_Return : GetOrCreateHism(
		TEXT("HISM_HP_HedgeSurroundWall"), TEXT("hidden_passage_hedge_surround_wall"), true, true, false, 16000.f);
	auto* HHP_Corridor       = GetOrCreateHism(TEXT("HISM_HP_DescentCorridor"),     TEXT("hidden_passage_descent_corridor"), true,  true,  false, 14000.f);
	auto* HHP_Room01Shell    = GetOrCreateHism(TEXT("HISM_HP_Room01Shell"),         TEXT("hidden_passage_room01_shell"),     true,  true,  false, 16000.f);
	auto* HHP_Room01Floor    = GetOrCreateHism(TEXT("HISM_HP_Room01FloorV32"),      TEXT("hidden_passage_room01_floor_v32"), true,  false, false, 16000.f);
	auto* HHP_Room01Pedestal = GetOrCreateHism(TEXT("HISM_HP_Room01Pedestal"),      TEXT("hidden_passage_room01_pedestal"),  true,  true,  false, 14000.f);
	auto* HHP_CryptTomeOpen  = GetOrCreateHism(TEXT("HISM_HP_CryptTomeOpen"),       TEXT("hidden_passage_crypt_tome_open"),  false, true,  true,   8000.f);
	auto* HHP_Corridor02     = GetOrCreateHism(TEXT("HISM_HP_Corridor02"),          TEXT("hidden_passage_corridor02"),       true,  true,  false, 16000.f);
	auto* HHP_BossShell   = GetOrCreateHism(TEXT("HISM_HP_BossArenaShell"),      TEXT("hidden_passage_boss_shell"),       true,  true,  false, 22000.f);
	auto* HHP_BossFloor   = GetOrCreateHism(TEXT("HISM_HP_BossArenaFloorV32"),   TEXT("hidden_passage_boss_floor_v32"),   true,  false, false, 22000.f);
	auto* HHP_VaultShell  = GetOrCreateHism(TEXT("HISM_HP_TreasureVaultShell"),  TEXT("hidden_passage_vault_shell"),      true,  true,  false, 18000.f);
	auto* HHP_VaultFloor  = GetOrCreateHism(TEXT("HISM_HP_TreasureVaultFloor"),  TEXT("hidden_passage_vault_floor_v32"),  true,  false, false, 18000.f);

	// Theme #1 (HM_Theme_Ossuary: Moonlit Ossuary Courtyard) Nanite Hero Assets (precision FPS collisions!)
	auto* HOssPavilion  = GetOrCreateHism(TEXT("HISM_OssuaryPavilion"),    TEXT("ossuary_pavilion"),      true,  true,  false, 16000.f);
	auto* HOssSarcoph   = GetOrCreateHism(TEXT("HISM_OssuarySarcophagus"), TEXT("ossuary_sarcophagus"),   true,  true,  false, 12000.f);
	auto* HOssWallNiche = GetOrCreateHism(TEXT("HISM_OssuaryWallNiche"),   TEXT("ossuary_wall_niche"),    true,  true,  false, 14000.f);
	// 5 Distinct Secondary-Developed Chest-High Skull Parapet Cover Variants (V0 Base + V1..V4)
	UHierarchicalInstancedStaticMeshComponent* HOssParapets[5] = {
		GetOrCreateHism(TEXT("HISM_OssuaryParapet_V0"), TEXT("ossuary_parapet_cover"), true, true, false, 13000.f),
		GetOrCreateHism(TEXT("HISM_OssuaryParapet_V1"), TEXT("ossuary_parapet_v1"),    true, true, false, 13000.f),
		GetOrCreateHism(TEXT("HISM_OssuaryParapet_V2"), TEXT("ossuary_parapet_v2"),    true, true, false, 13000.f),
		GetOrCreateHism(TEXT("HISM_OssuaryParapet_V3"), TEXT("ossuary_parapet_v3"),    true, true, false, 13000.f),
		GetOrCreateHism(TEXT("HISM_OssuaryParapet_V4"), TEXT("ossuary_parapet_v4"),    true, true, false, 13000.f),
	};
	// Theme #1 Upgraded Dark-Gothic Non-Meshy Misc Props (0 extra texture VRAM, GPU-flickering embers & candles!)
	auto* HOssCryptBrazier  = GetOrCreateHism(TEXT("HISM_OssuaryCryptBrazier"),  TEXT("ossuary_crypt_brazier"),  true,  true,  false, 12000.f);
	auto* HOssCandelabra    = GetOrCreateHism(TEXT("HISM_OssuaryCandelabra"),    TEXT("ossuary_candelabra"),     false, false, true,   9500.f);
	auto* HOssVotiveCandles = GetOrCreateHism(TEXT("HISM_OssuaryVotiveCandles"), TEXT("ossuary_court_votives"), false, false, true,   8500.f);
	auto* HOssGraveFence    = GetOrCreateHism(TEXT("HISM_OssuaryGraveFence"),    TEXT("ossuary_grave_fence"),    true,  false, false, 11000.f);
	auto* HOssGraveCross    = GetOrCreateHism(TEXT("HISM_OssuaryGraveCross"),    TEXT("ossuary_grave_cross"),    false, false, true,  10500.f);

	UHierarchicalInstancedStaticMeshComponent* HShrubs[4] = {
		GetOrCreateHism(TEXT("HISM_ShrubLow"),  TEXT("shrub_low"),  false, false, true, 8500.f),
		GetOrCreateHism(TEXT("HISM_ShrubMid"),  TEXT("shrub_mid"),  false, false, true, 8500.f),
		GetOrCreateHism(TEXT("HISM_ShrubWild"), TEXT("shrub_wild"), false, false, true, 8500.f),
		GetOrCreateHism(TEXT("HISM_ShrubArching"), TEXT("shrub_arching"), false, false, true, 7400.f),
	};
	UHierarchicalInstancedStaticMeshComponent* HRubble[6] = {
		GetOrCreateHism(TEXT("HISM_CavRubbleA"),  TEXT("cav_rubble_a"),  false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavRubbleB"),  TEXT("cav_rubble_b"),  false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavRubbleC"),  TEXT("cav_rubble_c"),  false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavAngular"),  TEXT("cav_angular"),   false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavDebris01"), TEXT("cav_debris_01"), false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavBoulderA"), TEXT("cav_boulder_a"), false, false, true, 7600.f, TEXT("mossy_boulder")),
	};

	HedgeMazeGardenArt::FWallLayers Garden;
	Garden.Seed = Layout.Seed;
	for (const FMazeRoom& Room : Layout.Rooms)
	{
		if (Room.Role == TEXT("convergence_hub"))
		{
			Garden.LastGardenX = Room.Rect.X0;
			break;
		}
	}
	for (int32 Style = 0; Style < 2; ++Style)
	{
		auto MakeGardenLayer = [this,Style](const TCHAR* PlantGroup, float Distance, bool bSilhouette = false)
		{
			const FString Id = FString::Printf(TEXT("garden_%s%d"), PlantGroup, Style);
			const FString Finish = Id.StartsWith(TEXT("garden_climber")) ? TEXT("wall_climber52") : TEXT("");
			return GetOrCreateHism(FName(*Id), Id, false, bSilhouette, true, Distance, Finish);
		};
		// High drapes and crowns now belong to FWallFoliage only.
		Garden.Bank[Style] = MakeGardenLayer(TEXT("bank"), 5600.f);
		Garden.Climber[Style] = MakeGardenLayer(TEXT("climber"), 8000.f, true);

	}
	Garden.Skirt = GetOrCreateHism(TEXT("HISM_A21_Skirt"),TEXT("garden_skirt"),false,false,true,3950.f);
	Garden.Windfall = GetOrCreateHism(TEXT("HISM_A22_Windfall"),TEXT("garden_windfall"),false,false,true,2600.f);
	// Garden variation is local to the render pools. Never consume the layout/event streams.
	if (!bIsDedicatedServer)
	{
		for (auto* Pool : { HCladA, HCladB, HWallTop, HCurb, HVineIvy, Garden.Windfall })
		{
			if (Pool)
			{
				const uint32 Salt = FCrc::StrCrc32(*Pool->GetStaticMesh()->GetName());
				Pool->InstancingRandomSeed = int32((Salt ^ uint32(Layout.Seed)) & 0x7fffffffu) | 1;
			}
		}
		// Keep a shared XY datum for curb contact and vary damage without shifting the stone courses.
		if (HFloorFlag && HFloorFlag->GetNumMaterials()>0)
		{
			if (auto* MID = HFloorFlag->CreateDynamicMaterialInstance(0))
			{
				const float Variant = float(uint32(Layout.Seed) % 997u);
				MID->SetVectorParameterValue(TEXT("HM19_SplitOrigin"),
					FLinearColor(float(DockWorldOrigin.X),float(DockWorldOrigin.Y),float(GridUnitCm),1.f));
				MID->SetScalarParameterValue(TEXT("HM24_CourtSeed"),Variant);
			}
		}
		for (auto* Shrub : HShrubs)
		{
			if (Shrub) Shrub->InstancingRandomSeed = int32((uint32(Layout.Seed)^FCrc::StrCrc32(*Shrub->GetName()))&0x7fffffffu)|1;
		}
	}

	auto AddInst = [](UHierarchicalInstancedStaticMeshComponent* H, const FVector& Loc, double YawDeg, const FVector& Scale = FVector::OneVector)
	{
		if (H)
		{
			H->AddInstance(FTransform(FRotator(0.0, YawDeg, 0.0), Loc, Scale), true);
		}
	};

	UNiagaraSystem* ApprovedUrnFireSys = !bIsDedicatedServer
		? LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire.NS_CampfireTorchFire"))
		: nullptr;
	UStaticMesh* ApprovedFlameVolMesh = !bIsDedicatedServer
		? LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Weapons/WoodenTorch20261122/WindResponseR10/SM_HearthFlameVolume.SM_HearthFlameVolume"))
		: nullptr;
	int32 LitUrnSerial = 0;

	// Share the existing fireplace effect, including its distance sleep and cleanup.
	auto AddFireAt = [&](const FVector& At, double FireScale)
	{
		if (!ApprovedUrnFireSys) return;
		UNiagaraComponent* FireComp = NewObject<UNiagaraComponent>(this);
		FireComp->SetupAttachment(GeneratorRoot);
		FireComp->SetMobility(EComponentMobility::Movable);
		FireComp->SetAsset(ApprovedUrnFireSys);
		FireComp->SetWorldLocation(At);
		FireComp->SetWorldScale3D(FVector(FireScale));
		FireComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		FireComp->SetGenerateOverlapEvents(false);
		FireComp->SetCanEverAffectNavigation(false);
		FireComp->SetCastShadow(false);
		FireComp->bAffectDistanceFieldLighting = false;
		FireComp->SetVisibleInRayTracing(false);
		FireComp->SetCullDistance(4500.0f);
		FireComp->bAutoActivate = true;
		FireComp->RegisterComponent();
		FireComp->Activate(true);
		ManagedFireVfx.Add(FireComp);
	};

	auto ConfigureManagedPointLight = [](UPointLightComponent* Light, float MaxDrawDist = 4800.0f, float FadeRange = 800.0f, float VolScatter = 0.0f)
	{
		Light->SetCastShadows(false);
		Light->bCastVolumetricShadow = false;
		Light->SetVolumetricScatteringIntensity(VolScatter);
		Light->MaxDrawDistance = MaxDrawDist;
		Light->MaxDistanceFadeRange = FadeRange;
	};

	// Stone Urn Brazier helper: places Stone Urn + sculpted glowing charred-wood ember bed
	// + approved 2-layer 3D volumetric live fire (SM_HearthFlameVolume) + NS_CampfireTorchFire embers + shadowless warm glow!
	auto AddLitStoneUrn = [&](const FVector& Loc, double Scale = 1.0, bool bAddWarmLight = true, bool bEntryCourt = false)
	{
		const int32 UrnIdx = LitUrnSerial++;
		const FVector Scl(Scale);
		AddInst(HUrn,      Loc, 0.0, Scl);
		AddInst(HUrnEmber, Loc, 0.0, Scl);
		if (!bIsDedicatedServer)
		{
			if (ApprovedFlameVolMesh)
			{
				struct FUrnFlameTongue { FVector Off; FVector Scale; float Phase; FVector2D Lean; };
				const FUrnFlameTongue Tongues[2] = {
					{ FVector(0.0,  0.0, 185.0), FVector(1.14, 1.14, 1.26), 1.73f + float(UrnIdx) * 2.17f, FVector2D( 0.03f, -0.02f) },
					{ FVector(6.0, -5.0, 183.5), FVector(0.74, 0.74, 0.84), 6.91f + float(UrnIdx) * 1.83f, FVector2D(-0.04f,  0.03f) },
				};
				for (int32 ti = 0; ti < 2; ++ti)
				{
					UStaticMeshComponent* Vol = NewObject<UStaticMeshComponent>(this);
					Vol->SetupAttachment(GeneratorRoot);
					Vol->SetMobility(EComponentMobility::Movable);
					Vol->SetStaticMesh(ApprovedFlameVolMesh);
					Vol->SetWorldLocation(Loc + Tongues[ti].Off * Scale);
					Vol->SetWorldScale3D(Tongues[ti].Scale * Scale);
					Vol->SetCollisionEnabled(ECollisionEnabled::NoCollision);
					Vol->SetGenerateOverlapEvents(false);
					Vol->SetCastShadow(false);
					Vol->bAffectDistanceFieldLighting = false;
					Vol->SetReceivesDecals(false);
					Vol->SetVisibleInRayTracing(false);
					Vol->SetCanEverAffectNavigation(false);
					Vol->SetCullDistance(4500.0f);
					Vol->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
					Vol->SetCustomPrimitiveDataFloat(0, Tongues[ti].Phase);
					Vol->SetCustomPrimitiveDataVector2(1, Tongues[ti].Lean);
					Vol->RegisterComponent();
					ManagedFlameVolumes.Add(Vol);
				}
			}
			AddFireAt(Loc + FVector(0.0, 0.0, 183.0 * Scale), 1.25 * Scale);
			if (bAddWarmLight)
			{
				UPointLightComponent* FireLight = NewObject<UPointLightComponent>(this);
				FireLight->SetupAttachment(GeneratorRoot);
				FireLight->SetMobility(EComponentMobility::Movable);
				FireLight->SetWorldLocation(Loc + FVector(0.0, 0.0, 218.0 * Scale));
				FireLight->bUseInverseSquaredFalloff = false;
				FireLight->IntensityUnits = ELightUnits::Unitless;
				FireLight->LightFalloffExponent = 6.8f;
				FireLight->SetIntensity(4.6f);
				FireLight->SetAttenuationRadius(780.0f);
				FireLight->SetLightColor(FColor(255, 168, 92, 255));
				ConfigureManagedPointLight(FireLight, 4800.0f, 800.0f, 0.0f);
				if (bEntryCourt)
				{
					HedgeCourtLight::Bind(*FireLight, HedgeCourtLight::Urn, LastGardenHour);
				}
				FireLight->RegisterComponent();
				ManagedSconceLights.Add(FireLight);
			}
		}
	};

	// Precompute portal keep-out positions in XY so garden beds & benches NEVER block any doorway
	// (including DockWorldOrigin entering Hub_Split from HM_Warmup + Hidden Passage)!
	TArray<FVector2D> PortalXYs;
	PortalXYs.Reserve(Layout.Portals.Num() + 1 + (Layout.HiddenPassage.bValid ? 1 : 0));
	PortalXYs.Add(FVector2D(DockWorldOrigin.X, DockWorldOrigin.Y));
	for (const FMazePortal& P : Layout.Portals)
	{
		PortalXYs.Add(FVector2D(P.WorldCenter.X, P.WorldCenter.Y));
	}
	if (Layout.HiddenPassage.bValid)
	{
		PortalXYs.Add(FVector2D(Layout.HiddenPassage.PortalWorldLocation.X, Layout.HiddenPassage.PortalWorldLocation.Y));
	}

	auto IsNearPortal = [&](const FVector& Pos, double ClearRadiusCm) -> bool
	{
		const FVector2D P2(Pos.X, Pos.Y);
		const double RSq = ClearRadiusCm * ClearRadiusCm;
		for (const FVector2D& Q : PortalXYs)
		{
			if (FVector2D::DistSquared(P2, Q) < RSq)
			{
				return true;
			}
		}
		return false;
	};

	// -------------------------------------------------------------------------
	// 1) FLOOR TILES (v3.2 Flagstones + Perimeter Sunken Garden Mud Beds + Granite Curbs + Shrubs + Reused QuarryCavern Rubble!)
	// -------------------------------------------------------------------------
	TSet<FIntPoint> MudCells;
	TSet<FIntPoint> GraveBeds;
	TArray<TPair<FIntPoint,int32>> Paved;
	if (HFloorFlag && !bIsDedicatedServer)
	{
		HFloorFlag->SetNumCustomDataFloats(1);
		Paved.Reserve(Layout.CellOwner.Num());
	}
	const FHedgeNurseryGrid Nursery(CatalogLeafLitter);
	// The four Hills hazels have different authoring sizes and lateral offsets.
	// Fit the envelope of each crown, never the source asset's nominal scale.
	auto PlantHazel = [&](int32 Variant, FVector Root, double Yaw, double Width, double Height, double DepthScale)
	{
		auto* Pool = HShrubs[Variant];
		if (!Pool || !Pool->GetStaticMesh()) return;
		const FBox Box = Pool->GetStaticMesh()->GetBoundingBox();
		const FVector Size = Box.GetSize();
		if (Size.X < 1. || Size.Y < 1. || Size.Z < 1.) return;
		const double S = Width / FMath::Max(Size.X,Size.Y);
		const FVector Scale(S,S*DepthScale,Height/Size.Z);
		Root.Z -= 2.3;
		AddInst(Pool,Root,Yaw,Scale);
	};
	for (const auto& Pair : Layout.CellOwner)
	{
		const FIntPoint C = Pair.Key;
		const int32 CellOwnerId = Pair.Value;
		const FVector Center = GridCellCenterWorld(C.X, C.Y, 0.0);

		bool bUseGardenMud = false;
		if (CellOwnerId >= 0)
		{
			const FMazeRoom& R = Layout.Rooms[CellOwnerId];
			if (R.Role == TEXT("stage_boss") || R.ThemeId == TEXT("HM_Theme_ThornBell"))
			{
				// Four recessed corner beds. Keep the bell court flanks paved and
				// carry each off-centre doorway through both rows of the parterre.
				const int32 DX = FMath::Min(C.X - R.Rect.X0, R.Rect.X1 - 1 - C.X);
				const int32 DY = FMath::Min(C.Y - R.Rect.Y0, R.Rect.Y1 - 1 - C.Y);
				bUseGardenMud = DX < 2 && DY < 2 && !IsNearPortal(Center, 470.0);
				if (bUseGardenMud && R.ThemeId == TEXT("HM_Theme_ThornBell"))
				{
					for (const FMazePortal& Door : Layout.Portals)
					{
						if (Door.RoomNodeId != R.NodeId) continue;
						const FVector Delta = Center - Door.WorldCenter;
						if (FMath::Abs(Delta.X) < 2.0 * GridUnitCm && FMath::Abs(Delta.Y) < GridUnitCm)
						{
							bUseGardenMud = false;
							break;
						}
					}
				}
			}
			else if (R.Centerpiece == TEXT("ossuary_pavilion") || R.ThemeId == TEXT("HM_Theme_BriarCloister"))
			{
				// Keep the T2 walks behind both arcades paved, with planting in the corners.
				// Theme #1 (HM_Theme_Ossuary, 8x6): 4 crisp 2x1 corner grave gardens (NW/NE/SW/SE),
				// keeping West/East portal aprons AND North/South 12.8m ceremonial tomb wall plazas 100% open flagstone!
				const int32 DX = FMath::Min(C.X - R.Rect.X0, R.Rect.X1 - 1 - C.X);
				const int32 DY = FMath::Min(C.Y - R.Rect.Y0, R.Rect.Y1 - 1 - C.Y);
				if (DX < 2 && DY == 0 && !IsNearPortal(Center, 470.0))
				{
					bUseGardenMud = true;
				}
			}
			else
			{
				const bool bSupportsGardenRing = (R.Role != TEXT("treasure_vault") && R.Rect.Width() >= 4 && R.Rect.Height() >= 4);
				const bool bOnPerimeter = (C.X == R.Rect.X0 || C.X == R.Rect.X1 - 1 || C.Y == R.Rect.Y0 || C.Y == R.Rect.Y1 - 1);
				if (bSupportsGardenRing && bOnPerimeter && !IsNearPortal(Center, 470.0))
				{
					bUseGardenMud = true;
				}
			}
		}

		if (bUseGardenMud)
		{
			MudCells.Add(C);
			// The same height and rotation are used for the triangle mesh, roots and ground litter.
			const uint32 CellHash = FHedgeNurseryGrid::CellKey(C,Layout.Seed);
			const int32 SoilVarIdx = int32(CellHash % 3u);
			const double SoilYaw = FHedgeNurseryGrid::Rotation(CellHash);
			AddInst(HFloorSoil[SoilVarIdx], Center, SoilYaw);
			if (HFloorSoilSubSlab && HFloorSoil[SoilVarIdx] != HFloorMud)
			{
				AddInst(HFloorSoilSubSlab, Center, 0.0);
			}

			const bool bOssuarySarcCell = (CellOwnerId >= 0 && Layout.Rooms[CellOwnerId].Centerpiece == TEXT("ossuary_pavilion")
				&& (C.X == Layout.Rooms[CellOwnerId].Rect.X0 || C.X == Layout.Rooms[CellOwnerId].Rect.X1 - 1));
			if (!bIsDedicatedServer)
			{
				if (bOssuarySarcCell) GraveBeds.Add(C);
				// Only this cell consumes this stream. Changes to planting cannot affect the layout.
				FRandomStream Plants(int32(HashCombineFast(CellHash,0xcd712aeu)));
				const auto& Room = Layout.Rooms[CellOwnerId];
				double SX = C.X == Room.Rect.X0 ? -1. : (C.X == Room.Rect.X1-1 ? 1. : 0.);
				double SY = C.Y == Room.Rect.Y0 ? -1. : (C.Y == Room.Rect.Y1-1 ? 1. : 0.);
				// An inner corner-bed cell touches neither wall. Place its shrubs
				// towards the outer corner rather than stacking them at the origin.
				if (Room.ThemeId == TEXT("HM_Theme_ThornBell") && SX == 0. && SY == 0.)
				{
					SX = (C.X - Room.Rect.X0 < Room.Rect.Width()/2) ? -1. : 1.;
					SY = (C.Y - Room.Rect.Y0 < Room.Rect.Height()/2) ? -1. : 1.;
				}
				const FVector2D Back = FVector2D(SX,SY).GetSafeNormal();
				const FVector2D Along(-Back.Y, Back.X);
				const int32 First = Plants.RandRange(0,3);
				auto Clump = [&](int32 Type, FVector2D XY, double W, double H)
				{
					const FVector Root = Center + FVector(XY, Nursery.Z(CellHash,XY,GridUnitCm));
					const double Yaw = Plants.FRandRange(0.f,360.f);
					const double Spread = Plants.FRandRange(.77f,1.04f);
					PlantHazel(Type,Root,Yaw,W,H,Spread);
				};
				if (Room.ThemeId == TEXT("HM_Theme_BriarCloister"))
				{
					Clump(First,Back*75.,161.,108.);
					const int32 RoseType=Plants.RandRange(0,2);
					const FString RoseId=FString::Printf(TEXT("bc2_briar_%d"),RoseType);
					const FName RoseKey(*FString::Printf(TEXT("HISM_BC1_Briar%d"),RoseType));
					auto* Roses=GetOrCreateHism(RoseKey,RoseId,false,false,true,4800.f);
					const FVector2D XY=Along*Plants.FRandRange(-56.f,56.f)-Back*63.;
					const FVector Pos=Center+FVector(XY,Nursery.Z(CellHash,XY,GridUnitCm)-2.);
					if (!IsNearPortal(Pos,465.))
						AddInst(Roses,Pos,Plants.FRandRange(0.f,360.f),FVector(.96));
				}
				else if (Room.ThemeId == TEXT("HM_Theme_WhisperGarden"))
				{
					// Plant in the real nursery heightfield with a lower, broken row
					// in front of the hazel. No gameplay or topology RNG is consumed.
					Clump(First,Back*79.,165.,126.);
					auto Flower = [&](const TCHAR* Family, const FVector2D& Offset, double Size)
					{
						const FVector Root=Center+FVector(Offset,Nursery.Z(CellHash,Offset,GridUnitCm)-1.8);
						if (IsNearPortal(Root,391.)) return;
						const FString Name=FString::Printf(TEXT("wg3_%s%d"),Family,Plants.RandRange(0,2));
						auto* Blooms=GetOrCreateHism(FName(*Name),Name,false,false,true,4800.f);
						AddInst(Blooms,Root,Plants.FRandRange(0.f,360.f),FVector(Size));
					};
					const double Bias=Plants.FRandRange(-24.f,24.f);
					Flower(TEXT("Briar"),-Back*46.+Along*(Bias+58.),Plants.FRandRange(.96f,1.36f));
					Flower(TEXT("Briar"),-Back*25.+Along*(Bias-79.),Plants.FRandRange(.71f,1.14f));
					Flower(TEXT("Spire"),-Back*108.+Along*(Bias-15.),Plants.FRandRange(.85f,1.27f));
					if (Plants.FRand()<.59f)
						Flower(TEXT("Spire"),-Back*96.+Along*93.,Plants.FRandRange(.67f,1.03f));
				}
				else if (bOssuarySarcCell)
				{
					Clump(First, FVector2D(SX*103.,SY*95.),84.,64.);
				}
				else
				{
					// Broad back row, lower and broken frontage. Leave breathing space at cross routes.
					const double Shift = Plants.FRandRange(-45.f,45.f);
					const double Width = Plants.FRandRange(135.f,204.f);
					const double Height = Plants.FRandRange(81.f,138.f);
					const FVector2D Offset = Back*Plants.FRandRange(21.f,65.f)+Along*Shift;
					Clump(First, Offset, Width, Height);
					const int32 Next = (First + Plants.RandRange(1,3)) % 4;
					const double Sign = Shift<0. ? 1. : -1.;
					const double SideWidth = Plants.FRandRange(74.f,118.f);
					const double SideHeight = Plants.FRandRange(42.f,79.f);
					Clump(Next, -Back*48.+Along*Sign*71.,SideWidth,SideHeight);
					if (Plants.FRand()<.18f && !Back.IsNearlyZero())
					{
						const double Fringe = Plants.FRandRange(36.f,53.f);
						Clump((Next+1)%4, -Back*75.-Along*Sign*63.,Fringe*1.55,Fringe);
					}
				}
			}
		}
		else if (HFloorFlag)
		{
			FTransform Tile(Center);
			auto* PavingPool = HFloorFlag;
			if (CellOwnerId >= 0 && IsSpring(Layout.Rooms[CellOwnerId]))
			{
				if (SpringPaving) PavingPool = SpringPaving;
				// Trim every intersected tile to the square opening. The V3.2 material
				// samples world coordinates. Render geometry and BlockAll use one transform.
				const auto& Rect = Layout.Rooms[CellOwnerId].Rect;
				const FVector Delta = Center - GridPointToWorld(.5*(Rect.X0+Rect.X1), .5*(Rect.Y0+Rect.Y1), 0.);
				const double Half = GridUnitCm * .5;
				constexpr double Rim = 500.;
				if (FMath::Max(FMath::Abs(Delta.X), FMath::Abs(Delta.Y)) < Rim + Half)
				{
					const double KeepX = FMath::Max(0., FMath::Abs(Delta.X) + Half - Rim);
					const double KeepY = FMath::Max(0., FMath::Abs(Delta.Y) + Half - Rim);
					if (KeepX <= 0. && KeepY <= 0.) continue;
					auto Strip = [&](double Width, double Height, double OffsetX, double OffsetY)
					{
						return FTransform(FQuat::Identity, Center + FVector(OffsetX,OffsetY,0.),
							FVector(Width / GridUnitCm, Height / GridUnitCm, 1.));
					};
					const double DX = FMath::Sign(Delta.X) * (Half - KeepX*.5);
					const double DY = FMath::Sign(Delta.Y) * (Half - KeepY*.5);
					if (KeepX > 0.)
					{
						Tile = Strip(KeepX, GridUnitCm, DX, 0.);
						if (KeepY > 0.)
						{
							const int32 CornerIndex = PavingPool->AddInstance(Strip(GridUnitCm-KeepX, KeepY,
								-FMath::Sign(Delta.X)*KeepX*.5, DY), true);
							if (!bIsDedicatedServer && PavingPool == HFloorFlag && CornerIndex != INDEX_NONE)
								HFloorFlag->SetCustomDataValue(CornerIndex, 0, float(FMath::RoundToInt(7.f*Garden.Age(C.X))*16), false);
						}
					}
					else Tile = Strip(GridUnitCm, KeepY, 0., DY);
				}
			}
			const int32 Instance = PavingPool->AddInstance(Tile, true);
			// Keep all floor cells for litter projection. Only the shared floor takes age masks.
			if (!bIsDedicatedServer && Instance != INDEX_NONE) Paved.Emplace(C,PavingPool == HFloorFlag ? Instance : INDEX_NONE);
		}
	}

	// Flush docking bridge tiles sealing the exact threshold between T1's FlagstonePaving (X=4580) and Hub_Split (X=4660) with zero mud exposure!
	AddInst(HFloorFlag, DockWorldOrigin + FVector(-115.0, -160.0, 0.0), 0.0, FVector(0.80, 1.0, 1.0));
	AddInst(HFloorFlag, DockWorldOrigin + FVector(-115.0,  160.0, 0.0), 0.0, FVector(0.80, 1.0, 1.0));

	// Place crisp beveled Gothic granite curbs wherever Flagstone meets GardenMud inside a room!
	static const FIntPoint Dir4[4] = { {1,0}, {-1,0}, {0,1}, {0,-1} };
	// Encode only true contact edges. Ignore the west docking strip and the secret threshold.
	for (const auto& Tile : Paved)
	{
		if (Tile.Value == INDEX_NONE) continue;
		const FIntPoint Cell = Tile.Key;
		uint32 Mask = 0;
		for (int32 Side = 0; Side < 4; ++Side)
		{
			const FIntPoint N = Cell + Dir4[Side];
			if (Layout.CellOwner.Contains(N) && !MudCells.Contains(N)) continue;
			if (Side == 1 && Cell.X == 0 && (Cell.Y == -1 || Cell.Y == 0)) continue;
			const auto& HP = Layout.HiddenPassage;
			if (HP.bValid && Cell.Y == HP.EdgeCellY && (Cell.X == HP.DoorX0 || Cell.X == HP.DoorX0+1)
				&& Dir4[Side].Y == (HP.LaneIndex == 0 ? -1 : 1)) continue;
			Mask |= 1u << Side;
		}
		// Lower four bits remain the edge mask; the next three describe garden age.
		Mask |= uint32(FMath::RoundToInt(7.f * Garden.Age(Cell.X))) << 4;
		if (Mask) HFloorFlag->SetCustomDataValue(Tile.Value, 0, float(Mask), false);
	}
	for (const FIntPoint& MC : MudCells)
	{
		const int32 CellOwnerId = Layout.CellOwner.FindRef(MC);
		const FVector Center = GridCellCenterWorld(MC.X, MC.Y, 0.0);
		for (int32 d = 0; d < 4; ++d)
		{
			const FIntPoint Nb(MC.X + Dir4[d].X, MC.Y + Dir4[d].Y);
			const int32* NbOwner = Layout.CellOwner.Find(Nb);
			if (NbOwner && *NbOwner == CellOwnerId && !MudCells.Contains(Nb))
			{
				const FVector EdgePos = Center + FVector(Dir4[d].X * 158.0, Dir4[d].Y * 158.0, 0.0);
				const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(double(Dir4[d].Y), double(Dir4[d].X)));
				AddInst(HCurb, EdgePos, Yaw);
				if (!bIsDedicatedServer && Layout.Rooms[CellOwnerId].ThemeId == TEXT("HM_Theme_WhisperGarden")
					&& !IsNearPortal(EdgePos,420.))
				{
					// Local +X points into the paving. Fit grit to the 12 cm curb lip;
					// embed small roots only on the soil side, never over the path.
					const FVector Out(Dir4[d].X,Dir4[d].Y,0.);
					const FVector Along(-Out.Y,Out.X,0.);
					const uint32 Key = FHedgeNurseryGrid::CellKey(MC,Layout.Seed);
					FRandomStream Edge(int32(HashCombineFast(Key,0xac28u+uint32(d))));
					const FString Style = FString::Printf(TEXT("wg_grit%d"),Edge.RandRange(0,2));
					auto* Grit = GetOrCreateHism(FName(*Style),Style,false,false,true,2450.f);
					const double Scale = Edge.FRandRange(.68f,1.03f);
					AddInst(Grit,EdgePos + Out*12. + Along*Edge.FRandRange(-27.f,27.f),Yaw,FVector(Scale));
					auto* Herb = GetOrCreateHism(TEXT("herb_bloom"),TEXT("herb_bloom"),false,false,true,2700.f);
					for (double Step : {-78.,0.,78.})
					{
						const double Lateral = Step + Edge.FRandRange(-22.f,22.f);
						const FVector Offset = Out*Edge.FRandRange(103.f,123.f) + Along*Lateral;
						const double SoilZ = Nursery.Z(Key,FVector2D(Offset),GridUnitCm);
						const double Height = Edge.FRandRange(.84f,1.24f);
						AddInst(Herb,Center+Offset+FVector(0.,0.,SoilZ-1.6),Edge.FRandRange(0.f,360.f),FVector(Height));
					}
				}
			}
		}
	}

	if (!bIsDedicatedServer)
	{
		HedgeMazeUnderstory::Scatter(MudCells,GraveBeds,Nursery,DockWorldOrigin,GridUnitCm,
			Layout.Seed,PortalXYs,[this](const FString& Id,float Distance)
			{
				return GetOrCreateHism(FName(*Id),Id,false,false,true,Distance);
			});
	}

	// -------------------------------------------------------------------------
	// 2) MONOLITHIC 9.6m HEDGE WALLS + REAL 3D BOXWOOD CLADDING + TOP CAPS + WATERTIGHT CORNERS
	// -------------------------------------------------------------------------
	// Reserve both ends of every room socket before emitting any faces. A
	// corner, wall or portal can own a joint, never two of them at once.
	HedgeMazeGardenArt::FWallCuts Cuts(DockWorldOrigin, GridUnitCm);
	for (const FMazePortal& Portal : Layout.Portals)
	{
		Cuts.ReserveGate(Portal.WorldCenter,FVector(Portal.OutwardNormal.X,Portal.OutwardNormal.Y,0.),Portal.CorridorId<0);
	}
	// Retain the original three-bay layout only for comparison or content fallback.
	int32 TrialNode = INDEX_NONE;
	int32 TrialStart = 0;
	int32 TrialFace = INDEX_NONE;
	auto TrialLayers = Layered;
	if (bKeepReference && !bIsDedicatedServer)
	{
		for (const FMazeRoom& Room : Layout.Rooms)
		{
			if (Room.ThemeId != TEXT("HM_Theme_ObsidianSundial")) continue;
			const FGridRect& Rect = Room.Rect;
			for (int32 Face : {2,3})
			{
				const int32 EdgeY = Face == 2 ? Rect.Y1-1 : Rect.Y0;
				for (int32 X = Rect.X0+1; X+3 < Rect.X1; ++X)
				{
					bool bClear = true;
					for (int32 J = -1; J <= 3; ++J)
					{
						if (Layout.CellOwner.Contains(FIntPoint(X+J, EdgeY) + Dir4[Face])) { bClear = false; break; }
					}
					if (!bClear) continue;
					TrialNode = Room.NodeId;
					TrialStart = X;
					TrialFace = Face;
					break;
				}
				if (TrialNode != INDEX_NONE) break;
			}
			break;
		}
	}
	if (TrialNode != INDEX_NONE)
	{
		auto* Body = SkinPool(TEXT("wall48_body"),20700.f);
		bool bComplete = Body != nullptr;
		UHierarchicalInstancedStaticMeshComponent* Sprays[3] = {};
		for (int32 I = 0; I < 3; ++I)
		{
			Sprays[I] = SkinPool(FString::Printf(TEXT("wall48_leaf_%d"), I), 3400.f);
			bComplete &= Sprays[I] != nullptr;
			TrialLayers.Leaves[I] = nullptr;
		}
		if (bComplete)
		{
			const FGridRect& Rect = Layout.Rooms[TrialNode].Rect;
			const FVector Mid = GridPointToWorld(TrialStart+1.5, TrialFace==2 ? Rect.Y1 : Rect.Y0, 0.);
			const double Angle = TrialFace==2 ? 90. : -90.;
			AddInst(Body,Mid,Angle);
			for (auto* Spray : Sprays) AddInst(Spray,Mid,Angle);
		}
		else TrialNode = INDEX_NONE;
	}
	TSet<FIntPoint> SealedCornerQuads; // encoded as (vx * 2 + sx_bit, vy * 2 + sy_bit)
	for (const auto& Pair : Layout.CellOwner)
	{
		const FIntPoint C = Pair.Key;
		const FVector Center = GridCellCenterWorld(C.X, C.Y, 0.0);

		for (int32 d = 0; d < 4; ++d)
		{
			const FIntPoint Nb(C.X + Dir4[d].X, C.Y + Dir4[d].Y);
			const int32* AdjacentOwner=Layout.CellOwner.Find(Nb);
			// A 2x2 turn stamp can touch more than two room cells, especially
			// at a three-cell gap. A shared edge is only a doorway if reserved.
			// Emit a single two-sided divider from the room side for extra contacts.
			if (AdjacentOwner && (Pair.Value<0 || *AdjacentOwner>=0)) continue;

			const double DX = double(Dir4[d].X);
			const double DY = double(Dir4[d].Y);
			const FVector FacePos = Center + FVector(DX * 160.0, DY * 160.0, 0.0);
			if (Cuts.OpenFaces.Contains(Cuts.Key(FacePos))) continue;
			const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(DY, DX));
			const FVector CorePos = FacePos + FVector(DX * 80.0, DY * 80.0, 0.0);
			if (AdjacentOwner)
			{
				if (!BoundaryWall)
				{
					BoundaryWall=GetOrCreateHism(TEXT("HISM_RoomBoundaries"),TEXT("wall_partition52"),
						true,true,false,22000.f,TEXT("wall_plane46"));
				}
				if (BoundaryWall) AddInst(BoundaryWall,FacePos,Yaw);
				else AddInst(HWallCore,FacePos,Yaw,FVector(.23,1.09,1.02));
				if (!bIsDedicatedServer)
				{
					// The clipped divider is centred on the interface. Keep collision
					// out of the rest of the bend and let the door own the return.
					const int32 Style=int32(HashCombine(GetTypeHash(C),uint32(Layout.Seed)+uint32(d))%6u);
					if (bCoverReady)
					{
						AddInst(Cover.Leaf[Style],FacePos,Yaw);
						AddInst(Cover.Leaf[(Style+3)%6],FacePos,Yaw+180.);
					}
					Layered.Bay(FacePos,Yaw,GridUnitCm,WallHeightCm,C,d,true,true,false,true);
				}
				continue;
			}

			// The hidden doorway owns two complete faces on either outer lane.
			const int32 HpOutDirY = (Layout.HiddenPassage.LaneIndex == 0) ? -1 : +1;
			const bool bIsHiddenPassageOpening = Layout.HiddenPassage.bValid
				&& C.Y == Layout.HiddenPassage.EdgeCellY
				&& (C.X == Layout.HiddenPassage.DoorX0 || C.X == Layout.HiddenPassage.DoorX0 + 1)
				&& Dir4[d].X == 0 && Dir4[d].Y == HpOutDirY;

			if (bIsHiddenPassageOpening)
			{
				AddInst(HWallTop, CorePos + FVector(0.,0.,WallHeightCm), Yaw);
				const uint32 Salt = HashCombine(GetTypeHash(C),uint32(Layout.Seed)^0x53ab21u);
				if (!HHP_Return)
				{
					AddInst(HWallCore, CorePos + FVector(0.,0.,640.), Yaw, FVector(1.,1.,(WallHeightCm-640.)/WallHeightCm));
					AddInst((Salt&1u) ? HCladB : HCladA, FacePos + FVector(0.,0.,640.), Yaw);
				}
				if (bIsDedicatedServer) continue;
				Layered.Bay(FacePos,Yaw,GridUnitCm,WallHeightCm,C,d,true,true,false,true);
				const FVector Axis(-DY,DX,0.);
				const double Side = ((FacePos-Layout.HiddenPassage.PortalWorldLocation) | Axis)>0. ? 1. : -1.;
				if (bCoverReady)
				{
					const int32 Variant = (Side>0. ? 3 : 0)+int32(Salt%3u);
					const double Bottom = HHP_Return ? 465. : 643.;
					Cover.Plant(Cover.Leaf[Variant],FacePos+FVector(0.,0.,Bottom),Yaw,1.,WallHeightCm-Bottom);
					if (HHP_Return)
					{
						// PlanA53/build.py bevel: (62.3,260) to (-15.7,312) cm.
						// Anchor the root plane behind the sloped face on both sides.
						const double Tilt = Yaw + Side*FMath::RadiansToDegrees(FMath::Atan2(78.,52.));
						const FVector Mid = Layout.HiddenPassage.PortalWorldLocation + FVector(DX,DY,0.)*23.3 + Axis*(Side*286.);
						Cover.Flank(Mid+FRotator(0.,Tilt,0.).Vector()*15.7,Tilt,89.,Salt,392.);
					}
				}
				if (Vines.bEnabled)
				{
					// Keep even the longest tip above the twin spires and the eye.
					FRandomStream LocalVines{int32(Salt)};
					int32 Previous = -1;
					const FVector TopLeft = FacePos - Axis*160. + FVector(0.,0.,WallHeightCm);
					Vines.Hang(LocalVines,TopLeft,Yaw,320.,LocalVines.FRandRange(84.f,235.f),Side>0. ? 2 : 0,Previous,445.,18.);
					Vines.Hang(LocalVines,TopLeft,Yaw,320.,Side>0. ? 65. : 252.,3,Previous,177.,38.);
				}
				continue;
			}

			AddInst(HWallCore, CorePos, Yaw);
			AddInst(HWallTop, CorePos + FVector(0.0, 0.0, WallHeightCm), Yaw);
			const FVector N(DX,DY,0.);
			const FVector Along(-DY,DX,0.);
			const auto Span = Cuts.Resolve(Layout.CellOwner,C,Dir4[d],FacePos,Along);
			const double Width = GridUnitCm-Span.Start-Span.End;
			const FVector At = FacePos+Along*(.5*(Span.Start-Span.End));
			const bool bRoom = Layout.Rooms.IsValidIndex(Pair.Value);
			const bool bNear = Span.bKeepClear || IsNearPortal(FacePos,540.);
			const bool bCorridor = Pair.Value<=-2 && !Span.bReturn && !IsNearPortal(FacePos,240.);
			// The A22 shaft is 76 cm wide, the broadest capital 113 cm. Keep
			// 62 cm clear on each side, and put the back inside the wall core.
			const bool bPier = bCorridor && HPilaster && !bNear && FMath::Abs(C.X+C.Y)%3==1;
			if (!bIsDedicatedServer)
			{
				const bool bTrial = d==TrialFace && Pair.Value==TrialNode && C.X>=TrialStart && C.X<TrialStart+3;
				if (bKeepReference && !bTrial) AddInst(WallRun,At,Yaw,FVector(1.,Width/GridUnitCm,1.));
				if (bCoverReady) Cover.Wall(At,Yaw,Width,C,d,Span,bPier,bNear);
				Vines.Collect(At,d,Width,WallHeightCm,bRoom,bPier);
				if (bRoom && Layout.Rooms[Pair.Value].ThemeId==TEXT("HM_Theme_WhisperGarden") && !Span.bReturn)
				{
					RoseWalls.Collect(At,d,Width,WallHeightCm);
				}
				const FVector Vertex = FacePos+Along*(GridUnitCm*.5);
				if (Span.bInner) AddInst(InsideTurn,Vertex,Yaw);
				if (Span.bOuter) AddInst(OutsideTurn,Vertex,Yaw);
				(bTrial ? TrialLayers : Layered).Bay(At,Yaw,Width,WallHeightCm,C,d,bRoom,bNear,bPier);
				if (!Span.bReturn && !bPier)
				{
					const bool bSplit = bRoom && Layout.Rooms[Pair.Value].Role==TEXT("divergence_hub");
					Garden.Wall(C,d,At-N*19.,Yaw,MudCells.Contains(C),bNear,bSplit);
				}
			}
			if (bCorridor)
			{
				const FVector Kerb=At-N*HedgeMazeGardenArt::FWallCuts::FaceInset;
				if (bPier)
				{
					AddInst(HPilaster,FacePos+N*2.,Yaw);
					// Meet the 104 cm plinth at its sides. No buried full-width kerb.
					const double Free=Width*.5-52.;
					for (double Side : {-1.,1.})
						AddInst(HCurb,Kerb+Along*(Side*(52.+Free*.5)),Yaw+180.,FVector(1.,Free/GridUnitCm,1.));
				}
				else AddInst(HCurb,Kerb,Yaw+180.,FVector(1.,Width/GridUnitCm,1.));
			}
		}

		// Seal diagonal corner pockets so ZERO light leaks occur at outer corners or corridor elbows!
		for (int32 sx : {-1, 1})
		{
			for (int32 sy : {-1, 1})
			{
				const FIntPoint Diag(C.X + sx, C.Y + sy);
				if (Layout.CellOwner.Contains(Diag))
				{
					continue;
				}
				const bool bOccX = Layout.CellOwner.Contains(FIntPoint(C.X + sx, C.Y));
				const bool bOccY = Layout.CellOwner.Contains(FIntPoint(C.X, C.Y + sy));
				if (bOccX == bOccY) // Both empty (outer corner) OR both occupied (inner concave elbow)!
				{
					const int32 VX = (sx > 0) ? (C.X + 1) : C.X;
					const int32 VY = (sy > 0) ? (C.Y + 1) : C.Y;
					const FIntPoint QKey(VX * 4 + (sx > 0 ? 1 : 0), VY * 4 + (sy > 0 ? 1 : 0));
					if (!SealedCornerQuads.Contains(QKey))
					{
						SealedCornerQuads.Add(QKey);
						const FVector CornerPos = GridPointToWorld(double(VX), double(VY), 0.0) + FVector(sx * 80.0, sy * 80.0, 0.0);
						// Concave elbows recess -12.5 cm behind HWallEnd (scale 0.90) so inner boxwood foliage is 100% unburied!
						AddInst(HCornerCore, CornerPos, 0.0, (bOccX && bOccY) ? FVector(0.90, 0.90, 1.0) : FVector::OneVector);
						AddInst(HWallTop, CornerPos + FVector(0.0, 0.0, WallHeightCm), 0.0, FVector(1.0, 0.50, 1.0));
						// Only the inset core and cap belong here. The positive
						// incident edge already supplied the continuous turn.
					}
				}
			}
		}
	}

	// -------------------------------------------------------------------------
	// 3) PORTAL ARCHWAYS (Cheek Walls + V8 Gate Pillars + V11.1 Vine Arches + Studio Lanterns + Managed Lights!)
	// -------------------------------------------------------------------------
	for (const FMazePortal& P : Layout.Portals)
	{
		const FVector Fwd(P.OutwardNormal.X, P.OutwardNormal.Y, 0.0);
		const FVector Right(-Fwd.Y, Fwd.X, 0.0);
		const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(Fwd.Y, Fwd.X));

		const bool bClosed = Layout.Rooms.IsValidIndex(P.RoomNodeId) &&
			(Layout.Rooms[P.RoomNodeId].ThemeId==TEXT("HM_Theme_ObsidianSundial") || IsSpring(Layout.Rooms[P.RoomNodeId]));
		const bool bDock = P.CorridorId<0;
		AddInst(bClosed ? ClosedPortal : (bDock ? DockPortalSkin : OpenPortal),P.WorldCenter,Yaw);
		if (bCoverReady) Cover.Portal(P.WorldCenter,Fwd,Yaw,Cuts.Key(P.WorldCenter),bClosed,bDock);
		Vines.Portal(P.WorldCenter,Fwd,Yaw,Cuts.Key(P.WorldCenter),bClosed,bDock);
		for (double Side : {-1.0, 1.0})
		{
			// Only the sealed courts need full-height cheeks. The ordinary
			// portal has a low, narrow infill behind the lantern pillar which
			// blends into the unbroken corridor plane above the stone.
			const FVector Cheek = P.WorldCenter+Right*(Side*298.);
			if (bClosed)
			{
				AddInst(HCheekCore,Cheek+Fwd*80.,Yaw,FVector(1.,.90,1.));
				AddInst(HWallTop,Cheek+Fwd*80.+FVector(0.,0.,WallHeightCm),Yaw,FVector(1.,.25,1.));
			}
			else if (bDock)
			{
				// The fixed walk ends 80 cm behind the hub datum. Match its
				// 249.3 cm inside face, keeping the blocker inside the curved hedge.
				AddInst(HCheekCore,P.WorldCenter+Right*(Side*299.)+Fwd*50.,Yaw,FVector(.42,.79,.354));
			}
			else AddInst(HCheekCore,Cheek+Fwd*17.,Yaw,FVector(.39,.89,.354));
			if (!bIsDedicatedServer)
			{
				const FVector Rim=P.WorldCenter+Right*Side*(bClosed?160.:312.);
				Layered.Bay(Rim,Yaw,bClosed?320.:40.,WallHeightCm,Cuts.Key(Rim),0,true,true,false,true);
				if (!bDock)
				{
					const FVector Shoulder=P.WorldCenter+Fwd*126.+Right*Side*320.;
					Layered.Bay(Shoulder,Yaw+Side*90.,148.,WallHeightCm,Cuts.Key(Shoulder),1,false,true,false,true);
				}
			}

			// Sculpted V8 Gate Pillar facing into room (front lantern face = -X local -> aligns with -Fwd!)
			const FVector PillarPos = P.WorldCenter + Right * (Side * 222.0);
			AddInst(HPillar, PillarPos, Yaw);

			// Studio Village Lantern + CAD Wrought-Iron Scrollwork Bracket on Room-facing side
			const FVector LanPos = PillarPos - Fwd * 50.5 + FVector(0.0, 0.0, 262.0);
			AddInst(HBracket, LanPos, Yaw);
			AddInst(HLanternLit, LanPos - Fwd * 40.0 + FVector(0.0, 0.0, -27.5), Yaw, FVector(0.80));
		}

		// V11.1 Concept-Art Uniform Woven Vine Arch + Non-Plastic Graduated Hanging Castle Ivy!
		// The eastern threshold keeps the existing portal footprint, pillars, lights and gate logic.
		const bool bCourtExit = Layout.Rooms.IsValidIndex(P.RoomNodeId)
			&& Layout.Rooms[P.RoomNodeId].Role == TEXT("convergence_hub") && Fwd.X > .99;
		auto* Tracery = bCourtExit ? GetOrCreateHism(TEXT("HISM_HC_Arch"), TEXT("hc3_arch"),
			false, true, true, 18000.f) : nullptr;
		if (Tracery)
		{
			AddInst(Tracery, P.WorldCenter, Yaw);
		}
		else
		{
			AddInst(HVineArch, P.WorldCenter, Yaw);
			AddInst(HVineIvy,  P.WorldCenter, Yaw);
		}
		if (!bIsDedicatedServer && Layout.Rooms.IsValidIndex(P.RoomNodeId)
			&& Layout.Rooms[P.RoomNodeId].ThemeId==TEXT("HM_Theme_WhisperGarden"))
		{
			auto* Crown=GetOrCreateHism(TEXT("wg3_Crown"),TEXT("wg3_Crown"),false,false,true,5600.f);
			// Match the existing V11 elliptic vine arch, not the stone gate pillars.
			FRandomStream Garland{int32(HashCombineFast(GetTypeHash(Cuts.Key(P.WorldCenter)),uint32(Layout.Seed)^0x47a013u))};
			const int32 ThinEnd=Garland.RandRange(0,1) ? -2 : 2;
			for (int32 J=-2;J<=2;++J)
			{
				const double A=J*.48+Garland.FRandRange(-.094f,.094f);
				const FVector Root=P.WorldCenter-Fwd*15.+Right*(196.*FMath::Sin(A))
					+FVector(0.,0.,378.+148.*FMath::Cos(A));
				const double Roll=FMath::RadiansToDegrees(FMath::Atan2(148.*FMath::Sin(A),196.*FMath::Cos(A)));
				const double Reach=Garland.FRandRange(.78f,1.12f)*(J==ThinEnd ? .66 : 1.);
				const double Drape=Garland.FRandRange(.70f,1.07f)*(J==0 ? .8 : 1.);
				const double Lean=Garland.FRandRange(-8.f,8.f);
				if(Crown) Crown->AddInstance(FTransform(FRotator(0.,Yaw,Roll+Lean),Root,FVector(1.,Reach,Drape)),true);
			}
		}

		if (bClosed)
		{
			// The V37 core owns gate collision. All visible arch surfaces are
			// on the single fitted mesh, including the corridor side.
			AddInst(GetOrCreateHism(TEXT("HISM_SundialArchHeader"),TEXT("sundial_arch_header"),true,true,false,22000.f),P.WorldCenter,Yaw);
			AddInst(SpringIvy,P.WorldCenter,Yaw);
			AddInst(SpringIvy,P.WorldCenter+Fwd*WallThicknessCm,Yaw+180.);
			for (double Side : {-1.,1.})
				AddInst(HWallTop,P.WorldCenter+Right*(125.*Side)+Fwd*80.+FVector(0.,0.,WallHeightCm),Yaw,FVector(1.,250./GridUnitCm,1.));
		}

		// Shadowless distance-hibernated warm amber portal sconce light (client-only!)
		if (!bIsDedicatedServer)
		{
			UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
			Light->SetupAttachment(GeneratorRoot);
			Light->SetMobility(EComponentMobility::Movable);
			Light->SetWorldLocation(P.WorldCenter - Fwd * 95.0 + FVector(0.0, 0.0, 275.0));
			Light->bUseInverseSquaredFalloff = false;
			Light->IntensityUnits = ELightUnits::Unitless;
			Light->LightFalloffExponent = 6.8f;
			// Keep the doorway beyond the lamps legible through the existing low fog.
			Light->SetIntensity(P.bCrossRoute ? 7.2f : 8.6f);
			Light->SetAttenuationRadius(930.0f);
			// Cross-route shortcut corridors get subtle eerie misty-teal lantern tint to telegraph alternate paths!
			Light->SetLightColor(P.bCrossRoute ? FColor(168, 224, 214, 255) : FColor(255, 192, 128, 255));
			ConfigureManagedPointLight(Light, 4800.0f, 800.0f, 0.0f);
			Light->RegisterComponent();
			ManagedSconceLights.Add(Light);
		}
	}

	// -------------------------------------------------------------------------
	if (!RoseWalls.Pieces.IsEmpty())
	{
		// Only the extra ivy woven into T5 uses the hedge spray finish. Give
		// these cuttings their own pools so the shared maze runners keep theirs.
		HedgeMazeGardenArt::FVineRuns WallIvy;
		WallIvy.bEnabled = Vines.bEnabled;
		WallIvy.bShade = Vines.bShade;
		WallIvy.Seed = Layout.Seed;
		if (WallIvy.bEnabled)
		{
			// FWalls::Dress requests leaders and forks (families 0 and 2).
			for (int32 Style : {0,1,2,3,8,9,10,11})
			{
				const FName Key(*FString::Printf(TEXT("HISM_WhisperIvy%d"),Style));
				const FString MeshId = FString::Printf(TEXT("ivy50_%d"),Style);
				auto* IvyPool = GetOrCreateHism(Key,MeshId,false,false,true,5650.f,TEXT("wall_sprigs49"));
				if (IvyPool) IvyPool->bAutoRebuildTreeOnInstanceChanges = false;
				WallIvy.Pools[Style] = IvyPool ? IvyPool : Vines.Pools[Style];
			}
		}
		RoseWalls.Plant(Layout.Seed, WallIvy, [this](const FString& Id)
		{
			// The R5 mesh carries the wall finish only on leaf faces.
			return GetOrCreateHism(FName(*Id),Id,false,false,true,5650.f);
		});
		// Preserve the same contact shade and plant count on the receiver.
		for (auto& Line : WallIvy.Lines)
			Vines.Lines.FindOrAdd(Line.Key).Append(MoveTemp(Line.Value));
		Vines.Placed += WallIvy.Placed;
	}
	Vines.Finish();
	if (Vines.bEnabled)
	{
		if (Vines.bShade)
		{
			for (int32 I=0; I<HedgeMazeGardenArt::FWallCover::NumStyles; ++I)
				Vines.BindShade(Cover.Body[I],I);
			Vines.Lines.Reset();
		}
		UE_LOG(LogHedgeMazeGen, Display, TEXT("[HedgeMazeGen] V51 seed=%d ivySections=%d ivyGroups=%d contact=%d"), Layout.Seed,Vines.Strips.Num(),Vines.Placed,int32(Vines.bShade));
	}

	// 4) Room centerpieces. Full-height perimeter detailing stays botanical.
	// -------------------------------------------------------------------------
	const auto PlaceCourtBraziers = [&](const FVector& RoomCenter, FVector2D Offset)
	{
		for (double Side : {-1., 1.})
		{
			// Match the imported FBX handedness and Blender camera conversion (+X, -Y, +Z).
			const FVector Base = RoomCenter + FVector(Offset.X*Side, Offset.Y*Side, .8);
			AddInst(HOssCryptBrazier, Base, -Side*5.73, FVector(1.08));
			if (bIsDedicatedServer || !HOssCryptBrazier) continue;
			AddFireAt(Base + FVector(0.,0.,116.64), .735);
			auto* Lamp = NewObject<UPointLightComponent>(this);
			Lamp->SetupAttachment(GeneratorRoot);
			Lamp->SetMobility(EComponentMobility::Movable);
			Lamp->SetWorldLocation(Base + FVector(0.,0.,161.));
			Lamp->bUseInverseSquaredFalloff = false;
			Lamp->IntensityUnits = ELightUnits::Unitless;
			ConfigureManagedPointLight(Lamp);
			HedgeCourtLight::Bind(*Lamp, HedgeCourtLight::Brazier, LastGardenHour);
			Lamp->RegisterComponent();
			ManagedSconceLights.Add(Lamp);
		}
	};

	// Build centrepieces from the selected theme identity on both slots of each lane.
	// -------------------------------------------------------------------------
	for (const FMazeRoom& R : Layout.Rooms)
	{
		if (!R.bBuiltByGenerator)
		{
			continue;
		}
		const FVector RoomCenter = GridPointToWorld(0.5 * (R.Rect.X0 + R.Rect.X1), 0.5 * (R.Rect.Y0 + R.Rect.Y1), 0.0);


		// Role-specific architectural centerpieces (V18: ZERO steel braziers, approved live fire in Stone Urns, non-repetitive compositions!)
		// Cool, diffuse skylight reflected off the exposed cornices. Keep the
		// sheltered ground and warm portal sconces below the falloff. No fog injection.
		if (!bIsDedicatedServer && (R.Role == TEXT("divergence_hub") || R.Role == TEXT("convergence_hub")
			|| R.Role == TEXT("fixed_theme_1") || R.Role == TEXT("fixed_theme_2") || R.Role == TEXT("stage_boss")))
		{
			const bool bPair = R.Role == TEXT("divergence_hub") || R.Role == TEXT("stage_boss");
			for (int32 i = 0; i < (bPair ? 2 : 1); ++i)
			{
				const double Side = bPair ? (i ? 1. : -1.) : ((R.Rect.X0 & 1) ? 1. : -1.);
				const double X = R.Rect.Width() * GridUnitCm * .5 - 363.;
				const double Y = Side * (R.Rect.Height() * GridUnitCm * .5 - (i ? 510. : 426.));
				auto* Bounce = NewObject<UPointLightComponent>(this);
				Bounce->SetupAttachment(GeneratorRoot);
				Bounce->SetMobility(EComponentMobility::Movable);
				Bounce->SetWorldLocation(RoomCenter + FVector(X, Y, WallHeightCm - (i ? 154. : 38.)));
				Bounce->bUseInverseSquaredFalloff = false;
				Bounce->IntensityUnits = ELightUnits::Unitless;
				Bounce->LightFalloffExponent = 6.8f;
				Bounce->SetIntensity(i ? 3.35f : 4.65f);
				Bounce->SetAttenuationRadius(1220.f);
				Bounce->SetSpecularScale(.20f);
				Bounce->SetLightColor(FColor(170,202,234));
				ConfigureManagedPointLight(Bounce);
				Bounce->RegisterComponent();
				ManagedSconceLights.Add(Bounce);
			}
		}
		if (R.Role == TEXT("divergence_hub"))
		{
			AddInst(HFont, RoomCenter, 0.0, FVector(1.20));
			if (!bIsDedicatedServer && HFont && GetWorld()->IsGameWorld())
			{
				if (auto* FX=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>()) FX->RegisterWaterSurface(HFont);
			}
			if (!bIsDedicatedServer)
			{
				// Tight cool reflection on the font and inlay. Do not wash out the three exits.
				auto* FontLight = NewObject<UPointLightComponent>(this);
				FontLight->SetupAttachment(GeneratorRoot);
				FontLight->SetMobility(EComponentMobility::Movable);
				FontLight->SetWorldLocation(RoomCenter + FVector(-112.0, -58.0, 316.0));
				FontLight->bUseInverseSquaredFalloff = false;
				FontLight->IntensityUnits = ELightUnits::Unitless;
				FontLight->LightFalloffExponent = 6.8f;
				FontLight->SetIntensity(2.45f);
				FontLight->SetAttenuationRadius(655.0f);
				FontLight->SetLightColor(FColor(177, 204, 225));
				ConfigureManagedPointLight(FontLight);
				FontLight->RegisterComponent();
				ManagedSconceLights.Add(FontLight);
			}
			// The braziers frame the forward approach. Keep the court centre clear.
			AddLitStoneUrn(RoomCenter + FVector(350.0, -320.0, 0.0), 1.06, true, true);
			AddLitStoneUrn(RoomCenter + FVector(350.0,  320.0, 0.0), 1.06, true, true);

			// Mirror two benches along each end bed. Leave room for the curb and
			// windrows behind the seat. Scatter() below reads both feet from each transform.
			const double BenchInsetCm = 96.0;
			const double BenchX = (0.5 * R.Rect.Width() - 1.0) * GridUnitCm - BenchInsetCm;
			const double BenchY = 0.25 * R.Rect.Height() * GridUnitCm;
			for (double SideY : {-1.0, 1.0})
			{
				AddInst(HBench, RoomCenter + FVector(-BenchX, SideY * BenchY, 0.0), 0.0);
				AddInst(HBench, RoomCenter + FVector( BenchX, SideY * BenchY, 0.0), 180.0);
			}
		}
		else if (R.Role == TEXT("convergence_hub"))
		{
			const double HalfY = double(R.Rect.Height()) * GridUnitCm * 0.5;
			// R2 is already full size. Keep a single server-authoritative collision body under the stone.
			auto* Spire = GetOrCreateHism(TEXT("HISM_HC_Spire"), TEXT("hc3_spire"), true, true, false, 19000.f);
			if (Spire) AddInst(Spire, RoomCenter, 0.);
			else AddInst(HObelisk, RoomCenter, 0., FVector(1.22));

			if (!bIsDedicatedServer && Spire)
			{
				AddInst(GetOrCreateHism(TEXT("HISM_HC_Plumb"), TEXT("hc3_plumb"), false, true, true, 15500.f),
					RoomCenter + HedgeCourtBind::Plumb, 0.);
				for (int32 Side = 0; Side < 2; ++Side)
				{
					const FString* Path = CatalogMeshPaths.Find(Side == 0 ? TEXT("hc3_silk_l") : TEXT("hc3_silk_r"));
					if (Path) HedgeConfluenceSilk::Install(this, LoadObject<UStaticMesh>(nullptr, **Path), RoomCenter, Side);
				}

				// The lateral and boss portal centres are fixed. The centre lane can end up to two
				// cells off axis. Pick its inlet from the solved mouth, without consuming any layout RNG.
				int32 WestSlot = 2;
				for (const FMazePortal& Gate : Layout.Portals)
				{
					if (Gate.RoomNodeId == R.NodeId && Gate.OutwardNormal.X < -.99)
					{
						WestSlot = FMath::Clamp(2 + FMath::RoundToInt((Gate.WorldCenter.Y - RoomCenter.Y)/GridUnitCm),0,4);
						break;
					}
				}
				AddInst(GetOrCreateHism(TEXT("HISM_HC_Compass"), TEXT("hc3_inlay"), false, false, true, 14000.f), RoomCenter, 0.);
				const FString West = FString::Printf(TEXT("hc3_west_%d"), WestSlot);
				AddInst(GetOrCreateHism(FName(*West), West, false, false, true, 14000.f), RoomCenter, 0.);
			}
			// Guard the east exit, leaving the circle open for sidestepping.
			for (double Side : {-1.,1.})
			{
				AddLitStoneUrn(RoomCenter + FVector(876., Side*332., 0.), 1.08, true);
			}
			AddInst(HMonument, RoomCenter + FVector(0.0, -(HalfY - 78.0), 0.0), -90.0);
			AddInst(HMonument, RoomCenter + FVector(0.0,  (HalfY - 78.0), 0.0),  90.0);
		}
		else if (R.Role == TEXT("fixed_theme_1") || R.Role == TEXT("fixed_theme_2"))
		{
			if (R.ThemeId == TEXT("HM_Theme_BriarCloister"))
			{
				using namespace HedgeBriarCourt;
				const FSequence Sequence(Layout.Seed);
				FRandomStream GardenTrim{int32(uint32(Layout.Seed)^0xbc1408daU)};
				auto Part = [this](const TCHAR* Family,int32 Variant,bool bSolid)
				{
					const FString Id=FString::Printf(TEXT("bc1_%s_%d"),Family,Variant);
					return GetOrCreateHism(FName(*Id),Id,bSolid,bSolid,!bSolid,bSolid?17500.f:7900.f);
				};
				auto LightAt = [&](const FVector& Pos,bool bStone)
				{
					auto* Lamp=NewObject<UPointLightComponent>(this);
					Lamp->SetupAttachment(GeneratorRoot);
					Lamp->SetMobility(EComponentMobility::Movable);
					Lamp->SetWorldLocation(Pos);
					Lamp->bUseInverseSquaredFalloff=false;
					Lamp->IntensityUnits=ELightUnits::Unitless;
					Lamp->LightFalloffExponent=5.6f;
					Lamp->SetIntensity(bStone?2.25f:4.35f);
					Lamp->SetAttenuationRadius(bStone?495.f:684.f);
					Lamp->SetLightColor(bStone?FColor(132,196,160):FColor(255,193,129));
					ConfigureManagedPointLight(Lamp,5200.f,750.f,0.f);
					Lamp->RegisterComponent();
					ManagedSconceLights.Add(Lamp);
				};
				// A low octagonal basin. Its receding floor and water occupy separate slots.
				AddInst(GetOrCreateHism(TEXT("HISM_BC1_Font"),TEXT("bc1_font"),true,true,false,15500.f),RoomCenter,0.);
				if (!bIsDedicatedServer)
				{
					AddInst(GetOrCreateHism(TEXT("HISM_BC1_Band"),TEXT("bc1_band"),false,false,true,8700.f),RoomCenter,0.);
					if (auto* Pool=GetOrCreateHism(TEXT("HISM_BC1_Water"),TEXT("bc1_water"),false,false,true,15500.f))
					{
						AddInst(Pool,RoomCenter,0.);
						ClearwaterRain::Apply(Pool,0);
						if (GetWorld()->IsGameWorld())
							if (auto* FX=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>()) FX->RegisterWaterSurface(Pool);
					}
					LightAt(RoomCenter+FVector(0.,0.,WaterZ+99.),true);
				}
				// Replacing the two generic urns must not shift the later rooms' fire phases.
				LitUrnSerial+=2;
				for (int32 Row=0;Row<2;++Row)
				{
					const double Side=Row==0?-1.:1.;
					const double Yaw=Row==0?0.:180.;
					const FVector Inward(0.,-Side,0.);
					for (int32 I=0;I<=Bays;++I)
					{
						const FVector Foot=RoomCenter+FVector((I-2)*Pitch,Side*RowY,0.);
						const int32 Style=Sequence.At(Row,I);
						AddInst(Part(TEXT("pier"),Style,true),Foot,Yaw);
						if (I<Bays)
							AddInst(Part(TEXT("arch"),Style,true),Foot+FVector(Pitch*.5,0.,SpringZ),Yaw);
						if (bIsDedicatedServer) continue;

						// The two midpoints are reserved for the later cross-court structure.
						if (I==1 || I==3)
						{
							const FVector Bracket=Foot+Inward*31.+FVector(0.,0.,266.);
							AddInst(HBracket,Bracket,Side*90.);
							const FVector Lantern=Bracket+Inward*40.-FVector(0.,0.,27.5);
							AddInst(HLanternLit,Lantern,Side*90.,FVector(.80));
							LightAt(Lantern+Inward*13.,false);
						}
						if (I==0 || I==Bays)
						{
							AddInst(Part(TEXT("thorns"),Style,false),Foot,Yaw);
							if ((I==0)==(Row==0))
							{
								// Keep the two independently modelled flower sprays in separate instance pools.
								const FString CrownId=FString::Printf(TEXT("bc2_crown_%d"),Row);
								auto* Garland=GetOrCreateHism(FName(*CrownId),CrownId,false,false,true,7500.f);
								AddInst(Garland,Foot+Inward*42.+FVector(0.,0.,SpringZ-17.),Side*90.,FVector(1.04));
							}
							const FVector Wax=Foot+Inward*99.+FVector(I==0?-26.:26.,0.,0.);
							AddInst(HOssVotiveCandles,Wax,Yaw,FVector(.87));
						}
						if (I!=2)
						{
							auto* Petals=GetOrCreateHism(TEXT("HISM_BC1_Petals"),TEXT("bc2_petals"),
								false,false,true,2540.f);
							AddInst(Petals,Foot+Inward*93.,GardenTrim.FRandRange(-34.f,34.f),FVector(.92));
							auto* Fern=GetOrCreateHism(TEXT("herb_swordfern"),TEXT("herb_swordfern"),false,false,true,3650.f);
							AddInst(Fern,Foot-Inward*69.-FVector(0.,0.,1.4),GardenTrim.FRandRange(0.f,360.f),FVector(.85));
						}
					}
				}
			}
			else if (IsSpring(R))
			{
				AddInst(SpringSteps, RoomCenter, 0.);
				AddInst(SpringFont, RoomCenter, 0.);
				AddInst(GetOrCreateHism(TEXT("HISM_SpringRose"), TEXT("spring_rose"), false, false, true, 12000.f, TEXT("spring_limestone")), RoomCenter, 0.);
				AddInst(GetOrCreateHism(TEXT("HISM_SpringBank"), TEXT("spring_bank"), false, true, true, 5500.f, TEXT("spring_limestone")), RoomCenter, 0.);
				AddInst(GetOrCreateHism(TEXT("HISM_SpringFlow"), TEXT("spring_flow"), false, false, true, 7000.f, TEXT("spring_streams")), RoomCenter, 0.);
				AddInst(GetOrCreateHism(TEXT("HISM_SpringAutumn"), TEXT("spring_autumn"), false, false, true, 5800.f), RoomCenter, 0.);
				PlaceCourtBraziers(RoomCenter, FVector2D(409.,565.));
				if (!bIsDedicatedServer)
				{
					// One registered surface per elevation, each with its own world transform and MID.
					// The doors can shift a full cell. Position glints from the solved sconces,
					// in room space, so the same shader also works in the outer two lanes.
					auto BindSpring = [&](UMaterialInstanceDynamic* Material)
					{
						if (!Material) return;
						Material->SetVectorParameterValue(TEXT("SpringOrigin"), FLinearColor(RoomCenter.X, RoomCenter.Y, RoomCenter.Z, 1.f));
						int32 SocketIndex = 0;
						for (const FMazePortal& Socket : Layout.Portals)
						{
							if (!Layout.Rooms.IsValidIndex(Socket.RoomNodeId) || &Layout.Rooms[Socket.RoomNodeId] != &R) continue;
							const FVector D = Socket.WorldCenter - RoomCenter;
							Material->SetVectorParameterValue(SocketIndex == 0 ? TEXT("SpringGateA") : TEXT("SpringGateB"),
								FLinearColor(D.X, D.Y, Socket.OutwardNormal.X, Socket.OutwardNormal.Y));
							if (++SocketIndex == 2) break;
						}
					};
					if (SpringPaving) BindSpring(SpringPaving->CreateDynamicMaterialInstance(0));
					auto AddWater = [&](const TCHAR* Key, double Height)
					{
						const FString* Path = CatalogMeshPaths.Find(Key);
						UStaticMesh* Mesh = Path ? LoadObject<UStaticMesh>(nullptr, **Path) : nullptr;
						if (!Mesh)
						{
							UE_LOG(LogHedgeMazeGen, Warning, TEXT("Missing T3 water surface %s"), Key);
							return;
						}
						auto* Surface = NewObject<UStaticMeshComponent>(this);
						Surface->SetupAttachment(GeneratorRoot);
						Surface->SetMobility(EComponentMobility::Movable);
						Surface->SetStaticMesh(Mesh);
						if (const FString* WaterPath = CatalogMaterialPaths.Find(Height < 0. ? TEXT("spring_clearwater") : TEXT("spring_cup")))
						{
							if (auto* WaterMat = LoadObject<UMaterialInterface>(nullptr, **WaterPath))
							{
								Surface->SetMaterial(0,ClearwaterSamples::Surface(Height<0. ? TEXT("MI_CW2_Spring") : TEXT("MI_CW2_Cup"),WaterMat));
							}
						}
						Surface->SetWorldLocation(RoomCenter + FVector(0.,0.,Height));
						Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
						Surface->SetGenerateOverlapEvents(false);
						Surface->SetCanEverAffectNavigation(false);
						Surface->SetCastShadow(false);
						Surface->SetVisibleInRayTracing(false);
						Surface->bAffectDistanceFieldLighting=false;
						Surface->bReceivesDecals=false;
						Surface->SetCullDistance(ClearwaterSamples::Enabled() ? 18500.f : 12000.f);
						Surface->RegisterComponent();
						SpringWater.Add(Surface);
						if (auto* FX = GetWorld()->GetSubsystem<URiverPilotFXSubsystem>()) FX->RegisterWaterSurface(Surface);
						auto* WaterMID = Cast<UMaterialInstanceDynamic>(Surface->GetMaterial(0));
						BindSpring(WaterMID ? WaterMID : Surface->CreateDynamicMaterialInstance(0));
					};
					AddWater(TEXT("spring_pool"), -32.1);
					AddWater(TEXT("spring_bowl"), 101.5);
				}
			}
			else if (R.ThemeId == TEXT("HM_Theme_CanopyRest"))
			{
				// The camera approaches along +X. Keep the door-to-door axis clear of both the plinth and the long bough.
				constexpr double RestYaw = 75.0;
				constexpr double RestScale = 1.12;
				const FRotator RestFacing(0., RestYaw, 0.);
				const FVector RestOrigin = RoomCenter + FVector(52., -455., -1.7);
				const FVector RestSize(RestScale);
				auto* SolidRest = GetOrCreateHism(TEXT("HISM_CanopyBed"), TEXT("rest8_bed"), true, true, false, 14500.f);
				AddInst(SolidRest, RestOrigin, RestYaw, RestSize);
				// Two low seats flank a break in the far planting. Reserve a clear cross-passage in the middle.
				// Keep the original furniture for older catalogs and for all other rooms.
				auto* RestBench = GetOrCreateHism(TEXT("HISM_CanopyBench"), TEXT("rest8_bench"),
					true, true, false, 10000.f);
				for (double Side : {-1., 1.})
				{
					const FVector Seat = RoomCenter + FVector(Side * 371., 768., 0.);
					if (!IsNearPortal(Seat, 625.))
						AddInst(RestBench ? RestBench : HBench, Seat, -90. - Side * 14., FVector(1.14));
				}
				if (!bIsDedicatedServer && SolidRest)
				{
					// Separate raster-only stone collar and leaf LODs, all on the same local pivot.
					AddInst(GetOrCreateHism(TEXT("HISM_CanopyVerge"), TEXT("rest8_verge"),
						false, false, true, 6200.f), RestOrigin, RestYaw, RestSize);
					if (auto* Crown = GetOrCreateHism(TEXT("HISM_CanopyOak"), TEXT("rest8_leaves"),
						false, true, true, 12500.f))
					{
						Crown->SetEvaluateWorldPositionOffset(true);
						Crown->SetWorldPositionOffsetDisableDistance(4400);
						AddInst(Crown, RestOrigin, RestYaw, RestSize);
					}
					const auto AtRest = [&](double X, double Y, double H)
					{
						return RestOrigin + RestFacing.RotateVector(FVector(X,Y,0.) * RestScale) + FVector(0.,0.,1.7 + H);
					};
					// Place wax in two small groups near the roots. The cloth falls over the opposite half.
					AddInst(HOssVotiveCandles, AtRest(-209., 154., .1), 17., FVector(.80));
					AddInst(HOssVotiveCandles, AtRest(-244., 146., .1), -64., FVector(.56));
					auto* Fronds = GetOrCreateHism(TEXT("herb_swordfern"), TEXT("herb_swordfern"),
						false, false, true, 3650.f);
					AddInst(Fronds, AtRest(-283., -52., -1.5), 149., FVector(.76));
					AddInst(Fronds, AtRest(-278., -91., -1.5), 216., FVector(.49));
					AddInst(Fronds, AtRest(-185., -141., -1.5), 41., FVector(.58));
					// The shared A22 leaf drift subtracts local position to recover the source; only translate.
					AddInst(Garden.Windfall, AtRest(-96., 21., 262.), 0.);
				}
			}
			else if (R.ThemeId == TEXT("HM_Theme_BrokenWingCourt"))
			{
				// +X is the through route. Leave the middle clear for arrivals from either lane end.
				const FVector Plinth = RoomCenter + FVector(-30., -356., 0.);
				const FVector Wing = RoomCenter + FVector(-119., 205., 0.);
				auto PlaceRaven = [&](const TCHAR* Pool, const TCHAR* Key, const FVector& Where, double Heading, bool Solid)
				{
					auto* Part = GetOrCreateHism(FName(Pool), Key, Solid, true, !Solid, 18000.f);
					if (Part) AddInst(Part, Where, Heading);
				};
				// Separate raster-only relief paving from the Nanite carving. One UCX stays on the bedding.
				const bool bSplitStone = CatalogMeshPaths.Contains(TEXT("raven7_bedding"))
					&& CatalogMeshPaths.Contains(TEXT("raven7_paving"));
				PlaceRaven(TEXT("HISM_RavenPlinth"), bSplitStone ? TEXT("raven7_bedding") : TEXT("raven7_plinth"), Plinth, 0., true);
				if (bSplitStone && !bIsDedicatedServer)
					PlaceRaven(TEXT("HISM_RavenPaving"), TEXT("raven7_paving"), Plinth, 0., false);
				PlaceRaven(TEXT("HISM_Raven"), TEXT("raven7_body"), Plinth + FVector(0.,0.,112.), 104., true);
				PlaceRaven(TEXT("HISM_RavenWing"), TEXT("raven7_wing"), Wing, -16., true);
				PlaceRaven(TEXT("HISM_RavenScree"), TEXT("raven7_scree"), Wing, -16., false);
			}
			else if (R.ThemeId == TEXT("HM_Theme_ObsidianSundial"))
			{
				// The V36 dial includes the pavement inlay. One origin is shared by the
				// art, collision, leaf footprint and the clearance for the near teleport.
				auto* Dial = GetOrCreateHism(TEXT("HISM_ObsidianSundial"), TEXT("sundial_hero"), true, true, false, 18000.f);
				if (Dial)
				{
					AddInst(Dial, RoomCenter, 0.);
				}
				else
				{
					UE_LOG(LogHedgeMazeGen, Warning, TEXT("[HedgeMazeGen] T6 missing sundial_hero on seed %d, using old marker."), Layout.Seed);
					AddInst(HObelisk, RoomCenter, 0., FVector(1.15));
				}
				PlaceCourtBraziers(RoomCenter, FVector2D(367.34,203.62));
			}
			else if (R.Centerpiece == TEXT("ossuary_pavilion"))
			{
				// =====================================================================
				// THEME #1: HM_Theme_Ossuary (月光骸骨庭院 · 8x6 = 25.6 x 19.2 m)
				// Full Hero Layout:
				//   - Center: 5.8m Octagonal Gothic Ossuary Altar Pavilion (open 4-arch walkable dais, raised ghostly-teal lantern)
				//   - Tactical Ring: 4x Chest-High Carved Skull-Niche Parapet Covers (+-560 X, +-350 Y) w/ 4.6m 360-deg kiting ring
				//   - N/S 25.6m Ceremonial Tomb Walls: Paired 4.5x5.4m Gothic Skull-Crypt Wall Niches embedded cleanly into hedges,
				//     framed by 9.6m pilasters, V9 Rune Wall Monuments & 4 warm amber forged-iron fire braziers
				//   - 4 Recessed Corner Grave Gardens: Cracked Gothic Sarcophagi (NW/NE/SE), weathered steles & Stone Urn (SW)
				//   - Lighting: 0 extra shadow lights (client-only distance-hibernated cold-teal center vs warm-amber wall braziers!)
				// =====================================================================
				const double HalfX = double(R.Rect.Width()) * GridUnitCm * 0.5;   // 1280 cm
				const double HalfY = double(R.Rect.Height()) * GridUnitCm * 0.5;  //  960 cm

				// Original two-step dais. The hanging lamp is lifted clear of the central crossing.
				AddInst(HOssPavilion, RoomCenter, 0.0, FVector(1.0));
				constexpr double VotiveCorner = 238.0;
				const auto BrazierOffset = [HalfY](double X, double Y)
				{
					return FVector(X * 365.0, Y * (HalfY - 175.0), 0.0);
				};

				// 2) 4 Tactical Chest-High Carved Skull-Niche Parapet Covers (5-Variant Deterministic Shuffle + Natural Micro-Jitter!)
				//    Server/Client-synced via NetworkSeed-derived ParapetRng: picks 4 unique variants from V0..V4 (0 duplicates in room!)
				//    West pair faces West entry (+90 yaw -> local +Y skulls face -X!); East pair faces East (-90 yaw -> face +X!).
				{
					FRandomStream ParapetRng(Layout.Seed ^ (R.Rect.X0 * 73856093) ^ (R.Rect.Y0 * 19349663) ^ 0x5A11C0DE);
					int32 VariantOrder[5] = { 0, 1, 2, 3, 4 };
					for (int32 i = 4; i > 0; --i)
					{
						const int32 j = ParapetRng.RandRange(0, i);
						Swap(VariantOrder[i], VariantOrder[j]);
					}

					struct FParapetSlot
					{
						FVector Offset;
						double BaseYaw;
					};
					const FParapetSlot Slots[4] = {
						{ FVector(-560.0, -350.0, 0.0),  90.0 },
						{ FVector(-560.0,  350.0, 0.0),  90.0 },
						{ FVector( 560.0, -350.0, 0.0), -90.0 },
						{ FVector( 560.0,  350.0, 0.0), -90.0 },
					};

					for (int32 s = 0; s < 4; ++s)
					{
						const int32 VarIdx = VariantOrder[s];
						UHierarchicalInstancedStaticMeshComponent* Pool = HOssParapets[VarIdx] ? HOssParapets[VarIdx] : HOssParapets[0];
						const double JitterX   = ParapetRng.FRandRange(-12.0, 12.0);
						const double JitterY   = ParapetRng.FRandRange(-14.0, 14.0);
						const double JitterYaw = ParapetRng.FRandRange(-3.5, 3.5);
						const double JitterSc  = ParapetRng.FRandRange(0.985, 1.015);
						AddInst(
							Pool,
							RoomCenter + Slots[s].Offset + FVector(JitterX, JitterY, 0.0),
							Slots[s].BaseYaw + JitterYaw,
							FVector(JitterSc)
						);
					}
				}

				// 3) North & South 25.6 m Guaranteed Ceremonial Feature Walls (zero side doors!)
				//    WallNiche depth=170cm -> center at +-898 embeds back 23cm flush into 9.6m boxwood hedge with zero gap!
				AddInst(HOssWallNiche, RoomCenter + FVector(0.0, -(HalfY - 62.0), 0.0),   0.0, FVector(1.0));
				AddInst(HOssWallNiche, RoomCenter + FVector(0.0,  (HalfY - 62.0), 0.0), 180.0, FVector(1.0));

				for (double sx : {-1.0, 1.0})
				{
					for (double sy : {-1.0, 1.0})
					{
						// Paired V9 Rune Wall Monuments flanking the tomb niches symmetrically
						AddInst(HMonument, RoomCenter + FVector(sx * 515.0, sy * (HalfY - 78.0), 0.0), (sy > 0.0) ? 90.0 : -90.0);
						// 4 Bespoke Lit Gothic Crypt Braziers (carved stone plinth + forged iron tripod + pulsing charred embers!)
						const FVector FireBase = RoomCenter + BrazierOffset(sx, sy);
						AddInst(HOssCryptBrazier, FireBase, sx * 35.0 + sy * 20.0);
						if (!bIsDedicatedServer && HOssCryptBrazier)
						{
							AddFireAt(FireBase + FVector(0., 0., 108.), .68);
						}
						// 4 Tall 5-Arm Gothic Standing Iron Candelabra flanking the N/S Skull-Crypt Wall Niches
						AddInst(HOssCandelabra, RoomCenter + FVector(sx * 248.0, sy * (HalfY - 122.0), 0.0), (sy > 0.0) ? 180.0 : 0.0);
						// 4 Melted Beeswax Votive Candle Clusters tucked organically beside the Wall Niche thresholds
						AddInst(HOssVotiveCandles, RoomCenter + FVector(sx * 165.0, sy * (HalfY - 152.0), 0.0), sx * 42.0 - sy * 18.0);
						// 4 Votive Candle Clusters grounded flush around the octagonal central Altar Pavilion step corners!
						AddInst(HOssVotiveCandles, RoomCenter + FVector(sx * VotiveCorner, sy * VotiveCorner, 0.0), (sx > 0.0 ? 45.0 : -135.0) + sy * 28.0);
						// Weathered Gothic Wrought-Iron Graveyard Fence railing edging each recessed 2x1 corner grave garden!
						AddInst(HOssGraveFence, RoomCenter + FVector(sx * (HalfX - 425.0), sy * (HalfY - 318.0), 0.0), (sy > 0.0) ? 180.0 : 0.0);
						// Layered dark boxwood shrubbery & mossy stone rubble grounding the Wall Niche & Rune Monument bases
						PlantHazel(sx > 0.0 ? 1 : 2, RoomCenter + FVector(sx * 615.0, sy * (HalfY - 58.0), 0.0), sx * 55.0 + sy * 70.0, 91., 62., .84);
						AddInst(HRubble[(sy > 0.0 ? 2 : 0)], RoomCenter + FVector(sx * 288.0, sy * (HalfY - 76.0), -2.0), sx * 95.0, FVector(0.75, 0.75, 0.65));
					}
				}

				// 4) 4 Recessed 2x1 Corner Grave Gardens (seated cleanly atop sculpted V18 dark graveyard soil!)
				AddInst(HOssSarcoph, RoomCenter + FVector(-(HalfX - 315.0), -(HalfY - 160.0), 7.5),  14.0, FVector(0.86));
				AddInst(HOssSarcoph, RoomCenter + FVector( (HalfX - 315.0), -(HalfY - 160.0), 7.5), -16.0, FVector(0.86));
				AddInst(HOssSarcoph, RoomCenter + FVector( (HalfX - 315.0),  (HalfY - 160.0), 7.5), 166.0, FVector(0.86));
				// SW grave garden: Lit Gothic Stone Urn + Sculpted Celtic Wheel-Cross + Votive Candles
				AddLitStoneUrn(RoomCenter + FVector(-(HalfX - 310.0), (HalfY - 165.0), 7.5), 1.12, false);
				AddInst(HOssGraveCross,    RoomCenter + FVector(-(HalfX - 495.0),  (HalfY - 142.0), 7.5), 168.0, FVector(1.00));
				AddInst(HOssVotiveCandles, RoomCenter + FVector(-(HalfX - 310.0),  (HalfY - 245.0), 7.5),  22.0, FVector(1.05));
				// Complementary Sculpted Celtic Wheel-Crosses flanking NW/NE/SE sarcophagi
				AddInst(HOssGraveCross, RoomCenter + FVector(-(HalfX - 535.0), -(HalfY - 138.0), 7.5),   14.0, FVector(0.96));
				AddInst(HOssGraveCross, RoomCenter + FVector( (HalfX - 535.0), -(HalfY - 138.0), 7.5),  -16.0, FVector(0.94));
				AddInst(HOssGraveCross, RoomCenter + FVector( (HalfX - 535.0),  (HalfY - 138.0), 7.5),  170.0, FVector(0.96));

				// The moon lantern marks the crossing. Warm light is confined to the four
				// offerings and the two groups of niche braziers, leaving the route readable.
				if (!bIsDedicatedServer)
				{
					auto AddCourtLight = [&](FVector Offset, const HedgeCourtLight::FProfile& Style, float Range = 4800.f, float Fade = 800.f)
					{
						auto* Light = NewObject<UPointLightComponent>(this);
						Light->SetupAttachment(GeneratorRoot);
						Light->SetMobility(EComponentMobility::Movable);
						Light->SetWorldLocation(RoomCenter + Offset);
						Light->bUseInverseSquaredFalloff = false;
						Light->IntensityUnits = ELightUnits::Unitless;
						ConfigureManagedPointLight(Light, Range, Fade);
						HedgeCourtLight::Bind(*Light, Style, LastGardenHour);
						Light->RegisterComponent();
						ManagedSconceLights.Add(Light);
					};
					AddCourtLight(FVector(0., 0., 351.), HedgeCourtLight::Lantern);
					AddCourtLight(FVector(0., 0., 95.), HedgeCourtLight::Bounce);
					for (double sx : {-1.0, 1.0})
					{
						for (double sy : {-1.0, 1.0})
						{
							AddCourtLight(FVector(sx * VotiveCorner, sy * VotiveCorner, 26.), HedgeCourtLight::Votives, 1600.f, 360.f);
							AddCourtLight(BrazierOffset(sx, sy) + FVector(0., 0., 149.), HedgeCourtLight::Brazier);
						}
					}
				}
			}
			else
			{
				if (R.Centerpiece == TEXT("font"))
				{
					AddInst(HFont, RoomCenter, 0.0, FVector(1.15));
					AddLitStoneUrn(RoomCenter + FVector(-390.0, -300.0, 0.0), 1.04, true);
					AddLitStoneUrn(RoomCenter + FVector( 390.0,  300.0, 0.0), 1.04, true);
				}
				else if (R.Centerpiece == TEXT("obelisk") || R.Centerpiece == TEXT("obelisk_braziers"))
				{
					AddInst(HObelisk, RoomCenter, 0.0, FVector(1.15));
					AddLitStoneUrn(RoomCenter + FVector(-420.0, 0.0, 0.0), 1.08, true);
					AddLitStoneUrn(RoomCenter + FVector( 420.0, 0.0, 0.0), 1.08, true);
				}
				else if (R.Centerpiece == TEXT("monument_pair"))
				{
					if (R.ThemeId == TEXT("HM_Theme_ThornBell"))
					{
						// Keep the original 9.17 m arch and its independent physics.
						// The bronze trim sits on the existing continuous flagstone collision.
						if (!bIsDedicatedServer)
						{
							auto* Inlay = GetOrCreateHism(TEXT("HISM_ThornBellRipple"), TEXT("thorn_bell_ripple"),
								false, false, true, 14000.f);
							AddInst(Inlay, RoomCenter, 0.);
							// Roots hug the outside feet (X +/-102, Y +/-455 cm).
							// This stream is independent of the solver and event placement.
							FRandomStream Roots(int32(uint32(Layout.Seed) ^ 0x54425232u));
							auto* Fern = GetOrCreateHism(TEXT("herb_swordfern"),TEXT("herb_swordfern"),false,false,true,3650.f);
							auto* Sorrel = GetOrCreateHism(TEXT("herb_sorrel"),TEXT("herb_sorrel"),false,false,true,2350.f);
							for (double Side : {-1.,1.})
							{
								for (int32 I = 0; I < 8; ++I)
								{
									const bool bOuter = I < 4;
									const double X = bOuter ? (-79.+I*49.) : (I < 6 ? -114. : 114.);
									const double Y = bOuter ? 469. : (I%2 ? 423. : 359.);
									const double Size = Roots.FRandRange(.57f,.95f);
									const double JitterX = Roots.FRandRange(-6.f,6.f);
									const double JitterY = Roots.FRandRange(-7.f,7.f);
									AddInst((I == 0 || I == 3 || I == 5) ? Fern : Sorrel,
										RoomCenter+FVector(X+JitterX,Side*(Y+JitterY),-1.4),
										Roots.FRandRange(0.f,360.f),FVector(Size,Size,Size*.8));
								}
							}
						}
						// Opposing braziers on the side aprons. A shifted entry can
						// push its brazier outwards, never into the planted corners.
						for (double Side : {-1.,1.})
						{
							double Outset = 615.;
							for (const FMazePortal& Door : Layout.Portals)
							{
								if (Door.RoomNodeId != R.NodeId || Door.OutwardNormal.X*Side < .5) continue;
								const double Offset = Side*(Door.WorldCenter.Y - RoomCenter.Y);
								Outset = FMath::Max(Outset, Offset + GridUnitCm + 108.);
							}
							AddLitStoneUrn(RoomCenter + FVector(Side*590., Side*Outset, 0.), 1.04, true);
						}
						if (HasAuthority() && GetWorld()->IsGameWorld())
						{
							FActorSpawnParameters BellParams;
							BellParams.Owner = this;
							BellParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
							if (auto* Arch = GetWorld()->SpawnActor<AHedgeThornBell>(AHedgeThornBell::StaticClass(),
								RoomCenter, FRotator(0,90,0), BellParams))
								ThornBells.Add(Arch);
						}
					}
					else
					{
						AddInst(HMonument, RoomCenter + FVector(0.0, -340.0, 0.0),  90.0);
						AddInst(HMonument, RoomCenter + FVector(0.0,  340.0, 0.0), -90.0);
						AddLitStoneUrn(RoomCenter + FVector(-340.0, -290.0, 0.0), 1.04, true);
						AddLitStoneUrn(RoomCenter + FVector( 340.0,  290.0, 0.0), 1.04, true);
					}
				}
				else if (R.ThemeId == TEXT("HM_Theme_WhisperGarden"))
				{
					// Four independent turntables. Static foundations are shared visual
					// geometry; only the replicated steles own blocking collision.
					auto* Beds = GetOrCreateHism(TEXT("HISM_WhisperSocket"),TEXT("wg_bed"),false,false,true,11500.f);
					AddInst(GetOrCreateHism(TEXT("HISM_WhisperLeaf"),TEXT("wg_leaf"),false,false,true,9200.f),RoomCenter,0.);
					const bool bGame = GetWorld()->IsGameWorld();
					auto* Preview = bGame ? nullptr : GetOrCreateHism(TEXT("HISM_WhisperPreview"),TEXT("wg_oracle"),false,true,true,16000.f);
					FRandomStream Fringe(int32(uint32(Layout.Seed)^0x57ee110u));
					FRandomStream MistRng(int32(uint32(Layout.Seed) ^ uint32(FMath::Rand()) ^ 0x4d157a3bu));
					EWhisperSteleMistColor InitialSteleColors[4];
					AHedgeWhisperStele::RollFourQuadrantRandomColors(MistRng, InitialSteleColors);
					const FVector2D RoomHalfExtent(
						0.5f * float(R.Rect.X1 - R.Rect.X0) * float(GridUnitCm),
						0.5f * float(R.Rect.Y1 - R.Rect.Y0) * float(GridUnitCm));
					int32 SteleIdx = 0;
					for (double X : {-1.,1.})
					for (double Y : {-1.,1.})
					{
						// One grid pitch on each side of the mosaic. The socket, candles,
						// roots and replicated obstacle all share this position.
						const FVector Base = RoomCenter + FVector(X*GridUnitCm, Y*GridUnitCm, 0.);
						const double Facing = -Y*(X<0. ? 112. : 138.);
						if (bGame && HasAuthority())
						{
							FActorSpawnParameters Params;
							Params.Owner=this;
							Params.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
							if (auto* Pillar=GetWorld()->SpawnActor<AHedgeWhisperStele>(
								AHedgeWhisperStele::StaticClass(),Base,FRotator(0.,Facing,0.),Params))
							{
								Pillar->ConfigureWhisperSteleAuthority(SteleIdx, InitialSteleColors[SteleIdx & 3], RoomCenter, RoomHalfExtent);
								WhisperSteles.Add(Pillar);
							}
						}
						++SteleIdx;
						if (bIsDedicatedServer) continue;
						AddInst(Preview,Base+FVector(0.,0.,1.),Facing);
						AddInst(Beds,Base,Fringe.FRandRange(0.f,360.f));
						auto* Fern = GetOrCreateHism(TEXT("herb_swordfern"),TEXT("herb_swordfern"),false,false,true,3650.f);
						auto* Clover = GetOrCreateHism(TEXT("herb_sorrel"),TEXT("herb_sorrel"),false,false,true,2350.f);
						for (int32 J=0;J<6;++J)
						{
							const double A = Y*(.52+J*.29);
							const double Size = Fringe.FRandRange(.44f,.87f);
							const double Radius = Fringe.FRandRange(89.f,99.f);
							const FVector Root = Base + FVector(X*FMath::Cos(A)*Radius,FMath::Sin(A)*Radius,-1.45);
							AddInst(J==2 || J==4 ? Fern : Clover,Root,Fringe.FRandRange(0.f,360.f),FVector(Size));
						}
						// Loose petals only on flagstones. Standing flowers stay in soil.
						auto* Petals=GetOrCreateHism(TEXT("wg3_Petals"),TEXT("wg3_Petals"),false,false,true,2700.f);
						AddInst(Petals,Base+FVector(-X*115.,Y*55.,0.),Facing,FVector(.98));
						AddInst(Petals,RoomCenter+FVector(X*482.,Y*926.,0.),90.+X*9.,FVector(.90));
						AddInst(Petals,RoomCenter+FVector(X*878.,Y*530.,0.),Y*18.,FVector(.88));
						const FVector Wax = Base + FVector(-X*47.,Y*101.,0.);
						AddInst(HOssVotiveCandles,Wax,Facing,FVector(.94));
						auto* Glow=NewObject<UPointLightComponent>(this);
						Glow->SetupAttachment(GeneratorRoot);
						Glow->SetMobility(EComponentMobility::Movable);
						Glow->SetWorldLocation(Wax + FVector(0.,0.,38.));
						Glow->bUseInverseSquaredFalloff=false;
						Glow->IntensityUnits=ELightUnits::Unitless;
						ConfigureManagedPointLight(Glow,2400.f,450.f);
						HedgeCourtLight::Bind(*Glow,HedgeCourtLight::Votives,LastGardenHour);
						Glow->RegisterComponent();
						ManagedSconceLights.Add(Glow);
					}
					// Preserve downstream flame phase numbering after replacing the two stock urns.
					LitUrnSerial+=2;
				}
				else if (R.Centerpiece == TEXT("stele_ring"))
				{
					for (int32 k = 0; k < 4; ++k)
					{
						const double ang = double(k) * (PI * 0.5) + PI * 0.25;
						AddInst(HStele, RoomCenter + FVector(FMath::Cos(ang) * 280.0, FMath::Sin(ang) * 280.0, 0.0), FMath::RadiansToDegrees(ang) + 180.0);
					}
					AddLitStoneUrn(RoomCenter + FVector(0.0, -430.0, 0.0), 1.04, true);
					AddLitStoneUrn(RoomCenter + FVector(0.0,  430.0, 0.0), 1.04, true);
				}
				else
				{
					AddLitStoneUrn(RoomCenter + FVector(-360.0, -310.0, 0.0), 1.04, true);
					AddLitStoneUrn(RoomCenter + FVector( 360.0,  310.0, 0.0), 1.04, true);
				}
			}
		}
		else if (R.Role == TEXT("stage_boss"))
		{
			// V15 Redesigned +56% Area Boss Arena (13x12 = 41.6 x 38.4 m):
			// 1) Exact Main God Space Roman Fountain (AColdSteelFountain, 9.6x9.6x7.21 m) placed dead-center!
			//    Deterministically spawned on both server (BlockAll collision, DS skips VFX/audio) & clients (full water/cascade/spray)!
			if (UWorld* World = GetWorld())
			{
				FActorSpawnParameters FSP;
				FSP.OverrideLevel = GetLevel();
				FSP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				if (AColdSteelFountain* Fountain = World->SpawnActor<AColdSteelFountain>(
					AColdSteelFountain::StaticClass(), RoomCenter, FRotator::ZeroRotator, FSP))
				{
					Fountain->SetActorScale3D(FVector(1.0, 1.0, 1.0));
					Fountain->AlignGeometry();
					// Apply HedgeMaze V15 secondary-developed dark gothic limestone, moonlit water & mist-foam materials
					// (100% isolated under /Game/Dungeons/HedgeMaze/Materials/ — Main God Space fountain assets stay untouched!)
					if (!bIsDedicatedServer)
					{
						auto LoadFountainMat = [&](const FString& Key, const TCHAR* FallbackPath) -> UMaterialInterface*
						{
							const FString* PathPtr = CatalogMaterialPaths.Find(Key);
							FString Path = (PathPtr && !PathPtr->IsEmpty()) ? *PathPtr : FString(FallbackPath);
							if (!Path.Contains(TEXT(".")))
							{
								int32 SlashIdx = INDEX_NONE;
								if (Path.FindLastChar(TEXT('/'), SlashIdx))
								{
									Path = Path + TEXT(".") + Path.Mid(SlashIdx + 1);
								}
							}
							return LoadObject<UMaterialInterface>(nullptr, *Path);
						};
						if (UMaterialInterface* GothicStoneMat = LoadFountainMat(
							TEXT("gothic_fountain_stone"),
							TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V15_GothicFountainStone.M_HM_V15_GothicFountainStone")))
						{
							Fountain->Configure(::GardenWeather::Skin(World,GothicStoneMat));
						}
						UMaterialInterface* GothicFoamMat = LoadFountainMat(
							TEXT("gothic_fountain_foam"),
							TEXT("/Game/Dungeons/HedgeMaze/Materials/M_HM_V15_GothicFountainFoam.M_HM_V15_GothicFountainFoam"));
						UMaterialInterface* GothicWaterMat = LoadFountainMat(
							TEXT("gothic_fountain_water"),
							TEXT("/Game/Dungeons/HedgeMaze/Materials/MI_HM_V15_GothicFountainWater.MI_HM_V15_GothicFountainWater"));
						UMaterialInterface* HiddenWetFilmMat = LoadObject<UMaterialInterface>(
							nullptr, TEXT("/Game/Props/RomanFountain20260917/Materials/M_FountainHidden.M_FountainHidden"));

						TArray<UStaticMeshComponent*> FComps;
						Fountain->GetComponents<UStaticMeshComponent>(FComps);
						for (UStaticMeshComponent* FC : FComps)
						{
							if (!FC) continue;
							const FString CName = FC->GetName();
							if (CName.Contains(TEXT("FountainMesh")))
							{
								// Prevent coarse-lathe VSM self-shadow terminator tears on curved bowl lips in dark twilight lighting
								FC->SetCastShadow(false);
								FC->bCastContactShadow = false;
								FC->bAffectDistanceFieldLighting = false;
							}
							else if (CName.Contains(TEXT("FountainWaterFx")))
							{
								if (GothicFoamMat)
								{
									FC->SetMaterial(0, GothicFoamMat);
								}
								// Hide legacy bright-white step/rim wet-film shell (slot 1): M_HM_V15_GothicFountainStone
								// renders native dark glossy wet-stone patina directly on the stone geometry!
								if (HiddenWetFilmMat)
								{
									FC->SetMaterial(1, HiddenWetFilmMat);
								}
							}
							else if (CName.Equals(TEXT("FountainWater")) && GothicWaterMat)
							{
								FC->SetMaterial(0, GothicWaterMat);
								if (World->IsGameWorld())
								{
									if (auto* FX=World->GetSubsystem<URiverPilotFXSubsystem>()) FX->RegisterWaterSurface(FC);
								}
							}
						}
					}
					Fountain->ReregisterAllComponents();
					Fountain->Tags.Add(TEXT("HedgeMaze.BossCenterFountain"));
#if WITH_EDITOR
					Fountain->SetActorLabel(TEXT("HM_Boss_GodSpaceFountain"));
#endif
					SpawnedBossFountain = Fountain;
				}
			}

			// 2) Balanced dark-gothic Boss Arena lighting (ALL shadowless, tight radius, distance-hibernated, client-only!):
			//    - 4 lower-basin + 4 upper-basin soft aqua water-reflection bounce lights illuminating both sculpted
			//      pedestal stems, bowl undersides & cascading water curtains 360 deg (zero dark hollow gaps!)
			//    - 4 warm amber ember lights framing the North/South ceremonial Rune Monument & Brazier flanks
			const double HalfY = double(R.Rect.Height()) * GridUnitCm * 0.5;
			if (!bIsDedicatedServer)
			{
				for (int32 li = 0; li < 4; ++li)
				{
					const double Ang = double(li) * (PI * 0.5) + PI * 0.25;
					// Lower basin water-caustic upward bounce (illuminates conical socle, fluted middle stem & lower curtain)
					UPointLightComponent* LowWaterLight = NewObject<UPointLightComponent>(this);
					LowWaterLight->SetupAttachment(GeneratorRoot);
					LowWaterLight->SetMobility(EComponentMobility::Movable);
					LowWaterLight->SetWorldLocation(RoomCenter + FVector(FMath::Cos(Ang) * 265.0, FMath::Sin(Ang) * 265.0, 255.0));
					LowWaterLight->bUseInverseSquaredFalloff = false;
					LowWaterLight->IntensityUnits = ELightUnits::Unitless;
					LowWaterLight->LightFalloffExponent = 4.4f;
					LowWaterLight->SetIntensity(2.8f);
					LowWaterLight->SetAttenuationRadius(520.0f);
					LowWaterLight->SetLightColor(FColor(148, 196, 218, 255));
					ConfigureManagedPointLight(LowWaterLight, 4800.0f, 800.0f, 0.0f);
					LowWaterLight->RegisterComponent();
					ManagedSconceLights.Add(LowWaterLight);

					// Middle basin water-caustic upward bounce (illuminates upper stem, top bowl underside & upper curtain)
					UPointLightComponent* HighWaterLight = NewObject<UPointLightComponent>(this);
					HighWaterLight->SetupAttachment(GeneratorRoot);
					HighWaterLight->SetMobility(EComponentMobility::Movable);
					HighWaterLight->SetWorldLocation(RoomCenter + FVector(FMath::Cos(Ang) * 185.0, FMath::Sin(Ang) * 185.0, 470.0));
					HighWaterLight->bUseInverseSquaredFalloff = false;
					HighWaterLight->IntensityUnits = ELightUnits::Unitless;
					HighWaterLight->LightFalloffExponent = 4.4f;
					HighWaterLight->SetIntensity(2.4f);
					HighWaterLight->SetAttenuationRadius(390.0f);
					HighWaterLight->SetLightColor(FColor(154, 202, 224, 255));
					ConfigureManagedPointLight(HighWaterLight, 4800.0f, 800.0f, 0.0f);
					HighWaterLight->RegisterComponent();
					ManagedSconceLights.Add(HighWaterLight);
				}
			}

			// 3) Ceremonial 41.6 x 38.4 m Gothic courtyard perimeter framing (V18: pure soil+shrub corner nurseries,
			//    ZERO steel braziers, 4 Lit Stone Urn Braziers with live NS_CampfireTorchFire framing N/S Rune Monuments!):
			for (double sx : {-1.0, 1.0})
			{
				for (double sy : {-1.0, 1.0})
				{
					// Paired Rune Wall Monuments & Lit Stone Urn Braziers framing N/S ceremonial midlines (zero steel braziers!)
					AddInst(HMonument, RoomCenter + FVector(sx * 480.0, sy * (HalfY - 78.0), 0.0), (sy > 0.0) ? 90.0 : -90.0);
					AddLitStoneUrn(RoomCenter + FVector(sx * 760.0, sy * (HalfY - 175.0), 0.0), 1.18, true);
				}
				// Mid-N/S Gothic Stone Bench overlooking the central God Space Fountain
				AddInst(HBench, RoomCenter + FVector(0.0, sx * (HalfY - 125.0), 0.0), (sx > 0.0) ? -90.0 : 90.0);
			}
		}
		else if (R.Role == TEXT("treasure_vault"))
		{
			// Grand Treasure Vault behind Boss Arena: gold coin mounds, 4 Lit Stone Urn Braziers & East Rune Monument (zero steel braziers!)
			AddInst(HGoldMound, RoomCenter, 0.0, FVector(1.35));
			for (double sx : {-1.0, 1.0})
			{
				for (double sy : {-1.0, 1.0})
				{
					AddInst(HGoldMound, RoomCenter + FVector(sx * 320.0, sy * 280.0, 0.0), DecorRng.FRandRange(0.f, 360.f), FVector(0.95));
					AddLitStoneUrn(RoomCenter + FVector(sx * 540.0, sy * 460.0, 0.0), 1.06, (sx * sy > 0.0));
				}
			}
			AddInst(HMonument, RoomCenter + FVector(double(R.Rect.Width()) * GridUnitCm * 0.5 - 75.0, 0.0, 0.0), 0.0);
		}
		else if (R.Role == TEXT("small_transition"))
		{
			// Quiet gothic courtyard flavor along non-blocking side walls (benches/urns)
			const double HalfY = double(R.Rect.Height()) * GridUnitCm * 0.5 - 110.0;
			const FVector BenchPos = RoomCenter + FVector(0.0, -HalfY, 0.0);
			if (!IsNearPortal(BenchPos, 360.0))
			{
				AddInst(HBench, BenchPos, 90.0);
			}
		}
	}

	// Settle windblown leaves on the finished outdoor court, before subterranean
	// instances enter the same prop pools. The room solver consumes no extra draws.
	if (!bIsDedicatedServer && CatalogLeafLitter.IsValid())
	{
		const auto MakeLeafPool = [this](const FString& Id, float Distance)
		{
			return GetOrCreateHism(FName(*Id), Id, false, false, true, Distance);
		};
		TOptional<FVector> FountainBase;
		if (SpawnedBossFountain.IsValid()) FountainBase = SpawnedBossFountain->GetActorLocation();
		HedgeMazeLeafLitter::Scatter(*CatalogLeafLitter, Nursery, Layout.Seed, DockWorldOrigin, GridUnitCm,
			HismPools, Paved, MudCells, PortalXYs, FountainBase, MakeLeafPool);
	}

	// -------------------------------------------------------------------------
	// 5) EXCLUSIVE EVENT #1: HIDDEN PASSAGE V3 FULL ARCHITECTURE
	//    Portal -> Descent Stairs -> Room 1 (Basic Reward Pedestal) -> Corridor 2
	//      -> Boss Arena (40.8 x 38.4 m, 9.6 m cathedral vault) -> Iron Portcullis Gate -> Treasure Vault (16.8 x 14.4 m)
	//    All 9 static HISM meshes share exact Portal Root (0,0,0) local space -> 0.00 mm lock-phase alignment!
	//    Lighting: shadowless distance-hibernated cool-slate + restrained warm brazier/gold vault lights (0 DS lights).
	// -------------------------------------------------------------------------
	if (Layout.HiddenPassage.bValid)
	{
		const FHedgeMazeHiddenPassagePlacement& HP = Layout.HiddenPassage;
		const FTransform HpBaseXform(FRotator(0.0, HP.OutwardYawDeg, 0.0), HP.PortalWorldLocation);

		AddInst(HHP_PortalFrame,    HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_HedgeSurround,  HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_Corridor,       HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_Room01Shell,    HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_Room01Floor,    HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_Room01Pedestal, HpBaseXform.TransformPosition(FVector(1820.0, 0.0, -360.0)), HP.OutwardYawDeg);
		AddInst(HHP_CryptTomeOpen,  HpBaseXform.TransformPosition(FVector(1820.0, 0.0, -238.0)), HP.OutwardYawDeg);
		AddInst(HHP_Corridor02,     HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_BossShell,   HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_BossFloor,   HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_VaultShell,  HP.PortalWorldLocation, HP.OutwardYawDeg);
		AddInst(HHP_VaultFloor,  HP.PortalWorldLocation, HP.OutwardYawDeg);

		auto PlaceHpWallLantern = [&](const FVector& BracketLocalPos, double LocalBracketYaw)
		{
			const FVector WPos = HpBaseXform.TransformPosition(BracketLocalPos);
			const double WYaw = HP.OutwardYawDeg + LocalBracketYaw;
			AddInst(HBracket, WPos, WYaw);
			const FVector OutDir = FRotator(0.0, WYaw, 0.0).RotateVector(FVector(-1.0, 0.0, 0.0));
			AddInst(HLanternLit, WPos + OutDir * 40.0 + FVector(0.0, 0.0, -27.5), WYaw, FVector(0.80));
		};
		// Descending Stairwell Wall Lanterns
		PlaceHpWallLantern(FVector(468.0, -166.0, 118.0), -90.0);
		PlaceHpWallLantern(FVector(772.0,  166.0, -42.0),  90.0);

		// Room 1: 4 Corbel Lanterns + 2 Votive Candle Clusters framing the Basic Reward Offering Pedestal
		for (double Rx : { 1580.0, 2060.0 })
		{
			for (double Sy : { -1.0, 1.0 })
			{
				AddInst(HLanternLit, HpBaseXform.TransformPosition(FVector(Rx, Sy * 562.0, -108.0)), HP.OutwardYawDeg + (Sy < 0.0 ? -90.0 : 90.0), FVector(0.86));
			}
		}
		auto* HSecretVotives = GetOrCreateHism(TEXT("HISM_SecretVotives"), TEXT("ossuary_votive_candles"), false, false, true, 8500.f);
		for (double Sy : { -1.0, 1.0 })
		{
			// Seated cleanly on Tier 2 octagonal V8 limestone step (flat ledge |Y|=54..104 cm, Z=-334 cm)
			AddInst(HSecretVotives, HpBaseXform.TransformPosition(FVector(1805.0, Sy * 84.0, -334.0)), HP.OutwardYawDeg + (Sy < 0.0 ? 25.0 : -155.0), FVector(0.86));
		}

		// Corridor 2: 4 Wall Lanterns guiding players toward the Hidden Boss Arena
		for (double Cx : { 2780.0, 3260.0 })
		{
			PlaceHpWallLantern(FVector(Cx, -214.0, -96.0), -90.0);
			PlaceHpWallLantern(FVector(Cx,  214.0, -96.0),  90.0);
		}

		// Hidden Boss Arena (40.8 x 38.4 m): 8 Colonnade Crypt Braziers + 2 Gate Guard Braziers + 10 Wall Corbel Lanterns
		auto* BossBrazierPool = GetOrCreateHism(TEXT("HISM_SecretBraziers"), TEXT("secret_crypt_brazier"), true, true, false, 12000.f);
		auto* SecretCandelabra = GetOrCreateHism(TEXT("HISM_SecretCandelabra"), TEXT("secret_candelabra"), false, false, true, 9500.f);
		for (double Px : { 4460.0, 5300.0, 6140.0, 6980.0 })
		{
			for (double Sy : { -1.0, 1.0 })
			{
				// Seated cleanly inside colonnade pier line (keeps 22.8 m central Boss combat nave 100% unobstructed!)
				AddInst(BossBrazierPool, HpBaseXform.TransformPosition(FVector(Px, Sy * 1155.0, -360.0)), HP.OutwardYawDeg, FVector(1.08));
			}
		}
		for (double Sy : { -1.0, 1.0 })
		{
			AddInst(BossBrazierPool, HpBaseXform.TransformPosition(FVector(7620.0, Sy * 365.0, -360.0)), HP.OutwardYawDeg, FVector(1.12));
		}
		for (double Bx : { 4220.0, 5060.0, 5900.0, 6740.0, 7500.0 })
		{
			for (double Sy : { -1.0, 1.0 })
			{
				AddInst(HLanternLit, HpBaseXform.TransformPosition(FVector(Bx, Sy * 1858.0, -18.0)), HP.OutwardYawDeg + (Sy < 0.0 ? -90.0 : 90.0), FVector(0.95));
			}
		}

		// Hidden Treasure Vault (16.8 x 14.4 m): Stepped Treasure Dais Gold Coin Mounds, Candelabra, Braziers & Corbel Lanterns
		for (double Vx : { 8660.0, 9140.0, 9620.0 })
		{
			for (double Sy : { -1.0, 1.0 })
			{
				AddInst(HLanternLit, HpBaseXform.TransformPosition(FVector(Vx, Sy * 665.0, -88.0)), HP.OutwardYawDeg + (Sy < 0.0 ? -90.0 : 90.0), FVector(0.90));
			}
		}
		for (double Sy : { -1.0, 1.0 })
		{
			// Flanking gold mounds & candelabra visible straight through the locked Iron Portcullis bars!
			AddInst(HGoldMound,      HpBaseXform.TransformPosition(FVector(9460.0, Sy * 268.0, -324.0)), HP.OutwardYawDeg + (Sy * 35.0), FVector(0.92));
			AddInst(HGoldMound,      HpBaseXform.TransformPosition(FVector(9760.0, Sy * 215.0, -324.0)), HP.OutwardYawDeg + (Sy * -50.0), FVector(0.78));
			AddInst(HGoldMound,      HpBaseXform.TransformPosition(FVector(8860.0, Sy * 490.0, -360.0)), HP.OutwardYawDeg + (Sy * 80.0), FVector(0.85));
			AddInst(BossBrazierPool, HpBaseXform.TransformPosition(FVector(8920.0, Sy * 320.0, -360.0)), HP.OutwardYawDeg, FVector(0.96));
			AddInst(SecretCandelabra, HpBaseXform.TransformPosition(FVector(9300.0, Sy * 345.0, -324.0)), HP.OutwardYawDeg, FVector(1.05));
			AddInst(HUrn,            HpBaseXform.TransformPosition(FVector(9820.0, Sy * 560.0, -360.0)), HP.OutwardYawDeg, FVector(1.12));
		}

		// Client-only shadowless distance-hibernated lighting (ue5-lighting-workflow k=6.5-6.8 natural falloff, 0 shadow casters, 0 DS lights!)
		if (!bIsDedicatedServer)
		{
			auto AddHpSconceLight = [&](const FVector& LocalPos, float Intensity, float Radius, const FColor& Color, float FalloffExp = 6.8f)
			{
				UPointLightComponent* L = NewObject<UPointLightComponent>(this);
				L->SetupAttachment(GeneratorRoot);
				L->SetMobility(EComponentMobility::Movable);
				L->SetWorldLocation(HpBaseXform.TransformPosition(LocalPos));
				L->bUseInverseSquaredFalloff = false;
				L->IntensityUnits = ELightUnits::Unitless;
				L->LightFalloffExponent = FalloffExp;
				L->SetIntensity(Intensity);
				L->SetAttenuationRadius(Radius);
				L->SetLightColor(Color);
				ConfigureManagedPointLight(L, 4800.0f, 800.0f, 0.0f);
				L->RegisterComponent();
				ManagedSconceLights.Add(L);
			};

			// Stairwell: balanced restrained warm torch + cool stone vault fill (preserves cool dark slate tone!)
			AddHpSconceLight(FVector(468.0, -105.0,  86.0),  7.8f,  880.0f, FColor(255, 222, 186, 255));
			AddHpSconceLight(FVector(772.0,  105.0, -74.0),  7.8f,  880.0f, FColor(255, 222, 186, 255));
			AddHpSconceLight(FVector(620.0,    0.0,  45.0),  4.8f,  960.0f, FColor(148, 184, 222, 255), 6.2f);

			// Room 1: 4 corbel sconces + cool vault bounce + tight warm candlelight relic accent on V8 Pedestal & Open Tome
			for (double Rx : { 1580.0, 2060.0 })
			{
				for (double Sy : { -1.0, 1.0 })
				{
					AddHpSconceLight(FVector(Rx, Sy * 510.0, -78.0), 10.2f, 1140.0f, FColor(255, 202, 146, 255));
				}
			}
			AddHpSconceLight(FVector(1820.0, 0.0,  -25.0), 6.2f, 1340.0f, FColor(152, 188, 224, 255), 6.2f);
			// Restrained neutral pedestal fill so the active crimson event beacon/glow reads pure red before interaction and leaves pages legible after completion
			AddHpSconceLight(FVector(1796.0, 0.0, -158.0), 2.6f,  380.0f, FColor(232, 224, 218, 255), 7.2f);

			// Corridor 2: 2 ceremonial approach lights
			AddHpSconceLight(FVector(2900.0, 0.0, -55.0), 9.0f, 1050.0f, FColor(255, 206, 152, 255));
			AddHpSconceLight(FVector(3420.0, 0.0, -55.0), 7.6f, 1020.0f, FColor(162, 194, 228, 255), 6.4f);

			// Hidden Boss Arena: 4 high cool-moonlit vault fills + 6 warm colonnade/gate brazier pools
			for (double Bx : { 4780.0, 6780.0 })
			{
				for (double Sy : { -1.0, 1.0 })
				{
					AddHpSconceLight(FVector(Bx, Sy * 680.0, 220.0), 10.5f, 2350.0f, FColor(144, 182, 224, 255), 5.8f);
				}
			}
			for (double Bx : { 4460.0, 6140.0 })
			{
				for (double Sy : { -1.0, 1.0 })
				{
					AddHpSconceLight(FVector(Bx, Sy * 1080.0, -140.0), 10.8f, 1450.0f, FColor(255, 182, 110, 255), 6.8f);
				}
			}
			for (double Sy : { -1.0, 1.0 })
			{
				AddHpSconceLight(FVector(7560.0, Sy * 365.0, -145.0), 9.8f, 1180.0f, FColor(255, 178, 102, 255), 6.8f);
			}

			// Hidden Treasure Vault: 2 rich warm golden bounce lights teasing the treasury through the locked Iron Portcullis!
			AddHpSconceLight(FVector(8780.0, 0.0, -90.0), 12.2f, 1480.0f, FColor(255, 206, 118, 255), 6.4f);
			AddHpSconceLight(FVector(9500.0, 0.0, -80.0), 13.5f, 1540.0f, FColor(255, 198, 102, 255), 6.4f);
		}
	}

	if (bCoverReady)
	{
		UE_LOG(LogHedgeMazeGen, Display, TEXT("[HedgeMazeGen] V49 seed=%d bays=%d turns=%d pillars=%d returns=%d portals=%d headers=%d"), Layout.Seed,
			Cover.Bays, Cover.Turns, Cover.Pillars, Cover.ShortReturns, Cover.Gates, Cover.Headers);
	}
	// Synchronously finalize HISM cluster trees once all instances are populated:
	// prevents async FClusterBuilder InstanceReorderTable race on back-to-back seed re-rolls / OnRep_NetworkSeed!
	for (auto& Pair : HismPools)
	{
		if (IsValid(Pair.Value) && Pair.Value->GetInstanceCount() > 0)
		{
			Pair.Value->BuildTreeIfOutdated(false, true);
		}
	}

	UpdateClientLightHibernation();
	return true;
}

void AHedgeMazeDungeonGenerator::PublishMapData(const FSolvedLayout& Layout)
{
	MapRooms.Reset();
	MapCorridors.Reset();
	RoomThemeIdByCode.Reset();
	++GenerationSerial;
	MapRunId = FString::Printf(TEXT("HedgeMaze_%d_%d"), Layout.Seed, GenerationSerial);

	for (const FMazeRoom& R : Layout.Rooms)
	{
		if (!R.ThemeId.IsEmpty())
		{
			RoomThemeIdByCode.Add(R.Code, R.ThemeId);
		}
		FMineCavernMapRoom MR;
		MR.NodeId = R.NodeId;
		MR.Code = R.Code;
		MR.DisplayName = R.DisplayName;
		MR.Role = R.Role;
		MR.BranchTag = R.BranchTag;
		MR.ZoneId = (R.LaneIndex >= 0) ? (R.LaneIndex + 1) : ((R.SegOrder >= 5) ? 4 : 0);
		MR.GroundZ = DockWorldOrigin.Z;
		MR.AdjacentNodeIds = R.AdjacentNodeIds;

		if (R.Code == TEXT("HM_Camp00"))
		{
			MR.WorldBounds = FBox(FVector(-1280.0, -1280.0, -120.0), FVector(1280.0, 1280.0, 960.0));
		}
		else if (R.Code == TEXT("HM_Warmup") || R.Code == TEXT("HM_T1"))
		{
			MR.WorldBounds = FBox(FVector(2180.0, -650.0, -120.0), FVector(3980.0, 650.0, 960.0));
		}
		else
		{
			const FVector WMin = GridPointToWorld(R.Rect.X0, R.Rect.Y0, -120.0);
			const FVector WMax = GridPointToWorld(R.Rect.X1, R.Rect.Y1, WallHeightCm);
			MR.WorldBounds = FBox(WMin, WMax);
		}

		MR.InteriorCenter = FVector(MR.WorldBounds.GetCenter().X, MR.WorldBounds.GetCenter().Y, MR.GroundZ);
		MR.WorldTransform = FTransform(FVector(MR.WorldBounds.Min.X, MR.InteriorCenter.Y, MR.GroundZ));
		MR.LocalInteriorBounds = FBox(
			FVector(0.0, -(MR.WorldBounds.GetExtent().Y), -120.0),
			FVector(MR.WorldBounds.GetSize().X, MR.WorldBounds.GetExtent().Y, WallHeightCm));
		MR.LocalExitX = MR.WorldBounds.GetSize().X;
		MR.FootprintPolygon = {
			FVector2D(MR.WorldBounds.Min.X, MR.WorldBounds.Min.Y),
			FVector2D(MR.WorldBounds.Max.X, MR.WorldBounds.Min.Y),
			FVector2D(MR.WorldBounds.Max.X, MR.WorldBounds.Max.Y),
			FVector2D(MR.WorldBounds.Min.X, MR.WorldBounds.Max.Y),
		};
		MapRooms.Add(MoveTemp(MR));
	}

	// Add existing Camp00->T1 and T1->HubSplit corridors into MapCorridors for seamless War Fog
	auto AddStaticCorridor = [&](int32 Id, int32 FromId, int32 ToId, const FVector& A, const FVector& B)
	{
		FMineCavernMapTunnel T;
		T.TunnelId = Id;
		T.FromNodeId = FromId;
		T.ToNodeId = ToId;
		T.HalfWidthCm = 280.0;
		T.CenterlinePoints = { A, B };
		const FVector Mn(FMath::Min(A.X, B.X) - 280.0, FMath::Min(A.Y, B.Y) - 280.0, -60.0);
		const FVector Mx(FMath::Max(A.X, B.X) + 280.0, FMath::Max(A.Y, B.Y) + 280.0, 420.0);
		T.SegmentBoxes.Add(FBox(Mn, Mx));
		MapCorridors.Add(MoveTemp(T));
	};
	AddStaticCorridor(0, 0, 1, FVector(1280.0, 0.0, 0.0), FVector(2180.0, 0.0, 0.0));
	AddStaticCorridor(1, 1, 2, FVector(3980.0, 0.0, 0.0), FVector(4660.0, 0.0, 0.0));

	for (const FMazeCorridor& C : Layout.Corridors)
	{
		FMineCavernMapTunnel T;
		T.TunnelId = C.CorridorId + 2;
		T.FromNodeId = C.FromNodeId;
		T.ToNodeId = C.ToNodeId;
		T.HalfWidthCm = 320.0;
		T.CenterlinePoints = C.CenterlinePoints;
		T.SegmentBoxes = C.SegmentBoxes;
		MapCorridors.Add(MoveTemp(T));
	}

	// Publish Hidden Passage Underground Complex (Room 1 -> Boss Arena -> Treasure Vault) into Cold Steel Dungeon Map / War Fog
	if (Layout.HiddenPassage.bValid)
	{
		const FHedgeMazeHiddenPassagePlacement& HP = Layout.HiddenPassage;
		const FTransform HpXform(FRotator(0.0, HP.OutwardYawDeg, 0.0), HP.PortalWorldLocation);
		const int32 HpR01Id   = MapRooms.Num();
		const int32 HpBossId  = HpR01Id + 1;
		const int32 HpVaultId = HpR01Id + 2;

		for (FMineCavernMapRoom& Existing : MapRooms)
		{
			if (Existing.NodeId == HP.HostRoomNodeId)
			{
				Existing.AdjacentNodeIds.AddUnique(HpR01Id);
				break;
			}
		}

		auto AddHpMapRoom = [&](int32 NodeId, const TCHAR* Code, const TCHAR* DispName, const TCHAR* InRole,
			double LX0, double LX1, double HalfY, double CeilingH, const FVector& CenterW, const TArray<int32>& Adj)
		{
			const FVector LocalCorners[4] = {
				FVector(LX0, -HalfY, -360.0),
				FVector(LX1, -HalfY, -360.0),
				FVector(LX1,  HalfY, -360.0),
				FVector(LX0,  HalfY, -360.0),
			};
			FBox Bounds(ForceInit);
			TArray<FVector2D> Poly;
			Poly.Reserve(4);
			for (const FVector& LC : LocalCorners)
			{
				const FVector WC = HpXform.TransformPosition(LC);
				Bounds += WC;
				Bounds += (WC + FVector(0.0, 0.0, CeilingH));
				Poly.Add(FVector2D(WC.X, WC.Y));
			}
			FMineCavernMapRoom MR;
			MR.NodeId = NodeId;
			MR.Code = Code;
			MR.DisplayName = DispName;
			MR.Role = InRole;
			MR.BranchTag = HP.HostBranchTag;
			MR.ZoneId = (HP.LaneIndex >= 0) ? (HP.LaneIndex + 1) : 1;
			MR.GroundZ = -360.0;
			MR.WorldBounds = Bounds;
			MR.InteriorCenter = CenterW;
			MR.WorldTransform = FTransform(FRotator(0.0, HP.OutwardYawDeg, 0.0), HpXform.TransformPosition(FVector(LX0, 0.0, -360.0)));
			MR.LocalInteriorBounds = FBox(FVector(0.0, -HalfY, -60.0), FVector(LX1 - LX0, HalfY, CeilingH));
			MR.LocalExitX = LX1 - LX0;
			MR.FootprintPolygon = MoveTemp(Poly);
			MR.AdjacentNodeIds = Adj;
			MapRooms.Add(MoveTemp(MR));
		};

		AddHpMapRoom(HpR01Id,   TEXT("HM_HiddenPassage_R01"),   TEXT("隐秘前厅"),     TEXT("hidden_passage"), 1100.0, 2540.0,  600.0, 565.0, HP.Room01WorldCenter,  { HP.HostRoomNodeId, HpBossId });
		AddHpMapRoom(HpBossId,  TEXT("HM_HiddenPassage_Boss"),  TEXT("隐藏首领殿堂"), TEXT("hidden_boss"),    3740.0, 7820.0, 1920.0, 960.0, HP.BossArenaWorldCenter, { HpR01Id, HpVaultId });
		AddHpMapRoom(HpVaultId, TEXT("HM_HiddenPassage_Vault"), TEXT("隐藏秘宝库"),   TEXT("hidden_vault"),   8300.0, 9980.0,  720.0, 680.0, HP.VaultWorldCenter,     { HpBossId });

		auto AddHpMapTunnel = [&](int32 FromId, int32 ToId, double HalfW, const TArray<FVector>& LocalPts, double BoxX0, double BoxX1, double ZMin, double ZMax)
		{
			FMineCavernMapTunnel T;
			T.TunnelId = MapCorridors.Num() + 2;
			T.FromNodeId = FromId;
			T.ToNodeId = ToId;
			T.HalfWidthCm = HalfW;
			for (const FVector& LP : LocalPts)
			{
				T.CenterlinePoints.Add(HpXform.TransformPosition(LP));
			}
			FBox B(ForceInit);
			B += HpXform.TransformPosition(FVector(BoxX0, -HalfW - 20.0, ZMin));
			B += HpXform.TransformPosition(FVector(BoxX1,  HalfW + 20.0, ZMax));
			T.SegmentBoxes.Add(B);
			MapCorridors.Add(MoveTemp(T));
		};
		AddHpMapTunnel(HP.HostRoomNodeId, HpR01Id,   170.0, { FVector(0,0,0), FVector(240,0,0), FVector(924,0,-360), FVector(1100,0,-360) }, -40.0, 1120.0, -400.0, 380.0);
		AddHpMapTunnel(HpR01Id,           HpBossId,  220.0, { FVector(2540,0,-360), FVector(3740,0,-360) },                                 2500.0, 3780.0, -400.0, 120.0);
		AddHpMapTunnel(HpBossId,          HpVaultId, 186.0, { FVector(7820,0,-360), FVector(8300,0,-360) },                                 7780.0, 8340.0, -400.0, 100.0);
	}
}

namespace
{
static const TCHAR* GateRoleToString(EHedgeMazeGateRole InRole)
{
	switch (InRole)
	{
	case EHedgeMazeGateRole::ThemeEntry:       return TEXT("theme_entry");
	case EHedgeMazeGateRole::ThemeExit:        return TEXT("theme_exit");
	case EHedgeMazeGateRole::BossEntry:        return TEXT("boss_entry");
	case EHedgeMazeGateRole::BossVaultLock:    return TEXT("boss_vault_lock");
	case EHedgeMazeGateRole::EventAmbushEntry: return TEXT("event_ambush_entry");
	case EHedgeMazeGateRole::EventAmbushExit:  return TEXT("event_ambush_exit");
	default:                                   return TEXT("none");
	}
}
}

AMineCavernPortcullisGate* AHedgeMazeDungeonGenerator::SpawnGateForSocket(
	const FHedgeMazeRoomGateSocket& Socket,
	bool bForceLocked,
	bool bUseCrimsonSeal)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return nullptr;
	}
	// Replicated actor safety: in a networked game world, ONLY authority spawns AMineCavernPortcullisGate
	// (clients receive replicated gate actors automatically, avoiding duplicate client ghost gates!).
	if (World->IsGameWorld() && !HasAuthority())
	{
		return nullptr;
	}

	const bool bEntryOnly = Socket.bIsEntrySide || Socket.bIsCrossRoute;
	EMineCavernGateMode Mode = EMineCavernGateMode::ThemeCombatExit;
	if (bEntryOnly)
	{
		Mode = EMineCavernGateMode::ThemeCombatEntry;
	}
	else if (bUseCrimsonSeal || Socket.GateRole == EHedgeMazeGateRole::EventAmbushExit)
	{
		Mode = EMineCavernGateMode::CrimsonEventLock;
	}

	const bool bStartLocked = bForceLocked || Socket.bInitiallyLocked;
	const bool bStartOpen = !bStartLocked;

	FActorSpawnParameters GSP;
	GSP.OverrideLevel = GetLevel();
	GSP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	AMineCavernPortcullisGate* Gate = World->SpawnActor<AMineCavernPortcullisGate>(
		AMineCavernPortcullisGate::StaticClass(),
		Socket.WorldLocation,
		FRotator(0.0, Socket.GateYawDeg, 0.0),
		GSP);
	if (!Gate)
	{
		return nullptr;
	}

	// Use socket-specific scale & visual style: Ground-Rising Gothic grille fused inside Vine Arch on outdoor portals;
	// 3-tier telescoping mine gate frame at exact 1:1 scale on underground Hidden Passage crypt throats!
	Gate->SetActorScale3D(Socket.GateScale);
	Gate->SetGroundRisingStyle(Socket.bGroundRisingStyle);
	Gate->ConfigureGate(Socket.RoomCode, Mode, bStartLocked, bStartOpen, bEntryOnly);
	Gate->ReregisterAllComponents();
	Gate->Tags.Add(TEXT("HedgeMaze.GeneratedGate"));
	Gate->Tags.Add(bEntryOnly ? TEXT("HedgeMaze.Gate.EntryOnly") : TEXT("HedgeMaze.Gate.ExitLock"));
#if WITH_EDITOR
	Gate->SetActorLabel(FString::Printf(
		TEXT("HM_Gate_%s_P%02d_%s"),
		*Socket.RoomCode.ToString(),
		Socket.PortalIndex,
		GateRoleToString(Socket.GateRole)));
#endif

	SpawnedGateActors.Add(Gate);
	RoomSpawnedGates.FindOrAdd(Socket.RoomCode).Add(Gate);
	return Gate;
}

void AHedgeMazeDungeonGenerator::BuildGatesFromLayout(const FSolvedLayout& Layout)
{
	RoomGateSockets.Reset();
	RoomSpawnedGates.Reset();
	LockedEncounterRooms.Reset();
	SyncReplicatedLockedRooms();

	for (int32 pi = 0; pi < Layout.Portals.Num(); ++pi)
	{
		const FMazePortal& P = Layout.Portals[pi];
		if (P.PlannedGateRole == EHedgeMazeGateRole::None || !Layout.Rooms.IsValidIndex(P.RoomNodeId))
		{
			continue;
		}
		const FMazeRoom& R = Layout.Rooms[P.RoomNodeId];
		const FName RoomCode(*R.Code);

		const FVector Fwd(P.OutwardNormal.X, P.OutwardNormal.Y, 0.0);
		const bool bEntrySide = P.bIsRoomEntry || P.bCrossRoute;
		// Entry-Only gates: Local +X MUST point INTO room (-Fwd) so outside corridor is Local.X < 0!
		// Exit-Lock gates:  Local +X points OUT into corridor (+Fwd) so SealIndicatorLight (-X) faces inside room!
		const FVector GateAxis = bEntrySide ? (-Fwd) : Fwd;

		FHedgeMazeRoomGateSocket Sock;
		Sock.RoomCode = RoomCode;
		Sock.PortalIndex = pi;
		Sock.CorridorId = P.CorridorId;
		Sock.GateRole = P.PlannedGateRole;
		Sock.bIsEntrySide = P.bIsRoomEntry;
		Sock.bIsCrossRoute = P.bCrossRoute;
		Sock.bInitiallyLocked = P.bInitiallyLocked;
		// V18 Vine-Arch Integrated Ground-Rising Portcullis: seated dead-center (P.WorldCenter) between the two V8 Gate Pillars (+-222 cm)
		// & directly beneath SM_HM_V11_BotanicalVineArch -> rises from flush ground slot to close, sinks underground to open!
		Sock.WorldLocation = P.WorldCenter;
		Sock.GateYawDeg = FMath::RadiansToDegrees(FMath::Atan2(GateAxis.Y, GateAxis.X));
		Sock.GateScale = FVector::OneVector;
		Sock.bGroundRisingStyle = true;

		RoomGateSockets.FindOrAdd(RoomCode).Add(Sock);

		if (bPreSpawnPlannedGates && R.bEventAmbushRoom)
		{
			SpawnGateForSocket(Sock, /*bForceLocked=*/Sock.bInitiallyLocked, /*bUseCrimsonSeal=*/R.bCrimsonEventSeal);
		}
	}

	// Hidden Passage Underground Boss Arena Forged-Iron Portcullis Gates (reusing approved AMineCavernPortcullisGate at native 1:1 scale!):
	//   - P00 BossEntry     @ Local (3620, 0, -360): starts OPEN; seals Entry-Only for co-op teammates once Hidden Boss fight begins!
	//   - P01 BossVaultLock @ Local (8060, 0, -360): starts LOCKED CLOSED guarding Hidden Treasure Vault until Hidden Boss is defeated!
	if (Layout.HiddenPassage.bValid)
	{
		const FHedgeMazeHiddenPassagePlacement& HP = Layout.HiddenPassage;
		const FName HpBossCode(TEXT("HM_HiddenPassage_Boss"));

		FHedgeMazeRoomGateSocket EntrySock;
		EntrySock.RoomCode = HpBossCode;
		EntrySock.PortalIndex = 0;
		EntrySock.CorridorId = INDEX_NONE;
		EntrySock.GateRole = EHedgeMazeGateRole::BossEntry;
		EntrySock.bIsEntrySide = true;
		EntrySock.bIsCrossRoute = false;
		EntrySock.bInitiallyLocked = false;
		EntrySock.WorldLocation = HP.BossEntryGateWorldLocation;
		EntrySock.GateYawDeg = HP.OutwardYawDeg; // Local +X points INTO Boss Arena (Entry-Only co-op admission!)
		EntrySock.GateScale = FVector::OneVector;
		RoomGateSockets.FindOrAdd(HpBossCode).Add(EntrySock);

		FHedgeMazeRoomGateSocket VaultSock;
		VaultSock.RoomCode = HpBossCode;
		VaultSock.PortalIndex = 1;
		VaultSock.CorridorId = INDEX_NONE;
		VaultSock.GateRole = EHedgeMazeGateRole::BossVaultLock;
		VaultSock.bIsEntrySide = false;
		VaultSock.bIsCrossRoute = false;
		VaultSock.bInitiallyLocked = true; // Locked closed until Hidden Boss falls!
		VaultSock.WorldLocation = HP.VaultIronGateWorldLocation;
		VaultSock.GateYawDeg = HP.OutwardYawDeg; // Local +X points INTO Vault (seal light -X faces Boss Arena!)
		VaultSock.GateScale = FVector::OneVector;
		RoomGateSockets.FindOrAdd(HpBossCode).Add(VaultSock);

		if (bPreSpawnPlannedGates)
		{
			SpawnGateForSocket(EntrySock, /*bForceLocked=*/false, /*bUseCrimsonSeal=*/false);
			SpawnGateForSocket(VaultSock, /*bForceLocked=*/true,  /*bUseCrimsonSeal=*/false);
		}
	}
}

bool AHedgeMazeDungeonGenerator::EnsureRoomEncounterGatesSpawned(FName RoomCode)
{
	if (RoomCode.IsNone())
	{
		return false;
	}
	const TArray<FHedgeMazeRoomGateSocket>* Sockets = RoomGateSockets.Find(RoomCode);
	if (!Sockets || Sockets->IsEmpty())
	{
		return false;
	}

	TArray<TWeakObjectPtr<AMineCavernPortcullisGate>>& Existing = RoomSpawnedGates.FindOrAdd(RoomCode);
	Existing.RemoveAll([](const TWeakObjectPtr<AMineCavernPortcullisGate>& Ptr) { return !Ptr.IsValid(); });

	if (Existing.Num() >= Sockets->Num())
	{
		return true;
	}

	// Spawn any missing portal gates so 100% of doorways (including cross-route flanks!) seal airtight!
	for (const FHedgeMazeRoomGateSocket& Sock : *Sockets)
	{
		bool bAlreadyHas = false;
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GWeak : Existing)
		{
			if (const AMineCavernPortcullisGate* G = GWeak.Get())
			{
				if (FVector::DistSquared(G->GetActorLocation(), Sock.WorldLocation) < 400.0)
				{
					bAlreadyHas = true;
					break;
				}
			}
		}
		if (!bAlreadyHas)
		{
			SpawnGateForSocket(Sock, /*bForceLocked=*/false, /*bUseCrimsonSeal=*/false);
		}
	}
	return Existing.Num() > 0;
}

bool AHedgeMazeDungeonGenerator::LockRoomForEncounter(FName RoomCode, bool bUseCrimsonSeal, bool bInstant)
{
	UWorld* World = GetWorld();
	if (!World || (World->IsGameWorld() && !HasAuthority()) || RoomCode.IsNone())
	{
		return false;
	}
	if (!EnsureRoomEncounterGatesSpawned(RoomCode))
	{
		return false;
	}

	int32 LockedCount = 0;
	if (TArray<TWeakObjectPtr<AMineCavernPortcullisGate>>* Gates = RoomSpawnedGates.Find(RoomCode))
	{
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GWeak : *Gates)
		{
			if (AMineCavernPortcullisGate* G = GWeak.Get())
			{
				if (bUseCrimsonSeal && G->GetGateMode() == EMineCavernGateMode::ThemeCombatExit)
				{
					G->ConfigureGate(RoomCode, EMineCavernGateMode::CrimsonEventLock, true, false, false);
				}
				G->SetGateLocked(true, bInstant);
				LockedCount++;
			}
		}
	}
	if (LockedCount > 0)
	{
		LockedEncounterRooms.Add(RoomCode);
		SyncReplicatedLockedRooms();
	}
	return LockedCount > 0;
}

bool AHedgeMazeDungeonGenerator::UnlockRoomAfterEncounter(FName RoomCode, bool bInstant)
{
	UWorld* World = GetWorld();
	if (!World || (World->IsGameWorld() && !HasAuthority()) || RoomCode.IsNone())
	{
		return false;
	}

	int32 UnlockedCount = 0;
	if (TArray<TWeakObjectPtr<AMineCavernPortcullisGate>>* Gates = RoomSpawnedGates.Find(RoomCode))
	{
		for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GWeak : *Gates)
		{
			if (AMineCavernPortcullisGate* G = GWeak.Get())
			{
				G->SetGateLocked(false, bInstant);
				UnlockedCount++;
			}
		}
	}
	LockedEncounterRooms.Remove(RoomCode);
	SyncReplicatedLockedRooms();
	return UnlockedCount > 0;
}

TArray<FHedgeMazeRoomGateSocket> AHedgeMazeDungeonGenerator::GetRoomGateSockets(FName RoomCode) const
{
	if (const TArray<FHedgeMazeRoomGateSocket>* Found = RoomGateSockets.Find(RoomCode))
	{
		return *Found;
	}
	return {};
}

FString AHedgeMazeDungeonGenerator::AuditLayoutAndGatesJson() const
{
	TSharedRef<FJsonObject> Rep = MakeShared<FJsonObject>();
	Rep->SetNumberField(TEXT("seed"), GeneratedSeed);
	Rep->SetNumberField(TEXT("rooms_with_gate_sockets"), RoomGateSockets.Num());

	int32 TotalSockets = 0;
	int32 TotalSpawned = 0;
	int32 LockedGates = 0;
	int32 EntryOnlyGates = 0;
	int32 UnsealedEncounterRooms = 0;

	for (const auto& Pair : RoomGateSockets)
	{
		TotalSockets += Pair.Value.Num();
		const TArray<TWeakObjectPtr<AMineCavernPortcullisGate>>* Spawned = RoomSpawnedGates.Find(Pair.Key);
		int32 ValidSpawned = 0;
		if (Spawned)
		{
			for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GWeak : *Spawned)
			{
				if (const AMineCavernPortcullisGate* G = GWeak.Get())
				{
					ValidSpawned++;
					TotalSpawned++;
					if (G->IsGateLocked()) LockedGates++;
					if (G->GetGateMode() == EMineCavernGateMode::ThemeCombatEntry) EntryOnlyGates++;
				}
			}
		}
		if (ValidSpawned > 0 && ValidSpawned < Pair.Value.Num())
		{
			UnsealedEncounterRooms++;
		}
	}

	Rep->SetNumberField(TEXT("total_gate_sockets"), TotalSockets);
	Rep->SetNumberField(TEXT("spawned_portcullis_gates"), TotalSpawned);
	Rep->SetNumberField(TEXT("initially_locked_gates"), LockedGates);
	Rep->SetNumberField(TEXT("entry_only_coop_gates"), EntryOnlyGates);
	Rep->SetNumberField(TEXT("unsealed_encounter_rooms"), UnsealedEncounterRooms);

	FString OutStr;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
	FJsonSerializer::Serialize(Rep, Writer);
	return OutStr;
}

void AHedgeMazeDungeonGenerator::ClearGenerated()
{
	HedgeConfluenceSilk::Release(this);
	for (auto& Arch : ThornBells)
		if (Arch.IsValid()) Arch->Destroy();
	ThornBells.Reset();
	for (auto& Pillar : WhisperSteles)
		if (Pillar.IsValid()) Pillar->Destroy();
	WhisperSteles.Reset();
	if (auto* Grade = HedgeMazeGrade::Find(this))
	{
		auto* Bounds = Cast<UBoxComponent>(Grade->GetAttachParent());
		Grade->DestroyComponent();
		if (IsValid(Bounds)) Bounds->DestroyComponent();
	}
	if (ADungeonRandomEventNode* HPNode = SpawnedHiddenPassageNode.Get())
	{
		HPNode->Destroy();
	}
	SpawnedHiddenPassageNode.Reset();
	if (ADungeonRandomEventNode* WatcherNode = SpawnedWanderingWatcherNode.Get())
	{
		WatcherNode->Destroy();
	}
	SpawnedWanderingWatcherNode.Reset();
	ActiveWanderingWatcherRoomCode = NAME_None;
	ActiveWanderingWatcherSpawnLoc = FVector::ZeroVector;
	if (ADungeonRandomEventNode* EgtNode = SpawnedEerieGlowDeadTreeNode.Get())
	{
		if (IsValid(EgtNode)) EgtNode->Destroy();
	}
	SpawnedEerieGlowDeadTreeNode.Reset();
	ActiveEerieGlowDeadTreeRoomCode = NAME_None;
	ActiveEerieGlowDeadTreeSpawnLoc = FVector::ZeroVector;
	if (ADungeonRandomEventNode* GrsNode = SpawnedGhostRoseNode.Get())
	{
		if (IsValid(GrsNode)) GrsNode->Destroy();
	}
	SpawnedGhostRoseNode.Reset();
	ActiveGhostRoseRoomCode = NAME_None;
	ActiveGhostRoseSpawnLoc = FVector::ZeroVector;
	ActiveHiddenPassage = FHedgeMazeHiddenPassagePlacement();

	if (AColdSteelFountain* F = SpawnedBossFountain.Get())
	{
		F->Destroy();
	}
	SpawnedBossFountain.Reset();

	for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GWeak : SpawnedGateActors)
	{
		if (AMineCavernPortcullisGate* G = GWeak.Get())
		{
			G->Destroy();
		}
	}
	SpawnedGateActors.Reset();
	RoomGateSockets.Reset();
	RoomSpawnedGates.Reset();
	LockedEncounterRooms.Reset();
	SyncReplicatedLockedRooms();

	for (auto& Pair : HismPools)
	{
		if (IsValid(Pair.Value))
		{
			// Drain any in-flight async cluster build & detach component name before DestroyComponent
			// so rapid seed re-rolls / OnRep_NetworkSeed never recycle a pending-kill HISM slot!
			if ((Pair.Key==TEXT("HISM_CloisterFont") || Pair.Key==TEXT("HISM_BC1_Water")) && GetWorld())
				if (auto* FX=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>()) FX->UnregisterWaterSurface(Pair.Value);
			Pair.Value->BuildTreeIfOutdated(false, true);
			Pair.Value->ClearInstances();
			Pair.Value->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional);
			Pair.Value->DestroyComponent();
		}
	}
	HismPools.Reset();
	for (UStaticMeshComponent* Surface : SpringWater)
	{
		if (!IsValid(Surface)) continue;
		if (UWorld* World = GetWorld())
			if (auto* FX = World->GetSubsystem<URiverPilotFXSubsystem>()) FX->UnregisterWaterSurface(Surface);
		Surface->DestroyComponent();
	}
	SpringWater.Reset();

	for (UPointLightComponent* L : ManagedSconceLights)
	{
		if (IsValid(L))
		{
			L->DestroyComponent();
		}
	}
	ManagedSconceLights.Reset();

	for (UNiagaraComponent* F : ManagedFireVfx)
	{
		if (IsValid(F))
		{
			F->DeactivateImmediate();
			F->DestroyComponent();
		}
	}
	ManagedFireVfx.Reset();

	for (UStaticMeshComponent* Vol : ManagedFlameVolumes)
	{
		if (IsValid(Vol))
		{
			Vol->DestroyComponent();
		}
	}
	ManagedFlameVolumes.Reset();

	MapRooms.Reset();
	MapCorridors.Reset();
	RoomThemeIdByCode.Reset();
	bLayoutReady = false;
	GeneratedSeed = 0;
	LayoutDescription.Reset();
	LayoutManifestJson.Reset();
}

void AHedgeMazeDungeonGenerator::GeneratePreview()
{
	GenerateWithSeed(PreviewSeed != 0 ? PreviewSeed : 73109);
}

bool AHedgeMazeDungeonGenerator::GenerateWithSeed(int32 Seed)
{
	const bool bLive=GetWorld()&&GetWorld()->IsGameWorld();
	if (bLive && (Seed==0 || (!HasAuthority() && Seed!=NetworkSeed))) return false;
	if (!EnsureCatalogLoaded()) return false;
	FSolvedLayout Layout;
	if (!SolveLayout(Seed, Layout))
	{
		UE_LOG(LogHedgeMazeGen, Error, TEXT("[HedgeMazeGen] SolveLayout failed for Seed=%d: %s"), Seed, *Layout.ErrorReason);
		return false;
	}

	// Never clear a playable layout or publish a candidate seed before solving it.
	ClearGenerated();
	if (!BuildGeometryFromLayout(Layout)) return false;
	BuildGatesFromLayout(Layout);
	BuildHiddenPassageEventFromLayout(Layout);
	BuildWanderingWatcherEventFromLayout(Layout);
	BuildEerieGlowDeadTreeEventFromLayout(Layout);
	BuildGhostRoseEventFromLayout(Layout);
	PublishMapData(Layout);
	if (GetNetMode() != NM_DedicatedServer)
	{
		// Published bounds include the fixed entrance, all three branches and
		// the lower hidden-passage chambers, even when T3 is in a different lane.
		FBox MazeBounds(ForceInit);
		for (const auto& Room : MapRooms) MazeBounds += Room.WorldBounds;
		for (const auto& Corridor : MapCorridors)
			for (const auto& Segment : Corridor.SegmentBoxes) MazeBounds += Segment;
		HedgeMazeGrade::Add(this, GeneratorRoot, MazeBounds);
	}

	GeneratedSeed = Seed;
	bLayoutReady = true;
	if (bLive && HasAuthority())
	{
		NetworkSeed = Seed;
		ForceNetUpdate();
	}

	if (UHedgeMazeProgressionSubsystem* ProgSub = UHedgeMazeProgressionSubsystem::Get(GetWorld()))
	{
		ProgSub->BindGenerator(this);
	}
	LayoutDescription = FString::Printf(
		TEXT("Seed=%d | Rooms=%d (L=%d C=%d R=%d + 6 Spine) | Corridors=%d (Min=%d, MaxStraight=%d, MaxAny=%d, LaneDeltaX=%d, MinGap=%d) | Cross=%d | Gates=%d/%d | HiddenPassage=%s(%s) | BossFountain=%d | Overlaps=%d"),
		Seed, Layout.Rooms.Num(),
		Layout.LeftBranchCount, Layout.CenterBranchCount, Layout.RightBranchCount,
		Layout.Corridors.Num(), Layout.MinCorridorLenCells, Layout.MaxStraightCorridorLenCells,
		Layout.MaxAnyCorridorLenCells, Layout.MaxLaneEndDeltaX, Layout.MinRoomGapCells,
		Layout.CrossRouteLinkCount, SpawnedGateActors.Num(), Layout.PlannedGateSocketCount,
		Layout.HiddenPassage.bValid ? *Layout.HiddenPassage.HostRoomCode.ToString() : TEXT("None"),
		Layout.HiddenPassage.bValid ? *Layout.HiddenPassage.HostBranchTag : TEXT("-"),
		SpawnedBossFountain.IsValid() ? 1 : 0, Layout.OverlapCount);

	// Serialize compact JSON manifest for headless QA, 2D topology map & runtime tools
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("seed"), Seed);
	Root->SetNumberField(TEXT("total_rooms"), Layout.Rooms.Num());
	Root->SetNumberField(TEXT("left_branch_rooms"), Layout.LeftBranchCount);
	Root->SetNumberField(TEXT("center_branch_rooms"), Layout.CenterBranchCount);
	Root->SetNumberField(TEXT("right_branch_rooms"), Layout.RightBranchCount);
	Root->SetNumberField(TEXT("corridors"), Layout.Corridors.Num());
	Root->SetNumberField(TEXT("min_room_gap_cells"), Layout.MinRoomGapCells);
	Root->SetNumberField(TEXT("min_corridor_len_cells"), Layout.MinCorridorLenCells);
	Root->SetNumberField(TEXT("max_straight_corridor_len_cells"), Layout.MaxStraightCorridorLenCells);
	Root->SetNumberField(TEXT("max_any_corridor_len_cells"), Layout.MaxAnyCorridorLenCells);
	Root->SetNumberField(TEXT("max_lane_end_delta_x"), Layout.MaxLaneEndDeltaX);
	Root->SetNumberField(TEXT("cross_route_links"), Layout.CrossRouteLinkCount);
	Root->SetNumberField(TEXT("portals"), Layout.Portals.Num());
	Root->SetNumberField(TEXT("planned_gate_sockets"), Layout.PlannedGateSocketCount);
	Root->SetNumberField(TEXT("pre_spawn_gates"), SpawnedGateActors.Num());
	Root->SetBoolField(TEXT("boss_fountain_spawned"), SpawnedBossFountain.IsValid());
	Root->SetNumberField(TEXT("overlaps"), Layout.OverlapCount);
	Root->SetBoolField(TEXT("all_reachable"), Layout.bAllReachable);

	if (Layout.HiddenPassage.bValid)
	{
		TSharedRef<FJsonObject> HpObj = MakeShared<FJsonObject>();
		HpObj->SetStringField(TEXT("event_id"), TEXT("hiddenPassage"));
		HpObj->SetStringField(TEXT("host_room"), Layout.HiddenPassage.HostRoomCode.ToString());
		HpObj->SetStringField(TEXT("branch"), Layout.HiddenPassage.HostBranchTag);
		HpObj->SetNumberField(TEXT("lane_index"), Layout.HiddenPassage.LaneIndex);
		HpObj->SetNumberField(TEXT("door_x0"), Layout.HiddenPassage.DoorX0);
		HpObj->SetNumberField(TEXT("outward_yaw_deg"), Layout.HiddenPassage.OutwardYawDeg);
		HpObj->SetNumberField(TEXT("portal_x"), Layout.HiddenPassage.PortalWorldLocation.X);
		HpObj->SetNumberField(TEXT("portal_y"), Layout.HiddenPassage.PortalWorldLocation.Y);
		HpObj->SetNumberField(TEXT("room01_x"), Layout.HiddenPassage.Room01WorldCenter.X);
		HpObj->SetNumberField(TEXT("room01_y"), Layout.HiddenPassage.Room01WorldCenter.Y);
		HpObj->SetNumberField(TEXT("room01_z"), Layout.HiddenPassage.Room01WorldCenter.Z);
		HpObj->SetNumberField(TEXT("boss_x"), Layout.HiddenPassage.BossArenaWorldCenter.X);
		HpObj->SetNumberField(TEXT("boss_y"), Layout.HiddenPassage.BossArenaWorldCenter.Y);
		HpObj->SetNumberField(TEXT("vault_gate_x"), Layout.HiddenPassage.VaultIronGateWorldLocation.X);
		HpObj->SetNumberField(TEXT("vault_gate_y"), Layout.HiddenPassage.VaultIronGateWorldLocation.Y);
		HpObj->SetNumberField(TEXT("vault_x"), Layout.HiddenPassage.VaultWorldCenter.X);
		HpObj->SetNumberField(TEXT("vault_y"), Layout.HiddenPassage.VaultWorldCenter.Y);
		HpObj->SetBoolField(TEXT("node_spawned"), SpawnedHiddenPassageNode.IsValid());
		Root->SetObjectField(TEXT("hidden_passage"), HpObj);
	}

	if (!ActiveWanderingWatcherRoomCode.IsNone())
	{
		TSharedRef<FJsonObject> WwObj = MakeShared<FJsonObject>();
		WwObj->SetStringField(TEXT("event_id"), TEXT("wanderingWatcher"));
		WwObj->SetStringField(TEXT("host_room"), ActiveWanderingWatcherRoomCode.ToString());
		WwObj->SetNumberField(TEXT("x"), ActiveWanderingWatcherSpawnLoc.X);
		WwObj->SetNumberField(TEXT("y"), ActiveWanderingWatcherSpawnLoc.Y);
		WwObj->SetNumberField(TEXT("z"), ActiveWanderingWatcherSpawnLoc.Z);
		WwObj->SetBoolField(TEXT("node_spawned"), SpawnedWanderingWatcherNode.IsValid());
		Root->SetObjectField(TEXT("wandering_watcher"), WwObj);
	}

	if (!ActiveEerieGlowDeadTreeRoomCode.IsNone())
	{
		TSharedRef<FJsonObject> EgtObj = MakeShared<FJsonObject>();
		EgtObj->SetStringField(TEXT("event_id"), TEXT("eerieGlowDeadTree"));
		EgtObj->SetStringField(TEXT("host_room"), ActiveEerieGlowDeadTreeRoomCode.ToString());
		EgtObj->SetNumberField(TEXT("x"), ActiveEerieGlowDeadTreeSpawnLoc.X);
		EgtObj->SetNumberField(TEXT("y"), ActiveEerieGlowDeadTreeSpawnLoc.Y);
		EgtObj->SetNumberField(TEXT("z"), ActiveEerieGlowDeadTreeSpawnLoc.Z);
		EgtObj->SetBoolField(TEXT("node_spawned"), SpawnedEerieGlowDeadTreeNode.IsValid());
		Root->SetObjectField(TEXT("eerie_glow_dead_tree"), EgtObj);
	}

	if (!ActiveGhostRoseRoomCode.IsNone())
	{
		TSharedRef<FJsonObject> GrsObj = MakeShared<FJsonObject>();
		GrsObj->SetStringField(TEXT("event_id"), TEXT("ghostRose"));
		GrsObj->SetStringField(TEXT("host_room"), ActiveGhostRoseRoomCode.ToString());
		GrsObj->SetNumberField(TEXT("x"), ActiveGhostRoseSpawnLoc.X);
		GrsObj->SetNumberField(TEXT("y"), ActiveGhostRoseSpawnLoc.Y);
		GrsObj->SetNumberField(TEXT("z"), ActiveGhostRoseSpawnLoc.Z);
		GrsObj->SetBoolField(TEXT("node_spawned"), SpawnedGhostRoseNode.IsValid());
		Root->SetObjectField(TEXT("ghost_rose"), GrsObj);
	}

	TArray<TSharedPtr<FJsonValue>> RoomArr;
	for (const FMazeRoom& R : Layout.Rooms)
	{
		TSharedRef<FJsonObject> RO = MakeShared<FJsonObject>();
		RO->SetNumberField(TEXT("id"), R.NodeId);
		RO->SetStringField(TEXT("code"), R.Code);
		if (!R.ThemeId.IsEmpty())
		{
			RO->SetStringField(TEXT("theme_id"), R.ThemeId);
		}
		RO->SetStringField(TEXT("centerpiece"), R.Centerpiece);
		RO->SetStringField(TEXT("name"), R.DisplayName);
		RO->SetStringField(TEXT("role"), R.Role);
		RO->SetStringField(TEXT("branch"), R.BranchTag);
		RO->SetBoolField(TEXT("event_ambush"), R.bEventAmbushRoom);
		RO->SetBoolField(TEXT("crimson_event"), R.bCrimsonEventSeal);
		RO->SetNumberField(TEXT("cells_w"), R.Rect.Width());
		RO->SetNumberField(TEXT("cells_h"), R.Rect.Height());
		RO->SetNumberField(TEXT("x0"), R.Rect.X0);
		RO->SetNumberField(TEXT("y0"), R.Rect.Y0);
		RoomArr.Add(MakeShared<FJsonValueObject>(RO));
	}
	Root->SetArrayField(TEXT("rooms"), RoomArr);

	TArray<TSharedPtr<FJsonValue>> CorrArr;
	for (const FMazeCorridor& C : Layout.Corridors)
	{
		TSharedRef<FJsonObject> CO = MakeShared<FJsonObject>();
		CO->SetNumberField(TEXT("id"), C.CorridorId);
		CO->SetNumberField(TEXT("from"), C.FromNodeId);
		CO->SetNumberField(TEXT("to"), C.ToNodeId);
		CO->SetNumberField(TEXT("len_cells"), C.LengthCells);
		CO->SetBoolField(TEXT("cross_route"), C.bCrossRoute);
		CorrArr.Add(MakeShared<FJsonValueObject>(CO));
	}
	Root->SetArrayField(TEXT("corridor_list"), CorrArr);

	TArray<TSharedPtr<FJsonValue>> GateArr;
	for (const auto& GPair : RoomGateSockets)
	{
		const bool bHasSpawned = RoomSpawnedGates.Contains(GPair.Key) && !RoomSpawnedGates[GPair.Key].IsEmpty();
		for (const FHedgeMazeRoomGateSocket& S : GPair.Value)
		{
			TSharedRef<FJsonObject> GO = MakeShared<FJsonObject>();
			GO->SetStringField(TEXT("room"), S.RoomCode.ToString());
			GO->SetStringField(TEXT("gate_role"), GateRoleToString(S.GateRole));
			GO->SetBoolField(TEXT("entry_only"), S.bIsEntrySide || S.bIsCrossRoute);
			GO->SetBoolField(TEXT("initially_locked"), S.bInitiallyLocked);
			GO->SetBoolField(TEXT("pre_spawned"), bHasSpawned);
			GO->SetNumberField(TEXT("gx"), (S.WorldLocation.X - DockWorldOrigin.X) / GridUnitCm);
			GO->SetNumberField(TEXT("gy"), (S.WorldLocation.Y - DockWorldOrigin.Y) / GridUnitCm);
			GateArr.Add(MakeShared<FJsonValueObject>(GO));
		}
	}
	Root->SetArrayField(TEXT("gates"), GateArr);

	FString OutJson;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	FJsonSerializer::Serialize(Root, Writer);
	LayoutManifestJson = OutJson;

	UE_LOG(LogHedgeMazeGen, Log, TEXT("[HedgeMazeGen] %s"), *LayoutDescription);
	return true;
}

FString AHedgeMazeDungeonGenerator::VerifySeedsBatchJson(int32 StartSeed, int32 Count)
{
	EnsureCatalogLoaded();
	const int32 SafeCount = FMath::Clamp(Count, 1, 500);
	int32 PassCount = 0;
	int32 FailCount = 0;
	int32 MinRooms = INT32_MAX, MaxRooms = 0;
	int32 MinCross = INT32_MAX, MaxCross = 0;
	int32 GlobalMinRoomGap = INT32_MAX;
	int32 GlobalMinCorrLen = INT32_MAX;
	int32 GlobalMaxStraightCorrLen = 0;
	int32 GlobalMaxAnyCorrLen = 0;
	int32 GlobalMaxLaneEndDeltaX = 0;
	int32 MinGateSockets = INT32_MAX, MaxGateSockets = 0;
	int32 MinPreSpawnGates = INT32_MAX, MaxPreSpawnGates = 0;
	int32 TotalOverlaps = 0;
	TArray<TSharedPtr<FJsonValue>> FailedSeeds;

	for (int32 i = 0; i < SafeCount; ++i)
	{
		const int32 S = StartSeed + i;
		FSolvedLayout L;
		if (SolveLayout(S, L))
		{
			PassCount++;
			MinRooms = FMath::Min(MinRooms, L.Rooms.Num());
			MaxRooms = FMath::Max(MaxRooms, L.Rooms.Num());
			MinCross = FMath::Min(MinCross, L.CrossRouteLinkCount);
			MaxCross = FMath::Max(MaxCross, L.CrossRouteLinkCount);
			GlobalMinRoomGap = FMath::Min(GlobalMinRoomGap, L.MinRoomGapCells);
			GlobalMinCorrLen = FMath::Min(GlobalMinCorrLen, L.MinCorridorLenCells);
			GlobalMaxStraightCorrLen = FMath::Max(GlobalMaxStraightCorrLen, L.MaxStraightCorridorLenCells);
			GlobalMaxAnyCorrLen = FMath::Max(GlobalMaxAnyCorrLen, L.MaxAnyCorridorLenCells);
			GlobalMaxLaneEndDeltaX = FMath::Max(GlobalMaxLaneEndDeltaX, L.MaxLaneEndDeltaX);
			MinGateSockets = FMath::Min(MinGateSockets, L.PlannedGateSocketCount);
			MaxGateSockets = FMath::Max(MaxGateSockets, L.PlannedGateSocketCount);
			MinPreSpawnGates = FMath::Min(MinPreSpawnGates, L.PreSpawnGateCount);
			MaxPreSpawnGates = FMath::Max(MaxPreSpawnGates, L.PreSpawnGateCount);
		}
		else
		{
			FailCount++;
			TotalOverlaps += L.OverlapCount;
			TSharedRef<FJsonObject> FO = MakeShared<FJsonObject>();
			FO->SetNumberField(TEXT("seed"), S);
			FO->SetStringField(TEXT("reason"), L.ErrorReason);
			FailedSeeds.Add(MakeShared<FJsonValueObject>(FO));
		}
	}

	TSharedRef<FJsonObject> Report = MakeShared<FJsonObject>();
	Report->SetNumberField(TEXT("start_seed"), StartSeed);
	Report->SetNumberField(TEXT("count"), SafeCount);
	Report->SetNumberField(TEXT("pass"), PassCount);
	Report->SetNumberField(TEXT("fail"), FailCount);
	Report->SetNumberField(TEXT("min_rooms"), MinRooms == INT32_MAX ? 0 : MinRooms);
	Report->SetNumberField(TEXT("max_rooms"), MaxRooms);
	Report->SetNumberField(TEXT("min_room_gap_cells"), GlobalMinRoomGap == INT32_MAX ? 0 : GlobalMinRoomGap);
	Report->SetNumberField(TEXT("min_corridor_len_cells"), GlobalMinCorrLen == INT32_MAX ? 0 : GlobalMinCorrLen);
	Report->SetNumberField(TEXT("max_straight_corridor_len_cells"), GlobalMaxStraightCorrLen);
	Report->SetNumberField(TEXT("max_any_corridor_len_cells"), GlobalMaxAnyCorrLen);
	Report->SetNumberField(TEXT("max_lane_end_delta_x"), GlobalMaxLaneEndDeltaX);
	Report->SetNumberField(TEXT("min_cross_route_links"), MinCross == INT32_MAX ? 0 : MinCross);
	Report->SetNumberField(TEXT("max_cross_route_links"), MaxCross);
	Report->SetNumberField(TEXT("min_planned_gate_sockets"), MinGateSockets == INT32_MAX ? 0 : MinGateSockets);
	Report->SetNumberField(TEXT("max_planned_gate_sockets"), MaxGateSockets);
	Report->SetNumberField(TEXT("min_pre_spawn_gates"), MinPreSpawnGates == INT32_MAX ? 0 : MinPreSpawnGates);
	Report->SetNumberField(TEXT("max_pre_spawn_gates"), MaxPreSpawnGates);
	Report->SetNumberField(TEXT("total_overlaps"), TotalOverlaps);
	Report->SetArrayField(TEXT("failures"), FailedSeeds);

	FString OutStr;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
	FJsonSerializer::Serialize(Report, Writer);
	return OutStr;
}

// =============================================================================
// MINECAVERN-PARITY DYNAMIC SEED-AWARE TELEPORT, GATE UNLOCK & REROLL COMMANDS
// =============================================================================

FString AHedgeMazeDungeonGenerator::GetAvailableRoomCodesSummary() const
{
	if (!bLayoutReady || MapRooms.IsEmpty())
	{
		return TEXT("Hedge Maze layout is not generated yet.");
	}

	TArray<FString> ThemeItems;
	TArray<FString> SpineItems;
	for (const FMineCavernMapRoom& MR : MapRooms)
	{
		if (MR.Role == TEXT("fixed_theme_1") || MR.Role == TEXT("fixed_theme_2"))
		{
			const TCHAR* NodeTag = (MR.Role == TEXT("fixed_theme_1")) ? TEXT("Theme1") : TEXT("Theme2");
			ThemeItems.Add(FString::Printf(TEXT("%s(%s @ %s.%s)"), *MR.Code, *MR.DisplayName, *MR.BranchTag, NodeTag));
		}
		else if (MR.Role != TEXT("small_transition") || MR.Code == TEXT("HM_Warmup"))
		{
			SpineItems.Add(FString::Printf(TEXT("%s(%s)"), *MR.Code, *MR.DisplayName));
		}
	}
	const FString HpInfo = ActiveHiddenPassage.bValid
		? FString::Printf(TEXT(" | HiddenPassage: %s(%s)"), *ActiveHiddenPassage.HostRoomCode.ToString(), *ActiveHiddenPassage.HostBranchTag)
		: FString();
	return FString::Printf(
		TEXT("Seed=%d | Themes: %s | Spine: %s%s"),
		GeneratedSeed,
		*FString::Join(ThemeItems, TEXT(", ")),
		*FString::Join(SpineItems, TEXT(", ")),
		*HpInfo);
}

int32 AHedgeMazeDungeonGenerator::UnlockAllGatesForDebug()
{
	if (!HasAuthority())
	{
		return 0;
	}
	int32 Opened = 0;
	for (const TWeakObjectPtr<AMineCavernPortcullisGate>& GWeak : SpawnedGateActors)
	{
		if (AMineCavernPortcullisGate* G = GWeak.Get())
		{
			G->SetGateLocked(false, /*bInstant=*/false);
			Opened++;
		}
	}
	LockedEncounterRooms.Reset();
	SyncReplicatedLockedRooms();
	return Opened;
}

bool AHedgeMazeDungeonGenerator::TeleportPlayerToRoom(
	APlayerController* PC,
	const FString& RoomQuery,
	bool bPreferCenter,
	FString& OutStatus)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		OutStatus = TEXT("World invalid.");
		return false;
	}
	if (!HasAuthority())
	{
		OutStatus = TEXT("TeleportRoom requires authority (Standalone / Listen Server host).");
		return false;
	}
	if (!bLayoutReady || MapRooms.IsEmpty())
	{
		OutStatus = TEXT("Hedge Maze layout is not generated yet.");
		return false;
	}

	const FString RawQuery = RoomQuery.TrimStartAndEnd();
	const FString UpperQuery = RawQuery.ToUpper();
	if (RawQuery.IsEmpty() || UpperQuery == TEXT("__LIST__") || UpperQuery == TEXT("LIST"))
	{
		OutStatus = GetAvailableRoomCodesSummary();
		return true;
	}

	if (!PC)
	{
		PC = WaterLocalView::Controller(World);
	}
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Pawn)
	{
		OutStatus = TEXT("No player pawn found to teleport.");
		return false;
	}

	// Canonical alias resolution (matching MineCavern's ergonomic English + Chinese aliases!)
	FString Canonical = UpperQuery;
	if (UpperQuery == TEXT("OSSUARY") || UpperQuery == TEXT("HM_THEME_OSSUARY") || UpperQuery == TEXT("THEME1")
		|| RawQuery.Contains(TEXT("骸骨")) || RawQuery.Contains(TEXT("月光")))
	{
		Canonical = TEXT("T1");
	}
	else if (UpperQuery == TEXT("BRIAR") || UpperQuery == TEXT("CLOISTER") || UpperQuery == TEXT("HM_THEME_BRIARCLOISTER")
		|| RawQuery.Contains(TEXT("哭泣")) || RawQuery.Contains(TEXT("回廊")))
	{
		Canonical = TEXT("T2");
	}
	else if (UpperQuery == TEXT("SUNKEN") || UpperQuery == TEXT("SUNKENFOUNTAIN") || UpperQuery == TEXT("HM_THEME_SUNKENFOUNTAIN")
		|| RawQuery.Contains(TEXT("沉陷")) || RawQuery.Contains(TEXT("迷苑")))
	{
		Canonical = TEXT("T3");
	}
	else if (UpperQuery == TEXT("THORNBELL") || UpperQuery == TEXT("BELL") || UpperQuery == TEXT("HM_THEME_THORNBELL")
		|| RawQuery.Contains(TEXT("棘钟")))
	{
		Canonical = TEXT("T4");
	}
	else if (UpperQuery == TEXT("WHISPER") || UpperQuery == TEXT("GARDEN") || UpperQuery == TEXT("HM_THEME_WHISPERGARDEN")
		|| RawQuery.Contains(TEXT("低语")) || RawQuery.Contains(TEXT("界碑")))
	{
		Canonical = TEXT("T5");
	}
	// Compatibility for the pasted T6l command. Do not strip arbitrary suffixes (T61, etc.).
	else if (UpperQuery == TEXT("T6L") || UpperQuery == TEXT("SUNDIAL") || UpperQuery == TEXT("OBSIDIAN") || UpperQuery == TEXT("HM_THEME_OBSIDIANSUNDIAL")
		|| RawQuery.Contains(TEXT("黑曜")) || RawQuery.Contains(TEXT("日晷")))
	{
		Canonical = TEXT("T6");
	}
	else if (UpperQuery == TEXT("RAVEN") || UpperQuery == TEXT("HM_THEME_BROKENWINGCOURT")
		|| RawQuery.Contains(TEXT("断翼")) || RawQuery.Contains(TEXT("鸦庭")))
	{
		Canonical = TEXT("T7");
	}
	else if (UpperQuery == TEXT("CANOPY") || UpperQuery == TEXT("HM_THEME_CANOPYREST")
		|| RawQuery.Contains(TEXT("沉眠")) || RawQuery.Contains(TEXT("石榻")))
	{
		Canonical = TEXT("T8");
	}
	else if (UpperQuery == TEXT("HPBOSS") || UpperQuery == TEXT("HIDDENBOSS") || UpperQuery == TEXT("HIDDEN_BOSS")
		|| UpperQuery == TEXT("HM_HIDDENPASSAGE_BOSS") || RawQuery.Contains(TEXT("隐藏首领")) || RawQuery.Contains(TEXT("隐藏BOSS")))
	{
		Canonical = TEXT("HM_HiddenPassage_Boss");
	}
	else if (UpperQuery == TEXT("HPVAULT") || UpperQuery == TEXT("HIDDENVAULT") || UpperQuery == TEXT("HIDDEN_VAULT")
		|| UpperQuery == TEXT("HM_HIDDENPASSAGE_VAULT") || RawQuery.Contains(TEXT("隐藏宝库")) || RawQuery.Contains(TEXT("隐藏秘宝")))
	{
		Canonical = TEXT("HM_HiddenPassage_Vault");
	}
	else if (UpperQuery == TEXT("HIDDENPASSAGE") || UpperQuery == TEXT("HIDDEN_PASSAGE") || UpperQuery == TEXT("HP")
		|| UpperQuery == TEXT("HM_HIDDENPASSAGE_R01") || RawQuery.Contains(TEXT("隐藏通道")) || RawQuery.Contains(TEXT("隐秘")))
	{
		return TeleportPlayerToHiddenPassage(PC, OutStatus);
	}
	else if (UpperQuery == TEXT("WANDERINGWATCHER") || UpperQuery == TEXT("WANDERING_WATCHER") || UpperQuery == TEXT("WATCHER")
		|| RawQuery.Contains(TEXT("游荡的观者")) || RawQuery.Contains(TEXT("无眼观者")))
	{
		return TeleportPlayerToWanderingWatcher(PC, OutStatus);
	}
	else if (UpperQuery == TEXT("EERIEGLOWDEADTREE") || UpperQuery == TEXT("EERIE_GLOW_DEAD_TREE") || UpperQuery == TEXT("GLOWTREE")
		|| UpperQuery == TEXT("EGT") || RawQuery.Contains(TEXT("幽光枯树")) || RawQuery.Contains(TEXT("枯树")))
	{
		return TeleportPlayerToEerieGlowDeadTree(PC, OutStatus);
	}
	else if (UpperQuery == TEXT("GHOSTROSE") || UpperQuery == TEXT("GHOST_ROSE") || UpperQuery == TEXT("ROSE")
		|| UpperQuery == TEXT("GRS") || RawQuery.Contains(TEXT("幽灵蔷薇")) || RawQuery.Contains(TEXT("蔷薇")))
	{
		return TeleportPlayerToGhostRose(PC, OutStatus);
	}
	else if (UpperQuery == TEXT("CAMP") || UpperQuery == TEXT("ENTRY") || UpperQuery == TEXT("START") || UpperQuery == TEXT("R8")
		|| RawQuery.Contains(TEXT("营地")) || RawQuery.Contains(TEXT("入口")))
	{
		Canonical = TEXT("HM_Camp00");
	}
	else if (UpperQuery == TEXT("WARMUP") || UpperQuery == TEXT("HM_T1") || RawQuery.Contains(TEXT("初入")))
	{
		Canonical = TEXT("HM_Warmup");
	}
	else if (UpperQuery == TEXT("HUBSPLIT") || UpperQuery == TEXT("SPLIT") || UpperQuery == TEXT("R10")
		|| RawQuery.Contains(TEXT("分流")))
	{
		Canonical = TEXT("HM_HubSplit");
	}
	else if (UpperQuery == TEXT("HUBCONV") || UpperQuery == TEXT("CONV") || UpperQuery == TEXT("R_CONV")
		|| RawQuery.Contains(TEXT("汇聚")))
	{
		Canonical = TEXT("HM_HubConv");
	}
	else if (UpperQuery == TEXT("BOSS") || UpperQuery == TEXT("FOUNTAIN") || UpperQuery == TEXT("R12")
		|| RawQuery.Contains(TEXT("首领")) || RawQuery.Contains(TEXT("喷泉")) || RawQuery.Contains(TEXT("王庭")))
	{
		Canonical = TEXT("HM_Boss");
	}
	else if (UpperQuery == TEXT("VAULT") || UpperQuery == TEXT("TREASURE") || UpperQuery == TEXT("TREASUREVAULT")
		|| RawQuery.Contains(TEXT("宝库")) || RawQuery.Contains(TEXT("宝箱")) || RawQuery.Contains(TEXT("秘宝")))
	{
		Canonical = TEXT("HM_TreasureVault");
	}

	const FMineCavernMapRoom* FoundRoom = nullptr;
	// 1) Exact code or ThemeId match
	for (const FMineCavernMapRoom& MR : MapRooms)
	{
		if (MR.Code.Equals(Canonical, ESearchCase::IgnoreCase) || MR.Code.Equals(RawQuery, ESearchCase::IgnoreCase))
		{
			FoundRoom = &MR;
			break;
		}
		if (const FString* TId = RoomThemeIdByCode.Find(MR.Code))
		{
			if (TId->Equals(RawQuery, ESearchCase::IgnoreCase) || TId->Equals(Canonical, ESearchCase::IgnoreCase))
			{
				FoundRoom = &MR;
				break;
			}
		}
	}
	// 2) Display-name substring fallback
	if (!FoundRoom && !RawQuery.IsEmpty())
	{
		for (const FMineCavernMapRoom& MR : MapRooms)
		{
			if (!MR.DisplayName.IsEmpty() && MR.DisplayName.Contains(RawQuery))
			{
				FoundRoom = &MR;
				break;
			}
		}
	}
	if (!FoundRoom)
	{
		OutStatus = FString::Printf(TEXT("Room '%s' not found on Seed %d. Use fps.HedgeMaze.TeleportRoom list for the active codes. %s"),
			*RawQuery, GeneratedSeed, *GetAvailableRoomCodesSummary());
		return false;
	}

	float HalfHeight = 96.0f;
	if (const ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (const UCapsuleComponent* Cap = Char->GetCapsuleComponent())
		{
			HalfHeight = FMath::Max(44.0f, Cap->GetScaledCapsuleHalfHeight());
		}
	}

	const FVector RoomCenter = FoundRoom->InteriorCenter;
	FVector TargetLoc = RoomCenter;
	if (FoundRoom->Code == TEXT("HM_Camp00"))
	{
		TargetLoc = FVector(0.0, 0.0, 0.0);
	}
	else if (FoundRoom->Code == TEXT("HM_Warmup"))
	{
		TargetLoc = FVector(2450.0, 0.0, 0.0);
	}
	else if (FoundRoom->Role == TEXT("hidden_boss") || FoundRoom->Role == TEXT("hidden_vault") || FoundRoom->Role == TEXT("hidden_passage"))
	{
		// Oriented subterranean rooms extend along OutwardYawDeg (-90 Left / +90 Right): place cleanly inside entrance facing inward!
		const double LocalX = bPreferCenter ? (FoundRoom->LocalExitX * 0.42) : 340.0;
		TargetLoc = FoundRoom->WorldTransform.TransformPosition(FVector(LocalX, 0.0, 0.0));
	}
	else if (bPreferCenter && FoundRoom->Role == TEXT("convergence_hub"))
	{
		TargetLoc = RoomCenter + FVector(-305., 0., 0.);
	}
	else if (bPreferCenter && FoundRoom->Code == TEXT("T6"))
	{
		// Outside the 2.08 m dial and inside the 3.03 m inlay. Keep the central sightline.
		TargetLoc = RoomCenter + FVector(-265., 0., 0.);
	}
	else if (bPreferCenter && FoundRoom->Code == TEXT("T2"))
	{
		TargetLoc = RoomCenter + FVector(-245., 0., 0.);
	}
	else if (bPreferCenter && FoundRoom->Code == TEXT("T3"))
	{
		// Stand on the pool floor in front of the stone pedestal.
		TargetLoc = RoomCenter + FVector(-245., 0., 0.);
	}
	else if (bPreferCenter)
	{
		// Avoid landing inside the 9.6m central God Space Fountain in Boss Arena; T1 dais (+35cm) is open & walkable!
		TargetLoc = (FoundRoom->Role == TEXT("stage_boss"))
			? (RoomCenter + FVector(-640.0, 0.0, 0.0))
			: RoomCenter;
	}
	else
	{
		// Default (matching MineCavern): stand cleanly inside the West entrance doorway facing East into the room!
		const double SafeX = FMath::Min(RoomCenter.X, FoundRoom->WorldBounds.Min.X + 240.0);
		TargetLoc = FVector(SafeX, RoomCenter.Y, FoundRoom->GroundZ);
	}

	FCollisionQueryParams QP(SCENE_QUERY_STAT(HedgeMazeTeleportSnap), true);
	QP.AddIgnoredActor(Pawn);
	FHitResult GroundHit;
	if (World->LineTraceSingleByChannel(
		GroundHit,
		FVector(TargetLoc.X, TargetLoc.Y, TargetLoc.Z + 220.0),
		FVector(TargetLoc.X, TargetLoc.Y, TargetLoc.Z - 420.0),
		ECC_WorldStatic,
		QP))
	{
		TargetLoc.Z = GroundHit.ImpactPoint.Z + HalfHeight + 6.0;
	}
	else
	{
		TargetLoc.Z = FoundRoom->GroundZ + HalfHeight + 12.0;
	}

	FVector LookDir = (FoundRoom->Code == TEXT("HM_Camp00") || FoundRoom->Code == TEXT("HM_Warmup"))
		? FVector(1.0, 0.0, 0.0)
		: (RoomCenter - TargetLoc);
	LookDir.Z = 0.0;
	const double LookYaw = LookDir.IsNearlyZero()
		? 0.0
		: FMath::RadiansToDegrees(FMath::Atan2(LookDir.Y, LookDir.X));
	const FRotator FinalRot(0.0, LookYaw, 0.0);

	const bool bThemed = RoomThemeIdByCode.Contains(FoundRoom->Code);
	if (!Pawn->TeleportTo(TargetLoc, FinalRot, /*bIsATest=*/false, /*bNoCheck=*/!bThemed))
	{
		OutStatus = FString::Printf(TEXT("Could not teleport to %s (%s) on seed %d. Landing blocked."),
			*FoundRoom->Code, *FoundRoom->DisplayName, GeneratedSeed);
		return false;
	}
	TargetLoc = Pawn->GetActorLocation();
	if (ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (UCharacterMovementComponent* CMC = Char->GetCharacterMovement())
		{
			CMC->StopMovementImmediately();
		}
	}
	PC->SetControlRotation(FinalRot);
	UpdateClientLightHibernation();

	const TCHAR* NodeSlot = (FoundRoom->Role == TEXT("fixed_theme_1"))
		? TEXT("Theme1")
		: ((FoundRoom->Role == TEXT("fixed_theme_2")) ? TEXT("Theme2") : *FoundRoom->Role);
	OutStatus = FString::Printf(
		TEXT("Teleported to %s (%s) [Branch=%s, Node=%s, Seed=%d] at (%.0f, %.0f, %.0f)"),
		*FoundRoom->Code, *FoundRoom->DisplayName, *FoundRoom->BranchTag, NodeSlot, GeneratedSeed,
		TargetLoc.X, TargetLoc.Y, TargetLoc.Z);
	UE_LOG(LogHedgeMazeGen, Display, TEXT("[HedgeMaze] %s"), *OutStatus);
	return true;
}

namespace
{
static AHedgeMazeDungeonGenerator* FindHedgeMazeGeneratorInWorld(UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}
	for (TActorIterator<AHedgeMazeDungeonGenerator> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			return *It;
		}
	}
	return nullptr;
}

static void EmitHedgeMazeConsoleMsg(const FString& Msg, const FColor& Color)
{
	UE_LOG(LogHedgeMazeGen, Display, TEXT("[HedgeMaze] %s"), *Msg);
	if (GEngine)
	{
		GEngine->AddOnScreenDebugMessage(-1, 6.5f, Color, FString::Printf(TEXT("[HedgeMaze] %s"), *Msg));
	}
}

static void SetHedgeMazeGrade(const TArray<FString>& Args, UWorld* World)
{
	auto* Grade = HedgeMazeGrade::Find(FindHedgeMazeGeneratorInWorld(World));
	if (!Grade)
	{
		EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫，等待布局生成。"), FColor::Yellow);
		return;
	}
	if (!Args.IsEmpty() && Args[0].IsNumeric())
		Grade->BlendWeight = FMath::Clamp(FCString::Atof(*Args[0]), 0.f, 1.f);
	EmitHedgeMazeConsoleMsg(FString::Printf(TEXT("树篱迷宫本机调色 %.0f%%  ·  fps.HedgeMaze.Grade 0 / 1"), Grade->BlendWeight*100.f), FColor::Green);
}
static FAutoConsoleCommandWithWorldAndArgs CmdHedgeMazeGrade(
	TEXT("fps.HedgeMaze.Grade"),
	TEXT("Local maze grading for the current layout. 0 = off, 1 = full (default), or a blend weight."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&SetHedgeMazeGrade));
static FAutoConsoleCommandWithWorldAndArgs CmdHedgeSpringGrade(
	TEXT("fps.HedgeMaze.SpringGrade"),
	TEXT("Compatibility alias for fps.HedgeMaze.Grade."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&SetHedgeMazeGrade));

static FAutoConsoleCommandWithWorldAndArgs CmdHedgeMazeTeleportRoom(
	TEXT("fps.HedgeMaze.TeleportRoom"),
	TEXT("Teleports the player into any generated Hedge Maze room on the current random seed. Usage: fps.HedgeMaze.TeleportRoom T1|T2|T3|T4|T5|T6|T7|T8|Canopy|Raven|Sundial|Ossuary|Camp|Warmup|HubSplit|HubConv|Boss|Vault|list [center]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World)
	{
		AHedgeMazeDungeonGenerator* Gen = FindHedgeMazeGeneratorInWorld(World);
		if (!Gen)
		{
			EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫（open /Game/GameMaps/Design/L_HedgeMaze_Subject），再执行传送命令。"), FColor::Yellow);
			return;
		}
		if (Args.Num() == 0 || Args[0].Equals(TEXT("list"), ESearchCase::IgnoreCase))
		{
			EmitHedgeMazeConsoleMsg(Gen->GetAvailableRoomCodesSummary(), FColor::Cyan);
			return;
		}
		const bool bPreferCenter = (Args.Num() >= 2 && Args[1].Equals(TEXT("center"), ESearchCase::IgnoreCase));
		FString Status;
		const bool bOk = Gen->TeleportPlayerToRoom(WaterLocalView::Controller(World), Args[0], bPreferCenter, Status);
		EmitHedgeMazeConsoleMsg(Status, bOk ? FColor::Green : FColor::Yellow);
	}));

static FAutoConsoleCommandWithWorld CmdHedgeMazeUnlockAllGates(
	TEXT("fps.HedgeMaze.UnlockAllGates"),
	TEXT("Opens all iron portcullis gates inside the Hedge Maze for debug inspection."),
	FConsoleCommandWithWorldDelegate::CreateStatic([](UWorld* World)
	{
		AHedgeMazeDungeonGenerator* Gen = FindHedgeMazeGeneratorInWorld(World);
		if (!Gen)
		{
			EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫（open /Game/GameMaps/Design/L_HedgeMaze_Subject）。"), FColor::Yellow);
			return;
		}
		const int32 Opened = Gen->UnlockAllGatesForDebug();
		EmitHedgeMazeConsoleMsg(FString::Printf(TEXT("已开启树篱迷宫全部 %d 座铁栅门。"), Opened), FColor::Green);
	}));

static FAutoConsoleCommandWithWorldAndArgs CmdHedgeMazeRerollSeed(
	TEXT("fps.HedgeMaze.RerollSeed"),
	TEXT("Rebuilds the Hedge Maze live on a new random seed (or an explicit seed). Usage: fps.HedgeMaze.RerollSeed [Seed]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World)
	{
		AHedgeMazeDungeonGenerator* Gen = FindHedgeMazeGeneratorInWorld(World);
		if (!Gen)
		{
			EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫（open /Game/GameMaps/Design/L_HedgeMaze_Subject）。"), FColor::Yellow);
			return;
		}
		if (!Gen->HasAuthority())
		{
			EmitHedgeMazeConsoleMsg(TEXT("RerollSeed requires authority (Standalone / Listen Server host)."), FColor::Yellow);
			return;
		}
		int32 NewSeed = (Args.Num() >= 1) ? FCString::Atoi(*Args[0]) : 0;
		if (NewSeed <= 0)
		{
			NewSeed = FMath::RandRange(10001, 9999999);
		}
		const bool bOk = Gen->GenerateWithSeed(NewSeed);
		if (bOk)
		{
			EmitHedgeMazeConsoleMsg(FString::Printf(TEXT("已重随机生成树篱迷宫！%s"), *Gen->GetAvailableRoomCodesSummary()), FColor::Green);
		}
		else
		{
			EmitHedgeMazeConsoleMsg(FString::Printf(TEXT("重随机种子 %d 失败。"), NewSeed), FColor::Red);
		}
	}));

static FAutoConsoleCommandWithWorld CmdHedgeMazeTeleportHiddenPassage(
	TEXT("fps.HedgeMaze.TeleportHiddenPassage"),
	TEXT("Teleports the player directly in front of the active Hedge Maze Hidden Passage Stone Sentinel Portal."),
	FConsoleCommandWithWorldDelegate::CreateStatic([](UWorld* World)
	{
		AHedgeMazeDungeonGenerator* Gen = FindHedgeMazeGeneratorInWorld(World);
		if (!Gen)
		{
			EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫（open /Game/GameMaps/Design/L_HedgeMaze_Subject）。"), FColor::Yellow);
			return;
		}
		FString Status;
		const bool bOk = Gen->TeleportPlayerToHiddenPassage(WaterLocalView::Controller(World), Status);
		EmitHedgeMazeConsoleMsg(Status, bOk ? FColor::Green : FColor::Yellow);
	}));

static FAutoConsoleCommandWithWorld CmdHedgeMazeTeleportWanderingWatcher(
	TEXT("fps.HedgeMaze.TeleportWanderingWatcher"),
	TEXT("Teleports the player cleanly into the courtyard hosting the active Crimson Event 「游荡的观者 (wanderingWatcher)」."),
	FConsoleCommandWithWorldDelegate::CreateStatic([](UWorld* World)
	{
		AHedgeMazeDungeonGenerator* Gen = FindHedgeMazeGeneratorInWorld(World);
		if (!Gen)
		{
			EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫（open /Game/GameMaps/Design/L_HedgeMaze_Subject）。"), FColor::Yellow);
			return;
		}
		FString Status;
		const bool bOk = Gen->TeleportPlayerToWanderingWatcher(WaterLocalView::Controller(World), Status);
		EmitHedgeMazeConsoleMsg(Status, bOk ? FColor::Green : FColor::Yellow);
	}));

static FAutoConsoleCommandWithWorld CmdHedgeMazeTeleportEerieGlowDeadTree(
	TEXT("fps.HedgeMaze.TeleportEerieGlowDeadTree"),
	TEXT("Teleports the player cleanly into the courtyard hosting HedgeMaze Gold Event 「诡异的幽光枯树 (eerieGlowDeadTree)」."),
	FConsoleCommandWithWorldDelegate::CreateStatic([](UWorld* World)
	{
		AHedgeMazeDungeonGenerator* Gen = FindHedgeMazeGeneratorInWorld(World);
		if (!Gen)
		{
			EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫（open /Game/GameMaps/Design/L_HedgeMaze_Subject）。"), FColor::Yellow);
			return;
		}
		FString Status;
		const bool bOk = Gen->TeleportPlayerToEerieGlowDeadTree(WaterLocalView::Controller(World), Status);
		EmitHedgeMazeConsoleMsg(Status, bOk ? FColor::Green : FColor::Yellow);
	}));

static FAutoConsoleCommandWithWorld CmdHedgeMazeTeleportGhostRose(
	TEXT("fps.HedgeMaze.TeleportGhostRose"),
	TEXT("Teleports the player cleanly into the courtyard hosting HedgeMaze Gold Event 「幽灵蔷薇 (ghostRose)」."),
	FConsoleCommandWithWorldDelegate::CreateStatic([](UWorld* World)
	{
		AHedgeMazeDungeonGenerator* Gen = FindHedgeMazeGeneratorInWorld(World);
		if (!Gen)
		{
			EmitHedgeMazeConsoleMsg(TEXT("请先进入树篱迷宫（open /Game/GameMaps/Design/L_HedgeMaze_Subject）。"), FColor::Yellow);
			return;
		}
		FString Status;
		const bool bOk = Gen->TeleportPlayerToGhostRose(WaterLocalView::Controller(World), Status);
		EmitHedgeMazeConsoleMsg(Status, bOk ? FColor::Green : FColor::Yellow);
	}));

static FAutoConsoleCommandWithWorld CmdHedgeMazeGiveHorrificEyeball(
	TEXT("fps.HedgeMaze.GiveHorrificEyeball"),
	TEXT("Grants 1 carried 「恐怖的眼球 (horrific_eyeball)」 into the local player's backpack for testing the Hidden Passage."),
	FConsoleCommandWithWorldDelegate::CreateStatic([](UWorld* World)
	{
		if (!World)
		{
			return;
		}
		if (World->GetNetMode() == NM_Client)
		{
			EmitHedgeMazeConsoleMsg(TEXT("仅限单机或房主/服务端执行 fps.HedgeMaze.GiveHorrificEyeball（联机客机请使用 F6 生成）。"), FColor::Yellow);
			return;
		}
		APlayerController* PC = WaterLocalView::Controller(World);
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		UColdSteelStatusModel* Model = Pawn ? ColdSteelAuthority::ForPawn(Pawn) : ColdSteelAuthority::Model(World);
		if (!Model)
		{
			EmitHedgeMazeConsoleMsg(TEXT("未能获取角色状态模型（请先进入游戏世界）。"), FColor::Yellow);
			return;
		}
		if (Model->AddItem(TEXT("horrific_eyeball"), 1))
		{
			EmitHedgeMazeConsoleMsg(TEXT("已向随身背包发放关键道具：恐怖的眼球 (horrific_eyeball) x1。"), FColor::Green);
		}
		else
		{
			EmitHedgeMazeConsoleMsg(TEXT("发放「恐怖的眼球」失败（背包可能已满或 items.json 未加载该条目）。"), FColor::Red);
		}
	}));
}

void AHedgeMazeDungeonGenerator::BuildHiddenPassageEventFromLayout(const FSolvedLayout& Layout)
{
	ActiveHiddenPassage = Layout.HiddenPassage;
	if (!Layout.HiddenPassage.bValid)
	{
		return;
	}

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	// Multiplayer contract: ONLY authority spawns replicated ADungeonRandomEventNode;
	// clients receive it via replication and snap to exact closed/opened state in OnRep_HiddenPassageState!
	if (World->IsGameWorld() && !HasAuthority())
	{
		return;
	}

	const FHedgeMazeHiddenPassagePlacement& HP = Layout.HiddenPassage;
	FActorSpawnParameters SP;
	SP.OverrideLevel = GetLevel();
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>(
		ADungeonRandomEventNode::StaticClass(),
		HP.PortalWorldLocation,
		FRotator(0.0, HP.OutwardYawDeg, 0.0),
		SP);
	if (!Node)
	{
		UE_LOG(LogHedgeMazeGen, Warning, TEXT("[HedgeMazeGen] Failed to spawn Hidden Passage ADungeonRandomEventNode at %s"), *HP.PortalWorldLocation.ToString());
		return;
	}

	const int32 EventSeed = Layout.Seed ^ 0x53454E54; // "SENT" deterministic seed
	Node->ConfigureEvent(FName(TEXT("hiddenPassage")), HP.HostRoomCode.ToString(), EventSeed, TEXT("C"));
	Node->SetLocksExitGate(false);
	Node->Tags.Add(TEXT("HedgeMaze.ExclusiveEvent"));
	Node->Tags.Add(TEXT("HedgeMaze.HiddenPassage"));
#if WITH_EDITOR
	Node->SetActorLabel(FString::Printf(TEXT("HM_Event_HiddenPassage_%s_%s"), *HP.HostBranchTag, *HP.HostRoomCode.ToString()));
#endif
	SpawnedHiddenPassageNode = Node;
	UE_LOG(LogHedgeMazeGen, Log, TEXT("[HedgeMazeGen] Spawned Hidden Passage portal in %s (%s lane) at %s Yaw=%.0f -> Room01=%s"),
		*HP.HostRoomCode.ToString(), *HP.HostBranchTag, *HP.PortalWorldLocation.ToString(), HP.OutwardYawDeg, *HP.Room01WorldCenter.ToString());
}

bool AHedgeMazeDungeonGenerator::TeleportPlayerToHiddenPassage(APlayerController* PC, FString& OutStatus) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		OutStatus = TEXT("Invalid world.");
		return false;
	}
	if (!HasAuthority())
	{
		OutStatus = TEXT("TeleportHiddenPassage requires authority (Standalone / Listen Server host).");
		return false;
	}
	if (!bLayoutReady || !ActiveHiddenPassage.bValid)
	{
		OutStatus = TEXT("当前种子未生成隐藏通道（请先进入或重随树篱迷宫）。");
		return false;
	}

	if (!PC)
	{
		PC = WaterLocalView::Controller(World);
	}
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Pawn)
	{
		OutStatus = TEXT("未找到可传送的玩家角色。");
		return false;
	}

	// Place player 280 cm inside the host transition room directly facing the Stone Sentinel Portal!
	const FTransform PortalXform(FRotator(0.0, ActiveHiddenPassage.OutwardYawDeg, 0.0), ActiveHiddenPassage.PortalWorldLocation);
	float HalfHeight = 90.0f;
	if (const ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (const UCapsuleComponent* Cap = Char->GetCapsuleComponent())
		{
			HalfHeight = Cap->GetScaledCapsuleHalfHeight();
		}
	}
	const FVector TargetLoc = PortalXform.TransformPosition(FVector(-280.0, 0.0, double(HalfHeight) + 8.0));
	const FRotator FacePortalRot(0.0, ActiveHiddenPassage.OutwardYawDeg, 0.0);

	if (ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (UCharacterMovementComponent* Move = Char->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
	}
	Pawn->TeleportTo(TargetLoc, FacePortalRot, false, true);
	if (PC)
	{
		PC->SetControlRotation(FacePortalRot);
	}

	OutStatus = FString::Printf(
		TEXT("已传送至隐藏通道入口前！宿主房=%s (%s侧外路) | 入口=%s | 下方石室=%s（可用 fps.HedgeMaze.GiveHorrificEyeball 发放「恐怖的眼球」）"),
		*ActiveHiddenPassage.HostRoomCode.ToString(),
		*ActiveHiddenPassage.HostBranchTag,
		*ActiveHiddenPassage.PortalWorldLocation.ToCompactString(),
		*ActiveHiddenPassage.Room01WorldCenter.ToCompactString());
	return true;
}

void AHedgeMazeDungeonGenerator::BuildWanderingWatcherEventFromLayout(const FSolvedLayout& Layout)
{
	ActiveWanderingWatcherRoomCode = NAME_None;
	ActiveWanderingWatcherSpawnLoc = FVector::ZeroVector;

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (World->IsGameWorld() && !HasAuthority())
	{
		return;
	}

	// Prefer a Crimson-flagged mid-lane transition room distinct from the Hidden Passage host room so both HedgeMaze exclusive events shine cleanly!
	TArray<const FMazeRoom*> Preferred;
	TArray<const FMazeRoom*> Fallback;
	for (const FMazeRoom& R : Layout.Rooms)
	{
		if (!R.bBuiltByGenerator || R.Role != TEXT("small_transition"))
		{
			continue;
		}
		const bool bIsHiddenHost = Layout.HiddenPassage.bValid && (FName(*R.Code) == Layout.HiddenPassage.HostRoomCode);
		if (R.bCrimsonEventSeal && !bIsHiddenHost)
		{
			Preferred.Add(&R);
		}
		else if (!bIsHiddenHost)
		{
			Fallback.Add(&R);
		}
	}
	const TArray<const FMazeRoom*>& Pool = !Preferred.IsEmpty() ? Preferred : Fallback;
	if (Pool.IsEmpty())
	{
		return;
	}

	FRandomStream EventRng(Layout.Seed ^ 0x57415443); // "WATC"
	const FMazeRoom* Host = Pool[EventRng.RandRange(0, Pool.Num() - 1)];
	if (!Host)
	{
		return;
	}

	const double CenterGX = 0.5 * (double(Host->Rect.X0) + double(Host->Rect.X1));
	const double CenterGY = 0.5 * (double(Host->Rect.Y0) + double(Host->Rect.Y1));
	const FVector RoomCenter = GridPointToWorld(CenterGX, CenterGY, 0.0);
	const FVector RoomHalfExtent(
		double(Host->Rect.Width()) * GridUnitCm * 0.5,
		double(Host->Rect.Height()) * GridUnitCm * 0.5,
		420.0);

	// Ensure doorway portcullis gates exist on this room so combat lock/unlock works seamlessly even if picked from fallback!
	EnsureRoomEncounterGatesSpawned(FName(*Host->Code));

	FActorSpawnParameters SP;
	SP.OverrideLevel = GetLevel();
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	// Face -X (toward players entering from the West / Hub_Split side)
	ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>(
		ADungeonRandomEventNode::StaticClass(),
		RoomCenter,
		FRotator(0.0, 180.0, 0.0),
		SP);
	if (!Node)
	{
		UE_LOG(LogHedgeMazeGen, Warning, TEXT("[HedgeMazeGen] Failed to spawn WanderingWatcher node in %s"), *Host->Code);
		return;
	}

	const int32 EventSeed = Layout.Seed ^ 0x57415443;
	Node->ConfigureEvent(FName(TEXT("wanderingWatcher")), Host->Code, EventSeed, TEXT("C"));
	Node->SetLocksExitGate(false);
	TArray<FVector> InteriorAnchors = {
		RoomCenter,
		RoomCenter + FVector(180.0, 0.0, 0.0),
		RoomCenter + FVector(-180.0, 0.0, 0.0),
		RoomCenter + FVector(0.0, 180.0, 0.0),
		RoomCenter + FVector(0.0, -180.0, 0.0),
	};
	Node->SetRoomHazardVolume(RoomCenter, FRotator::ZeroRotator, RoomHalfExtent, InteriorAnchors);
	Node->SetAmbushSpawnAnchors(InteriorAnchors);
	Node->Tags.Add(TEXT("HedgeMaze.ExclusiveEvent"));
	Node->Tags.Add(TEXT("HedgeMaze.WanderingWatcher"));
#if WITH_EDITOR
	Node->SetActorLabel(FString::Printf(TEXT("HM_Event_WanderingWatcher_%s_%s"), *Host->BranchTag, *Host->Code));
#endif
	SpawnedWanderingWatcherNode = Node;
	ActiveWanderingWatcherRoomCode = FName(*Host->Code);
	ActiveWanderingWatcherSpawnLoc = RoomCenter;

	UE_LOG(LogHedgeMazeGen, Log, TEXT("[HedgeMazeGen] Spawned Crimson Event WanderingWatcher in %s (%s lane, %dx%d cells) at %s"),
		*Host->Code, *Host->BranchTag, Host->Rect.Width(), Host->Rect.Height(), *RoomCenter.ToString());
}

bool AHedgeMazeDungeonGenerator::TeleportPlayerToWanderingWatcher(APlayerController* PC, FString& OutStatus) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		OutStatus = TEXT("Invalid world.");
		return false;
	}
	if (!HasAuthority())
	{
		OutStatus = TEXT("TeleportWanderingWatcher requires authority (Standalone / Listen Server host).");
		return false;
	}
	if (!bLayoutReady || ActiveWanderingWatcherRoomCode.IsNone())
	{
		OutStatus = TEXT("当前种子未生成「游荡的观者」事件（请先进入或重随树篱迷宫）。");
		return false;
	}
	if (!PC)
	{
		PC = WaterLocalView::Controller(World);
	}
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Pawn)
	{
		OutStatus = TEXT("未找到可传送的玩家角色。");
		return false;
	}

	float HalfHeight = 90.0f;
	if (const ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (const UCapsuleComponent* Cap = Char->GetCapsuleComponent())
		{
			HalfHeight = Cap->GetScaledCapsuleHalfHeight();
		}
	}
	const FVector TargetLoc = ActiveWanderingWatcherSpawnLoc + FVector(-340.0, 0.0, double(HalfHeight) + 8.0);
	const FRotator FaceWatcherRot(0.0, 0.0, 0.0);
	if (ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (UCharacterMovementComponent* Move = Char->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
	}
	Pawn->TeleportTo(TargetLoc, FaceWatcherRot, false, true);
	if (PC)
	{
		PC->SetControlRotation(FaceWatcherRot);
	}
	OutStatus = FString::Printf(
		TEXT("已传送至红色事件「游荡的观者」庭院！宿主房=%s | 坐标=%s（可用 fps.HedgeMaze.GiveHorrificEyeball 发放「恐怖的眼球」）"),
		*ActiveWanderingWatcherRoomCode.ToString(),
		*ActiveWanderingWatcherSpawnLoc.ToCompactString());
	return true;
}

void AHedgeMazeDungeonGenerator::BuildEerieGlowDeadTreeEventFromLayout(const FSolvedLayout& Layout)
{
	ActiveEerieGlowDeadTreeRoomCode = NAME_None;
	ActiveEerieGlowDeadTreeSpawnLoc = FVector::ZeroVector;

	UWorld* World = GetWorld();
	if (!World || (World->IsGameWorld() && !HasAuthority()))
	{
		return;
	}

	TArray<const FMazeRoom*> Pool;
	for (const FMazeRoom& R : Layout.Rooms)
	{
		if (!R.bBuiltByGenerator || R.Role != TEXT("small_transition"))
		{
			continue;
		}
		const FName CodeName(*R.Code);
		const bool bIsHiddenHost = Layout.HiddenPassage.bValid && (CodeName == Layout.HiddenPassage.HostRoomCode);
		if (bIsHiddenHost || CodeName == ActiveWanderingWatcherRoomCode || CodeName == ActiveGhostRoseRoomCode)
		{
			continue;
		}
		Pool.Add(&R);
	}
	if (Pool.IsEmpty())
	{
		return;
	}

	FRandomStream EventRng(Layout.Seed ^ 0x45475437); // "EGT7"
	const FMazeRoom* Host = Pool[EventRng.RandRange(0, Pool.Num() - 1)];
	if (!Host)
	{
		return;
	}

	const double CenterGX = 0.5 * (double(Host->Rect.X0) + double(Host->Rect.X1));
	const double CenterGY = 0.5 * (double(Host->Rect.Y0) + double(Host->Rect.Y1));
	const FVector RoomCenter = GridPointToWorld(CenterGX, CenterGY, 0.0);
	const FVector RoomHalfExtent(
		double(Host->Rect.Width()) * GridUnitCm * 0.5,
		double(Host->Rect.Height()) * GridUnitCm * 0.5,
		420.0);

	FActorSpawnParameters SP;
	SP.OverrideLevel = GetLevel();
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>(
		ADungeonRandomEventNode::StaticClass(),
		RoomCenter,
		FRotator(0.0, 180.0, 0.0),
		SP);
	if (!Node)
	{
		UE_LOG(LogHedgeMazeGen, Warning, TEXT("[HedgeMazeGen] Failed to spawn EerieGlowDeadTree node in %s"), *Host->Code);
		return;
	}

	const int32 EventSeed = Layout.Seed ^ 0x45475437;
	Node->ConfigureEvent(FName(TEXT("eerieGlowDeadTree")), Host->Code, EventSeed, TEXT("C"));
	Node->SetLocksExitGate(false);
	TArray<FVector> InteriorAnchors = {
		RoomCenter + FVector(320.0, 0.0, 0.0),
		RoomCenter + FVector(-320.0, 0.0, 0.0),
		RoomCenter + FVector(0.0, 240.0, 0.0),
		RoomCenter + FVector(0.0, -240.0, 0.0),
	};
	Node->SetRoomHazardVolume(RoomCenter, FRotator::ZeroRotator, RoomHalfExtent, InteriorAnchors);
	Node->SetAmbushSpawnAnchors(InteriorAnchors);
	Node->Tags.Add(TEXT("HedgeMaze.ExclusiveEvent"));
	Node->Tags.Add(TEXT("HedgeMaze.EerieGlowDeadTree"));
#if WITH_EDITOR
	Node->SetActorLabel(FString::Printf(TEXT("HM_Event_EerieGlowDeadTree_%s_%s"), *Host->BranchTag, *Host->Code));
#endif
	SpawnedEerieGlowDeadTreeNode = Node;
	ActiveEerieGlowDeadTreeRoomCode = FName(*Host->Code);
	ActiveEerieGlowDeadTreeSpawnLoc = RoomCenter;

	UE_LOG(LogHedgeMazeGen, Log, TEXT("[HedgeMazeGen] Spawned Gold Event EerieGlowDeadTree in %s (%s lane) at %s"),
		*Host->Code, *Host->BranchTag, *RoomCenter.ToString());
}

void AHedgeMazeDungeonGenerator::BuildGhostRoseEventFromLayout(const FSolvedLayout& Layout)
{
	ActiveGhostRoseRoomCode = NAME_None;
	ActiveGhostRoseSpawnLoc = FVector::ZeroVector;

	UWorld* World = GetWorld();
	if (!World || (World->IsGameWorld() && !HasAuthority()))
	{
		return;
	}

	TArray<const FMazeRoom*> Pool;
	for (const FMazeRoom& R : Layout.Rooms)
	{
		if (!R.bBuiltByGenerator || R.Role != TEXT("small_transition"))
		{
			continue;
		}
		const FName CodeName(*R.Code);
		const bool bIsHiddenHost = Layout.HiddenPassage.bValid && (CodeName == Layout.HiddenPassage.HostRoomCode);
		if (bIsHiddenHost || CodeName == ActiveWanderingWatcherRoomCode || CodeName == ActiveEerieGlowDeadTreeRoomCode)
		{
			continue;
		}
		Pool.Add(&R);
	}
	if (Pool.IsEmpty())
	{
		return;
	}

	FRandomStream EventRng(Layout.Seed ^ 0x47525338); // "GRS8"
	const FMazeRoom* Host = Pool[EventRng.RandRange(0, Pool.Num() - 1)];
	if (!Host)
	{
		return;
	}

	const double CenterGX = 0.5 * (double(Host->Rect.X0) + double(Host->Rect.X1));
	const double CenterGY = 0.5 * (double(Host->Rect.Y0) + double(Host->Rect.Y1));
	const FVector RoomCenter = GridPointToWorld(CenterGX, CenterGY, 0.0);
	const FVector RoomHalfExtent(
		double(Host->Rect.Width()) * GridUnitCm * 0.5,
		double(Host->Rect.Height()) * GridUnitCm * 0.5,
		420.0);

	FActorSpawnParameters SP;
	SP.OverrideLevel = GetLevel();
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>(
		ADungeonRandomEventNode::StaticClass(),
		RoomCenter,
		FRotator(0.0, 180.0, 0.0),
		SP);
	if (!Node)
	{
		UE_LOG(LogHedgeMazeGen, Warning, TEXT("[HedgeMazeGen] Failed to spawn GhostRose node in %s"), *Host->Code);
		return;
	}

	const int32 EventSeed = Layout.Seed ^ 0x47525338;
	Node->ConfigureEvent(FName(TEXT("ghostRose")), Host->Code, EventSeed, TEXT("C"));
	Node->SetLocksExitGate(false);
	TArray<FVector> InteriorAnchors = {
		RoomCenter + FVector(320.0, 0.0, 0.0),
		RoomCenter + FVector(-320.0, 0.0, 0.0),
		RoomCenter + FVector(0.0, 240.0, 0.0),
		RoomCenter + FVector(0.0, -240.0, 0.0),
	};
	Node->SetRoomHazardVolume(RoomCenter, FRotator::ZeroRotator, RoomHalfExtent, InteriorAnchors);
	Node->SetAmbushSpawnAnchors(InteriorAnchors);
	Node->Tags.Add(TEXT("HedgeMaze.ExclusiveEvent"));
	Node->Tags.Add(TEXT("HedgeMaze.GhostRose"));
#if WITH_EDITOR
	Node->SetActorLabel(FString::Printf(TEXT("HM_Event_GhostRose_%s_%s"), *Host->BranchTag, *Host->Code));
#endif
	SpawnedGhostRoseNode = Node;
	ActiveGhostRoseRoomCode = FName(*Host->Code);
	ActiveGhostRoseSpawnLoc = RoomCenter;

	UE_LOG(LogHedgeMazeGen, Log, TEXT("[HedgeMazeGen] Spawned Gold Event GhostRose in %s (%s lane) at %s"),
		*Host->Code, *Host->BranchTag, *RoomCenter.ToString());
}

bool AHedgeMazeDungeonGenerator::TeleportPlayerToEerieGlowDeadTree(APlayerController* PC, FString& OutStatus) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		OutStatus = TEXT("Invalid world.");
		return false;
	}
	if (!HasAuthority())
	{
		OutStatus = TEXT("TeleportEerieGlowDeadTree requires authority (Standalone / Listen Server host).");
		return false;
	}
	if (!bLayoutReady || ActiveEerieGlowDeadTreeRoomCode.IsNone())
	{
		OutStatus = TEXT("当前种子未生成「诡异的幽光枯树」事件（请先进入或重随树篱迷宫）。");
		return false;
	}
	if (!PC)
	{
		PC = WaterLocalView::Controller(World);
	}
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Pawn)
	{
		OutStatus = TEXT("未找到可传送的玩家角色。");
		return false;
	}

	float HalfHeight = 90.0f;
	if (const ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (const UCapsuleComponent* Cap = Char->GetCapsuleComponent())
		{
			HalfHeight = Cap->GetScaledCapsuleHalfHeight();
		}
	}
	// Node yaw is 180 (hollow mouth faces world -X), so stand 380 cm on the -X side looking +X straight into the glowing hollow.
	const FVector TargetLoc = ActiveEerieGlowDeadTreeSpawnLoc + FVector(-380.0, 0.0, double(HalfHeight) + 8.0);
	const FRotator FaceTreeRot(0.0, 0.0, 0.0);
	if (ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (UCharacterMovementComponent* Move = Char->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
	}
	Pawn->TeleportTo(TargetLoc, FaceTreeRot, false, true);
	if (PC)
	{
		PC->SetControlRotation(FaceTreeRot);
	}
	OutStatus = FString::Printf(
		TEXT("已传送至树篱迷宫事件「诡异的幽光枯树」庭院！宿主房=%s | 坐标=%s"),
		*ActiveEerieGlowDeadTreeRoomCode.ToString(),
		*ActiveEerieGlowDeadTreeSpawnLoc.ToCompactString());
	return true;
}

bool AHedgeMazeDungeonGenerator::TeleportPlayerToGhostRose(APlayerController* PC, FString& OutStatus) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		OutStatus = TEXT("Invalid world.");
		return false;
	}
	if (!HasAuthority())
	{
		OutStatus = TEXT("TeleportGhostRose requires authority (Standalone / Listen Server host).");
		return false;
	}
	if (!bLayoutReady || ActiveGhostRoseRoomCode.IsNone())
	{
		OutStatus = TEXT("当前种子未生成「幽灵蔷薇」事件（请先进入或重随树篱迷宫）。");
		return false;
	}
	if (!PC)
	{
		PC = WaterLocalView::Controller(World);
	}
	APawn* Pawn = PC ? PC->GetPawn() : nullptr;
	if (!Pawn)
	{
		OutStatus = TEXT("未找到可传送的玩家角色。");
		return false;
	}

	float HalfHeight = 90.0f;
	if (const ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (const UCapsuleComponent* Cap = Char->GetCapsuleComponent())
		{
			HalfHeight = Cap->GetScaledCapsuleHalfHeight();
		}
	}
	// Node yaw is 180 (sculpted bloom front faces world -X), so stand 330 cm on the -X side looking +X at the glowing roses.
	const FVector TargetLoc = ActiveGhostRoseSpawnLoc + FVector(-330.0, 0.0, double(HalfHeight) + 8.0);
	const FRotator FaceRoseRot(0.0, 0.0, 0.0);
	if (ACharacter* Char = Cast<ACharacter>(Pawn))
	{
		if (UCharacterMovementComponent* Move = Char->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
	}
	Pawn->TeleportTo(TargetLoc, FaceRoseRot, false, true);
	if (PC)
	{
		PC->SetControlRotation(FaceRoseRot);
	}
	OutStatus = FString::Printf(
		TEXT("已传送至树篱迷宫事件「幽灵蔷薇」庭院！宿主房=%s | 坐标=%s"),
		*ActiveGhostRoseRoomCode.ToString(),
		*ActiveGhostRoseSpawnLoc.ToCompactString());
	return true;
}
