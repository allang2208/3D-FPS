#include "HedgeMazeDungeonGenerator.h"
#include "HedgeMazeProgressionSubsystem.h"
#include "DungeonRandomEventNode.h"
#include "../Building/ColdSteelFountain.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../UI/ColdSteelStatusModel.h"

#include "Components/CapsuleComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

DEFINE_LOG_CATEGORY_STATIC(LogHedgeMazeGen, Log, All);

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

	if (HasAuthority())
	{
		if (NetworkSeed == 0)
		{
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
	if (NetworkSeed != 0 && (GeneratedSeed != NetworkSeed || !bLayoutReady))
	{
		GenerateWithSeed(NetworkSeed);
	}
}

void AHedgeMazeDungeonGenerator::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (GetNetMode() == NM_DedicatedServer || (ManagedSconceLights.IsEmpty() && ManagedFireVfx.IsEmpty() && ManagedFlameVolumes.IsEmpty()))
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
	for (UPointLightComponent* Light : ManagedSconceLights)
	{
		if (!IsValid(Light))
		{
			continue;
		}
		const double DistSq = FVector::DistSquared(ViewerLoc, Light->GetComponentLocation());
		const bool bShouldBeVisible = (DistSq <= ActiveRadiusSq);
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
	if (CatalogThemes.Num() < 6)
	{
		CatalogThemes = {
			{ TEXT("T1"), TEXT("HM_Theme_Ossuary"),        TEXT("月光骸骨庭院"), FIntPoint(8, 6), TEXT("ossuary_pavilion") },
			{ TEXT("T2"), TEXT("HM_Theme_BriarCloister"),  TEXT("哭泣荆棘回廊"), FIntPoint(7, 6), TEXT("font") },
			{ TEXT("T3"), TEXT("HM_Theme_SunkenFountain"), TEXT("沉陷圣泉迷苑"), FIntPoint(8, 8), TEXT("font") },
			{ TEXT("T4"), TEXT("HM_Theme_ThornBell"),      TEXT("棘钟石碑广场"), FIntPoint(8, 6), TEXT("monument_pair") },
			{ TEXT("T5"), TEXT("HM_Theme_WhisperGarden"),  TEXT("低语界碑花园"), FIntPoint(7, 6), TEXT("stele_ring") },
			{ TEXT("T6"), TEXT("HM_Theme_ObsidianSundial"),TEXT("黑曜日晷中庭"), FIntPoint(8, 8), TEXT("obelisk_braziers") },
		};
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
	// 3) SHUFFLE 6 UNIQUE THEME ROOMS -> ASSIGN 2 UNIQUE THEMES TO EACH OF 3 LANES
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
			// MineCavern-parity canonical theme code ("T1" .. "T6") independent of which branch node it rolled onto!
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
				Y0 = FMath::Clamp(IdealY0 + Jitter, MinY0, MaxY0);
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
					const int32 SharedY = (OvMinY + OvMaxY) / 2;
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

	UHierarchicalInstancedStaticMeshComponent* Comp = NewObject<UHierarchicalInstancedStaticMeshComponent>(this, PoolKey);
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

	if (!MaterialOverrideKey.IsEmpty())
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

	Comp->RegisterComponent();
	HismPools.Add(PoolKey, Comp);
	return Comp;
}

bool AHedgeMazeDungeonGenerator::BuildGeometryFromLayout(const FSolvedLayout& Layout)
{
	const bool bIsDedicatedServer = (GetNetMode() == NM_DedicatedServer);
	FRandomStream DecorRng(Layout.Seed ^ 0x5EED13);

	// Prepare HISM Pools
	auto* HFloorFlag  = GetOrCreateHism(TEXT("HISM_FloorFlagstone"),  TEXT("floor_flagstone_320"),  true,  false, false, 18000.f);
	auto* HFloorMud   = GetOrCreateHism(TEXT("HISM_FloorGardenMud"),  TEXT("floor_garden_mud_320"), true,  false, false, 16000.f);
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

	auto* HCladA      = GetOrCreateHism(TEXT("HISM_WallCladA"),       TEXT("wall_clad_a"),          false, false, true,  11500.f);
	auto* HCladB      = GetOrCreateHism(TEXT("HISM_WallCladB"),       TEXT("wall_clad_b"),          false, false, true,  11500.f);
	auto* HWallEnd    = GetOrCreateHism(TEXT("HISM_WallEnd"),         TEXT("wall_end_160"),         false, false, true,  11500.f);
	auto* HWallTop    = GetOrCreateHism(TEXT("HISM_WallTop"),         TEXT("wall_top_320"),         false, false, true,  14000.f);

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

	// Exclusive Event #1 (Hidden Passage V5.2 Full Complex): Portal + Descent + Room 1 (V8 Limestone Pedestal & Open Tome) + Corridor 2 + 40.8x38.4m Boss Arena + 16.8x14.4m Treasure Vault!
	auto* HHP_PortalFrame    = GetOrCreateHism(TEXT("HISM_HP_SentinelPortalFrame"), TEXT("hidden_passage_portal_frame"),     true,  true,  false, 16000.f);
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
	auto* HOssVotiveCandles = GetOrCreateHism(TEXT("HISM_OssuaryVotiveCandles"), TEXT("ossuary_votive_candles"), false, false, true,   8500.f);
	auto* HOssGraveFence    = GetOrCreateHism(TEXT("HISM_OssuaryGraveFence"),    TEXT("ossuary_grave_fence"),    true,  false, false, 11000.f);
	auto* HOssGraveCross    = GetOrCreateHism(TEXT("HISM_OssuaryGraveCross"),    TEXT("ossuary_grave_cross"),    false, false, true,  10500.f);

	UHierarchicalInstancedStaticMeshComponent* HShrubs[3] = {
		GetOrCreateHism(TEXT("HISM_ShrubLow"),  TEXT("shrub_low"),  false, false, true, 8500.f),
		GetOrCreateHism(TEXT("HISM_ShrubMid"),  TEXT("shrub_mid"),  false, false, true, 8500.f),
		GetOrCreateHism(TEXT("HISM_ShrubWild"), TEXT("shrub_wild"), false, false, true, 8500.f),
	};
	UHierarchicalInstancedStaticMeshComponent* HRubble[6] = {
		GetOrCreateHism(TEXT("HISM_CavRubbleA"),  TEXT("cav_rubble_a"),  false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavRubbleB"),  TEXT("cav_rubble_b"),  false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavRubbleC"),  TEXT("cav_rubble_c"),  false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavAngular"),  TEXT("cav_angular"),   false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavDebris01"), TEXT("cav_debris_01"), false, false, true, 7600.f, TEXT("mossy_boulder")),
		GetOrCreateHism(TEXT("HISM_CavBoulderA"), TEXT("cav_boulder_a"), false, false, true, 7600.f, TEXT("mossy_boulder")),
	};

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
	auto AddLitStoneUrn = [&](const FVector& Loc, double Scale = 1.0, bool bAddWarmLight = true)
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
			if (ApprovedUrnFireSys)
			{
				UNiagaraComponent* FireComp = NewObject<UNiagaraComponent>(this);
				FireComp->SetupAttachment(GeneratorRoot);
				FireComp->SetMobility(EComponentMobility::Movable);
				FireComp->SetAsset(ApprovedUrnFireSys);
				FireComp->SetWorldLocation(Loc + FVector(0.0, 0.0, 183.0 * Scale));
				FireComp->SetWorldScale3D(FVector(1.25 * Scale));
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
			}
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
	for (const auto& Pair : Layout.CellOwner)
	{
		const FIntPoint C = Pair.Key;
		const int32 CellOwnerId = Pair.Value;
		const FVector Center = GridCellCenterWorld(C.X, C.Y, 0.0);

		bool bUseGardenMud = false;
		if (CellOwnerId >= 0)
		{
			const FMazeRoom& R = Layout.Rooms[CellOwnerId];
			if (R.Role == TEXT("stage_boss"))
			{
				// Boss Arena (13x12) redesign: 4 recessed 2x2 corner garden parterres framed by granite curbs,
				// keeping the entire inner 28.8 x 25.6 m combat plaza & cardinal approaches 100% open flagstone!
				const int32 DX = FMath::Min(C.X - R.Rect.X0, R.Rect.X1 - 1 - C.X);
				const int32 DY = FMath::Min(C.Y - R.Rect.Y0, R.Rect.Y1 - 1 - C.Y);
				if (DX < 2 && DY < 2 && !IsNearPortal(Center, 470.0))
				{
					bUseGardenMud = true;
				}
			}
			else if (R.Centerpiece == TEXT("ossuary_pavilion"))
			{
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
			// Random-heightmap sculpted raised damp garden earth bed (3 variants x 4 orthogonal rotations, zero stone slabs!)
			const uint32 CellHash = HashCombineFast(GetTypeHash(C.X), HashCombineFast(GetTypeHash(C.Y), uint32(Layout.Seed)));
			const int32 SoilVarIdx = int32(CellHash % 3u);
			const double SoilYaw = double(((CellHash / 3u) % 4u) * 90);
			AddInst(HFloorSoil[SoilVarIdx], Center, SoilYaw);

			// V18 Nursery Standard: pure sculpted dark soil + dark shrubs ONLY (ALL extra rubble/stele props removed
			// from non-first-room nurseries; HM_Warmup static first-room nursery props remain intact!).
			const bool bOssuarySarcCell = (CellOwnerId >= 0 && Layout.Rooms[CellOwnerId].Centerpiece == TEXT("ossuary_pavilion")
				&& (C.X == Layout.Rooms[CellOwnerId].Rect.X0 || C.X == Layout.Rooms[CellOwnerId].Rect.X1 - 1));
			if (bOssuarySarcCell)
			{
				// Tuck small dark shrubs cleanly toward outer hedge edge so Theme #1 corner sarcophagi stay 100% unobstructed!
				const FMazeRoom& OR = Layout.Rooms[CellOwnerId];
				const double PushX = (C.X == OR.Rect.X0) ? -105.0 : 105.0;
				const double PushY = (C.Y == OR.Rect.Y0) ? -92.0  : 92.0;
				AddInst(HShrubs[int32((CellHash / 13u) % 2u)], Center + FVector(PushX, PushY, 5.0), double(CellHash % 360u), FVector(0.76, 0.76, 0.72));
			}
			else
			{
				const double OffX = double(int32(CellHash % 91u) - 45);
				const double OffY = double(int32((CellHash / 97u) % 91u) - 45);
				const double YawS = double(CellHash % 360u);
				const int32 ShrubKind = int32((CellHash / 13u) % 3u);
				const double ScS = 0.88 + double((CellHash / 29u) % 24u) * 0.01;
				AddInst(HShrubs[ShrubKind], Center + FVector(OffX, OffY, 7.5), YawS, FVector(ScS, ScS, ScS * 0.94));

				// Secondary complementary shrub tucked organically on the opposite side of the mounded soil bed!
				const int32 ShrubKind2 = int32((CellHash / 53u) % 3u);
				const double OffX2 = -OffX * 0.82 + double(int32((CellHash / 7u) % 35u) - 17);
				const double OffY2 = -OffY * 0.82 + double(int32((CellHash / 17u) % 35u) - 17);
				const double ScS2 = 0.72 + double((CellHash / 41u) % 22u) * 0.01;
				AddInst(HShrubs[ShrubKind2], Center + FVector(OffX2, OffY2, 6.5), double((CellHash * 5u) % 360u), FVector(ScS2, ScS2, ScS2 * 0.90));
			}
		}
		else
		{
			AddInst(HFloorFlag, Center, 0.0);
		}
	}

	// Flush docking bridge tiles sealing the exact threshold between T1's FlagstonePaving (X=4580) and Hub_Split (X=4660) with zero mud exposure!
	AddInst(HFloorFlag, DockWorldOrigin + FVector(-115.0, -160.0, 0.0), 0.0, FVector(0.80, 1.0, 1.0));
	AddInst(HFloorFlag, DockWorldOrigin + FVector(-115.0,  160.0, 0.0), 0.0, FVector(0.80, 1.0, 1.0));

	// Place crisp beveled Gothic granite curbs wherever Flagstone meets GardenMud inside a room!
	static const FIntPoint Dir4[4] = { {1,0}, {-1,0}, {0,1}, {0,-1} };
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
			}
		}
	}

	// -------------------------------------------------------------------------
	// 2) MONOLITHIC 9.6m HEDGE WALLS + REAL 3D BOXWOOD CLADDING + TOP CAPS + WATERTIGHT CORNERS
	// -------------------------------------------------------------------------
	TSet<FIntPoint> SealedCornerQuads; // encoded as (vx * 2 + sx_bit, vy * 2 + sy_bit)
	for (const auto& Pair : Layout.CellOwner)
	{
		const FIntPoint C = Pair.Key;
		const FVector Center = GridCellCenterWorld(C.X, C.Y, 0.0);

		for (int32 d = 0; d < 4; ++d)
		{
			const FIntPoint Nb(C.X + Dir4[d].X, C.Y + Dir4[d].Y);
			if (Layout.CellOwner.Contains(Nb))
			{
				continue;
			}
			// Keep Hub_Split West Docking Portal OPEN into existing T1 North Exit Stub!
			if (C.X == 0 && (C.Y == -1 || C.Y == 0) && Dir4[d].X == -1)
			{
				continue;
			}

			const double DX = double(Dir4[d].X);
			const double DY = double(Dir4[d].Y);
			const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(DY, DX));
			const FVector FacePos = Center + FVector(DX * 160.0, DY * 160.0, 0.0);
			const FVector CorePos = FacePos + FVector(DX * 80.0, DY * 80.0, 0.0);

			// Carve the 2-cell (640 cm) Stone Sentinel Portal opening in the selected outer-lane transition room wall!
			// Keeps a watertight upper hedge header (Z = 390..960 cm) seamlessly flush above the 392 cm Gothic cornice
			// while keeping the 0..336 cm archway & 352 cm keystone eyeball socket 100% clear!
			const int32 HpOutDirY = (Layout.HiddenPassage.LaneIndex == 0) ? -1 : +1;
			const bool bIsHiddenPassageOpening = Layout.HiddenPassage.bValid
				&& C.Y == Layout.HiddenPassage.EdgeCellY
				&& (C.X == Layout.HiddenPassage.DoorX0 || C.X == Layout.HiddenPassage.DoorX0 + 1)
				&& Dir4[d].X == 0 && Dir4[d].Y == HpOutDirY;

			if (bIsHiddenPassageOpening)
			{
				// Keeps 0..416 cm completely clear for V5 Straight Rectangular Gothic Lintel doorway (330 cm door + 360 cm centered eye-socket plaque, top cornice 398 cm, sealed behind by 426 cm stone collar!)
				const double HeaderScaleZ = (WallHeightCm - 416.0) / WallHeightCm; // 544 / 960 = 0.56667
				AddInst(HWallCore, CorePos + FVector(0.0, 0.0, 416.0), Yaw, FVector(1.0, 1.0, HeaderScaleZ));
				AddInst(HWallTop,  CorePos + FVector(0.0, 0.0, WallHeightCm), Yaw);

				for (int32 tier = 1; tier < 3; ++tier)
				{
					const uint32 h = HashCombineFast(GetTypeHash(C.X * 13 + d), GetTypeHash(C.Y * 7 + tier));
					auto* CladH = ((h & 1u) == 0u) ? HCladA : HCladB;
					if (tier == 1)
					{
						AddInst(CladH, FacePos + FVector(0.0, 0.0, 418.0), Yaw, FVector(1.0, 1.0, 0.69375));
					}
					else
					{
						AddInst(CladH, FacePos + FVector(0.0, 0.0, double(tier) * 320.0), Yaw, FVector(1.0, 1.0, 1.0));
					}
				}
				continue;
			}

			AddInst(HWallCore, CorePos, Yaw);
			AddInst(HWallTop, CorePos + FVector(0.0, 0.0, WallHeightCm), Yaw);

			for (int32 tier = 0; tier < 3; ++tier)
			{
				const uint32 h = HashCombineFast(GetTypeHash(C.X * 13 + d), GetTypeHash(C.Y * 7 + tier));
				auto* CladH = ((h & 1u) == 0u) ? HCladA : HCladB;
				// NEVER use negative scale on UE5 HISM (flips vertex normals pitch-black!); vary via CladA/CladB only!
				AddInst(CladH, FacePos + FVector(0.0, 0.0, double(tier) * 320.0), Yaw, FVector(1.0, 1.0, 1.0));
			}

			// Corridor-only architectural edge curbs & rhythmic gothic pilasters (keeps >= 520 cm walkable center!)
			if (Pair.Value <= -2 && !IsNearPortal(FacePos, 240.0))
			{
				AddInst(HCurb, FacePos - FVector(DX * 14.0, DY * 14.0, 0.0), Yaw + 180.0);
				if (((C.X + C.Y) & 1) == 0 && !IsNearPortal(FacePos, 320.0))
				{
					AddInst(HPilaster, FacePos - FVector(DX * 18.0, DY * 18.0, 0.0), Yaw);
				}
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
						if (bOccX && bOccY)
						{
							// Concave interior elbow: wrap exposed inner faces with 160x320 Boxwood ends + Gothic Pilaster!
							// NOTE: SM_HM_V7_HedgeEnd_160x320 has width=160 along Local X ([-80..+80]), depth into Local +Y (visible face -Y).
							// Therefore EndYaw = InwardYaw - 90 deg aligns Local X flush along the wall & Local +Y into CornerCore!
							const double YawFaceY = (sy > 0) ? 0.0 : 180.0;   // Inward +Y (90) -> 0;   Inward -Y (-90) -> 180
							const double YawFaceX = (sx > 0) ? -90.0 : 90.0;  // Inward +X (0)  -> -90; Inward -X (180) -> +90
							for (int32 tier = 0; tier < 3; ++tier)
							{
								AddInst(HWallEnd, GridPointToWorld(double(VX), double(VY), double(tier) * 320.0) + FVector(sx * 80.0, 0.0, 0.0), YawFaceY);
								AddInst(HWallEnd, GridPointToWorld(double(VX), double(VY), double(tier) * 320.0) + FVector(0.0, sy * 80.0, 0.0), YawFaceX);
							}
							AddInst(HPilaster, GridPointToWorld(double(VX), double(VY), 0.0) + FVector(sx * 18.0, sy * 18.0, 0.0), 0.0);
						}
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

		// Cheek walls closing exact shoulder gap between +-320 grid doorway opening and +-222 Gate Pillars!
		// V16.3 Flush High-Wall Fix:
		//  1) Shift CheekPos +80 cm along +Fwd so it is 100% COPLANAR with the adjacent room's 160 cm wall core ([0..+160]).
		//  2) SM_HM_V7_HedgeEnd_160x320 has width=160 along Local X ([-80..+80]), depth into Local +Y (visible leaves face -Y),
		//     so EndYaw = InwardYaw - 90 deg and width scaling goes on Scale.X (ZERO perpendicular grass fins, ZERO bare brown core!).
		for (double Side : {-1.0, 1.0})
		{
			const FVector CheekPos = P.WorldCenter + Fwd * 80.0 + Right * (Side * 286.0);
			// V18 Unburied Cheek Foliage Fix: recess HCheekCore inner face to Right=Side*263.8 (13.8 cm BEHIND inner jamb HWallEnd at 250.0,
			// matching HWallCore's 13 cm recess 1:1 while extending outer face to Side*332.2 inside room wall -> zero buried leaves, zero leaks!).
			AddInst(HCheekCore, CheekPos + Right * (Side * 12.0), Yaw, FVector(1.0, 0.90, 1.0));
			AddInst(HWallTop, CheekPos + FVector(0.0, 0.0, WallHeightCm), Yaw, FVector(1.0, 0.25, 1.0));
			const double RoomFaceYaw     = Yaw - 90.0;                              // Inward +Fwd -> Local +X along Right
			const double CorridorFaceYaw = Yaw + 90.0;                              // Inward -Fwd -> Local +X along Right
			const double InnerJambYaw    = (Side > 0.0) ? Yaw : (Yaw + 180.0);      // Inward +Side*Right -> Local +X along Fwd
			for (int32 tier = 0; tier < 3; ++tier)
			{
				const double Zt = double(tier) * 320.0;
				// Room-facing cheek foliage at X=0 (100% coplanar with room HCladA/B, width 76.8 cm along Right!)
				AddInst(HWallEnd, CheekPos - Fwd * 80.0 + FVector(0, 0, Zt), RoomFaceYaw,     FVector(0.48, 1.0, 1.0));
				// Corridor-facing back cheek foliage at X=+160 (width 76.8 cm along Right!)
				AddInst(HWallEnd, CheekPos + Fwd * 80.0 + FVector(0, 0, Zt), CorridorFaceYaw, FVector(0.48, 1.0, 1.0));
				// Inner doorway jamb foliage flush at Right=Side*250, width 153.6 cm strictly inside Fwd in [+3..+157]!
				AddInst(HWallEnd, CheekPos - Right * (Side * 36.0) + FVector(0, 0, Zt), InnerJambYaw, FVector(0.96, 1.0, 1.0));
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
		AddInst(HVineArch, P.WorldCenter, Yaw);
		AddInst(HVineIvy,  P.WorldCenter, Yaw);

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
			Light->SetIntensity(P.bCrossRoute ? 8.5f : 11.5f);
			Light->SetAttenuationRadius(1150.0f);
			// Cross-route shortcut corridors get subtle eerie misty-teal lantern tint to telegraph alternate paths!
			Light->SetLightColor(P.bCrossRoute ? FColor(168, 224, 214, 255) : FColor(255, 192, 128, 255));
			ConfigureManagedPointLight(Light, 4800.0f, 800.0f, 0.25f);
			Light->RegisterComponent();
			ManagedSconceLights.Add(Light);
		}
	}

	// -------------------------------------------------------------------------
	// 4) ROOM ARCHITECTURAL PILASTERS & ROLE CENTERPIECES (Hub, Themes, Boss, Treasure Vault!)
	// -------------------------------------------------------------------------
	for (const FMazeRoom& R : Layout.Rooms)
	{
		if (!R.bBuiltByGenerator)
		{
			continue;
		}
		const FVector RoomCenter = GridPointToWorld(0.5 * (R.Rect.X0 + R.Rect.X1), 0.5 * (R.Rect.Y0 + R.Rect.Y1), 0.0);

		// 4 Interior Corner Gothic Pilasters (9.6 m tall!) framing every room crisply
		const FVector CornerPts[4] = {
			GridPointToWorld(R.Rect.X0, R.Rect.Y0, 0.0) + FVector( 24.0,  24.0, 0.0),
			GridPointToWorld(R.Rect.X1, R.Rect.Y0, 0.0) + FVector(-24.0,  24.0, 0.0),
			GridPointToWorld(R.Rect.X1, R.Rect.Y1, 0.0) + FVector(-24.0, -24.0, 0.0),
			GridPointToWorld(R.Rect.X0, R.Rect.Y1, 0.0) + FVector( 24.0, -24.0, 0.0),
		};
		for (int32 ci = 0; ci < 4; ++ci)
		{
			AddInst(HPilaster, CornerPts[ci], double(ci * 90));
		}

		// Role-specific architectural centerpieces (V18: ZERO steel braziers, approved live fire in Stone Urns, non-repetitive compositions!)
		if (R.Role == TEXT("divergence_hub"))
		{
			AddInst(HFont, RoomCenter, 0.0, FVector(1.20));
			// 2 Lit Stone Urn Braziers framing the forward East three-way split + 1 quiet Gothic stone bench (no 4+4 cloning!)
			AddLitStoneUrn(RoomCenter + FVector(350.0, -320.0, 0.0), 1.06, true);
			AddLitStoneUrn(RoomCenter + FVector(350.0,  320.0, 0.0), 1.06, true);
			AddInst(HBench, RoomCenter + FVector(-340.0, -490.0, 0.0), 0.0);
		}
		else if (R.Role == TEXT("convergence_hub"))
		{
			const double HalfY = double(R.Rect.Height()) * GridUnitCm * 0.5;
			AddInst(HObelisk, RoomCenter, 0.0, FVector(1.22));
			// 2 Lit Stone Urn Braziers guarding the East Boss approach + paired N/S Rune Monuments
			AddLitStoneUrn(RoomCenter + FVector(340.0, -310.0, 0.0), 1.08, true);
			AddLitStoneUrn(RoomCenter + FVector(340.0,  310.0, 0.0), 1.08, true);
			AddInst(HMonument, RoomCenter + FVector(0.0, -(HalfY - 78.0), 0.0), -90.0);
			AddInst(HMonument, RoomCenter + FVector(0.0,  (HalfY - 78.0), 0.0),  90.0);
		}
		else if (R.Role == TEXT("fixed_theme_1") || R.Role == TEXT("fixed_theme_2"))
		{
			if (R.Centerpiece == TEXT("ossuary_pavilion"))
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

				// 1) Central Moonlit Ossuary Altar Pavilion (walkable +35cm dais, 4 open arches, raised ghostly-teal lantern!)
				AddInst(HOssPavilion, RoomCenter, 0.0, FVector(1.0));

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
						// 9.6m Gothic Pilasters framing each 4.5m Wall Niche
						AddInst(HPilaster, RoomCenter + FVector(sx * 320.0, sy * (HalfY - 22.0), 0.0), (sy > 0.0) ? 90.0 : -90.0);
						// Paired V9 Rune Wall Monuments flanking the tomb niches symmetrically
						AddInst(HMonument, RoomCenter + FVector(sx * 515.0, sy * (HalfY - 78.0), 0.0), (sy > 0.0) ? 90.0 : -90.0);
						// 4 Bespoke Lit Gothic Crypt Braziers (carved stone plinth + forged iron tripod + pulsing charred embers!)
						AddInst(HOssCryptBrazier, RoomCenter + FVector(sx * 365.0, sy * (HalfY - 175.0), 0.0), sx * 35.0 + sy * 20.0);
						// 4 Tall 5-Arm Gothic Standing Iron Candelabra flanking the N/S Skull-Crypt Wall Niches
						AddInst(HOssCandelabra, RoomCenter + FVector(sx * 248.0, sy * (HalfY - 122.0), 0.0), (sy > 0.0) ? 180.0 : 0.0);
						// 4 Melted Beeswax Votive Candle Clusters tucked organically beside the Wall Niche thresholds
						AddInst(HOssVotiveCandles, RoomCenter + FVector(sx * 165.0, sy * (HalfY - 152.0), 0.0), sx * 42.0 - sy * 18.0);
						// 4 Votive Candle Clusters grounded flush around the octagonal central Altar Pavilion step corners!
						AddInst(HOssVotiveCandles, RoomCenter + FVector(sx * 238.0, sy * 238.0, 0.0), (sx > 0.0 ? 45.0 : -135.0) + sy * 28.0);
						// Weathered Gothic Wrought-Iron Graveyard Fence railing edging each recessed 2x1 corner grave garden!
						AddInst(HOssGraveFence, RoomCenter + FVector(sx * (HalfX - 425.0), sy * (HalfY - 318.0), 0.0), (sy > 0.0) ? 180.0 : 0.0);
						// Layered dark boxwood shrubbery & mossy stone rubble grounding the Wall Niche & Rune Monument bases
						AddInst(HShrubs[(sx > 0.0 ? 1 : 0)], RoomCenter + FVector(sx * 615.0, sy * (HalfY - 58.0), -2.0), sx * 55.0 + sy * 70.0, FVector(0.86, 0.86, 0.78));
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
				// Subtle dark-gothic stone benches tucked cleanly along unused W/E hedge wall flanks (completely clear of +-320 doorways & 4.4m kiting ring!)
				AddInst(HBench, RoomCenter + FVector(-(HalfX - 102.0), -475.0, 0.0),   0.0, FVector(1.0));
				AddInst(HBench, RoomCenter + FVector( (HalfX - 102.0),  475.0, 0.0), 180.0, FVector(1.0));

				// 5) High-Contrast Dark-Gothic Color Script (ALL shadowless, distance-hibernated, client-only!)
				//    Cold ghostly-teal central shrine vs 4 warm amber tomb-wall fire braziers
				if (!bIsDedicatedServer)
				{
					// Central raised lantern ghostly-teal glow
					UPointLightComponent* LanternCore = NewObject<UPointLightComponent>(this);
					LanternCore->SetupAttachment(GeneratorRoot);
					LanternCore->SetMobility(EComponentMobility::Movable);
					LanternCore->SetWorldLocation(RoomCenter + FVector(0.0, 0.0, 315.0));
					LanternCore->bUseInverseSquaredFalloff = false;
					LanternCore->IntensityUnits = ELightUnits::Unitless;
					LanternCore->LightFalloffExponent = 5.2f;
					LanternCore->SetIntensity(9.2f);
					LanternCore->SetAttenuationRadius(940.0f);
					LanternCore->SetLightColor(FColor(116, 224, 212, 255));
					ConfigureManagedPointLight(LanternCore, 4800.0f, 800.0f, 0.25f);
					LanternCore->RegisterComponent();
					ManagedSconceLights.Add(LanternCore);

					// Low dais moonlit mist bounce (grounds octagonal steps & inner skull parapet rim)
					UPointLightComponent* DaisBounce = NewObject<UPointLightComponent>(this);
					DaisBounce->SetupAttachment(GeneratorRoot);
					DaisBounce->SetMobility(EComponentMobility::Movable);
					DaisBounce->SetWorldLocation(RoomCenter + FVector(0.0, 0.0, 95.0));
					DaisBounce->bUseInverseSquaredFalloff = false;
					DaisBounce->IntensityUnits = ELightUnits::Unitless;
					DaisBounce->LightFalloffExponent = 5.6f;
					DaisBounce->SetIntensity(2.6f);
					DaisBounce->SetAttenuationRadius(640.0f);
					DaisBounce->SetLightColor(FColor(98, 192, 184, 255));
					ConfigureManagedPointLight(DaisBounce, 4800.0f, 800.0f, 0.0f);
					DaisBounce->RegisterComponent();
					ManagedSconceLights.Add(DaisBounce);

					// 4 Warm amber tomb-wall brazier pools grazing the N/S skull crypt alcoves & rune monuments!
					for (double sx : {-1.0, 1.0})
					{
						for (double sy : {-1.0, 1.0})
						{
							UPointLightComponent* BLight = NewObject<UPointLightComponent>(this);
							BLight->SetupAttachment(GeneratorRoot);
							BLight->SetMobility(EComponentMobility::Movable);
							BLight->SetWorldLocation(RoomCenter + FVector(sx * 365.0, sy * (HalfY - 195.0), 185.0));
							BLight->bUseInverseSquaredFalloff = false;
							BLight->IntensityUnits = ELightUnits::Unitless;
							BLight->LightFalloffExponent = 6.8f;
							BLight->SetIntensity(5.6f);
							BLight->SetAttenuationRadius(840.0f);
							BLight->SetLightColor(FColor(255, 168, 92, 255));
							ConfigureManagedPointLight(BLight, 4800.0f, 800.0f, 0.0f);
							BLight->RegisterComponent();
							ManagedSconceLights.Add(BLight);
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
					AddInst(HMonument, RoomCenter + FVector(0.0, -340.0, 0.0),  90.0);
					AddInst(HMonument, RoomCenter + FVector(0.0,  340.0, 0.0), -90.0);
					AddLitStoneUrn(RoomCenter + FVector(-340.0, -290.0, 0.0), 1.04, true);
					AddLitStoneUrn(RoomCenter + FVector( 340.0,  290.0, 0.0), 1.04, true);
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
							Fountain->Configure(GothicStoneMat);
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
			const double HalfX = double(R.Rect.Width()) * GridUnitCm * 0.5;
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
			// Rhythmic 9.6 m wall pilasters at +-3 cells along North & South walls
			for (double px : {-960.0, 0.0, 960.0})
			{
				AddInst(HPilaster, RoomCenter + FVector(px, -(HalfY - 22.0), 0.0), -90.0);
				AddInst(HPilaster, RoomCenter + FVector(px,  (HalfY - 22.0), 0.0),  90.0);
			}
			for (double py : {-960.0, 960.0})
			{
				AddInst(HPilaster, RoomCenter + FVector(-(HalfX - 22.0), py, 0.0), 180.0);
				AddInst(HPilaster, RoomCenter + FVector( (HalfX - 22.0), py, 0.0),   0.0);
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
		for (double Sy : { -1.0, 1.0 })
		{
			// Seated cleanly on Tier 2 octagonal V8 limestone step (flat ledge |Y|=54..104 cm, Z=-334 cm)
			AddInst(HOssVotiveCandles, HpBaseXform.TransformPosition(FVector(1805.0, Sy * 84.0, -334.0)), HP.OutwardYawDeg + (Sy < 0.0 ? 25.0 : -155.0), FVector(0.86));
		}

		// Corridor 2: 4 Wall Lanterns guiding players toward the Hidden Boss Arena
		for (double Cx : { 2780.0, 3260.0 })
		{
			PlaceHpWallLantern(FVector(Cx, -214.0, -96.0), -90.0);
			PlaceHpWallLantern(FVector(Cx,  214.0, -96.0),  90.0);
		}

		// Hidden Boss Arena (40.8 x 38.4 m): 8 Colonnade Crypt Braziers + 2 Gate Guard Braziers + 10 Wall Corbel Lanterns
		auto* BossBrazierPool = HOssCryptBrazier;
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
			AddInst(HOssCandelabra,  HpBaseXform.TransformPosition(FVector(9300.0, Sy * 345.0, -324.0)), HP.OutwardYawDeg, FVector(1.05));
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
			AddHpSconceLight(FVector(1796.0, 0.0, -158.0), 4.6f,  420.0f, FColor(255, 224, 172, 255), 7.2f);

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
	if (ADungeonRandomEventNode* HPNode = SpawnedHiddenPassageNode.Get())
	{
		HPNode->Destroy();
	}
	SpawnedHiddenPassageNode.Reset();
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
			Pair.Value->BuildTreeIfOutdated(false, true);
			Pair.Value->ClearInstances();
			Pair.Value->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional);
			Pair.Value->DestroyComponent();
		}
	}
	HismPools.Reset();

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
	EnsureCatalogLoaded();
	ClearGenerated();

	FSolvedLayout Layout;
	if (!SolveLayout(Seed, Layout))
	{
		UE_LOG(LogHedgeMazeGen, Error, TEXT("[HedgeMazeGen] SolveLayout failed for Seed=%d: %s"), Seed, *Layout.ErrorReason);
		return false;
	}

	BuildGeometryFromLayout(Layout);
	BuildGatesFromLayout(Layout);
	BuildHiddenPassageEventFromLayout(Layout);
	PublishMapData(Layout);

	GeneratedSeed = Seed;
	bLayoutReady = true;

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
		PC = World->GetFirstPlayerController();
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
	else if (UpperQuery == TEXT("SUNDIAL") || UpperQuery == TEXT("OBSIDIAN") || UpperQuery == TEXT("HM_THEME_OBSIDIANSUNDIAL")
		|| RawQuery.Contains(TEXT("黑曜")) || RawQuery.Contains(TEXT("日晷")))
	{
		Canonical = TEXT("T6");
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
		OutStatus = FString::Printf(TEXT("Room '%s' not found on Seed %d. %s"),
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

	Pawn->TeleportTo(TargetLoc, FinalRot, /*bIsATest=*/false, /*bNoCheck=*/true);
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

static FAutoConsoleCommandWithWorldAndArgs CmdHedgeMazeTeleportRoom(
	TEXT("fps.HedgeMaze.TeleportRoom"),
	TEXT("Teleports the player into any generated Hedge Maze room on the current random seed. Usage: fps.HedgeMaze.TeleportRoom T1|T2|T3|T4|T5|T6|Ossuary|Camp|Warmup|HubSplit|HubConv|Boss|Vault|list [center]"),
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
		const bool bOk = Gen->TeleportPlayerToRoom(World ? World->GetFirstPlayerController() : nullptr, Args[0], bPreferCenter, Status);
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
		Gen->NetworkSeed = NewSeed;
		const bool bOk = Gen->GenerateWithSeed(NewSeed);
		Gen->ForceNetUpdate();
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
		const bool bOk = Gen->TeleportPlayerToHiddenPassage(World ? World->GetFirstPlayerController() : nullptr, Status);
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
		APlayerController* PC = World->GetFirstPlayerController();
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
		PC = World->GetFirstPlayerController();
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
