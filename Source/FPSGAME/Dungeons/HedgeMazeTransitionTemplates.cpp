#include "HedgeMazeTransitionTemplates.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace HedgeMazeTransitionTemplates
{
namespace
{
	bool ParseCellChar(TCHAR Ch, ECellKind& OutKind)
	{
		switch (Ch)
		{
		case TEXT('.'):
		case TEXT(' '):
			OutKind = ECellKind::Empty;
			return true;
		case TEXT('#'):
			OutKind = ECellKind::Floor;
			return true;
		case TEXT('I'):
		case TEXT('i'):
			OutKind = ECellKind::Island;
			return true;
		case TEXT('M'):
		case TEXT('m'):
			OutKind = ECellKind::Mud;
			return true;
		default:
			return false;
		}
	}

	FVariant TransformVariant(const FVariant& Src, bool bMirrorX, bool bMirrorY, bool bRotate90CCW)
	{
		FVariant Out;
		Out.TemplateId = Src.TemplateId;
		Out.DisplayName = Src.DisplayName;
		Out.Weight = Src.Weight;
		Out.bAllowEvent = Src.bAllowEvent;
		Out.bAllowHiddenPassage = Src.bAllowHiddenPassage;
		Out.Tags = Src.Tags;

		auto MapCell = [&](int32 LX, int32 LY, int32& OutX, int32& OutY, int32 W, int32 H)
		{
			int32 X = bMirrorX ? (W - 1 - LX) : LX;
			int32 Y = bMirrorY ? (H - 1 - LY) : LY;
			if (bRotate90CCW)
			{
				OutX = H - 1 - Y;
				OutY = X;
			}
			else
			{
				OutX = X;
				OutY = Y;
			}
		};

		auto MapPoint = [&](const FVector2D& P, int32 W, int32 H) -> FVector2D
		{
			const double X = bMirrorX ? (double(W) - P.X) : P.X;
			const double Y = bMirrorY ? (double(H) - P.Y) : P.Y;
			return bRotate90CCW ? FVector2D(double(H) - Y, X) : FVector2D(X, Y);
		};

		Out.Width = bRotate90CCW ? Src.Height : Src.Width;
		Out.Height = bRotate90CCW ? Src.Width : Src.Height;
		Out.Cells.Init(ECellKind::Empty, Out.Width * Out.Height);

		for (int32 LY = 0; LY < Src.Height; ++LY)
		{
			for (int32 LX = 0; LX < Src.Width; ++LX)
			{
				int32 NX = 0;
				int32 NY = 0;
				MapCell(LX, LY, NX, NY, Src.Width, Src.Height);
				Out.Cells[NY * Out.Width + NX] = Src.GetCell(LX, LY);
			}
		}

		Out.CoreLocal = MapPoint(Src.CoreLocal, Src.Width, Src.Height);
		Out.bHasEventAnchor = Src.bHasEventAnchor;
		if (Src.bHasEventAnchor)
		{
			Out.EventAnchorLocal = MapPoint(Src.EventAnchorLocal, Src.Width, Src.Height);
			Out.EventLookAtLocal = MapPoint(Src.EventLookAtLocal, Src.Width, Src.Height);
		}
		Out.MonsterSpawns.Reserve(Src.MonsterSpawns.Num());
		for (const FNamedAnchor& Sp : Src.MonsterSpawns)
		{
			FNamedAnchor NS;
			NS.Name = Sp.Name;
			NS.LocalCell = MapPoint(Sp.LocalCell, Src.Width, Src.Height);
			Out.MonsterSpawns.Add(MoveTemp(NS));
		}
		for (const FPropSlot& P : Src.Props)
		{
			FPropSlot NP = P;
			NP.LocalCell = MapPoint(P.LocalCell, Src.Width, Src.Height);
			double Yaw = P.YawDeg;
			if (bMirrorX) Yaw = 180.0 - Yaw;
			if (bMirrorY) Yaw = -Yaw;
			if (bRotate90CCW) Yaw += 90.0;
			NP.YawDeg = FMath::UnwindDegrees(Yaw);
			Out.Props.Add(MoveTemp(NP));
		}

		FString Suffix;
		if (bMirrorX) Suffix += TEXT("_MX");
		if (bMirrorY) Suffix += TEXT("_MY");
		if (bRotate90CCW) Suffix += TEXT("_R90");
		Out.VariantKey = Src.TemplateId + Suffix;
		return Out;
	}
}

FString FTemplatePool::ComputeGridSignature(const FVariant& V)
{
	FString Sig;
	Sig.Reserve(V.Width * V.Height + 16);
	Sig += FString::Printf(TEXT("%dx%d:"), V.Width, V.Height);
	for (const ECellKind K : V.Cells)
	{
		switch (K)
		{
		case ECellKind::Empty:  Sig.AppendChar(TEXT('.')); break;
		case ECellKind::Floor:  Sig.AppendChar(TEXT('#')); break;
		case ECellKind::Island: Sig.AppendChar(TEXT('I')); break;
		case ECellKind::Mud:    Sig.AppendChar(TEXT('M')); break;
		}
	}
	return Sig;
}

bool FTemplatePool::ValidateVariant(FVariant& V, double GridUnitCm, FString& OutReason)
{
	if (V.Width < 3 || V.Height < 3 || V.Cells.Num() != V.Width * V.Height)
	{
		OutReason = TEXT("Invalid grid dimensions");
		return false;
	}

	int32 WalkableCount = 0;
	bool bHasIsland = false;
	bool bHasEmpty = false;
	FIntPoint FirstWalkable(-1, -1);

	for (int32 LY = 0; LY < V.Height; ++LY)
	{
		for (int32 LX = 0; LX < V.Width; ++LX)
		{
			const ECellKind K = V.GetCell(LX, LY);
			if (K == ECellKind::Floor || K == ECellKind::Mud)
			{
				if (WalkableCount == 0) FirstWalkable = FIntPoint(LX, LY);
				++WalkableCount;
			}
			else if (K == ECellKind::Island)
			{
				bHasIsland = true;
			}
			else
			{
				bHasEmpty = true;
			}
		}
	}
	if (WalkableCount < 8)
	{
		OutReason = TEXT("Too few walkable cells");
		return false;
	}

	// 1) Verify single 4-connected walkable component
	TSet<FIntPoint> Visited;
	TArray<FIntPoint> Queue;
	Queue.Add(FirstWalkable);
	Visited.Add(FirstWalkable);
	static const FIntPoint Dir4[4] = { {1,0}, {-1,0}, {0,1}, {0,-1} };
	for (int32 q = 0; q < Queue.Num(); ++q)
	{
		const FIntPoint Cur = Queue[q];
		for (int32 d = 0; d < 4; ++d)
		{
			const FIntPoint Nb = Cur + Dir4[d];
			if (V.IsWalkable(Nb.X, Nb.Y) && !Visited.Contains(Nb))
			{
				Visited.Add(Nb);
				Queue.Add(Nb);
			}
		}
	}
	if (Visited.Num() != WalkableCount)
	{
		OutReason = TEXT("Walkable cells are disconnected");
		return false;
	}

	// 2) Reject diagonal checkerboard pinches (W/E walkable while N/S blocked at a shared vertex)
	for (int32 LY = 0; LY + 1 < V.Height; ++LY)
	{
		for (int32 LX = 0; LX + 1 < V.Width; ++LX)
		{
			const bool b00 = V.IsWalkable(LX, LY);
			const bool b10 = V.IsWalkable(LX + 1, LY);
			const bool b01 = V.IsWalkable(LX, LY + 1);
			const bool b11 = V.IsWalkable(LX + 1, LY + 1);
			if ((b00 && b11 && !b10 && !b01) || (!b00 && !b11 && b10 && b01))
			{
				OutReason = FString::Printf(TEXT("Diagonal pinch at (%d,%d)"), LX, LY);
				return false;
			}
		}
	}

	auto ComputeClearanceCm = [&](const FVector2D& Pt) -> double
	{
		double MinDistCells = TNumericLimits<double>::Max();
		MinDistCells = FMath::Min(MinDistCells, Pt.X);
		MinDistCells = FMath::Min(MinDistCells, double(V.Width) - Pt.X);
		MinDistCells = FMath::Min(MinDistCells, Pt.Y);
		MinDistCells = FMath::Min(MinDistCells, double(V.Height) - Pt.Y);
		for (int32 LY = 0; LY < V.Height; ++LY)
		{
			for (int32 LX = 0; LX < V.Width; ++LX)
			{
				if (!V.IsWalkable(LX, LY))
				{
					const double DX = FMath::Max(0.0, FMath::Max(double(LX) - Pt.X, Pt.X - double(LX + 1)));
					const double DY = FMath::Max(0.0, FMath::Max(double(LY) - Pt.Y, Pt.Y - double(LY + 1)));
					const double Dist = FMath::Sqrt(DX * DX + DY * DY);
					MinDistCells = FMath::Min(MinDistCells, Dist);
				}
			}
		}
		return MinDistCells * GridUnitCm;
	};

	// 3) Validate core cell & compute exact clearance (cm) to nearest blocked/exterior cell
	const int32 CoreX = FMath::Clamp(FMath::FloorToInt(V.CoreLocal.X), 0, V.Width - 1);
	const int32 CoreY = FMath::Clamp(FMath::FloorToInt(V.CoreLocal.Y), 0, V.Height - 1);
	if (!V.IsWalkable(CoreX, CoreY))
	{
		OutReason = TEXT("CoreLocal does not lie on a walkable cell");
		return false;
	}

	V.WalkableCount = WalkableCount;
	V.bHasInteriorIsland = bHasIsland;
	V.bIsIrregular = bHasIsland || bHasEmpty;
	V.CoreClearRadiusCm = ComputeClearanceCm(V.CoreLocal);

	// 4) Validate fixed authored event anchor (when event-eligible)
	if (V.bAllowEvent)
	{
		if (!V.bHasEventAnchor)
		{
			V.bHasEventAnchor = true;
			V.EventAnchorLocal = V.CoreLocal;
			V.EventLookAtLocal = V.CoreLocal + FVector2D(-1.0, 0.0);
		}
		const int32 EvX = FMath::Clamp(FMath::FloorToInt(V.EventAnchorLocal.X), 0, V.Width - 1);
		const int32 EvY = FMath::Clamp(FMath::FloorToInt(V.EventAnchorLocal.Y), 0, V.Height - 1);
		if (!V.IsWalkable(EvX, EvY))
		{
			OutReason = TEXT("EventAnchorLocal does not lie on a walkable cell");
			return false;
		}
		V.EventClearRadiusCm = ComputeClearanceCm(V.EventAnchorLocal);
		if (V.EventClearRadiusCm < 235.0)
		{
			OutReason = FString::Printf(TEXT("Event anchor clearance %.1f cm < 235 cm"), V.EventClearRadiusCm);
			return false;
		}
	}
	else
	{
		V.bHasEventAnchor = false;
		V.EventClearRadiusCm = 0.0;
	}

	// 5) Validate fixed authored monster combat/ambush spawn anchors (walkable, wall-clear, event-clear & mutually spaced)
	for (int32 i = 0; i < V.MonsterSpawns.Num(); ++i)
	{
		const FNamedAnchor& Sp = V.MonsterSpawns[i];
		const int32 SX = FMath::FloorToInt(Sp.LocalCell.X);
		const int32 SY = FMath::FloorToInt(Sp.LocalCell.Y);
		if (!V.IsWalkable(SX, SY))
		{
			OutReason = FString::Printf(TEXT("MonsterSpawn '%s' does not lie on a walkable cell"), *Sp.Name);
			return false;
		}
		const double SpClear = ComputeClearanceCm(Sp.LocalCell);
		if (SpClear < 150.0)
		{
			OutReason = FString::Printf(TEXT("MonsterSpawn '%s' wall clearance %.1f cm < 150 cm"), *Sp.Name, SpClear);
			return false;
		}
		if (V.bHasEventAnchor)
		{
			const double DistEv = FVector2D::Distance(Sp.LocalCell, V.EventAnchorLocal) * GridUnitCm;
			if (DistEv < 220.0)
			{
				OutReason = FString::Printf(TEXT("MonsterSpawn '%s' too close to EventAnchor (%.1f cm < 220 cm)"), *Sp.Name, DistEv);
				return false;
			}
		}
		for (int32 j = i + 1; j < V.MonsterSpawns.Num(); ++j)
		{
			const double DistPeer = FVector2D::Distance(Sp.LocalCell, V.MonsterSpawns[j].LocalCell) * GridUnitCm;
			if (DistPeer < 180.0)
			{
				OutReason = FString::Printf(TEXT("MonsterSpawns '%s'/'%s' too close (%.1f cm < 180 cm)"),
					*Sp.Name, *V.MonsterSpawns[j].Name, DistPeer);
				return false;
			}
		}
	}

	if (V.bAllowEvent && V.CoreClearRadiusCm < 235.0 && V.EventClearRadiusCm < 250.0)
	{
		OutReason = FString::Printf(TEXT("Event-allowed template clearance %.1f cm < 250 cm"), FMath::Max(V.CoreClearRadiusCm, V.EventClearRadiusCm));
		return false;
	}
	return true;
}

bool FTemplatePool::CompileAndAddTemplate(
	const FString& Id,
	const FString& DisplayName,
	float Weight,
	bool bAllowMirrorX,
	bool bAllowMirrorY,
	bool bAllowRotate90,
	bool bAllowEvent,
	bool bAllowHiddenPassage,
	const TArray<FString>& Tags,
	const TArray<FString>& GridRowsNorthToSouth,
	const FVector2D& CoreCellGrid,
	bool bHasEventAnchor,
	const FVector2D& EventAnchorGrid,
	const FVector2D& EventLookAtGrid,
	const TArray<FNamedAnchor>& MonsterSpawns,
	const TArray<FPropSlot>& Props,
	double GridUnitCm,
	TSet<FString>& SeenSignatures,
	FString& OutWarn)
{
	if (Id.IsEmpty() || GridRowsNorthToSouth.Num() < 3)
	{
		OutWarn = TEXT("Empty id or fewer than 3 rows");
		return false;
	}
	const int32 H = GridRowsNorthToSouth.Num();
	const int32 W = GridRowsNorthToSouth[0].Len();
	if (W < 3)
	{
		OutWarn = TEXT("Grid width < 3");
		return false;
	}

	FVariant Base;
	Base.TemplateId = Id;
	Base.VariantKey = Id;
	Base.DisplayName = DisplayName.IsEmpty() ? Id : DisplayName;
	Base.Width = W;
	Base.Height = H;
	Base.Weight = FMath::Max(0.05f, Weight);
	Base.bAllowEvent = bAllowEvent;
	Base.bAllowHiddenPassage = bAllowHiddenPassage;
	Base.Tags = Tags;
	Base.CoreLocal = CoreCellGrid;
	Base.bHasEventAnchor = bHasEventAnchor && bAllowEvent;
	Base.EventAnchorLocal = Base.bHasEventAnchor ? EventAnchorGrid : CoreCellGrid;
	Base.EventLookAtLocal = Base.bHasEventAnchor ? EventLookAtGrid : (CoreCellGrid + FVector2D(-1.0, 0.0));
	Base.MonsterSpawns = MonsterSpawns;
	Base.Props = Props;
	Base.Cells.Init(ECellKind::Empty, W * H);

	for (int32 RowIdx = 0; RowIdx < H; ++RowIdx)
	{
		const FString& RowStr = GridRowsNorthToSouth[RowIdx];
		if (RowStr.Len() != W)
		{
			OutWarn = FString::Printf(TEXT("Row %d length %d != %d"), RowIdx, RowStr.Len(), W);
			return false;
		}
		// Row 0 in JSON is North (LY = H - 1); Row H-1 is South (LY = 0)
		const int32 LY = H - 1 - RowIdx;
		for (int32 LX = 0; LX < W; ++LX)
		{
			ECellKind K = ECellKind::Empty;
			if (!ParseCellChar(RowStr[LX], K))
			{
				OutWarn = FString::Printf(TEXT("Invalid cell char '%c' at (%d,%d)"), RowStr[LX], LX, RowIdx);
				return false;
			}
			Base.Cells[LY * W + LX] = K;
		}
	}

	int32 AddedForThisTemplate = 0;
	const TArray<bool> MirrorXOpts = bAllowMirrorX ? TArray<bool>{false, true} : TArray<bool>{false};
	const TArray<bool> MirrorYOpts = bAllowMirrorY ? TArray<bool>{false, true} : TArray<bool>{false};
	const TArray<bool> RotOpts     = bAllowRotate90 ? TArray<bool>{false, true} : TArray<bool>{false};

	for (bool bR : RotOpts)
	{
		for (bool bMX : MirrorXOpts)
		{
			for (bool bMY : MirrorYOpts)
			{
				FVariant Cand = TransformVariant(Base, bMX, bMY, bR);
				FString Reason;
				if (!ValidateVariant(Cand, GridUnitCm, Reason))
				{
					if (!bMX && !bMY && !bR)
					{
						OutWarn = Reason;
					}
					continue;
				}
				const FString Sig = Cand.TemplateId + TEXT("|") + ComputeGridSignature(Cand);
				if (SeenSignatures.Contains(Sig))
				{
					continue;
				}
				SeenSignatures.Add(Sig);
				Variants.Add(MoveTemp(Cand));
				++AddedForThisTemplate;
			}
		}
	}

	if (AddedForThisTemplate > 0)
	{
		RegisteredTemplateIds.AddUnique(Id);
		return true;
	}
	return false;
}

bool FTemplatePool::LoadFromJsonFile(const FString& AbsJsonPath, double GridUnitCm, FString& OutError)
{
	Variants.Reset();
	RegisteredTemplateIds.Reset();
	OutError.Reset();

	FString RawJson;
	if (!FFileHelper::LoadFileToString(RawJson, *AbsJsonPath))
	{
		OutError = FString::Printf(TEXT("Failed to read %s"), *AbsJsonPath);
		LoadBuiltInFallback(GridUnitCm);
		return false;
	}

	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(RawJson);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		OutError = FString::Printf(TEXT("Invalid JSON in %s"), *AbsJsonPath);
		LoadBuiltInFallback(GridUnitCm);
		return false;
	}

	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Root->TryGetArrayField(TEXT("templates"), Arr) || !Arr || Arr->IsEmpty())
	{
		OutError = TEXT("Missing or empty 'templates' array");
		LoadBuiltInFallback(GridUnitCm);
		return false;
	}

	TSet<FString> SeenSignatures;
	for (const TSharedPtr<FJsonValue>& Val : *Arr)
	{
		const TSharedPtr<FJsonObject>* ObjPtr = nullptr;
		if (!Val.IsValid() || !Val->TryGetObject(ObjPtr) || !ObjPtr || !ObjPtr->IsValid())
		{
			continue;
		}
		const TSharedPtr<FJsonObject>& Obj = *ObjPtr;

		FString Id, Disp;
		Obj->TryGetStringField(TEXT("id"), Id);
		Obj->TryGetStringField(TEXT("display_name"), Disp);

		double WeightD = 1.0;
		Obj->TryGetNumberField(TEXT("weight"), WeightD);

		bool bMX = false, bMY = false, bR90 = false, bAllowEv = true, bAllowHP = true;
		Obj->TryGetBoolField(TEXT("allow_mirror_x"), bMX);
		Obj->TryGetBoolField(TEXT("allow_mirror_y"), bMY);
		Obj->TryGetBoolField(TEXT("allow_rotate_90"), bR90);
		Obj->TryGetBoolField(TEXT("allow_event"), bAllowEv);
		Obj->TryGetBoolField(TEXT("allow_hidden_passage"), bAllowHP);

		TArray<FString> Tags;
		const TArray<TSharedPtr<FJsonValue>>* TagsArr = nullptr;
		if (Obj->TryGetArrayField(TEXT("tags"), TagsArr) && TagsArr)
		{
			for (const TSharedPtr<FJsonValue>& TV : *TagsArr)
			{
				FString T;
				if (TV.IsValid() && TV->TryGetString(T)) Tags.Add(MoveTemp(T));
			}
		}

		TArray<FString> Rows;
		const TArray<TSharedPtr<FJsonValue>>* GridArr = nullptr;
		if (Obj->TryGetArrayField(TEXT("grid"), GridArr) && GridArr)
		{
			for (const TSharedPtr<FJsonValue>& RV : *GridArr)
			{
				FString R;
				if (RV.IsValid() && RV->TryGetString(R)) Rows.Add(MoveTemp(R));
			}
		}

		FVector2D CoreCell(Rows.IsEmpty() ? 2.0 : double(Rows[0].Len()) * 0.5, double(Rows.Num()) * 0.5);
		const TArray<TSharedPtr<FJsonValue>>* CoreArr = nullptr;
		if (Obj->TryGetArrayField(TEXT("core_cell"), CoreArr) && CoreArr && CoreArr->Num() >= 2)
		{
			CoreCell.X = (*CoreArr)[0]->AsNumber();
			CoreCell.Y = (*CoreArr)[1]->AsNumber();
		}

		bool bHasEventAnchor = false;
		FVector2D EventAnchor = CoreCell;
		FVector2D EventLookAt = CoreCell + FVector2D(-1.0, 0.0);
		const TArray<TSharedPtr<FJsonValue>>* EvArr = nullptr;
		if (Obj->TryGetArrayField(TEXT("event_anchor"), EvArr) && EvArr && EvArr->Num() >= 2)
		{
			bHasEventAnchor = true;
			EventAnchor.X = (*EvArr)[0]->AsNumber();
			EventAnchor.Y = (*EvArr)[1]->AsNumber();
		}
		const TArray<TSharedPtr<FJsonValue>>* LookArr = nullptr;
		if (Obj->TryGetArrayField(TEXT("event_look_at"), LookArr) && LookArr && LookArr->Num() >= 2)
		{
			EventLookAt.X = (*LookArr)[0]->AsNumber();
			EventLookAt.Y = (*LookArr)[1]->AsNumber();
		}

		TArray<FNamedAnchor> MonsterSpawns;
		const TArray<TSharedPtr<FJsonValue>>* SpawnArr = nullptr;
		if (Obj->TryGetArrayField(TEXT("monster_spawns"), SpawnArr) && SpawnArr)
		{
			for (const TSharedPtr<FJsonValue>& SV : *SpawnArr)
			{
				const TSharedPtr<FJsonObject>* SObjPtr = nullptr;
				if (!SV.IsValid() || !SV->TryGetObject(SObjPtr) || !SObjPtr || !SObjPtr->IsValid()) continue;
				const TSharedPtr<FJsonObject>& SObj = *SObjPtr;
				FNamedAnchor Sp;
				SObj->TryGetStringField(TEXT("name"), Sp.Name);
				const TArray<TSharedPtr<FJsonValue>>* CellArr = nullptr;
				if (SObj->TryGetArrayField(TEXT("cell"), CellArr) && CellArr && CellArr->Num() >= 2)
				{
					Sp.LocalCell = FVector2D((*CellArr)[0]->AsNumber(), (*CellArr)[1]->AsNumber());
					if (Sp.Name.IsEmpty())
					{
						Sp.Name = FString::Printf(TEXT("E_Spawn%d"), MonsterSpawns.Num() + 1);
					}
					MonsterSpawns.Add(MoveTemp(Sp));
				}
			}
		}

		TArray<FPropSlot> Props;
		const TArray<TSharedPtr<FJsonValue>>* PropsArr = nullptr;
		if (Obj->TryGetArrayField(TEXT("props"), PropsArr) && PropsArr)
		{
			for (const TSharedPtr<FJsonValue>& PV : *PropsArr)
			{
				const TSharedPtr<FJsonObject>* PObjPtr = nullptr;
				if (!PV.IsValid() || !PV->TryGetObject(PObjPtr) || !PObjPtr || !PObjPtr->IsValid()) continue;
				const TSharedPtr<FJsonObject>& PObj = *PObjPtr;
				FPropSlot Slot;
				PObj->TryGetStringField(TEXT("mesh"), Slot.MeshKey);
				const TArray<TSharedPtr<FJsonValue>>* CellArr = nullptr;
				if (PObj->TryGetArrayField(TEXT("cell"), CellArr) && CellArr && CellArr->Num() >= 2)
				{
					Slot.LocalCell = FVector2D((*CellArr)[0]->AsNumber(), (*CellArr)[1]->AsNumber());
				}
				PObj->TryGetNumberField(TEXT("yaw"), Slot.YawDeg);
				PObj->TryGetNumberField(TEXT("clear_portal_cm"), Slot.ClearPortalCm);
				double UniformScale = 1.0;
				if (PObj->TryGetNumberField(TEXT("scale"), UniformScale))
				{
					Slot.Scale = FVector(UniformScale);
				}
				if (!Slot.MeshKey.IsEmpty())
				{
					Props.Add(MoveTemp(Slot));
				}
			}
		}

		FString Warn;
		if (!CompileAndAddTemplate(Id, Disp, float(WeightD), bMX, bMY, bR90, bAllowEv, bAllowHP, Tags, Rows, CoreCell, bHasEventAnchor, EventAnchor, EventLookAt, MonsterSpawns, Props, GridUnitCm, SeenSignatures, Warn))
		{
			UE_LOG(LogTemp, Warning, TEXT("[HedgeMazeTransitionTemplates] Skipped invalid template '%s': %s"), *Id, *Warn);
		}
	}

	if (Variants.IsEmpty())
	{
		OutError = TEXT("No valid templates compiled from JSON");
		LoadBuiltInFallback(GridUnitCm);
		return false;
	}
	return true;
}

void FTemplatePool::LoadBuiltInFallback(double GridUnitCm)
{
	Variants.Reset();
	RegisteredTemplateIds.Reset();
	TSet<FString> Seen;
	FString Warn;
	CompileAndAddTemplate(TEXT("HM_TR_CompactRect_4x4"), TEXT("经典方庭"), 1.0f, false, false, false, true, true, {},
		{ TEXT("####"), TEXT("####"), TEXT("####"), TEXT("####") }, FVector2D(2.0, 2.0),
		true, FVector2D(2.68, 2.78), FVector2D(1.55, 1.55),
		{ {TEXT("E_SpawnA"), FVector2D(1.22, 2.82)}, {TEXT("E_SpawnB"), FVector2D(2.82, 1.18)}, {TEXT("E_SpawnC"), FVector2D(1.22, 1.18)}, {TEXT("E_FlankA"), FVector2D(2.95, 2.00)}, {TEXT("E_FlankB"), FVector2D(2.00, 1.05)} },
		{}, GridUnitCm, Seen, Warn);
	CompileAndAddTemplate(TEXT("HM_TR_DiagChamfer_5x5"), TEXT("对角切角庭院"), 1.2f, true, true, false, true, true, {},
		{ TEXT(".####"), TEXT("#####"), TEXT("#####"), TEXT("#####"), TEXT("####.") }, FVector2D(2.5, 2.5),
		true, FVector2D(1.85, 3.60), FVector2D(3.00, 2.25),
		{ {TEXT("E_SpawnA"), FVector2D(3.75, 3.80)}, {TEXT("E_SpawnB"), FVector2D(3.25, 1.45)}, {TEXT("E_SpawnC"), FVector2D(1.20, 1.20)}, {TEXT("E_FlankA"), FVector2D(2.75, 2.55)}, {TEXT("E_FlankB"), FVector2D(3.95, 2.15)} },
		{}, GridUnitCm, Seen, Warn);
	CompileAndAddTemplate(TEXT("HM_TR_ChamferCross_6x6"), TEXT("切角十字庭院"), 1.3f, false, false, false, true, true, {},
		{ TEXT(".####."), TEXT("######"), TEXT("######"), TEXT("######"), TEXT("######"), TEXT(".####.") }, FVector2D(3.0, 3.0),
		true, FVector2D(1.75, 4.25), FVector2D(3.10, 2.90),
		{ {TEXT("E_SpawnA"), FVector2D(4.25, 4.25)}, {TEXT("E_SpawnB"), FVector2D(4.25, 1.75)}, {TEXT("E_SpawnC"), FVector2D(1.75, 1.75)}, {TEXT("E_FlankA"), FVector2D(3.00, 3.00)}, {TEXT("E_FlankB"), FVector2D(4.75, 3.00)} },
		{}, GridUnitCm, Seen, Warn);
}

bool FTemplatePool::DoesVariantFit(
	const FVariant& V,
	int32 ReqW,
	int32 ReqH,
	bool bNeedsEvent,
	bool bNeedsHiddenPassage,
	const TArray<FFaceDoorConstraint>& Constraints)
{
	if (V.Width != ReqW || V.Height != ReqH)
	{
		return false;
	}
	if (bNeedsEvent && !V.bAllowEvent)
	{
		return false;
	}
	if (bNeedsHiddenPassage && !V.bAllowHiddenPassage)
	{
		return false;
	}

	for (const FFaceDoorConstraint& C : Constraints)
	{
		// Verify both doorway cells AND 1 step inward are walkable; verify 1-cell shoulder flanks if requested
		auto CheckDoorFace = [&](int32 EdgeCoord, int32 InwardCoord, bool bHorizontalEdge) -> bool
		{
			const int32 SpanLo = C.SpanStart;
			const int32 SpanHi = C.SpanStart + 1;
			for (int32 t = SpanLo; t <= SpanHi; ++t)
			{
				const int32 E_X = bHorizontalEdge ? t : EdgeCoord;
				const int32 E_Y = bHorizontalEdge ? EdgeCoord : t;
				const int32 I_X = bHorizontalEdge ? t : InwardCoord;
				const int32 I_Y = bHorizontalEdge ? InwardCoord : t;
				if (!V.IsWalkable(E_X, E_Y) || !V.IsWalkable(I_X, I_Y))
				{
					return false;
				}
			}
			if (C.bRequireFlankShoulders)
			{
				const int32 LeftT = SpanLo - 1;
				const int32 RightT = SpanHi + 1;
				const int32 LX = bHorizontalEdge ? LeftT : EdgeCoord;
				const int32 LY = bHorizontalEdge ? EdgeCoord : LeftT;
				const int32 RX = bHorizontalEdge ? RightT : EdgeCoord;
				const int32 RY = bHorizontalEdge ? EdgeCoord : RightT;
				if (!V.IsWalkable(LX, LY) || !V.IsWalkable(RX, RY))
				{
					return false;
				}
			}
			return true;
		};

		bool bOk = false;
		switch (C.FaceDir)
		{
		case 0: bOk = CheckDoorFace(V.Width - 1,  V.Width - 2,  false); break; // +X East
		case 1: bOk = CheckDoorFace(0,            1,            false); break; // -X West
		case 2: bOk = CheckDoorFace(V.Height - 1, V.Height - 2, true);  break; // +Y North
		case 3: bOk = CheckDoorFace(0,            1,            true);  break; // -Y South
		default: bOk = false; break;
		}
		if (!bOk)
		{
			return false;
		}
		// Guarantee the room's fixed random-event anchor stays >= 1.05 cells (~336 cm) clear of EVERY active doorway!
		if (bNeedsEvent && V.bHasEventAnchor)
		{
			FVector2D DoorCenter(0.0, 0.0);
			switch (C.FaceDir)
			{
			case 0: DoorCenter = FVector2D(double(V.Width),  double(C.SpanStart) + 1.0); break;
			case 1: DoorCenter = FVector2D(0.0,              double(C.SpanStart) + 1.0); break;
			case 2: DoorCenter = FVector2D(double(C.SpanStart) + 1.0, double(V.Height)); break;
			case 3: DoorCenter = FVector2D(double(C.SpanStart) + 1.0, 0.0);              break;
			default: break;
			}
			if (FVector2D::DistSquared(V.EventAnchorLocal, DoorCenter) < FMath::Square(1.05))
			{
				return false;
			}
		}
	}

	return true;
}

const FVariant* FTemplatePool::FindExactVariant(
	const FString& ExactVariantKey,
	int32 ReqW,
	int32 ReqH,
	bool bNeedsEvent,
	bool bNeedsHiddenPassage,
	const TArray<FFaceDoorConstraint>& Constraints) const
{
	for (const FVariant& V : Variants)
	{
		if (V.VariantKey == ExactVariantKey
			&& DoesVariantFit(V, ReqW, ReqH, bNeedsEvent, bNeedsHiddenPassage, Constraints))
		{
			return &V;
		}
	}
	return nullptr;
}

const FVariant* FTemplatePool::PickVariantForRoom(
	int32 ReqW,
	int32 ReqH,
	int32 LaneIndex,
	bool bNeedsEvent,
	bool bNeedsHiddenPassage,
	const TArray<FFaceDoorConstraint>& Constraints,
	FRandomStream& Rng,
	FDrawState& DrawState) const
{
	TArray<const FVariant*> Matching;
	for (const FVariant& V : Variants)
	{
		if (DoesVariantFit(V, ReqW, ReqH, bNeedsEvent, bNeedsHiddenPassage, Constraints))
		{
			Matching.Add(&V);
		}
	}
	if (Matching.IsEmpty())
	{
		return nullptr;
	}

	const FString PrevLaneTpl = (LaneIndex >= 0 && LaneIndex < 3) ? DrawState.LastLaneTemplateId[LaneIndex] : FString();

	// Tiered selection:
	//  1) Prefer templates different from the immediately preceding room on this lane.
	//  2) Within that set, strongly prefer minimum run usage count (zero-repeat first!).
	//  3) Prefer irregular silhouettes whenever available (compact rect stays naturally weighted via JSON weight).
	TArray<const FVariant*> NonConsec;
	for (const FVariant* V : Matching)
	{
		if (PrevLaneTpl.IsEmpty() || V->TemplateId != PrevLaneTpl)
		{
			NonConsec.Add(V);
		}
	}
	const TArray<const FVariant*>& PoolA = !NonConsec.IsEmpty() ? NonConsec : Matching;

	int32 MinUses = INT32_MAX;
	for (const FVariant* V : PoolA)
	{
		MinUses = FMath::Min(MinUses, DrawState.TemplateUseCounts.FindRef(V->TemplateId));
	}

	TArray<const FVariant*> PoolB;
	for (const FVariant* V : PoolA)
	{
		// Allow templates within [MinUses .. MinUses] for strict first-pass diversity
		if (DrawState.TemplateUseCounts.FindRef(V->TemplateId) == MinUses)
		{
			PoolB.Add(V);
		}
	}
	const TArray<const FVariant*>& FinalPool = !PoolB.IsEmpty() ? PoolB : PoolA;

	// Compute effective weight per variant (normalize across a template's mirror count so mirrorable templates don't dominate!)
	TMap<FString, int32> VariantsPerTemplate;
	for (const FVariant* V : FinalPool)
	{
		VariantsPerTemplate.FindOrAdd(V->TemplateId)++;
	}

	double TotalWeight = 0.0;
	TArray<double> Weights;
	Weights.Reserve(FinalPool.Num());
	for (const FVariant* V : FinalPool)
	{
		const int32 SymCount = FMath::Max(1, VariantsPerTemplate.FindRef(V->TemplateId));
		double W = double(V->Weight) / double(SymCount);
		// On non-event transition rooms, showcase interior-island labyrinth rooms strongly!
		if (!bNeedsEvent && !V->bAllowEvent)
		{
			W *= 2.4;
		}
		else if (!bNeedsEvent && V->bHasInteriorIsland)
		{
			W *= 1.8;
		}
		Weights.Add(W);
		TotalWeight += W;
	}

	const FVariant* Chosen = FinalPool[0];
	if (TotalWeight > 0.0)
	{
		double Pick = Rng.FRand() * TotalWeight;
		for (int32 i = 0; i < FinalPool.Num(); ++i)
		{
			Pick -= Weights[i];
			if (Pick <= 0.0 || i == FinalPool.Num() - 1)
			{
				Chosen = FinalPool[i];
				break;
			}
		}
	}

	DrawState.TemplateUseCounts.FindOrAdd(Chosen->TemplateId)++;
	if (LaneIndex >= 0 && LaneIndex < 3)
	{
		DrawState.LastLaneTemplateId[LaneIndex] = Chosen->TemplateId;
	}
	return Chosen;
}

FVariant FTemplatePool::MakeSolidRectFallback(int32 W, int32 H, double GridUnitCm)
{
	FVariant V;
	V.TemplateId = FString::Printf(TEXT("HM_TR_RectFallback_%dx%d"), W, H);
	V.VariantKey = V.TemplateId;
	V.DisplayName = TEXT("经典庭院");
	V.Width = FMath::Max(1, W);
	V.Height = FMath::Max(1, H);
	V.Weight = 1.0f;
	V.bAllowEvent = true;
	V.bAllowHiddenPassage = true;
	V.bHasInteriorIsland = false;
	V.bIsIrregular = false;
	V.WalkableCount = V.Width * V.Height;
	V.CoreLocal = FVector2D(double(V.Width) * 0.5, double(V.Height) * 0.5);
	V.CoreClearRadiusCm = double(FMath::Min(V.Width, V.Height)) * 0.5 * GridUnitCm;
	const double OffX = FMath::Max(0.65, double(V.Width) * 0.5 - 1.25);
	const double OffY = FMath::Max(0.65, double(V.Height) * 0.5 - 1.25);
	V.bHasEventAnchor = true;
	V.EventAnchorLocal = FVector2D(
		FMath::Clamp(V.CoreLocal.X + 0.68, 1.15, double(V.Width) - 1.15),
		FMath::Clamp(V.CoreLocal.Y + 0.78, 1.15, double(V.Height) - 1.15));
	V.EventLookAtLocal = FVector2D(
		FMath::Clamp(V.CoreLocal.X - 0.45, 0.85, double(V.Width) - 0.85),
		FMath::Clamp(V.CoreLocal.Y - 0.45, 0.85, double(V.Height) - 0.85));
	V.EventClearRadiusCm = FMath::Min(
		FMath::Min(V.EventAnchorLocal.X, double(V.Width) - V.EventAnchorLocal.X),
		FMath::Min(V.EventAnchorLocal.Y, double(V.Height) - V.EventAnchorLocal.Y)) * GridUnitCm;
	V.MonsterSpawns = {
		{ TEXT("E_SpawnA"), FVector2D(FMath::Clamp(V.CoreLocal.X - OffX, 1.15, double(V.Width) - 1.15), FMath::Clamp(V.CoreLocal.Y + OffY, 1.15, double(V.Height) - 1.15)) },
		{ TEXT("E_SpawnB"), FVector2D(FMath::Clamp(V.CoreLocal.X + OffX, 1.15, double(V.Width) - 1.15), FMath::Clamp(V.CoreLocal.Y - OffY, 1.15, double(V.Height) - 1.15)) },
		{ TEXT("E_SpawnC"), FVector2D(FMath::Clamp(V.CoreLocal.X - OffX, 1.15, double(V.Width) - 1.15), FMath::Clamp(V.CoreLocal.Y - OffY, 1.15, double(V.Height) - 1.15)) },
		{ TEXT("E_FlankA"), FVector2D(FMath::Clamp(V.CoreLocal.X + 0.95, 1.15, double(V.Width) - 1.05), V.CoreLocal.Y) },
		{ TEXT("E_FlankB"), FVector2D(V.CoreLocal.X, FMath::Clamp(1.05, 1.05, double(V.Height) - 1.05)) },
	};
	V.Cells.Init(ECellKind::Floor, V.Width * V.Height);
	return V;
}

TArray<FVector2D> TraceOrthogonalOuterPolygon(
	const TSet<FIntPoint>& OccupiedCells,
	const FVector& DockWorldOrigin,
	double GridUnitCm)
{
	TArray<FVector2D> BestPoly;
	if (OccupiedCells.IsEmpty())
	{
		return BestPoly;
	}

	// Build directed CCW boundary half-edges on integer grid vertices
	struct FEdge { FIntPoint From; FIntPoint To; bool bUsed = false; };
	TArray<FEdge> Edges;
	TMap<FIntPoint, TArray<int32>> Outgoing;

	auto AddEdge = [&](const FIntPoint& A, const FIntPoint& B)
	{
		const int32 Idx = Edges.Add({ A, B, false });
		Outgoing.FindOrAdd(A).Add(Idx);
	};

	for (const FIntPoint& C : OccupiedCells)
	{
		if (!OccupiedCells.Contains(FIntPoint(C.X, C.Y - 1))) AddEdge(FIntPoint(C.X,     C.Y),     FIntPoint(C.X + 1, C.Y));     // South (+X)
		if (!OccupiedCells.Contains(FIntPoint(C.X + 1, C.Y))) AddEdge(FIntPoint(C.X + 1, C.Y),     FIntPoint(C.X + 1, C.Y + 1)); // East  (+Y)
		if (!OccupiedCells.Contains(FIntPoint(C.X, C.Y + 1))) AddEdge(FIntPoint(C.X + 1, C.Y + 1), FIntPoint(C.X,     C.Y + 1)); // North (-X)
		if (!OccupiedCells.Contains(FIntPoint(C.X - 1, C.Y))) AddEdge(FIntPoint(C.X,     C.Y + 1), FIntPoint(C.X,     C.Y));     // West  (-Y)
	}

	double BestSignedArea2 = 0.0;
	for (int32 StartIdx = 0; StartIdx < Edges.Num(); ++StartIdx)
	{
		if (Edges[StartIdx].bUsed) continue;

		TArray<FIntPoint> Loop;
		int32 CurEdge = StartIdx;
		int32 Guard = 0;
		const int32 MaxGuard = Edges.Num() + 4;
		while (CurEdge != INDEX_NONE && !Edges[CurEdge].bUsed && Guard++ < MaxGuard)
		{
			Edges[CurEdge].bUsed = true;
			Loop.Add(Edges[CurEdge].From);
			const FIntPoint NextVert = Edges[CurEdge].To;
			const FIntPoint PrevDir = Edges[CurEdge].To - Edges[CurEdge].From;

			int32 NextEdge = INDEX_NONE;
			if (const TArray<int32>* Outs = Outgoing.Find(NextVert))
			{
				// Prefer rightmost turn on any rare 4-way corner so outer perimeter stays simple
				int32 BestTurnScore = -999;
				for (int32 CandIdx : *Outs)
				{
					if (Edges[CandIdx].bUsed) continue;
					const FIntPoint CandDir = Edges[CandIdx].To - Edges[CandIdx].From;
					const int32 Cross = PrevDir.X * CandDir.Y - PrevDir.Y * CandDir.X; // +1 left, 0 straight, -1 right
					const int32 TurnScore = (Cross < 0) ? 3 : ((Cross == 0) ? 2 : 1);
					if (TurnScore > BestTurnScore)
					{
						BestTurnScore = TurnScore;
						NextEdge = CandIdx;
					}
				}
			}
			CurEdge = NextEdge;
		}

		if (Loop.Num() < 4) continue;

		// Shoelace signed 2*Area: outer CCW perimeter is strictly positive; interior island holes are negative!
		double SignedArea2 = 0.0;
		for (int32 i = 0; i < Loop.Num(); ++i)
		{
			const FIntPoint& A = Loop[i];
			const FIntPoint& B = Loop[(i + 1) % Loop.Num()];
			SignedArea2 += double(A.X) * double(B.Y) - double(B.X) * double(A.Y);
		}
		if (SignedArea2 > BestSignedArea2)
		{
			BestSignedArea2 = SignedArea2;
			// Merge collinear vertices into crisp orthogonal corners
			BestPoly.Reset();
			for (int32 i = 0; i < Loop.Num(); ++i)
			{
				const FIntPoint& Prev = Loop[(i + Loop.Num() - 1) % Loop.Num()];
				const FIntPoint& Cur  = Loop[i];
				const FIntPoint& Next = Loop[(i + 1) % Loop.Num()];
				const FIntPoint D1 = Cur - Prev;
				const FIntPoint D2 = Next - Cur;
				if ((D1.X * D2.Y - D1.Y * D2.X) != 0)
				{
					BestPoly.Add(FVector2D(
						DockWorldOrigin.X + double(Cur.X) * GridUnitCm,
						DockWorldOrigin.Y + double(Cur.Y) * GridUnitCm));
				}
			}
		}
	}

	return BestPoly;
}
}
