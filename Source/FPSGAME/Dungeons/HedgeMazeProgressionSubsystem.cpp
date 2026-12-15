#include "HedgeMazeProgressionSubsystem.h"

#include "DungeonRoomSubsystem.h"
#include "HedgeMazeDungeonGenerator.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

const FName UHedgeMazeProgressionSubsystem::HedgeMazeTaskId(TEXT("hedge_maze.exploration"));

namespace
{
FString CleanHedgeRoomDisplayName(const FString& RawName)
{
	FString Clean = RawName.TrimStartAndEnd();
	int32 ParenIdx = INDEX_NONE;
	if (Clean.FindChar(TEXT('（'), ParenIdx) && ParenIdx > 0)
	{
		Clean = Clean.Left(ParenIdx).TrimEnd();
	}
	else if (Clean.FindChar(TEXT('('), ParenIdx) && ParenIdx > 0)
	{
		Clean = Clean.Left(ParenIdx).TrimEnd();
	}
	return Clean.IsEmpty() ? TEXT("树篱迷宫") : Clean;
}
}

void UHedgeMazeProgressionSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Collection.InitializeDependency<UTaskTrackingSubsystem>();
	Super::Initialize(Collection);

	if (UWorld* World = GetWorld())
	{
		if (UTaskTrackingSubsystem* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
		{
			Tracking->RegisterSource(this);
		}
		// Late-bind if an AHedgeMazeDungeonGenerator is already present and ready in this world.
		for (TActorIterator<AHedgeMazeDungeonGenerator> It(World); It; ++It)
		{
			if (IsValid(*It) && It->IsMapLayoutReady())
			{
				BindGenerator(*It);
				break;
			}
		}
	}
}

void UHedgeMazeProgressionSubsystem::Deinitialize()
{
	ViewerLastRoom.Reset();
	BoundGenerator.Reset();
	bAutoSelectedLocalTask = false;
	if (UWorld* World = GetWorld())
	{
		if (UTaskTrackingSubsystem* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>())
		{
			Tracking->UnregisterSource(this);
		}
	}
	Super::Deinitialize();
}

UHedgeMazeProgressionSubsystem* UHedgeMazeProgressionSubsystem::Get(const UWorld* World)
{
	return World ? World->GetSubsystem<UHedgeMazeProgressionSubsystem>() : nullptr;
}

TStatId UHedgeMazeProgressionSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UHedgeMazeProgressionSubsystem, STATGROUP_Tickables);
}

bool UHedgeMazeProgressionSubsystem::IsTickable() const
{
	const UWorld* World = GetWorld();
	return World && World->IsGameWorld() && World->GetNetMode() != NM_DedicatedServer
		&& BoundGenerator.IsValid() && BoundGenerator->IsMapLayoutReady();
}

void UHedgeMazeProgressionSubsystem::Tick(float DeltaTime)
{
	PollAccumSec += DeltaTime;
	if (PollAccumSec < 0.25f)
	{
		return;
	}
	PollAccumSec = 0.0f;
	EnsureLocalTaskSelected();
}

void UHedgeMazeProgressionSubsystem::BindGenerator(AHedgeMazeDungeonGenerator* InGenerator)
{
	ViewerLastRoom.Reset();
	PollAccumSec = 0.0f;
	bAutoSelectedLocalTask = false;
	BoundGenerator = InGenerator;

	if (IsValid(InGenerator))
	{
		EnsureLocalTaskSelected();
	}
}

void UHedgeMazeProgressionSubsystem::UnbindGenerator(AHedgeMazeDungeonGenerator* InGenerator)
{
	if (BoundGenerator.Get() != InGenerator)
	{
		return;
	}
	ViewerLastRoom.Reset();
	BoundGenerator.Reset();
	bAutoSelectedLocalTask = false;
}

void UHedgeMazeProgressionSubsystem::EnsureLocalTaskSelected()
{
	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const APawn* LocalPawn = nullptr;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
		{
			LocalPawn = PC->GetPawn();
			break;
		}
	}
	const FString LogicalName = LocalPawn
		? UDungeonRoomSubsystem::LogicalMap(LocalPawn)
		: UGameplayStatics::GetCurrentLevelName(World, true);
	if (LogicalName != TEXT("L_HedgeMaze_Subject"))
	{
		bAutoSelectedLocalTask = false;
		return;
	}
	if (bAutoSelectedLocalTask)
	{
		return;
	}
	UTaskTrackingSubsystem* Tracking = World->GetSubsystem<UTaskTrackingSubsystem>();
	if (!Tracking)
	{
		return;
	}
	const FName CurSel = Tracking->SelectedTask();
	if (CurSel == HedgeMazeTaskId)
	{
		bAutoSelectedLocalTask = true;
		return;
	}
	// Auto-select Hedge Maze exploration task when entering L_HedgeMaze_Subject
	// (replaces empty or stale other-dungeon selection; retries cleanly until StatusModel profile GUID is ready).
	if (CurSel.IsNone()
		|| CurSel == TEXT("dungeon.exploration")
		|| CurSel == TEXT("mine_cavern.exploration"))
	{
		Tracking->SelectTask(HedgeMazeTaskId);
		if (Tracking->SelectedTask() == HedgeMazeTaskId)
		{
			bAutoSelectedLocalTask = true;
		}
	}
	else
	{
		// Player explicitly pinned a non-dungeon quest in their journal; respect their choice.
		bAutoSelectedLocalTask = true;
	}
}

int32 UHedgeMazeProgressionSubsystem::ResolveRoomNodeAtPosition(const FVector& Pos, int32 FallbackNodeId) const
{
	if (!BoundGenerator.IsValid())
	{
		return FallbackNodeId;
	}
	const TArray<FMineCavernMapRoom>& Rooms = BoundGenerator->GetMapRooms();
	if (Rooms.IsEmpty())
	{
		return FallbackNodeId;
	}

	// 1) Exact or near-exact interior containment match (prefer smallest tight bounds on tie).
	int32 BestInsideId = INDEX_NONE;
	double BestInsideArea = TNumericLimits<double>::Max();
	for (const FMineCavernMapRoom& MR : Rooms)
	{
		if (!MR.WorldBounds.IsValid)
		{
			continue;
		}
		const FBox Expanded = MR.WorldBounds.ExpandBy(FVector(120.0, 120.0, 220.0));
		if (Expanded.IsInsideOrOn(Pos))
		{
			const FVector Size = MR.WorldBounds.GetSize();
			const double Area = Size.X * Size.Y;
			if (Area < BestInsideArea)
			{
				BestInsideArea = Area;
				BestInsideId = MR.NodeId;
			}
		}
	}
	if (BestInsideId != INDEX_NONE)
	{
		return BestInsideId;
	}

	// 2) While traversing an orthogonal hedge corridor, keep the last occupied room cleanly if still valid.
	if (FallbackNodeId != INDEX_NONE)
	{
		const bool bFallbackExists = Rooms.ContainsByPredicate([FallbackNodeId](const FMineCavernMapRoom& MR)
		{
			return MR.NodeId == FallbackNodeId;
		});
		if (bFallbackExists)
		{
			return FallbackNodeId;
		}
	}

	// 3) Nearest room center fallback (e.g. direct teleport into a corridor before touching any room).
	int32 NearestId = Rooms[0].NodeId;
	double NearestDistSq = TNumericLimits<double>::Max();
	for (const FMineCavernMapRoom& MR : Rooms)
	{
		const double D2 = FVector::DistSquared(Pos, MR.InteriorCenter);
		if (D2 < NearestDistSq)
		{
			NearestDistSq = D2;
			NearestId = MR.NodeId;
		}
	}
	return NearestId;
}

bool UHedgeMazeProgressionSubsystem::BuildTrackingView(
	const FVector& PlayerPos,
	int32& InOutLastNodeId,
	FTrackedTaskView& Out) const
{
	Out = {};
	if (!BoundGenerator.IsValid() || !BoundGenerator->IsMapLayoutReady())
	{
		return false;
	}

	const TArray<FMineCavernMapRoom>& Rooms = BoundGenerator->GetMapRooms();
	if (Rooms.IsEmpty())
	{
		return false;
	}

	const int32 CurNodeId = ResolveRoomNodeAtPosition(PlayerPos, InOutLastNodeId);
	InOutLastNodeId = CurNodeId;

	const FMineCavernMapRoom* CurRoom = Rooms.FindByPredicate([CurNodeId](const FMineCavernMapRoom& MR)
	{
		return MR.NodeId == CurNodeId;
	});
	if (!CurRoom)
	{
		CurRoom = &Rooms[0];
	}

	const FName CurCode(*CurRoom->Code);
	const bool bRoomLocked = BoundGenerator->IsRoomEncounterLocked(CurCode);

	Out.Id = HedgeMazeTaskId;
	Out.InstanceId = BoundGenerator->GetMapRunId();
	Out.State = ETrackedTaskState::InProgress;
	Out.Title = FText::FromString(TEXT("树篱迷宫"));
	Out.Area = FText::FromString(CleanHedgeRoomDisplayName(CurRoom->DisplayName));
	Out.Stage = FText::GetEmpty();
	Out.Hint = FText::GetEmpty();
	Out.Priority = 105;

	FTrackedObjectiveView& Obj = Out.Objectives.AddDefaulted_GetRef();
	Obj.State = ETrackedObjectiveState::Active;

	if (CurRoom->Role == TEXT("camp"))
	{
		Obj.Id = TEXT("hedge_maze.enter_maze");
		Obj.Text = FText::FromString(TEXT("深入树篱迷宫"));
		return true;
	}

	if (CurRoom->Code == TEXT("HM_Warmup") || CurRoom->Code == TEXT("HM_T1"))
	{
		Obj.Id = TEXT("hedge_maze.warmup");
		Obj.Text = FText::FromString(bRoomLocked ? TEXT("突破初入回廊封锁") : TEXT("穿过初入回廊"));
		return true;
	}

	if (CurRoom->Role == TEXT("divergence_hub"))
	{
		Obj.Id = TEXT("hedge_maze.divergence");
		Obj.Text = FText::FromString(TEXT("选择前路深入迷宫"));
		Out.Hint = FText::FromString(TEXT("三条路径将在深处汇聚"));
		return true;
	}

	if (CurRoom->Role == TEXT("convergence_hub"))
	{
		Obj.Id = TEXT("hedge_maze.convergence");
		Obj.Text = FText::FromString(TEXT("迎战荆棘圣泉首领"));
		return true;
	}

	if (CurRoom->Role == TEXT("stage_boss"))
	{
		Obj.Id = TEXT("hedge_maze.stage_boss");
		Obj.Text = FText::FromString(bRoomLocked ? TEXT("击败荆棘圣泉首领") : TEXT("迎战荆棘圣泉首领"));
		return true;
	}

	if (CurRoom->Role == TEXT("treasure_vault"))
	{
		Obj.Id = TEXT("hedge_maze.treasure_vault");
		Obj.Text = FText::FromString(TEXT("开启迷宫秘宝库"));
		return true;
	}

	if (CurRoom->Role == TEXT("fixed_theme_1") || CurRoom->Role == TEXT("fixed_theme_2"))
	{
		Obj.Id = FName(*FString::Printf(TEXT("hedge_maze.theme.%s"), *CurRoom->Code));
		Obj.Text = FText::FromString(bRoomLocked ? TEXT("清理区域守卫") : TEXT("探索此区域"));
		return true;
	}

	if (CurRoom->Role == TEXT("hidden_boss"))
	{
		Obj.Id = TEXT("hedge_maze.hidden_boss");
		Obj.Text = FText::FromString(bRoomLocked ? TEXT("击败隐藏地穴首领") : TEXT("迎战隐藏地穴首领"));
		return true;
	}

	if (CurRoom->Role == TEXT("hidden_vault"))
	{
		Obj.Id = TEXT("hedge_maze.hidden_vault");
		Obj.Text = FText::FromString(TEXT("开启隐藏秘宝库"));
		return true;
	}

	if (CurRoom->Role == TEXT("hidden_passage") || CurRoom->BranchTag == TEXT("HiddenPassage"))
	{
		Obj.Id = TEXT("hedge_maze.hidden_passage");
		Obj.Text = FText::FromString(TEXT("探索隐藏地穴"));
		return true;
	}

	// Small transition courtyards (3 braided lanes)
	Obj.Id = FName(*FString::Printf(TEXT("hedge_maze.advance.%s"), *CurRoom->Code));
	Obj.Text = FText::FromString(bRoomLocked ? TEXT("突破伏击封锁") : TEXT("探索迷宫深处"));
	return true;
}

void UHedgeMazeProgressionSubsystem::AppendTrackedTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
	for (auto It = ViewerLastRoom.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	if (!IsValid(Viewer) || !BoundGenerator.IsValid() || !BoundGenerator->IsMapLayoutReady())
	{
		return;
	}
	const FString LogicalName = UDungeonRoomSubsystem::LogicalMap(Viewer);
	if (LogicalName != TEXT("L_HedgeMaze_Subject"))
	{
		return;
	}
	const TWeakObjectPtr<const APawn> Key(Viewer);
	int32& LastRoom = ViewerLastRoom.FindOrAdd(Key, INDEX_NONE);
	FTrackedTaskView View;
	if (BuildTrackingView(Viewer->GetActorLocation(), LastRoom, View))
	{
		Out.Add(MoveTemp(View));
	}
}

void UHedgeMazeProgressionSubsystem::AppendJournalTasks(const APawn* Viewer, TArray<FTrackedTaskView>& Out)
{
	AppendTrackedTasks(Viewer, Out);
}

bool UHedgeMazeProgressionSubsystem::ReadJournalDetails(
	const APawn* Viewer,
	const FTrackedTaskView& Task,
	FTaskJournalDetails& Out) const
{
	if (!Viewer || Task.Id != HedgeMazeTaskId || !BoundGenerator.IsValid() || !BoundGenerator->IsMapLayoutReady())
	{
		return false;
	}

	Out.Introduction = INVTEXT("穿越三路交织的高墙树篱迷宫，探索沿途神秘庭院并在汇聚处直面荆棘圣泉王庭首领。");
	Out.Reward = INVTEXT("击败荆棘圣泉首领后解锁后方迷宫秘宝库。");

	const TArray<FMineCavernMapRoom>& Rooms = BoundGenerator->GetMapRooms();
	// 1) Summarize major spine milestones cleanly (zero hidden-branch spoilers)
	{
		FTrackedObjectiveView& Row = Out.Steps.AddDefaulted_GetRef();
		Row.Id = TEXT("hedge_maze.journal.branch_explore");
		Row.Text = INVTEXT("穿越树篱三路分流区域并抵达汇聚庭院");
		Row.State = ETrackedObjectiveState::Active;
	}
	for (const FMineCavernMapRoom& MR : Rooms)
	{
		if (MR.Role == TEXT("fixed_theme_1") || MR.Role == TEXT("fixed_theme_2"))
		{
			FTrackedObjectiveView& Row = Out.Steps.AddDefaulted_GetRef();
			Row.Id = FName(*FString::Printf(TEXT("hedge_maze.journal.theme.%s"), *MR.Code));
			Row.Text = FText::FromString(FString::Printf(TEXT("探索主题庭院：%s"), *CleanHedgeRoomDisplayName(MR.DisplayName)));
			Row.State = ETrackedObjectiveState::Pending;
		}
	}
	{
		FTrackedObjectiveView& Row = Out.Steps.AddDefaulted_GetRef();
		Row.Id = TEXT("hedge_maze.journal.boss");
		Row.Text = INVTEXT("荆棘圣泉王庭：击败树篱迷宫首领");
		Row.State = ETrackedObjectiveState::Pending;
	}
	{
		FTrackedObjectiveView& Row = Out.Steps.AddDefaulted_GetRef();
		Row.Id = TEXT("hedge_maze.journal.vault");
		Row.Text = INVTEXT("开启终点迷宫秘宝库");
		Row.State = ETrackedObjectiveState::Pending;
	}
	return true;
}

FString UHedgeMazeProgressionSubsystem::DebugBuildTrackingSummaryForLocation(const FVector& WorldLocation) const
{
	int32 LastNode = INDEX_NONE;
	FTrackedTaskView View;
	const bool bOk = BuildTrackingView(WorldLocation, LastNode, View);

	TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
	Obj->SetBoolField(TEXT("ok"), bOk);
	Obj->SetNumberField(TEXT("node_id"), LastNode);
	Obj->SetStringField(TEXT("task_id"), View.Id.ToString());
	Obj->SetStringField(TEXT("instance_id"), View.InstanceId);
	Obj->SetStringField(TEXT("title"), View.Title.ToString());
	Obj->SetStringField(TEXT("area"), View.Area.ToString());
	Obj->SetStringField(TEXT("hint"), View.Hint.ToString());
	Obj->SetNumberField(TEXT("priority"), View.Priority);
	Obj->SetStringField(TEXT("objective_id"), View.Objectives.Num() > 0 ? View.Objectives[0].Id.ToString() : TEXT(""));
	Obj->SetStringField(TEXT("objective"), View.Objectives.Num() > 0 ? View.Objectives[0].Text.ToString() : TEXT(""));

	FString OutStr;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
	FJsonSerializer::Serialize(Obj, Writer);
	return OutStr;
}

FString UHedgeMazeProgressionSubsystem::DebugDumpStateJson() const
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	const bool bReady = BoundGenerator.IsValid() && BoundGenerator->IsMapLayoutReady();
	Root->SetBoolField(TEXT("bound"), bReady);
	Root->SetNumberField(TEXT("seed"), bReady ? BoundGenerator->GeneratedSeed : 0);
	Root->SetStringField(TEXT("run_id"), bReady ? BoundGenerator->GetMapRunId() : TEXT(""));

	TArray<TSharedPtr<FJsonValue>> Samples;
	if (bReady)
	{
		for (const FMineCavernMapRoom& MR : BoundGenerator->GetMapRooms())
		{
			if (MR.Role == TEXT("camp") || MR.Code == TEXT("HM_Warmup") || MR.Role == TEXT("divergence_hub")
				|| MR.Role == TEXT("fixed_theme_1") || MR.Role == TEXT("fixed_theme_2")
				|| MR.Role == TEXT("convergence_hub") || MR.Role == TEXT("stage_boss") || MR.Role == TEXT("treasure_vault"))
			{
				int32 NodeId = INDEX_NONE;
				FTrackedTaskView View;
				if (BuildTrackingView(MR.InteriorCenter, NodeId, View))
				{
					TSharedRef<FJsonObject> SO = MakeShared<FJsonObject>();
					SO->SetStringField(TEXT("code"), MR.Code);
					SO->SetStringField(TEXT("role"), MR.Role);
					SO->SetStringField(TEXT("title"), View.Title.ToString());
					SO->SetStringField(TEXT("area"), View.Area.ToString());
					SO->SetStringField(TEXT("objective"), View.Objectives.Num() > 0 ? View.Objectives[0].Text.ToString() : TEXT(""));
					SO->SetStringField(TEXT("hint"), View.Hint.ToString());
					Samples.Add(MakeShared<FJsonValueObject>(SO));
				}
			}
		}
	}
	Root->SetArrayField(TEXT("tracker_samples"), Samples);

	FString OutStr;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutStr);
	FJsonSerializer::Serialize(Root, Writer);
	return OutStr;
}
